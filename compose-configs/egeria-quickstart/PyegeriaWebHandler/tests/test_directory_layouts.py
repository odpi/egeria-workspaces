"""Directory Layouts (The Catalog > Data Assets): the three endpoints, the findings rules and the words.

Fixtures in fixtures/directory_layouts/ are real answers from a 6.4 platform (2026-12-06): pyegeria's layout
dicts (01, 08, 09), the annotations of one folder survey (07, 13) and a SurveyReport element (10). Annotation
reuse cases (odpi/egeria#9499) are those shapes linked to more than one report.

No platform is needed: the routes run against a fake pyegeria.
"""
import asyncio
import copy
import json
import shutil
import subprocess
from pathlib import Path

import pytest

import directory_layout_handler as dlh
from fastapi import FastAPI
from fastapi.testclient import TestClient

HERE = Path(__file__).resolve().parent
MODULE = HERE.parent
FIX = HERE / "fixtures" / "directory_layouts"
FRESH = MODULE.parents[1] / "egeria-freshstart" / "PyegeriaWebHandler"


def fixture(name):
    return json.loads((FIX / name).read_text())


SHARED = fixture("08-shared-layout-with-rule.json")
BINDING = fixture("09-folder-binding-via-rule.json")
PRIVATE = fixture("01-layout-dict.json")
SURVEY = fixture("07-annotations-after-survey.json")
PROPOSAL = fixture("13-annotations-clean-run-by-survey-report.json")["by_survey_report"]
REPORT = fixture("10-survey-report-element.json")

LAYOUT_QN = SHARED["schemaType"]["qualifiedName"]
CONF = SURVEY["conformance"][0]
VIOLATIONS = SURVEY["violations"]


def report(guid, when):
    r = copy.deepcopy(REPORT)
    r["elementHeader"]["guid"] = guid
    r["properties"]["completionTime"] = when
    return r


R1 = report("report-1", "2026-12-06T20:00:00+00:00")
R2 = report("report-2", "2026-12-07T20:00:00+00:00")
R3 = report("report-3", "2026-12-08T20:00:00+00:00")


def linked(annotations, *reports):
    return {a["guid"]: list(reports) for a in annotations}


def changed(annotation, guid, **data):
    a = copy.deepcopy(annotation)
    a["guid"] = guid
    d = json.loads(a["properties"]["jsonProperties"])
    d.update(data)
    a["properties"]["jsonProperties"] = json.dumps(d)
    return a


# ── Findings on the real shapes ──────────────────────────────────────────────────────────────────────────

def test_real_survey_headline_and_each_violation_once_with_its_action():
    f = dlh.build_findings(LAYOUT_QN, [CONF], VIOLATIONS, linked([CONF, *VIOLATIONS], REPORT))
    latest = f["latest"]
    assert f["status"] == "checked"
    assert (latest["score"], latest["checkedCount"], latest["violationCount"], latest["conformingCount"]) == (66, 9, 3, 6)
    assert latest["producer"] == "folder-survey-service"
    assert latest["lastConfirmed"] == REPORT["properties"]["completionTime"]
    assert len(f["violations"]) == 3
    assert all(v["action"] for v in f["violations"])
    assert {(v["violationType"], v["path"]) for v in f["violations"]} == {
        ("UNEXPECTED_FILE", "run_2/raw.dat"), ("MISSING_REQUIRED", "run_2"), ("UNEXPECTED_FILE", "stray.txt")}
    assert not f["resolved"] and not f["history"]


def test_match_is_on_relative_path_never_the_absolute_one():
    moved = copy.deepcopy(VIOLATIONS)
    for v in moved:
        v["properties"]["offendingPath"] = "/somewhere/else/entirely"
    f = dlh.build_findings(LAYOUT_QN, [CONF], moved, linked([CONF, *moved], REPORT))
    assert all(v["action"] for v in f["violations"])


def test_no_annotation_guid_reaches_the_answer():
    f = dlh.build_findings(LAYOUT_QN, [CONF], VIOLATIONS, linked([CONF, *VIOLATIONS], REPORT))
    text = json.dumps(f)
    for a in [CONF, *VIOLATIONS]:
        assert a["guid"] not in text


def test_advisory_has_no_marker():
    f = dlh.build_findings(LAYOUT_QN, [CONF], [], linked([CONF], REPORT))
    assert len(f["violations"]) == 3 and not any(v["action"] for v in f["violations"])


def test_reused_annotation_is_dated_from_its_reports_not_its_create_time():
    f = dlh.build_findings(LAYOUT_QN, [CONF], [], linked([CONF], R2, R1))
    assert f["latest"]["found"] == R1["properties"]["completionTime"]
    assert f["latest"]["lastConfirmed"] == R2["properties"]["completionTime"]
    assert [h["same"] for h in f["history"]] == [True]


def test_changed_result_old_violations_are_resolved_and_not_open():
    clean = changed(CONF, "conf-clean", violations=[], violationCount=0)
    reports = {CONF["guid"]: [R1], "conf-clean": [R2], **linked(VIOLATIONS, R1)}
    f = dlh.build_findings(LAYOUT_QN, [CONF, clean], VIOLATIONS, reports)
    assert f["latest"]["violationCount"] == 0 and f["violations"] == []
    assert len(f["resolved"]) == 3
    assert [h["same"] for h in f["history"]] == [False]


def test_same_result_returning_after_a_different_one():
    other = changed(CONF, "conf-other", violationCount=0, violations=[])
    f = dlh.build_findings(LAYOUT_QN, [CONF, other], [], {CONF["guid"]: [R1, R3], "conf-other": [R2]})
    assert f["latest"]["violationCount"] == 3
    assert f["latest"]["found"] == R1["properties"]["completionTime"]
    assert [h["same"] for h in f["history"]] == [False, True]


# ── Absence states: none of these may read as "0 violations" ─────────────────────────────────────────────

def test_never_surveyed():
    f = dlh.build_findings(LAYOUT_QN, [], [], {})
    assert f["status"] == "not-checked" and f["latest"] is None


def test_survey_without_layout_analysis_or_a_proposal_is_not_a_check():
    f = dlh.build_findings(LAYOUT_QN, PROPOSAL["conformance"], [], linked(PROPOSAL["conformance"], R3))
    assert f["status"] == "not-checked" and f["latest"] is None


def test_findings_against_an_earlier_layout_are_history():
    f = dlh.build_findings("Other::Layout::1.0", [CONF], VIOLATIONS, linked([CONF, *VIOLATIONS], R1))
    assert f["status"] == "not-checked" and f["latest"] is None and f["violations"] == []
    assert len(f["earlierLayouts"]) == 1


def test_unreadable_report_says_not_known():
    f = dlh.build_findings(LAYOUT_QN, [CONF], VIOLATIONS, {})
    assert f["status"] == "checked"
    assert f["latest"]["lastConfirmed"] is None and f["latest"]["producer"] is None
    assert f["violationsKnown"] is False and f["resolved"] == []
    assert f["notes"]


def test_two_results_and_no_report_is_not_ordered_by_guess():
    f = dlh.build_findings(LAYOUT_QN, [CONF, changed(CONF, "conf-2", violationCount=0)], [], {})
    assert f["status"] == "order-not-known" and f["latest"] is None


