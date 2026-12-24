"""Directory Layouts (The Catalog > Data Assets): the three endpoints, the findings rules and the words.

Fixtures in fixtures/directory_layouts/ are real answers from a 6.4 platform (2026-12-06): pyegeria's layout
dicts (01, 08, 09), the annotations of one folder survey (07, 13) and a SurveyReport element (10). Annotation
reuse cases (odpi/egeria#9499) are those shapes linked to more than one report.
14 is every answer Egeria 6.4 gave for one store with two folders of its own inside it, each under a layout, after
one survey of the store: only the fields the handler reads, with made-up names, paths and dates.

No platform is needed: the routes run against a fake pyegeria.
"""
import asyncio
import copy
import gzip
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
    dlh._parent_cache.clear()
    yield
    dlh._use_cache.clear()
    dlh._parent_cache.clear()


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

    async def counting(reader, guid, *scope):
        reads.append(guid)
        return await real(reader, guid, *scope)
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

    async def layout_use(reader, guid, *scope):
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

    async def counting(reader, guid, *scope):
        reads.append(guid)
        return await real(reader, guid, *scope)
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
    assert d == {"state": "not-known", "words": dlh.could_not_tell("failed"), "items": None}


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
    assert d["folders"][0]["findings"] == {"status": "not-checked", "score": None, "violationCount": None, "uncheckedCount": None,
                                           "lastConfirmed": None, "earlier": []}


def test_detail_unknown_guid_is_404(platform, api):
    assert api.get(f"{LIST}/nope").status_code == 404


def test_folder_card(platform, api):
    platform.conformance, platform.violations = [CONF], VIOLATIONS
    for a in [CONF, *VIOLATIONS]:
        platform.related[(a["guid"], "ReportedAnnotation")] = [REPORT]
    d = api.get(CARD).json()
    [x] = d["layouts"]
    assert x["via"] == "GovernedBy" and x["rule"]["enforcementMode"] == "enforced" and x["qualifiedName"] == LAYOUT_QN
    assert x["findings"]["latest"]["score"] == 66 and len(x["findings"]["violations"]) == 3
    assert x["notCheckedBy"] is None and d["earlierLayouts"] == [] and d["rulesWithoutLayout"] == []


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
    assert d["layouts"][0]["findings"]["status"] == "checked" and d["layouts"][0]["findings"]["notes"] == []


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
    assert row["folders"] == [{"guid": "f2", "displayName": "No path", "path": "", "parents": [], "parentsRead": True},
                              {"guid": "f1", "displayName": "Sweep", "path": "/data/sweep", "parents": [], "parentsRead": True}]
    assert row["folderCount"] == 2


def test_a_folder_with_a_layout_of_its_own_is_still_checked_against_the_rules_one(platform, api):
    platform.related[(FOLDER_GUID, "Schema")] = [el("own", "DirectorySchemaType")]
    row = api.get(f"{LIST}/{SCHEMA_GUID}/use").json()
    assert [f["guid"] for f in row["folders"]] == [FOLDER_GUID]


def test_folders_not_read_are_not_an_empty_list(platform, api):
    platform.fail_related = True
    row = api.get(f"{LIST}/{SCHEMA_GUID}/use").json()
    assert row["folders"] is None


LAYOUTS = [{"guid": "a", "displayName": "A layout", "ruleCount": 1, "enforcementMode": "advisory", "useRead": True,
            "folders": [{"guid": "1", "displayName": "zeta", "path": "/z"}, {"guid": "2", "displayName": "Alpha", "path": ""}]},
           {"guid": "b", "displayName": "B layout", "ruleCount": 0, "enforcementMode": None, "useRead": True,
            "folders": [{"guid": "1", "displayName": "zeta", "path": "/z"}]},
           {"displayName": "C layout", "useRead": False, "folders": None},
           {"displayName": "D layout", "useRead": None}]


def test_a_folder_has_one_row_naming_every_layout_it_has():
    rows = run_js(f"dlFolderRows({json.dumps(LAYOUTS)})")
    assert [r["displayName"] for r in rows] == ["Alpha", "zeta"]
    assert run_js(f"dlFolderRows({json.dumps(LAYOUTS)}).map(function(r) {{ return dlFolderLayoutsText(r); }})") == [
        "A layout", "A layout · B layout"]        # no mode before the folder's own answer is read


def answer(layout="a", rule=None, latest=None):
    return {"state": "read", "layouts": [{"guid": layout, "displayName": "A layout", "rule": rule, "findings": {
        "status": "checked" if latest else "not-checked", "latest": latest}}]}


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
    row = {"applied": [{"guid": "a", "displayName": "A layout"}]}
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


def section(count, status="checked", guid="L", **kw):
    return {"guid": guid, "displayName": guid, "findings": {"status": status, "latest": {"violationCount": count}}, **kw}


def checked(*counts):
    return {"state": "read", "layouts": [section(c, guid=f"L{i}") for i, c in enumerate(counts)]}


def unchecked(status):
    return {"state": "read", "layouts": [section(None, status)]}


@pytest.mark.parametrize("answer, kind, words", [
    ("undefined", "counting", "counting…"),
    (None, "unknown", "problems not read"),
    ({"state": "not-available"}, "unknown", "problems not read"),
    (unchecked("not-checked"), "unknown", "not yet checked"),
    (unchecked("order-not-known"), "unknown", "latest result not known"),
    (checked(None), "unknown", "problems not recorded"),
    (checked(0), "none", "no problems"), (checked(1), "problems", "1 problem"), (checked(3), "problems", "3 problems"),
    (checked(2, 1), "problems", "3 problems in 2 layouts"), (checked(0, 0), "none", "no problems in 2 layouts"),
    (checked(2, None), "problems", "2 problems in 1 of 2 layouts; the other has no count"),
    (checked(0, None), "unknown", "no problems in 1 of 2 layouts; the other has no count")])
def test_a_problem_count_is_shown_only_when_measured(answer, kind, words):
    arg = answer if answer == "undefined" else json.dumps(answer)
    got = run_js(f"dlProblemState({arg})")
    assert (got["kind"], got["words"]) == (kind, words)


def partly(*pairs):
    """A folder's answer with (problems, not checked) for each of its layouts."""
    got = checked(*(c for c, _ in pairs))
    for x, (_, u) in zip(got["layouts"], pairs):
        x["findings"]["latest"]["uncheckedCount"] = u
    return got


@pytest.mark.parametrize("answer, kind, words", [
    (partly((0, 32)), "none", "no problems, 32 not checked"), (partly((2, 1)), "problems", "2 problems, 1 not checked"),
    (partly((0, 0)), "none", "no problems"), (partly((0, None)), "none", "no problems"),
    (partly((0, 32), (0, 5)), "none", "no problems, 32 and 5 not checked, in 2 layouts"),
    (partly((0, 32), (None, 7)), "unknown", "no problems, 32 not checked, in 1 of 2 layouts; the other has no count")])
def test_the_list_says_how_much_was_not_checked(answer, kind, words):
    got = run_js(f"dlProblemState({json.dumps(answer)})")
    assert (got["kind"], got["words"]) == (kind, words)


def test_a_row_with_folders_inside_it_says_what_was_not_checked():
    def row(own, below):
        results = json.dumps({"a": below})
        return run_js(f"dlRowProblemsText(dlProblemState({json.dumps(own)}), dlBelowState([{{guid: 'a'}}], {results}, false))")
    assert row(partly((0, 32)), checked(3)) == "no problems, 32 not checked here; problems: 3 in folders inside it"
    assert row(partly((0, 32)), checked(0)) == "no problems, 32 not checked here; none in folders inside it"
    assert row(checked(0), partly((0, 4))) == "no problems here, none in folders inside it, 1 folder inside it not fully checked"
    assert row(checked(0), checked(0)) == "no problems here, none in folders inside it"


def test_the_folder_page_and_the_layouts_folders_say_it_too():
    assert run_js("dlUncheckedText({uncheckedCount: 32, layoutModel: 'specification'})") == (
        "32 files and folders here were not checked: the layout allows them without checking. "
        "Anything inside such a folder is not counted.")
    assert run_js("dlUncheckedText({uncheckedCount: 1})").startswith("1 file or folder here was not checked: the layout allows it")
    assert run_js("dlUncheckedText({uncheckedCount: 0, layoutModel: 'specification'})") is None
    assert run_js("dlUncheckedText({uncheckedCount: null, layoutModel: 'specification'})") == \
        "How much of this folder was not checked is not recorded."
    assert run_js("dlUncheckedText({uncheckedCount: null, layoutModel: 'template'})") is None
    assert run_js("dlRowFindings({status: 'checked', score: 100, violationCount: 0, uncheckedCount: 32, "
                  "lastConfirmed: '2026-12-06T20:37:56+00:00'})") == ["100%", "0, 32 not checked (2026-12-06 20:37 UTC)"]
    t = dlh.folder_totals([{"findings": {"status": "checked", "violationCount": 0, "uncheckedCount": u}} for u in (32, 0, None)])
    assert (t["conforming"], t["conformingPartly"]) == (3, 1)
    assert run_js(f"dlTotalsParts({json.dumps(t)})")[1]["words"] == "3 conform (1 not fully checked)"
    src = (MODULE / "static" / "directory-layouts-ui.js").read_text()
    assert "dlUncheckedText(latest) && React.createElement('div', { 'data-dl-unchecked': '' }" in src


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
    assert run_js("dlModeSentence('', false)").startswith("No rule applies this layout")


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


@pytest.mark.parametrize("base", [MODULE, FRESH], ids=["quickstart", "freshstart"])
def test_an_address_opens_the_list_of_layouts_in_both_stacks(base):
    assert "dlLayoutsNavTarget(window.location.search, window.location.hash); })" in (base / "tech-catalog.html").read_text()


def test_the_address_of_the_list_and_of_one_layout():
    for opened, address in (({"all": True}, "?view=layouts"), ({"spec": "a b"}, "?view=layouts&layout=a%20b"),
                            ({"spec": "x", "version": "0.1.0"}, "?view=layouts&layout=x&version=0.1.0")):
        assert run_js(f"dlLinkTo('/tech-catalog', {json.dumps(opened)})") == f"/tech-catalog{address}#data-assets"
        assert run_js(f"dlLayoutsNavTarget({json.dumps(address)}, '#data-assets')") == {
            "section": "data-assets", "tab": "directory-layouts",
            "layouts": {"layout": opened.get("spec", ""), "version": opened.get("version", "")}}
    for search, hash_ in (("?view=layouts", "#apis"), ("?view=folder-layout&guid=g", "#data-assets"), ("?view=layouts&guid=g", "#data-assets"),
                          ("", "#data-assets")):
        assert run_js(f"dlLayoutsNavTarget({json.dumps(search)}, {json.dumps(hash_)})") is None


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
    assert state == {"loading": False, "data": {"state": "read"} if ok else None, "error": "" if ok else "Sign in",
                     **({} if ok else {"expired": False})}                # nobody was signed in, so nothing expired


def test_a_read_refused_for_an_expired_sign_in_is_asked_again_when_the_page_is_looked_at():
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    src = (MODULE / "static" / "directory-layouts-ui.js").read_text()
    hook = src[src.index("function _dlFetch("):src.index("function _dlSegments(")]
    stub = """
var slots = [], deps = [], asked = 0, on = {}, i, e;
var React = {
  useState: function(v) { var k = i++; if (!(k in slots)) slots[k] = v;
    return [slots[k], function(n) { slots[k] = typeof n === 'function' ? n(slots[k]) : n; }]; },
  useEffect: function(f, d) { var k = e++, was = deps[k];
    if (was && was.d.every(function(x, j) { return x === d[j]; })) return;
    if (was && was.off) was.off();
    deps[k] = { d: d, off: f() }; } };
var window = { addEventListener: function(n, f) { on[n] = f; }, removeEventListener: function(n) { delete on[n]; } };
var document = { visibilityState: 'visible', addEventListener: window.addEventListener, removeEventListener: window.removeEventListener };
function egeriaFetch() { asked++; var ok = asked > 1;
  return Promise.resolve({ ok: ok, status: ok ? 200 : 401, json: function() { return Promise.resolve(ok ? { state: 'read' } : { detail: 'x' }); } }); }
var creds = { token: 't' }, out = [];
function render() { i = 0; e = 0; return _useDlJson('/api/x', creds, 0); }
function later() { return new Promise(function(r) { setTimeout(r, 0); }); }
"""
    run = """
render(); later().then(function() { out.push(render().expired, Object.keys(on).length); on.focus(); render(); return later(); })
  .then(function() { out.push(render().data, asked, Object.keys(on).length); console.log(JSON.stringify(out)); });"""
    done = subprocess.run([node, "-e", stub + hook + run], capture_output=True, text=True, check=True)
    assert json.loads(done.stdout) == [True, 2, {"state": "read"}, 2, 0]      # asked once more, and no longer listening


