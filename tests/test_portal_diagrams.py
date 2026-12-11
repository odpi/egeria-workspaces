"""The Portal's diagram renderer: the server routes (Kroki backup, the renderer setting) and the pages that use it.

- POST /api/diagrams/mermaid passes the source to Kroki and returns the SVG; Kroki's own sentence comes back for a
  source it refuses (the 50,000-character limit), and an absent Kroki is a 502 with a sentence.
  It is limited per client (DIAGRAM_LIMIT, 60 a minute): each call is a headless-browser render on the host.
- GET /api/platform/diagram-renderer: the admin store, else PORTAL_DIAGRAM_RENDERER, else "pele"; an unreadable store
  never blocks diagrams.
- The admin setting only accepts "pele" or "kroki" (both trees' demo_auth_handler).
- No Portal page loads mermaid.js or calls it; every page that draws a diagram loads DOMPurify and egeria-diagrams.js.
"""
import re
import sys
import types
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
CC = ROOT / "compose-configs"
TREES = ["egeria-quickstart", "egeria-freshstart"]
HANDLER_DIR = CC / "egeria-quickstart" / "PyegeriaWebHandler"
sys.path.insert(0, str(HANDLER_DIR))
import diagrams_handler as dh  # noqa: E402
import rate_limiter  # noqa: E402
from slowapi import _rate_limit_exceeded_handler  # noqa: E402
from slowapi.errors import RateLimitExceeded  # noqa: E402
from slowapi.middleware import SlowAPIMiddleware  # noqa: E402

ALICE, BOB = "203.0.113.10", "198.51.100.20"


def _app():
    """The diagrams router wired as pyegeria_handler wires it: the shared limiter, its 429 handler and middleware."""
    app = FastAPI()
    app.state.limiter = rate_limiter.limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
    app.add_middleware(SlowAPIMiddleware)
    app.include_router(dh.router)
    return app


@pytest.fixture(autouse=True)
def _fresh_limits():
    rate_limiter.limiter.reset()
    yield
    rate_limiter.limiter.reset()


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.delenv(dh.RENDERER_ENV, raising=False)
    monkeypatch.setenv(dh.KROKI_ENV, "http://kroki.test:8000")
    return TestClient(_app())


def _kroki(monkeypatch, status=200, text="<svg><text>ok</text></svg>", raises=None, seen=None):
    def post(url, content=None, headers=None, timeout=None):
        if seen is not None:
            seen.append((url, content))
        if raises:
            raise raises
        return httpx.Response(status, text=text)
    monkeypatch.setattr(dh.httpx, "post", post)


def test_kroki_route_posts_the_source_and_returns_the_svg(client, monkeypatch):
    seen = []
    _kroki(monkeypatch, seen=seen)
    r = client.post("/api/diagrams/mermaid", json={"source": "flowchart TD\nA-->B"})
    assert r.status_code == 200 and r.json() == {"svg": "<svg><text>ok</text></svg>"}
    assert seen == [("http://kroki.test:8000/mermaid/svg", b"flowchart TD\nA-->B")]


def test_kroki_refusing_a_large_source_comes_back_as_its_own_sentence(client, monkeypatch):
    msg = "Error 400: MaxTextSizeError: Diagram source is too large: 135430 characters (maximum is 50000)"
    _kroki(monkeypatch, status=400, text=msg + "\n  at ...")
    r = client.post("/api/diagrams/mermaid", json={"source": "x" * 10})
    assert r.status_code == 400 and "too large: 135430 characters" in r.json()["detail"]


def test_an_absent_kroki_is_a_502_with_a_sentence(client, monkeypatch):
    _kroki(monkeypatch, raises=httpx.ConnectError("no route"))
    r = client.post("/api/diagrams/mermaid", json={"source": "flowchart TD\nA-->B"})
    assert r.status_code == 502 and "Kroki" in r.json()["detail"] and "did not answer" in r.json()["detail"]