def test_unparsable_json_properties():
    bad = copy.deepcopy(CONF)
    bad["properties"]["jsonProperties"] = "{not json"
    f = dlh.build_findings(LAYOUT_QN, [bad], [], linked([bad], R1))
    assert f["status"] == "unreadable" and f["latest"] is None and f["notes"]


def test_proposal_with_no_siblings_is_not_a_measured_zero():
    f = dlh.build_findings(None, PROPOSAL["conformance"], [], linked(PROPOSAL["conformance"], R1))
    assert f["status"] == "no-layout"
    assert f["proposed"]["homogeneity"] is None and f["proposed"]["template"] == "report.pdf\n"


# ── Routes against a fake pyegeria ───────────────────────────────────────────────────────────────────────

def el(guid, type_name, supers=(), **props):
    return {"elementHeader": {"guid": guid, "type": {"typeName": type_name, "superTypeNames": list(supers)}},
            "properties": {"displayName": guid, "qualifiedName": guid, **props}}


FOLDER_GUID = BINDING["binding"][0]["folderGuid"]
SCHEMA_GUID = SHARED["schemaType"]["guid"]
RULE_GUID = SHARED["rule"]["guid"]
SCHEMA_EL = el(SCHEMA_GUID, "DirectorySchemaType", qualifiedName=LAYOUT_QN)
RULE_EL = el(RULE_GUID, "LayoutStandardRule", enforcementMode="enforced", qualifiedName=SHARED["rule"]["qualifiedName"])
FOLDER_EL = el(FOLDER_GUID, "FileFolder")


class Platform:
    """What the fake platform holds."""

    def __init__(self):
        self.version = (True, "6.4-SNAPSHOT")
        self.types = True
        self.layouts = [SHARED["schemaType"]]
        self.related = {(SCHEMA_GUID, "ImplementedBy"): [RULE_EL], (RULE_GUID, "ImplementedBy"): [SCHEMA_EL],
                        (RULE_GUID, "GovernedBy"): [FOLDER_EL], (FOLDER_GUID, "GovernedBy"): [RULE_EL]}
        self.conformance, self.violations = [], []
        self.elements = {FOLDER_GUID: FOLDER_EL, SCHEMA_GUID: SCHEMA_EL}
        self.folder_layout = BINDING
        self.fail_related = False
        self.fail_relationships, self.fail_elements = set(), set()


@pytest.fixture
def platform(monkeypatch):
    p = Platform()

    class DL:
        async def async_related(self, client, guid, relationship, start_at_end=1):
            if p.fail_related or relationship in p.fail_relationships:
                raise RuntimeError("links unreadable")
            return p.related.get((guid, relationship), [])

        async def async_retrieve(self, client, path, **guids):
            guid = next(iter(guids.values()))
            if guid in p.fail_elements:
                raise RuntimeError("element unreadable")
            return p.elements.get(guid)

    class Client:
        def __init__(self, **kwargs):
            pass

    class Schema(Client):
        async def _async_find_directory_layouts(self, search, start_from=0, page_size=100):
            return p.layouts[start_from:start_from + page_size]

        async def _async_get_directory_layout(self, guid):
            return SHARED

        async def _async_get_folder_layout(self, guid):
            return p.folder_layout

    class Discovery(Client):
        async def _async_get_layout_conformance(self, guid, start_from=0, page_size=100):
            return p.conformance[start_from:start_from + page_size]

        async def _async_get_path_violations(self, guid, start_from=0, page_size=100):
            return p.violations[start_from:start_from + page_size]

    async def types_status(client):
        return p.types

    async def version(client):
        return (*p.version, "https://platform")

    async def client_async(cls, url, server):
        return cls()

    monkeypatch.setattr(dlh, "_pyegeria", lambda: {"ClassificationExplorer": Client, "SchemaMaker": Schema,
                                                   "DataDiscovery": Discovery, "dl": DL(),
                                                   "types_status": types_status})
    monkeypatch.setattr(dlh, "_client_async", client_async)
    monkeypatch.setattr(dlh.e64, "async_egeria_6_4_status", version)
    return p


@pytest.fixture(autouse=True)
def _empty_use_cache():
    dlh._use_cache.clear()
    yield
    dlh._use_cache.clear()


@pytest.fixture
def api():
    app = FastAPI()
    app.include_router(dlh.router)
    return TestClient(app)


LIST = "/api/tech-catalog/directory-layouts"
CARD = f"/api/tech-catalog/folders/{FOLDER_GUID}/layout"


def test_list_shared_layout(platform, api):
    d = api.get(LIST).json()
    row = d["items"][0]
    assert d["state"] == "read"
    assert (row["shared"], row["private"], row["enforcementMode"], row["folderCount"]) == (True, False, "enforced", 1)


def test_list_with_counts_false_answers_at_once_and_says_counting_not_zero(platform, api):
    platform.related_calls = 0
    d = api.get(LIST + "?counts=false").json()
    row = d["items"][0]
    assert d["state"] == "read" and row["displayName"]
    assert row["useRead"] is None and row["folderCount"] is None and row["ruleCount"] is None
    assert row["shared"] is None and row["private"] is None


def test_the_use_route_fills_in_one_layouts_counts(platform, api):
    row = api.get(f"{LIST}/{SCHEMA_GUID}/use").json()
    assert (row["state"], row["useRead"], row["shared"], row["folderCount"]) == ("read", True, True, 1)
    assert row["guid"] == SCHEMA_GUID


def test_the_use_route_when_links_cannot_be_read_is_not_read_never_zero(platform, api):
    platform.fail_related = True
    row = api.get(f"{LIST}/{SCHEMA_GUID}/use").json()
    assert row["useRead"] is False and row["folderCount"] is None


def test_the_use_route_says_so_before_6_4(platform, api):
    platform.version = (False, "6.3")
    assert api.get(f"{LIST}/{SCHEMA_GUID}/use").json()["state"] == "needs-6.4"


def test_use_is_remembered_briefly_and_fresh_reads_again(platform, api, monkeypatch):
    reads = []
    real = dlh._layout_use

    async def counting(reader, guid):
        reads.append(guid)
        return await real(reader, guid)
    monkeypatch.setattr(dlh, "_layout_use", counting)
    api.get(LIST); api.get(f"{LIST}/{SCHEMA_GUID}"); api.get(f"{LIST}/{SCHEMA_GUID}/use")
    assert len(reads) == 1, "the list, the layout page and its use share one read"
    api.get(LIST + "?fresh=true")
    assert len(reads) == 2
    monkeypatch.setattr(dlh, "_USE_TTL_SECONDS", 0.0)
    api.get(LIST)
    assert len(reads) == 3, "after the time is up it is read again"


