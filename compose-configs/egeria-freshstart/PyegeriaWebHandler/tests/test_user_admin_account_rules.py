# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the ODPi Egeria project.
"""The Edit user form and Egeria's account rules (odpi/egeria #9513).

Since #9513 the roles and groups sent to Egeria are the complete list a person should have: a direct membership that is
missing is removed, and a missing inherited one makes Egeria refuse the save. So the form sends only what the admin
changed on an account it read from Egeria, the Portal adds what those choices bring with them, and a refusal (which
arrives inside an HTTP 200 answer) must reach the admin.

No platform is needed. The user directory is a made-up one in a temporary folder."""
import asyncio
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
# "person" is named in editors, stewards and trainees. staff contains editors, so staff is inherited; the role auditor
# contains the group stewards, so it is inherited too. reader and visitors are only in the person's own entry, and a list
# held that way brings nothing with it, so everyone (which contains visitors) isn't theirs.
USER = {"userName": "A Person", "userAccountType": "EMPLOYEE", "securityRoles": ["reader"], "securityGroups": ["visitors"]}
DIRECTORY = {"secretsCollections": {"userDirectory": {
    "users": {"person": USER},
    "namedLists": {
        "reader": {"listTypeName": "SecurityRole"},
        "auditor": {"listTypeName": "SecurityRole", "listMembers": ["stewards"]},
        "owner": {"listTypeName": "SecurityRole", "listMembers": ["owners"]},
        "editors": {"listTypeName": "SecurityGroup", "userMembers": ["person"]},
        "stewards": {"listTypeName": "SecurityGroup", "userMembers": ["person", "another"]},
        "trainees": {"listTypeName": "SecurityGroup", "userMembers": ["person"]},
        "visitors": {"listTypeName": "SecurityGroup"},
        "everyone": {"listTypeName": "SecurityGroup", "listMembers": ["visitors", "staff2"]},
        "staff": {"listTypeName": "SecurityGroup", "listMembers": ["editors", "owners"]},
        "owners": {"listTypeName": "SecurityGroup", "listMembers": ["ownersInner"]},
        "ownersInner": {"listTypeName": "SecurityGroup"},
    }}}}
ROLES, GROUPS = ["auditor", "reader"], ["editors", "staff", "stewards", "trainees", "visitors"]
ACCOUNT = {"class": "OpenMetadataUserAccount", "userId": "person", "userName": "A Person",
           "userAccountType": "EMPLOYEE", "securityRoles": ROLES, "securityGroups": GROUPS}
TYPES = {"securityRoles": "SecurityRole", "securityGroups": "SecurityGroup"}
REFUSED = {"class": "VoidResponse", "relatedHTTPCode": 400,
           "exceptionErrorMessageId": "YAML-SECRETS-STORE-CONNECTOR-400-001",
           "exceptionErrorMessage": "YAML-SECRETS-STORE-CONNECTOR-400-001 The securityGroups saved for user person "
                                    "would be read back as [editors, staff] rather than the requested [editors]"}


class Egeria:
    """YAMLSecretsStoreConnector's getUser and saveUser as of odpi/egeria #9513, on the same file as the Portal."""

    def __init__(self, file):
        self.file = file

    def read(self):
        return yaml.safe_load(self.file.read_text())["secretsCollections"]["userDirectory"]

    @staticmethod
    def effective(user, stored, field, lists):                                           # getEffectiveLists
        held = {n for n, lst in lists.items() if user in (lst.get("userMembers") or [])}
        while True:
            outer = {n for n, lst in lists.items() if held & set(lst.get("listMembers") or [])} - held
            if not outer:
                return set(stored or []) | {n for n in held if lists[n]["listTypeName"] == TYPES[field]}
            held |= outer

    def account(self, user):
        directory = self.read()
        entry = directory["users"].get(user)
        if entry is None:
            return None                                                                  # a 200 with no account
        return {"class": "OpenMetadataUserAccount", "userId": user, **{k: v for k, v in entry.items() if k != "secrets"},
                **{f: sorted(self.effective(user, entry.get(f), f, directory["namedLists"])) for f in TYPES}}

    def save(self, account):
        directory, user = self.read(), account["userId"]
        stored, lists, entry = directory["users"].get(user) or {}, directory["namedLists"], dict(account)
        if account.get("secrets") is None:
            entry["secrets"] = stored.get("secrets")
        current = {f: self.effective(user, stored.get(f), f, lists) for f in TYPES}
        for field in TYPES:                                                              # updateMemberships
            if account.get(field) is None:
                entry[field] = stored.get(field)
                continue
            asked = set(account[field])
            for name in current[field] - asked:
                if user in (lists.get(name, {}).get("userMembers") or []):
                    lists[name]["userMembers"].remove(user)
            for name in asked - current[field]:
                lists.setdefault(name, {"listTypeName": TYPES[field]}).setdefault("userMembers", []).append(user)
            entry[field] = sorted(asked & set(stored.get(field) or []))
        for field in TYPES:                                                              # validateMemberships
            if account.get(field) is not None and self.effective(user, entry[field], field, lists) != set(account[field]):
                return REFUSED
        directory["users"][user] = {k: v for k, v in entry.items() if k not in ("userId", "class") and v is not None}
        self.file.write_text(yaml.dump({"secretsCollections": {"userDirectory": directory}}))
        return {"class": "VoidResponse", "relatedHTTPCode": 200}


