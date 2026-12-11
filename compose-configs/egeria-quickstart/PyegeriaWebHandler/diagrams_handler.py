"""
SPDX-License-Identifier: Apache-2.0
Copyright Contributors to the ODPi Egeria project.

Diagram renderer for the Portal's Mermaid diagrams — FastAPI router.

The Portal draws every Mermaid diagram in the browser with Pele (portal-vendor/pele@1.13.0) and, when Pele cannot
draw one, asks Kroki. Kroki is the self-hosted egeria-shared-kroki of shared-infra; it runs mermaid.js in a headless
browser, so the backup draws what mermaid.js draws. The browser never talks to Kroki: this router does, so the
Portal needs no extra route from the user's machine.

Endpoints:
  GET  /api/platform/diagram-renderer   -> {"renderer": "pele"|"kroki", "source": "admin"|"env"|"default"}
  POST /api/diagrams/mermaid            {"source": "<mermaid text>"} -> {"svg": "..."}  (through Kroki)
                                        limited to DIAGRAM_LIMIT per client: Kroki costs the host CPU per call

The renderer setting ("pele", the default: Pele first with Kroki as the backup; or "kroki": Kroki always) is the
`diagram_renderer` key of the Portal Admin config store (demo and freshstart, where the admin Config tab edits it).
Where there is no admin store (plain local quickstart) it is the PORTAL_DIAGRAM_RENDERER environment variable. A store
that cannot be read never blocks diagrams: the environment variable, then "pele", answer.
"""
import os
from typing import Tuple

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
from loguru import logger
from pydantic import BaseModel

from rate_limiter import DIAGRAM_LIMIT, limiter  # per real client IP (PO-83)

router = APIRouter(tags=["diagrams"])

RENDERER_KEY = "diagram_renderer"
RENDERER_ENV = "PORTAL_DIAGRAM_RENDERER"
VALID_RENDERERS = ("pele", "kroki")
DEFAULT_RENDERER = "pele"
KROKI_ENV = "EGERIA_KROKI_URL"
DEFAULT_KROKI_URL = "http://egeria-shared-kroki:8000"
# Kroki answers 400 above 50,000 characters; this only stops a request that could never be drawn.
MAX_SOURCE_CHARS = 300_000
KROKI_TIMEOUT_S = 60.0


def normalise_renderer(value) -> str:
    """"pele" or "kroki" for a value in either case, otherwise ""."""
    v = str(value or "").strip().lower()
    return v if v in VALID_RENDERERS else ""


def effective_renderer() -> Tuple[str, str]:
    """(renderer, where it came from): the admin store, else the environment variable, else the default."""
    try:
        from demo_config import DEMO_MODE, SERVER_MANAGED_AUTH
        if DEMO_MODE or SERVER_MANAGED_AUTH:
            from demo_auth_handler import admin_config_value   # each tree's own store (SQLite/Postgres or a JSON file)
            stored = normalise_renderer(admin_config_value(RENDERER_KEY))
            if stored:
                return stored, "admin"
    except Exception as exc:      # an unreadable store must not stop diagrams
        logger.warning("diagram renderer: the admin config store could not be read ({}); using the environment", exc)
    from_env = normalise_renderer(os.environ.get(RENDERER_ENV, ""))
    if from_env:
        return from_env, "env"
    return DEFAULT_RENDERER, "default"


def kroki_url() -> str:
    return (os.environ.get(KROKI_ENV) or DEFAULT_KROKI_URL).rstrip("/")


class MermaidRequest(BaseModel):
    source: str


@router.get("/api/platform/diagram-renderer", summary="Which renderer draws the Portal's Mermaid diagrams")
def get_diagram_renderer():
    renderer, source = effective_renderer()
    return {"renderer": renderer, "source": source}


@router.post("/api/diagrams/mermaid", summary="Draw Mermaid source to SVG through the self-hosted Kroki")
@limiter.limit(DIAGRAM_LIMIT)   # any signed-in user can send source; each draw is a headless-browser render
def draw_mermaid(request: Request, req: MermaidRequest):
    source = req.source or ""
    if not source.strip():
        raise HTTPException(status_code=400, detail="There is no diagram source to draw.")
    if len(source) > MAX_SOURCE_CHARS:
        raise HTTPException(status_code=413, detail=f"The diagram source is {len(source)} characters; the limit is {MAX_SOURCE_CHARS}.")
    url = kroki_url() + "/mermaid/svg"
    try:
        r = httpx.post(url, content=source.encode("utf-8"), headers={"Content-Type": "text/plain"}, timeout=KROKI_TIMEOUT_S)
    except httpx.HTTPError as exc:
        logger.warning("diagram backup: Kroki at {} did not answer: {}", url, exc)
        raise HTTPException(status_code=502, detail=f"The diagram service (Kroki) did not answer: {type(exc).__name__}.")
    if r.status_code == 200:
        return JSONResponse({"svg": r.text})
    # Kroki's own sentence says why (for example the 50,000-character limit): pass it on, shortened.
    detail = (r.text or "").strip().splitlines()[0][:300] if (r.text or "").strip() else f"HTTP {r.status_code}"
    if r.status_code == 400:
        raise HTTPException(status_code=400, detail=f"Kroki could not draw this diagram: {detail}")
    raise HTTPException(status_code=502, detail=f"The diagram service (Kroki) answered {r.status_code}: {detail}")
