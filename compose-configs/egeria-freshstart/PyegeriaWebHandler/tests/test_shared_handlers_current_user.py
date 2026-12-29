# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the ODPi Egeria project.
"""The handlers freshstart shares with quickstart call get_current_user(request, db) and read the user's id, email and
verified, as quickstart's User has them. Freshstart's get_current_user took only the request and its user had none of
those, so Favourites (and the other shared pages) failed with a 500 for a signed-in user."""
import ast
from pathlib import Path

import pytest
from starlette.requests import Request

import demo_auth_handler as dah

HERE = Path(__file__).resolve().parents[1]
SHARED = ["favorites_handler.py", "obsidian_lock_handler.py", "pyegeria_handler.py", "type_system_handler.py"]


@pytest.fixture(autouse=True)
def _jwt_secret(monkeypatch):
    import demo_config
    monkeypatch.setattr(demo_config, "JWT_SECRET", "test-only-signing-key-0123456789abcdef")


def _request(token: str) -> Request:
    return Request({"type": "http", "headers": [(b"cookie", f"demo_token={token}".encode())]})


def test_a_signed_in_user_is_read_with_the_db_argument_and_has_the_shared_fields():
    token = dah._make_jwt("someone", "admin", "Some One", "egeria-token")
    user = dah.get_current_user(_request(token), object())
    assert user is not None and user.user_id == "someone" and user.role == "admin"
    assert user.id == "someone" and user.email == "someone" and user.verified is True
    assert dah.get_current_user(_request(token)).user_id == "someone"        # the one-argument calls still work


def test_no_token_is_no_user_either_way():
    empty = Request({"type": "http", "headers": []})
    assert dah.get_current_user(empty) is None and dah.get_current_user(empty, None) is None


@pytest.mark.parametrize("name", SHARED)
def test_every_call_in_the_shared_handlers_fits_the_signature(name):
    tree = ast.parse((HERE / name).read_text(encoding="utf-8"))
    calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "get_current_user"]
    assert calls, f"{name} no longer calls get_current_user"
    for call in calls:
        assert 1 <= len(call.args) <= 2 and not call.keywords, f"{name}:{call.lineno}"
