"""
SPDX-License-Identifier: Apache-2.0
Copyright Contributors to the ODPi Egeria project.

My Egeria opens as the persona picked in the Portal: POST /api/my-egeria/handover gives the browser a one-time
ticket, and My Egeria's server redeems it at /api/my-egeria/redeem. The password goes only to that server.
"""
import json
import sys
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
    app = FastAPI()
    app.include_router(handler.router)
    yield TestClient(app)
    handler._tickets.clear()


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
