# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the Egeria project.
"""A deterministic, seeded generator of a small analysis-project tree for notebook 06 (regenerate or keep). Synthetic only: every name is made up,
every file is a short placeholder, and nothing is copied from a real project. No tool is run.

    python regen_keep_gen.py --seed 1 --out OUT [--variant clean|rerun|raw-edited]

Writes, below OUT (which must be empty or absent):
  OUT/analysis-<name>/...   the tree (below). The scanned root is OUT, the parent of the project folder.
  OUT/paths.tsv             `path<TAB>size` of every file below OUT/analysis-<name>, sorted (the recognizer's input)
  OUT/truth.jsonl           one line per file: path and its truth class (keep, regenerable or cannot-tell)

The tree, with the truth class of each part:
  README.md, Makefile, params.yaml, environment.yml          keep (description, pipeline steps, parameters, environment)
  raw/instrument/<batch>/run-<nnn>.csv, raw/README.md        keep: the instrument exports; nothing can rebuild them
  raw/converted/run-<nnn>.parquet                            regenerable: conversions saved beside the raw data (a deliberate trap)
  src/*.py                                                   keep: the code
  src/__pycache__/*.pyc, .cache/...                          regenerable: tool caches
  interim/<batch>/run-<nnn>.clean.parquet                    regenerable: cleaned data
  processed/features.parquet, train.parquet, test.parquet    regenerable: model inputs
  processed/manual-corrections.csv                           keep: hand-made corrections stored with the derived data (a deliberate trap)
  models/model.pkl, models/checkpoints/epoch_<nn>.ckpt       regenerable: training output
  results/tables/*.csv, results/figures/*.png                cannot-tell: derived, but often kept (published); names cannot say which
  build/report.html                                          regenerable: the rendered report
  logs/<step>.log                                            regenerable: run logs
  notebooks/explore.ipynb                                    keep
  notebooks/.ipynb_checkpoints/explore-checkpoint.ipynb      regenerable: autosaved copies

Variants: `clean` is the tree as first made. `rerun` is the same project after the pipeline ran again: every derived file changes size, the raw
data does not. `raw-edited` is `rerun` with ONE raw export changed in place (same name, a different size), which should never happen.
The same seed and variant give a byte-identical tree and truth. Standard library only; integers only.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

NAMES = ("tablet-dissolution", "granule-moisture", "coating-thickness", "blend-uniformity")
VARIANTS = ("clean", "rerun", "raw-edited")
STEPS = ("clean", "features", "train", "report")
CLASSES = ("keep", "regenerable", "cannot-tell")


def _body(label: str, n: int) -> bytes:
    """A placeholder of about n bytes that says what it stands for."""
    head = f"placeholder: {label}\n"
    return (head + "x" * max(0, n - len(head) - 1) + "\n").encode("ascii")


def layout(seed: int) -> dict:
    rng = random.Random(f"regen_keep_gen:{seed}:layout")
    batches = [f"batch-{b:02d}" for b in sorted(rng.sample(range(1, 40), 3))]
    runs = {b: [f"run-{r:03d}" for r in sorted(rng.sample(range(1, 400), 4))] for b in batches}
    return {"project": f"analysis-{rng.choice(NAMES)}", "batches": batches, "runs": runs, "epochs": 5, "converted": 3}


def generate(seed: int, variant: str = "clean") -> tuple[dict, dict]:
    """Return ({path: bytes}, {path: truth class}) for the project tree. Paths start with analysis-<name>/."""
    if variant not in VARIANTS:
        raise ValueError(f"unknown variant {variant!r}; one of {VARIANTS}")
    lay = layout(seed)
    rng = random.Random(f"regen_keep_gen:{seed}:sizes")
    again = variant != "clean"
    P = lay["project"]
    files: dict = {}
    truth: dict = {}

    def put(rel: str, cls: str, n: int, label: str | None = None) -> None:
        files[f"{P}/{rel}"] = _body(label or rel.rsplit("/", 1)[-1], n)
        truth[f"{P}/{rel}"] = cls

    def derived(n: int) -> int:
        return n + (17 + n % 13 if again else 0)            # a rerun changes every derived size, deterministically

    for rel, n in (("README.md", 220), ("Makefile", 160), ("params.yaml", 90), ("environment.yml", 120)):
        put(rel, "keep", n)
    put("raw/README.md", "keep", 140)
    all_runs = [(b, r) for b in lay["batches"] for r in lay["runs"][b]]
    sizes = {br: 400 + rng.randrange(600) for br in all_runs}
    for i, (b, r) in enumerate(all_runs):
        n = sizes[(b, r)]
        if variant == "raw-edited" and i == 0:
            n += 31                                          # one raw export edited in place
        put(f"raw/instrument/{b}/{r}.csv", "keep", n)
        put(f"interim/{b}/{r}.clean.parquet", "regenerable", derived(sizes[(b, r)] // 2))   # made from the export as it was
    for b, r in all_runs[: lay["converted"]]:
        put(f"raw/converted/{r}.parquet", "regenerable", derived(sizes[(b, r)] // 3))
    for step in STEPS:
        put(f"src/{step}.py", "keep", 300 + rng.randrange(200))
        put(f"src/__pycache__/{step}.cpython-312.pyc", "regenerable", derived(250 + rng.randrange(100)))
        put(f"logs/{step}.log", "regenerable", derived(80 + rng.randrange(80)))
    for name, n in (("features", 900), ("train", 700), ("test", 300)):
        put(f"processed/{name}.parquet", "regenerable", derived(n))
    put("processed/manual-corrections.csv", "keep", 180)
    put("models/model.pkl", "regenerable", derived(1200))
    for e in range(1, lay["epochs"] + 1):
        put(f"models/checkpoints/epoch_{e:02d}.ckpt", "regenerable", derived(1000 + 10 * e))
    for t in ("summary", "by-batch", "model-metrics"):
        put(f"results/tables/{t}.csv", "cannot-tell", derived(200 + rng.randrange(100)))
    for f in ("dissolution-curve", "residuals"):
        put(f"results/figures/{f}.png", "cannot-tell", derived(600 + rng.randrange(300)))
    put("build/report.html", "regenerable", derived(800))
    for k in ("a1", "b2", "c3"):
        put(f".cache/pipeline/{k}.bin", "regenerable", derived(150))
    put("notebooks/explore.ipynb", "keep", 500)
    put("notebooks/.ipynb_checkpoints/explore-checkpoint.ipynb", "regenerable", 500)
    return files, truth


def write_outputs(files: dict, truth: dict, out: Path) -> Path:
    """Write the tree, paths.tsv and truth.jsonl below OUT (absent or empty). Returns OUT/paths.tsv."""
    out = Path(out)
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise ValueError(f"{out} exists and is not an empty directory")
    out.mkdir(parents=True, exist_ok=True)
    for rel in sorted(files):
        p = out / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(files[rel])
    (out / "paths.tsv").write_bytes("".join(f"{rel}\t{len(files[rel])}\n" for rel in sorted(files)).encode("utf-8"))
    (out / "truth.jsonl").write_bytes("".join(json.dumps({"path": rel, "class": truth[rel]}, sort_keys=True) + "\n"
                                              for rel in sorted(truth)).encode("utf-8"))
    return out / "paths.tsv"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--variant", choices=VARIANTS, default="clean")
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    files, truth = generate(a.seed, a.variant)
    try:
        write_outputs(files, truth, a.out)
    except ValueError as exc:
        print(exc, file=sys.stderr)
        return 2
    print(f"{len(files)} files written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
