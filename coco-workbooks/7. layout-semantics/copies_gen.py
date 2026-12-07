# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the Egeria project.
"""A deterministic, seeded generator of one small dataset and its copies, for notebook 07 (copies and versions). Synthetic only: every name is
made up, every file is a short placeholder, and nothing is copied from a real dataset. No tool is run.

    python copies_gen.py --seed 1 --out OUT

Writes, below OUT (which must be empty or absent):
  OUT/<folder>/...     the original dataset and the folders below. The scanned root is OUT.
  OUT/paths.tsv        `path<TAB>size` of every file, sorted (the recognizer's input)
  OUT/truth.json       each dataset folder and its truth class

The original, `field-survey/`, holds a marker file `dataset.yaml`, a README, a codebook, notes and six data files. Then there are TEN copies
and ONE look-alike:
  equivalent (3)   shared/field-survey/, backup/field-survey/, field-survey (copy)/: the same names and the same bytes
  divergent  (3)   field-survey_final/, field-survey_final_v2/, desktop/field-survey/: the same names; one or two files edited
  version    (3)   versions/v1/, versions/v2/, versions/v3/: earlier or later versions, with files missing or added
  backup     (1)   field-survey.bak/: the same names and bytes, in a folder whose name says it is a backup
  look-alike (1)   field-survey-2/: a different dataset that also holds dataset.yaml (it is not a copy)

The same seed gives a byte-identical tree and truth. Standard library only; integers only.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

ORIGINAL = "field-survey"
CLASSES = ("original", "equivalent", "divergent", "version", "backup", "look-alike")
FOLDERS = {
    ORIGINAL: "original",
    "shared/field-survey": "equivalent", "backup/field-survey": "equivalent", "field-survey (copy)": "equivalent",
    "field-survey_final": "divergent", "field-survey_final_v2": "divergent", "desktop/field-survey": "divergent",
    "versions/v1": "version", "versions/v2": "version", "versions/v3": "version",
    "field-survey.bak": "backup",
    "field-survey-2": "look-alike",
}


def _body(text: str, n: int) -> bytes:
    head = f"placeholder: {text}\n"
    return (head + "x" * max(0, n - len(head) - 1) + "\n").encode("ascii")


def dataset(seed: int) -> dict:
    """The original's files: {relative name: bytes}."""
    rng = random.Random(f"copies_gen:{seed}:original")
    files = {"dataset.yaml": 120, "README.md": 400, "codebook.csv": 300, "notes.txt": 150}
    for site in sorted(rng.sample(range(1, 20), 3)):
        for year in (2024, 2025):
            files[f"data/site-{site:02d}/survey-{year}.csv"] = 500 + rng.randrange(800)
    return {name: _body(name, n) for name, n in files.items()}


def generate(seed: int) -> tuple[dict, dict]:
    """Return ({path: bytes}, {folder: truth class})."""
    rng = random.Random(f"copies_gen:{seed}:copies")
    base = dataset(seed)
    data = sorted(n for n in base if n.startswith("data/"))
    trees = {}
    for folder, cls in FOLDERS.items():
        tree = dict(base)
        if cls == "divergent":
            for name in rng.sample(data, 1 + rng.randrange(2)):     # one or two files edited in place: same name, new size
                tree[name] = _body(name, len(base[name]) + 7 + rng.randrange(90))
        elif folder == "versions/v1":
            for name in data[-2:]:                                    # an early version: the last two data files did not exist yet
                del tree[name]
        elif folder == "versions/v2":
            del tree[data[-1]]
        elif folder == "versions/v3":                                 # a later version: one more file
            tree["data/summary-2025.csv"] = _body("data/summary-2025.csv", 260)
        elif cls == "look-alike":
            tree = {"dataset.yaml": _body("dataset.yaml", 110), "README.md": _body("README.md", 380),
                    "readings/2025-q1.csv": _body("readings", 640), "readings/2025-q2.csv": _body("readings", 700),
                    "calibration.json": _body("calibration.json", 90)}
        trees[folder] = tree
    files = {f"{folder}/{name}": body for folder, tree in trees.items() for name, body in tree.items()}
    return files, dict(FOLDERS)


def write_outputs(files: dict, truth: dict, out: Path) -> Path:
    """Write the folders, paths.tsv and truth.json below OUT (absent or empty). Returns OUT/paths.tsv."""
    out = Path(out)
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise ValueError(f"{out} exists and is not an empty directory")
    out.mkdir(parents=True, exist_ok=True)
    for rel in sorted(files):
        p = out / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(files[rel])
    (out / "paths.tsv").write_bytes("".join(f"{rel}\t{len(files[rel])}\n" for rel in sorted(files)).encode("utf-8"))
    (out / "truth.json").write_text(json.dumps(truth, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return out / "paths.tsv"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    files, truth = generate(a.seed)
    try:
        write_outputs(files, truth, a.out)
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 2
    print(f"{len(files)} files written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
