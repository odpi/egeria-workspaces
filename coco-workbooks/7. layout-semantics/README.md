<!-- SPDX-License-Identifier: CC-BY-4.0 -->
<!-- Copyright Contributors to the Egeria project. -->

# 7. Layout semantics

Workbooks that show what the layout recognizer in pyegeria, [`pyegeria.layout`](https://github.com/odpi/egeria-python/blob/main/docs/layout-recognition.md) (in pyegeria 6.3.15 or later) can say about a folder tree, by names
(and a few named manifest fields) only.

Which layout profiles ship with pyegeria, which notebook here covers each, and what Egeria can validate of each, is
listed in [Layout standards and formats](https://github.com/odpi/egeria-python/blob/main/docs/layout-standards-and-formats.md),
a page generated from the profiles themselves.

- [05 Conformance and drift](05%20conformance-and-drift.ipynb): does a study still follow its agreed layout, and what changed since the last
  survey? Generate a synthetic BIDS-shaped tree, check it against the `bids-dataset` profile, inject deviations, survey again (95% conformant;
  13 findings), report drift (13 new since last survey), then the real ds000117 file list, reported and not scored. That part runs locally with
  Python and PyYAML. A second, **trial** part records a hand-written layout (`bids-study-template.txt`) in an Egeria 6.4 platform, has Egeria
  survey the two studies, and compares the findings (`layout_egeria.py`). It needs the network, needs pyegeria 6.3.15 or later, and
  writes elements named `trial-nb05-...`; those cells do nothing until you set `WRITE_TO_EGERIA = True` in the notebook. The Resource Explorer step is not wired up yet.
  `layout_show.py`, beside the notebooks, draws the trees and tables.
- [04a Simulation-case layout](04a%20simulation-case-layout.ipynb): which cases of a parametric FEA sweep exist, which ran, which are not part of
  the planned grid, and where are the results? Generate a synthetic CalculiX-shaped sweep, recognize it with `generic-relevance` alone
  ("497 assets") and with the `fea-sweep` profile ("1 sweep, 60 cases, 61% hidden output"), build a parameter table from the case names, check
  conformance against a declared grid, inject deviations, and report drift after cases are added. Runs locally with Python and PyYAML only; the
  Resource Explorer, Portal, Egeria and lineage steps are not wired up yet.
- [06 Regenerate or keep](06%20regenerate-or-keep.ipynb): what can be deleted because it can be made again, and what must be kept? Generate a
  synthetic analysis project, and say by names which files to keep (raw data, code), which can be regenerated (derived data, models,
  checkpoints, caches, logs) and which names cannot settle (results), with an overlay the notebook writes on `generic-relevance` (a non-default
  configuration, and it says so); show the two planted traps; then compare sizes after a rerun to find raw files that changed. The generator,
  `regen_keep_gen.py`, sits beside the notebook, and `tests/` holds only its tests. An optional cell, off by default, runs the same overlay on a
  path list you name in `LAYOUT_STORE_PATHLIST`; it reads real paths. Runs locally with Python and PyYAML only; the Egeria and lineage steps
  are not wired up yet.
- [07 Copies and versions](07%20copies-and-versions.ipynb): which of these folders are the same, which have drifted, and which are something
  else? Generate one dataset, ten copies of it and one look-alike, recognize each folder that holds `dataset.yaml` as a dataset with an overlay
  the notebook writes on `generic-relevance` (a non-default configuration, and it says so), group the datasets with identical file names using
  the recognizer's candidate-copies report, then split each group by file size into equivalent and divergent copies (a notebook step); the
  versions are the known miss. The generator, `copies_gen.py`, sits beside the notebook, and `tests/` holds only its tests. Runs locally with
  Python and PyYAML only; the Egeria and content-hash steps are not wired up yet.
- [08 One store, many layouts](08%20one-store-many-layouts.ipynb): is a shared store in order, and whose study needs attention? Generate a
  store with two parameter sweeps and one imaging study, give the store a layout of its own (`research-store-template.txt`) and each study its
  own, and check them together: the store passes while one sweep has three faults, and a fourth that only the full profile can see. That part
  runs locally. A second, **trial** part records the three layouts, advisory rules and folder links in an Egeria 6.4 platform and has one survey
  check all four folders, after first showing that a missing link leaves a study out with no error. It writes elements named `trial-nb08-...`;
  those cells do nothing until you set `WRITE_TO_EGERIA = True` in the notebook. It needs pyegeria 6.3.15 or later, as do the
  other notebooks here; releases before 6.3.13 don't carry a profile's list of files to ignore into the layout that Egeria checks.
- [09 A drug submission's folders](09%20drug-submission-folders.ipynb): are the folders of a drug submission in order before the real checks?
  Make a made-up application with three submissions, check it against the `ectd-submission` layout, check one with four faults, read the
  findings, and see what isn't checked. **Checks names only. It does not open files, compare checksums or validate a submission.** Runs
  locally. It needs pyegeria 6.3.19 or later.
