# FastAPI app for Dr. Egeria Markdown processing

import os
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
DEPLOYMENT_DIR = SCRIPT_DIR.parent
WORKSPACE_ROOT = DEPLOYMENT_DIR.parent.parent
EXCHANGE_ROOT = WORKSPACE_ROOT / "exchange-quickstart"


def _bootstrap_runtime_defaults() -> None:
    log_directory = os.environ.setdefault("PYEGERIA_LOG_DIRECTORY", str(SCRIPT_DIR / "logs"))
    os.makedirs(log_directory, exist_ok=True)

    os.environ.setdefault("EGERIA_USER", "erinoverview")
    # No EGERIA_USER_PASSWORD default (PO-45): a built-in "secret" is the TR-12 shape. Unset, every
    # Egeria sign-in refuses in words (egeria_auth.service_password).
    os.environ.setdefault("EGERIA_WIDTH", "100")

    root_default: str
    inbox_default: str
    outbox_default: str

    if os.path.exists("/.dockerenv"):
        root_default = "/"
        inbox_default = "dr-egeria-inbox"
        outbox_default = "dr-egeria-outbox"
    elif EXCHANGE_ROOT.is_dir():
        root_default = str(EXCHANGE_ROOT)
        inbox_default = "loading-bay/dr-egeria-inbox"
        outbox_default = "distribution-hub/dr-egeria-outbox"
    else:
        root_default = str(SCRIPT_DIR)
        inbox_default = "dr-egeria-inbox"
        outbox_default = "dr-egeria-outbox"

    os.environ.setdefault("EGERIA_ROOT_PATH", str(root_default))
    os.environ.setdefault("EGERIA_INBOX_PATH", str(inbox_default))
    os.environ.setdefault("EGERIA_OUTBOX_PATH", str(outbox_default))


_bootstrap_runtime_defaults()

import asyncio
import contextvars
import concurrent.futures
import io
import threading
from contextlib import asynccontextmanager, redirect_stderr, redirect_stdout
from typing import Any, Callable

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from loguru import logger
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from pyegeria import print_basic_exception
import pyegeria
pyegeria.enable_ssl_check = False
pyegeria.disable_ssl_warnings = True

import dr_egeria_md
from demo_config import DEMO_MODE, OBSIDIAN_VAULT_URL, OBSIDIAN_GITHUB_URL, EGERIA_ADVISOR_URL, advisor_check_urls
try:
    from demo_config import SERVER_MANAGED_AUTH
except Exception:
    SERVER_MANAGED_AUTH = False
# Either mode requires a logged-in user before the portal/SPA pages are served
# (demo = SQLite accounts; freshstart = Egeria-backed server-managed auth). Only
# pure local-quickstart (neither flag) skips the login gate.
_LOGIN_REQUIRED = DEMO_MODE or SERVER_MANAGED_AUTH
from rate_limiter import limiter


@asynccontextmanager
async def _lifespan(app: FastAPI):
    # pyegeria's logging config leaves the console at ERROR, so Portal info/warning lines were invisible in
    # `docker logs`. Add a Portal-only sink here, after that config has run (see portal_logging.py).
    from portal_logging import ensure_portal_log_sink
    ensure_portal_log_sink()
    # PO-82: refuse to start with the published MCP token (anyone reaching the port could drive the MCP tools). An unset token is
    # fine: MCP is simply off. Raises RuntimeError with words.
    import demo_config
    if demo_config.mcp_access_token() == "":
        logger.warning(demo_config.MCP_OFF_WORDS)
    # One log line if the Portal's own database can't be used; in the background, so it never delays the start.
    app.state.demo_db_check_task = asyncio.create_task(demo_db_access.log_state_at_startup())
    from obsidian_lock_handler import start_scheduler as obs_start, stop_scheduler as obs_stop
    from jupyter_lock_handler import start_scheduler as jup_start, stop_scheduler as jup_stop
    from bootstrap_monitor_handler import start_scheduler as boot_start, stop_scheduler as boot_stop
    await obs_start()
    await jup_start()
    await boot_start()
    import workbench_watchdog
    await workbench_watchdog.start()   # demo-only; no-op unless WORKBENCH_GATE
    if DEMO_MODE:
        # Here, not in @app.on_event("startup"): FastAPI ignores on_event handlers when the app has a lifespan.
        # Awaited, so the tables exist before anything else uses them; in a thread, because it is blocking database work.
        from demo_db import bootstrap_admin
        await asyncio.to_thread(bootstrap_admin)
        from demo_reset_handler import start_scheduler, stop_scheduler
        await start_scheduler()
    # Fire-and-forget: warm the REST APIs OpenAPI-spec cache in the background
    # so the REST APIs tab and portal search (catalog_search_handler.py) both
    # have data ready without waiting on the first ~20s cold fetch. Not
    # awaited -- must not delay the app coming up to serve other traffic.
    # (The 2026-09-03 startup-hang incident was a *different*, pre-existing
    # bug -- bootstrap_monitor_handler.py's canary check, now fixed/bounded
    # above via boot_start() -- this task was never the cause, but it's
    # additionally self-timeout-bounded now too; see warm_openapi_cache().)
    # Keep a reference on app.state so the task isn't GC'd mid-flight.
    from rest_api_handler import warm_openapi_cache
    app.state.openapi_warmup_task = asyncio.create_task(warm_openapi_cache())
    # Likewise warm Egeria Explorer's Collections list (about 8-11 s cold) in a daemon thread, for the
    # service user's key only: signed-in users key on their own token and are not helped by it (see
    # warm_roots_cache's docstring). Never blocks startup; failures are not cached.
    if os.environ.get("PORTAL_WARM_COLLECTIONS", "1") != "0":
        from collections_handler import warm_roots_cache
        threading.Thread(target=warm_roots_cache, daemon=True, name="warm-collections").start()
    # Sync report specs held in Egeria into the shared cache the registry's EGERIA tier reads, in a
    # daemon thread after a short delay, retrying while Egeria is still coming up. Never blocks startup.
    # PORTAL_REPORT_SPEC_SYNC_AT_STARTUP=0 turns it off; see report_spec_sync.py.
    try:
        import report_spec_sync
        report_spec_sync.start_at_startup()
    except Exception as exc:  # noqa: BLE001 -- best effort; the Portal comes up regardless
        logger.warning(f"report-spec sync at startup not started: {exc}")
    yield
    if DEMO_MODE:
        from demo_reset_handler import stop_scheduler
        await stop_scheduler()
    await workbench_watchdog.stop()
    await boot_stop()
    await jup_stop()
    await obs_stop()
    await asyncio.to_thread(executor.shutdown, wait=True)


