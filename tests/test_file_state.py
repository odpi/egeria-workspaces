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
    assert got == [{"typeName": "ContentRelevance", "properties": {
        "relevanceClass": "generated", "basis": "contentRelevanceRule: 40-generated-files", "confidence": "70"}}]
    assert _classifications("unclassified_csv.json") == []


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
def test_the_unclassified_csv_shows_nothing_never_primary_never_zero():
    c = _classifications("unclassified_csv.json")
    assert _js("(c)=>F.fileStateBadges(c)", c) == [] and _js("(c)=>F.fileStateLine(c)", c) is None


@needs_node
def test_a_confidence_of_zero_from_the_real_shape_reads_as_not_given():
    line = _js("(c)=>F.fileStateLine(c)", _classifications("plots_curve_txt_derived.json"))
    assert line["text"] == "derived (confidence not given)"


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
    assert "FileState.capBadges(" in html and "FileState.filterOptions(items)" in html and "FileState.matchesFilterKey(" in html
    assert "data-file-state-attention" in html and "data-file-state" in html
    # ContentRelevance is shown once: out of the generic Classifications block on the asset card, and out of the row's others
    assert "c.typeName !== 'ContentRelevance'" in html and "cls.typeName !== 'ContentRelevance'" in html
    assert "FileState.fileStateLine(item.classifications)" in html
