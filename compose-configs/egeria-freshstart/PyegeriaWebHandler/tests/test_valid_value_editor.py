# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the ODPi Egeria project.
"""Editing reference data lists: who may, what is sent to Egeria, and what is refused. `Fake` merges as Egeria was seen to:
it replaces the whole additionalProperties map, ignores an empty one, and returns a list's entries in no order."""
import base64
import copy
import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import egeria_auth
import valid_value_editor_handler as ed

ROOT = "/api/valid-value-editor"
OURS = {"originCategory": "LOCAL_COHORT", "homeMetadataCollectionName": "qs-metadata-store"}
PACK = {"originCategory": "CONTENT_PACK", "homeMetadataCollectionName": "Coco Combination"}


class EgeriaError(Exception):
    def __init__(self, code):
        super().__init__("https://platform.example:9443 internal detail")
        self.related_http_code = code


class Fake:
    def __init__(self):
        self.elements, self.links, self.sent, self.fail, self.acting_as = {}, [], [], {}, None
        self.add("list", "ReferenceDataSet", qualifiedName="ReferenceDataSet::Colours", displayName="Colours")
        for n, guid in enumerate(("c", "a", "b")):
            self.add(guid, "ReferenceDataValue", qualifiedName=f"v::{guid}", displayName=guid.upper(), preferredValue=guid,
                     contentStatus="ACTIVE", ordinal="abc".index(guid) + 1, additionalProperties={"keep": "me"})
            self.links.append(["list", guid, "abc".index(guid) + 1, OURS])

    def add(self, guid, kind, origin=OURS, **props):
        self.elements[guid] = {"elementHeader": {"guid": guid, "type": {"typeName": kind}, "origin": origin,
                                                 "versions": {"version": 1, "createdBy": "erin"}}, "properties": props}

    def _call(self, name, *args):
        if name in self.fail:
            raise self.fail[name]
        self.sent.append((name, *copy.deepcopy(args)))

    def props(self, guid):
        return self.elements[guid]["properties"]

    def read(self, guid):
        if "read" in self.fail:
            raise self.fail["read"]
        if guid not in self.elements:
            raise EgeriaError("404")
        found = copy.deepcopy(self.elements[guid])
        found["validValueMembers"] = [
            {"relationshipHeader": {"guid": f"link-{e}", "origin": origin}, "relationshipProperties": {"ordinal": o},
             "relatedElement": copy.deepcopy(self.elements[e])} for g, e, o, origin in self.links if g == guid]
        return found

    def named(self, name):
        if "named" in self.fail:
            raise self.fail["named"]
        return next((g for g in self.elements if self.props(g).get("qualifiedName") == name), "")

    def create(self, properties):
        self._call("create", properties)
        guid = f"new{len(self.elements)}"
        self.add(guid, properties["class"].removesuffix("Properties"), **{k: v for k, v in properties.items() if k != "class"})
        return guid

    def update(self, guid, properties):
        self._call("update", guid, properties)
        self.props(guid).update({k: v for k, v in properties.items() if v != {}})
        self.elements[guid]["elementHeader"]["versions"].update(version=self.elements[guid]["elementHeader"]["versions"]["version"] + 1)

    def link(self, list_guid, entry_guid, ordinal):
        self._call("link", list_guid, entry_guid, ordinal)
        self.links.insert(0, [list_guid, entry_guid, ordinal, OURS])

    def number_link(self, link_guid, ordinal):
        self._call("number_link", link_guid, ordinal)
        next(x for x in self.links if f"link-{x[1]}" == link_guid)[2] = ordinal

    def remove_new(self, guid):
        self._call("remove_new", guid)
        del self.elements[guid]


def token_for(user):
    body = base64.urlsafe_b64encode(json.dumps({"sub": user}).encode()).decode().rstrip("=")
    return f"h.{body}.s"