def card_text(findings=None, layouts=None, place=None, open_checked=False, **answer):
    """The folder card's strings, in render order, with React and the fetch stubbed. `findings`: of a folder with one
    layout; or give `layouts`."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    src = (MODULE / "static" / "directory-layouts-ui.js").read_text()
    if layouts is None:
        layouts = [{"guid": "l", "displayName": "L", "via": "Schema", "rule": None, "findings": findings}]
    data = {"state": "read", "folder": {"displayName": "F"}, "layouts": layouts, "rulesWithoutLayout": [], "earlierLayouts": [],
            "proposed": None, "notes": [], **answer}
    stub = """
var React = { Fragment: 'f', useState: function(v) { return [v, function() {}]; },
  createElement: function(type, props) {
    var kids = [].slice.call(arguments, 2);
    return typeof type === 'function' ? type(Object.assign({}, props, { children: kids })) : { children: kids }; } };
function makeResizableCols() { return {}; }
function resizableColgroup() { return null; }
function colResizeHandle() { return null; }
"""
    run = f"""
_useDlJson = function() {{ return {{ loading: false, error: '', data: {json.dumps(data)} }}; }};
if ({json.dumps(open_checked)}) {{
  var drawn = _DlCheckedLayout;
  _DlCheckedLayout = function(p) {{
    var was = React.useState, first = true;
    React.useState = function(v) {{ if (first) {{ first = false; v = {{ text: p.text, tree: dlCheckedTree(p.text) }}; }} return was(v); }};
    try {{ return drawn(p); }} finally {{ React.useState = was; }}
  }};
}}
var out = [];
(function walk(n) {{
  if (typeof n === 'string') out.push(n);
  else if (Array.isArray(n)) n.forEach(walk);
  else if (n && n.children) walk(n.children);
}})(FolderLayoutCard({{ folderGuid: 'g', creds: null, place: {json.dumps(place)} }}));
console.log(JSON.stringify(out));
"""
    out = subprocess.run([node, "-e", stub + src + run], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


@pytest.mark.parametrize("known", [True, False])
def test_unmarked_violations_say_when_current_actions_are_not_known(known):
    latest = {"score": 50, "checkedCount": 2, "conformingCount": 1, "violationCount": 1, "violationsListed": True}
    row = {"violationType": "UNEXPECTED_FILE", "path": "a.txt", "action": None}
    text = card_text({"status": "checked", "latest": latest, "violations": [row], "violationsKnown": known,
                      "history": [], "resolved": [], "notes": []})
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
                      "history": [], "resolved": [], "notes": []})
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
    assert card["folder"]["typeName"] == "FileFolder" and card["layouts"][0]["guid"] == SCHEMA_GUID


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

    async def counting(reader, guid, *scope):
        reads.append(guid)
        return await real(reader, guid, *scope)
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


# ── Every layout a folder has (odpi/egeria#9507) ─────────────────────────────────────────────────────────

L2_QN, RULE2_QN = "Example::DirectorySchemaType::second::1.0", "Example::LayoutStandardRule::second::1.0"
L2_EL = el("layout-2", "DirectorySchemaType", qualifiedName=L2_QN, displayName="Second layout")
RULE2_EL = el("rule-2", "LayoutStandardRule", enforcementMode="advisory", qualifiedName=RULE2_QN)


def second(guid="conf-second", **data):
    return changed(CONF, guid, **{"layoutStandard": L2_QN, "rule": RULE2_QN, "enforcementMode": "advisory",
                                  "violationCount": 0, "violations": [], **data})


def governed(platform, *rules, own=None):
    platform.related[(FOLDER_GUID, "GovernedBy")] = list(rules)
    platform.related[("rule-2", "ImplementedBy")] = [L2_EL]
    if own:
        platform.related[(FOLDER_GUID, "Schema")] = [own]


def names(answer):
    return [(x["qualifiedName"], (x["rule"] or {}).get("qualifiedName"), x["via"]) for x in answer["layouts"]]


OWN = el("own", "DirectorySchemaType", qualifiedName="Example::own")
RULE_QN = SHARED["rule"]["qualifiedName"]


def test_the_layouts_are_in_the_order_egeria_checks_them(platform, api):
    governed(platform, RULE2_EL, RULE_EL, RULE_EL, own=OWN)          # the same rule may be linked twice
    assert names(api.get(CARD).json()) == [("Example::own", None, "Schema"), (LAYOUT_QN, RULE_QN, "GovernedBy"),
                                           (L2_QN, RULE2_QN, "GovernedBy")]


def test_a_rule_with_no_layout_uses_the_folders_own_which_is_then_not_listed_again(platform, api):
    governed(platform, el("bare", "LayoutStandardRule", qualifiedName="Z::bare", enforcementMode="enforced"), own=OWN)
    d = api.get(CARD).json()
    assert names(d) == [("Example::own", "Z::bare", "Schema")] and d["rulesWithoutLayout"] == []


def test_a_rule_with_no_layout_anywhere_is_named_and_checks_nothing(platform, api):
    governed(platform, el("bare", "LayoutStandardRule", qualifiedName="Z::bare", displayName="Bare rule"))
    d = api.get(CARD).json()
    assert d["layouts"] == [] and [r["displayName"] for r in d["rulesWithoutLayout"]] == ["Bare rule"]
    assert any("Bare rule" in t and "has no layout" in t for t in card_text(
        layouts=[], rulesWithoutLayout=d["rulesWithoutLayout"]))


def test_each_layout_has_its_own_result_and_neither_is_an_earlier_one(platform, api):
    governed(platform, RULE_EL, RULE2_EL)
    platform.conformance, platform.violations = [CONF, second()], VIOLATIONS
    for a in [CONF, second(), *VIOLATIONS]:
        platform.related[(a["guid"], "ReportedAnnotation")] = [REPORT]
    d = api.get(CARD).json()
    assert [(x["displayName"], x["findings"]["latest"]["violationCount"], len(x["findings"]["violations"])) for x in d["layouts"]] == [
        (SCHEMA_GUID, 3, 3), ("Second layout", 0, 0)]
    assert d["earlierLayouts"] == [] and [x["notCheckedBy"] for x in d["layouts"]] == [None, None]


def standard(qn, rule=None):
    return {"guid": qn, "qualifiedName": qn, "displayName": qn, "via": "GovernedBy",
            "rule": {"qualifiedName": rule} if rule else None}


def test_two_rules_with_one_layout_keep_their_results_apart():
    strict = changed(CONF, "conf-strict", rule="strict", violationCount=1)
    actions = [copy.deepcopy(VIOLATIONS[0])]
    actions[0]["properties"]["ruleViolated"] = "strict"
    f = dlh.build_folder_findings([standard(LAYOUT_QN, RULE_QN), standard(LAYOUT_QN, "strict")], [CONF, strict], actions,
                                  linked([CONF, strict, *actions], R1))
    assert [x["findings"]["latest"]["violationCount"] for x in f["sections"]] == [3, 1]
    assert [sum(1 for v in x["findings"]["violations"] if v["action"]) for x in f["sections"]] == [0, 1]


def test_a_result_for_a_renamed_rule_still_belongs_to_its_layout():
    f = dlh.build_folder_findings([standard(LAYOUT_QN, "renamed")], [CONF], [], linked([CONF], R1))
    assert f["sections"][0]["findings"]["status"] == "checked" and f["earlierLayouts"] == []


def test_a_removed_rules_result_is_not_shown_for_the_rule_that_remains():
    """One survey checked the layout under two rules, and one rule has since been taken off the folder."""
    removed = changed(CONF, "conf-removed", rule="removed", enforcementMode="enforced")
    mine = changed(CONF, "conf-mine", enforcementMode="advisory")
    actions = [copy.deepcopy(v) for v in VIOLATIONS]
    for a in actions:
        a["properties"]["ruleViolated"] = "removed"
    for order in ([removed, mine], [mine, removed]):
        f = dlh.build_folder_findings([standard(LAYOUT_QN, RULE_QN)], order, actions, linked([*order, *actions], R1))
        got = f["sections"][0]["findings"]
        assert (got["latest"]["rule"], got["latest"]["enforcementMode"]) == (RULE_QN, "advisory")
        assert not any(v["action"] for v in got["violations"]) and got["notes"] == [] and got["resolved"] == []


def test_two_results_in_one_dated_report_are_not_called_undated():
    f = dlh.build_findings(LAYOUT_QN, [CONF, changed(CONF, "conf-b", rule="b")], [], linked([CONF, {"guid": "conf-b"}], R1))
    assert f["status"] == "checked" and f["notes"] == []
    f = dlh.build_findings(LAYOUT_QN, [CONF, changed(CONF, "conf-b", rule="b")], [], linked([CONF], R1))
    assert "1 other result(s) have no readable, dated survey report" in f["notes"][0]


def test_a_layout_used_by_two_rules_counts_its_problems_once():
    def under(rule, count, when):
        return {"guid": "L", "displayName": "Landing", "via": "GovernedBy", "rule": {"displayName": rule, "qualifiedName": rule}, "notCheckedBy": None,
                "findings": {"status": "checked", "notes": [], "violations": [], "history": [], "resolved": [], "violationsKnown": True, "latest": {
                    "violationCount": count, "lastConfirmed": when, "conformingCount": None, "checkedCount": None, "violationsListed": True}}}
    two = [under("Rule A", 2, "2026-12-16T10:00:00Z"), under("Rule B", 2, "2026-12-16T10:00:00Z")]
    words = lambda layouts: run_js(f"dlProblemState({json.dumps({'state': 'read', 'layouts': layouts})}).words")  # noqa: E731
    assert words(two) == "2 problems"
    assert words([two[0], under("Rule B", 1, "2026-12-17T10:00:00Z")]) == "1 problem"       # as it was last checked
    assert words([section(None, "not-checked"), two[0]]) == "2 problems"
    assert words([*two, section(1, guid="M")]) == "3 problems in 2 layouts"
    text = card_text(layouts=two)
    assert "This folder follows one layout under 2 rules, with a result for each." in text
    assert "Landing · Rule A" in text and "Landing · Rule B" in text


def test_a_layout_the_folder_no_longer_has_is_an_earlier_one():
    f = dlh.build_folder_findings([standard(L2_QN)], [CONF, second()], VIOLATIONS,
                                  linked([CONF, second(), *VIOLATIONS], R1))
    assert [e["layoutStandard"] for e in f["earlierLayouts"]] == [LAYOUT_QN]
    assert f["sections"][0]["findings"]["resolved"] == []


def test_a_survey_that_checked_one_layout_says_so_for_the_other():
    """An Egeria that checks only one layout, or a layout given since the survey."""
    both = [standard(LAYOUT_QN, RULE_QN), standard(L2_QN, RULE2_QN)]
    first, other = dlh.build_folder_findings(both, [CONF], [], linked([CONF], R2))["sections"]
    assert first["notCheckedBy"] is None and other["findings"]["status"] == "not-checked"
    assert other["notCheckedBy"] == {"date": R2["properties"]["completionTime"], "layout": LAYOUT_QN}
    assert run_js(f"dlSectionState({json.dumps(other)})")["count"] is None
    assert "Not checked by the latest survey (2026-12-07 20:00 UTC)" in run_js(f"dlNotCheckedByText({json.dumps(other)})")
    # Checked before, but not by the latest survey: the earlier result stays, and is called that.
    other = dlh.build_folder_findings(both, [CONF, second()], [], {CONF["guid"]: [R1, R2], "conf-second": [R1]})["sections"][1]
    assert other["findings"]["status"] == "checked"
    assert run_js(f"dlNotCheckedByText({json.dumps(other)})").endswith("The result below is from an earlier one.")


def test_a_proposal_older_than_the_latest_check_is_not_shown():
    prop = PROPOSAL["conformance"]
    for when, shown in ((R1, False), (R3, True)):
        f = dlh.build_folder_findings([standard(LAYOUT_QN)], [CONF, *prop], [], {**linked([CONF], R2), **linked(prop, when)})
        assert bool(f["proposed"]) is shown


def test_the_card_shows_one_section_for_each_layout_and_one_layout_as_before():
    f = dlh.build_folder_findings([standard("First"), standard("Second")], [], [], {})["sections"]
    text = card_text(layouts=f)
    assert text.count("Follows ") == 2 and any("follows 2 layouts" in t for t in text)
    text = card_text(layouts=f[:1])
    assert text.count("Follows ") == 1 and not any("layouts, and is checked" in t for t in text)


# ── Whose survey it was ──────────────────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("surveyed, shown, says", [
    (FOLDER_GUID, True, " in a survey of this folder"), ("above", True, " in the survey of Top store"), ("above", False, ""), (None, True, "")],
    ids=["own", "folder-above", "hidden-folder", "not-recorded"])
def test_the_card_says_whose_survey_it_was_unless_that_folder_is_hidden(platform, api, surveyed, shown, says):
    r = report("r", "2026-12-17T10:00:00+00:00")
    r["elementHeader"]["anchor"]["classificationProperties"]["anchorGUID"] = surveyed
    platform.conformance = [CONF]
    platform.related[(CONF["guid"], "ReportedAnnotation")] = [r]
    if shown:
        platform.elements["above"] = el("above", "FileFolder", displayName="Top store")
    got = api.get(CARD)
    latest = got.json()["layouts"][0]["findings"]["latest"]
    assert run_js(f"dlCheckedText({json.dumps(latest)})") .startswith("Checked 2026-12-17 10:00 UTC" + says + ", by ")
    assert "surveyed" not in latest and (shown or "above" not in got.text)


def test_a_child_checked_later_on_its_own_shows_that_check(platform, api):
    parents, own = report("p", "2026-12-16T10:00:00+00:00"), report("o", "2026-12-17T10:00:00+00:00")
    parents["elementHeader"]["anchor"]["classificationProperties"]["anchorGUID"] = "above"
    own["elementHeader"]["anchor"]["classificationProperties"]["anchorGUID"] = FOLDER_GUID
    platform.conformance = [CONF]
    platform.related[(CONF["guid"], "ReportedAnnotation")] = [own, parents]
    latest = api.get(CARD).json()["layouts"][0]["findings"]["latest"]
    assert latest["surveyOf"] == {"own": True} and latest["lastConfirmed"].startswith("2026-12-17")


# ── The tree ─────────────────────────────────────────────────────────────────────────────────────────────

def folder_el(guid, path=""):
    return el(guid, "FileFolder", displayName=guid, pathName=path)


def use_folders(platform, api, parents, *guids):
    """The use route's folders, by GUID, with `parents` {child: parent} as the FolderHierarchy links."""
    platform.related[(RULE_GUID, "GovernedBy")] = [folder_el(g) for g in guids]
    for child, parent in parents.items():
        platform.related[(child, "FolderHierarchy")] = [folder_el(parent)]
    return {f["guid"]: f for f in api.get(f"{LIST}/{SCHEMA_GUID}/use").json()["folders"]}