class Portal:
    def __init__(self, monkeypatch, tmp_path):
        self.get_answer = self.save_answer = None
        self.delete_answer = {"class": "VoidResponse", "relatedHTTPCode": 200}
        self.saved = []
        self.file = tmp_path / "directory.yaml"
        self.file.write_text(yaml.dump(DIRECTORY))
        self.egeria = Egeria(self.file)

        def egeria(request):
            if request.method == "GET":
                return httpx.Response(200, json=self.get_answer or {
                    "relatedHTTPCode": 200, "userAccount": self.egeria.account(request.url.path.rsplit("/", 1)[1])})
            if request.method == "DELETE":
                return httpx.Response(200, json=self.delete_answer)
            body = json.loads(request.content)
            self.saved.append(body)
            return httpx.Response(200, json=self.save_answer or self.egeria.save(body["userAccount"]))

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

    def lists(self, user="person"):
        account = self.egeria.account(user)
        return account["securityRoles"], account["securityGroups"]


@pytest.fixture
def portal(monkeypatch, tmp_path):
    return Portal(monkeypatch, tmp_path)


URL = "/api/admin/egeria-users/person"


def test_the_account_says_which_memberships_are_inherited(portal):
    account = portal.http.get(URL).json()
    assert (account["securityRoles"], account["securityGroups"]) == (ROLES, GROUPS)
    assert (account["inheritedRoles"], account["inheritedGroups"]) == (["auditor"], ["staff"])


def test_editing_a_name_keeps_every_role_and_group(portal):
    """Egeria is sent the lists it just returned: an Egeria before #9513 replaces the whole account."""
    assert portal.http.put(URL, json={"userName": "New Name"}).status_code == 200
    assert portal.saved == [{"class": "UserAccountRequestBody",
                             "userAccount": {**ACCOUNT, "userName": "New Name", "otherProperties": {}}}]
    assert portal.lists() == (ROLES, GROUPS)


DIRECT = ["editors", "stewards", "trainees", "visitors"]


@pytest.mark.parametrize("removed, roles, groups", [
    ("editors", ["auditor", "reader"], ["stewards", "trainees", "visitors"]),           # staff goes with it
    ("stewards", ["reader"], ["editors", "staff", "trainees", "visitors"]),             # so does the role auditor
    ("trainees", ["auditor", "reader"], ["editors", "staff", "stewards", "visitors"]),
    ("visitors", ["auditor", "reader"], ["editors", "staff", "stewards", "trainees"])])
def test_removing_a_group_takes_away_what_it_brought(portal, removed, roles, groups):
    answer = portal.http.put(URL, json={"securityGroups": [g for g in DIRECT if g != removed]})
    assert answer.status_code == 200, answer.text
    assert portal.lists() == (roles, groups)


def test_adding_a_list_that_is_inside_others_brings_those_too(portal):
    answer = portal.http.put(URL, json={"securityGroups": DIRECT + ["ownersInner"]})
    assert answer.status_code == 200, answer.text
    assert portal.lists() == (["auditor", "owner", "reader"], sorted(GROUPS + ["owners", "ownersInner"]))


def test_outer_lists_added_this_way_are_direct_and_can_be_removed_with_the_inner_one(portal):
    """saveUser makes the person a direct member of every name it is sent that they don't have yet, outer lists too, so
    the form then offers those as direct ones."""
    portal.http.put(URL, json={"securityGroups": DIRECT + ["ownersInner"]})
    account = portal.http.get(URL).json()
    assert (account["inheritedRoles"], account["inheritedGroups"]) == (["auditor"], ["staff"])
    answer = portal.http.put(URL, json={"securityRoles": ["reader"], "securityGroups": DIRECT})
    assert answer.status_code == 200, answer.text
    assert portal.lists() == (ROLES, GROUPS)


