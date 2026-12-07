"""F1 step 1: the cae-sweep profile against the CAE testbed's ground truth (the oracle). Data-dependent: skipped unless LAYOUT_CAE_TESTBED_DIR names a
folder made by samples/cae_testbed_lists.py from a generated testbed store, at t0, t1 and t2 (<tag>_<stage>.paths.tsv beside
ground_truth_<tag>_<stage>.json). No testbed data is committed; the testbed's generator is the source.

For tier 4 at each stage the conformance findings, in the testbed's vocabulary, must equal ground truth's expected_violations EXACTLY as (path, rule)
pairs: 4 per stage (2 UNEXPECTED_NODE, 1 MISSING_REQUIRED_NODE, 1 INVALID_NAMING_PATTERN). Tier 3 has the same campaigns without the faults: 0 findings.
A stray file added to a clean tier-3 list gives exactly one extra UNEXPECTED_NODE."""
import json
import os
from pathlib import Path

import pytest

from test_cae_sweep_profile import survey, to_testbed

DATA = os.environ.get("LAYOUT_CAE_TESTBED_DIR")
STAGES = ("t0", "t1", "t2")
# A finding's path is relative to the scanned root; ground truth's paths are relative to the store.
PREFIX = {"tier4": "tier4-full-messy/current/managed-sweeps/bucharest-tablet-compaction/",
          "tier3": "tier3-failures-drift/current/managed-sweeps/bucharest-tablet-compaction/"}

pytestmark = pytest.mark.skipif(not DATA or not Path(DATA).is_dir(), reason="LAYOUT_CAE_TESTBED_DIR (lists from samples/cae_testbed_lists.py) not set")


def lst(tag, stage):
    p = Path(DATA) / f"{tag}_{stage}.paths.tsv"
    if not p.is_file():
        pytest.skip(f"{p.name} not made")
    return p


def expected(tag, stage):
    gt = json.loads((Path(DATA) / f"ground_truth_{tag}_{stage}.json").read_text(encoding="utf-8"))
    return {(v["path"], v["violatedRule"]) for v in gt["expected_violations"]}


@pytest.mark.parametrize("stage", STAGES)
def test_tier4_matches_ground_truth(tmp_path, stage):
    got = to_testbed(survey(lst("tier4", stage), tmp_path / "o"), PREFIX["tier4"])
    want = expected("tier4", stage)
    assert len(want) == 4
    assert got == want, {"missing": sorted(want - got), "extra": sorted(got - want)}


@pytest.mark.parametrize("stage", STAGES)
def test_tier3_has_no_findings(tmp_path, stage):
    assert expected("tier3", stage) == set()
    assert to_testbed(survey(lst("tier3", stage), tmp_path / "o"), PREFIX["tier3"]) == set()


def test_mutation_stray_file_adds_one_unexpected(tmp_path):
    src = lst("tier3", "t0").read_text(encoding="utf-8").splitlines()
    dp = next(line.split("\t")[0].rsplit("/", 1)[0] for line in src if "/dp=" in line and "/attempt=" not in line)
    stray = f"{dp}/stray_notes.bak.txt"
    mutated = tmp_path / "mut.tsv"
    mutated.write_text("\n".join(sorted(src + [f"{stray}\t10"])) + "\n", encoding="utf-8")
    got = to_testbed(survey(mutated, tmp_path / "o"))
    assert got == {(stray, "UNEXPECTED_NODE")}
