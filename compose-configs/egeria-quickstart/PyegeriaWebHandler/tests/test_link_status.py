"""A link to a glossary term or a data class says its status, on columns and on the term's and class's pages, in quickstart
and freshstart. A withdrawn link is never counted as assigned; a link with no status is said once above the list."""
import importlib.util
import json
import shutil
import subprocess
from pathlib import Path

import pytest

import semantic_links as sl

STACKS = Path(__file__).resolve().parents[3]
AT = "2026-12-24T15:33:21.882+00:00"


def link(element, far, kind="DataValueAssignment", far_type="DataClass", updated_by="erin", **props):
    status = {"SemanticAssignment": "termAssignmentStatus", "DataValueAssignment": "assignmentStatus"}[kind]
    props = {status if k == "status" else k: v for k, v in props.items()}
    return {"relationshipHeader": {"type": {"typeName": kind}, "versions": {"createdBy": "x", "updatedBy": updated_by, "updateTime": AT}},
            **({"relationshipProperties": props} if props else {}),
            "end1": {"guid": element, "type": {"typeName": "RelationalColumn"}},
            "end2": {"guid": far, "type": {"typeName": far_type, "superTypeNames": ["DataValueSpecification"]}}}


class Egeria:
    def __init__(self, terms=(), classes=()):
        self.links = {"SemanticAssignment": terms, "DataValueAssignment": classes}

    def get_relationships(self, relationship_type, body, **_):
        found = self.links[relationship_type]
        if isinstance(found, Exception):
            raise found
        return list(found) if body["startFrom"] == 0 else []

    def get_element_by_guid(self, guid, **_):
        return {"elementHeader": {"type": {"typeName": "RelationalColumn"}}, "properties": {"displayName": f"name of {guid}"}}


@pytest.fixture(autouse=True)
def nothing_cached():
    sl._ASSIGN_CACHE.clear()


@pytest.mark.parametrize("status, state", [
    ("VALIDATED", "confirmed"), ("DISCOVERED", "not_confirmed"), ("PROPOSED", "not_confirmed"), ("IMPORTED", "not_confirmed"),
    ("DEPRECATED", "withdrawn"), ("OBSOLETE", "withdrawn"), ("OTHER", "other"), ("SOMETHING_NEW", "other")])
@pytest.mark.parametrize("kind", sl.LINK_TYPES)
def test_what_each_status_means(kind, status, state):
    assert sl.link_facts(link("e", "f", kind, status=status))["state"] == state


def test_the_facts_are_the_ones_recorded():
    assert sl.link_facts(link("e", "f", status="PROPOSED", confidence=0, steward="peter")) == {
        "state": "not_confirmed", "status": "PROPOSED", "confidence": 0, "steward": "peter", "by": "erin", "at": AT}
    assert sl.link_facts(link("e", "f")) == {"state": "not_recorded", "by": "erin", "at": AT}
    assert sl.link_facts({}) == {"state": "not_recorded"}


def test_only_links_to_a_data_class_are_data_classes():
    got, capped = sl.classes_for_element_guids(Egeria(classes=[link("e", "c", status="VALIDATED"), link("e", "g", far_type="DataGrain")]), {"e"})
    assert [(c["guid"], c["link"]["state"]) for c in got["e"]] == [("c", "confirmed")] and capped is False


def test_the_tree_carries_both_and_says_which_read_failed():
    tree = [{"guid": "t", "children": [{"guid": "e"}]}]
    ce = Egeria(terms=[link("e", "term", "SemanticAssignment", "GlossaryTerm")], classes=RuntimeError("no"))
    assert sl.badge_tree(lambda: ce, tree) == {"termsStatus": "complete", "classesStatus": "failed", "termsReadLimit": sl.READ_LIMIT}
    assert tree[0]["children"][0]["assignedTerms"][0]["link"]["state"] == "not_recorded"
    assert "assignedClasses" not in tree[0]["children"][0]
    ce = Egeria(classes=[link("e", "c", status="PROPOSED")])
    assert sl.badge_tree(lambda: ce, tree)["classesStatus"] == "complete"
    assert tree[0]["children"][0]["assignedClasses"][0]["displayName"] == "name of c"


