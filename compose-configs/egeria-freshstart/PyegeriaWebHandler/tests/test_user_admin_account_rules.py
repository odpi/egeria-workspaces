# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the ODPi Egeria project.
"""The Edit user form and Egeria's account rules (odpi/egeria #9513).

Since #9513 the roles and groups sent to Egeria are the complete list a person should have: a direct membership that is
missing is removed, and a missing inherited one makes Egeria refuse the save. So the form may only send a list it read
from Egeria and the admin changed, and a refusal (which arrives inside an HTTP 200 answer) must reach the admin.

No platform is needed. The user directory is a made-up one in a temporary folder."""
import asyncio
import copy
import json
import shutil
import subprocess
from pathlib import Path

import httpx
import pytest
import yaml
from fastapi import FastAPI
from fastapi.testclient import TestClient

import demo_auth_handler as dah

MODULE = Path(__file__).resolve().parents[1]
# "person" is named in stewards and in editors. editors is inside staff, so staff is inherited.
DIRECTORY = {"secretsCollections": {"userDirectory": {
    "users": {"person": {"userName": "A Person", "userAccountType": "EMPLOYEE", "securityRoles": ["reader"]}},
    "namedLists": {
        "reader": {"listTypeName": "SecurityRole"},
        "editors": {"listTypeName": "SecurityGroup", "userMembers": ["person"]},
        "stewards": {"listTypeName": "SecurityGroup", "userMembers": ["person"]},
        "staff": {"listTypeName": "SecurityGroup", "listMembers": ["editors"]},
    }}}}
ACCOUNT = {"class": "OpenMetadataUserAccount", "userId": "person", "userName": "A Person",
           "securityRoles": ["reader"], "securityGroups": ["editors", "staff", "stewards"]}
REFUSED = {"class": "VoidResponse", "relatedHTTPCode": 400,
           "exceptionErrorMessageId": "YAML-SECRETS-STORE-CONNECTOR-400-001",
           "exceptionErrorMessage": "YAML-SECRETS-STORE-CONNECTOR-400-001 The securityGroups saved for user person "
                                    "would be read back as [editors, staff] rather than the requested [editors]"}


class Portal:
    def __init__(self, monkeypatch, tmp_path):
        self.account = copy.deepcopy(ACCOUNT)
        self.get_answer = None
        self.save_answer = {"class": "VoidResponse", "relatedHTTPCode": 200}
        self.saved = []
        self.file = tmp_path / "directory.yaml"
        self.file.write_text(yaml.dump(DIRECTORY))

        def egeria(request):
            if request.method == "GET":
                return httpx.Response(200, json=self.get_answer or {"relatedHTTPCode": 200, "userAccount": self.account})
            self.saved.append(json.loads(request.content))
            return httpx.Response(200, json=self.save_answer)

        real = httpx.AsyncClient
        monkeypatch.setattr(dah.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(egeria)))
        monkeypatch.setattr(dah, "_SECRETS_PATH", self.file)
        monkeypatch.setattr(dah, "_SECRETS_FILE_LOCK", asyncio.Lock())

        async def answer(value):
            return value
        monkeypatch.setattr(dah, "_get_platform_guid", lambda: answer("platform-guid"))
        monkeypatch.setattr(dah, "_get_admin_egeria_token", lambda: answer("a-token"))
        app = FastAPI()
        app.include_router(dah.router)
        app.dependency_overrides[dah.require_admin] = lambda: dah.CurrentUser("admin", "admin", "Admin", "t")
        self.http = TestClient(app)

    def entry(self):
        return yaml.safe_load(self.file.read_text())["secretsCollections"]["userDirectory"]["users"]["person"]


@pytest.fixture
def portal(monkeypatch, tmp_path):
    return Portal(monkeypatch, tmp_path)


URL = "/api/admin/egeria-users/person"


def test_the_account_says_which_memberships_are_inherited(portal):
    account = portal.http.get(URL).json()
    assert account["securityGroups"] == ["editors", "staff", "stewards"]
    assert (account["inheritedRoles"], account["inheritedGroups"]) == ([], ["staff"])