app = FastAPI(
    title="Dr. Egeria Markdown Processor API",
    description="POST an instruction to process a Markdown file via dr_egeria_md.process_markdown_file and get structured command status back.",
    version="1.0.0",
    lifespan=_lifespan,
)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
# The Portal's own database can't be used: say so in words, not as a server error.
import demo_db_access  # noqa: E402
demo_db_access.register(app)

# PO-82: the MCP token comes from MCP_ACCESS_TOKEN (demo_config), with no published default. Unset: MCP is off and its
# endpoints answer with words. The published value is refused at startup (see _lifespan) and, if it got here anyway, per request.

# Use a standard ASGI middleware instead of BaseHTTPMiddleware to avoid 
# issues with custom response types like SSE.
class MCPTokenMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request = Request(scope, receive)
        path = request.url.path
        
        # Check for SSE or messages endpoints.
        if path.endswith("/sse") or path.endswith("/messages") or "/sse/" in path or "/messages/" in path:
            if request.method == "OPTIONS":
                await self.app(scope, receive, send)
                return

            # For /messages POST requests, the token might be missing if established via SSE.
            # We allow it if it has a session_id, as that was established via a token-authenticated SSE call.
            if (path.endswith("/messages") or "/messages/" in path) and request.method == "POST":
                if request.query_params.get("session_id"):
                    await self.app(scope, receive, send)
                    return

            import hmac

            import demo_config

            try:
                expected = demo_config.mcp_access_token()
            except RuntimeError as exc:                 # the published value: refuse, never fall back to it
                response = JSONResponse(status_code=503, content={"detail": str(exc)})
                await response(scope, receive, send)
                return
            if not expected:                            # no token set: MCP is off
                response = JSONResponse(status_code=503, content={"detail": demo_config.MCP_OFF_WORDS})
                await response(scope, receive, send)
                return
            token = request.query_params.get("token") or request.headers.get("X-API-Key") or ""
            if not hmac.compare_digest(token.encode("utf-8"), expected.encode("utf-8")):
                response = JSONResponse(
                    status_code=403, 
                    content={"detail": "Invalid MCP Access Token"}
                )
                await response(scope, receive, send)
                return

        await self.app(scope, receive, send)

app.add_middleware(MCPTokenMiddleware)
# Public demo: everything arriving through Apache needs a login except a short
# public list (see demo_auth_gate.py for the rules and why).
if DEMO_MODE:
    from demo_auth_gate import DemoAuthGateMiddleware
    from demo_target_pin import DemoTargetPinMiddleware
    app.add_middleware(DemoTargetPinMiddleware)
    app.add_middleware(DemoAuthGateMiddleware)   # added last = runs first
# Stash any X-Egeria-Token request header into a contextvar so token-capable
# handlers (apply_token) reuse a pre-obtained bearer token (LE-4).
from egeria_auth import EgeriaTokenMiddleware
app.add_middleware(EgeriaTokenMiddleware)
# The Portal serves many users: an identity-less report-spec read must see no private specs, not the
# service user's (portal_spec_identity; pyegeria R-A). The middleware above gives each request its user.
import portal_spec_identity  # noqa: E402
portal_spec_identity.declare_multi_user()
app.add_middleware(SlowAPIMiddleware)

# CORS configuration for Obsidian security
# CORSMiddleware is added AFTER other middlewares so it wraps them
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Compress responses over 1 KB. Checked 2026-11-09: the Apache in front (quickstart-web-server) does not
# load mod_deflate, so /api JSON (3.2 MB for the collections list, and the big Overview/Explorer
# payloads) crossed the wire uncompressed. text/event-stream is excluded by Starlette's defaults and
# WebSocket scopes pass straight through. PORTAL_GZIP=0 turns it off.
if os.environ.get("PORTAL_GZIP", "1") != "0":
    from starlette.middleware.gzip import GZipMiddleware
    app.add_middleware(GZipMiddleware, minimum_size=1024)