@pytest.fixture
def egeria(monkeypatch):
    fake = Fake()

    def connect(caller):
        fake.acting_as = caller.user or "service"
        return fake
    monkeypatch.setattr(ed, "Egeria", connect)
    monkeypatch.setattr(ed.signed_in, "_is_portal_admin", lambda request, caller: caller.user == "admin")
    monkeypatch.delenv("EGERIA_LIST_EDITORS", raising=False)
    return fake


@pytest.fixture
def api(egeria):
    app = FastAPI()
    app.add_middleware(egeria_auth.EgeriaTokenMiddleware)
    app.include_router(ed.router)
    client = TestClient(app)
    client.headers["X-Egeria-Token"] = token_for("admin")
    return client


def change(api, guid, **fields):
    return api.put(f"{ROOT}/elements/{guid}", json={"version": 1, **fields})


WRITES = [("post", "/lists", {"displayName": "New"}), ("post", "/lists/list/entries", {"preferredValue": "d"}),
          ("put", "/elements/a", {"version": 1, "description": "x"}),
          ("put", "/lists/list/order", {"seen": ["a", "b", "c"], "wanted": ["c", "b", "a"]})]


# ── Who may ───────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("method, path, body", WRITES)
@pytest.mark.parametrize("user, editors, status", [
    ("admin", "", 200), ("nina", "tom, nina ,", 200), ("peter", "tom,nina", 403), ("peter", "", 403), ("", "nina", 401),
    ("", "", 401), ("nin", "nina", 403)])
def test_every_write_asks_who_it_is(egeria, api, monkeypatch, method, path, body, user, editors, status):
    monkeypatch.setenv("EGERIA_LIST_EDITORS", editors)
    api.headers.pop("X-Egeria-Token")
    r = api.request(method, ROOT + path, json=body, headers={"X-Egeria-Token": token_for(user)} if user else {})
    assert r.status_code == status, r.text
    assert bool(egeria.sent) == (status == 200)
    if status == 200:
        assert egeria.acting_as == user                     # never the Portal's configured user


def test_a_user_named_by_the_page_is_not_who_is_asking(egeria, api):
    api.headers["X-Egeria-Token"] = token_for("peter")
    assert api.put(f"{ROOT}/elements/a?user_id=admin", json={"version": 1, "description": "x"}).status_code == 403
    assert change(api, "a", description="x", user_id="admin").status_code == 422 and egeria.sent == []


def test_every_write_route_is_covered_above():
    paths = {(m.lower(), r.path) for r in ed.router.routes for m in r.methods if m != "GET"}
    assert len(paths) == len(WRITES) and not any(m == "delete" for m, _ in paths)


def test_everyone_can_read_and_is_told_what_they_may_do(egeria, api):
    mine = api.get(f"{ROOT}/lists/list").json()
    assert mine["canAdd"] and mine["canOrder"] and all(e["canEdit"] for e in mine["entries"])
    assert api.get(f"{ROOT}/access").json() == {"signedIn": True, "canCreate": True}
    del api.headers["X-Egeria-Token"]
    seen = api.get(f"{ROOT}/lists/list").json()
    assert not seen["canAdd"] and not seen["canOrder"] and not any(e["canEdit"] for e in seen["entries"])
    assert [e["guid"] for e in seen["entries"]] == ["a", "b", "c"]
    assert api.get(f"{ROOT}/access").json() == {"signedIn": False, "canCreate": False}


# ── Reading ───────────────────────────────────────────────────────────────────

def test_the_order_is_the_links_number_then_the_entrys_then_the_name(egeria, api):
    egeria.links = [["list", "c", None, OURS], ["list", "b", None, OURS], ["list", "a", 9, OURS]]
    egeria.props("c")["ordinal"], egeria.props("b")["ordinal"] = 5, 5
    assert [e["guid"] for e in api.get(f"{ROOT}/lists/list").json()["entries"]] == ["a", "b", "c"]
    del egeria.props("b")["ordinal"]
    assert [e["guid"] for e in api.get(f"{ROOT}/lists/list").json()["entries"]] == ["a", "c", "b"]


