"""The data class page in Egeria Explorer says how the class recognises values, in quickstart and freshstart."""
import importlib.util
import json
import shutil
import subprocess
from pathlib import Path

import pytest

STACKS = Path(__file__).resolve().parents[3]
BIRTH = {"class": "DataClassProperties", "displayName": "Date of Birth", "matchPropertyNames": ["dob", "birth_date"],
         "specification": r"(19|20)\d{2}-*", "specificationDetails": {"requiresNameMatch": "true"}, "isNullable": False,
         "matchThreshold": 0, "valueRangeFrom": "1900", "units": "", "valueList": []}


@pytest.fixture(params=["quickstart", "freshstart"])
def portal(request):
    return STACKS / f"egeria-{request.param}" / "PyegeriaWebHandler"


def serialized(portal, properties):
    spec = importlib.util.spec_from_file_location("data_design_under_test", portal / "data_design_handler.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module._serialize_class({"elementHeader": {"guid": "c1", "type": {"typeName": "DataClass"}}, "properties": properties})


def test_the_answer_holds_what_egeria_holds_and_nothing_else(portal):
    got = serialized(portal, BIRTH)
    assert got["recognises"] == {
        "specification": BIRTH["specification"], "valueRangeFrom": "1900", "matchThreshold": 0, "isNullable": False,
        "matchPropertyNames": ["dob", "birth_date"], "specificationDetails": {"requiresNameMatch": "true"}}
    assert "matchCriteria" not in got, "Egeria has no such property on a data class"
    assert serialized(portal, {"displayName": "Empty"})["recognises"] == {}


def page(portal, recognises):
    """The section's text, run in node with a React that keeps text only."""
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    html = (portal / "type-explorer.html").read_text()
    code = html[html.index("var DATA_CLASS_VALUES_SHOWN"):html.index("function DataDesignView(")]
    script = """
const flat = c => c === null || c === undefined || c === false ? [] : Array.isArray(c) ? c.flatMap(flat) : [String(c)];
const React = { createElement: (t, p, ...c) => flat(c).join('|') };
""" + code + "\nconsole.log(DataClassRecognises({ recognises: " + json.dumps(recognises) + " }));"
    return subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=30).stdout.strip()


def test_the_page_shows_each_one_as_it_is(portal):
    text = page(portal, serialized(portal, BIRTH)["recognises"])
    assert text == ("How it recognises values|Specification|(19|20)\\d{2}-*|Range|1900 or more|Column names to match|dob|birth_date"
                    "|Match threshold|0|Can be empty|No|requiresNameMatch|true")
    assert "[object Object]" not in text


def test_a_long_list_says_how_many_more(portal):
    text = page(portal, {"valueList": [f"v{i}" for i in range(1250)], "valueRangeFrom": "1", "valueRangeTo": "9"})
    assert "v49|and 1,200 more" in text and "v50" not in text and "1 to 9" in text


def test_a_class_with_nothing_recorded_says_so(portal):
    assert "Egeria holds no pattern, values or names to match" in page(portal, {})


def test_the_page_uses_the_section_and_not_the_old_rows(portal):
    html = (portal / "type-explorer.html").read_text()
    assert "React.createElement(DataClassRecognises, { recognises: detail.recognises })" in html
    assert "'Match Criteria'" not in html and "'Specification Details'" not in html


def test_both_portals_have_the_same_section():
    one, two = ((STACKS / f"egeria-{s}/PyegeriaWebHandler/type-explorer.html").read_text() for s in ("quickstart", "freshstart"))
    cut = lambda h: h[h.index("var DATA_CLASS_VALUES_SHOWN"):h.index("function DataDesignView(")]  # noqa: E731
    assert cut(one) == cut(two)