executor = concurrent.futures.ThreadPoolExecutor(max_workers=4)
# Serialises _invoke_processor calls because _apply_request_configuration mutates os.environ
_processor_lock = threading.Lock()


class ProcessRequest(BaseModel):
    input_file: str = Field(..., description="Markdown file to process")
    source_file: str | None = Field(None, description="Original source filename")
    output_folder: str = Field("", description="Output folder")
    directive: str = Field("process", description="Processing directive: display | validate | process")

    environment_key: str = Field(..., description="Logical key/name for the selected Environment configuration")
    user_profile_key: str = Field(..., description="Logical key/name for the selected User Profile configuration")
    environment: dict[str, Any] = Field(default_factory=dict, description="Environment configuration")
    user_profile: dict[str, Any] = Field(default_factory=dict, description="User Profile configuration")

    user_id: str = Field(..., description="Egeria user id")
    user_pass: str = Field(..., description="Egeria user password")


class ProcessResponse(BaseModel):
    status: str
    message: str
    input_file: str
    output_folder: str
    output_file: str | None = None
    output_path: str | None = None
    console_output: str = ""
    environment_key: str
    user_profile_key: str


# Initialize MCP Server with consolidated tools
from mcp_server import server as mcp_server
from type_system_handler import router as type_system_router
app.include_router(type_system_router)
from report_specs_handler import router as report_specs_router
app.include_router(report_specs_router)
from analytics_registry_handler import router as analytics_registry_router
app.include_router(analytics_registry_router)
from glossary_handler import router as glossary_router
app.include_router(glossary_router)
from reference_data_handler import router as reference_data_router
app.include_router(reference_data_router)
from valid_value_editor_handler import router as valid_value_editor_router
app.include_router(valid_value_editor_router)
from digital_products_handler import router as digital_products_router
app.include_router(digital_products_router)
from data_mesh_handler import router as data_mesh_router
app.include_router(data_mesh_router)
from collections_handler import router as collections_router
app.include_router(collections_router)
from governance_zones_handler import router as governance_zones_router
app.include_router(governance_zones_router)
from governance_classifications_handler import router as governance_classifications_router
app.include_router(governance_classifications_router)
from subject_area_handler import router as subject_area_router
app.include_router(subject_area_router)
from valid_values_handler import router as valid_values_router
app.include_router(valid_values_router)
from mermaid_handler import router as mermaid_router
app.include_router(mermaid_router)
from diagrams_handler import router as diagrams_router
app.include_router(diagrams_router)
from rest_api_handler import router as rest_api_router
app.include_router(rest_api_router)
from solution_architect_handler import router as solution_architect_router
app.include_router(solution_architect_router)
from business_capability_handler import router as business_capability_router
app.include_router(business_capability_router)
from data_design_handler import router as data_design_router
app.include_router(data_design_router)
from perspectives_handler import router as perspectives_router
app.include_router(perspectives_router)
from dr_egeria_commands_handler import router as dr_egeria_commands_router
app.include_router(dr_egeria_commands_router)
from isc_handler import router as isc_router
app.include_router(isc_router)
from location_handler import router as location_router
app.include_router(location_router)
from actor_handler import router as actor_router
app.include_router(actor_router)
from community_handler import router as community_router
app.include_router(community_router)
from naming_vocabulary_handler import router as naming_vocabulary_router
app.include_router(naming_vocabulary_router)
from policy_enforcement_handler import router as policy_enforcement_router
app.include_router(policy_enforcement_router)
from action_center_handler import router as action_center_router
app.include_router(action_center_router)
from duplicate_review_handler import router as duplicate_review_router
app.include_router(duplicate_review_router)
from notelog_handler import router as notelog_router
app.include_router(notelog_router)
from governance_definitions_handler import router as governance_router
app.include_router(governance_router)
from project_handler import router as project_router
app.include_router(project_router)
from informal_tags_handler import router as informal_tags_router
app.include_router(informal_tags_router)
from external_links_handler import router as external_links_router
app.include_router(external_links_router)
from agreements_handler import router as agreements_router
app.include_router(agreements_router)
from namespaces_handler import router as namespaces_router
app.include_router(namespaces_router)
from pyegeria_docs_handler import router as pyegeria_docs_router
app.include_router(pyegeria_docs_router)
from demo_feedback_handler import router as demo_feedback_router
app.include_router(demo_feedback_router)
from egeria_feedback_handler import router as egeria_feedback_router
app.include_router(egeria_feedback_router)
from tech_catalog_handler import router as tech_catalog_router
app.include_router(tech_catalog_router)

from directory_layout_handler import router as directory_layout_router
app.include_router(directory_layout_router)
from catalog_search_handler import router as catalog_search_router
app.include_router(catalog_search_router)
from audit_handler import router as audit_router
app.include_router(audit_router)
from insights_handler import router as insights_router
app.include_router(insights_router)
from overview_handler import router as overview_router
app.include_router(overview_router)
from local_dashboards_handler import router as local_dashboards_router
app.include_router(local_dashboards_router)
from governance_metrics_handler import router as governance_metrics_router
app.include_router(governance_metrics_router)
from bootstrap_monitor_handler import router as bootstrap_monitor_router
app.include_router(bootstrap_monitor_router)
from bootstrap_admin_handler import router as bootstrap_admin_router
app.include_router(bootstrap_admin_router)
from egeria_resets_handler import router as egeria_resets_router
app.include_router(egeria_resets_router)
from report_spec_publish_handler import router as report_spec_publish_router
app.include_router(report_spec_publish_router)
from operations_handler import router as operations_router
app.include_router(operations_router)
from lineage_handler import router as lineage_router
app.include_router(lineage_router)
from resource_browser_handler import router as resource_browser_router
app.include_router(resource_browser_router)