@pytest.mark.parametrize("origin, words", [(PACK, "From a content pack: Coco Combination"), ({}, "Not made here"),
                                           ({"originCategory": "SOMETHING_NEW"}, "Not made here")])
def test_what_was_not_made_here_is_view_only(egeria, api, origin, words):
    for element in egeria.elements.values():
        element["elementHeader"]["origin"] = origin
    seen = api.get(f"{ROOT}/lists/list").json()
    assert seen["list"]["source"] == words and not seen["list"]["canEdit"] and not seen["canAdd"] and not seen["canOrder"]
    came_from = "a content pack" if origin == PACK else "another server"
    assert seen["note"] == f"This list came from {came_from}, so it can't be changed here. To make your own, use New list."
    assert change(api, "a", description="x").status_code == 403
    assert api.post(f"{ROOT}/lists/list/entries", json={"preferredValue": "d"}).status_code == 403
    assert api.put(f"{ROOT}/lists/list/order", json={"seen": ["a", "b", "c"], "wanted": ["c", "b", "a"]}).status_code == 403
    assert egeria.sent == []
    del api.headers["X-Egeria-Token"]                               # someone who may not edit is told only where it came from
    seen = api.get(f"{ROOT}/lists/list").json()
    assert seen["note"] == "" and seen["list"]["source"] == words


def test_no_status_is_shown_as_none_and_a_leftover_reason_only_on_a_retired_entry(egeria, api):
    del egeria.props("a")["contentStatus"]
    egeria.props("a")["additionalProperties"] = {"retiredReason": "old"}
    egeria.props("b").update(contentStatus="DEPRECATED", additionalProperties={"retiredReason": "too pale"})
    a, b, _ = api.get(f"{ROOT}/lists/list").json()["entries"]
    assert (a["contentStatus"], a["retired"], a["retiredReason"]) == ("", False, "")
    assert (b["retired"], b["retiredReason"]) == (True, "too pale")


# ── Changing one ──────────────────────────────────────────────────────────────

def test_only_what_changed_is_sent(egeria, api):
    r = change(api, "a", displayName="A", description=" bright ", scope="")
    assert r.json()["saved"] == ["description"] and r.json()["element"]["description"] == "bright"
    assert egeria.sent == [("update", "a", {"description": "bright"})]


def test_a_change_that_changes_nothing_writes_nothing(egeria, api):
    r = change(api, "a", displayName="A", contentStatus="ACTIVE")
    assert r.status_code == 200 and r.json()["saved"] == [] and egeria.sent == []


def test_a_text_can_be_cleared_but_not_the_name_or_the_value(egeria, api):
    egeria.props("a")["description"] = "bright"
    assert change(api, "a", description="").json()["element"]["description"] == ""
    assert egeria.sent == [("update", "a", {"description": ""})]
    for field in ("displayName", "preferredValue"):
        assert change(api, "b", **{field: "  "}).status_code == 400
    assert len(egeria.sent) == 1


def test_somebody_elses_change_is_not_saved_over(egeria, api):
    egeria.elements["a"]["elementHeader"]["versions"].update(version=2, updatedBy="tom")
    r = change(api, "a", description="x")
    assert r.status_code == 409 and "changed by tom after you opened it" in r.json()["detail"] and egeria.sent == []


def test_retiring_needs_a_reason_and_keeps_the_other_details(egeria, api):
    assert change(api, "a", contentStatus="DEPRECATED").status_code == 400
    assert change(api, "a", contentStatus="DEPRECATED", retiredReason=" ").status_code == 400
    assert egeria.sent == []
    e = change(api, "a", contentStatus="DEPRECATED", retiredReason="use b").json()["element"]
    assert e["retired"] and e["retiredReason"] == "use b"
    assert egeria.props("a")["additionalProperties"] == {"keep": "me", "retiredReason": "use b"}


