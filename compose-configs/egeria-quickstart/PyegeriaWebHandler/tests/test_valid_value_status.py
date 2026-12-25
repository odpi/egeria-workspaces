# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the ODPi Egeria project.
"""The status of a valid value in the lookup (/api/valid-values/lookup), and what the menus make of it."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import valid_values_handler as handler
from test_egeria_feedback import HARNESS, RUN

HERE = Path(__file__).resolve().parent.parent


def element(value, status=None, type_name="", guid=None):
    props = {"preferredValue": value, "displayName": value, "qualifiedName": f"Egeria:ValidMetadataValue:{type_name}:level-({value})"}
    if status:
        props["contentStatus"] = status
    return {"elementGUID": guid or f"{type_name}{value}", "elementProperties": {"propertiesAsStrings": props}}


def lookup(monkeypatch, first, second, query="property_name=level"):
    class Manager:
        def get_valid_metadata_values(self, **_):
            return [dict(v) for v in first]

    class Expert:
        def find_metadata_elements(self, _body):
            if isinstance(second, Exception):
                raise second
            return second

    monkeypatch.setattr(handler, "_get_manager", lambda *a: Manager())
    monkeypatch.setattr(handler, "_get_expert", lambda *a: Expert())
    app = FastAPI()
    app.include_router(handler.router)
    answer = TestClient(app).get(f"/api/valid-values/lookup?{query}")
    assert answer.status_code == 200
    return answer.json()


def test_the_status_is_added_to_every_value(monkeypatch):
    got = lookup(monkeypatch, [{"preferredValue": "1"}, {"preferredValue": "2"}], [element("1", "DEPRECATED"), element("2"), element("3", "DRAFT", "Some")])
    assert [(v["preferredValue"], v.get("contentStatus", "")) for v in got["values"]] == [("1", "DEPRECATED"), ("2", ""), ("3", "DRAFT")]
    assert got["statusesRead"] is True


def test_a_value_registered_for_one_type_doesnt_give_its_status_to_the_one_for_all(monkeypatch):
    for second in ([element("1", "DEPRECATED", "Some"), element("1", "ACTIVE")], [element("1", "ACTIVE"), element("1", "DEPRECATED", "Some")]):
        assert lookup(monkeypatch, [{"preferredValue": "1"}], second)["values"][0]["contentStatus"] == "ACTIVE"


def test_a_guid_decides_when_both_have_one(monkeypatch):
    got = lookup(monkeypatch, [{"preferredValue": "1", "guid": "g1"}], [element("1", "ACTIVE", guid="g2"), element("1", "DEPRECATED", "Some", "g1")])
    assert got["values"][0]["contentStatus"] == "DEPRECATED"


def test_statuses_that_cant_be_read_are_said_and_every_value_stays(monkeypatch):
    got = lookup(monkeypatch, [{"preferredValue": "1"}], RuntimeError("down"))
    assert got["statusesRead"] is False and [v["preferredValue"] for v in got["values"]] == ["1"]
    assert lookup(monkeypatch, [], "No elements found")["statusesRead"] is True
    assert lookup(monkeypatch, [{"preferredValue": "1"}], [], "property_name=level&type_name=Some")["statusesRead"] is False


def run(js):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    src = (HERE / "static" / "egeria-shared-ui.js").read_text()
    a, z = src.index("var VALID_VALUE_OFFERED"), src.index("function classificationLevelValue(")
    done = subprocess.run([node, "-"], input=src[a:z] + js, capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


VALUES = "var vs = ['', 'ACTIVE', 'APPROVED', 'DRAFT', 'PROPOSED', 'DEPRECATED'].map(function(s, i) { return { preferredValue: i, contentStatus: s }; });"


def test_a_menu_for_setting_leaves_out_what_isnt_in_use():
    assert run(VALUES + "console.log(JSON.stringify([[], ['5']].map(function(u) { return validValuesToSet(vs, u).map(function(v) { return v.preferredValue; }); })))") \
        == [[0, 1, 2], [0, 1, 2, 5]]


def test_a_value_that_isnt_active_is_marked():
    assert run(VALUES + "console.log(JSON.stringify(vs.map(validValueMark)))") == ["", "", "", ", draft", ", proposed", ", deprecated"]


@pytest.mark.parametrize("page", ["egeria-insights.html", "type-explorer.html"])
def test_the_search_menus_mark_and_keep_every_value(page):
    text = (HERE / page).read_text()
    assert "validValueMark(v)" in text and "validValuesToSet(" not in text


def level_menu(lookup_answer, level_now=None):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    item = {"guid": "g", "classifications": [{"typeName": "Confidentiality", "properties": {"confidentialityLevel": level_now}}] if level_now else []}
    answers = [[200, {"kind": "level", "level_field": "confidentialityLevel"}], [200, {"properties": []}], [200, lookup_answer]]
    js = HARNESS + "React.useId = function() { return 'id'; };\n" + (HERE / "static" / "egeria-shared-ui.js").read_text() + f"\nvar ANSWERS = {json.dumps(answers)}, item = {json.dumps(item)};\n" + RUN + """
(async function() { var P = { items: [item], creds: { userId: 'erin' }, action: 'classify', initialClassificationName: 'confidentiality' };
draw(ClassificationModal, P); await later(); await later(); var t = draw(ClassificationModal, P);
console.log('RESULT' + JSON.stringify([find(t, function(n) { return n.type === 'option'; }).map(function(o) { return o.kids[0]; }).filter(Boolean), text(t).join(' ')])); })();"""
    done = subprocess.run([node, "-"], input=js, capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr[-1500:]
    return json.loads(done.stdout.split("RESULT")[1])


LEVELS = [{"preferredValue": "1", "displayName": "Internal", "contentStatus": ""}, {"preferredValue": "2", "displayName": "Old", "contentStatus": "DEPRECATED"}]


def test_the_level_menu_leaves_out_a_deprecated_level_unless_it_is_in_use():
    options, words = level_menu({"values": LEVELS, "statusesRead": True})
    assert "Internal (1)" in options and not any("Old" in o for o in options) and "Couldn\u2019t read" not in words
    assert "Old (2), deprecated" in level_menu({"values": LEVELS, "statusesRead": True}, 2)[0]


def test_the_level_menu_says_when_the_statuses_couldnt_be_read():
    levels = [{**v, "contentStatus": ""} for v in LEVELS]
    options, words = level_menu({"values": levels, "statusesRead": False})
    assert "Old (2)" in options and "all of them are offered" in words
    assert "Couldn\u2019t read the levels." in level_menu({"values": [], "statusesRead": False})[1]