def test_the_folders_above_are_read_through_the_links_nearest_first(platform, api):
    got = use_folders(platform, api, {"run": "batches", "batches": "store"}, "store", "run")
    assert [p["guid"] for p in got["run"]["parents"]] == ["batches", "store"] and got["store"]["parents"] == []


def test_a_loop_of_links_ends(platform, api):
    got = use_folders(platform, api, {"a": "b", "b": "a"}, "a", "b")
    assert [p["guid"] for p in got["a"]["parents"]] == ["b"] and [p["guid"] for p in got["b"]["parents"]] == ["a"]


def test_a_folder_above_several_is_read_once_and_remembered(platform, api, monkeypatch):
    asked, dl = [], dlh._pyegeria()["dl"]
    real = type(dl).async_related

    async def counting(self, client, guid, relationship, start_at_end=1):
        if relationship == "FolderHierarchy":
            assert start_at_end == 2                                 # the nested folder is at end 2
            asked.append(guid)
        return await real(self, client, guid, relationship, start_at_end)
    monkeypatch.setattr(type(dl), "async_related", counting)
    parts = dlh._pyegeria()
    monkeypatch.setattr(dlh, "_pyegeria", lambda: {**parts, "dl": dl})
    use_folders(platform, api, {"a": "top", "b": "top", "c": "top"}, "a", "b", "c")
    assert sorted(asked) == ["a", "b", "c", "top"]
    dlh._use_cache.clear()                                           # as when another layout has the same folders
    api.get(f"{LIST}/{SCHEMA_GUID}/use")
    assert len(asked) == 4
    api.get(f"{LIST}/{SCHEMA_GUID}/use?fresh=true")
    assert len(asked) == 8


def test_links_that_cannot_be_read_are_said_never_taken_as_no_folder_above(platform, api):
    platform.fail_relationships.add("FolderHierarchy")
    got = use_folders(platform, api, {}, "a")
    assert got["a"]["parentsRead"] is False
    layouts = [{"displayName": "A", "guid": "l", "useRead": True, "folders": list(got.values())}]
    assert "could not be read, so they may be in the wrong place: a." in run_js(f"dlFoldersIncomplete({json.dumps(layouts)}, false)")[0]


def row(name, *parents, path="", read=True):
    return {"guid": name, "displayName": name, "path": path, "parentsRead": read, "applied": [{"guid": "l", "displayName": "L"}],
            "parents": [{"guid": p, "displayName": p, "path": ""} for p in parents]}


def tree(rows, pick="[n.row.guid, n.depth, n.between.join('/')]"):
    return run_js(f"dlFolderTree({json.dumps(rows)}).map(function(n) {{ return {pick}; }})")


NESTED = [row("alpha", "batches", "store"), row("beta", "batches", "store"), row("other"), row("store")]


def test_nothing_nested_is_the_flat_list():
    assert tree([row("a"), row("b", "not-listed")]) == [["a", 0, ""], ["b", 0, ""]]
    assert run_js("dlBelowState([], {}, true)") is None              # no second number on a row with nothing under it


def test_folders_with_no_layout_in_between_are_text_not_rows():
    assert tree(NESTED) == [["other", 0, ""], ["store", 0, ""], ["alpha", 1, "batches"], ["beta", 1, "batches"]]


def test_three_levels_count_each_folder_once():
    rows = [row("a"), row("b", "a"), row("c", "b", "a")]
    assert tree(rows, "[n.row.guid, n.depth, n.below.map(function(r) { return r.guid; }), n.above.map(function(r) { return r.guid; })]") == [
        ["a", 0, ["b", "c"], []], ["b", 1, ["c"], ["a"]], ["c", 2, [], ["b", "a"]]]


@pytest.mark.parametrize("rows", [[row("a", "b"), row("b", "a")], [row("a", "b", "c"), row("b", "c", "a"), row("c", "a", "b")]])
def test_in_a_loop_each_folder_appears_once(rows):
    assert sorted(g for g, *_ in tree(rows)) == [r["guid"] for r in rows]


def test_nested_by_path_but_not_linked_is_shown_apart_with_a_note_that_fits_a_hidden_folder_too():
    rows = [row("child", path="/s/hidden/child"), row("near", path="/s/nearby"), row("store", path="/s/")]
    got = run_js(f"dlFolderTree({json.dumps(rows)}).map(function(n) {{ return [n.row.guid, n.depth, dlByPathText(n)]; }})")
    note = "inside store by its path, but Egeria shows no link between them, so a survey of store may not check this one"
    assert got == [["child", 0, note], ["near", 0, note], ["store", 0, ""]]
    linked_row = [row("child", "store", path="/s/child"), rows[2]]
    assert run_js(f"dlFolderTree({json.dumps(linked_row)}).map(dlByPathText)") == ["", ""]
    assert run_js(f"dlFolderTree({json.dumps([row('x', path='/s/x', read=False), rows[2]])}).map(dlByPathText)") == ["", ""]


@pytest.mark.parametrize("results, reading, words", [
    ({"a": checked(3), "b": checked(0)}, False, "3 in folders inside it"), ({"a": checked(0), "b": checked(0)}, False, "none in folders inside it"),
    ({"a": checked(3)}, False, "3 in folders inside it, still counting"), ({"a": checked(0)}, False, "counting the folders inside it…"),
    ({"a": checked(0), "b": checked(0)}, True, "counting the folders inside it…"),
    ({"a": checked(0), "b": None}, False, "1 folder inside it with no full count"),
    ({"a": checked(2, None), "b": unchecked("not-checked")}, False, "2 in folders inside it, 2 folders inside it with no full count")])
def test_the_number_below_is_never_zero_before_it_is_counted(results, reading, words):
    assert run_js(f"dlBelowState([{{guid: 'a'}}, {{guid: 'b'}}], {json.dumps(results)}, {json.dumps(reading)})")["words"] == words


@pytest.mark.parametrize("own, inside, words", [
    (checked(0), 3, "none here, 3 in folders inside it"), (checked(2), 3, "2 problems here, 3 in folders inside it"),
    (checked(0), 0, "no problems here, none in folders inside it"), (unchecked("not-checked"), 3, "not yet checked; 3 in folders inside it")])
def test_a_rows_own_problems_and_those_inside_it_cannot_be_read_as_one(own, inside, words):
    r = {"a": own, "b": checked(inside)}
    assert run_js(f"dlRowProblemsText(dlProblemState({json.dumps(r)}.a), dlBelowState([{{guid: 'b'}}], {json.dumps(r)}, false))") == words
    assert run_js(f"dlRowProblemsText(dlProblemState({json.dumps(checked(2))}), null)") == "2 problems"


def test_the_checked_line_gives_the_first_date_only_when_it_was_another_time():
    at, before = "2026-12-17T10:00:00+00:00", "2026-12-10T09:00:00+00:00"
    say = lambda found: run_js(f"dlCheckedText({json.dumps({'lastConfirmed': at, 'found': found, 'producer': 'Egeria'})})")
    assert say(at) == say(None) == "Checked 2026-12-17 10:00 UTC, by Egeria."
    assert say(before) == "Checked 2026-12-17 10:00 UTC, by Egeria. First found 2026-12-10 09:00 UTC."


def test_the_page_on_the_right_belongs_to_the_tab_and_no_button_is_left_unstyled():
    src = (MODULE / "static" / "directory-layouts-ui.js").read_text()
    assert "open.spec ? 'specifications' : open.layout || open.from ? 'layouts' : 'folders') === view ? open : null" in src
    pane = src[src.index("shown && shown.folder ? React.createElement('div', null,"):]
    assert "open.folder" not in pane and "open.spec" not in pane and "open.layout" not in pane
    for part in src.split("createElement('button', ")[1:]:
        assert "style:" in part[:420], part[:120]


def shown(q, only, results):
    return run_js(f"dlShownNodes(dlFolderTree({json.dumps(NESTED)}), {json.dumps(q)}, {json.dumps(only)}, {json.dumps(results)})"
                  ".map(function(n) { return [n.row.guid, n.dim]; })")


def test_a_match_keeps_the_folders_above_it_in_sight():
    assert shown("beta", False, {}) == [["store", True], ["beta", False]]
    assert shown("", False, {}) == [["other", False], ["store", False], ["alpha", False], ["beta", False]]


def test_only_with_problems_keeps_a_clean_folder_above_one_with_problems():
    results = {"other": checked(0), "store": checked(0), "alpha": checked(0), "beta": checked(3)}
    assert [g for g, _ in shown("", True, results)] == ["store", "beta"]


def test_closing_a_row_hides_everything_under_it():
    nodes = f"dlFolderTree({json.dumps([row('a'), row('b', 'a'), row('c', 'b', 'a'), row('d')])})"
    assert run_js(f"dlOpenNodes({nodes}, {{a: true}}).map(function(n) {{ return n.row.guid; }})") == ["a", "d"]


def test_the_card_links_to_the_folder_above_and_the_folders_inside():
    place = {"inside": {"guid": "s", "displayName": "store"}, "note": "", "folders": [{"guid": "b", "displayName": "beta", "words": "3 problems"}]}
    text = card_text(layouts=[standard("L") | {"findings": dlh.build_findings("L", [], [], {})}], place=place)
    assert "store" in text[text.index("Inside "):text.index("Folders inside with their own layout: ")]
    assert "beta" in text and " (3 problems)" in text


def test_rows_open_and_close_from_the_keyboard():
    src = (MODULE / "static" / "directory-layouts-ui.js").read_text()
    assert "'aria-expanded': flip.open" in src and "ArrowLeft" in src and "tabIndex: 0" in src


# ── One real survey of a store with nested folders ───────────────────────────────────────────────────────

NESTED_SURVEY = fixture("14-nested-survey.json")


@pytest.fixture
def nested(platform, monkeypatch):
    """Answers each read with what Egeria answered. A read that wasn't recorded fails, also one from the wrong end."""
    class DL:
        async def async_related(self, client, guid, relationship, start_at_end=1):
            return NESTED_SURVEY["related"][f"{guid} {relationship} {start_at_end}"]

        async def async_retrieve(self, client, path, **guids):
            return NESTED_SURVEY["elements"][next(iter(guids.values()))]

    parts = dlh._pyegeria()

    class Discovery(parts["DataDiscovery"]):
        async def _async_get_layout_conformance(self, guid, start_from=0, page_size=100):
            return NESTED_SURVEY["conformance"][guid][start_from:start_from + page_size]

        async def _async_get_path_violations(self, guid, start_from=0, page_size=100):
            return NESTED_SURVEY["violations"][guid][start_from:start_from + page_size]

    platform.layouts = NESTED_SURVEY["layouts"]
    monkeypatch.setattr(dlh, "_pyegeria", lambda: {**parts, "DataDiscovery": Discovery, "dl": DL()})


def folder_result(api, guid):
    return api.get(f"/api/tech-catalog/folders/{guid}/layout").json()