@pytest.mark.parametrize("field, held", [("securityRoles", ["reader"]), ("securityGroups", DIRECT)])
def test_every_single_removal_and_addition_is_accepted(portal, field, held):
    start = portal.file.read_text()
    known = [n for n, lst in DIRECTORY["secretsCollections"]["userDirectory"]["namedLists"].items()
             if lst["listTypeName"] == TYPES[field] and n not in ("auditor", "staff")]   # inherited: not offered
    for name in known:
        chosen = [n for n in held if n != name] if name in held else held + [name]
        answer = portal.http.put(URL, json={field: chosen})
        assert answer.status_code == 200, (name, answer.text)
        assert (name in portal.egeria.account("person")[field]) == (name not in held), name
        portal.file.write_text(start)


def test_a_direct_group_that_is_also_inherited_cannot_be_removed_on_its_own(portal):
    """Egeria would accept the save and change nothing, so the Portal says why instead."""
    directory = yaml.safe_load(portal.file.read_text())
    directory["secretsCollections"]["userDirectory"]["namedLists"]["staff"]["userMembers"] = ["person"]
    portal.file.write_text(yaml.dump(directory))
    assert portal.http.get(URL).json()["inheritedGroups"] == []
    answer = portal.http.put(URL, json={"securityGroups": DIRECT})   # staff unticked
    assert answer.status_code == 400
    assert "staff can't be removed here" in answer.json()["detail"]
    assert portal.saved == []


def test_inherited_ones_do_not_get_into_the_persons_own_entry(portal):
    portal.http.put(URL, json={"securityGroups": DIRECT + ["owners"]})
    entry = portal.egeria.read()["users"]["person"]
    assert (entry["securityRoles"], entry["securityGroups"]) == (["reader"], ["visitors"])


def test_a_new_user_in_a_list_that_is_inside_others(portal):
    answer = portal.http.post("/api/admin/egeria-users", json={
        "userId": "new", "clearPassword": "x", "securityGroups": ["owners"]})
    assert answer.status_code == 200, answer.text
    assert portal.lists("new") == (["owner"], ["owners", "staff"])


def test_without_the_named_lists_what_was_chosen_is_sent_and_egerias_refusal_shown(portal, monkeypatch):
    def unreadable():
        raise OSError("no file")
    portal.save_answer = REFUSED
    monkeypatch.setattr(dah, "_read_omsecrets", unreadable)
    account = portal.http.get(URL).json()
    assert (account["inheritedRoles"], account["inheritedGroups"]) == (None, None)
    answer = portal.http.put(URL, json={"securityGroups": ["staff", "stewards"]})
    assert answer.status_code == 400 and "read back as" in answer.json()["detail"]
    assert portal.saved[0]["userAccount"]["securityGroups"] == ["staff", "stewards"]
    assert portal.saved[0]["userAccount"]["securityRoles"] == ROLES


@pytest.mark.parametrize("method, path, body", [
    ("PUT", "", {"userName": "New Name", "securityGroups": ["trainees"]}), ("POST", "/disable", None),
    ("POST", "/reset-password", {"clearPassword": "a-temporary-one"})])
def test_a_refusal_inside_a_200_is_reported_and_nothing_is_written(portal, method, path, body):
    portal.save_answer = REFUSED
    before = portal.file.read_text()
    answer = portal.http.request(method, URL + path, json=body)
    assert answer.status_code == 400
    assert "can't be taken away on its own" in answer.json()["detail"]
    assert "read back as [editors, staff]" in answer.json()["detail"]
    assert portal.file.read_text() == before


@pytest.mark.parametrize("user, kind", [("person", "EMPLOYEE"), ("robot", "DIGITAL")])
def test_creating_a_user_never_replaces_an_existing_account(portal, user, kind):
    directory = yaml.safe_load(portal.file.read_text())
    directory["secretsCollections"]["userDirectory"]["users"]["robot"] = {"userName": "A Robot", "userAccountType": "DIGITAL"}
    portal.file.write_text(yaml.dump(directory))
    before = portal.file.read_text()
    assert portal.egeria.account(user)["userAccountType"] == kind
    answer = portal.http.post("/api/admin/egeria-users", json={"userId": user, "clearPassword": "x"})
    assert answer.status_code == 409 and "already an account" in answer.json()["detail"]
    assert portal.saved == [] and portal.file.read_text() == before


