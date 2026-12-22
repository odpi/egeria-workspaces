# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the ODPi Egeria project.
"""The admin token freshstart's Portal keeps for 20 minutes is replaced when Egeria no longer accepts it.

No platform is needed: Egeria's answers are stubbed."""
import asyncio
from datetime import datetime, timedelta

import httpx
import pytest

import demo_auth_handler as dah


class Egeria:
    def __init__(self):
        self.signed_in, self.checked, self.status, self.sign_in = [], [], 200, 200

    async def token_call(self, user_id, password, new_password=None):
        self.signed_in.append((user_id, password))
        await asyncio.sleep(0.02)
        return self.sign_in, f"token-{len(self.signed_in)}"

    def answer(self, request):
        token = request.headers["authorization"].removeprefix("Bearer ")
        self.checked.append((request.method, request.url.path, token))
        status = self.status(token) if callable(self.status) and not isinstance(self.status, type) else self.status
        if isinstance(status, type):
            raise status("no answer", request=request)
        return httpx.Response(status)


@pytest.fixture
def egeria(monkeypatch):
    e, real = Egeria(), httpx.AsyncClient
    monkeypatch.setattr(dah.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(e.answer)))
    monkeypatch.setattr(dah, "_egeria_token_call", e.token_call)
    monkeypatch.setattr(dah, "_admin_token_cache", None)
    monkeypatch.setattr(dah, "_admin_token_lock", asyncio.Lock())
    monkeypatch.setattr(dah, "EGERIA_ADMIN_CALLER_ID", "caller")
    monkeypatch.setattr(dah, "EGERIA_ADMIN_CALLER_PASSWORD", "pw")
    return e


def _get(times=1):
    async def go():
        return [await dah._get_admin_egeria_token() for _ in range(times)]
    return asyncio.run(go())


def test_an_accepted_token_is_kept(egeria):
    assert _get(3) == ["token-1"] * 3
    assert egeria.signed_in == [("caller", "pw")]
    assert egeria.checked == [("GET", "/open-metadata/platform-services/server-platform/origin", "token-1")] * 2


def test_a_token_a_restarted_egeria_refuses_is_replaced(egeria):
    _get()
    egeria.status = lambda t: 401 if t == "token-1" else 200
    assert _get(2) == ["token-2"] * 2 and len(egeria.signed_in) == 2


@pytest.mark.parametrize("answer", [404, 500, 503, httpx.ConnectError, httpx.ReadTimeout])
def test_only_a_401_replaces_it(egeria, answer):
    _get()
    egeria.status = answer
    assert _get() == ["token-1"] and len(egeria.signed_in) == 1


def test_several_calls_at_once_sign_in_again_once(egeria):
    _get()
    egeria.status = lambda t: 401 if t == "token-1" else 200

    async def go():
        return await asyncio.gather(*[dah._get_admin_egeria_token() for _ in range(5)])
    assert set(asyncio.run(go())) == {"token-2"} and len(egeria.signed_in) == 2


def test_a_refused_token_is_not_handed_out_when_the_new_sign_in_fails(egeria):
    _get()
    egeria.status, egeria.sign_in = 401, 500
    with pytest.raises(dah.HTTPException) as refused:
        _get()
    assert refused.value.status_code == 502 and dah._admin_token_cache is None


def test_the_twenty_minutes_still_apply_without_a_check(egeria, monkeypatch):
    monkeypatch.setattr(dah, "_admin_token_cache", ("old", datetime.utcnow() - timedelta(seconds=1)))
    assert _get() == ["token-1"] and egeria.checked == []