def test_a_real_nested_store_is_shown_as_a_tree_with_its_own_number_and_the_one_below(nested, api):
    listed = api.get(f"{LIST}?counts=false").json()["items"]
    layouts = [{**x, **api.get(f"{LIST}/{x['guid']}/use").json()} for x in listed]
    results = {g: folder_result(api, g) for g in ("store", "campaign-a", "campaign-b")}
    got = run_js(f"dlFolderTree(dlFolderRows({json.dumps(layouts)})).map(function(n) {{ var r = {json.dumps(results)}, b = dlBelowState(n.below, r, false);"
                 " return [n.row.displayName, n.depth, n.between.join('/'), dlFolderLayoutsText(n.row), dlProblemState(r[n.row.guid]).words, b && b.words]; })")
    assert got == [["Shared store", 0, "", "Store layout", "no problems", "3 in folders inside it"],
                   ["Campaign A", 1, "Campaigns", "Campaign layout 2", "3 problems", None],
                   ["Campaign B", 1, "Campaigns", "Campaign layout 2", "no problems", None]]


@pytest.mark.parametrize("guid, checked_count, count, says", [
    ("store", 18, 0, "in a survey of this folder"), ("campaign-a", 117, 3, "in the survey of Shared store"),
    ("campaign-b", 49, 0, "in the survey of Shared store")])
def test_one_real_survey_of_the_store_gives_each_folder_its_own_result(nested, api, guid, checked_count, count, says):
    got = folder_result(api, guid)
    [section] = got["layouts"]
    latest = section["findings"]["latest"]
    assert (latest["checkedCount"], latest["violationCount"], len(section["findings"]["violations"])) == (checked_count, count, count)
    assert run_js(f"dlCheckedText({json.dumps(latest)})") .startswith("Checked 2026-11-06 19:31 UTC " + says + ", by ")
    assert section["notCheckedBy"] is None and got["notes"] == []


def test_a_result_the_stores_survey_confirmed_keeps_the_date_of_the_folders_own_survey(nested, api):
    findings = folder_result(api, "campaign-a")["layouts"][0]["findings"]
    assert findings["latest"]["found"].startswith("2026-11-06T18:32") and findings["latest"]["lastConfirmed"].startswith("2026-11-06T19:31")
    assert [h["same"] for h in findings["history"]] == [True]


def test_a_result_against_the_layout_before_is_history_and_not_counted(nested, api):
    got = folder_result(api, "campaign-b")
    assert [(e["layoutStandard"], e["violationCount"]) for e in got["earlierLayouts"]] == [("DirectorySchemaType::campaign::1", 4)]
    assert run_js(f"dlProblemState({json.dumps(got)})")["words"] == "no problems"


# ── Folder layout specifications (Egeria's 0583 model) ─────────────────────────────────────────────────────
# Shapes built from source, not captured: Egeria origin/main 486eaf83f1, FolderSurveyService :1164-:1195 (the
# conformance annotation's jsonProperties name layoutSpecification, add uncheckedCount and give each violation a
# ruleId) and :1253-:1257 (a path violation's actionProperties: violationType, relativePath, layoutSpecification,
# ruleId); the specification graph is pyegeria 6.3.15's async_read_specification. Names are made up.

SPEC_QN = "DataFolderLayoutSpecification::sweep-layout::0.2.0"
SPEC_RULE_QN = "Example::LayoutStandardRule::sweep-layout::0.2.0"
SPEC_GUID, SPEC_RULE_GUID = "spec-0-2-0", "spec-rule-1"


def spec_conformance(guid="conf-spec", violations=None, score="67"):
    violations = violations if violations is not None else [
        {"violationType": "MISNAMED", "offendingPath": "run_7/result.dat", "expectedPattern": "result-{n}.dat",
         "ruleId": "sweep-layout:result-name"},
        {"violationType": "MISSING_CONTENT_FIELD", "offendingPath": "run_7/params.json", "expectedPattern": "solver",
         "ruleId": "sweep-layout:params"}]
    data = {"layoutSpecification": SPEC_QN, "rule": SPEC_RULE_QN, "enforcementMode": "ENFORCED", "checkedCount": 9,
            "uncheckedCount": 2, "violationCount": len(violations), "violations": violations}
    return {"guid": guid, "typeName": "DirectoryStructureAnnotation",
            "properties": {"annotationType": "Directory Layout Conformance", "conformanceScore": score,
                           "expression": "run_{n}/", "jsonProperties": json.dumps(data)}}


def spec_violation(guid, kind, path, rule_id):
    return {"guid": guid, "typeName": "PathViolationAnnotation",
            "properties": {"annotationType": kind.replace("_", " ").title(), "ruleViolated": SPEC_RULE_QN,
                           "offendingPath": "/store/" + path, "expectedPattern": "",
                           "actionProperties": {"violationType": kind, "relativePath": path,
                                                "layoutSpecification": SPEC_QN, "ruleId": rule_id}}}


def test_a_specification_survey_counts_every_kind_and_keeps_each_rule():
    conf = spec_conformance()
    acts = [spec_violation("pv-1", "MISNAMED", "run_7/result.dat", "sweep-layout:result-name")]
    f = dlh.build_findings(SPEC_QN, [conf], acts, linked([conf] + acts, R1))
    latest = f["latest"]
    assert f["status"] == "checked" and latest["layoutModel"] == "specification"
    assert latest["layoutStandard"] == SPEC_QN and latest["uncheckedCount"] == 2
    assert latest["verdict"] == "violations"
    assert list(latest["byType"]) == list(dlh.VIOLATION_TYPES)          # all eight, 0 included
    assert latest["byType"]["MISNAMED"] == 1 and latest["byType"]["MISSING_CONTENT_FIELD"] == 1
    assert latest["byType"]["TOO_MANY"] == 0
    rows = {r["path"]: r for r in f["violations"]}
    assert rows["run_7/result.dat"]["ruleId"] == "sweep-layout:result-name" and rows["run_7/result.dat"]["action"]
    assert rows["run_7/params.json"]["ruleId"] == "sweep-layout:params"


def test_a_specification_survey_that_found_nothing_conforms_and_no_layout_is_never_a_pass():
    conf = spec_conformance(violations=[], score="100")
    f = dlh.build_findings(SPEC_QN, [conf], [], linked([conf], R1))
    assert f["latest"]["verdict"] == "conforms" and sum(f["latest"]["byType"].values()) == 0
    none = dlh.build_findings(None, [], [], {})
    assert none["status"] == "no-layout" and none["latest"] is None


def test_an_older_model_survey_has_no_kind_counts():
    f = dlh.build_findings(LAYOUT_QN, [CONF], VIOLATIONS, linked([CONF] + VIOLATIONS, R1))
    assert f["latest"]["layoutModel"] == "template" and f["latest"]["byType"] is None


def test_a_violation_without_violation_type_is_read_from_its_annotation_type():
    a = spec_violation("pv-2", "TOO_MANY", "run_8", "r")
    del a["properties"]["actionProperties"]["violationType"]
    kind = dlh.action_view(a)["violationType"]
    from pyegeria.layout.survey_results import violation_type
    assert kind == (violation_type(a) or "")


def test_a_rule_bound_to_a_specification_gives_the_folder_that_specification(spec_platform, api):
    spec_el = el(SPEC_GUID, "DataFolderLayoutSpecification", ("AuthoredReferenceable",), qualifiedName=SPEC_QN,
                 versionIdentifier="0.2.0")
    spec_platform.related[(RULE_GUID, "DataFolderLayoutDefinition")] = [spec_el]
    spec_platform.conformance = [spec_conformance()]
    d = api.get(CARD).json()
    (layout,) = d["layouts"]
    assert layout["model"] == "specification" and layout["qualifiedName"] == SPEC_QN and layout["version"] == "0.2.0"
    assert layout["rule"]["guid"] == RULE_GUID
    assert layout["findings"]["latest"]["byType"]["MISNAMED"] == 1


def test_without_the_specification_types_the_definition_is_never_asked_for(spec_platform, api):
    spec_platform.has_specs = False
    spec_platform.fail_relationships.add("DataFolderLayoutDefinition")
    (layout,) = api.get(CARD).json()["layouts"]
    assert layout["model"] == "template"


def test_profile_and_version_and_grouping_side_by_side():
    assert dlh.profile_and_version(SPEC_QN) == ("sweep-layout", "0.2.0")
    assert dlh.profile_and_version("Other::name") == ("Other::name", "")
    rows = [{"guid": g, "qualifiedName": f"DataFolderLayoutSpecification::{p}::{v}", "version": ""}
            for g, p, v in (("a", "sweep-layout", "0.10.0"), ("b", "sweep-layout", "0.2.0"), ("c", "bids", "1.0"))]
    grouped = dlh.group_specifications(rows)
    assert [g["layout"] for g in grouped] == ["bids", "sweep-layout"]
    assert [v["version"] for v in grouped[1]["versions"]] == ["0.2.0", "0.10.0"]


GRAPH = {"specification": {"guid": SPEC_GUID, "qualifiedName": SPEC_QN, "versionIdentifier": "0.2.0",
                           "displayName": "sweep-layout 0.2.0"},
         "segments": [{"key": "run_{n}/", "segmentType": "DIRECTORY", "namePattern": "run_{n:\\d+}"},
                      {"key": "run_{n}/result-{n}.dat", "segmentType": "FILE", "namePattern": "result-{n}.dat"},
                      {"key": "notes.txt", "segmentType": "FILE", "namePattern": "notes.txt"},
                      {"key": "scratch/", "segmentType": "DIRECTORY", "namePattern": "scratch"}],
         "rules": [{"kind": "allowed", "folder": ".", "segment": "run_{n}/", "label": "sweep-layout:runs"},
                   {"kind": "required", "folder": ".", "segment": "notes.txt", "label": "sweep-layout:notes"},
                   {"kind": "unchecked", "folder": ".", "segment": "scratch/"},
                   {"kind": "required", "folder": "run_{n}/", "segment": "run_{n}/result-{n}.dat"},
                   {"kind": "allowed", "folder": "run_{n}/", "segment": "run_{n}/"}],
         "tokens": [{"segment": "run_{n}/", "field": "token:n", "tokenName": "n", "position": 1}],
         "fields": [{"key": "token:n"}], "content": [], "extends": []}


def test_the_specification_tree_and_its_graph():
    tree = dlh.specification_tree(GRAPH)
    top = [(k["namePattern"], k["kinds"]) for k in tree["children"]]
    assert top == [("notes.txt", ["required"]), ("run_{n:\\d+}", ["allowed"]), ("scratch", ["unchecked"])]
    run = tree["children"][1]
    assert run["tokens"] == [{"name": "n", "position": 1, "field": "token:n"}]
    assert [(k["namePattern"], k["repeat"]) for k in run["children"]] == [("result-{n}.dat", False), ("run_{n:\\d+}", True)]
    assert run["children"][1]["children"] == []                         # a folder inside itself is not followed
    graph = dlh.specification_mermaid(tree)
    assert graph.startswith("flowchart TD") and "==>|required|" in graph and "-.->|unchecked|" in graph
    assert '"run_{n:\\d+} (shown above)"' in graph


def test_mermaid_labels_are_escaped():
    tree = {"children": [{"namePattern": 'a"b<c>', "kinds": ["allowed"], "repeat": False, "children": []}]}
    assert 'a#quot;b#lt;c#gt;' in dlh.specification_mermaid(tree)


@pytest.fixture
def spec_platform(platform, monkeypatch):
    spec_el = el(SPEC_GUID, "DataFolderLayoutSpecification", qualifiedName=SPEC_QN, versionIdentifier="0.2.0")
    older = el("spec-0-1-0", "DataFolderLayoutSpecification",
               qualifiedName="DataFolderLayoutSpecification::sweep-layout::0.1.0", versionIdentifier="0.1.0")
    rule = el(SPEC_RULE_GUID, "LayoutStandardRule", qualifiedName=SPEC_RULE_QN, enforcementMode="advisory")
    platform.elements[SPEC_GUID] = spec_el
    platform.related[(SPEC_GUID, "DataFolderLayoutDefinition")] = [rule]
    platform.related[(SPEC_RULE_GUID, "GovernedBy")] = [FOLDER_EL]
    platform.specs, platform.has_specs = [spec_el, older], True
    parts = dlh._pyegeria()
    base = parts["ClassificationExplorer"]

    class Explorer(base):
        async def _async_get_elements(self, type_name, start_from=0, page_size=100):
            return platform.specs[start_from:start_from + page_size] or "No elements found"

    async def status(client):
        return platform.has_specs

    async def read_spec(client, guid):
        return GRAPH if guid == SPEC_GUID else None

    monkeypatch.setattr(dlh, "_pyegeria", lambda: {**parts, "ClassificationExplorer": Explorer,
                                                   "spec_status": status, "read_spec": read_spec})
    return platform


SPECS = "/api/tech-catalog/layout-specifications"