def test_the_portals_own_account_cannot_be_created_over_even_if_egeria_does_not_list_it(portal):
    answer = portal.http.post("/api/admin/egeria-users", json={"userId": dah.EGERIA_ADMIN_CALLER_ID, "clearPassword": "x"})
    assert answer.status_code == 409 and portal.saved == []


@pytest.mark.parametrize("code", [403, 404, 500])
def test_a_user_is_not_created_when_egeria_cannot_say_whether_the_id_is_taken(portal, code):
    portal.get_answer = {"relatedHTTPCode": code, "exceptionErrorMessage": "no answer"}
    assert portal.http.post("/api/admin/egeria-users", json={"userId": "new", "clearPassword": "x"}).status_code == code
    assert portal.saved == []


def test_the_whole_user_id_is_looked_up(portal):
    """An ID with characters that mean something in a URL is not cut short to another account's."""
    assert portal.http.post("/api/admin/egeria-users", json={"userId": "person?x", "clearPassword": "x"}).status_code == 200
    assert portal.saved[0]["userAccount"]["userId"] == "person?x"


@pytest.mark.parametrize("method, path, body", [
    ("DELETE", "", None), ("POST", "/disable", None), ("POST", "/reset-password", {"clearPassword": "x"})])
def test_an_id_with_url_characters_never_reaches_another_account(portal, monkeypatch, method, path, body):
    """person%3Fx is the ID "person?x", not a query on person."""
    asked = []
    real = dah._check_egeria_answer
    monkeypatch.setattr(dah, "_check_egeria_answer", lambda r, what: asked.append(r.request.url.path) or real(r, what))
    portal.http.request(method, "/api/admin/egeria-users/person%3Fx" + path, json=body)
    assert asked and all(p.endswith("/user-accounts/person?x") for p in asked)
    assert portal.saved == []


def test_a_refused_new_user_is_not_added_to_the_list(portal):
    portal.save_answer = REFUSED
    before = portal.file.read_text()
    assert portal.http.post("/api/admin/egeria-users", json={"userId": "new", "clearPassword": "x"}).status_code == 400
    assert portal.file.read_text() == before


def test_a_refused_delete_is_reported_and_the_user_stays_in_the_file(portal):
    portal.delete_answer = {"class": "VoidResponse", "relatedHTTPCode": 403,
                            "exceptionErrorMessage": "User admin is not authorized to delete accounts"}
    before = portal.file.read_text()
    answer = portal.http.delete(URL)
    assert answer.status_code == 403
    assert "refused to delete this user" in answer.json()["detail"]
    assert "not authorized to delete accounts" in answer.json()["detail"]
    assert portal.file.read_text() == before


def test_a_delete_egeria_accepts_takes_the_user_out_of_the_file(portal):
    assert portal.http.delete(URL).json() == {"userId": "person", "status": "deleted"}
    assert "person" not in portal.egeria.read()["users"]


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
      querySelectorAll(q) {
        return this.boxes.filter(b => (b.checked || !q.includes(':checked')) && !(b.disabled && q.includes(':not(:disabled)'))); } };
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
_LISTED = {"userId": "person", "userName": "A Person", "securityRoles": ["reader"], "securityGroups": ["visitors"]}
_FULL = {**{k: ACCOUNT[k] for k in ("userId", "userName", "securityRoles", "securityGroups")},
         "inheritedRoles": ["auditor"], "inheritedGroups": ["staff"],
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
    assert {n for n, g in groups.items() if g["checked"]} == set(GROUPS)
    assert [n for n, g in groups.items() if g["disabled"]] == ["staff"]
    assert groups["staff"]["label"] == "staff (inherited)"


def test_the_form_sends_no_roles_or_groups_when_only_a_name_changes():
    [body] = _page("waiting[0](true, FULL); await settle(); el('mUserName').value='New Name'; saveUser();")["sent"]
    assert body == {"userName": "New Name", "defaultZones": ["general"], "publishZones": []}


def test_the_form_sends_the_direct_choices_when_one_is_removed():
    [body] = _page("waiting[0](true, FULL); await settle(); tick('mGroups','editors',false); saveUser();")["sent"]
    assert sorted(body["securityGroups"]) == ["stewards", "trainees", "visitors"]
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


def test_the_account_list_shows_the_same_roles_and_groups_as_the_account(portal):
    """Egeria keeps a role given in Admin in its named list, not in the person's own entry."""
    row = next(u for u in portal.http.get("/api/admin/egeria-users").json() if u["userId"] == "person")
    assert (row["securityRoles"], row["securityGroups"]) == (ROLES, GROUPS)
