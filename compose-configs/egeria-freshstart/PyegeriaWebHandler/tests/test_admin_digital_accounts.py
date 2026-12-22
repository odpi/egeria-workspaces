# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the ODPi Egeria project.
"""Admin can show digital accounts, enable a disabled account, and can't disable, delete or reset the password of the
Portal's own account.

Admin listed only EMPLOYEE, CONTRACTOR and EXTERNAL accounts, so a DIGITAL account it had created could not be seen,
edited or deleted there. It had Disable but no Enable. No platform is needed: the user directory is a made-up one in a
temporary folder and Egeria's answers are stubbed."""
import asyncio
import json
import shutil
import subprocess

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
    lambda c, u: c.post(f"/api/admin/egeria-users/{u}/reset-password", json={"clearPassword": "temporary-1"}),
])
def test_the_portal_account_cant_be_disabled_deleted_or_reset(admin, call):
    before = admin.file.read_text()
    r = call(admin, CALLER)
    assert r.status_code == 409 and "Portal uses" in r.json()["detail"]
    assert admin.saved == [] and admin.file.read_text() == before


def test_a_refused_reset_says_how_to_change_the_password(admin):
    detail = admin.post(f"/api/admin/egeria-users/{CALLER}/reset-password", json={"clearPassword": "x"}).json()["detail"]
    login = (dah.Path(__file__).resolve().parents[1] / "demo-login.html").read_text(encoding="utf-8")
    assert "Set new password" in detail and ">Set new password<" in login      # the way it names exists
    assert "EGERIA_ADMIN_CALLER_PASSWORD" in detail


@pytest.mark.parametrize("user", ["person", "robot"])
def test_other_accounts_can_still_be_reset(admin, user):
    r = admin.post(f"/api/admin/egeria-users/{user}/reset-password", json={"clearPassword": "temporary-1"})
    assert r.status_code == 200 and r.json()["status"] == "password_reset"
    account = admin.saved[-1]["userAccount"]
    assert account["userAccountStatus"] == "CREDENTIALS_EXPIRED"
    assert account["secrets"] == {"clearPassword": "temporary-1"}


def test_the_service_user_is_protected_too(admin, monkeypatch):
    monkeypatch.setenv("EGERIA_USER", "robot")
    assert admin.post("/api/admin/egeria-users/robot/disable").status_code == 409
    assert admin.post("/api/admin/egeria-users/robot/reset-password", json={"clearPassword": "x"}).status_code == 409


def test_an_admin_cant_disable_their_own_account(admin):
    assert admin.post("/api/admin/egeria-users/someadmin/disable").status_code == 400


def test_the_page_has_the_switch_enable_and_the_digital_warning():
    page = (dah.Path(__file__).resolve().parents[1] / "demo-admin.html").read_text(encoding="utf-8")
    assert 'id="showDigital" onchange="loadEgeriaUsers()"' in page
    assert "'?include_digital=true'" in page
    assert "function enableUser(userId)" in page and "'/enable'" in page
    assert "u.protected" in page and "Portal service account" in page
    assert "DIGITAL account" in page


# The page's own script, run under node with a stand-in document.
_PAGE = r"""
const els = {}, calls = [], asked = [];
const el = id => els[id] || (els[id] = { id, value: '', style: {}, innerHTML: '', textContent: '',
  classList: { add() {}, remove() {} }, addEventListener() {}, appendChild() {}, setAttribute() {}, querySelectorAll: () => [] });
globalThis.window = globalThis; globalThis.location = {};
globalThis.document = { getElementById: el, querySelectorAll: () => [], querySelector: () => null,
  addEventListener() {}, createElement: () => el('new' + Math.random()) };
globalThis.setInterval = () => 0;
let agree = false;
globalThis.confirm = m => { asked.push(m); return agree; };
globalThis.prompt = () => 'temporary-1';
globalThis.fetch = (url, o) => {
  if (o && o.method === 'POST') { calls.push(url); return Promise.resolve({ ok: true, json: async () => ({ status: 'password_reset' }) }); }
  if (url.startsWith('/api/admin/egeria-users')) return Promise.resolve({ ok: true, json: async () => USERS });
  return new Promise(() => {});
};
"""
_CHECK = r"""
;(async () => {
  loadEgeriaUsers();
  await new Promise(r => setTimeout(r, 20));
  const rows = el('egeriaUsersBody').innerHTML.split('<tr>').slice(1);
  const resets = rows.map(r => (r.match(/openResetModal\(([^)]*)\)/) || [null, null])[1]);
  openResetModal('robot', true); const refused = [calls.length, asked.length];
  agree = true; openResetModal('robot', true); const agreed = [calls.length, asked.length];
  openResetModal('person', false); const person = [calls.length, asked.length];
  console.log(JSON.stringify({ resets, refused, agreed, person, words: asked[0] }));
  process.exit(0);
})();
"""


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_the_page_hides_reset_for_the_portal_account_and_warns_for_digital_ones(tmp_path):
    users = [{"userId": "person", "userAccountType": "EMPLOYEE", "protected": False},
             {"userId": "robot", "userAccountType": "DIGITAL", "protected": False},
             {"userId": CALLER, "userAccountType": "DIGITAL", "protected": True}]
    page = (dah.Path(__file__).resolve().parents[1] / "demo-admin.html").read_text(encoding="utf-8")
    script = max((part.split("</script>")[0] for part in page.split("<script>")[1:]), key=len)
    file = tmp_path / "page.js"
    file.write_text(f"const USERS = {json.dumps(users)};\n" + _PAGE + script + _CHECK, encoding="utf-8")
    run = subprocess.run(["node", str(file)], capture_output=True, text=True, timeout=30)
    assert run.returncode == 0, run.stderr[-1500:]
    result = json.loads(run.stdout.strip().splitlines()[-1])
    assert result["resets"] == ["&quot;person&quot;,false", "&quot;robot&quot;,true", None]
    assert result["refused"] == [0, 1]       # warned, and nothing sent when the admin says no
    assert result["agreed"] == [1, 2]
    assert result["person"] == [2, 2]        # a person's reset has no extra question
    assert "DIGITAL" in result["words"] and "connector" in result["words"]
