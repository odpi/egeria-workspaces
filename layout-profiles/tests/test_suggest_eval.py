"""F1 step 3: the profile suggester on labelled path lists (data-dependent; skips without LAYOUT_SUGGEST_LISTS_DIR).

LAYOUT_SUGGEST_LISTS_DIR holds `<tree>.paths.tsv` for every tree below. Labels were frozen before the runs they score (names only, by category).
  SEEN   29 trees, the first evaluation's set. v0.2's accuracy on them is reported as "seen", never as validation.
  FRESH  10 trees chosen and labelled after v0, before v0.2 was written or run. The accuracy targets apply to this set.
The pin table holds each tree's measured top-1 (v0.2); a change to any tree's top-1 fails, so that it is seen and explained.
"""
import os
from pathlib import Path

import pytest

from recognizer import suggest as sg

ROOT = Path(__file__).resolve().parent.parent
LISTS = os.environ.get("LAYOUT_SUGGEST_LISTS_DIR")
pytestmark = pytest.mark.skipif(not LISTS, reason="LAYOUT_SUGGEST_LISTS_DIR not set")

CRC, DS, CRCDS, WS = "code-repo-conventions", "docs-site", "code-repo-conventions,docs-site", "workspace-repo"

# tree: (label, pinned top-1 measured by v0.2)
SEEN = {
    "spring-boot": (CRC, CRC), "kafka": (CRC, CRC), "dagster": (CRCDS, CRCDS), "iceberg": (CRCDS, CRCDS), "fastapi": (CRCDS, CRCDS),
    "airbyte": (CRCDS, CRCDS), "mkdocs-material": (CRCDS, CRCDS), "motif": (CRC, CRC), "btorch": (CRCDS, CRCDS), "koject": (CRCDS, CRCDS),
    "intellij-platform-gradle-plugin": (CRC, CRC), "ideavim": (CRC, CRC), "test-retry-gradle-plugin": (CRC, CRC),
    "smithy-typescript": (CRC, CRC), "micronaut-starter": (CRC, CRC), "egeria-docs-v6": (CRCDS, DS), "mkdocs-sample": (DS, DS),
    "trellis": (CRC, CRC), "superset": (CRCDS, CRCDS), "datahub": (CRCDS, CRCDS), "workspace-seen-1": (WS, CRC), "workspace-seen-2": (WS, CRC),
    "ds000117": ("bids-dataset", "bids-dataset"), "fea-seed-1": ("fea-sweep", "fea-sweep"), "fea-seed-2": ("fea-sweep", "fea-sweep"),
    "fea-seed-3": ("fea-sweep", "fea-sweep"), "cae-tier4-t0": ("cae-sweep", "cae-sweep"), "cae-tier4-t1": ("cae-sweep", "cae-sweep"),
    "cae-tier4-t2": ("cae-sweep", "cae-sweep"),
}
FRESH = {
    "focalboard": (CRC, CRC), "odd-platform": (CRC, CRC), "beeai-framework": (CRC, CRC), "marquez": (CRCDS, CRCDS),
    "data-prep-kit": (CRCDS, CRCDS), "open-data-contract-standard": (DS, DS), "workspace-fresh-1": (WS, CRC),
    "bids-seed-1": ("bids-dataset", "bids-dataset"), "fea-seed-4": ("fea-sweep", "fea-sweep"), "cae-tier3-t1": ("cae-sweep", "cae-sweep"),
}
TOP1_TARGET, TOP3_TARGET = 0.90, 1.0

_cache: dict = {}


def top(tree):
    if tree not in _cache:
        _cache[tree] = sg.suggest(Path(LISTS) / f"{tree}.paths.tsv", ROOT / "profiles")["top"]
    return _cache[tree]


@pytest.mark.parametrize("tree", sorted({**SEEN, **FRESH}))
def test_pinned_top1(tree):
    label, pinned = {**SEEN, **FRESH}[tree]
    assert top(tree)[0] == pinned


def test_fresh_set_meets_the_targets():
    """Measured with v0.2 on the fresh set: top-1 9/10 = 90%, top-3 10/10 = 100% (the one top-1 miss: workspace-repo, a known limit)."""
    t1 = sum(top(t)[0] == lab for t, (lab, _) in FRESH.items()) / len(FRESH)
    t3 = sum(lab in top(t) for t, (lab, _) in FRESH.items()) / len(FRESH)
    assert t1 >= TOP1_TARGET and t3 >= TOP3_TARGET, f"top-1 {t1:.0%}, top-3 {t3:.0%}"
