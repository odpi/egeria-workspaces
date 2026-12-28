# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the ODPi Egeria project.
"""Links from The Catalog to the Resource Locator, and what the Resource Locator says when Egeria refuses a change.

Runs the pages' own functions under node, for quickstart and freshstart. Skipped without node."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
pytestmark = [pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed"),
              pytest.mark.parametrize("stack", ["quickstart", "freshstart"])]

_RAW = "HTTP Code: 403 OPEN-METADATA-SECURITY-403-020 User someone is not authorized"
_HELPERS = r"""
var slots = [], at = 0;
function useState(v) { var i = at++; if (!(i in slots)) slots[i] = v; return [slots[i], function(x) { slots[i] = x; }]; }
function useEffect() {}
function el(tag, props) {
  var kids = Array.prototype.slice.call(arguments, 2);
  return typeof tag === 'function' ? tag(props || {}) : { tag: tag, props: props || {}, kids: kids };
}
var React = { createElement: el };
function find(n, test) {
  if (Array.isArray(n)) { for (var i = 0; i < n.length; i++) { var f = find(n[i], test); if (f) return f; } return null; }
  if (!n || !n.tag) return null;
  return test(n) ? n : find(n.kids, test);
}
function text(n) { return Array.isArray(n) ? n.map(text).join('') : n && n.tag ? text(n.kids) : (n || '') + ''; }
function button(tree, label) { return find(tree, function(n) { return n.tag === 'button' && text(n) === label; }); }
"""


def _page(stack: str, name: str) -> str:
    return (ROOT / "compose-configs" / f"egeria-{stack}" / "PyegeriaWebHandler" / name).read_text(encoding="utf-8")


def _fn(page: str, name: str) -> str:
    start = page.index(f"function {name}(")
    return page[start:page.index("\n}\n", start) + 3]


def _node(*parts: str):
    out = subprocess.run(["node", "-e", "\n".join((_HELPERS, *parts))], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout.strip().splitlines()[-1])


# ── The Resource Locator: a refused change ──────────────────────────────────

def _locator(stack: str, *names: str) -> list:
    page = _page(stack, "resource-browser.html")
    return [_fn(page, n) for n in ("refusedWords", "ChangeError", *names)]


def _save_fails(stack: str, error: str) -> dict:
    return _node(*_locator(stack, "EditableText"), f"""
var ERR = {error};
function draw() {{ at = 0; return EditableText({{ value: 'old', canWrite: true, what: 'this description', onSave: function() {{ return Promise.reject(ERR); }} }}); }}
button(draw(), 'Edit').props.onClick();
button(draw(), 'Save').props.onClick();
setTimeout(function() {{
  var e = find(draw(), function(n) {{ return n.props.className === 'rb-err'; }}), d = find(e, function(n) {{ return n.tag === 'details'; }});
  console.log(JSON.stringify({{ said: text(e.kids[0]), details: d ? text(d) : '' }}));
}}, 20);""")


@pytest.mark.parametrize("error", [
    "Object.assign(new Error(RAW), { status: 403 })", "new Error(RAW)"])
def test_a_refused_description_is_said_in_plain_words_with_egerias_text_under_details(stack, error):
    got = _save_fails(stack, error.replace("RAW", json.dumps(_RAW)))
    assert got == {"said": "You don\u2019t have permission to change this description.", "details": "Details" + _RAW}


def test_any_other_failure_is_said_as_it_is(stack):
    assert _save_fails(stack, "Object.assign(new Error('Egeria did not respond in time'), { status: 504 })") == {
        "said": "Egeria did not respond in time", "details": ""}


def test_a_refused_meaning_is_said_in_plain_words(stack):
    got = _node(*_locator(stack, "MeaningCard"), f"""
var hasMeanings = function() {{ return true; }}, Card = 'card', MeaningChips = 'chips', TermPicker = 'picker';
var assignMeaning = function() {{ return Promise.reject(Object.assign(new Error({json.dumps(_RAW)}), {{ status: 403 }})); }};
function draw() {{ at = 0; return MeaningCard({{ res: {{ guid: 'g', canWrite: true }}, meanings: {{ data: {{ meanings: [] }}, reload: function() {{}} }}, creds: {{}} }}); }}
button(draw(), '+ Propose a meaning').props.onClick();
find(draw(), function(n) {{ return n.tag === 'picker'; }}).props.onPick({{ guid: 't' }});
setTimeout(function() {{
  console.log(JSON.stringify(text(find(draw(), function(n) {{ return n.props.className === 'rb-err'; }}).kids[0])));
}}, 20);""")
    assert got == "You don\u2019t have permission to propose a meaning here."


def test_an_error_keeps_the_answers_status(stack):
    got = _node(_fn(_page(stack, "resource-browser.html"), "getJson"), """
function egeriaFetch() { return Promise.resolve({ ok: false, status: 403, json: function() { return Promise.resolve({ detail: 'no' }); } }); }
getJson('/x').catch(function(e) { console.log(JSON.stringify([e.message, e.status])); });""")
    assert got == ["no", 403]


# ── The Catalog: the same item in the Resource Locator ──────────────────────

@pytest.mark.parametrize("item, linked", [
    ({"typeName": "FileFolder"}, True),
    ({"typeName": "CSVFile", "superTypeNames": ["DataFile", "DataStore", "Asset"]}, True),
    ({"typeName": "RelationalDatabase", "superTypeNames": ["Database", "DataStore", "Asset"]}, True),
    ({"typeName": "RelationalTable"}, True),
    ({"typeName": "TabularDataSet", "superTypeNames": ["DataSet", "Asset"]}, True),
    ({"typeName": "SurveyReport", "superTypeNames": ["Asset"]}, False),
    ({"typeName": "RelationalColumn"}, False),
])
def test_the_catalog_links_data_items_to_their_resource_locator_page(stack, item, linked):
    page = _page(stack, "tech-catalog.html")
    types = page[page.index("var LOCATOR_TYPES"):].splitlines()[0]
    got = _node(types, _fn(page, "locatorHref"), _fn(page, "LocatorLink"),
                f"var a = LocatorLink({{ item: {json.dumps({**item, 'guid': 'g 1'})} }}); console.log(JSON.stringify(a && [a.props.href, text(a)]));")
    assert got == (["/resource-locator?guid=g%201", "Meaning, tags and notes in the Resource Locator \u2197"] if linked else None)


def test_the_link_is_on_an_items_page_and_on_a_schemas_tables(stack):
    page = _page(stack, "tech-catalog.html")
    assert "React.createElement(LocatorLink, { item: item })" in _fn(page, "AssetDetail")
    assert "React.createElement(LocatorLink, { item: a, short: true })" in _fn(page, "SchemaRow")


def test_the_locators_link_to_the_catalog_looks_like_a_link(stack):
    page = _page(stack, "resource-browser.html")
    rule = page[page.index(".rb-detail {"):].splitlines()[0]
    assert "color: var(--accent)" in rule and "text-decoration: underline" in rule
