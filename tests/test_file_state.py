"""File state badges (ContentRelevance only): the pure logic (tests/js/file_state.test.js), the Data Assets extractor on
real-shaped elements, and the wiring in both trees."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CC = ROOT / "compose-configs"
HANDLER_DIR = CC / "egeria-quickstart" / "PyegeriaWebHandler"
FIX = ROOT / "tests" / "fixtures" / "content_relevance"
sys.path.insert(0, str(HANDLER_DIR))

needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def _classifications(name):
    from tech_catalog_handler import _extract_classifications
    return _extract_classifications(json.loads((FIX / name).read_text())["elementHeader"])


def _js(expr, arg):
    out = subprocess.run(["node", "-e", f"const F=require({json.dumps(str(HANDLER_DIR / 'static/file-state.js'))});"
                                        f"console.log(JSON.stringify(({expr})(JSON.parse(process.argv[1]))))", json.dumps(arg)],
                         capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


@needs_node
def test_file_state_node_tests_pass():
    r = subprocess.run(["node", "--test", str(ROOT / "tests/js/file_state.test.js")], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-1000:]


def test_the_data_assets_extractor_passes_other_classifications_through_with_string_values():
    got = _classifications("run_log_generated.json")
    assert {"typeName": "ContentRelevance", "properties": {
        "relevanceClass": "generated", "basis": "contentRelevanceRule: 40-generated-files", "confidence": "70"}} in got
    # Egeria sends the confidence as a number here; the extractor hands the page a string, which the page parses
    assert "ContentRelevance" not in {c["typeName"] for c in _classifications("unclassified_csv.json")}


@needs_node
def test_run_log_from_laz_reads_as_generated_70_with_its_rule():
    line = _js("(c)=>F.fileStateLine(c)", _classifications("run_log_generated.json"))
    assert line["text"] == "generated (70% sure)" and line["basis"] == "contentRelevanceRule: 40-generated-files"
    badges = _js("(c)=>F.fileStateBadges(c)", _classifications("run_log_generated.json"))
    assert [b["label"] for b in badges] == ["generated"]


@needs_node
@pytest.mark.parametrize("name,label", [("readme_supporting.json", "supporting"), ("results_bak_archive.json", "archive"),
                                        ("scratch_work_txt_scratch.json", "scratch"), ("plots_curve_txt_derived.json", "derived")])
def test_each_classified_file_shows_its_class(name, label):
    assert [b["label"] for b in _js("(c)=>F.fileStateBadges(c)", _classifications(name))] == [label]


@needs_node
def test_the_badge_does_not_depend_on_the_file_type():
    types = {json.loads(f.read_text())["elementHeader"]["type"]["typeName"] for f in FIX.glob("*.json")}
    assert {"Document", "LogFile", "DataFile", "CSVFile"} <= types


@needs_node
def test_the_unclassified_csv_shows_nothing_never_primary_never_zero():
    c = _classifications("unclassified_csv.json")
    assert _js("(c)=>F.fileStateBadges(c)", c) == [] and _js("(c)=>F.fileStateLine(c)", c) is None


@needs_node
def test_the_real_derived_file_reads_with_its_confidence_and_rule():
    line = _js("(c)=>F.fileStateLine(c)", _classifications("plots_curve_txt_derived.json"))
    assert line["text"] == "derived (50% sure)" and line["basis"] == "contentRelevanceRule: 50-derived-directories"


@needs_node
def test_a_confidence_of_zero_in_the_real_shape_reads_as_not_given():
    c = _classifications("plots_curve_txt_derived.json")
    next(x for x in c if x["typeName"] == "ContentRelevance")["properties"]["confidence"] = "0"   # string form of a 0
    assert _js("(c)=>F.fileStateLine(c)", c)["text"] == "derived (confidence not given)"


@needs_node
def test_the_attention_line_over_the_fixture_files():
    items = [{"classifications": _classifications(f.name)} for f in sorted(FIX.glob("*.json"))]
    a = _js("(i)=>F.attention(i)", items)
    assert (a["total"], a["of"]) == (2, 6)
    assert [(p["relevanceClass"], p["count"]) for p in a["parts"]] == [("scratch", 1), ("archive", 1)]


@pytest.mark.parametrize("tree", ["egeria-quickstart", "egeria-freshstart"])
def test_wired_into_the_catalog_in_both_trees(tree):
    html = (CC / tree / "PyegeriaWebHandler" / "tech-catalog.html").read_text()
    assert "/static/file-state.js" in html
    assert "FileState.capBadges(" in html and "FileState.filterOptions(items)" in html and "FileState.matchesAnyRelevance(" in html
    assert "data-file-state-attention" in html and "data-file-state" in html
    # ContentRelevance is shown once: out of the generic Classifications block on the asset card, and out of the row's others
    assert "c.typeName !== 'ContentRelevance'" in html and "cls.typeName !== 'ContentRelevance'" in html
    assert "FileState.fileStateLine(item.classifications)" in html


@needs_node
def test_real_rows_carry_other_classifications_and_the_file_state_still_comes_first():
    """The laz elements also carry DataAssetEncoding, UsageActivity, DataScope...: those must not push the file state off
    a row, and the cap's overflow names what it cut."""
    c = _classifications("plots_curve_txt_derived.json")
    others = [{"key": x["typeName"], "label": x["typeName"]} for x in c if x["typeName"] != "ContentRelevance"]
    badges = _js("(c)=>F.fileStateBadges(c)", c)
    capped = _js("(a)=>F.capBadges(a[0], [], a[1])", [[{"key": b["key"], "label": b["label"]} for b in badges], others * 2])
    assert capped["shown"][0]["label"] == "derived" and len(capped["shown"]) == 3
    assert capped["more"] == len(others) * 2 - 2 and capped["moreTitle"].startswith("Also: ")


@needs_node
def test_the_real_csv_row_shows_plus_one():
    """The unclassified CSV carries 4 other classifications: three badges and "+1", with no file state to put first."""
    c = _classifications("unclassified_csv.json")
    others = [{"key": x["typeName"], "label": x["typeName"]} for x in c]
    assert len(others) == 4
    capped = _js("(a)=>F.capBadges([], [], a)", others)
    assert len(capped["shown"]) == 3 and capped["more"] == 1


@pytest.mark.parametrize("tree", ["egeria-quickstart", "egeria-freshstart"])
def test_relevance_keys_combine_with_or_in_the_page_filter(tree):
    html = (CC / tree / "PyegeriaWebHandler" / "tech-catalog.html").read_text()
    assert "FileState.matchesAnyRelevance(item.classifications, classifFilter)" in html
    assert "FileState.splitKeys(classifFilter).other.every(" in html