from data_scope_handler import router as data_scope_router
app.include_router(data_scope_router)
from resource_locator_lens_handler import router as resource_locator_lens_router
app.include_router(resource_locator_lens_router)
from context_events_handler import router as context_events_router
app.include_router(context_events_router)
from soa_handler import router as soa_router
app.include_router(soa_router)

# Egeria 6.4 cards (odpi/egeria#9463): Decisions, Configuration Values, and the 6.4 rows on other cards
from e64_handler import router as e64_router
app.include_router(e64_router)
from analytics_models_handler import router as analytics_models_router
app.include_router(analytics_models_router)
from favorites_handler import router as favorites_router
app.include_router(favorites_router)
from obsidian_lock_handler import router as obsidian_lock_router
app.include_router(obsidian_lock_router)
from jupyter_lock_handler import router as jupyter_lock_router
app.include_router(jupyter_lock_router)
from advisor_handler import router as advisor_router
app.include_router(advisor_router)
from resource_explorer_handler import router as resource_explorer_router
app.include_router(resource_explorer_router)

# ── Demo mode ──────────────────────────────────────────────────────────────────

if DEMO_MODE:
    from demo_auth_handler import router as demo_auth_router
    app.include_router(demo_auth_router)
    from demo_reset_handler import router as demo_reset_router
    app.include_router(demo_reset_router)
elif SERVER_MANAGED_AUTH:
    # Freshstart: Egeria-backed server-managed auth. Mount the real auth routes
    # (/api/auth/me, /api/auth/login, change-password, admin, …) — but NOT the
    # demo reset scheduler or the local-mode no-auth persona fallback below.
    # Without this the fallback /api/auth/me answered authenticated:true and
    # /api/auth/login was missing, causing a /login <-> /portal redirect loop.
    from demo_auth_handler import router as demo_auth_router
    app.include_router(demo_auth_router)
else:
    @app.get("/api/auth/me", include_in_schema=False)
    async def auth_me_non_demo():
        return {"authenticated": True, "demo_mode": False, "server_managed_auth": False}

    class _PersonaSelectReq(BaseModel):
        persona: str

    @app.get("/api/demo/personas", include_in_schema=False)
    async def personas_non_demo():
        from demo_auth_handler import _load_personas
        ps = _load_personas()
        return {pid: {k: v for k, v in p.items() if k != "password"} for pid, p in ps.items()}

    @app.post("/api/demo/select-persona", include_in_schema=False)
    async def select_persona_non_demo(req: _PersonaSelectReq):
        from demo_auth_handler import _load_personas
        ps = _load_personas()
        persona = ps.get(req.persona)
        if not persona:
            raise HTTPException(status_code=404, detail=f"Persona {req.persona!r} not found")
        return {
            "persona":          req.persona,
            "display_name":     persona.get("display_name", req.persona),
            "coco_title":       persona.get("coco_title", ""),
            "egeria_user":      req.persona,
            "egeria_password":  persona["password"],
        }

@app.get("/")
async def health():
    return {"status": "ok", "service": "dr-egeria-md"}


@app.get("/api/platform/portal-config", include_in_schema=False)
async def platform_portal_config():
    import urllib.parse
    import httpx
    raw = OBSIDIAN_VAULT_URL
    if raw and not raw.startswith("obsidian://"):
        obsidian_url = "obsidian://open?vault=" + urllib.parse.quote(raw)
    else:
        obsidian_url = raw
    advisor_running = False
    for check_url in advisor_check_urls():
        try:
            async with httpx.AsyncClient(verify=False, timeout=1.5) as client:
                await client.head(check_url)
            advisor_running = True
            break
        except Exception:
            continue
    return {
        "obsidian_vault_url":  obsidian_url,
        "obsidian_github_url": OBSIDIAN_GITHUB_URL,
        "advisor_url":         EGERIA_ADVISOR_URL,
        "advisor_running":     advisor_running,
    }


# ── Demo page routes ───────────────────────────────────────────────────────────

@app.get("/login", include_in_schema=False)
async def login_page():
    if not _LOGIN_REQUIRED:
        return RedirectResponse(url="/egeria-explorer")
    html_path = SCRIPT_DIR / "demo-login.html"
    if not html_path.exists():
        raise HTTPException(status_code=404, detail="Login page not found")
    return FileResponse(str(html_path), media_type="text/html")


@app.get("/register", include_in_schema=False)
async def register_page():
    if not _LOGIN_REQUIRED:
        return RedirectResponse(url="/egeria-explorer")
    if SERVER_MANAGED_AUTH and not DEMO_MODE:
        # Freshstart: no self-registration — accounts are created by an admin via
        # the Egeria user admin. Send would-be registrants to the login page.
        return RedirectResponse(url="/login")
    html_path = SCRIPT_DIR / "demo-register.html"
    if not html_path.exists():
        raise HTTPException(status_code=404, detail="Register page not found")
    return FileResponse(str(html_path), media_type="text/html")