def test_the_two_kinds_of_link_are_not_mixed_up_in_the_cache(monkeypatch):
    monkeypatch.setattr(sl, "_assign_cache_key", lambda *a: "someone")
    ce = Egeria(terms=[link("e", "term", "SemanticAssignment", "GlossaryTerm")], classes=[link("e", "c")])
    for _ in range(2):
        assert sl.terms_for_element_guids(ce, {"e"}, identity="i")[0]["e"][0]["guid"] == "term"
        assert sl.classes_for_element_guids(ce, {"e"}, identity="i")[0]["e"][0]["guid"] == "c"


def test_one_row_per_element_and_a_withdrawn_link_does_not_hide_one_that_counts():
    ce = Egeria(terms=[link("e", "t", "SemanticAssignment", "GlossaryTerm", status="OBSOLETE"),
                       link("e", "t", "SemanticAssignment", "GlossaryTerm", status="VALIDATED")])
    rows, _ = sl.elements_for_term_guid(ce, "t")
    assert [r["link"]["state"] for r in rows] == ["confirmed"]


@pytest.fixture(params=["quickstart", "freshstart"])
def portal(request):
    return STACKS / f"egeria-{request.param}" / "PyegeriaWebHandler"


def load(portal, name):
    spec = importlib.util.spec_from_file_location(f"{name}_{portal.parent.name.replace('-', '_')}", portal / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_terms_page_does_not_count_a_withdrawn_link(portal, monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    gh = load(portal, "glossary_handler")
    ce = Egeria(terms=[link("a", "t", "SemanticAssignment", "GlossaryTerm", status="VALIDATED"),
                       link("b", "t", "SemanticAssignment", "GlossaryTerm", status="DEPRECATED")])
    monkeypatch.setattr(gh, "_get_classification_explorer", lambda *a, **k: ce)
    app = FastAPI()
    app.include_router(gh.router)
    got = TestClient(app).get("/api/glossary/term/t/assigned-elements").json()
    assert (got["total"], len(got["physical"]) + len(got["other"]), [w["guid"] for w in got["withdrawn"]]) == (1, 1, ["b"])
    assert got["capped"] is False and got["readLimit"] == sl.READ_LIMIT


def test_the_class_page_carries_the_status_and_other_links_are_unchanged(portal):
    entry = {**link("e", "c", status="PROPOSED"), "relatedElement": {"elementHeader": {"guid": "e"}, "properties": {"displayName": "dob"}}}
    other = {"relationshipHeader": {"type": {"typeName": "DataClassComposition"}}, "relatedElement": {"elementHeader": {"guid": "x"}}}
    got = load(portal, "data_design_handler")._extract_all_rels({"assignedTo": [entry], "parts": [other]})
    assert got["assignedTo"][0]["link"]["state"] == "not_confirmed" and "link" not in got["parts"][0]


# ── the pages, in node with a React that keeps text only ──

REACT = """
var flat = function(c) { return c === null || c === undefined || c === false || c === true ? [] : Array.isArray(c) ? c.reduce(function(a, x) { return a.concat(flat(x)); }, []) : [String(c)]; };
var React = { Fragment: 'f', createElement: function(t, p) { var kids = [].slice.call(arguments, 2);
  return typeof t === 'function' && !t.stub ? flat(t(p || {})) : flat(kids); }, useState: function(v) { return [OPEN && v === false ? true : v, function() {}]; },
  useContext: function() { return null; }, useMemo: function(f) { return f(); } };
var ElementViewContext = null, stub = function() { return null; }; stub.stub = true;
var FoldTriangle = stub, ElementViewButton = stub, LocatorLink = stub, ListControls = stub, useListControls = function() { return { query: QUERY }; },
  makeResizableCols = function() { return {}; }, resizableColgroup = stub, thSortable = stub,
  listMatches = function(q, v) { return !q || JSON.stringify(v).toLowerCase().indexOf(q.toLowerCase()) >= 0; };
"""


def text(portal, expression, opened=False, query=""):
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    ui = (portal / "static/egeria-shared-ui.js").read_text()
    page = (portal / "tech-catalog.html").read_text()
    code = f"var OPEN = {json.dumps(opened)}, QUERY = {json.dumps(query)};" + REACT \
        + ui[ui.index("var _LINK_STATUS_WORDS"):ui.index("/* Reverse SemanticAssignment lookup")] \
        + page[page.index("function _flattenSchemaTree("):page.index("// SchemaPane: renders")] \
        + f"\nconsole.log(JSON.stringify(flat({expression})));"
    done = subprocess.run(["node", "-"], input=code, capture_output=True, text=True, timeout=30)
    assert done.returncode == 0, done.stderr[-1500:]
    return json.loads(done.stdout)


def facts(name, state, status="", **more):
    return {"guid": name, "displayName": name, "link": {"state": state, "status": status, **more}}


COLUMNS = [
    {"guid": "1", "displayName": "born", "assignedClasses": [facts("Date of Birth", "not_confirmed", "PROPOSED", by="peter", confidence=80)],
     "assignedTerms": [facts("Birthday", "not_recorded")]},
    {"guid": "2", "displayName": "old", "assignedClasses": [facts("Phone", "withdrawn", "OBSOLETE", by="erin")]},
    {"guid": "3", "displayName": "plain"}]


def table(**more):
    return "SchemaTable({ data: " + json.dumps({"attributes": COLUMNS, "termsStatus": "complete", "classesStatus": "complete", **more}) + " })"


def test_a_column_shows_its_data_class_and_what_is_not_confirmed(portal):
    got = text(portal, table())
    assert "🏷️ Date of Birth" in got and "not confirmed" in got and not any("Phone" in x for x in got)
    assert got.count("Status not recorded in Egeria for 1 of these 2 links.") == 1


def test_an_opened_column_says_who_when_and_how_sure_and_what_is_withdrawn(portal):
    got = text(portal, table(), opened=True)
    assert "Proposed, confidence 80%, last changed by peter" in got
    assert got.index("Withdrawn, no longer assigned") < got.index("Phone") and "Obsolete, last changed by erin" in got


def test_the_filter_finds_a_data_class_but_not_a_withdrawn_one(portal):
    assert "born" in text(portal, table(), query="date of birth") and "old" not in text(portal, table(), query="date of birth")
    assert "old" not in text(portal, table(), query="phone")
    assert "born" in text(portal, table(), query="not confirmed")


def test_a_read_that_failed_or_stopped_is_said(portal):
    got = " ".join(text(portal, table(classesStatus="failed", termsStatus="capped", termsReadLimit=5000)))
    assert "Data class badges could not be loaded; a row without a badge may still have a data class." in got
    assert "Glossary-term badges may be incomplete: the read stopped at 5,000 links." in got


@pytest.mark.parametrize("states, words", [
    (["confirmed"], None), (["not_recorded"], "Status not recorded in Egeria for this link."),
    (["not_recorded"] * 3, "Status not recorded in Egeria for these 3 links."),
    (["not_recorded", "confirmed", "withdrawn"], "Status not recorded in Egeria for 1 of these 2 links.")])
def test_the_note_is_said_once_for_the_list(portal, states, words):
    items = json.dumps([facts(f"n{i}", s) for i, s in enumerate(states)])
    assert text(portal, f"linksWithoutStatusText({items})") == ([words] if words else [])


def test_a_recorded_status_of_other_is_not_said_to_be_missing(portal):
    column = {"guid": "1", "displayName": "c", "assignedClasses": [facts("Code", "other", "OTHER", by="erin")]}
    got = text(portal, "SchemaTable({ data: " + json.dumps({"attributes": [column]}) + " })", opened=True)
    assert "Code" in got and "other" in got and not any("not recorded" in x for x in got)


def test_the_class_page_marks_its_links(portal):
    html = (portal / "type-explorer.html").read_text()
    view = html[html.index("function DataDesignView("):]
    view = view[view.index("function relSection("):view.index("function renderAllRels(")]
    assert "linksWithdrawn(linked)" in view and "LinksWithoutStatus, { items: linked }" in view and "LinkMark, { item: item }" in view
