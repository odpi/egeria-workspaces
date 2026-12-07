<!-- SPDX-License-Identifier: CC-BY-4.0 -->
<!-- Copyright Contributors to the Egeria project. -->

# 8. Manufacturing

Scenarios from Coco Pharmaceuticals' manufacturing sites.

- [A tablet-compaction sweep follows its campaign layout](compaction-sweep-follows-its-layout.ipynb) (Bucharest): make a clean and a faulty
  simulation campaign from file names, write the campaign's directory layout and an enforced layout rule with Dr.Egeria, run Egeria's folder
  survey, and read back the conformance score and path violations. Then run Resource Explorer's checks on the same folders and compare.
  Expected: the clean campaign scores 100; the faulty one scores 92 with 3 violations.

  It needs a quickstart environment whose Egeria platform has directory layouts (Egeria 6.4), and it writes to the metadata repository.
  Missing files that are required only in some design points (`kpis.json`, `input_deck.inp`) are not reported by Egeria yet; the notebook says
  where they are and shows that Resource Explorer's own check finds them.

## Files

- `cae_sweep_fixture.paths.tsv`: file names for the two campaigns, copied from the
  [`trellis-layout`](https://github.com/odpi/egeria-trellis/tree/main/packages/trellis-layout) package's `samples/`.
- `cae-sweep.layout-template.txt`: the campaign layout in Egeria's template form, made from that package's `cae-sweep` profile.

----
License: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/),
Copyright Contributors to the ODPi Egeria project.