@pytest.mark.parametrize("others, left", [({"keep": "me"}, {"keep": "me"}), ({}, {"retiredReason": ""})])
def test_making_it_active_again_takes_the_reason_away(egeria, api, others, left):
    egeria.props("a").update(contentStatus="DEPRECATED", additionalProperties={**others, "retiredReason": "why"})
    e = change(api, "a", contentStatus="ACTIVE").json()["element"]
    assert not e["retired"] and e["retiredReason"] == "" and egeria.props("a")["additionalProperties"] == left


def test_editing_a_retired_entry_leaves_its_reason(egeria, api):
    egeria.props("a").update(contentStatus="DEPRECATED", additionalProperties={"retiredReason": "why"})
    assert change(api, "a", description="x").json()["saved"] == ["description"]
    egeria.props("b").update(contentStatus="DEPRECATED")         # retired elsewhere, without a reason
    assert change(api, "b", description="x").status_code == 200


def test_a_reason_without_retiring_and_an_unknown_status_are_refused(egeria, api):
    assert change(api, "a", retiredReason="why").status_code == 400
    assert change(api, "a", contentStatus="OBSOLETE").status_code == 400 and egeria.sent == []


def test_a_change_egeria_did_not_keep_is_not_called_saved(egeria, api, monkeypatch):
    monkeypatch.setattr(egeria, "update", lambda guid, props: None)
    r = change(api, "a", description="x")
    assert r.status_code == 502 and "still shows the old description" in r.json()["detail"]


def test_other_kinds_of_element_are_refused(egeria, api):
    egeria.add("term", "GlossaryTerm", displayName="t")
    assert change(api, "term", description="x").status_code == 400
    assert api.post(f"{ROOT}/lists/a/entries", json={"preferredValue": "d"}).status_code == 400 and egeria.sent == []


# ── New ones ──────────────────────────────────────────────────────────────────

def test_a_new_entry_is_a_draft_at_the_end(egeria, api):
    r = api.post(f"{ROOT}/lists/list/entries", json={"preferredValue": " d ", "description": "fourth"})
    new = r.json()["entries"][-1]
    assert (new["preferredValue"], new["displayName"], new["contentStatus"], new["linkOrdinal"], new["ordinal"]) == ("d", "d", "DRAFT", 4, 4)
    assert new["qualifiedName"] == "ReferenceDataValue::Colours::d" and "isCaseSensitive" not in egeria.sent[0][1]


def test_a_value_or_name_that_exists_is_not_added_twice(egeria, api):
    assert api.post(f"{ROOT}/lists/list/entries", json={"preferredValue": "a"}).status_code == 409
    egeria.add("x", "ReferenceDataValue", qualifiedName="ReferenceDataValue::Colours::d")
    assert api.post(f"{ROOT}/lists/list/entries", json={"preferredValue": "d"}).status_code == 409
    assert api.post(f"{ROOT}/lists", json={"displayName": "Colours"}).status_code == 409
    assert api.post(f"{ROOT}/lists", json={"displayName": " "}).status_code == 400 and egeria.sent == []


def test_an_entry_that_cant_be_put_in_the_list_is_taken_back(egeria, api):
    egeria.fail["link"] = EgeriaError("500")
    r = api.post(f"{ROOT}/lists/list/entries", json={"preferredValue": "d"})
    assert r.status_code == 502 and [s[0] for s in egeria.sent] == ["create", "remove_new"] and len(egeria.elements) == 4
    egeria.fail["remove_new"] = EgeriaError("500")
    r = api.post(f"{ROOT}/lists/list/entries", json={"preferredValue": "d"})
    assert "ReferenceDataValue::Colours::d" in r.json()["detail"] and "didn't put it in the list" in r.json()["detail"]


def test_a_new_list(egeria, api):
    made = api.post(f"{ROOT}/lists", json={"displayName": "Sizes"}).json()
    assert made["list"]["qualifiedName"] == "ReferenceDataSet::Sizes" and made["entries"] == [] and made["canAdd"]


# ── Order ─────────────────────────────────────────────────────────────────────

