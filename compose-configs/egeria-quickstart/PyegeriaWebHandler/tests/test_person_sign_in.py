"""A change in Egeria needs the person's own Egeria sign-in (person_sign_in.py).

Every route of the real app that isn't a plain read is tried: it is refused without a sign-in and with a token of the
Portal's own account, and goes through with the person's own. The routes that change nothing in Egeria are listed in
NO_EGERIA_CHANGE, each with its reason."""
import ast
import asyncio
import base64
import json
import re
import sys
import time
from pathlib import Path

import httpx
import pytest
from fastapi import HTTPException, Request
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

import egeria_auth  # noqa: E402
import person_sign_in as psi  # noqa: E402

PORTALS = [p for p in (HERE.parents[1] / "egeria-quickstart" / HERE.name, HERE.parents[1] / "egeria-freshstart" / HERE.name)
           if p.is_dir()]


def _token(sub, ends_in=3600):
    def part(d):
        return base64.urlsafe_b64encode(json.dumps(d).encode()).decode().rstrip("=")
    return f"{part({'alg': 'none'})}.{part({'sub': sub, 'exp': int(time.time()) + ends_in})}.sig"


def _walk(routes, prefix=""):
    for r in routes:
        if isinstance(r, APIRoute):
            yield prefix + r.path, r
        elif getattr(r, "original_router", None) is not None:      # newer FastAPI keeps an included router whole
            ctx = getattr(r, "include_context", None)
            yield from _walk(r.original_router.routes, prefix + (getattr(ctx, "prefix", "") or ""))


def _app():
    import pyegeria_handler
    return pyegeria_handler.app


def _not_reads():
    return sorted({(m, path) for path, r in _walk(_app().routes) for m in r.methods if m not in ("GET", "HEAD", "OPTIONS")})


ROUTES = _not_reads()
CHANGES = [r for r in ROUTES if r not in psi.NO_EGERIA_CHANGE]


def _real(path):
    return re.sub(r"\{[^}]+\}", "x", path)


@pytest.fixture(autouse=True)
def _quiet(monkeypatch, tmp_path):
    """No call leaves this process, and no token is left over."""
    monkeypatch.setenv("PYEGERIA_PORTAL_TOKENS", str(tmp_path / "kept" / "portal_tokens.json"))
    monkeypatch.setattr(psi, "_PORTAL_TOKENS", {})
    monkeypatch.setattr(egeria_auth, "_TOKEN_PLATFORMS", {})
    monkeypatch.setenv("EGERIA_USER_PASSWORD", "test-only")
    import demo_config
    for module in (demo_config, sys.modules.get("demo_feedback_handler"), sys.modules.get("demo_auth_handler")):
        for flag in ("DEMO_MODE", "SERVER_MANAGED_AUTH"):       # no Portal sign-in in front, so this check is the one tried
            if hasattr(module, flag):
                monkeypatch.setattr(module, flag, False)

    async def send(self, request, *a, **k):
        raise AssertionError(f"outbound call to {request.url}")
    monkeypatch.setattr(httpx.AsyncClient, "send", send)


def test_the_portal_has_changing_routes_to_check():
    assert len(CHANGES) > 30
    for known in (("POST", "/dr-egeria/process"), ("POST", "/api/dr-egeria/execute"),
                  ("POST", "/api/audit/users/status")):
        assert known in CHANGES, known


@pytest.mark.parametrize("method,path", CHANGES, ids=[f"{m} {p}" for m, p in CHANGES])
def test_a_change_is_refused_without_the_persons_own_sign_in(method, path):
    client = TestClient(_app(), raise_server_exceptions=False)
    portals_own = _token("portal")
    psi.note_portal_token(portals_own)
    for headers, body in (({}, {}),
                          ({}, {"user_id": "erinoverview"}),
                          ({}, {"user_id": "erinoverview", "user_pwd": "", "user_pass": ""}),
                          ({"X-Egeria-Token": portals_own}, {}),
                          ({"X-Egeria-Token": _token("erinoverview", ends_in=-60)}, {})):
        r = client.request(method, _real(path), json=body, headers={**headers, "X-Portal-Page": "1"})
        assert r.status_code == 401, (r.status_code, r.text[:200])
        if not headers:
            assert r.json()["detail"] == psi.NOT_SIGNED_IN


def _asks(method, path, body=None):
    """What needs_own_sign_in says to one request: None, or the refusal."""
    async def receive():
        return {"type": "http.request", "body": json.dumps(body).encode() if body is not None else b"", "more_body": False}
    request = Request({"type": "http", "method": method, "path": path, "headers": [], "query_string": b""}, receive)

    async def ask():
        try:
            return await psi.needs_own_sign_in(request)
        except HTTPException as refused:
            return refused
    return asyncio.run(ask())