def test_the_specifications_list_puts_versions_side_by_side(spec_platform, api):
    d = api.get(SPECS).json()
    assert d["state"] == "read"
    (layout,) = d["layouts"]
    assert layout["layout"] == "sweep-layout" and [v["version"] for v in layout["versions"]] == ["0.1.0", "0.2.0"]


def test_one_specification_shows_its_tree_graph_version_and_rules_with_folders(spec_platform, api):
    d = api.get(f"{SPECS}/{SPEC_GUID}").json()
    assert d["state"] == "read" and d["version"] == "0.2.0" and d["layout"] == "sweep-layout"
    assert d["mermaidGraph"].startswith("flowchart TD") and d["tree"]["children"]
    (rule,) = d["rules"]
    assert rule["qualifiedName"] == SPEC_RULE_QN and [f["guid"] for f in rule["folders"]] == [FOLDER_GUID]


def test_a_platform_without_specifications_says_so_in_words(spec_platform, api):
    spec_platform.has_specs = False
    d = api.get(SPECS).json()
    assert d["state"] == "no-specifications" and d["layouts"] is None and "0583" in d["words"]


def test_a_pyegeria_without_specification_reads_says_not_read(platform, api):
    d = api.get(SPECS).json()            # the plain fake has no specification parts
    assert d["state"] == "not-read" and d["layouts"] is None


def test_an_element_that_is_not_a_specification_is_404(spec_platform, api):
    assert api.get(f"{SPECS}/{FOLDER_GUID}").status_code == 404


# ── Couldn't tell: an unknown answer is its own state, with why, and never "no layout" ───────────────────────

def types_say(platform, monkeypatch, which, answer, why):
    """The type lookups that also say why (a newer pyegeria)."""
    parts = dlh._pyegeria()

    async def said(client):
        return answer, why

    async def known(client):
        return True, ""

    monkeypatch.setattr(dlh, "_pyegeria", lambda: {**parts, "types_answer": known, "spec_answer": known, f"{which}_answer": said})


@pytest.mark.parametrize("which", ["types", "spec"])
@pytest.mark.parametrize("path", [LIST, CARD, SPECS, f"{SPECS}/{SPEC_GUID}", f"{SPECS}/{SPEC_GUID}/use", f"{LIST}/{SCHEMA_GUID}",
                                  f"{LIST}/{SCHEMA_GUID}/use", "/api/tech-catalog/resource-explorer-layout-checks"])
def test_an_expired_sign_in_is_a_401_so_the_page_can_renew_it(spec_platform, api, monkeypatch, which, path):
    types_say(spec_platform, monkeypatch, which, None, "sign-in")
    r = api.get(path)
    assert r.status_code == 401 and r.json()["detail"] == dlh.SIGN_IN_WORDS
    types_say(spec_platform, monkeypatch, which, True, "")                 # signed in again
    if "resource-explorer" not in path:                                     # the fake has no read behind that one
        assert api.get(path).status_code == 200


def rule_only(platform):
    """The folder has a rule, bound to a specification, and no result yet."""
    rule = el(SPEC_RULE_GUID, "LayoutStandardRule", qualifiedName=SPEC_RULE_QN, enforcementMode="advisory")
    platform.related[(FOLDER_GUID, "GovernedBy")] = [rule]
    platform.related[(FOLDER_GUID, "Schema")] = []
    platform.related[(SPEC_RULE_GUID, "DataFolderLayoutDefinition")] = [platform.elements[SPEC_GUID]]
    platform.conformance = platform.violations = []


@pytest.mark.parametrize("why, words", [("permission", "you don't have permission"), ("failed", "Try again in a minute")])
def test_a_folder_whose_layout_cannot_be_looked_up_is_not_known_with_why(spec_platform, api, monkeypatch, why, words):
    rule_only(spec_platform)
    types_say(spec_platform, monkeypatch, "spec", None, why)
    d = api.get(CARD).json()
    assert d["state"] == "not-known" and d["words"].startswith("Couldn't tell whether folders follow a layout: ") and words in d["words"]
    types_say(spec_platform, monkeypatch, "spec", True, "")
    d = api.get(CARD).json()
    assert d["state"] == "read" and d["couldntTell"] == "" and [x["guid"] for x in d["layouts"]] == [SPEC_GUID]


def test_a_pyegeria_that_does_not_say_why_still_gives_not_known(spec_platform, api):
    rule_only(spec_platform)
    spec_platform.has_specs = None
    d = api.get(CARD).json()
    assert d["state"] == "not-known" and d["words"] == dlh.could_not_tell("failed")


def test_what_was_read_is_kept_and_the_rule_is_not_called_empty(spec_platform, api, monkeypatch):
    rule = el(SPEC_RULE_GUID, "LayoutStandardRule", qualifiedName=SPEC_RULE_QN, enforcementMode="advisory")
    spec_platform.related[(FOLDER_GUID, "GovernedBy")] = [rule]
    spec_platform.related[(FOLDER_GUID, "Schema")] = []
    spec_platform.conformance, spec_platform.violations = [CONF], []
    types_say(spec_platform, monkeypatch, "spec", None, "permission")
    d = api.get(CARD).json()
    assert d["state"] == "read" and d["couldntTell"] == dlh.could_not_tell("permission") and d["rulesWithoutLayout"] == []


def test_no_specifications_found_is_not_none_published_when_it_is_not_known(spec_platform, api, monkeypatch):
    types_say(spec_platform, monkeypatch, "spec", None, "failed")
    assert api.get(SPECS).json()["state"] == "read", "what was found is shown"
    spec_platform.specs = []
    d = api.get(SPECS).json()
    assert d == {"state": "not-known", "words": dlh.could_not_tell("failed"), "layouts": None}


def test_the_page_says_couldnt_tell_never_not_yet_checked():
    folder = "{state: 'read', layouts: [], couldntTell: 'x', resourceExplorerChecks: []}"
    assert run_js(f"dlProblemState({folder})")["words"] == "couldn’t tell"
    assert run_js("dlProblemState({state: 'not-known', words: 'x'})")["words"] == "couldn’t tell"
    assert run_js("dlProblemState({state: 'read', layouts: []})")["words"] == "not yet checked"
    assert run_js("dlFailedText('Couldn’t read this layout', {expired: true, error: 'x'})").replace("’", "'") == dlh.SIGN_IN_WORDS
    assert run_js("dlFailedText('Couldn’t read this layout', {expired: false, error: 'x'})") == "Couldn’t read this layout: x"
    assert run_js("dlSpecsUnread({loading: false, data: {state: 'not-known', words: 'why'}})") == "why"
    assert run_js("dlSpecsUnread({loading: false, data: {state: 'no-specifications', words: 'none'}})") == ""


def test_the_folder_card_says_why_it_couldnt_tell_and_never_no_layout():
    said = " ".join(card_text(layouts=[], couldntTell=dlh.could_not_tell("permission")))
    assert "Couldn't tell whether folders follow a layout: you don't have permission" in said and "No layout" not in said
    assert "No layout" in " ".join(card_text(layouts=[], couldntTell=""))


def test_a_specification_names_the_layouts_it_extends():
    graph = {**GRAPH, "extends": ["DataFolderLayoutSpecification::base-layout::0.3.0", "not-a-specification-name"]}
    assert dlh.specification_view(graph)["extends"] == [{"layout": "base-layout", "version": "0.3.0"},
                                                        {"layout": "not-a-specification-name", "version": ""}]
    assert dlh.specification_view(GRAPH)["extends"] == []


# ── The page's words for specifications and the eight kinds ────────────────────────────────────────────────

def test_every_kind_the_survey_writes_has_words():
    kinds = run_js("DL_KINDS")
    assert set(dlh.VIOLATION_TYPES) <= set(kinds)


def test_no_layout_is_said_apart_from_conforms():
    assert run_js("dlRowFindings({status: 'no-layout'})")[0] == "No layout"
    assert "neither conforms nor fails" in run_js("DL_NO_LAYOUT")
    assert run_js("dlVerdictText({verdict: null})") is None
    assert run_js("dlVerdictText({verdict: 'violations'})") is None
    said = run_js("dlVerdictText({verdict: 'conforms', checkedCount: 9, uncheckedCount: 2})")
    assert said == "Conforms: no problems found in 9 checks (2 not checked)."


def test_kind_counts_say_what_was_found_and_how_many_kinds_had_none():
    by = {k: 0 for k in dlh.VIOLATION_TYPES}
    by.update(MISNAMED=2, TOO_MANY=1)
    text = run_js(f"dlByTypeText({json.dumps(by)})")
    assert text == "Too many 1 · Misnamed 2; none of the other 6 kinds."
    assert run_js(f"dlByTypeText({json.dumps({k: 0 for k in dlh.VIOLATION_TYPES})})") == \
        "None of the 8 kinds of problem was found."
    assert run_js("dlByTypeText(null)") is None


def test_model_and_versions_words():
    assert run_js("dlModelText({model: 'specification', version: '0.2.0'})") == \
        "Folder layout specification, version 0.2.0"
    assert run_js("dlModelText({model: 'template'})") == "Directory layout (the older model)"


def test_the_tree_rows_the_page_draws():
    rows = run_js(f"dlSpecTreeRows({json.dumps(dlh.specification_tree(GRAPH))})")
    assert [(r["depth"], r["name"], r["kinds"], r["repeat"]) for r in rows] == [
        (0, "notes.txt", "required", False), (0, "run_{n:\\d+}", "allowed", False),
        (1, "result-{n}.dat", "required", False), (1, "run_{n:\\d+}", "allowed", True),
        (0, "scratch", "unchecked", False)]
    assert rows[1]["tokens"] == "1: n"


def _node(name, *children, kinds=("allowed",)):
    return {"namePattern": name, "kinds": list(kinds), "tokens": [], "contentFields": [], "children": list(children), "repeat": False}


def _hidden():
    return [_node(n, kinds=("unchecked",)) for n in ("node_modules", "venv", "{hidden:[^/]*\\.log}")]


def test_the_layout_table_folds_what_it_already_showed():
    """The same names under every level (hidden files, build output, a folder with the same contents) are one row each."""
    def attempt(name):
        return _node(name, _node("deck.inp"), _node("solve.log"), *_hidden())
    tree = {"children": [_node("run_a", attempt("first"), *_hidden()), _node("run_b", attempt("second"), _node("own.txt"))]}

    def drawn(flipped="{}"):
        return run_js(f"dlSpecTreeRows({json.dumps(tree)}, {flipped}).map(function(r) {{ "
                      "return [r.depth, r.name, dlSpecFoldText(r.fold), r.id]; })")
    rows = drawn()
    assert [r[:3] for r in rows] == [
        [0, "run_a", ""], [1, "first", ""], [2, "deck.inp", ""], [2, "solve.log", ""],
        [2, "", "3 names allowed here and not checked"], [1, "", "3 names allowed here and not checked"],
        [0, "run_b", ""], [1, "second", "(the same contents as first above)"], [1, "own.txt", ""]]
    assert len({r[3] for r in rows}) == len(rows)
    # Each fold opens to exactly what it stands for, and an open folder closes.
    second = next(r[3] for r in rows if r[1] == "second")
    opened = drawn(json.dumps({second: True}))
    at = [r[1] for r in opened].index("second")
    assert [r[1] for r in opened[at + 1:at + 4]] == ["deck.inp", "solve.log", ""]
    quiet = opened[at + 3][3]
    assert [r[1] for r in drawn(json.dumps({second: True, quiet: True}))[at + 4:at + 7]] == [
        "node_modules", "venv", "{hidden:[^/]*\\.log}"]
    closed = drawn(json.dumps({rows[0][3]: True}))
    assert closed[0][:3] == [0, "run_a", "(9 rows folded)"] and closed[1][1] == "run_b"


def test_a_folder_that_only_looks_alike_is_not_folded():
    tree = {"children": [_node("a", _node("x"), _node("y")), _node("b", _node("x"), _node("y", kinds=("required",))),
                         _node("c", _node("x")), _node("d", _node("x"), _node("cache", kinds=("unchecked",)))]}
    rows = run_js(f"dlSpecTreeRows({json.dumps(tree)})")
    assert [r["name"] for r in rows] == ["a", "x", "y", "b", "x", "y", "c", "x", "d", "x", "cache"]


# ── "Layout checked": the layout as Egeria recorded it with the result, as a tree ─────────────────────────────────────

CHECKED_TEXTS = ["cae-sweep", "clinical-trials", "lakehouse-partitions"]


def checked_text(name):
    """`cae-sweep` and `clinical-trials` are as Egeria recorded them with a result. `lakehouse-partitions` is written by the rules of
    Egeria's FolderLayoutSpecification.toTemplate from the profile's translation (the same way gives cae-sweep's recorded lines)."""
    (path,) = FIX.glob(f"checked-{name}-*")
    return (gzip.decompress(path.read_bytes()) if path.suffix == ".gz" else path.read_bytes()).decode()