def test_the_forlineage_toggle_never_shares_remembered_counts(monkeypatch):
    """A viewer who switches Promise/Memento off must not see what the toggle-on read found for 60 s, or the reverse."""
    from egeria_auth import lineage_scope
    seen = []

    async def layout_use(reader, guid):
        on = dlh.lineage_key() == "|fl"
        seen.append(on)
        return {"rules": [], "private": True, "shared": False,
                "folders": [{"guid": "f1"}, {"guid": "lineage-folder"}] if on else [{"guid": "f1"}]}
    monkeypatch.setattr(dlh, "_layout_use", layout_use)

    async def counts(on):
        with lineage_scope(on):
            use, _, remembered = await dlh._cached_use(None, ("viewer" + dlh.lineage_key(), None, None, "g"), "g")
        return len(use["folders"]), remembered
    import asyncio
    assert asyncio.run(counts(True)) == (2, False)
    assert asyncio.run(counts(False)) == (1, False), "toggle off reads again, not the toggle-on answer"
    assert asyncio.run(counts(True)) == (2, True) and asyncio.run(counts(False)) == (1, True)
    assert seen == [True, False]


def test_the_viewer_key_carries_the_lineage_key():
    import asyncio
    from egeria_auth import lineage_scope

    class Req:
        headers = {"X-Egeria-Token": "t"}
    with lineage_scope(True):
        on = dlh._viewer(Req())
    with lineage_scope(False):
        off = dlh._viewer(Req())
    assert on != off and on.endswith("|fl")


def test_the_use_route_before_6_4_still_ends_in_not_read(platform, api):
    platform.version = (False, "6.3")
    row = api.get(f"{LIST}/{SCHEMA_GUID}/use").json()
    assert row["state"] == "needs-6.4" and row["useRead"] is False and row["folderCount"] is None


def test_remembered_counts_say_when_they_were_read(platform, api):
    first = api.get(f"{LIST}/{SCHEMA_GUID}/use").json()
    second = api.get(f"{LIST}/{SCHEMA_GUID}/use").json()
    assert first["useRemembered"] is False and second["useRemembered"] is True
    assert second["useReadAt"] == first["useReadAt"] and first["useReadAt"] > 1e9


def test_remembered_counts_show_as_of_in_the_row():
    text = run_js("dlUseText({useRead: true, shared: true, private: false, ruleCount: 1, enforcementMode: 'enforced', "
                  "folderCount: 2, useRemembered: true, useReadAt: 1796864400})")
    assert "as of " in text and "remembered" in text
    assert "as of" not in run_js("dlUseText({useRead: true, shared: true, private: false, ruleCount: 1, "
                                 "enforcementMode: 'enforced', folderCount: 2, useRemembered: false, useReadAt: 1})")


def test_use_is_remembered_per_viewer(platform, api, monkeypatch):
    reads = []
    real = dlh._layout_use

    async def counting(reader, guid):
        reads.append(guid)
        return await real(reader, guid)
    monkeypatch.setattr(dlh, "_layout_use", counting)
    api.get(LIST, headers={"X-Egeria-Token": "a"}); api.get(LIST, headers={"X-Egeria-Token": "b"})
    api.get(LIST, headers={"X-Egeria-Token": "a"})
    assert len(reads) == 2, "what Egeria returns depends on who asks, so two viewers never share"


def test_the_timing_header_says_where_the_time_went(platform, api):
    h = api.get(LIST).headers["Server-Timing"]
    assert "open;dur=" in h and "total;dur=" in h and "related;dur=" in h and "calls" in h


def test_the_timing_header_accounts_for_the_find_and_the_open_steps(platform, api):
    """Counts-off list: the find reads and each step of `open` are listed, so no large part of `total` is unexplained."""
    h = api.get(LIST + "?counts=false").headers["Server-Timing"]
    for bucket in ("open-clients;dur=", "open-version;dur=", "open-types;dur=", "find;dur="):
        assert bucket in h, h
    assert 'find;dur=' in h and "calls" in h


def test_list_private_layout(platform, api):
    guid = PRIVATE["schemaType"]["guid"]
    platform.layouts = [PRIVATE["schemaType"]]
    platform.related = {(guid, "Schema"): [el("data-folder", "DataFolder", ["FileFolder"])]}
    row = api.get(LIST).json()["items"][0]
    assert (row["private"], row["shared"], row["ruleCount"], row["folderCount"]) == (True, False, 0, 1)


def test_folder_with_its_own_layout_is_not_counted_under_the_rules(platform, api):
    platform.related[(FOLDER_GUID, "Schema")] = [el("own", "DirectorySchemaType")]
    assert api.get(LIST).json()["items"][0]["folderCount"] == 0


def test_list_unread_links_are_not_zero(platform, api):
    platform.fail_related = True
    row = api.get(LIST).json()["items"][0]
    assert row["useRead"] is False and row["folderCount"] is None and row["ruleCount"] is None


@pytest.mark.parametrize("path", [LIST, f"{LIST}/{SCHEMA_GUID}", CARD])
def test_before_6_4(platform, api, path):
    platform.version = (False, "6.3")
    d = api.get(path).json()
    assert d["state"] == "needs-6.4" and d["words"] == "Directory layouts need Egeria 6.4; this platform is 6.3."
    assert d.get("items") is None


def test_platform_without_the_layout_types(platform, api):
    platform.types = False
    assert api.get(LIST).json()["state"] == "needs-6.4"


def test_version_not_readable_and_nothing_found_is_not_known(platform, api):
    platform.version, platform.types, platform.layouts = (None, ""), None, []
    d = api.get(LIST).json()
    assert d == {"state": "not-known", "words": dlh.NOT_KNOWN_WORDS, "items": None}


def test_6_4_with_no_layouts(platform, api):
    platform.layouts = []
    assert api.get(LIST).json() == {"state": "read", "capped": False, "items": []}


def test_pyegeria_without_the_layout_reads(monkeypatch, api):
    monkeypatch.setattr(dlh, "_pyegeria", lambda: None)
    d = api.get(LIST).json()
    assert d["state"] == "not-read" and d["items"] is None and "pyegeria" in d["words"]


def test_detail(platform, api):
    d = api.get(f"{LIST}/{SCHEMA_GUID}").json()
    assert d["segments"] == SHARED["segments"]
    assert d["rules"][0]["modeWords"].startswith("Enforced")
    assert d["folders"][0]["via"] == "GovernedBy"
    assert d["folders"][0]["findings"] == {"status": "not-checked", "score": None, "violationCount": None,
                                           "lastConfirmed": None, "earlier": []}


def test_detail_unknown_guid_is_404(platform, api):
    assert api.get(f"{LIST}/nope").status_code == 404


def test_folder_card(platform, api):
    platform.conformance, platform.violations = [CONF], VIOLATIONS
    for a in [CONF, *VIOLATIONS]:
        platform.related[(a["guid"], "ReportedAnnotation")] = [REPORT]
    d = api.get(CARD).json()
    assert d["layout"]["binding"] == ["GovernedBy"] and d["layout"]["rule"]["enforcementMode"] == "enforced"
    assert d["findings"]["latest"]["score"] == 66 and len(d["findings"]["violations"]) == 3


