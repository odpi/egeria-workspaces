# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the ODPi Egeria project.
"""Admin can show digital accounts, enable a disabled account, and can't disable or delete the Portal's own account.

Admin listed only EMPLOYEE, CONTRACTOR and EXTERNAL accounts, so a DIGITAL account it had created could not be seen,
edited or deleted there. It had Disable but no Enable. No platform is needed: the user directory is a made-up one in a
temporary folder and Egeria's answers are stubbed."""
import asyncio

import pytest
import yaml
from fastapi import FastAPI
from fastapi.testclient import TestClient

import demo_auth_handler as dah

CALLER = dah.EGERIA_ADMIN_CALLER_ID
DIRECTORY = {"secretsCollections": {"userDirectory": {"users": {
    "person": {"userName": "A Person", "userAccountType": "EMPLOYEE", "userAccountStatus": "AVAILABLE"},
    "robot": {"userName": "A Robot", "userAccountType": "DIGITAL", "userAccountStatus": "AVAILABLE"},
    "untyped": {"userName": "No Type", "userAccountStatus": "AVAILABLE"},
    "parked": {"userName": "Parked", "userAccountType": "EMPLOYEE", "userAccountStatus": "DISABLED"},
    CALLER: {"userName": "Portal caller", "userAccountType": "DIGITAL", "userAccountStatus": "AVAILABLE"},
}, "namedLists": {}}}}


@pytest.fixture
def admin(monkeypatch, tmp_path):
    file = tmp_path / "directory.yaml"
    file.write_text(yaml.dump(DIRECTORY))
    saved, deleted = [], []

    async def fetch(target_id):
        entry = yaml.safe_load(file.read_text())["secretsCollections"]["userDirectory"]["users"][target_id]
        return {"class": "OpenMetadataUserAccount", "userId": target_id, **entry}

    async def save(body):
        saved.append(body)

    async def answer(value):
        return value

    monkeypatch.setattr(dah, "_SECRETS_PATH", file)
    monkeypatch.setattr(dah, "_SECRETS_FILE_LOCK", asyncio.Lock())
    monkeypatch.setattr(dah, "_fetch_account", fetch)
    monkeypatch.setattr(dah, "_save_account", save)
    monkeypatch.setattr(dah, "_get_platform_guid", lambda: answer("platform-guid"))
    monkeypatch.setattr(dah, "_get_admin_egeria_token", lambda: answer("a-token"))
    monkeypatch.delenv("EGERIA_USER", raising=False)
    app = FastAPI()
    app.include_router(dah.router)
    app.dependency_overrides[dah.require_admin] = lambda: dah.CurrentUser("someadmin", "admin", "Admin", "t")
    client = TestClient(app)
    client.saved, client.deleted, client.file = saved, deleted, file
    return client


def _ids(r):
    return sorted(u["userId"] for u in r.json())


def test_digital_accounts_are_left_out_by_default(admin):
    assert _ids(admin.get("/api/admin/egeria-users")) == ["parked", "person"]


def test_the_switch_shows_every_account_and_marks_the_portal_account(admin):
    users = {u["userId"]: u for u in admin.get("/api/admin/egeria-users?include_digital=true").json()}
    assert sorted(users) == sorted(["person", "robot", "untyped", "parked", CALLER])
    assert users["untyped"]["userAccountType"] == "DIGITAL"        # no type is treated as a system account
    assert users[CALLER]["protected"] is True and users["robot"]["protected"] is False


def test_enable_sets_available_and_sends_no_secrets(admin):
    r = admin.post("/api/admin/egeria-users/parked/enable")
    assert r.status_code == 200 and r.json()["status"] == "enabled"
    account = admin.saved[-1]["userAccount"]
    assert account["userAccountStatus"] == "AVAILABLE" and "secrets" not in account   # Egeria keeps the password
    users = yaml.safe_load(admin.file.read_text())["secretsCollections"]["userDirectory"]["users"]
    assert users["parked"]["userAccountStatus"] == "AVAILABLE"


@pytest.mark.parametrize("call", [
    lambda c, u: c.post(f"/api/admin/egeria-users/{u}/disable"),
    lambda c, u: c.delete(f"/api/admin/egeria-users/{u}"),
])
def test_the_portal_account_cant_be_disabled_or_deleted(admin, call):
    r = call(admin, CALLER)
    assert r.status_code == 409 and "Portal uses" in r.json()["detail"]
    assert admin.saved == []


def test_the_service_user_is_protected_too(admin, monkeypatch):
    monkeypatch.setenv("EGERIA_USER", "robot")
    assert admin.post("/api/admin/egeria-users/robot/disable").status_code == 409


def test_an_admin_cant_disable_their_own_account(admin):
    assert admin.post("/api/admin/egeria-users/someadmin/disable").status_code == 400


def test_the_page_has_the_switch_enable_and_the_digital_warning():
    page = (dah.Path(__file__).resolve().parents[1] / "demo-admin.html").read_text(encoding="utf-8")
    assert 'id="showDigital" onchange="loadEgeriaUsers()"' in page
    assert "'?include_digital=true'" in page
    assert "function enableUser(userId)" in page and "'/enable'" in page
    assert "u.protected" in page and "Portal service account" in page
    assert "DIGITAL account" in page