def run_checked(text, js):
    """`js` over `text`, which goes in on stdin: a recorded layout can be longer than a command line may be."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    src = (MODULE / "static" / "directory-layouts-ui.js").read_text()
    words = src.split("/* dl-words:begin */")[1].split("/* dl-words:end */")[0]
    out = subprocess.run([node, "-e", words + "\nvar text = require('fs').readFileSync(0, 'utf8');\n"
                          f"console.log(JSON.stringify({js}))"], input=text, capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


@pytest.mark.parametrize("name", CHECKED_TEXTS)
def test_every_line_of_a_recorded_layout_is_in_its_tree(name):
    text = checked_text(name)
    paths = run_checked(text, """(function walk(n, above) { return n.children.reduce(function(out, k) {
        return out.concat([above + k.namePattern], walk(k, above + k.namePattern)); }, []); })(dlCheckedTree(text), '')""")
    lines = [line for line in text.splitlines() if line]
    assert len(paths) == len(lines) > 100
    assert all(line == path or line.startswith(path + " [") for line, path in zip(lines, paths))


@pytest.mark.parametrize("name", CHECKED_TEXTS)
def test_a_recorded_layout_starts_closed(name):
    rows = run_checked(checked_text(name), "dlSpecTreeRows(dlCheckedTree(text), {}, true)")
    assert rows and all(r["depth"] == 0 and not (r["fold"] or {}).get("open") for r in rows)
    folder = next(r for r in rows if r["fold"] and r["fold"]["kind"] == "folder")
    opened = run_checked(checked_text(name), f"dlSpecTreeRows(dlCheckedTree(text), {json.dumps({folder['id']: True})}, true)")
    assert {r["depth"] for r in opened} == {0, 1} and not any(r["fold"]["open"] for r in opened if r["fold"] and r["depth"])


@pytest.mark.parametrize("line, names, words, role", [
    (r"baseline/{file:[^/]*\.msh} [optional] [multiple]", ["baseline/", r"{file:[^/]*\.msh}"], "allowed, may be more than one", ""),
    ("run_{y:[0-9]{4}}/", ["run_{y:[0-9]{4}}/"], "required", ""),
    ("notes.txt [required] [role=input deck]", ["notes.txt"], "required", "input deck"),
    ("{hidden:[^/]*} [unchecked]", ["{hidden:[^/]*}"], "unchecked", ""),
    # Egeria applies it only to a folder where none of the names is there.
    ("solve.log [multiple] [when absent system, attempt=*]", ["solve.log"],
     "required if there is no system and no attempt=*, may be more than one", ""),
    ("a.csv [for each sub, ses] [when present raw/x.json]", ["a.csv"], "required for each sub and ses if there is raw/x.json", ""),
    ("a.csv [optional] [new flag]", ["a.csv"], "allowed [new flag]", ""),
])
def test_a_recorded_line_is_read_from_its_end(line, names, words, role):
    got = run_js(f"dlCheckedLine({json.dumps(line)})")
    assert (got["names"], got["words"], got["role"]) == (names, words, role)


@pytest.mark.parametrize("bad", [
    "run_{n:[0-9]+/", "run_}/a", "/etc/", "a//b", "a.txt [role=odd [x]]",
    "elsewhere/b.txt",                # its folder has no line above it
    "notes.txt/b.txt",                # inside a file
])
def test_a_line_that_cant_be_read_shows_the_whole_text(bad):
    assert run_js(f"dlCheckedTree({json.dumps('run/ [optional]' + chr(10) + 'run/notes.txt' + chr(10))})") is not None
    text = "run/ [optional]\nnotes.txt\n" + bad + "\nlast.txt\n"
    assert run_js(f"dlCheckedTree({json.dumps(text)})") is None
    shown = checked_card(text)
    assert text in shown and any("can’t be shown as a tree" in s for s in shown) and "Show as text" not in shown


def checked_card(text):
    """What "Layout checked" shows once it is opened."""
    latest = {"score": 100, "checkedCount": 1, "conformingCount": 1, "violationCount": 0, "violationsListed": True, "expression": text}
    return card_text({"status": "checked", "latest": latest, "violations": [], "violationsKnown": True, "history": [],
                      "resolved": [], "notes": []}, open_checked=True)


def test_layout_checked_is_a_tree_with_its_text_one_click_away():
    shown = checked_card("run_{n:[0-9]+}/ [optional] [multiple] [role=run]\nrun_{n:[0-9]+}/kpis.json\n")
    at = shown.index("▾ Layout checked")
    assert shown[at + 1:at + 5] == ["Show as text", "Name pattern", "Rule", "Role"]
    assert "run_{n:[0-9]+}/" in shown and "allowed, may be more than one" in shown and "run" in shown
    assert "kpis.json" not in shown and any("(1 row folded)" in s for s in shown)       # closed to start with


def test_a_result_with_no_recorded_layout_shows_nothing_for_it():
    assert not any("Layout checked" in s for s in checked_card(""))


def test_a_translated_description_is_read_not_dumped():
    text = ("Translated from layout profile cae-sweep 0.3.0. Not carried: RQ-one (gap 5: a check Egeria's layouts do not have); "
            "hide rule R-x (gap 10: files the profile hides, which Egeria may report); RQ-two (a; b) (gap 5: a check Egeria's layouts do not have).")
    assert run_js(f"dlDescription({json.dumps(text)})") == {
        "text": "Translated from layout profile cae-sweep 0.3.0.", "more": None, "left": [
            {"why": "a check Egeria's layouts do not have", "items": ["RQ-one", "RQ-two (a; b)"]},
            {"why": "files the profile hides, which Egeria may report", "items": ["hide rule R-x"]}]}
    # Text of another form keeps every word.
    assert run_js("dlDescription('Runs of the press.')") == {"text": "Runs of the press.", "more": None, "left": []}
    for other in (text[:-1] + " and more words. " + "z" * 200, "word " * 100):
        got = run_js(f"dlDescription({json.dumps(other)})")
        assert got["left"] == [] and got["more"] == other.strip() and got["text"].endswith("…")
    assert run_js("dlDescription(null)")["text"] == ""


def test_the_page_has_a_layouts_tab_and_shows_each_rule_id():
    src = (MODULE / "static" / "directory-layouts-ui.js").read_text()
    assert "tabButton('specifications', 'Layouts'), tabButton('layouts', 'Found by surveys')" in src
    assert "/api/tech-catalog/layout-specifications/" in src and "'data-dl-rule-id': v.ruleId" in src
    assert "'data-dl-no-layout'" in src and "'data-dl-verdict': 'conforms'" in src


# ── The one list: layouts that come with pyegeria, and published ones ────────────────────────────────────────────

ALL = "/api/tech-catalog/layouts"


def entry(layout, source="shipped", **more):
    from types import SimpleNamespace
    return SimpleNamespace(**{**dict(layout=layout, source=source, description=f"About {layout}.", version="0.2.0", status="proposed", applies_to="any",
                                     checks=True, extends=("base",), published=(), error=None), **more})


@pytest.fixture
def lister(monkeypatch):
    """pyegeria's list_layouts, made up: one shipped layout, joined with what it is passed."""
    calls = []

    def listed(rows):
        calls.append(rows)
        return [entry("sweep-layout", published=tuple({**r, "version": r["version"]} for r in rows)), entry("base", checks=False, extends=())]
    monkeypatch.setattr(dlh, "_layout_lister", lambda: listed)
    dlh._listed.cache_clear()
    yield calls
    dlh._listed.cache_clear()


def test_all_layouts_joins_the_shipped_with_the_published(spec_platform, api, lister):
    d = api.get(ALL).json()
    assert d["files"]["state"] == "read" and d["published"] == {"state": "read", "words": "", "capped": False}
    base, sweep = d["layouts"]
    assert (base["layout"], base["checks"], base["versions"]) == ("base", False, [])
    assert sweep["extends"] == ["base"] and {v["version"] for v in sweep["versions"]} == {"0.1.0", "0.2.0"} and sweep["versions"][0]["guid"]


def test_the_files_are_read_once_for_the_same_published_layouts(spec_platform, api, lister):
    first = api.get(ALL).json()
    assert api.get(ALL).json() == first and len(lister) == 1
    spec_platform.specs = spec_platform.specs[:1]              # somebody who sees one version less
    assert [len(x["versions"]) for x in api.get(ALL).json()["layouts"]] == [0, 1] and len(lister) == 2


@pytest.mark.parametrize("break_it, state", [("none", "no-specifications"), ("old", "not-read"), ("down", "failed")])
def test_the_shipped_layouts_are_listed_when_egeria_cannot_say(platform, spec_platform, api, lister, monkeypatch, break_it, state):
    if break_it == "none":
        spec_platform.has_specs = False
    elif break_it == "old":
        parts = {k: v for k, v in dlh._pyegeria().items() if k not in ("read_spec", "spec_status")}
        monkeypatch.setattr(dlh, "_pyegeria", lambda: parts)
    else:
        async def down(*_):
            raise RuntimeError("the platform is down")
        monkeypatch.setattr(dlh, "_specifications", down)
    d = api.get(ALL).json()
    assert d["published"]["state"] == state and d["published"]["words"] and [x["layout"] for x in d["layouts"]] == ["base", "sweep-layout"]


def test_an_expired_sign_in_is_a_401_on_the_list_of_all_layouts(spec_platform, api, lister, monkeypatch):
    types_say(spec_platform, monkeypatch, "spec", None, "sign-in")
    assert api.get(ALL).status_code == 401


def test_an_older_pyegeria_lists_the_published_layouts_and_says_what_is_missing(spec_platform, api, monkeypatch):
    monkeypatch.setattr(dlh, "_layout_lister", lambda: None)
    d = api.get(ALL).json()
    assert d["files"] == {"state": "not-read", "words": dlh.NO_LIST_PYEGERIA_WORDS}
    (only,) = d["layouts"]
    assert only["layout"] == "sweep-layout" and only["source"] is None and only["checks"] is True
    assert [v["version"] for v in only["versions"]] == ["0.1.0", "0.2.0"]


def test_with_the_real_pyegeria_every_shipped_layout_is_listed_once(spec_platform, api):
    if dlh._layout_lister() is None:
        pytest.skip("this pyegeria has no list_layouts (6.3.19)")
    names = [x["layout"] for x in api.get(ALL).json()["layouts"]]
    assert len(names) == len(set(names)) and {"cae-sweep", "bids-dataset", "sweep-layout"} <= set(names)


def test_the_words_of_the_list():
    shipped = {"source": "shipped", "version": "0.3.0", "checks": True, "versions": [{"version": "0.1.0"}, {"version": ""}]}
    only = {"source": "published", "version": None, "checks": None, "versions": []}
    assert run_js(f"dlSourceText({json.dumps(shipped)})") == "Comes with pyegeria, version 0.3.0"
    assert run_js(f"[dlSourceText({json.dumps(only)}), dlSourceText({{source: null}})]") == ["Only in Egeria", ""]
    assert run_js("[true, false, null].map(function(c) { return dlChecksText({checks: c}); })") == [
        "Checks folders", "Only recognises folders", "Whether it checks folders isn’t known"]
    assert run_js(f"dlPublishedText({json.dumps(shipped)}, true)") == "Published: 0.1.0, version not recorded"
    assert run_js(f"[true, false].map(function(k) {{ return dlPublishedText({json.dumps(only)}, k); }})") == [
        "Not published here", "Whether it’s published isn’t known"]      # unread is never "not published"
    note = lambda known, **l: run_js(f"dlUnpublishedNote({json.dumps(l)}, {json.dumps(known)})")  # noqa: E731
    assert "can’t be read" in note(True, error="bad") and "isn’t known" in note(False) and "nothing to publish" in note(True, checks=False)
    assert "you may not see it" in note(True, checks=True)


def test_the_lists_of_folders_go_by_the_published_layouts_only():
    read = {"loading": False, "error": "", "data": {"published": {"state": "read", "words": "", "capped": True},
                                                      "layouts": [{"layout": "a", "versions": []}, {"layout": "b", "versions": [{"guid": "g"}]}]}}
    got = run_js(f"dlPublishedOf({json.dumps(read)})")
    assert [x["layout"] for x in got["data"]["layouts"]] == ["b"] and got["data"]["capped"] is True
    read["data"]["published"] = {"state": "failed", "words": "the platform is down"}
    assert run_js(f"dlSpecsUnread(dlPublishedOf({json.dumps(read)}))") == "The folder layout specifications could not be read: the platform is down"
    read["data"]["published"] = {"state": "not-known", "words": "why"}
    assert run_js(f"dlSpecsUnread(dlPublishedOf({json.dumps(read)}))") == "why"
    assert run_js("dlPublishedOf({loading: false, error: 'x', expired: true, data: null})") == {"loading": False, "error": "x", "expired": True, "data": None}