def test_annotation_merged_away_while_reading_is_dropped(platform, api):
    gone = changed(CONF, "merged-away", violationCount=0)
    platform.conformance = [CONF, gone]
    platform.related[(CONF["guid"], "ReportedAnnotation")] = [REPORT]

    original = dlh._all_pages
    calls = {"n": 0}

    async def pages(read):
        calls["n"] += 1
        if calls["n"] == 3:  # the re-read: the merged annotation has gone
            platform.conformance = [CONF]
        return await original(read)

    dlh._all_pages = pages
    try:
        d = api.get(CARD).json()
    finally:
        dlh._all_pages = original
    assert d["findings"]["status"] == "checked" and d["findings"]["notes"] == []


def test_routes_take_no_user_or_password():
    for route in dlh.router.routes:
        names = {q.name for q in route.dependant.query_params}
        assert {"user_id", "user_pwd", "password"}.isdisjoint(names)
        assert names <= {"url", "server", "counts", "fresh"}


def test_real_pyegeria_main_has_the_reads_when_installed():
    pytest.importorskip("pyegeria.core.directory_layout")
    assert dlh._pyegeria() is not None


# ── Words (node) and wiring, both stacks ─────────────────────────────────────────────────────────────────

def run_js(expr):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    src = (MODULE / "static" / "directory-layouts-ui.js").read_text()
    words = src.split("/* dl-words:begin */")[1].split("/* dl-words:end */")[0]
    out = subprocess.run([node, "-e", words + f"\nconsole.log(JSON.stringify({expr}))"], capture_output=True,
                         text=True, check=True)
    return json.loads(out.stdout)


@pytest.mark.parametrize("status", ["not-checked", "not-read", "unreadable", "order-not-known"])
def test_row_without_a_finding_never_shows_zero(status):
    cells = run_js(f"dlRowFindings({{status: '{status}', violationCount: null}})")
    assert not any(c.startswith("0") for c in cells)


def test_zero_violations_carries_the_date():
    cells = run_js("dlRowFindings({status:'checked', score:100, violationCount:0, lastConfirmed:'2026-12-06T20:37:56+00:00'})")
    assert cells == ["100%", "0 (2026-12-06 20:37 UTC)"]


def test_headline_and_pattern_words():
    latest = {"score": 66, "checkedCount": 9, "conformingCount": 6, "violationCount": 3, "enforcementMode": "enforced"}
    assert run_js(f"dlHeadline({json.dumps(latest)})") == "66% conform (6 of 9 checked), 3 problems"
    assert run_js("dlHeadline({score: 90, violationCount: 1, checkedCount: null, conformingCount: null})") == "90% conform, 1 problem"
    assert run_js("dlHeadline({score: null, violationCount: null, checkedCount: null, conformingCount: null})") == \
        "Conformance score not recorded, problems not recorded"
    assert run_js(r"dlPatternMeaning('run_{n:\\d+}')") == r"A name of this form, where n = any text matching \d+"


# ── The Folders view, links and the readable result ───────────────────────────────────────────────────────

def test_the_use_route_names_the_folders_and_their_paths(platform, api):
    platform.related[(RULE_GUID, "GovernedBy")] = [el("f1", "FileFolder", displayName="Sweep", pathName="/data/sweep"),
                                                   el("f2", "FileFolder", displayName="No path")]
    platform.related[("f1", "GovernedBy")] = platform.related[("f2", "GovernedBy")] = [RULE_EL]
    row = api.get(f"{LIST}/{SCHEMA_GUID}/use").json()
    assert row["folders"] == [{"guid": "f2", "displayName": "No path", "path": ""},
                              {"guid": "f1", "displayName": "Sweep", "path": "/data/sweep"}]
    assert row["folderCount"] == 2 and row["alsoLinked"] == []


def test_a_folder_checked_against_another_layout_is_named_apart(platform, api):
    platform.related[(FOLDER_GUID, "Schema")] = [el("own", "DirectorySchemaType")]
    row = api.get(f"{LIST}/{SCHEMA_GUID}/use").json()
    assert row["folders"] == [] and [f["guid"] for f in row["alsoLinked"]] == [FOLDER_GUID]


def test_folders_not_read_are_not_an_empty_list(platform, api):
    platform.fail_related = True
    row = api.get(f"{LIST}/{SCHEMA_GUID}/use").json()
    assert row["folders"] is None and row["alsoLinked"] is None


LAYOUTS = [{"guid": "a", "displayName": "A layout", "ruleCount": 1, "enforcementMode": "advisory", "useRead": True, "alsoLinked": [],
            "folders": [{"guid": "1", "displayName": "zeta", "path": "/z"}, {"guid": "2", "displayName": "Alpha", "path": ""}]},
           {"guid": "b", "displayName": "B layout", "ruleCount": 0, "enforcementMode": None, "useRead": True, "folders": [],
            "alsoLinked": [{"guid": "1", "displayName": "zeta", "path": "/z"}]},
           {"displayName": "C layout", "useRead": False, "folders": None, "alsoLinked": None},
           {"displayName": "D layout", "useRead": None}]


def test_a_folder_has_one_row_naming_every_layout_it_is_linked_to():
    rows = run_js(f"dlFolderRows({json.dumps(LAYOUTS)})")
    assert [r["displayName"] for r in rows] == ["Alpha", "zeta"]
    assert run_js(f"dlFolderRows({json.dumps(LAYOUTS)}).map(function(r) {{ return dlFolderLayoutsText(r); }})") == [
        "A layout", "A layout · also linked to B layout"]        # no mode before the folder's own answer is read


def answer(layout="a", rule=None, latest=None):
    return {"state": "read", "findings": {"status": "checked" if latest else "not-checked", "latest": latest},
            "layout": {"guid": layout, "displayName": "A layout", "rule": rule}}


@pytest.mark.parametrize("got, text", [
    (None, "A layout"), ({"state": "not-available"}, "A layout"),
    (answer(rule={"enforcementMode": "advisory"}), "A layout · advisory"),
    (answer(rule={"enforcementMode": "enforced"}), "A layout · enforced"),      # another rule of the same layout
    (answer(rule={"enforcementMode": "enforced"}, latest={"enforcementMode": "advisory"}), "A layout · advisory"),
    (answer(rule={"enforcementMode": ""}), "A layout · enforcement mode not recorded"),
    (answer(), "A layout · no rule"),                                            # linked directly (Schema)
    (answer(layout="other", rule={"enforcementMode": "enforced"}), "A layout")],
    ids=["not-read", "absent", "advisory", "enforced", "as-checked", "not-recorded", "direct", "other-layout"])
def test_a_folders_mode_is_its_own_never_the_layouts_first_rule(got, text):
    row = {"applied": [{"guid": "a", "displayName": "A layout"}], "also": []}
    assert run_js(f"dlFolderLayoutsText({json.dumps(row)}, {json.dumps(got)})") == text


def test_back_reaches_this_tab_from_anywhere():
    there = {"section": "data-assets", "tab": "directory-layouts"}
    origin = {"section": "data-assets", "tab": "data-stores", "guid": "g"}
    for state in ({"dl": {"folder": "f"}}, {"dl": {}}):
        for on_screen in ("undefined", "false"):
            assert run_js(f"dlPlaceInHistory({json.dumps(state)}, {on_screen}, null)") == there
        assert run_js(f"dlPlaceInHistory({json.dumps(state)}, true, null)") is None
        # Back from a View goes to where the View was made, also when that entry was first made in this tab.
        assert run_js(f"dlPlaceInHistory({json.dumps(state)}, false, {json.dumps(origin)})") == origin
    for state in (None, {}, {"egeriaCatalogDepth": 1}):
        assert run_js(f"dlPlaceInHistory({json.dumps(state)}, false, null)") is None
        assert run_js(f"dlPlaceInHistory({json.dumps(state)}, false, {json.dumps(origin)})") == origin