def test_kroki_server_error_is_a_502(client, monkeypatch):
    _kroki(monkeypatch, status=500, text="boom")
    assert client.post("/api/diagrams/mermaid", json={"source": "a"}).status_code == 502


def test_empty_and_oversized_sources_never_reach_kroki(client, monkeypatch):
    _kroki(monkeypatch, raises=AssertionError("Kroki must not be called"))
    assert client.post("/api/diagrams/mermaid", json={"source": "   "}).status_code == 400
    assert client.post("/api/diagrams/mermaid", json={"source": "x" * (dh.MAX_SOURCE_CHARS + 1)}).status_code == 413


def _draws(n, peer, monkeypatch, seen=None):
    monkeypatch.setenv(dh.KROKI_ENV, "http://kroki.test:8000")
    _kroki(monkeypatch, seen=seen)
    c = TestClient(_app(), client=(peer, 5000))
    return [c.post("/api/diagrams/mermaid", json={"source": "graph TD; A-->B"}).status_code for _ in range(n)]


def test_the_kroki_route_is_limited_per_client(monkeypatch):
    assert rate_limiter.DIAGRAM_LIMIT == "60/minute"
    seen = []
    statuses = _draws(61, ALICE, monkeypatch, seen)
    assert statuses[:60] == [200] * 60, statuses
    assert statuses[60] == 429
    assert len(seen) == 60                     # the refused call never reached Kroki


def test_another_client_still_draws_when_one_is_limited(monkeypatch):
    _draws(61, ALICE, monkeypatch)
    assert _draws(1, BOB, monkeypatch) == [200]


def test_the_renderer_setting_is_not_limited(client, monkeypatch):
    _draws(61, "testclient", monkeypatch)
    assert {client.get("/api/platform/diagram-renderer").status_code for _ in range(5)} == {200}


@pytest.mark.parametrize("tree", TREES)
def test_both_trees_decorate_the_kroki_route(tree):
    src = (CC / tree / "PyegeriaWebHandler" / "diagrams_handler.py").read_text()
    at = src.index('@router.post("/api/diagrams/mermaid"')
    assert "@limiter.limit(DIAGRAM_LIMIT)" in src[at:at + 300]
    assert 'DIAGRAM_LIMIT = "60/minute"' in (CC / tree / "PyegeriaWebHandler" / "rate_limiter.py").read_text()


def test_the_default_renderer_is_pele(client):
    assert client.get("/api/platform/diagram-renderer").json() == {"renderer": "pele", "source": "default"}


def test_the_environment_variable_sets_the_renderer_where_there_is_no_admin_store(client, monkeypatch):
    monkeypatch.setenv(dh.RENDERER_ENV, "Kroki")
    assert client.get("/api/platform/diagram-renderer").json() == {"renderer": "kroki", "source": "env"}
    monkeypatch.setenv(dh.RENDERER_ENV, "mermaid")   # not a renderer: ignored
    assert client.get("/api/platform/diagram-renderer").json()["source"] == "default"


def _fake_admin_store(monkeypatch, value=None, boom=False):
    cfg = types.ModuleType("demo_config"); cfg.DEMO_MODE = True; cfg.SERVER_MANAGED_AUTH = False
    auth = types.ModuleType("demo_auth_handler")
    def admin_config_value(key):
        if boom:
            raise RuntimeError("database down")
        return value or ""
    auth.admin_config_value = admin_config_value
    monkeypatch.setitem(sys.modules, "demo_config", cfg)
    monkeypatch.setitem(sys.modules, "demo_auth_handler", auth)


def test_the_admin_setting_wins_over_the_environment(client, monkeypatch):
    monkeypatch.setenv(dh.RENDERER_ENV, "pele")
    _fake_admin_store(monkeypatch, "kroki")
    assert client.get("/api/platform/diagram-renderer").json() == {"renderer": "kroki", "source": "admin"}


