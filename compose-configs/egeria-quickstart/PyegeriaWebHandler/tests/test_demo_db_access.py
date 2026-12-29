"""What the Portal says when it can't use its own database: no server error, no password, no address."""
import asyncio

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

import demo_config
import demo_db_access as access

SECRET = "TheSecretValue123"
ADDRESS = "172.18.0.5"


def failed(text):
    return OperationalError("select 1", {}, Exception(
        f'connection to server at "egeria-shared-postgres" ({ADDRESS}), port 5442 failed: FATAL:  {text}'))


MISMATCH = failed('password authentication failed for user "demo_user"')
REFUSED = failed("Connection refused")


@pytest.fixture
def client():
    app = FastAPI()
    access.register(app)

    @app.get("/api/auth/me")
    @app.get("/api/favorites")
    @app.get("/portal")
    @app.get("/login")
    def route():
        raise MISMATCH
    return TestClient(app, raise_server_exceptions=False)


def test_a_missing_password_is_raised_on_use_not_on_import(monkeypatch):
    monkeypatch.setattr(demo_config, "DEMO_DB_PASSWORD", "")
    with pytest.raises(access.DemoDbNotConfigured, match="DEMO_DB_PASSWORD is not set"):
        access.demo_db_url()
    assert "DEMO_DB_PASSWORD is not set" in access.check()


def test_the_url_holds_the_password_but_does_not_print_it(monkeypatch):
    monkeypatch.setattr(demo_config, "DEMO_DB_PASSWORD", SECRET)
    url = access.demo_db_url()
    assert url.password == SECRET and SECRET not in str(url) and SECRET not in repr(url)


@pytest.mark.parametrize("exc,words", [(MISMATCH, "doesn't match"), (REFUSED, "can't reach"),
                                       (access.DemoDbNotConfigured("x"), "is not set")])
def test_the_words_name_the_problem_and_no_address(exc, words):
    said = access.describe(exc)
    assert words in said and ADDRESS not in said and "egeria-shared-postgres" not in said


def test_startup_logs_one_line_and_never_raises(monkeypatch):
    lines = []
    monkeypatch.setattr(access.logger, "error", lines.append)
    monkeypatch.setattr(demo_config, "DEMO_DB_PASSWORD", "")
    asyncio.run(access.log_state_at_startup())
    assert len(lines) == 1 and "DEMO_DB_PASSWORD is not set" in lines[0]


def test_sign_in_says_it_is_not_available(client):
    r = client.get("/api/auth/me")
    assert r.status_code == 503 and r.json()["detail"] == access.SIGN_IN_UNAVAILABLE


def test_another_api_says_so_too_without_the_address(client):
    r = client.get("/api/favorites")
    assert r.status_code == 503 and r.json()["detail"] == access.FEATURE_UNAVAILABLE and ADDRESS not in r.text


def test_a_page_goes_to_sign_in_and_the_sign_in_page_never_loops(client):
    html = {"accept": "text/html"}
    r = client.get("/portal", headers=html, follow_redirects=False)
    assert r.status_code == 302 and r.headers["location"] == "/login"
    assert client.get("/login", headers=html, follow_redirects=False).status_code == 503


def test_feedback_does_not_answer_with_the_drivers_text(monkeypatch):
    import demo_feedback_handler as fb

    def boom():
        raise MISMATCH
    monkeypatch.setattr(fb, "_get_engine", boom)
    monkeypatch.setattr(fb, "_is_admin", lambda request: True)
    app = FastAPI()
    access.register(app)
    app.include_router(fb.router)
    c = TestClient(app, raise_server_exceptions=False)
    for r in (c.get("/api/demo-feedback"), c.get("/api/demo-feedback/stats"),
              c.patch("/api/demo-feedback/x", json={"triage_status": "new"})):
        assert r.status_code == 503 and ADDRESS not in r.text


def test_the_portal_registers_the_handler():
    import pyegeria_handler
    assert all(k in pyegeria_handler.app.exception_handlers for k in access.DB_UNAVAILABLE)


def test_the_demo_gate_fails_closed_and_in_words(monkeypatch):
    import demo_auth_gate as gate

    async def boom(headers):
        raise MISMATCH
    monkeypatch.setattr(gate, "_authenticated", boom)
    app = FastAPI()
    app.add_middleware(gate.DemoAuthGateMiddleware)

    @app.get("/{path:path}")
    def anything():
        return {"reached": True}
    c = TestClient(app, raise_server_exceptions=False)
    edge = {"x-egeria-edge": "1"}
    r = c.get("/api/types/names", headers=edge)
    assert r.status_code == 503 and "reached" not in r.text and ADDRESS not in r.text
    r = c.get("/portal", headers={**edge, "accept": "text/html"}, follow_redirects=False)
    assert r.status_code == 302 and r.headers["location"] == "/login"


def test_the_reset_history_does_not_show_the_address():
    import egeria_resets_handler as resets

    def boom(limit):
        raise REFUSED
    out = resets.resets_payload(reader=boom)
    assert out["state"] == "not read" and ADDRESS not in str(out)
