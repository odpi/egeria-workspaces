# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the ODPi Egeria project.
"""The Audit page's "change account status" sends Egeria a UserAccountRequestBody, in quickstart and freshstart.

It used to send the bare account. Egeria ignores fields it doesn't know, so it read a request with no account in it and
nobody's status could be changed. Uses pyegeria's own SecurityOfficer with its HTTP call captured; no platform."""
import importlib.util
import json
import sys
from pathlib import Path

import pytest
from fastapi import HTTPException

REPO = Path(__file__).resolve().parents[1]
ACCOUNT = {"class": "OpenMetadataUserAccount", "userId": "person", "userName": "A Person",
           "userAccountStatus": "AVAILABLE", "securityRoles": ["reader"], "securityGroups": ["editors", "staff"]}


class _Answer:
    def __init__(self, body):
        self._body = body

    def json(self):
        return self._body


@pytest.fixture(params=["egeria-quickstart", "egeria-freshstart"])
def audit(request, monkeypatch):
    folder = REPO / "compose-configs" / request.param / "PyegeriaWebHandler"
    monkeypatch.syspath_prepend(str(folder))
    spec = importlib.util.spec_from_file_location(f"audit_{request.param[7:]}", folder / "audit_handler.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setitem(sys.modules, "demo_feedback_handler", None)   # no admin gate in this test
    monkeypatch.setenv("EGERIA_USER", "portal")
    return module


def _capture(audit, monkeypatch):
    from pyegeria.omvs.security_officer import SecurityOfficer
    sent = []

    async def request(method, url, payload=None, *args, **kwargs):
        if method == "GET":
            return _Answer({"userAccount": {**ACCOUNT, "userId": url.rsplit("/", 1)[1]}})
        sent.append((method, url, json.loads(payload)))
        return _Answer({})

    monkeypatch.setattr(SecurityOfficer, "check_connection", lambda self: "test")
    client = SecurityOfficer("view-server", "https://localhost:1", "admin", token="a-token")
    client._async_make_request = request
    monkeypatch.setattr(audit, "_security_officer", lambda: client)
    return sent


def _change(audit, user_id, status):
    return audit.set_user_status(None, audit._UserStatusBody(platform_guid="platform-guid", user_id=user_id, status=status))


def test_the_status_change_wraps_the_account_and_keeps_every_role_and_group(audit, monkeypatch):
    sent = _capture(audit, monkeypatch)
    _change(audit, "person", "DISABLED")

    [(method, url, body)] = sent
    assert method == "POST" and url.endswith("/platforms/platform-guid/user-accounts")
    assert body == {"class": "UserAccountRequestBody", "userAccount": {**ACCOUNT, "userAccountStatus": "DISABLED"}}


@pytest.mark.parametrize("status", ["DISABLED", "LOCKED"])
def test_the_account_the_portal_uses_stays_available(audit, monkeypatch, status):
    sent = _capture(audit, monkeypatch)
    with pytest.raises(HTTPException) as refused:
        _change(audit, "portal", status)
    assert refused.value.status_code == 409 and "Portal uses" in refused.value.detail
    assert sent == []
    _change(audit, "portal", "AVAILABLE")          # a Portal account someone else disabled can be put right here
    assert len(sent) == 1
