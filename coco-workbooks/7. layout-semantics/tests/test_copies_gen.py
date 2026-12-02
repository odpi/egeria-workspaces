# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the Egeria project.
"""The generator beside notebook 07 (D-LP-3): deterministic, synthetic, small; one original, ten copies and one look-alike, each copy built
as its truth class says."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import copies_gen as g  # noqa: E402


def tree(files, folder):
    return {p[len(folder) + 1:]: b for p, b in files.items() if p.startswith(folder + "/")}


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_same_seed_same_tree(seed):
    assert g.generate(seed) == g.generate(seed)


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_small_synthetic_and_counted(seed):
    files, truth = g.generate(seed)
    assert len(files) <= 250
    classes = list(truth.values())
    assert classes.count("original") == 1 and classes.count("look-alike") == 1
    assert len(classes) - 2 == 10                                   # ten copies
    assert {c: classes.count(c) for c in ("equivalent", "divergent", "version", "backup")} == \
        {"equivalent": 3, "divergent": 3, "version": 3, "backup": 1}
    for p, body in files.items():
        assert p.isascii() and not p.startswith("/") and ".." not in p.split("/")
        assert body.startswith(b"placeholder: ")
    for folder in truth:
        assert "dataset.yaml" in tree(files, folder)               # every folder, the backup included, carries the marker


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_each_copy_is_built_as_its_class_says(seed):
    files, truth = g.generate(seed)
    orig = tree(files, g.ORIGINAL)
    for folder, cls in truth.items():
        t = tree(files, folder)
        if cls in ("equivalent", "backup"):
            assert t == orig
        elif cls == "divergent":
            assert set(t) == set(orig) and 1 <= sum(1 for n in t if len(t[n]) != len(orig[n])) <= 2
        elif cls == "version":
            assert set(t) != set(orig) and len(set(t) ^ set(orig)) <= 2
        elif cls == "look-alike":
            assert len(set(t) & set(orig)) <= 2


def test_seed_1_count():
    assert len(g.generate(1)[0]) == 113


def test_write_outputs_refuses_a_non_empty_folder(tmp_path):
    (tmp_path / "x").write_text("x")
    with pytest.raises(ValueError):
        g.write_outputs(*g.generate(1), tmp_path)


def test_cli_writes_tree_paths_and_truth(tmp_path):
    assert g.main(["--seed", "1", "--out", str(tmp_path / "o")]) == 0
    lines = (tmp_path / "o" / "paths.tsv").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 113 and lines == sorted(lines)
    assert json.loads((tmp_path / "o" / "truth.json").read_text(encoding="utf-8")) == g.FOLDERS