def test_inherited_is_unknown_when_the_directory_cannot_be_read(portal):
    portal.file.unlink()
    account = portal.http.get(URL).json()
    assert account["securityGroups"] == ["editors", "staff", "stewards"]
    assert (account["inheritedRoles"], account["inheritedGroups"]) == (None, None)


def test_editing_a_name_keeps_every_role_and_group(portal):
    """Egeria is sent the lists it just returned: an Egeria before #9513 replaces the whole account."""
    assert portal.http.put(URL, json={"userName": "New Name"}).status_code == 200
    [body] = portal.saved
    assert body["class"] == "UserAccountRequestBody"
    assert body["userAccount"] == {**ACCOUNT, "userName": "New Name", "otherProperties": {}}
    assert portal.entry() == {**DIRECTORY["secretsCollections"]["userDirectory"]["users"]["person"],
                              "userName": "New Name"}


def test_changed_groups_go_to_egeria_and_not_into_the_persons_own_entry(portal):
    assert portal.http.put(URL, json={"securityGroups": ["editors", "staff"]}).status_code == 200
    assert portal.saved[0]["userAccount"]["securityGroups"] == ["editors", "staff"]
    assert portal.saved[0]["userAccount"]["securityRoles"] == ["reader"]
    assert portal.entry() == DIRECTORY["secretsCollections"]["userDirectory"]["users"]["person"]


@pytest.mark.parametrize("method, path, body", [
    ("PUT", "", {"userName": "New Name", "securityGroups": ["editors"]}), ("POST", "/disable", None),
    ("POST", "/reset-password", {"clearPassword": "a-temporary-one"})])
def test_a_refusal_inside_a_200_is_reported_and_nothing_is_written(portal, method, path, body):
    portal.save_answer = REFUSED
    before = portal.file.read_text()
    answer = portal.http.request(method, URL + path, json=body)
    assert answer.status_code == 400
    assert "can't be taken away here" in answer.json()["detail"]
    assert "read back as [editors, staff]" in answer.json()["detail"]
    assert portal.file.read_text() == before


def test_a_refused_new_user_is_not_added_to_the_list(portal):
    portal.save_answer = REFUSED
    before = portal.file.read_text()
    assert portal.http.post("/api/admin/egeria-users", json={"userId": "new", "clearPassword": "x"}).status_code == 400
    assert portal.file.read_text() == before


@pytest.mark.parametrize("answer, status, words", [
    ({"relatedHTTPCode": 500, "exceptionErrorMessage": "The user directory can't be read"}, 500, "can't be read"),
    ({"relatedHTTPCode": 200}, 404, "not found")])
def test_an_account_that_cannot_be_read_is_an_error_and_never_saved(portal, answer, status, words):
    portal.get_answer = answer
    for reply in (portal.http.get(URL), portal.http.put(URL, json={"userName": "New Name"}),
                  portal.http.post(URL + "/disable")):
        assert reply.status_code == status
        assert words in reply.json()["detail"]
    assert portal.saved == []


# ---- the page itself, under node -------------------------------------------------------------------------------

