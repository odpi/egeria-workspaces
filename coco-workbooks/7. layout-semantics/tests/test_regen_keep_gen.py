# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the Egeria project.
"""The generator beside notebook 06 (D-LP-3): deterministic, synthetic, small; its truth has one of three classes per file; a rerun changes no
instrument export; the raw-edited variant changes exactly one, in place."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import regen_keep_gen as g  # noqa: E402


@pytest.mark.parametrize("seed", [1, 2, 3])
@pytest.mark.parametrize("variant", g.VARIANTS)
def test_same_seed_same_tree(seed, variant):
    assert g.generate(seed, variant) == g.generate(seed, variant)


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_small_synthetic_and_classed(seed):
    files, truth = g.generate(seed)
    assert set(files) == set(truth) and len(files) <= 200
    assert set(truth.values()) == set(g.CLASSES)
    project = {p.split("/")[0] for p in files}
    assert len(project) == 1 and project.pop().startswith("analysis-")
    for p, body in files.items():
        assert p.isascii() and not p.startswith("/") and ".." not in p.split("/")
        assert body.startswith(b"placeholder: ")


def test_seed_1_counts():
    files, truth = g.generate(1)
    assert len(files) == 65
    assert {c: sum(1 for v in truth.values() if v == c) for c in g.CLASSES} == {"keep": 23, "regenerable": 37, "cannot-tell": 5}


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_rerun_and_raw_edit(seed):
    clean, _ = g.generate(seed)
    rerun, _ = g.generate(seed, "rerun")
    edited, _ = g.generate(seed, "raw-edited")
    assert set(clean) == set(rerun) == set(edited)
    instrument = [p for p in clean if "/raw/instrument/" in p]
    assert all(clean[p] == rerun[p] for p in instrument)
    assert [p for p in edited if edited[p] != rerun[p]] == [sorted(instrument, key=list(clean).index)[0]]
    assert all(len(rerun[p]) != len(clean[p]) for p in clean if "/interim/" in p or "/processed/features" in p)


def test_unknown_variant():
    with pytest.raises(ValueError):
        g.generate(1, "other")


def test_write_outputs_refuses_a_non_empty_folder(tmp_path):
    (tmp_path / "x").write_text("x")
    with pytest.raises(ValueError):
        g.write_outputs(*g.generate(1), tmp_path)


def test_cli_writes_tree_paths_and_truth(tmp_path):
    assert g.main(["--seed", "1", "--out", str(tmp_path / "o")]) == 0
    lines = (tmp_path / "o" / "paths.tsv").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 65 and lines == sorted(lines)
    assert len((tmp_path / "o" / "truth.jsonl").read_text(encoding="utf-8").splitlines()) == 65