@app.get("/admin", include_in_schema=False)
async def admin_page(request: Request):
    if SERVER_MANAGED_AUTH and not DEMO_MODE:
        # Freshstart: Egeria-backed admin (manages Egeria users). Require a
        # logged-in user; the /api/admin/* endpoints enforce admin themselves.
        from demo_auth_handler import get_current_user
        if not get_current_user(request):
            return RedirectResponse(url="/login", status_code=302)
        html_path = SCRIPT_DIR / "demo-admin.html"
        if not html_path.exists():
            raise HTTPException(status_code=404, detail="Admin page not found")
        return FileResponse(str(html_path), media_type="text/html")
    if not DEMO_MODE:
        html_path = SCRIPT_DIR / "local-admin.html"
        if not html_path.exists():
            raise HTTPException(status_code=404, detail="Local admin page not found")
        return FileResponse(str(html_path), media_type="text/html")
    from demo_auth_handler import get_current_user
    from demo_db import get_engine
    from sqlalchemy.orm import Session
    with Session(get_engine()) as db:
        user = get_current_user(request, db)
    if not user or not user.verified or user.role != "admin":
        return RedirectResponse(url="/login", status_code=302)
    html_path = SCRIPT_DIR / "demo-admin.html"
    if not html_path.exists():
        raise HTTPException(status_code=404, detail="Admin page not found")
    return FileResponse(str(html_path), media_type="text/html")


@app.get("/profile", include_in_schema=False)
async def profile_page(request: Request):
    # Self-service "My Profile" page. Requires a logged-in user in demo /
    # server-managed modes; pure local-quickstart has no per-user profile.
    if not _LOGIN_REQUIRED:
        return RedirectResponse(url="/egeria-explorer")
    from demo_auth_handler import get_current_user
    if DEMO_MODE:
        from demo_db import get_engine
        from sqlalchemy.orm import Session
        with Session(get_engine()) as db:
            user = get_current_user(request, db)
    else:
        user = get_current_user(request)
    if not user:
        return RedirectResponse(url="/login", status_code=302)
    html_path = SCRIPT_DIR / "demo-profile.html"
    if not html_path.exists():
        raise HTTPException(status_code=404, detail="Profile page not found")
    return FileResponse(str(html_path), media_type="text/html")


@app.get("/privacy", include_in_schema=False)
async def privacy_page():
    html_path = SCRIPT_DIR / "demo-privacy.html"
    if not html_path.exists():
        raise HTTPException(status_code=404, detail="Privacy page not found")
    return FileResponse(str(html_path), media_type="text/html")


@app.get("/reset-password", include_in_schema=False)
async def reset_password_page():
    if not _LOGIN_REQUIRED:
        return RedirectResponse(url="/login")
    html_path = SCRIPT_DIR / "demo-reset-password.html"
    if not html_path.exists():
        raise HTTPException(status_code=404, detail="Reset password page not found")
    return FileResponse(str(html_path), media_type="text/html")


@app.get("/portal", include_in_schema=False)
async def portal_page(request: Request):
    if DEMO_MODE:
        from demo_auth_handler import get_current_user
        from demo_db import get_engine
        from sqlalchemy.orm import Session
        with Session(get_engine()) as db:
            user = get_current_user(request, db)
        if not user or not user.verified:
            return RedirectResponse(url="/login", status_code=302)
    elif SERVER_MANAGED_AUTH:
        # Freshstart: Egeria-backed auth — require a logged-in portal user.
        from demo_auth_handler import get_current_user
        if not get_current_user(request):
            return RedirectResponse(url="/login", status_code=302)
    html_path = SCRIPT_DIR / "demo-portal.html"
    if not html_path.exists():
        raise HTTPException(status_code=404, detail="Portal page not found")
    return FileResponse(str(html_path), media_type="text/html")


def _stringify_env_value(value: Any) -> str:
    if isinstance(value, bool):
        return "True" if value else "False"
    if value is None:
        return ""
    return str(value)


