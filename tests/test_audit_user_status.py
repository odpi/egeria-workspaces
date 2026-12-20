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

REPO = Path(__file__).resolve().parents[1]
ACCOUNT = {"class": "OpenMetadataUserAccount", "userId": "person", "userName": "A Person",
           "userAccountStatus": "AVAILABLE", "securityRoles": ["reader"], "securityGroups": ["editors", "staff"]}


class _Answer:
    def __init__(self, body):
        self._body = body

    def json(self):
        return self._body


@pytest.mark.parametrize("stack", ["egeria-quickstart", "egeria-freshstart"])
def test_the_status_change_wraps_the_account_and_keeps_every_role_and_group(stack, monkeypatch):
    from pyegeria.omvs.security_officer import SecurityOfficer
    folder = REPO / "compose-configs" / stack / "PyegeriaWebHandler"
    monkeypatch.syspath_prepend(str(folder))
    spec = importlib.util.spec_from_file_location(f"audit_{stack[7:]}", folder / "audit_handler.py")
    audit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(audit)
    monkeypatch.setitem(sys.modules, "demo_feedback_handler", None)   # no admin gate in this test

    sent = []

    async def request(method, url, payload=None, *args, **kwargs):
        if method == "GET":
            return _Answer({"userAccount": dict(ACCOUNT)})
        sent.append((method, url, json.loads(payload)))
        return _Answer({})

    monkeypatch.setattr(SecurityOfficer, "check_connection", lambda self: "test")
    client = SecurityOfficer("view-server", "https://localhost:1", "admin", token="a-token")
    client._async_make_request = request
    monkeypatch.setattr(audit, "_security_officer", lambda: client)

    audit.set_user_status(None, audit._UserStatusBody(platform_guid="platform-guid", user_id="person", status="DISABLED"))

    [(method, url, body)] = sent
    assert method == "POST" and url.endswith("/platforms/platform-guid/user-accounts")
    assert body == {"class": "UserAccountRequestBody", "userAccount": {**ACCOUNT, "userAccountStatus": "DISABLED"}}
