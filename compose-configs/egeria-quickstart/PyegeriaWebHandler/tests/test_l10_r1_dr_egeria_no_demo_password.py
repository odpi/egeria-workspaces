"""
Dr.Egeria execute with no sign-in token, and the Portal not requiring sign-in, runs only with the user name and password
sent with the request. Never with the Portal's configured service password, and never a built-in one.

No live server: the token and the auth mode are replaced.
"""
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import dr_egeria_commands_handler as h  # noqa: E402


def _req(user_id=None, user_pwd=None):
    return SimpleNamespace(url=None, server=None, user_id=user_id, user_pwd=user_pwd)


@pytest.fixture(autouse=True)
def no_token_no_auth(monkeypatch):
    import egeria_auth
    monkeypatch.setattr(egeria_auth, "get_request_token", lambda: None)
    monkeypatch.setattr(h, "_auth_on", lambda: False)


@pytest.mark.parametrize("service", [None, "the-configured-service-password"])
@pytest.mark.parametrize("sent", [{}, {"user_id": "peterprofile"}, {"user_pwd": "typed-by-the-caller"}])
def test_without_a_user_and_password_it_refuses(monkeypatch, service, sent):
    monkeypatch.delenv("EGERIA_USER_PASSWORD", raising=False)
    if service:
        monkeypatch.setenv("EGERIA_USER_PASSWORD", service)
    with pytest.raises(Exception) as info:
        h.dr_egeria_identity(_req(**sent))
    assert getattr(info.value, "status_code", None) == 401
    assert info.value.detail == h.NOT_SIGNED_IN


def test_the_user_and_password_sent_are_used_as_given(monkeypatch):
    monkeypatch.delenv("EGERIA_USER_PASSWORD", raising=False)
    ident = h.dr_egeria_identity(_req("peterprofile", "typed-by-the-caller"))
    assert (ident.user_id, ident.user_pwd, ident.token) == ("peterprofile", "typed-by-the-caller", None)