def _apply_request_configuration(req: ProcessRequest) -> tuple[str, str]:
    environment = req.environment or {}
    user_profile = req.user_profile or {}
    if DEMO_MODE:
        # Public demo: the caller doesn't get to choose the platform, view
        # server or paths — those come from this container's configuration.
        # (The request's environment could otherwise point the processor, and
        # the credentials it carries, at any host.)
        environment, user_profile = {}, {}

    logger.debug(f"Request environment: {environment}")

    platform_url = str(
        environment.get("Egeria Platform URL")
        or environment.get("Egeria View Server URL")
        or os.environ.get("EGERIA_PLATFORM_URL", "https://host.docker.internal:9443")
    )

    view_server = str(
        environment.get("Egeria View Server")
        or os.environ.get("EGERIA_VIEW_SERVER", "qs-view-server")
    )

    env_mappings = {
        "Egeria Kafka Endpoint": "EGERIA_KAFKA_ENDPOINT",
        "Egeria Jupyter": "EGERIA_JUPYTER",
        "Dr.Egeria Outbox": "EGERIA_OUTBOX_PATH",
        "Dr.Egeria Inbox": "EGERIA_INBOX_PATH",
        "Egeria Integration Daemon": "EGERIA_INTEGRATION_DAEMON",
        "Egeria Integration Daemon URL": "EGERIA_INTEGRATION_DAEMON_URL",
        "Egeria View Server": "EGERIA_VIEW_SERVER",
        "Egeria View Server URL": "EGERIA_VIEW_SERVER_URL",
        "Egeria Metadata Store": "EGERIA_METADATA_STORE",
        "Egeria Platform URL": "EGERIA_PLATFORM_URL",
        "Egeria Engine Host": "EGERIA_ENGINE_HOST",
        "Egeria Engine Host URL": "EGERIA_ENGINE_HOST_URL",
        "Egeria Glossary Path": "EGERIA_GLOSSARY_PATH",
        "Egeria Mermaid Folder": "EGERIA_MERMAID_FOLDER",
        "Pyegeria Root": "PYEGERIA_ROOT_PATH",
        "Pyegeria Config Directory": "PYEGERIA_CONFIG_DIRECTORY",
        "Pyegeria User Format Sets Dir": "PYEGERIA_USER_FORMAT_SETS_DIR",
        "Pyegeria Publishing Root": "PYEGERIA_PUBLISHING_ROOT",
        "console_width": "EGERIA_WIDTH",
    }

    profile_mappings = {
        "Egeria Home Glossary Name": "EGERIA_HOME_GLOSSARY_NAME",
        "Egeria Local Qualifier": "EGERIA_LOCAL_QUALIFIER",
        "Egeria Home Collection": "EGERIA_HOME_COLLECTION",
    }

    # Where people sign in, the Portal's platform addresses come from its configuration only. The run itself uses
    # the `platform_url` above.
    from egeria_auth import _PLATFORM_ENV_VARS
    fixed = _PLATFORM_ENV_VARS if _LOGIN_REQUIRED else ()

    for config_key, env_key in env_mappings.items():
        if config_key in environment and env_key not in fixed:
            os.environ[env_key] = _stringify_env_value(environment[config_key])

    # Re-apply EGERIA_ROOT_PATH if Pyegeria Root was in environment
    if "Pyegeria Root" in environment:
        root_path = _stringify_env_value(environment["Pyegeria Root"])
        if root_path and not Path(root_path).is_absolute():
            os.environ["EGERIA_ROOT_PATH"] = str(WORKSPACE_ROOT / root_path)
        else:
            os.environ["EGERIA_ROOT_PATH"] = root_path
    
    # Re-apply EGERIA_INBOX_PATH if it was in environment (mapped via env_mappings)
    if "Dr.Egeria Inbox" in environment:
        os.environ["EGERIA_INBOX_PATH"] = _stringify_env_value(environment["Dr.Egeria Inbox"])

    # Log values after configuration application
    logger.debug(f"Configured EGERIA_ROOT_PATH: {os.environ.get('EGERIA_ROOT_PATH')}")
    logger.debug(f"Configured EGERIA_INBOX_PATH: {os.environ.get('EGERIA_INBOX_PATH')}")

    # Special handling for absolute paths sent from plugin
    if req.input_file.startswith("/"):
        # If the file path is already absolute, we don't need to prepend anything,
        # but we do want to check fallbacks if it's not found at the literal path.
        logger.debug(f"Absolute path detected in request: {req.input_file}")
    
    for config_key, env_key in profile_mappings.items():
        if config_key in user_profile:
            os.environ[env_key] = _stringify_env_value(user_profile[config_key])



    # Check if the file actually exists using the combination
    current_root = os.environ.get("EGERIA_ROOT_PATH", "/")
    current_inbox = os.environ.get("EGERIA_INBOX_PATH", ".")
    combined_path = Path(current_root) / current_inbox / req.input_file
    resolved_path = combined_path.resolve()
    logger.debug(f"Combined absolute path check: {resolved_path}")
    
    # List of possible mount points to check if not found at the primary path
    mount_points = ["/work", "/coco-workbooks", "/work/Work-Obsidian"]
    
    if resolved_path.exists():
        logger.debug(f"FILE FOUND at {resolved_path}. Using absolute path for processor.")
    else:
        logger.debug(f"FILE NOT FOUND at {resolved_path}. Checking fallback mount points...")
        found_fallback = False
        for mp in mount_points:
            fallback_path = Path(mp) / req.input_file.lstrip("/")
            if fallback_path.exists():
                resolved_path = fallback_path.resolve()
                logger.debug(f"FILE FOUND at fallback {resolved_path}")
                found_fallback = True
                break
        
        if not found_fallback:
            logger.debug(f"FILE NOT FOUND in any common location.")
            return req.input_file, view_server, platform_url

    # If found, use the absolute path to bypass internal library resolution issues.
    # However, we must ensure EGERIA_OUTBOX_PATH is absolute or correctly rooted.
    outbox = os.environ.get("EGERIA_OUTBOX_PATH", "dr-egeria-outbox")
    
    # Discover the correct root for the outbox based on where we found the file
    discovered_root = "/"
    for mp in mount_points:
        if str(resolved_path).startswith(mp):
            discovered_root = mp
            break
            
    if not Path(outbox).is_absolute():
        # Force outbox to be absolute relative to the discovered root
        absolute_outbox = str(Path(discovered_root) / outbox)
        os.environ["EGERIA_OUTBOX_PATH"] = absolute_outbox
        logger.debug(f"Forced absolute EGERIA_OUTBOX_PATH: {absolute_outbox}")

    os.environ["EGERIA_ROOT_PATH"] = "/"
    os.environ["EGERIA_INBOX_PATH"] = "."
    return str(resolved_path), view_server, platform_url


