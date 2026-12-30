"""
SPDX-License-Identifier: Apache-2.0
Copyright Contributors to the ODPi Egeria project.

The owner on an information supply chain's page: an owner stored as a GUID is looked up and can be opened; an owner stored by
name is shown as text, with nothing to open. The routes run with a pretend Egeria; the page's own code runs under node with
test_e64_cards_js's stub React (skipped when node is not installed; the Portal container has none).
"""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

_DIR = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(_DIR), str(_DIR / "tests")]

import isc_handler  # noqa: E402
from test_e64_cards_js import _PRELUDE  # noqa: E402

GUID = "0f3c5d2a-1b7e-4c6d-9a88-5e2f7b1c4d90"
NAMES = ["Erin Overview", "erinoverview", "Community::Data Office", "0f3c5d2a", GUID + "-old"]


def _chain(owner, owner_type="Community"):
    header = {"guid": "isc-1", "type": {"typeName": "InformationSupplyChain", "superTypeNames": []}}
    if owner is not None:
        header["ownership"] = {"class": "ElementClassification", "classificationName": "Ownership",
                               "classificationProperties": {"owner": owner, "ownerTypeName": owner_type}}
    return {"elementHeader": header, "properties": {"displayName": "Sales", "qualifiedName": "ISC::Sales"}}


class _Egeria:
    """Answers the two calls the routes make and keeps the GUIDs that were looked up."""

    def __init__(self, owner, found=True):
        self.owner, self.found, self.asked = owner, found, []

    def find_information_supply_chains(self, **kw):
        return [_chain(self.owner)]

    def get_info_supply_chain_by_guid(self, guid, **kw):
        return _chain(self.owner)

    def get_element_by_guid(self, guid, **kw):
        self.asked.append(guid)
        if not self.found:
            raise RuntimeError("not found")
        return {"elementHeader": {"guid": guid, "type": {"typeName": "Community", "superTypeNames": ["Referenceable"]}},
                "properties": {"displayName": "Data Office"}}


def _get(monkeypatch, path, owner, found=True):
    egeria = _Egeria(owner, found)
    monkeypatch.setattr(isc_handler, "_get_manager", lambda *a, **k: egeria)
    monkeypatch.setattr(isc_handler, "_get_classifier", lambda *a, **k: egeria)
    app = FastAPI()
    app.include_router(isc_handler.router)
    r = TestClient(app).get(path)
    assert r.status_code == 200, r.text
    d = r.json()
    return (d["supply_chains"][0] if "supply_chains" in d else d)["owner"], egeria.asked


@pytest.mark.parametrize("path", ["/api/isc", "/api/isc/isc-1"])
@pytest.mark.parametrize("name", NAMES)
def test_an_owner_stored_by_name_is_text_and_is_not_looked_up(monkeypatch, path, name):
    owner, asked = _get(monkeypatch, path, name)
    assert (owner["guid"], owner["displayName"]) == ("", name)
    assert asked == []


@pytest.mark.parametrize("guid", [GUID, GUID.upper()])
def test_an_owner_stored_as_a_guid_is_looked_up(monkeypatch, guid):
    owner, asked = _get(monkeypatch, "/api/isc/isc-1", guid)
    assert asked == [guid]
    assert (owner["guid"], owner["displayName"], owner["typeName"]) == (guid, "Data Office", "Community")
    assert owner["superTypeNames"] == ["Referenceable"]


def test_a_guid_that_cannot_be_looked_up_stays_as_it_was(monkeypatch):
    owner, _ = _get(monkeypatch, "/api/isc/isc-1", GUID, found=False)
    assert (owner["guid"], owner["displayName"], owner["typeName"]) == (GUID, "", "Community")


def test_no_owner(monkeypatch):
    assert _get(monkeypatch, "/api/isc/isc-1", None) == (None, [])


# ── The page ──

def _cut(src, start, end):
    assert src.count(start) == 1, f"{start!r} is there {src.count(start)} times, not once"
    i = src.index(start)
    return src[i:src.index(end, i) + len(end)]


def _page(owner):
    """The Owner section as the page draws it: its text, buttons and links."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node not available")
    html = (_DIR / "type-explorer.html").read_text(encoding="utf-8")
    shared = (_DIR / "static" / "egeria-shared-ui.js").read_text(encoding="utf-8")
    parts = [_PRELUDE, """
React.useContext = function() { return null; };
var PersonaContext, CredContext, PurposeBadge, ListControls, listMatches = function() { return true; };
function useListControls() { return { query: '', sortKey: 'name' }; }
function useRelationshipPurposes() { return { purposeOf: function() { return null; } }; }
function relPurposeBadgeWanted() { return false; }
function listSortBy(items) { return items; }
function renderMd(s) { return s; }
function Collapsible(p) { return React.createElement('section', { title: p.title }, p.children); }
function nothing() { return null; }
var FavoriteButton = nothing, EgeriaFeedbackWidget = nothing, HeaderInfoButton = nothing, CopyJsonButton = nothing,
    AvailableMermaidDiagrams = nothing, MermaidSection = nothing, GenericPropertiesTable = nothing, ClassificationsAndRawJson = nothing,
    E64RelatedPanel = nothing, EgeriaCommentsSection = nothing;
""",
             _cut(shared, "var RelationshipUI = { Row: null };", "\n"),
             _cut(shared, "function RelatedElementRowBase(", "\n}\n"),
             _cut(shared, "var REL_SECTION_FILTER_MIN", "\n"),
             _cut(shared, "var REL_SECTION_SORTS", "\n};\n"),
             _cut(shared, "function RelationshipSection(", "\n}\n"),
             _cut(html, "function _elementIsLinkable(", "\n}\n"),
             _cut(html, "var _ACTION_CENTER_ROW_TYPES", "\n"),
             _cut(html, "function RelatedElementRow(", "\nRelationshipUI.Row = RelatedElementRow;\n"),
             _cut(html, "function ISCDetail(", "\n}\n"),
             "var chain = " + json.dumps({"guid": "isc-1", "displayName": "Sales", "owner": owner}) + ";",
             "var t = all(render(React.createElement(ISCDetail, { data: chain, detail: chain, onNavigateToElement: function() {} })), 'section')"
             ".filter(function(n) { return n.p.title === 'Owner'; });",
             "out({ sections: t.length, text: text(t), buttons: all(t, 'button').map(text), links: all(t, 'a').map(text) });"]
    r = subprocess.run([node, "-e", "\n".join(parts)], capture_output=True, text=True, timeout=20)
    assert r.returncode == 0, r.stderr
    d = json.loads(r.stdout)
    d["text"] = re.sub(r"\s+", " ", d["text"]).strip()
    return d


# Community gets a View button when it can be opened, Endpoint a link to the Tech Catalog.
@pytest.mark.parametrize("owner_type", ["Community", "Endpoint", ""])
def test_the_page_shows_a_name_with_nothing_to_open(owner_type):
    owner = isc_handler._owner_ref(_chain("Erin Overview", owner_type))
    assert _page(owner) == {"sections": 1, "text": ("Erin Overview " + owner_type).strip(), "buttons": [], "links": []}


def test_the_page_still_opens_an_owner_stored_as_a_guid(monkeypatch):
    owner, _ = _get(monkeypatch, "/api/isc/isc-1", GUID)
    assert _page(owner) == {"sections": 1, "text": "Data Office Community View →", "buttons": ["View →"], "links": []}


def test_the_page_has_no_owner_section_without_an_owner():
    assert _page(None)["sections"] == 0