def order(api, wanted, seen=("a", "b", "c")):
    return api.put(f"{ROOT}/lists/list/order", json={"seen": list(seen), "wanted": list(wanted)})


def test_a_new_order_writes_both_numbers_only_where_they_change(egeria, api):
    r = order(api, "acb")
    assert [(e["guid"], e["linkOrdinal"], e["ordinal"]) for e in r.json()["entries"]] == [("a", 1, 1), ("c", 2, 2), ("b", 3, 3)]
    assert egeria.sent == [("number_link", "link-c", 2), ("update", "c", {"ordinal": 2}),
                           ("number_link", "link-b", 3), ("update", "b", {"ordinal": 3})]


def test_an_order_for_another_list_than_the_one_seen_is_refused(egeria, api):
    egeria.links[0][2] = 0                                        # somebody moved c to the front
    assert order(api, "bac").status_code == 409
    for wanted in ("ab", "abca", "abd"):
        assert order(api, wanted).status_code == 400
    assert egeria.sent == []


def test_an_order_that_failed_half_way_says_so(egeria, api):
    egeria.fail["update"] = EgeriaError("500")
    r = order(api, "cab")
    assert r.status_code == 502 and "Part of the new order may be saved" in r.json()["detail"]


# ── Failures ──────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("code, status", [("401", 401), ("403", 403), ("404", 404), ("500", 502)])
def test_a_refusal_by_egeria_is_shown_without_internals(egeria, api, code, status):
    egeria.fail.update(read=EgeriaError(code), named=EgeriaError(code))
    answers = [api.get(f"{ROOT}/lists/list")] + [api.request(m, ROOT + p, json=b) for m, p, b in WRITES]
    for r in answers:
        assert r.status_code == status and r.json()["detail"].startswith("Couldn't ") and "platform.example" not in r.text
    assert egeria.sent == []


# ── The allowed values of a property ──────────────────────────────────────────

NAME = "Egeria:ValidMetadataValue:"


def a_property(egeria, origin=OURS, kind="string", name="shade", tail=None):
    egeria.add("prop", "ValidMetadataValue", origin, qualifiedName=tail or f"{NAME}:{name}-", identifier=name, scope="Ecosystem")
    for n, (guid, value, for_type) in enumerate((("v1", "1", ""), ("v2", "2", "Paint")), 1):
        egeria.add(guid, "ValidMetadataValue", OURS, qualifiedName=f"{NAME}{for_type}:{name}-({value})", identifier=name,
                   displayName=value, preferredValue=value, dataType=kind, scope="Ecosystem")
        egeria.links.append(["prop", guid, n, OURS])


def test_a_property_is_read_by_its_name(api, egeria):
    a_property(egeria)
    got = api.get(f"{ROOT}/properties/shade").json()
    assert got["property"] == "shade" and got["canAdd"] and got["canOrder"] and not got["list"]["canEdit"]
    assert [(e["preferredValue"], e["forType"], e["canEdit"]) for e in got["entries"]] == [("1", "", True), ("2", "Paint", True)]
    answer = api.get(f"{ROOT}/properties/nothing")
    assert answer.status_code == 404 and "Egeria has no list of values for the property nothing." in answer.json()["detail"]


def test_a_new_value_is_what_egeria_writes_itself_but_a_draft(api, egeria):
    a_property(egeria)
    answer = api.post(f"{ROOT}/lists/prop/entries", json={"preferredValue": "3", "displayName": "Three", "forType": "Paint"})
    assert answer.status_code == 200 and [e["preferredValue"] for e in answer.json()["entries"]] == ["1", "2", "3"]
    assert egeria.sent[0] == ("create", {
        "class": "ValidMetadataValueProperties", "qualifiedName": f"{NAME}Paint:shade-(3)", "identifier": "shade", "usage": "Paint",
        "category": "Valid Metadata Values", "dataType": "string", "scope": "Ecosystem", "contentStatus": "DRAFT", "ordinal": 3,
        "preferredValue": "3", "displayName": "Three"})
    assert egeria.sent[1][:2] == ("link", "prop")