# ── The Folders tab on 0583: folders bound to a specification are listed (live check on Rocky, 2026-12-20) ────────

def test_the_specification_use_route_names_the_folders_its_rules_govern(spec_platform, api):
    row = api.get(f"{SPECS}/{SPEC_GUID}/use").json()
    assert row["state"] == "read" and row["useRead"] is True and row["guid"] == SPEC_GUID
    assert row["shared"] is True and row["private"] is False and row["ruleCount"] == 1
    assert row["enforcementMode"] == "advisory" and row["folderCount"] == 1
    (folder,) = row["folders"]
    assert folder["guid"] == FOLDER_GUID and set(folder) == {"guid", "displayName", "path", "parents", "parentsRead"}


def test_a_specification_no_rule_uses_has_no_folders_counted_not_unread(spec_platform, api):
    row = api.get(f"{SPECS}/spec-0-1-0/use").json()
    assert row["useRead"] is True and row["folderCount"] == 0 and row["folders"] == []


def test_the_specification_use_route_without_specifications_is_not_read_never_zero(spec_platform, api):
    spec_platform.has_specs = False
    row = api.get(f"{SPECS}/{SPEC_GUID}/use").json()
    assert row["state"] == "no-specifications" and row["useRead"] is False and row["folderCount"] is None


def test_specification_versions_become_folder_rows_beside_the_older_layouts():
    specs = [{"layout": "cae-sweep", "versions": [{"guid": "s1", "displayName": "cae-sweep 0.3.0", "version": "0.3.0"}]}]
    assert run_js(f"dlSpecItems({json.dumps(specs)}, {{}})") == [
        {"guid": "s1", "displayName": "cae-sweep 0.3.0", "model": "specification", "useRead": None, "folders": None}]
    folder = {"guid": "f1", "displayName": "cae", "path": "/landing/cae", "parents": [], "parentsRead": True}
    uses = {"s1": {"useRead": True, "folders": [folder]}}
    old = [{"guid": "d1", "displayName": "old-layout", "useRead": True, "folders": [folder]}]
    rows = run_js(f"dlFolderRows([].concat({json.dumps(old)}, dlSpecItems({json.dumps(specs)}, {json.dumps(uses)})))")
    (row,) = rows
    assert row["guid"] == "f1" and row["applied"] == [{"guid": "d1", "displayName": "old-layout"},
                                                       {"guid": "s1", "displayName": "cae-sweep 0.3.0"}]
    assert run_js(f"dlFoldersIncomplete(dlSpecItems({json.dumps(specs)}, {{}}), false)") == \
        ["Still reading the folders of 1 layout…"]


def test_the_empty_tabs_never_send_a_0583_user_to_the_older_model():
    assert "Layouts tab" in run_js("DL_LAYOUTS_NONE_SPECS")
    assert "folder layout specification" in run_js("DL_NO_FOLDERS")
    src = (MODULE / "static" / "directory-layouts-ui.js").read_text()
    assert "var folderItems = items.concat(dlSpecItems(specLayouts, specUses));" in src
    assert "dlFolderRows(folderItems)" in src
    assert "specLayouts.length ? DL_LAYOUTS_NONE_SPECS : DL_NO_LAYOUTS" in src
    assert "'/api/tech-catalog/layout-specifications/' + encodeURIComponent(g) + '/use'" in src


# ── Capped lists: Egeria lists at most maxPathViolations of a result's violations ──────────────────────────────
# Egeria origin/main 486eaf83, FolderSurveyService :107 (DEFAULT_MAX_PATH_VIOLATIONS = 100), :1174 (violationCount is the
# true total) and :1176 (the list stops at maxViolations). The page never shows the listed part as the total.

KINDS_CYCLE = ("MISNAMED", "TOO_MANY", "MISSING_CONTENT_FIELD")


def capped(total, listed):
    rows = [{"violationType": KINDS_CYCLE[i % 3], "offendingPath": f"run_{i}/x.dat", "expectedPattern": "",
             "ruleId": "r"} for i in range(listed)]
    conf = spec_conformance(violations=rows)
    return changed(conf, "conf-capped", violationCount=total)


def latest_of(conf, actions=()):
    acts = list(actions)
    return dlh.build_findings(SPEC_QN, [conf], acts, linked([conf] + acts, R1))["latest"]


def test_150_violations_with_100_listed_say_the_first_100_of_150():
    latest = latest_of(capped(150, 100))
    assert latest["violationCount"] == 150 and latest["verdict"] == "violations"
    assert latest["violationsComplete"] is False and latest["violationsListedCount"] == 100
    assert sum(latest["byType"].values()) == 100
    by = run_js(f"dlByTypeText({json.dumps(latest['byType'])}, {json.dumps(latest)})")
    assert by.startswith("Of the first 100 listed: ") and "none of the other" not in by
    note = run_js(f"dlListedOfText({json.dumps(latest)})")
    assert "first 100 of 150" in note and "maxPathViolations is 100" in note


def test_40_violations_with_none_listed_never_say_none_was_found():
    latest = latest_of(capped(40, 0))
    assert latest["violationsComplete"] is False and latest["violationsListedCount"] == 0
    assert latest["verdict"] == "violations"
    assert run_js(f"dlByTypeText({json.dumps(latest['byType'])}, {json.dumps(latest)})") is None
    note = run_js(f"dlListedOfText({json.dumps(latest)})")
    assert "lists none of its 40" in note and "None of the" not in note
    # The panel says "The finding lists no violations." only of a result whose count is 0, and not again under a Conforms line.
    src = (MODULE / "static" / "directory-layouts-ui.js").read_text()
    assert ": latest.violationCount === 0 && !dlVerdictText(latest) && _dlNote('The finding lists no violations.')," in src
    assert "dlListedOfText(latest) && React.createElement('div', { 'data-dl-listed-of': '' }" in src


def test_a_complete_list_reads_as_before():
    latest = latest_of(capped(3, 3))
    assert latest["violationsComplete"] is True and latest["violationsListedCount"] == 3
    said = run_js(f"dlByTypeText({json.dumps(latest['byType'])}, {json.dumps(latest)})")
    assert said == run_js(f"dlByTypeText({json.dumps(latest['byType'])})"), "a complete list reads as today"
    assert said.endswith("; none of the other 5 kinds.")
    assert run_js(f"dlListedOfText({json.dumps(latest)})") is None
    clean = latest_of(capped(0, 0))
    assert clean["violationsComplete"] is True and clean["verdict"] == "conforms"
    assert run_js(f"dlByTypeText({json.dumps(clean['byType'])}, {json.dumps(clean)})") == \
        "None of the 8 kinds of problem was found."


def test_a_result_with_no_recorded_count_is_neither_complete_nor_capped():
    conf = spec_conformance()
    d = json.loads(conf["properties"]["jsonProperties"])
    del d["violationCount"]
    conf["properties"]["jsonProperties"] = json.dumps(d)
    latest = latest_of(conf)
    assert latest["violationsComplete"] is None and latest["violationsListedCount"] == 2
    assert latest["violationCount"] == 2
    assert "of the first" not in run_js(f"dlByTypeText({json.dumps(latest['byType'])}, {json.dumps(latest)})").lower()
    assert run_js(f"dlListedOfText({json.dumps(latest)})") is None


def test_an_action_the_list_does_not_name_does_not_count_as_listed():
    conf = capped(150, 100)
    stray = [spec_violation("pv-x", "UNEXPECTED_FILE", "elsewhere/y", "r")]
    f = dlh.build_findings(SPEC_QN, [conf], stray, linked([conf] + stray, R1))
    latest = f["latest"]
    assert latest["violationsListedCount"] == 100 and len(f["violations"]) == 101
    assert sum(latest["byType"].values()) == 100 and latest["byType"]["UNEXPECTED_FILE"] == 0


@pytest.mark.parametrize("name", ["directory_layout_handler.py", "static/directory-layouts-ui.js"])
def test_the_quickstart_and_freshstart_copies_are_the_same(name):
    assert (MODULE / name).read_bytes() == (FRESH / name).read_bytes()


# ── Resource Explorer's own checks, of folders Egeria can't survey ────────────────────────────────────────────

RE_DATA = {"surveyedBy": "Resource Explorer", "cannotSurveyReason": "re_only", "cannotSurveyWords": "Egeria can't survey this folder",
           "detail": "summary", "checkedCount": 240, "conformingCount": 234, "violationCount": 6,
           "violationsByKind": {"MISNAMED": 4, "MISSING_REQUIRED": 2}, "uncheckedCount": 3, "layoutId": "lakehouse-partitions",
           "layoutVersion": "0.1.0", "layoutQualifiedName": "DataFolderLayoutSpecification::lakehouse-partitions::0.1.0"}
RE_PATHS = [{"violationType": "MISNAMED", "offendingPath": "sales/dt=2026-1-5", "ruleId": "PG-partition"},
            {"violationType": "UNEXPECTED", "offendingPath": "(a path with a secret-looking name)", "ruleId": "PG-partition"},
            {"violationType": "MISSING_REQUIRED", "offendingPath": "orders", "expectedPattern": "_delta_log", "ruleId": "RQ-log"}]
RE_TIME = "2026-12-23T18:00:00.000+00:00"


def re_annotation(guid="re-1", score=97, drop=(), props=None, **data):
    d = {k: v for k, v in {**RE_DATA, **data}.items() if k not in drop}
    return {"guid": guid, "typeName": "DirectoryStructureAnnotation",
            "properties": {"annotationType": dlh.RE_CHECK, "conformanceScore": score, "measurementTime": RE_TIME,
                           "measurementScope": "the whole folder",
                           "annotationSubject": "/data/f [layout_check:lakehouse-partitions]",
                           "jsonProperties": json.dumps(d), **(props or {})}}


def re_text(*annotations, layouts=(), **answer):
    checks, _ = dlh.re_checks(list(annotations))
    return card_text(layouts=list(layouts), resourceExplorerChecks=checks, **answer)


def re_card(platform, api, *annotations):
    platform.conformance = list(annotations)
    platform.related.update({(a["guid"], "ReportedAnnotation"): [R1] for a in annotations})
    return api.get(CARD).json()


def test_a_resource_explorer_check_is_shown_apart_and_never_taken_for_egerias(platform, api):
    d = re_card(platform, api, re_annotation(props={"proposedTemplate": "a/b"}))
    assert [x["findings"]["status"] for x in d["layouts"]] == ["not-checked"]     # Egeria's own check still hasn't run
    assert d["proposed"] is None and d["earlierLayouts"] == [] and d["notes"] == []
    c, = d["resourceExplorerChecks"]
    assert (c["displayName"], c["score"], c["checkedCount"], c["violationCount"]) == ("lakehouse-partitions 0.1.0", 97, 240, 6)
    assert c["measured"] == RE_TIME                                               # not the report's date
    assert "re-1" not in json.dumps(d)


def test_the_layouts_own_totals_leave_resource_explorers_result_out(platform, api):
    platform.conformance = [re_annotation()]
    platform.related[("re-1", "ReportedAnnotation")] = [R1]
    d = api.get(f"{LIST}/{SCHEMA_GUID}").json()
    assert [f["findings"]["status"] for f in d["folders"]] == ["not-checked"]
    assert d["folderTotals"] == dlh.folder_totals(d["folders"]) and "240" not in json.dumps(d["folderTotals"])


def test_the_card_marks_it_and_gives_the_reason_as_written():
    text = re_text(re_annotation())
    assert {"Resource Explorer’s check", "Egeria can't survey this folder"} <= set(text)
    assert "97% conform (234 of 240 checked), 6 problems." in text and "Misnamed 4 · Missing required 2." in text
    assert "Checked 2026-12-23 18:00 UTC, by Resource Explorer." in text
    assert not any("No layout" in s for s in text)


def test_no_list_is_not_published_never_no_problems():
    text = " ".join(re_text(re_annotation()))
    assert "The paths of these problems aren’t in the current result. See them in Resource Explorer." in text
    assert "no problems" not in text.lower() and "Path" not in re_text(re_annotation())
    text = " ".join(re_text(re_annotation(violationsNotListed="too many findings to list paths")))
    assert "aren’t in the current result (too many findings to list paths)." in text
    text = " ".join(re_text(re_annotation(violationCount=1, violationsByKind={"MISNAMED": 1})))
    assert "The path of this problem isn’t in the current result. See it in Resource Explorer." in text
    text = " ".join(re_text(re_annotation(drop=("violationCount", "conformingCount", "violationsByKind"))))
    assert "problems not recorded" in text and "The paths aren’t in the current result" in text and "Conforms" not in text


def test_an_empty_list_with_a_total_of_zero_conforms():
    text = re_text(re_annotation(score=100, detail="paths", conformingCount=240, violationCount=0, violationsByKind={}, violations=[]))
    assert "Conforms: no problems found in 240 checks (3 not checked)." in text and not any("current result" in s for s in text)