def test_an_unset_admin_setting_falls_to_the_environment(client, monkeypatch):
    monkeypatch.setenv(dh.RENDERER_ENV, "kroki")
    _fake_admin_store(monkeypatch, "")
    assert client.get("/api/platform/diagram-renderer").json() == {"renderer": "kroki", "source": "env"}


def test_an_unreadable_admin_store_never_blocks_diagrams(client, monkeypatch):
    _fake_admin_store(monkeypatch, boom=True)
    assert client.get("/api/platform/diagram-renderer").json() == {"renderer": "pele", "source": "default"}


@pytest.mark.parametrize("tree", TREES)
def test_the_admin_config_endpoint_only_accepts_the_two_renderers(tree):
    text = (CC / tree / "PyegeriaWebHandler" / "demo_auth_handler.py").read_text()
    body = text[text.index("def admin_set_config"):]
    body = body[:body.index("def admin_config_value")]
    assert 'req.key == "diagram_renderer"' in body and '("pele", "kroki")' in body and "status_code=400" in body
    assert "def admin_config_value(key: str) -> str:" in text


# ── the pages ───────────────────────────────────────────────────────────────────────────────────────────────────────
def _pages(tree):
    d = CC / tree / "PyegeriaWebHandler"
    return [p for p in list(d.glob("*.html")) + list((d / "static").glob("*.js")) if p.is_file()]


@pytest.mark.parametrize("tree", TREES)
def test_no_portal_page_loads_or_calls_mermaid_js(tree):
    offenders = []
    for p in _pages(tree):
        t = p.read_text(encoding="utf-8", errors="replace")
        if re.search(r"/vendor/mermaid@|window\.mermaid|mermaid\s*\.\s*(?:render|initialize)\s*\(", t):
            offenders.append(p.name)
    assert not offenders, f"still using browser mermaid.js: {offenders}"


@pytest.mark.parametrize("tree", TREES)
def test_every_page_that_draws_diagrams_loads_the_shared_renderer_and_dompurify(tree):
    pages = [p for p in _pages(tree) if p.suffix == ".html" and "egeria-diagrams.js" in p.read_text(encoding="utf-8")]
    assert len(pages) >= (5 if tree == "egeria-freshstart" else 9), [p.name for p in pages]
    for p in pages:
        t = p.read_text(encoding="utf-8")
        assert "/vendor/dompurify@3/purify.min.js" in t, p.name
        assert t.index("/vendor/dompurify@3/purify.min.js") < t.index("egeria-diagrams.js"), p.name


def test_the_nine_quickstart_pages_are_all_covered():
    d = CC / "egeria-quickstart" / "PyegeriaWebHandler"
    for name in ["type-explorer", "tech-catalog", "lineage-explorer", "data-mesh", "egeria-operations", "egeria-audit",
                 "egeria-insights", "governance-metrics", "local-dashboards"]:
        assert "egeria-diagrams.js" in (d / f"{name}.html").read_text(encoding="utf-8"), name


def test_pele_is_vendored_at_the_version_the_script_pins():
    assert (ROOT / "portal-vendor/pele@1.13.0/pele.min.js").is_file() and (ROOT / "portal-vendor/pele@1.13.0/LICENSE").is_file()
    assert '"pele@1.13.0", "pele", "1.13.0"' in (ROOT / "scripts/vendor-portal-assets.sh").read_text()
    js = (HANDLER_DIR / "static/egeria-diagrams.js").read_text()
    assert "/vendor/pele@1.13.0/pele.min.js" in js


def test_the_sanitiser_keeps_html_labels_inside_foreignobject_and_forbids_active_content():
    """Checked in a browser against DOMPurify 3.5.0 and Kroki's real output (the labels vanish without
    HTML_INTEGRATION_POINTS); a hostile SVG came out with no script, iframe, on* attribute or javascript: link."""
    js = (HANDLER_DIR / "static/egeria-diagrams.js").read_text()
    for needle in ("HTML_INTEGRATION_POINTS: { foreignobject: true }", "ADD_TAGS: ['foreignObject']", "'iframe'", "'img'"):
        assert needle in js, needle
