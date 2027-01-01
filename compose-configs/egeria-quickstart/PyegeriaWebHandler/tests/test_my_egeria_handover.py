"""
SPDX-License-Identifier: Apache-2.0
Copyright Contributors to the ODPi Egeria project.

My Egeria opens as the persona picked in the Portal: POST /api/my-egeria/handover gives the browser a one-time
ticket, and My Egeria's server redeems it at /api/my-egeria/redeem. The password goes only to that server.
On the demo, My Egeria needs a Portal sign-in and ends with it.
"""
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

_MODULE_DIR = Path(__file__).resolve().parent.parent
if str(_MODULE_DIR) not in sys.path:
    sys.path.insert(0, str(_MODULE_DIR))

import my_egeria_handler as handler  # noqa: E402
import resource_explorer_handler  # noqa: E402

PERSONAS = json.loads((_MODULE_DIR / "personas.json").read_text())
PERSONA = "erinoverview"
EDGE = {"X-Egeria-Edge": "1"}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(resource_explorer_handler, "DEMO_MODE", False)
    handler._tickets.clear()
    handler._sessions.clear()
    app = FastAPI()
    app.include_router(handler.router)
    yield TestClient(app)
    handler._tickets.clear()
    handler._sessions.clear()


def _ticket(client):
    response = client.post("/api/my-egeria/handover", json={"persona": PERSONA}, headers=EDGE)
    assert response.status_code == 200
    assert list(response.json()) == ["url"] and PERSONAS[PERSONA]["password"] not in response.text
    path, ticket = response.json()["url"].split("?handover=")
    assert path == "/my-egeria/" and len(ticket) >= 40
    return ticket


def test_a_ticket_is_redeemed_once_for_the_picked_persona(client):
    ticket = _ticket(client)
    first = client.post("/api/my-egeria/redeem", json={"ticket": ticket})
    assert first.json() == {"user_id": PERSONA, "password": PERSONAS[PERSONA]["password"]}
    assert client.post("/api/my-egeria/redeem", json={"ticket": ticket}).status_code == 404


def test_an_expired_or_made_up_ticket_is_refused(client, monkeypatch):
    ticket = _ticket(client)
    now = handler.time.monotonic()
    monkeypatch.setattr(handler.time, "monotonic", lambda: now + handler.TICKET_SECONDS + 1)
    for bad in (ticket, "made-up", ""):
        assert client.post("/api/my-egeria/redeem", json={"ticket": bad}).status_code == 404


def test_a_browser_cannot_redeem_and_does_not_use_up_the_ticket(client):
    ticket = _ticket(client)
    assert client.post("/api/my-egeria/redeem", json={"ticket": ticket}, headers=EDGE).status_code == 404
    assert client.post("/api/my-egeria/redeem", json={"ticket": ticket}).status_code == 200


def test_an_unknown_persona_gets_no_ticket(client):
    assert client.post("/api/my-egeria/handover", json={"persona": "nobody"}).status_code == 404
    assert not handler._tickets


def test_expired_tickets_are_dropped_and_their_number_is_limited(client, monkeypatch):
    monkeypatch.setattr(handler, "_MAX_TICKETS", 2)
    _ticket(client), _ticket(client)
    assert client.post("/api/my-egeria/handover", json={"persona": PERSONA}).status_code == 503
    now = handler.time.monotonic()
    monkeypatch.setattr(handler.time, "monotonic", lambda: now + handler.TICKET_SECONDS + 1)
    _ticket(client)
    assert len(handler._tickets) == 1


def test_on_the_demo_a_ticket_needs_a_signed_in_account(client, monkeypatch):
    def refuse(request):
        raise HTTPException(status_code=401, detail="Authentication required")
    monkeypatch.setattr(handler, "_require_verified_or_local", refuse)
    assert client.post("/api/my-egeria/handover", json={"persona": PERSONA}).status_code == 401
    assert not handler._tickets


@pytest.fixture
def demo(client, monkeypatch):
    """The demo Portal with two signed-in accounts: {name: that account's browser}, and the accounts that are enabled."""
    import demo_auth_gate
    import demo_auth_handler
    import jwt
    monkeypatch.setattr(demo_auth_handler, "_signing_key", lambda: "k" * 32)
    monkeypatch.setattr(handler, "_require_verified_or_local", lambda request: object())
    enabled = {"ann", "bob"}
    monkeypatch.setattr(demo_auth_gate, "_user_is_valid", lambda account: account in enabled)
    client.app.include_router(demo_auth_handler.router)
    browsers = {}
    for name in ("ann", "bob"):
        ends = datetime.now(timezone.utc) + timedelta(hours=2)
        token = jwt.encode({"sub": name, "role": "user", "exp": ends}, "k" * 32, algorithm="HS256")
        browsers[name] = TestClient(client.app, cookies={"demo_token": token})
    return browsers, enabled


def _session(client, browser):
    answer = client.post("/api/my-egeria/redeem", json={"ticket": _ticket(browser)}).json()
    assert answer["user_id"] == PERSONA
    return answer["session"]


def _lasts(client, session):
    return client.post("/api/my-egeria/redeem", json={"session": session}).status_code == 200


