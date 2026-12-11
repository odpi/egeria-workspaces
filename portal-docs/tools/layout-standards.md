<!-- SPDX-License-Identifier: CC-BY-4.0 -->
<!-- Copyright Contributors to the Egeria project. -->

# Layout standards and formats

Folder layouts (a simulation sweep, a BIDS dataset, a code repository, lakehouse partitions) are recognised and checked
by pyegeria's layout recognition, `pyegeria.layout`, and can be validated by Egeria itself once a layout is published as
an Egeria directory layout template and Egeria's folder survey checks it.

The list of layouts and formats is kept in one place, generated from the profiles that ship with pyegeria:

**[Layout standards and formats](https://github.com/odpi/egeria-python/blob/main/docs/layout-standards-and-formats.md)**
(in the egeria-python repository).

For each shipped layout profile it says:

- what the profile recognises;
- whether it can be published as an Egeria layout template, and what the template cannot carry (by gap number);
- which public notebook covers it, and how far its scenario has been taken.

It also lists Egeria's own compound asset rules (Zarr stores, XDMF with HDF5, OpenFOAM cases, Delta Lake tables,
RO-Crate and Frictionless packages) at a named Egeria build.

The page is linked rather than copied here, so it cannot go stale in the Portal's documentation.

## See also

- [Workbook 7, layout semantics](https://github.com/odpi/egeria-workspaces/tree/main/coco-workbooks/7.%20layout-semantics):
  notebooks that walk several of these layouts.
- [Layout recognition](https://github.com/odpi/egeria-python/blob/main/docs/layout-recognition.md): how to load a
  profile, recognise a tree and check its conformance.
- [Tech Catalog](tech-catalog.md): survey reports and annotations, including Egeria's folder surveys.