def _run_and_capture(func: Callable, *args, **kwargs) -> str:
    stdout_buf = io.StringIO()
    stderr_buf = io.StringIO()

    with redirect_stdout(stdout_buf), redirect_stderr(stderr_buf):
        try:
            func(*args, **kwargs)
        except SystemExit:
            pass

    out = stdout_buf.getvalue()
    err = stderr_buf.getvalue()
    return (out + ("\n" if out and err else "") + err).strip()


def _resolve_output_path(output_folder: str, output_file: str | None) -> str | None:
    if not output_file:
        return None

    output_path = Path(output_file)
    if output_path.is_absolute():
        return str(output_path)

    if output_folder:
        folder_path = Path(output_folder)
        if folder_path.is_absolute():
            return str(folder_path / output_file)

        root_path = Path(os.environ.get("EGERIA_ROOT_PATH", ""))
        if str(root_path):
            return str(root_path / output_folder / output_file)

        return str(folder_path / output_file)

    return output_file


def _extract_output_file(console_output: str) -> str | None:
    for line in reversed(console_output.splitlines()):
        lower = line.lower()
        if "output file:" in lower:
            return line.split(":", 1)[1].strip()
        if "output path:" in lower:
            return line.split(":", 1)[1].strip()
    return None


def _console_output_indicates_error(console_output: str) -> bool:
    lower_output = console_output.lower()
    error_markers = [
        "error:",
        "file not found",
        "exception",
        "traceback",
        "failed"
    ]
    return any(marker in lower_output for marker in error_markers)


# Dr.Egeria input/output must stay inside these trees on the public demo.
_DEMO_DR_EGERIA_ROOTS = (Path("/work"), Path("/coco-workbooks"))


def _demo_confine(path: str, what: str) -> None:
    resolved = Path(path).resolve()
    if not any(resolved.is_relative_to(root) for root in _DEMO_DR_EGERIA_ROOTS):
        raise HTTPException(
            status_code=400,
            detail=f"{what} must be under {' or '.join(map(str, _DEMO_DR_EGERIA_ROOTS))}",
        )


def _invoke_processor(req: ProcessRequest) -> ProcessResponse:
    with _processor_lock:
        # _apply_request_configuration works by writing os.environ, which is
        # process-wide: restore it afterwards so one request's settings can't
        # leak into every later request (and every other handler's defaults).
        saved_env = dict(os.environ)
        try:
            return _invoke_processor_locked(req)
        finally:
            os.environ.clear()
            os.environ.update(saved_env)


def _invoke_processor_locked(req: ProcessRequest) -> ProcessResponse:
    input_file, server, url = _apply_request_configuration(req)

    cmd = dr_egeria_md.process_md_file
    func = getattr(cmd, "callback", cmd)
    
    # Ensure output_folder is also absolute if we've resolved a root
    output_folder = req.output_folder or ""
    if not Path(output_folder).is_absolute():
        # Look for the vault root in the input_file path
        # If input_file is /coco-workbooks/..., the root is /coco-workbooks
        if input_file.startswith("/coco-workbooks"):
            output_folder = str(Path("/coco-workbooks") / output_folder)
        elif input_file.startswith("/work/Work-Obsidian"):
            output_folder = str(Path("/work/Work-Obsidian") / output_folder)
        elif input_file.startswith("/work"):
             output_folder = str(Path("/work") / output_folder)

    if DEMO_MODE:
        _demo_confine(input_file, "input_file")
        if req.source_file:
            _demo_confine(req.source_file, "source_file")
        _demo_confine(output_folder or "/", "output_folder")

    logger.debug(f"Invoking processor with input_file: {input_file}")
    logger.debug(f"Invoking processor with output_folder: {output_folder}")

    console_output = _run_and_capture(
        func,
        input_file=req.source_file if req.source_file else input_file,
        output_folder=output_folder,
        directive=req.directive,
        server=server,
        url=url,
        userid=req.user_id,
        user_pass=req.user_pass,
    )

    output_file = _extract_output_file(console_output)
    output_path = _resolve_output_path(req.output_folder, output_file)

    if _console_output_indicates_error(console_output):
        return ProcessResponse(
            status="error",
            message="Dr.Egeria command completed with errors.",
            input_file=input_file,
            output_folder=req.output_folder or "",
            output_file=output_file,
            output_path=output_path,
            console_output=console_output or "(no output)",
            environment_key=req.environment_key,
            user_profile_key=req.user_profile_key,
        )

    return ProcessResponse(
        status="success",
        message="Dr.Egeria command completed successfully.",
        input_file=input_file,
        output_folder=req.output_folder or "",
        output_file=output_file,
        output_path=output_path,
        console_output=console_output or "(no output)",
        environment_key=req.environment_key,
        user_profile_key=req.user_profile_key,
    )