def test_the_folder_list_says_when_it_is_incomplete():
    assert run_js(f"dlFoldersIncomplete({json.dumps(LAYOUTS)}, true)") == [
        "Still reading the folders of 1 layout…",
        "This list is incomplete: the folders of C layout could not be read.",
        "This list is incomplete: only the first 4 layouts were read."]
    assert run_js(f"dlFoldersIncomplete({json.dumps(LAYOUTS[:2])}, false)") == []


def checked(count):
    return {"state": "read", "findings": {"status": "checked", "latest": {"violationCount": count}}}


@pytest.mark.parametrize("answer, kind, words", [
    ("undefined", "counting", "counting…"),
    (None, "unknown", "problems not read"),
    ({"state": "not-available"}, "unknown", "problems not read"),
    ({"state": "read", "findings": {"status": "not-checked"}}, "unknown", "not yet checked"),
    ({"state": "read", "findings": {"status": "not-known", "latest": None}}, "unknown", "latest result not known"),
    (checked(None), "unknown", "problems not recorded"),
    (checked(0), "none", "no problems"), (checked(1), "problems", "1 problem"), (checked(3), "problems", "3 problems")])
def test_a_problem_count_is_shown_only_when_measured(answer, kind, words):
    arg = answer if answer == "undefined" else json.dumps(answer)
    assert run_js(f"dlProblemState({arg})") == {"kind": kind, "words": words}


def test_only_with_problems_says_what_it_cannot_judge():
    rows = [{"guid": g} for g in "abcd"]
    results = {"a": checked(2), "b": checked(0), "c": None}
    assert run_js(f"dlLeftOutText({json.dumps(rows)}, {json.dumps(results)})") == \
        "Not shown: 1 folder is still being counted, and 1 folder has no known count."
    assert run_js(f"dlLeftOutText({json.dumps(rows[:2])}, {json.dumps(results)})") == ""


def test_a_layout_row_names_its_first_folders():
    names = [{"displayName": n} for n in ("one", "two", "three", "four", "five")]
    assert run_js(f"dlFirstFolders({{folders: {json.dumps(names)}}})") == "one, two, three and 2 more"
    assert run_js(f"dlFirstFolders({{folders: {json.dumps(names[:3])}}})") == "one, two, three"
    assert run_js("dlFirstFolders({folders: null})") == ""


def test_the_address_of_a_folders_result_and_who_answers_it():
    assert run_js("dlLinkTo('/tech-catalog', {folder: 'a b'})") == "/tech-catalog?guid=a%20b&view=folder-layout#data-assets"
    assert run_js("dlLinkTo('/tech-catalog', {layout: 'g'})") == "/tech-catalog?guid=g#data-assets"
    assert run_js("dlLinkTo('/tech-catalog', null)") == "/tech-catalog#data-assets"
    assert run_js("[dlIsFolderResultLink('?guid=g&view=folder-layout', 'data-stores'), dlIsFolderResultLink('?guid=g', 'data-stores'),"
                  " dlIsFolderResultLink('?guid=g&view=folder-layout', 'data-sets')]") == [True, False, False]


@pytest.mark.parametrize("stored, shown", [
    (r"baseline/ | p={p:[0-9]+(\.[0-9]+)?}_n={n:[0-9]{3}}/", ["baseline/", "p={p}_n={n}/"]),
    (r"{f:[^/]*\.step} | {g:a | b}.txt | _refs\.json", ["*.step", "{g}.txt", r"_refs\.json"]),
    (r"{f:job\.inp} | {r:[^/]}.x", ["job.inp", "?.x"]),
    (r"{ignored:venv|node_modules}/ | {ignored:[^/]*\.log|a{2}} | {ignored_file:b}", ["folder names that aren’t checked"] + 2 * ["file names that aren’t checked"]),
    (r"{n:[0-9]+}/ | {n:[a-z]+}/", [r"{n:[0-9]+}/", r"{n:[a-z]+}/"])],   # would read the same: shown in full
    ids=["tokens", "wildcard", "literal", "ignored", "twins"])
def test_allowed_names_are_a_readable_list(stored, shown):
    got = run_js(f"dlAllowedNames({json.dumps(stored)})")
    assert [n["shown"] for n in got] == shown
    assert " | ".join(n["full"] for n in got) == stored      # nothing of what was stored is lost


def test_nothing_allowed_is_said_in_words():
    assert run_js("[dlNothingAllowed('no files'), dlNothingAllowed('no directories'), dlNothingAllowed('a')]") == \
        ["No files are allowed here", "No folders are allowed here", None]


def test_what_the_enforcement_mode_means():
    assert run_js("dlModeSentence('advisory', true)") == "Advisory: problems are reported, and nobody is asked to act."
    assert "request for action" in run_js("dlModeSentence('enforced', true)")
    assert run_js("dlModeSentence('', true)") == "Whether anyone is asked to act is not recorded."
    assert run_js("dlModeSentence('', false)").startswith("No rule applies to this folder")


def test_a_name_is_the_stored_one_or_the_whole_qualified_name():
    known = [{"qualifiedName": "A::B::cae::0.2.0::abcd", "displayName": "cae"}]
    assert run_js(f"dlNameOf('A::B::cae::0.2.0::abcd', {json.dumps(known)})") == "cae"
    assert run_js("dlNameOf('A::B::cae::0.2.0::abcd', [null])") == "A::B::cae::0.2.0::abcd"


@pytest.mark.parametrize("base", [MODULE, FRESH], ids=["quickstart", "freshstart"])
def test_links_and_back_are_wired_in_both_stacks(base):
    html = (base / "tech-catalog.html").read_text()
    assert "var folderLayout = dlIsFolderResultLink(window.location.search, tab);" in html
    assert "displayName: disp, folderLayout: folderLayout });" in html
    # The address is cleared before the tab opens, because the tab then writes its own.
    deep = html[html.index("var folderLayout ="):]
    assert deep.index("history.replaceState(") < deep.index("setNavTarget({ guid: guid")
    assert "history.go(-1 - (history.state.dlSteps || 0));" in html
    assert "var place = dlPlaceInHistory(ev.state, window.__egeriaDirectoryLayoutsOnScreen, r.restore);" in html
    if "setUnresolvedNav(" in html:                              # calling it without declaring it breaks Back
        assert "setUnresolvedNav = " in html


def test_a_layout_still_being_counted_never_says_zero_folders():
    text = run_js("dlUseText({useRead: null, folderCount: null, ruleCount: null, shared: null, private: null})")
    assert "counting" in text and "0" not in text and "no rule" not in text and "Not used" not in text


def test_the_list_asks_for_the_rows_first_and_fills_the_counts_in_after():
    src = (MODULE / "static" / "directory-layouts-ui.js").read_text()
    assert "directory-layouts?counts=false" in src and "/use'" in src


