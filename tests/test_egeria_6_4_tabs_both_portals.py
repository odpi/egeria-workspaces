"""Decisions (Egeria Explorer), Configuration Values, and Models and Runs (The Catalog) are the same in both Portals.

Each environment has its own type-explorer.html and tech-catalog.html, which differ on purpose elsewhere, so the pages can't be
mirrored whole (compose-configs/shared-portal-files.txt). These tests compare the pieces of the pages that make up the three tabs.
They also compare the Reference Data view and its buttons, and the owner on a supply chain's page.
The server modules and the tests that run the cards are in that list, so they are already kept identical.

Fix a failure by making the same change in the other environment's page.
"""
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
APPS = {e: ROOT / "compose-configs" / f"egeria-{e}" / "PyegeriaWebHandler" for e in ("quickstart", "freshstart")}
PAGES = {e: {p: (d / p).read_text(encoding="utf-8") for p in ("type-explorer.html", "tech-catalog.html", "pyegeria_handler.py")}
         for e, d in APPS.items()}
NAV = {e: json.loads((d / "static" / "type-nav-map.json").read_text(encoding="utf-8")) for e, d in APPS.items()}

# (page, what it is, where it starts, where it ends)
PIECES = [
    ("type-explorer.html", "the Decisions view and card", "// ── Egeria 6.4: Decisions", "navGuid: navGuid, onNavigateToElement: onNavigateToElement });\n}\n"),
    ("type-explorer.html", "the redirect of old links to The Catalog", "// ── Sections that moved to The Catalog", "// ── App ──"),
    ("type-explorer.html", "the Decisions tile", "    section: 'decisions',\n", "  },\n"),
    ("type-explorer.html", "the Decisions menu entry", "            { id: 'decisions',", "\n"),
    ("type-explorer.html", "opening a decision", "  const [decisionsNavGuid, setDecisionsNavGuid]", "  }, []);\n"),
    ("type-explorer.html", "the Decisions section", "      : section === 'decisions'\n", "\n      : "),
    ("type-explorer.html", "which types a row can link to", "  if (item.typeName === 'Decision' ||", "  // "),
    ("type-explorer.html", "links from other cards", "    if (typeName === 'Decision' ||", "    // ValidValueDefinition"),
    ("type-explorer.html", "links from data design", "    // Egeria 6.4 (odpi/egeria#9463): routed through", "  };"),
    ("type-explorer.html", "the small buttons", "    .btn-sm { display", "cursor: default; }"),
    ("type-explorer.html", "the small buttons in the light theme", "    :root.light .btn-sm ", "\n"),
    ("type-explorer.html", "the Reference Data view", "function ReferenceDataView(", "\n}\n"),
    ("type-explorer.html", "the owner of a supply chain", "    // An owner stored by name has no guid", "RelatedElementRowBase }),\n"),
    ("tech-catalog.html", "the cards and their lists", "// ── Configuration Values and Models and Runs (moved here", "var SECTION_TABS = {"),
    ("tech-catalog.html", "the tabs of each section", "  'data-values': [\n", "  surveys: [\n"),
    ("tech-catalog.html", "showing a tab", "          : CATALOG_E64_TAB_CFG[currentTab.id]\n", "          : null)"),
    ("tech-catalog.html", "the tiles", "  { id: 'analytics-models', icon:", "];"),
    ("tech-catalog.html", "the group on the home page", "    key: 'models',\n", "];"),
    ("tech-catalog.html", "a link that opens the Model runs tab", "function catalogInitialNavTarget(", "\n}\n"),
    ("tech-catalog.html", "links from a card", "  function navigateToElementFromCard(item) {", "\n  }\n"),
]


def _piece(env, page, start, end):
    src = PAGES[env][page]
    assert src.count(start) == 1, f"{env} {page}: {start.strip()!r} is there {src.count(start)} times, not once"
    i = src.index(start)
    j = src.find(end, i + len(start))
    assert j > 0, f"{env} {page}: no {end.strip()!r} after {start.strip()!r}"
    return src[i:j]


@pytest.mark.parametrize("page,what,start,end", PIECES, ids=[p[1] for p in PIECES])
def test_the_piece_is_the_same_in_both_portals(page, what, start, end):
    q, f = (_piece(e, page, start, end) for e in ("quickstart", "freshstart"))
    assert q.strip()
    assert q == f, f"{what} ({page}) differs between quickstart and freshstart"


@pytest.mark.parametrize("env", sorted(APPS))
def test_the_portal_has_the_sections_and_routes(env):
    explorer, catalog, app = (PAGES[env][p] for p in ("type-explorer.html", "tech-catalog.html", "pyegeria_handler.py"))
    assert "'governance','decisions'" in explorer or "'statements-of-applicability','decisions'" in explorer   # #decisions opens it
    assert explorer.count("'decisions','naming-vocabulary'") == 2                 # ... and the menu shows where you are
    assert "'decisions': 'Decisions'," in explorer
    assert "onNavigateToDecision" in explorer[explorer.index("const onNavigateToElement = useCallback("):].split("  }, [", 1)[1].split("]", 1)[0]
    assert "'data-values','analytics-models']);" in catalog                       # #data-values and #analytics-models open
    assert "onNavigateToElement: navigateToElementFromCard" in catalog
    assert "catalogInitialNavTarget(window.location.search, window.location.hash)" in catalog
    for module in ("e64_handler", "analytics_models_handler"):
        alias = re.search(rf"^from {module} import router as (\w+)$", app, re.M)
        assert alias and f"app.include_router({alias.group(1)})" in app, f"{env}: {module} is not served"


@pytest.mark.parametrize("type_name", ["Decision", "DataValue", "LiteralDataValue", "DeployedAnalyticsModel", "AnalyticsModelRun"])
def test_the_type_opens_in_the_same_place_in_both_portals(type_name):
    assert NAV["quickstart"][type_name] == NAV["freshstart"][type_name]


def _cards(src):
    """{function: number of 6.4 panels} for each function that shows an element's comments."""
    out = {}
    for m in re.finditer(r"^function (\w+)\(.*?(?=^(?:async )?function \w+\()", src, re.M | re.S):
        if "React.createElement(EgeriaCommentsSection, { guid: " in m.group(0):
            out[m.group(1)] = m.group(0).count("React.createElement(E64RelatedPanel, { guid: ")
    return out


@pytest.mark.parametrize("page", ["type-explorer.html", "tech-catalog.html"])
def test_a_card_that_both_portals_have_shows_its_6_4_links_in_both(page):
    q, f = _cards(PAGES["quickstart"][page]), _cards(PAGES["freshstart"][page])
    assert len(f) >= (15 if page == "type-explorer.html" else 3)
    assert {c: q[c] for c in f if c in q} == {c: f[c] for c in f if c in q}


@pytest.mark.parametrize("env", sorted(APPS))
def test_an_empty_list_names_a_command_whose_template_is_there(env):
    hints = re.findall(r"empty: '(No [^\n]*?)', Detail:", PAGES[env]["type-explorer.html"] + PAGES[env]["tech-catalog.html"])
    assert len(hints) == 4
    for hint in hints:
        m = re.search(r"run the Dr\.Egeria command (Create [\w ]+)\. .* open Dr\. Egeria and look in ([\w ]+)\.$", hint)
        assert m, hint
        command, family = m.groups()
        for level in ("basic", "advanced"):
            t = ROOT / "templates" / level / family / (command.replace(" ", "_") + ".md")
            assert t.is_file() and f"\n## {command}\n" in t.read_text(encoding="utf-8"), t