def test_the_same_value_may_be_there_for_another_type_only(api, egeria):
    a_property(egeria)
    add = lambda **body: api.post(f"{ROOT}/lists/prop/entries", json=body).status_code  # noqa: E731
    assert add(preferredValue="1") == 409 and add(preferredValue="2", forType="Paint") == 409 and not egeria.sent
    assert add(preferredValue="1", forType="Paint") == 200


@pytest.mark.parametrize("body", [{"preferredValue": "x"}, {"preferredValue": "3", "forType": "a:b"}, {"preferredValue": "3", "scope": "s"}])
def test_a_value_that_cant_be_one_is_refused(api, egeria, body):
    a_property(egeria, kind="int")
    assert api.post(f"{ROOT}/lists/prop/entries", json=body).status_code == 400 and not egeria.sent


def test_a_packs_property_gets_new_values_but_no_other_order_and_the_key_of_a_map_gets_none(api, egeria):
    a_property(egeria, PACK)
    got = api.get(f"{ROOT}/properties/shade").json()
    assert got["canAdd"] and not got["canOrder"] and got["entries"][0]["canEdit"] and got["note"] == ""
    assert api.post(f"{ROOT}/lists/prop/entries", json={"preferredValue": "3"}).status_code == 200
    assert api.put(f"{ROOT}/lists/prop/order", json={"seen": ["v1"], "wanted": ["v1"]}).status_code == 403
    egeria.sent.clear()
    a_property(egeria, tail=f"{NAME}:additionalProperties--shade--")
    assert api.post(f"{ROOT}/lists/prop/entries", json={"preferredValue": "4"}).status_code == 400 and not egeria.sent


@pytest.mark.parametrize("fields, status", [({"description": "d"}, 200), ({"contentStatus": "DEPRECATED", "retiredReason": "r"}, 200),
                                            ({"preferredValue": "9"}, 400), ({"scope": "s"}, 400), ({"usage": "Other"}, 400)])
def test_a_saved_value_and_its_type_stay(api, egeria, fields, status):
    a_property(egeria)
    assert change(api, "v1", **fields).status_code == status and bool(egeria.sent) == (status == 200)


def test_the_property_itself_isnt_changed(api, egeria):
    a_property(egeria)
    assert change(api, "prop", description="x").status_code == 400 and not egeria.sent


def test_a_propertys_values_are_put_in_order(api, egeria):
    a_property(egeria)
    got = api.put(f"{ROOT}/lists/prop/order", json={"seen": ["v1", "v2"], "wanted": ["v2", "v1"]}).json()
    assert [e["guid"] for e in got["entries"]] == ["v2", "v1"]


def test_an_entry_of_a_list_has_no_type(api, egeria):
    assert api.post(f"{ROOT}/lists/list/entries", json={"preferredValue": "d", "forType": "Paint"}).status_code == 400


def test_beside_values_without_a_number_a_new_one_gets_none(api, egeria):
    a_property(egeria)
    for link in egeria.links:
        link[2] = None if link[0] == "prop" else link[2]
    entries = api.post(f"{ROOT}/lists/prop/entries", json={"preferredValue": "3"}).json()["entries"]
    assert [e["preferredValue"] for e in entries] == ["1", "2", "3"]        # with a number, 3 would come first
    assert "ordinal" not in egeria.sent[0][1] and egeria.sent[1][3] is None


def test_an_editor_is_told_why_another_servers_property_gets_no_new_values(api, egeria):
    a_property(egeria, {"originCategory": "EXTERNAL_SOURCE"})
    assert api.post(f"{ROOT}/lists/prop/entries", json={"preferredValue": "3"}).status_code == 403
    assert "new values can't be added here" in api.get(f"{ROOT}/properties/shade").json()["note"]
    assert api.get(f"{ROOT}/properties/shade", headers={"X-Egeria-Token": token_for("peter")}).json()["note"] == ""
    assert api.get(f"{ROOT}/lists/list").json()["note"] == ""
