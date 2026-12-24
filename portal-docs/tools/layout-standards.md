<!-- SPDX-License-Identifier: CC-BY-4.0 -->
<!-- Copyright Contributors to the Egeria project. -->

# Layout standards and formats

Folder layouts (a simulation sweep, a BIDS dataset, a code repository, lakehouse partitions) are recognised by pyegeria's
layout recognition, `pyegeria.layout`, and some can also be checked.

Egeria can check those too. Publish a layout to Egeria as a **folder layout specification**, and Egeria's own folder
survey checks the folders that a layout rule applies it to. On Egeria 6.4, **Compare with Egeria** in Resource Explorer
compares what Egeria found with its own full check of the profile you chose, and shows where they agree and where they
differ. To see the published specifications and each folder's result in the Portal, open **The Catalog → Data Assets →
Directory Layouts**.

On a folder's page, open **Layout checked** to see the layout the result was checked against, as a tree of folders. It is the
layout recorded with the result, so it stays the same if the specification is published again later. For each name it says
whether it is required, allowed or unchecked, if there may be more than one, and any condition. **Show as text** gives the
recorded text, to copy.

Egeria 6.3 and earlier don't check folder layouts.

Egeria's survey can't reach every folder. Resource Explorer can check such a folder itself and publish the result. The Portal
then shows it in the Folders list and on the folder's page, marked **Resource Explorer's check**. A folder checked only in
Resource Explorer appears there once its result is published.

The list of layouts and formats is kept in one place, generated from the profiles that ship with pyegeria:

**[Layout standards and formats](https://github.com/odpi/egeria-python/blob/main/docs/layout-standards-and-formats.md)**
(in the egeria-python repository).

For each shipped layout profile it says:

- what the profile recognises;
- whether it can be published as an Egeria folder layout specification, and what the specification cannot carry (by gap
  number);
- the same for the older directory layout template, which specifications replace;
- which public notebook covers it, and how far its scenario has been taken.

It also lists Egeria's own compound asset rules (Zarr stores, XDMF with HDF5, OpenFOAM cases, Delta Lake tables,
RO-Crate and Frictionless packages) at a named Egeria build.

The page is linked rather than copied here, so it cannot go stale in the Portal's documentation.

## See also

- [Describe and check your own folder layout](your-own-layouts.md): write a layout for your team's folders, check a folder
  against it, and publish it to Egeria.
- [Every field in a layout](layout-fields.md): what each field means, whether it is needed, and what may go in it.
- [Workbook 7, layout semantics](https://github.com/odpi/egeria-workspaces/tree/main/coco-workbooks/7.%20layout-semantics):
  notebooks that walk several of these layouts.
- [Layout recognition](https://github.com/odpi/egeria-python/blob/main/docs/layout-recognition.md): how to load a
  profile, recognise a tree and check its conformance.
- [Tech Catalog](tech-catalog.md): survey reports and annotations, including Egeria's folder surveys.