def test_signing_out_of_the_demo_ends_that_persons_my_egeria_only(client, demo):
    browsers, _ = demo
    ann, bob = _session(client, browsers["ann"]), _session(client, browsers["bob"])
    unused = _ticket(browsers["ann"])
    assert _lasts(client, ann) and _lasts(client, bob)
    assert browsers["ann"].post("/api/auth/logout").status_code == 200
    assert not _lasts(client, ann) and _lasts(client, bob)
    assert client.post("/api/my-egeria/redeem", json={"ticket": unused}).status_code == 404


@pytest.mark.parametrize("how", ["login", "verification link"])
def test_signing_in_over_someone_elses_sign_in_ends_their_my_egeria(client, demo, monkeypatch, how):
    import demo_auth_handler as auth
    from demo_db import get_db
    from types import SimpleNamespace
    browsers, _ = demo
    ann, bob = _session(client, browsers["ann"]), _session(client, browsers["bob"])
    carl = SimpleNamespace(id="carl", role="user", email="carl@example.com", display_name="Carl", verified=True,
                           password_hash=auth._hash("carls-password"), verify_token="v", last_login=None)
    db = SimpleNamespace(commit=lambda: None, query=lambda _: SimpleNamespace(
        filter=lambda _: SimpleNamespace(first=lambda: carl)))
    client.app.dependency_overrides[get_db] = lambda: db
    for name in ("log_event", "_send_welcome_email"):
        monkeypatch.setattr(auth, name, lambda *args, **kwargs: None)
    login = {"email": "carl@example.com", "password": "wrong"}
    if how == "login":
        assert browsers["ann"].post("/api/auth/login", json=login).status_code == 401
        assert _lasts(client, ann)   # nobody signed in
        login["password"] = "carls-password"
        assert browsers["ann"].post("/api/auth/login", json=login).status_code == 200
    else:
        assert browsers["ann"].get("/api/auth/verify/v", follow_redirects=False).status_code == 302
    assert not _lasts(client, ann) and _lasts(client, bob)


def test_my_egeria_ends_when_the_sign_in_expires_or_the_account_is_disabled(client, demo, monkeypatch):
    browsers, enabled = demo
    ann, bob = _session(client, browsers["ann"]), _session(client, browsers["bob"])
    enabled.discard("ann")
    assert not _lasts(client, ann) and _lasts(client, bob)
    later = handler.time.time() + 2 * 3600 + 1
    monkeypatch.setattr(handler.time, "time", lambda: later)
    assert not _lasts(client, bob)
    assert handler._sessions == {}


def test_a_session_keeps_neither_the_token_nor_answers_a_browser(client, demo):
    browsers, _ = demo
    session = _session(client, browsers["ann"])
    token = browsers["ann"].cookies["demo_token"]
    assert token not in repr(handler._sessions)
    assert client.post("/api/my-egeria/redeem", json={"session": session}, headers=EDGE).status_code == 404
    for body in ({}, {"session": session, "ticket": "t"}):
        assert client.post("/api/my-egeria/redeem", json=body).status_code == 422
    assert not _lasts(client, "made-up")


def test_signing_out_without_a_sign_in_ends_nothing(client, demo):
    browsers, _ = demo
    ann = _session(client, browsers["ann"])
    assert client.post("/api/auth/logout").status_code == 200
    assert _lasts(client, ann)


def test_only_the_demo_requires_a_sign_in_and_the_image_supports_it():
    folder = _MODULE_DIR.parent
    demo = (folder / "egeria-quickstart-demo.yaml").read_text()
    assert 'MY_EGERIA_SIGN_IN_URL: "/login"' in demo.split("\n  my-profile:\n")[1].split("\n\n")[0]
    assert "MY_EGERIA_SIGN_IN_URL" not in (folder / "egeria-quickstart.yaml").read_text()
    floor = (folder / "Dockerfile-my-egeria").read_text().split("PYEGERIA_VERSION=pyegeria>=")[1].split()[0]
    assert tuple(map(int, floor.split("."))) >= (6, 4, 1)


def test_the_portals_own_sign_in_rule_lets_both_calls_through():
    from person_sign_in import changes_egeria
    assert not changes_egeria("POST", "/api/my-egeria/handover")
    assert not changes_egeria("POST", "/api/my-egeria/redeem")


def test_the_demo_gate_asks_browsers_to_sign_in_but_lets_my_egeria_redeem(client):
    from demo_auth_gate import DemoAuthGateMiddleware
    ticket = _ticket(client)
    gated = TestClient(DemoAuthGateMiddleware(client.app))
    assert gated.post("/api/my-egeria/handover", json={"persona": PERSONA}, headers=EDGE).status_code == 401
    assert gated.post("/api/my-egeria/redeem", json={"ticket": ticket}, headers=EDGE).status_code == 401
    assert gated.post("/api/my-egeria/redeem", json={"ticket": ticket}).status_code == 200


def test_the_portal_opens_my_egeria_through_the_handover_page():
    page = (_MODULE_DIR / "static" / "open-my-egeria.html").read_text()
    assert "/api/my-egeria/handover" in page
    for name in ("demo-portal.html", "egeria-overview.html"):
        text = (_MODULE_DIR / name).read_text()
        assert "/static/open-my-egeria.html" in text and "'/my-egeria/'" not in text
    compose = (_MODULE_DIR.parent / "egeria-quickstart.yaml").read_text()
    assert 'MY_EGERIA_HANDOVER_URL: "http://pyegeria-web:8000/api/my-egeria/redeem"' in compose
