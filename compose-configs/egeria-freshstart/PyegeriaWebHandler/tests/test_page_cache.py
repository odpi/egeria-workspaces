"""A browser asks for a Portal page each time it opens it, so an update shows at once."""
import ast
import inspect
import sys
from pathlib import Path

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

FRESH = ("no-cache", "no-store")


def _files_sent():
    """Every FileResponse(...) in the Portal's code: (where, its Cache-Control)."""
    for path in sorted(HERE.glob("*.py")):
        for call in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(call, ast.Call) and getattr(call.func, "id", getattr(call.func, "attr", "")) == "FileResponse":
                headers = next((k.value for k in call.keywords if k.arg == "headers"), None)
                said = {getattr(k, "value", None): getattr(v, "value", None)
                        for k, v in zip(headers.keys, headers.values)} if isinstance(headers, ast.Dict) else {}
                yield f"{path.name}:{call.lineno}", said.get("Cache-Control") or ""


def test_every_file_sent_says_how_to_cache_it():
    sent = list(_files_sent())
    assert len(sent) > 8
    assert [where for where, cache in sent if not cache.startswith(FRESH)] == []


def _walk(routes, prefix=""):
    for r in routes:
        if isinstance(r, APIRoute):
            yield prefix + r.path, r
        elif getattr(r, "original_router", None) is not None:      # newer FastAPI keeps an included router whole
            ctx = getattr(r, "include_context", None)
            yield from _walk(r.original_router.routes, prefix + (getattr(ctx, "prefix", "") or ""))


def _pages():
    import pyegeria_handler
    for path, r in _walk(pyegeria_handler.app.routes):
        if "GET" in r.methods and "{" not in path:
            code = inspect.getsource(r.endpoint)
            if " _page(" in code or "FileResponse(" in code:
                yield path


@pytest.mark.parametrize("path", sorted(set(_pages())))
def test_the_page_is_asked_for_each_time(path, monkeypatch):
    import demo_config
    import pyegeria_handler
    for module in (demo_config, pyegeria_handler):
        for flag in ("DEMO_MODE", "SERVER_MANAGED_AUTH", "_LOGIN_REQUIRED"):
            if hasattr(module, flag):
                monkeypatch.setattr(module, flag, False)
    r = TestClient(pyegeria_handler.app).get(path, follow_redirects=False)
    if r.status_code in (302, 307):
        return                                      # no page without a sign-in; its FileResponse is checked above
    if path == "/admin" and r.status_code == 404:
        return                                      # Freshstart always has a sign-in, so it has no local-admin.html
    assert r.status_code == 200, r.text[:200]
    assert r.headers["cache-control"].startswith(FRESH)


def test_the_portal_home_and_privacy_page_are_among_them():
    assert {"/portal", "/privacy"} <= set(_pages())