def test_an_empty_list_never_hides_a_total():
    assert "None of the 6 problems is listed. See the rest in Resource Explorer." in re_text(re_annotation(violations=[]))


def test_listed_paths_and_how_many_there_really_are():
    text = re_text(re_annotation(detail="paths", violations=RE_PATHS))
    assert {"sales/dt=2026-1-5", "Misnamed", "Unexpected", "Missing required", "Rule RQ-log"} <= set(text)
    assert "The first 3 of 6 problems are listed. See the rest in Resource Explorer." in text
    hundred = [{"violationType": "MISNAMED", "offendingPath": f"p{i}"} for i in range(100)]
    text = re_text(re_annotation(detail="paths", violationCount=250, violations=hundred))
    assert "The first 100 of 250 problems are listed. See the rest in Resource Explorer." in text
    text = re_text(re_annotation(detail="paths", violationCount=3, violations=RE_PATHS))
    assert not any("are listed" in s for s in text)


def test_a_private_layout_is_never_named(platform, api):
    hidden = "private-0123456789abcdef0123456789abcdef"
    d = re_card(platform, api, re_annotation(layoutPrivate=True, violations=RE_PATHS,
                                             props={"annotationSubject": f"/data/f [layout_check:{hidden}]"}))
    assert hidden not in json.dumps(d) and "layout_check" not in json.dumps(d)
    c, = d["resourceExplorerChecks"]
    assert c["displayName"] == "a private layout" and "lakehouse" not in json.dumps(c)
    assert not any(v["ruleId"] or v["expectedPattern"] for v in c["violations"])


CAPPED = "the walked part only: the walk was capped"


@pytest.mark.parametrize("scope, said", [
    (CAPPED, CAPPED), ("not recorded whether the whole folder was walked",) * 2, ("some new words",) * 2,
    ("The whole folder", "The whole folder"), (None, "how much of the folder was checked is not recorded")])
def test_only_the_whole_folder_conforms_and_other_words_show_as_written(scope, said):
    clean = {"score": 100, "conformingCount": 240, "violationCount": 0, "violationsByKind": {}, "violations": []}
    text = re_text(re_annotation(**clean, props={"measurementScope": scope}))
    assert f"Covers: {said}." in text and not any(s.startswith("Conforms") for s in text)
    assert "Of what was checked: 100% conform (240 of 240 checked), 0 problems." in text


def test_an_unchecked_count_that_is_missing_is_not_known_never_zero():
    assert "3 files and folders here were not checked." in re_text(re_annotation())
    assert "How much of this folder was not checked is not recorded." in re_text(re_annotation(drop=("uncheckedCount",)))
    assert not any("not checked" in s for s in re_text(re_annotation(uncheckedCount=0)))


def test_a_folder_with_both_shows_both_each_as_its_own():
    text = re_text(re_annotation(), layouts=[{"guid": "l", "displayName": "L", "via": "Schema", "rule": None,
                                              "findings": dlh.build_findings("L", [], [], {})}])
    assert "Not yet checked by a survey." in text and text.index("L") < text.index("Resource Explorer’s check")


def test_an_unreadable_result_is_said_and_a_missing_date_is_not_guessed(platform, api):
    d = re_card(platform, api, re_annotation(props={"jsonProperties": "{"}))
    assert d["resourceExplorerChecks"] == [] and "could not be read" in d["notes"][0]
    assert "Checked date not known, by Resource Explorer." in re_text(re_annotation(props={"measurementTime": None}))


RE_LIST = "/api/tech-catalog/resource-explorer-layout-checks"


@pytest.fixture
def re_platform(platform, monkeypatch):
    """The fake platform with Resource Explorer's annotations, each read with its folder, as Egeria 6.4 answers at depth 1."""
    platform.re_found, platform.re_asked = [], []

    class Explorer:
        async def _async_get_elements_by_property_value(self, value, names, type_name, **kw):
            platform.re_asked.append((value, names, type_name, kw["graph_query_depth"], kw["start_from"]))
            if isinstance(platform.re_found, Exception):
                raise platform.re_found
            return platform.re_found[kw["start_from"]:kw["start_from"] + kw["page_size"]] or "No elements found"
    parts = dlh._pyegeria()
    monkeypatch.setattr(dlh, "_pyegeria", lambda: {**parts, "ClassificationExplorer": Explorer})
    return platform


def re_found(guid, *folders, **kw):
    a = re_annotation(guid, **kw)
    return {"elementHeader": {"guid": guid}, "properties": a["properties"],
            "annotationSubjects": [{"relatedElement": f} for f in folders]}


def test_the_folders_come_with_the_annotations_and_each_is_listed_once(re_platform, api):
    re_platform.re_found = [re_found("a1", folder_el("b", "/s/b")), re_found("a2", folder_el("a", "/s/a")),
                            re_found("a3", folder_el("b", "/s/b"), layoutPrivate=True)]
    re_platform.related[("b", "FolderHierarchy")] = [folder_el("s")]
    d = api.get(RE_LIST).json()
    assert [(f["guid"], f["path"], [c["displayName"] for c in f["checks"]]) for f in d["folders"]] == [
        ("a", "/s/a", ["lakehouse-partitions 0.1.0"]), ("b", "/s/b", ["lakehouse-partitions 0.1.0", "a private layout"])]
    assert [p["guid"] for p in d["folders"][1]["parents"]] == ["s"]
    assert (d["state"], d["unplaced"], d["capped"]) == ("read", 0, False)
    assert re_platform.re_asked[0] == (dlh.RE_CHECK, ["annotationType"], "DirectoryStructureAnnotation", 1, 0)
    assert "a1" not in json.dumps(d)


def test_only_resource_explorers_name_and_only_folders_count(re_platform, api):
    egeria = re_found("e", folder_el("a"))
    egeria["properties"]["annotationType"] = dlh.CONFORMANCE
    re_platform.re_found = [egeria, re_found("x"), re_found("y", el("db", "Database"))]
    d = api.get(RE_LIST).json()
    assert d["folders"] == [] and d["unplaced"] == 2


def test_none_found_is_an_empty_list_and_a_failed_read_is_an_error(re_platform, api):
    assert api.get(RE_LIST).json()["folders"] == []
    dlh._use_cache.clear()
    re_platform.re_found = RuntimeError("Egeria did not answer")
    assert api.get(RE_LIST).status_code >= 400


def test_more_than_can_be_read_says_so(re_platform, api, monkeypatch):
    monkeypatch.setattr(dlh, "_MAX_PAGES", 1)
    re_platform.re_found = [re_found("a1", folder_el("a"))]
    assert api.get(RE_LIST).json()["capped"] is True


def test_the_checks_list_is_remembered_per_viewer(re_platform, api):
    re_platform.re_found = [re_found("a1", folder_el("a"))]
    for token, asked in (("t1", 2), ("t1", 2), ("t2", 4)):                       # two pages each time it is read
        assert api.get(RE_LIST, headers={"X-Egeria-Token": token}).json()["folders"]
        assert len(re_platform.re_asked) == asked
    api.get(RE_LIST + "?fresh=true", headers={"X-Egeria-Token": "t1"})
    assert len(re_platform.re_asked) == 6


def test_before_6_4_the_checks_say_so(re_platform, api):
    re_platform.version = (False, "6.3")
    assert api.get(RE_LIST).json()["state"] == "needs-6.4"


def js(*args):
    return ", ".join(json.dumps(a) for a in args)


def re_item(**state):
    return run_js(f"dlReItem({js({'loading': False, 'error': '', 'data': None, **state})}, true)")


RE_ROW = {"guid": "f", "displayName": "f", "path": "/s/f", "parents": [], "parentsRead": True,
          "checks": [{"displayName": "lake 0.1.0", "cannotSurveyWords": "Egeria can't survey this folder"}]}
EGERIA_ITEM = {"guid": "l", "displayName": "L", "useRead": True, "folders": [{"guid": "f", "displayName": "f", "path": "/s/f"}]}


def test_loading_and_failed_never_look_like_no_folders():
    assert run_js("dlReItem({loading: true}, false)") is None                    # not asked for yet
    loading, failed = re_item(loading=True), re_item(error="HTTP 504")
    assert run_js(f"dlFoldersIncomplete([{js(EGERIA_ITEM, loading)}], false)") == ["Still loading the folders Resource Explorer checked…"]
    assert run_js(f"dlFoldersIncomplete([{js(EGERIA_ITEM, failed)}], false)") == [
        "This list is incomplete: the folders Resource Explorer checked could not be read (HTTP 504)."]
    assert run_js(f"dlFolderRows([{js(EGERIA_ITEM, failed)}]).length") == 1      # today's rows stay
    part = re_item(data={"state": "read", "folders": [RE_ROW], "unplaced": 1, "capped": True})
    said = run_js(f"dlFoldersIncomplete([{js(part)}], false)")
    assert "only some of the folders" in said[0] and "1 result of Resource Explorer came with no folder" in said[1]
    assert re_item(data={"state": "read", "folders": [], "unplaced": 0, "capped": False}) is None


def test_a_folder_with_a_rule_and_a_check_is_one_row():
    item = re_item(data={"state": "read", "folders": [RE_ROW], "unplaced": 0, "capped": False})
    row, = run_js(f"dlFolderRows([{js(EGERIA_ITEM, item)}])")
    assert [a["displayName"] for a in row["applied"]] == ["L"] and row["checks"] == RE_ROW["checks"]
    assert run_js(f"dlFolderLayoutsText({js(row)})") == "L · lake 0.1.0"
    assert run_js(f"dlReMarkText({js(row['checks'])})") == "Resource Explorer’s check · Egeria can't survey this folder"


def re_answer(*layouts, **check):
    c = dlh.re_check_view(re_annotation(**check))
    return {"state": "read", "layouts": list(layouts), "resourceExplorerChecks": [c]}


CLEAN = {"violationCount": 0, "conformingCount": 240}


@pytest.mark.parametrize("answer, kind, count, words", [
    (re_answer(), "problems", None, "Resource Explorer’s check: 6 problems, 3 not checked"),
    (re_answer(**CLEAN), "none", None, "Resource Explorer’s check: no problems, 3 not checked"),
    (re_answer(**CLEAN, props={"measurementScope": CAPPED}), "unknown", None,
     f"Resource Explorer’s check: no problems, 3 not checked ({CAPPED})"),
    (re_answer(**CLEAN, drop=("uncheckedCount",)), "none", None, "Resource Explorer’s check: no problems"),
    (re_answer(drop=("violationCount",)), "unknown", None, "Resource Explorer’s check: problems not recorded, 3 not checked"),
    (re_answer(section(3)), "problems", 3, "3 problems; Resource Explorer’s check: 6 problems, 3 not checked"),
    (re_answer(section(0)), "problems", 0, "no problems; Resource Explorer’s check: 6 problems, 3 not checked"),
    (re_answer(section(None, "not-checked"), **CLEAN), "unknown", None, "not yet checked; Resource Explorer’s check: no problems, 3 not checked")])
def test_a_rows_problems_say_whose_they_are_and_egerias_count_stays_its_own(answer, kind, count, words):
    p = run_js(f"dlProblemState({js(answer)})")
    assert (p["kind"], p["count"], p["words"]) == (kind, count, words)


def test_the_folder_above_never_adds_them_to_egerias_number():
    below = [{"guid": "a"}, {"guid": "b"}]
    results = {"a": {"state": "read", "layouts": [section(2)]}, "b": re_answer()}
    b = run_js(f"dlBelowState({js(below, results, False)})")
    assert (b["count"], b["re"], b["unknown"]) == (2, 6, 0)
    assert b["words"] == "2 in folders inside it, 6 by Resource Explorer’s check in folders inside it"
    b = run_js(f"dlBelowState({js(below[1:], results, False)})")
    assert "none" not in b["words"]


def test_they_filter_and_nest_as_any_other_row():
    rows = [row("store"), {**RE_ROW, "applied": [], "parents": [{"guid": "store", "displayName": "store", "path": ""}]}]
    assert tree(rows) == [["store", 0, ""], ["f", 1, ""]]
    results = {"store": {"state": "read", "layouts": [section(0)]}, "f": re_answer()}

    def shown_names(q, only):
        return run_js(f"dlShownNodes(dlFolderTree({js(rows)}), {js(q, only, results)}).map(function(n) {{ return [n.row.guid, n.dim]; }})")
    assert shown_names("", True) == [["store", False], ["f", False]]
    assert shown_names("lake 0.1", False) == shown_names("resource explorer", False) == [["store", True], ["f", False]]


def test_the_list_says_when_a_folder_appears_whether_it_is_full_or_empty():
    src = (MODULE / "static" / "directory-layouts-ui.js").read_text()
    assert "A folder checked only in Resource Explorer appears here once its result is published." in src
    assert "isFolders && React.createElement('div', { 'data-dl-re-publish': ''" in src
    assert "var reStarted = !s.loading && !specs.loading;" in src                # after today's list, never before it
