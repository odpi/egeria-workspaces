# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the ODPi Egeria project.
"""A new account's first sign-in leads to the change-password form.

New accounts (and reset ones) are CREDENTIALS_EXPIRED. With the right password, Egeria's /api/token refuses them with
"Credentials expired for user: <id>." (LoginController, since its March 2026 change); the Portal only looked for the
status name, so it said "Invalid user ID or password" and the person could never choose a new password. A wrong
password must still be a plain refusal. The replies below are the shapes Egeria returns."""
import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import demo_auth_handler as dah


def _reply(message):
    return json.dumps({"class": "FFDCResponseBase", "relatedHTTPCode": 401,
                       "exceptionClassName": "org.springframework.security.authentication.AuthenticationServiceException",
                       "exceptionErrorMessage": message})


EXPIRED = _reply("Credentials expired for user: newperson.")
WRONG_PASSWORD = _reply("User authentication failed for user: newperson - Bad credentials")


@pytest.fixture
def login(monkeypatch):
    def run(status, text):
        async def token_call(user_id, password, new_password=None):
            return status, text
        monkeypatch.setattr(dah, "_egeria_token_call", token_call)
        app = FastAPI()
        app.state.limiter = dah.limiter
        app.include_router(dah.router)
        return TestClient(app).post("/api/auth/login", json={"user_id": "newperson", "password": "PLACEHOLDER"})
    return run


def test_expired_credentials_lead_to_the_change_password_form(login):
    r = login(401, EXPIRED)
    assert r.status_code == 403 and r.json() == {"credentials_expired": True, "user_id": "newperson"}


def test_the_older_status_name_still_counts(login):
    assert login(401, _reply("CREDENTIALS_EXPIRED")).status_code == 403


def test_a_wrong_password_is_a_plain_refusal(login):
    r = login(401, WRONG_PASSWORD)
    assert r.status_code == 401 and "credentials_expired" not in r.text


def test_the_login_page_shows_the_form_on_that_answer():
    page = (dah.Path(__file__).resolve().parents[1] / "demo-login.html").read_text(encoding="utf-8")
    assert "res.status === 403 && res.data.credentials_expired" in page


def test_a_user_id_containing_the_phrase_changes_nothing(login):
    reply = _reply("User authentication failed for user: Credentials expired for user - Bad credentials")
    assert login(401, reply).status_code == 401


def test_a_reply_that_is_not_json_is_a_plain_refusal(login):
    assert login(401, "Credentials expired for user: newperson.").status_code == 401
