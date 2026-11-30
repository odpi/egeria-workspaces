"""F1 step 1: the cae-sweep profile 0.1.0 on a committed synthetic path list (samples/cae_sweep_fixture.paths.tsv), so it runs without the CAE
testbed, and the engine hunk it needs, required.when_absent (G1), on its own. Names only: the fixture is a path list; no file is opened."""
import json
from pathlib import Path

import pytest

from recognizer import configuration as cfg
from recognizer import grammar as gm
from recognizer.layout_profile import load_profile
from recognizer.recognize import Recognizer

ROOT = Path(__file__).resolve().parent.parent
PROFILES = ROOT / "profiles"
FIXTURE = ROOT / "samples" / "cae_sweep_fixture.paths.tsv"
PROF = load_profile("cae-sweep", PROFILES)

# The recognizer's conformance statuses in the CAE testbed's vocabulary (its own structure checker's rule names). Anything else is unmapped: a test that meets it fails.
TESTBED_RULE = {
    ("structure", "missing"): "MISSING_REQUIRED_NODE",
    ("structure", "unexpected"): "UNEXPECTED_NODE",
    ("naming", "misnamed"): "INVALID_NAMING_PATTERN",
}


def to_testbed(findings, prefix=""):
    """(path, testbed rule) pairs for conformance findings; raises on a status with no testbed equivalent."""
    out = set()
    for f in findings:
        k = (f["kind"], f["status"])
        if k not in TESTBED_RULE:
            raise AssertionError(f"unmapped conformance finding {k} at {f['path']}")
        out.add((prefix + f["path"], TESTBED_RULE[k]))
    return out


def survey(pathlist: Path, outdir: Path, prof=PROF):
    Recognizer(prof).run(pathlist, outdir)
    fs = [json.loads(x) for x in (outdir / "findings.jsonl").read_text().splitlines() if x.strip()]
    return [f for f in fs if f.get("grain") == "conformance"]


C2 = "campaign=2026-11-faulty"
EXPECTED_FIXTURE = {
    (f"{C2}/dp=003_pressure=150.0_cup=0.80_fric=0.10/debug_scratch.tmp", "UNEXPECTED_NODE"),
    (f"{C2}/copy_of_dp003", "UNEXPECTED_NODE"),
    (f"{C2}/dp=004_pressure=160.0_cup=0.80_fric=0.10/kpis.json", "MISSING_REQUIRED_NODE"),
    (f"{C2}/dp_006_pressure180", "INVALID_NAMING_PATTERN"),
    (f"{C2}/dp=005_pressure=170.0_cup=0.80_fric=0.10/input_deck.inp", "MISSING_REQUIRED_NODE"),   # G1: a single-attempt DP that lost its deck
}


def test_profile_loads_and_extends_generic():
    assert PROF.profile_id == "cae-sweep"
    assert "generic-relevance" in [pid for pid, _ in PROF.composed_of]


def test_fixture_finds_each_fault_once(tmp_path):
    got = to_testbed(survey(FIXTURE, tmp_path / "o"))
    assert got == EXPECTED_FIXTURE


def test_fixture_clean_campaign_has_no_findings(tmp_path):
    got = to_testbed(survey(FIXTURE, tmp_path / "o"))
    assert not [p for p, _ in got if p.startswith("campaign=2026-11-clean/")]


def test_multi_attempt_design_points_need_no_deck_of_their_own(tmp_path):
    """The two multi-attempt DPs of the clean campaign (a retry, an abandon with no kpis.json anywhere) are conformant: when_absent selects the variant."""
    found = survey(FIXTURE, tmp_path / "o")
    assert not [f for f in found if "/dp=002_" in f["path"] or "/dp=003_pressure=175.0" in f["path"]]


def test_mapping_covers_every_emitted_status(tmp_path):
    found = survey(FIXTURE, tmp_path / "o")
    assert {(f["kind"], f["status"]) for f in found} <= set(TESTBED_RULE)


def test_mapping_rejects_an_unmapped_status():
    with pytest.raises(AssertionError, match="unmapped"):
        to_testbed([{"kind": "naming", "status": "off-grid", "path": "x"}])


# ---- G1: required.when_absent on its own --------------------------------------------------------------------------------------------------------
def _required(extra):
    base = {"id": "RQ-x", "of": "PG-x", "path": "deck.inp", "basis": "convention", "confidence": "high", "evidence": "e"}
    return gm.compile_required("t", {**base, **extra}, "p", ("convention",), ("high",), gm_rule_id())


def gm_rule_id():
    import re
    return re.compile(r"^[A-Z][A-Za-z0-9-]*$")


def test_when_absent_parses_with_of_and_path():
    assert _required({"when_absent": "attempt=*"}).when_absent == "attempt=*"
    assert _required({}).when_absent is None


@pytest.mark.parametrize("bad", ["a/b", "", ".", "{x}"])
def test_when_absent_must_be_a_one_entry_glob(bad):
    with pytest.raises(gm.GrammarError, match="when_absent"):
        _required({"when_absent": bad})


def test_when_absent_needs_of_and_path():
    raw = {"id": "RQ-x", "path": "deck.inp", "when_absent": "attempt=*", "basis": "convention", "confidence": "high", "evidence": "e"}
    with pytest.raises(gm.GrammarError, match="when_absent belongs"):
        gm.compile_required("t", raw, "p", ("convention",), ("high",), gm_rule_id())


def test_when_absent_skips_the_requirement_only_where_a_sibling_matches(tmp_path):
    lst = tmp_path / "w.tsv"
    lst.write_text("".join(f"{p}\t1\n" for p in [
        "campaign=2026-11-a/_campaign_manifest.json", "campaign=2026-11-a/_directory_schema.json", "campaign=2026-11-a/baseline/tablet_die_coarse.msh",
        "campaign=2026-11-a/dp=001_pressure=1_cup=1_fric=1/_dp_manifest.json",                         # single attempt, nothing else: deck, log, kpis missing
        "campaign=2026-11-a/dp=002_pressure=1_cup=1_fric=1/_dp_manifest.json",                         # multi attempt: nothing missing at its level
        "campaign=2026-11-a/dp=002_pressure=1_cup=1_fric=1/attempt=01/input_deck.inp",
        "campaign=2026-11-a/dp=002_pressure=1_cup=1_fric=1/attempt=01/solve.log",
        "campaign=2026-11-a/dp=002_pressure=1_cup=1_fric=1/attempt=01/attempt_status.json",
    ]))
    missing = {f["path"] for f in survey(lst, tmp_path / "o") if f["status"] == "missing"}
    assert missing == {f"campaign=2026-11-a/dp=001_pressure=1_cup=1_fric=1/{n}" for n in ("input_deck.inp", "solve.log", "kpis.json")}


def test_when_absent_enters_the_config_hash_only_when_set():
    canon = cfg.canonical(PROF)
    uses = [r for r in canon["required"] if "when_absent" in r]
    assert {r["id"] for r in uses} == {"RQ-dp-deck", "RQ-dp-log", "RQ-dp-kpis"}
    for pid in ("bids-dataset", "fea-sweep", "generic-relevance", "code-repo"):
        assert "when_absent" not in json.dumps(cfg.canonical(load_profile(pid, PROFILES))), pid


def test_unknown_required_key_is_still_refused():
    raw = {"id": "RQ-x", "of": "PG-x", "path": "deck.inp", "when_missing": "x", "basis": "convention", "confidence": "high", "evidence": "e"}
    with pytest.raises(gm.GrammarError, match="unknown key"):
        gm.compile_required("t", raw, "p", ("convention",), ("high",), gm_rule_id())
