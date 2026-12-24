# Samples for the layout-semantics notebooks

Inputs for notebooks 04a, 05 and 09. Those for 04a and 05 were in `layout-profiles/samples/` and moved here when the recognizer moved into
pyegeria (`pyegeria.layout`).

- `fea_sweep_gen.py`: a deterministic, seeded generator of CalculiX-shaped parametric-sweep trees (file NAMES only; every
  file is a one-line placeholder). CalculiX and Gmsh are named only.
- `bids_gen.py`: a deterministic, seeded generator of BIDS-shaped sample trees (empty data files, `{}` sidecars).
- `ectd_gen.py`: writes two small made-up drug applications for notebook 09, one good and one with four faults (one-line
  placeholders only; no real product, company or application number).
- `specs/`: mutation specs for the generators (`drift-a`, `drift-b`, `fea-a`, `fea-b`).
- `ds000117/`: the file list (names and sizes only) and `dataset_description.json` of the BIDS example dataset ds000117
  ("Multisubject, multimodal face processing", Wakeman, DG and Henson, RN), from bids-standard/bids-examples @
  5e00d47b6f1db106dda1b776d5243eb41b4cb95b, licensed **CC0** as its `dataset_description.json` states. No data, sidecar
  or table file is copied.

The `bids-dataset` profile these are checked against restates facts from the BIDS specification v1.11.2 (CC-BY-4.0); its
attribution is in pyegeria's `pyegeria/layout/SOURCES.md`.

Run a generator from the notebooks' folder: `python samples/bids_gen.py --seed 1 --out OUT`.