@app.post("/dr-egeria/process", response_model=ProcessResponse)
async def process_markdown(request: ProcessRequest):
    try:
        logger.debug(f"Received request for input_file: {request.input_file}")
        loop = asyncio.get_event_loop()
        # copy_context: the worker thread sees this request's X-Egeria-Token, forLineage and report-spec
        # identity contextvars (run_in_executor does not carry them; PO-21).
        result: ProcessResponse = await loop.run_in_executor(
            executor, contextvars.copy_context().run, _invoke_processor, request)
        return JSONResponse(content=result.model_dump())
    except HTTPException:
        raise
    except Exception as e:
        print_basic_exception(e)
        raise HTTPException(
            status_code=500,
            detail={
                "status": "error",
                "message": f"Processing failed: {e}",
                "input_file": request.input_file,
                "output_folder": request.output_folder,
                "environment_key": request.environment_key,
                "user_profile_key": request.user_profile_key,
            },
        )


@app.post("/dr-egeria/refresh")
async def refresh_commands():
    """Refresh Dr. Egeria command specifications and reload dispatcher logic."""
    try:
        import importlib
        import dr_egeria_md
        from md_processing.md_processing_utils.md_processing_constants import load_commands
        
        # 1. Reload command specifications from JSON
        load_commands()
        
        # 2. Force reload the dispatcher module to pick up any code fixes
        importlib.reload(dr_egeria_md)
        
        return {"status": "success", "message": "Command specifications and dispatcher module reloaded"}
    except Exception as e:
        print_basic_exception(e)
        raise HTTPException(status_code=500, detail=f"Refresh failed: {e}")


class NoCacheStaticFiles(StaticFiles):
    """StaticFiles that forces revalidation on every request.

    Without this, browsers apply heuristic caching to /static/* responses
    (no Cache-Control header means the browser guesses a freshness lifetime
    from Last-Modified). Shared JS like egeria-shared-ui.js is loaded by
    both tech-catalog.html and type-explorer.html with an unversioned
    <script src>, so a browser holding a stale cached copy will silently
    hit a ReferenceError (e.g. a new helper function referenced by fresh
    HTML but missing from the old cached JS) — this can present as a blank
    page with no visible console error. "no-cache" still allows caching but
    forces an ETag/Last-Modified revalidation round-trip before reuse, so
    edits take effect on the very next load without requiring a hard-refresh.
    """
    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = "no-cache"
        return response


# Static assets (logos, etc.) — must be mounted before the "/" catch-all below.
# /static/egeria-table.js comes from pyegeria's package data when it ships one (PO-5); registered
# before the /static mount so this route wins for that one path.
from egeria_table_asset import router as egeria_table_router
app.include_router(egeria_table_router)

_static_dir = SCRIPT_DIR / "static"
if _static_dir.is_dir():
    app.mount("/static", NoCacheStaticFiles(directory=str(_static_dir)), name="static")


# PO-87 Tier 2: the browser libraries the pages load (portal-vendor/ in the repo, see scripts/vendor-portal-assets.sh) at
# /vendor/, the same addresses Apache's /vendor/ Alias answers, so a page loads them from its own origin whether it is served
# through Apache or directly. The compose files mount portal-vendor read-only at PORTAL_VENDOR_DIR (default /portal-vendor);
# where that directory does not exist nothing is mounted. Like /static, it must come before the "/" catch-all below.
def mount_vendor(target_app, directory) -> bool:
    vendor_dir = Path(directory)
    if not vendor_dir.is_dir():
        return False
    target_app.mount("/vendor", NoCacheStaticFiles(directory=str(vendor_dir)), name="vendor")
    return True


VENDOR_MOUNTED = mount_vendor(app, os.environ.get("PORTAL_VENDOR_DIR", "/portal-vendor"))

# Mount MCP SSE app last — mounting at "/" is a catch-all and must come after
# all @app.get() / include_router() registrations or it intercepts them first.
#
# mcp 2.x turns on DNS-rebinding protection by default and then accepts only a
# localhost Host and Origin, which rejects every real client: the Obsidian
# Call Dr. Egeria plugin connects as Host pyegeria-web:8000 with Origin
# app://obsidian.md and got 421/403. List the names this app is actually
# reached by; MCP_ALLOWED_HOSTS / MCP_ALLOWED_ORIGINS (comma-separated) add
# more. MCPTokenMiddleware above still requires the access token.
from mcp.server.transport_security import TransportSecuritySettings


def _env_list(name: str) -> list[str]:
    return [v.strip() for v in os.environ.get(name, "").split(",") if v.strip()]


_mcp_security = TransportSecuritySettings(
    enable_dns_rebinding_protection=True,
    allowed_hosts=["localhost:*", "127.0.0.1:*", "[::1]:*",
                   "pyegeria-web:*", "quickstart-pyegeria-web:*"] + _env_list("MCP_ALLOWED_HOSTS"),
    allowed_origins=["http://localhost:*", "http://127.0.0.1:*", "http://[::1]:*",
                     "app://obsidian.md"] + _env_list("MCP_ALLOWED_ORIGINS"),
)
mcp_app = mcp_server.sse_app(transport_security=_mcp_security)
app.mount("/", mcp_app)