_HARNESS = r"""
const els = {};
function el(id) {
  if (!els[id]) {
    const e = { id, value: '', style: {}, classList: { add() {}, remove() {} }, boxes: [], _html: '',
      addEventListener() {}, appendChild() {}, setAttribute() {},
      querySelectorAll(q) { return q.endsWith(':checked') ? this.boxes.filter(b => b.checked) : this.boxes; } };
    Object.defineProperty(e, 'innerHTML', { get() { return e._html; }, set(h) {
      e._html = h;
      e.boxes = [...h.matchAll(/<input type="checkbox" value="([^"]*)"( checked)?( disabled)?>([^<]*)/g)]
        .map(m => ({ value: m[1], checked: !!m[2], disabled: !!m[3], label: m[4] })); } });
    Object.defineProperty(e, 'textContent', { get() { return e._html; }, set(t) { e._html = t; e.boxes = []; } });
    els[id] = e;
  }
  return els[id];
}
globalThis.window = globalThis; globalThis.location = {};
globalThis.document = { getElementById: el, querySelectorAll: () => [], querySelector: () => null,
  addEventListener() {}, createElement: () => el('new' + Math.random()) };
globalThis.setInterval = () => 0;
const sent = [], waiting = [];
globalThis.fetch = (url, o) => {
  if (o && o.method === 'PUT') { sent.push(JSON.parse(o.body)); return Promise.resolve({ ok: true, json: async () => ({}) }); }
  if (url.startsWith('/api/admin/egeria-users/')) return new Promise(r => waiting.push((ok, d) => r({ ok, json: async () => d })));
  return new Promise(() => {});
};
const settle = () => new Promise(r => setImmediate(r));
const tick = (id, v, on) => { el(id).boxes.find(b => b.value === v).checked = on; };
"""
_LISTED = {"userId": "person", "userName": "A Person", "securityRoles": ["reader"], "securityGroups": []}
_FULL = {**{k: ACCOUNT[k] for k in ("userId", "userName", "securityRoles", "securityGroups")},
         "inheritedRoles": [], "inheritedGroups": ["staff"],
         "otherProperties": {"defaultZones": "general", "publishZones": ""}}


def _page(steps):
    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    script = (MODULE / "demo-admin.html").read_text().rsplit("<script>", 1)[1].split("</script>")[0]
    run = (f"{_HARNESS}\n{script}\nconst LISTED={json.dumps(_LISTED)}, FULL={json.dumps(_FULL)};\n"
           "_roles=[{qualifiedName:'reader'}];\n"
           "_groups=[{qualifiedName:'editors'},{qualifiedName:'staff'},{qualifiedName:'other'}];\n"
           f"(async()=>{{ openEditModal(LISTED); {steps}\n"
           "console.log(JSON.stringify({sent, groups: el('mGroups').boxes, message: el('modalMsg').textContent})); })();")
    out = subprocess.run(["node", "-e", run], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr[-2000:]
    return json.loads(out.stdout.strip().splitlines()[-1])


def test_the_form_shows_groups_held_through_a_named_list():
    """stewards isn't in the Portal's own list of groups; it is still shown, or saving would drop it."""
    groups = {g["value"]: g for g in _page("waiting[0](true, FULL); await settle();")["groups"]}
    assert {n for n, g in groups.items() if g["checked"]} == {"editors", "staff", "stewards"}
    assert [n for n, g in groups.items() if g["disabled"]] == ["staff"]
    assert groups["staff"]["label"] == "staff (inherited)"


def test_the_form_sends_no_roles_or_groups_when_only_a_name_changes():
    [body] = _page("waiting[0](true, FULL); await settle(); el('mUserName').value='New Name'; saveUser();")["sent"]
    assert body == {"userName": "New Name", "defaultZones": ["general"], "publishZones": []}


def test_the_form_sends_the_rest_of_the_list_when_a_group_is_removed():
    [body] = _page("waiting[0](true, FULL); await settle(); tick('mGroups','stewards',false); saveUser();")["sent"]
    assert sorted(body["securityGroups"]) == ["editors", "staff"]
    assert "securityRoles" not in body


@pytest.mark.parametrize("read", ["waiting[0](false, {detail: 'Egeria said no.'}); await settle();", ""])
def test_the_form_sends_no_lists_when_the_account_was_not_read(read):
    """Failed, or not answered yet when the admin presses Save. Zones aren't known either."""
    page = _page(read + "el('mUserName').value='New Name'; saveUser();")
    assert page["sent"] == [{"userName": "New Name"}]
    assert page["groups"] == []
    assert not read or "can't be changed now" in page["message"] and "Egeria said no." in page["message"]


def test_a_late_answer_for_another_person_does_not_fill_the_form():
    page = _page("closeModal(); openEditModal({userId:'second', userName:'Second'}); waiting[0](true, FULL);"
                 " await settle(); saveUser();")
    assert page["groups"] == []
    assert page["sent"] == [{"userName": "Second"}]