@pytest.mark.parametrize("method,path", CHANGES, ids=[f"{m} {p}" for m, p in CHANGES])
def test_a_change_goes_through_with_the_persons_own_sign_in(method, path, monkeypatch):
    monkeypatch.setattr(egeria_auth, "get_request_token", lambda: _token("peterprofile"))
    assert _asks(method, _real(path)) is None
    monkeypatch.setattr(egeria_auth, "get_request_token", lambda: None)
    for field in ("user_pwd", "user_pass"):
        assert _asks(method, _real(path), body={"user_id": "peterprofile", field: "own"}) is None


@pytest.mark.parametrize("method,path", [r for r in ROUTES if r in psi.NO_EGERIA_CHANGE])
def test_what_changes_nothing_in_egeria_is_not_asked(method, path):
    assert _asks(method, _real(path)) is None


def test_a_read_is_not_asked_and_an_unknown_route_is():
    assert _asks("GET", "/api/anything") is None
    assert _asks("POST", "/api/a-route-of-tomorrow").status_code == 401
    assert _asks("POST", "/api/a-route-of-tomorrow", body=["not", "an", "object"]).status_code == 401


def test_a_token_with_a_password_beside_it_is_judged_by_the_token(monkeypatch):
    monkeypatch.setattr(egeria_auth, "get_request_token", lambda: _token("erinoverview", ends_in=-60))
    assert _asks("POST", "/api/x", body={"user_id": "peterprofile", "user_pwd": "own"}).status_code == 401


def _declared(portal):
    """(method, path) of every route a Portal's handlers declare."""
    out = set()
    for f in portal.glob("*.py"):
        tree = ast.parse(f.read_text())
        prefix = ""
        for n in ast.walk(tree):
            if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "APIRouter":
                prefix = next((k.value.value for k in n.keywords if k.arg == "prefix"), "")
        for n in ast.walk(tree):
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for d in n.decorator_list:
                    if isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and d.args \
                            and isinstance(d.args[0], ast.Constant):
                        who = getattr(d.func.value, "id", "")
                        out.add((d.func.attr.upper(), (prefix if who == "router" else "") + str(d.args[0].value)))
    return out


def test_every_exception_is_a_route_of_a_portal_and_gives_its_reason():
    if len(PORTALS) < 2:
        pytest.skip("only one Portal in this checkout")
    declared = _declared(PORTALS[0]) | _declared(PORTALS[1])
    assert [r for r in psi.NO_EGERIA_CHANGE if r not in declared] == []
    assert all(why.strip() for why in psi.NO_EGERIA_CHANGE.values())


# ── the token route ─────────────────────────────────────────────────────────────

@pytest.fixture
def minted(monkeypatch):
    """POST /api/egeria-token with an Egeria that gives everyone a token."""
    import pyegeria
    import tech_catalog_handler
    from fastapi import FastAPI

    class Fake:
        def __init__(self, user_id=None, **_):
            self.user = user_id

        async def _async_create_egeria_bearer_token(self):
            return _token(self.user or "portal")
    monkeypatch.setattr(pyegeria, "AssetMaker", Fake)
    monkeypatch.setenv("EGERIA_USER", "portal")
    app = FastAPI()
    app.include_router(tech_catalog_handler.router)
    return TestClient(app)


def test_a_token_given_for_no_password_is_nobodys_sign_in(minted):
    r = minted.post("/api/egeria-token", json={})
    assert r.status_code == 200, r.text
    assert not psi._own_token(r.json()["token"])


def test_a_token_given_for_a_password_is_the_persons(minted):
    r = minted.post("/api/egeria-token", json={"user_id": "peterprofile", "password": "own"})
    assert r.status_code == 200, r.text
    assert psi._own_token(r.json()["token"])


def test_a_portal_token_is_forgotten_when_it_ends():
    psi.note_portal_token(_token("portal", ends_in=-5))
    psi.note_portal_token(_token("portal2"))
    assert len(psi._PORTAL_TOKENS) == 1


def test_a_portal_token_is_still_known_after_a_restart(monkeypatch):
    token = _token("portal")
    psi.note_portal_token(token)
    monkeypatch.setattr(psi, "_PORTAL_TOKENS", {})        # a new run of the Portal
    assert not psi._own_token(token)
    psi.note_portal_token(_token("portal2"))              # and noting another keeps it
    monkeypatch.setattr(psi, "_PORTAL_TOKENS", {})
    assert not psi._own_token(token)
    assert token not in psi._store().read_text()          # only its hash


@pytest.mark.parametrize("text", ["", "[]", "{broken"])
def test_a_list_that_cannot_be_read_stops_nobody(text):
    psi._store().parent.mkdir(parents=True, exist_ok=True)
    psi._store().write_text(text)
    assert psi._own_token(_token("peterprofile"))
    psi.note_portal_token(_token("portal"))
    assert not psi._own_token(_token("portal"))