def test_unread_use_is_not_no_rule():
    assert run_js("dlUseText({useRead:false})") == "How it is used: not read"


@pytest.mark.parametrize("ok", [True, False], ids=["answered", "refused"])
def test_no_credentials_does_not_stay_loading(ok):
    """No persona and no Connect means creds is null. The hook (used by the tab, a layout's page and the
    folder card) still asks, and ends on the server's answer or its refusal."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    src = (MODULE / "static" / "directory-layouts-ui.js").read_text()
    hook = src[src.index("function _dlFetch("):src.index("function _dlSegments(")]
    stub = """
var state, asked = [];
var React = { useState: function(v) { state = v; return [v, function(n) { state = n; }]; },
              useEffect: function(f) { f(); } };
function egeriaFetch(url, creds) {
  asked.push([url, creds]);
  return Promise.resolve({ ok: OK, status: OK ? 200 : 401,
    json: function() { return Promise.resolve(OK ? { state: 'read' } : { detail: 'Sign in' }); } });
}
""".replace("OK", "true" if ok else "false")
    run = "_useDlJson('/api/x', null, 0); setTimeout(function() { console.log(JSON.stringify([asked, state])); }, 0);"
    out = subprocess.run([node, "-e", stub + hook + run], capture_output=True, text=True, check=True)
    asked, state = json.loads(out.stdout)
    assert asked == [["/api/x", None]]
    assert state == {"loading": False, "data": {"state": "read"} if ok else None, "error": "" if ok else "Sign in"}


def card_text(findings):
    """The folder card's strings, in render order, with React and the fetch stubbed."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    src = (MODULE / "static" / "directory-layouts-ui.js").read_text()
    data = {"state": "read", "folder": {"displayName": "F"}, "findings": findings,
            "layout": {"displayName": "L", "binding": ["Schema"], "rule": None}}
    stub = """
var React = { Fragment: 'f', useState: function(v) { return [v, function() {}]; },
  createElement: function(type, props) { return { children: [].slice.call(arguments, 2) }; } };
function makeResizableCols() { return {}; }
function resizableColgroup() { return null; }
function colResizeHandle() { return null; }
"""
    run = f"""
_useDlJson = function() {{ return {{ loading: false, error: '', data: {json.dumps(data)} }}; }};
var out = [];
(function walk(n) {{
  if (typeof n === 'string') out.push(n);
  else if (Array.isArray(n)) n.forEach(walk);
  else if (n && n.children) walk(n.children);
}})(FolderLayoutCard({{ folderGuid: 'g', creds: null }}));
console.log(JSON.stringify(out));
"""
    out = subprocess.run([node, "-e", stub + src + run], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


@pytest.mark.parametrize("known", [True, False])
def test_unmarked_violations_say_when_current_actions_are_not_known(known):
    latest = {"score": 50, "checkedCount": 2, "conformingCount": 1, "violationCount": 1, "violationsListed": True}
    row = {"violationType": "UNEXPECTED_FILE", "path": "a.txt", "action": None}
    text = card_text({"status": "checked", "latest": latest, "violations": [row], "violationsKnown": known,
                      "history": [], "resolved": [], "earlierLayouts": [], "notes": [], "proposed": None})
    warning = [i for i, s in enumerate(text) if "does not mean none were raised" in s]
    assert bool(warning) is (not known)
    if warning:
        assert warning[0] < text.index("Path")  # above the violations table
    assert "Action" not in text                 # no row has an action: no empty column
    assert ("No action was requested for these problems." in text) is known


def test_the_action_column_shows_when_an_action_was_requested():
    latest = {"score": 50, "checkedCount": 2, "conformingCount": 1, "violationCount": 2, "violationsListed": True}
    rows = [{"violationType": "UNEXPECTED_FILE", "path": p, "action": a} for p, a in (("a.txt", {"guid": "x"}), ("b.txt", None))]
    text = card_text({"status": "checked", "latest": latest, "violations": rows, "violationsKnown": True,
                      "history": [], "resolved": [], "earlierLayouts": [], "notes": [], "proposed": None})
    assert "Action" in text and any("action requested" in t for t in text)
    assert not any("No action was requested" in t for t in text)


def test_only_an_undated_checked_row_gets_a_hint():
    assert "No dated survey report" in run_js("dlRowHint({status:'checked', lastConfirmed:null})")
    assert run_js("dlRowHint({status:'checked', lastConfirmed:'2026-12-06T20:37:56+00:00'})") is None
    assert run_js("dlRowHint({status:'not-checked'})") is None


def escaped_mermaid(code):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    # the escaping lives in static/egeria-diagrams.js, which Kroki's mermaid.js reads through (Pele reads the raw source)
    mod = json.dumps(str(MODULE / "static" / "egeria-diagrams.js"))
    out = subprocess.run([node, "-e", f"console.log(JSON.stringify(require({mod}).escapeShapeLabels({json.dumps(code)})))"],
                         capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def node_graph(name):
    return ('flowchart TD\n4@{ shape: rect, label: "*Path Segment Attribute*\n**' + name + '**"}\n'
            '1==>|"Schema"|4\nstyle 4 color:#ffffe0')


# Left: as Egeria sends it (raw, not escaped). Right: the source that mermaid draws as the left, checked by
# rendering with mermaid 11 on 2026-12-07. A backslash takes four: YAML halves them, then markdown does.
@pytest.mark.parametrize("name,sent_to_mermaid", [
    (r"run_{n:\d+}", r"run\\_{n:\\\\d+}"),
    (r"dp={n:[0-9]{3}}_pressure={p:[0-9]+(\.[0-9]+)?}", r"dp={n:[0-9]{3}}\\_pressure={p:[0-9]+(\\\\.[0-9]+)?}"),
    ("*.log", r"\\*.log"),
    ("(?<id>x)", "(?&lt;id>x)"),
    ("trial-Data Folder", "trial-Data Folder"),
])
def test_names_in_mermaid_node_labels_are_escaped(name, sent_to_mermaid):
    assert escaped_mermaid(node_graph(name)) == node_graph(sent_to_mermaid)


def test_mermaid_text_outside_node_labels_is_untouched():
    graph = 'flowchart TD\nA["a\\d"] -->|"b\\."| B\n2@{ shape: rect, label: "plain"}'
    assert escaped_mermaid(graph) == graph


def test_the_kroki_backup_receives_the_escaped_text():
    src = (MODULE / "static" / "egeria-diagrams.js").read_text()
    assert "deps.kroki(escapeShapeLabels(source))" in src


@pytest.mark.parametrize("shared,direct,folders,kinds", [
    (False, True, 1, "This folder only"),
    (False, True, 2, "Linked directly to a folder"),
    (True, False, 1, "Shared through a rule"),
    (True, True, 2, "Shared through a rule · Linked directly to a folder"),
])
def test_use_labels_never_say_private(shared, direct, folders, kinds):
    item = {"useRead": True, "shared": shared, "private": direct, "folderCount": folders,
            "ruleCount": 1 if shared else 0, "enforcementMode": "enforced"}
    text = run_js(f"dlUseText({json.dumps(item)})")
    assert text.startswith(kinds + " · " + ("enforced" if shared else "no rule"))
    assert "private" not in text.lower()


@pytest.mark.parametrize("base", [MODULE, FRESH], ids=["quickstart", "freshstart"])
def test_wired_in_both_stacks(base):
    html = (base / "tech-catalog.html").read_text()
    assert "/static/directory-layouts-ui.js" in html
    assert "label: 'Directory Layouts'" in html
    assert "React.createElement(DirectoryLayoutsView" in html
    assert "React.createElement(FolderLayoutSection" in html
    assert "app.include_router(directory_layout_router)" in (base / "pyegeria_handler.py").read_text()


# ── Slice 1b: View ↗ and the rule's details ─────────────────────────────────────────────────────────────────

POLICY_EL = el("policy-1", "GovernancePolicy", ["GovernanceDefinition", "Referenceable"], displayName="Keep runs tidy")


def rich_rule():
    r = copy.deepcopy(RULE_EL)
    r["properties"].update({"summary": "Each run folder holds its inputs and outputs.", "scope": "trial share",
                            "importance": "high", "outcomes": ["tidy runs", "findable outputs"],
                            "additionalProperties": {"ticketQueue": "layouts", "reviewEvery": "90 days"}})
    r["elementHeader"]["ownership"] = {"classificationName": "Ownership",
                                       "classificationProperties": {"owner": "Erin Overview", "ownerTypeName": "ActorProfile"}}
    r["elementHeader"]["zoneMembership"] = {"classificationName": "ZoneMembership",
                                            "classificationProperties": {"zoneMembership": ["trial", "research"]}}
    return r


def test_rule_details_present(platform, api):
    platform.elements[RULE_GUID] = rich_rule()
    platform.related[(RULE_GUID, "GovernanceMechanism")] = [POLICY_EL]
    d = api.get(f"{LIST}/{SCHEMA_GUID}").json()["rules"][0]["details"]
    assert d["implements"]["state"] == "recorded"
    assert [(p["displayName"], p["typeName"], p["superTypeNames"][0]) for p in d["implements"]["value"]] == \
        [("Keep runs tidy", "GovernancePolicy", "GovernanceDefinition")]          # enough for View ↗ to resolve
    assert d["owner"] == {"state": "recorded", "value": {"owner": "Erin Overview", "ownerType": "ActorProfile"}}
    assert d["zones"] == {"state": "recorded", "value": ["trial", "research"]}
    shown = {f["label"]: f["value"] for f in d["fields"]["value"]}
    assert shown == {"Summary": "Each run folder holds its inputs and outputs.", "Scope": "trial share",
                     "Importance": "high", "Outcomes": "tidy runs, findable outputs"}   # as written
    assert "Usage" in d["fields"]["notRecorded"] and "Scope" not in d["fields"]["notRecorded"]
    assert d["additionalProperties"]["value"] == [{"key": "reviewEvery", "value": "90 days"},
                                                  {"key": "ticketQueue", "value": "layouts"}]
    assert d["checkedBy"]["state"] == "not-recorded" and "Not recorded in Egeria" in d["checkedBy"]["words"]


def test_rule_details_missing_say_not_recorded(platform, api):
    platform.elements[RULE_GUID] = RULE_EL                           # only its name and mode
    d = api.get(f"{LIST}/{SCHEMA_GUID}").json()["rules"][0]["details"]
    for key in ("implements", "owner", "zones", "additionalProperties"):
        assert d[key]["state"] == "not-recorded", key
    assert d["fields"]["value"] == [] and len(d["fields"]["notRecorded"]) == len(dlh.GOVERNANCE_FIELDS)


def test_rule_details_unreadable_say_not_read(platform, api):
    platform.fail_elements.add(RULE_GUID)
    platform.fail_relationships.add("GovernanceMechanism")
    d = api.get(f"{LIST}/{SCHEMA_GUID}").json()["rules"][0]["details"]
    for key in ("implements", "owner", "zones", "fields", "additionalProperties"):
        assert d[key]["state"] == "not-read", key                  # couldn't read, never "not recorded"
    assert d["checkedBy"]["state"] == "not-recorded"


def test_not_checked_yet_totals_and_words(platform, api):
    t = api.get(f"{LIST}/{SCHEMA_GUID}").json()["folderTotals"]
    assert (t["following"], t["checked"], t["notChecked"], t["lastCheck"]) == (1, 0, 1, None)
    # Nothing checked: no unmeasured zeros, and nothing to click that would show an empty list.
    parts = run_js(f"dlTotalsParts({json.dumps(t)})")
    assert [p["words"] for p in parts] == ["1 folder follows it", "none checked yet"]
    assert not any(p["key"] in ("conforming", "violations") for p in parts)
    assert run_js(f"dlLastCheckText({json.dumps(t)})") == \
        "Not checked yet: no folder following this layout has a dated check."
    assert run_js("dlLastCheckText({following: 0, lastCheck: null})") == "Not checked yet: no folder follows this layout."
    assert run_js("dlLastCheckText(null)") == "Latest check of a folder: couldn’t read"


def test_folder_totals_count_each_folder_once_and_never_guess():
    rows = [{"findings": {"status": "checked", "violationCount": 0, "lastConfirmed": "2026-12-06T20:00:00+00:00"}},
            {"findings": {"status": "checked", "violationCount": 3, "lastConfirmed": "2026-12-08T09:00:00+00:00"}},
            {"findings": {"status": "checked", "violationCount": 2, "lastConfirmed": "2026-12-07T09:00:00+00:00"}},
            {"findings": {"status": "checked", "violationCount": None, "lastConfirmed": None}},
            {"findings": {"status": "not-checked"}}, {"findings": {"status": "not-read"}},
            {"findings": {"status": "order-not-known"}}, {"findings": {"status": "unreadable"}}]
    t = dlh.folder_totals(rows)
    assert (t["following"], t["checked"], t["conforming"], t["withViolations"], t["violations"],
            t["violationsNotRecorded"], t["notChecked"], t["notPlaced"], t["notRead"]) == (8, 4, 1, 2, 5, 1, 1, 2, 1)
    assert t["lastCheck"] == "2026-12-08T09:00:00+00:00" and t["lastCheckLabel"] == "latest check of a folder"
    words = [p["words"] for p in run_js(f"dlTotalsParts({json.dumps(t)})")]
    assert words == ["8 folders follow it", "1 conforms", "5 violations in all, in 2 folders",
                     "1 folder’s violations not recorded", "1 not checked yet", "2 whose latest result is not known",
                     "1 not read"]
    parts = run_js(f"dlTotalsParts({json.dumps(t)})")
    for p in parts:   # each count leads to exactly its rows
        shown = run_js(f"{json.dumps(rows)}.filter(function(f) {{ return dlFolderInFilter(f, '{p['filter']}'); }}).length")
        assert shown == p["count"], p["key"]


def test_a_zero_count_is_plain_text_not_a_filter():
    t = dlh.folder_totals([{"findings": {"status": "checked", "violationCount": 2, "lastConfirmed": None}}])
    zero = [p for p in run_js(f"dlTotalsParts({json.dumps(t)})") if p["count"] == 0]
    assert [p["key"] for p in zero] == ["conforming"]
    src = (MODULE / "static" / "directory-layouts-ui.js").read_text()
    assert "if (!p.count || !p.filter) return React.createElement('span'" in src
    assert "_dlNote('No folder in this group.')" in src


def test_summary_comes_before_the_structure_and_the_rule():
    src = (MODULE / "static" / "directory-layouts-ui.js").read_text()
    page = src[src.index("function _DlLayoutDetail("):src.index("function DirectoryLayoutsView(")]
    assert page.index("dlLastCheckText(d.folderTotals)") < page.index("'Expected structure'") < page.index("'Rule'")
    assert page.index("dlTotalsParts(d.folderTotals)") < page.index("'Expected structure'")


def test_zones_are_labelled_as_visibility_not_scope():
    src = (MODULE / "static" / "directory-layouts-ui.js").read_text()
    assert "_dlLine('Visible in zones'" in src and "_dlLine('Zones'" not in src


def test_violations_over_time_against_the_check_before():
    f = {"status": "checked", "violationCount": 2,
         "earlier": [{"date": "2026-12-07T20:00:00+00:00", "violationCount": 5}, {"date": "2026-12-06T20:00:00+00:00",
                                                                                   "violationCount": 7}]}
    assert run_js(f"dlTrendText({json.dumps(f)})") == "down from 5 on 2026-12-07 20:00 UTC (2 earlier checks)"
    assert run_js("dlTrendText({status:'checked', violationCount:3, earlier:[]})") == ""
    assert run_js("dlTrendText({status:'checked', violationCount:3, earlier:[{date:null, violationCount:null}]})") == \
        "earlier count not recorded"


def test_an_earlier_checks_count_is_not_recorded():
    """Egeria updates one conformance annotation per folder and layout on every survey, so a count read now is
    today's: an earlier check's count is not recorded rather than shown as the same as now."""
    same = dlh.build_findings(LAYOUT_QN, [CONF], [], {CONF["guid"]: [R1, R2]})
    assert [(h["same"], h["violationCount"]) for h in same["history"]] == [(True, None)]
    older = changed(CONF, "older", violationCount=5)
    f = dlh.build_findings(LAYOUT_QN, [CONF, older], [], {CONF["guid"]: [R2], "older": [R1]})
    assert [h["violationCount"] for h in f["history"]] == [None]
    row = {"status": "checked", "violationCount": same["latest"]["violationCount"],
           "earlier": [{"date": h["date"], "violationCount": h["violationCount"]} for h in same["history"]]}
    assert run_js(f"dlTrendText({json.dumps(row)})") == "earlier count not recorded"


@pytest.mark.parametrize("item,nav,can,enabled,reason", [
    ({"guid": "f1", "typeName": "FileFolder", "displayName": "run-7"}, {"section": "data-assets", "tab": "data-stores"},
     True, True, "Open run-7 in its own pane"),
    ({"guid": "f1", "typeName": "FileFolder"}, None, True, False, "No pane shows folders yet"),
    ({"guid": "l1", "typeName": "DirectorySchemaType"}, None, True, False, "No pane shows directory layouts yet"),
    ({"guid": "f1", "typeName": "FileFolder"}, {"section": "data-assets", "tab": "data-stores"}, False, False,
     "Opening another pane is not available here"),
], ids=["folder opens in Data Stores", "no pane for folders", "no pane for layouts", "no navigation here"])
def test_view_targets(item, nav, can, enabled, reason):
    v = run_js(f"dlViewTarget({json.dumps(item)}, {json.dumps(nav)}, {json.dumps(can)})")
    assert (v["enabled"], v["reason"]) == (enabled, reason)
    if enabled:
        assert v["target"] == {"guid": "f1", "displayName": "run-7", "section": "data-assets", "tab": "data-stores"}


def test_folder_rows_carry_their_type_for_view(platform, api):
    row = api.get(f"{LIST}/{SCHEMA_GUID}").json()["folders"][0]
    assert row["typeName"] == "FileFolder" and row["superTypeNames"] == []
    card = api.get(CARD).json()
    assert card["folder"]["typeName"] == "FileFolder" and card["layout"]["guid"] == SCHEMA_GUID


@pytest.mark.parametrize("base", [MODULE, FRESH], ids=["quickstart", "freshstart"])
def test_view_wired_in_both_stacks(base):
    nav = json.loads((base / "static" / "type-nav-map.json").read_text())
    assert nav["DirectorySchemaType"] == {"catalogSection": "data-assets", "catalogTab": "directory-layouts"}
    assert nav["FileFolder"]["catalogTab"] == nav["DataFolder"]["catalogTab"] == "data-stores"
    html = (base / "tech-catalog.html").read_text()
    assert ("React.createElement(DirectoryLayoutsView, { key: 'directory-layouts', creds: creds, navTarget: navTarget, "
            "onNavigate: onNavigate, resolveNav: _resolveTypeToNav })") in html
    assert ("React.createElement(FolderLayoutSection, { item: item, creds: creds, onNavigate: onNavigate, "
            "resolveNav: _resolveTypeToNav })") in html
    for f in ("directory_layout_handler.py", "static/directory-layouts-ui.js"):
        assert (base / f).read_text() == (MODULE / f).read_text(), f


def test_the_layout_page_says_when_its_rules_and_folders_were_remembered_and_fresh_reads_again(platform, api, monkeypatch):
    reads = []
    real = dlh._layout_use

    async def counting(reader, guid):
        reads.append(guid)
        return await real(reader, guid)
    monkeypatch.setattr(dlh, "_layout_use", counting)
    first = api.get(f"{LIST}/{SCHEMA_GUID}").json()
    second = api.get(f"{LIST}/{SCHEMA_GUID}").json()
    assert first["useRemembered"] is False and second["useRemembered"] is True
    assert second["useReadAt"] == first["useReadAt"]
    third = api.get(f"{LIST}/{SCHEMA_GUID}?fresh=true").json()
    assert third["useRemembered"] is False and len(reads) == 2 and third["useReadAt"] >= first["useReadAt"]


def test_the_layout_page_memory_is_per_viewer_and_lineage_key(platform, api):
    api.get(f"{LIST}/{SCHEMA_GUID}", headers={"X-Egeria-Token": "a"})
    again = api.get(f"{LIST}/{SCHEMA_GUID}", headers={"X-Egeria-Token": "b"}).json()
    assert again["useRemembered"] is False, "another viewer never gets the first one's memory"
    assert "lineage_key" in (HANDLER_SRC := (MODULE / "directory_layout_handler.py").read_text())
    assert "_viewer(request)" in HANDLER_SRC[HANDLER_SRC.index("async def get_directory_layout("):]


def test_the_layout_page_shows_as_of_and_a_refresh_button():
    src = (MODULE / "static" / "directory-layouts-ui.js").read_text()
    assert "data-dl-refresh" in src and "'?fresh=true'" in src and "dlRememberedText(d)" in src
    assert "as of" in run_js("dlRememberedText({useRemembered: true, useReadAt: 1796864400})")
    assert run_js("dlRememberedText({useRemembered: false, useReadAt: 1796864400})") == ""
