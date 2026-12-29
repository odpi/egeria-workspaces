<!-- SPDX-License-Identifier: CC-BY-4.0 -->
<!-- Copyright Contributors to the Egeria project. -->

# Welcome to the Coco Workbooks

This repository contains a collection of workbooks and resources for the Egeria *quickstart* environment.
They implement various scenarios involving [Coco Pharmaceuticals](https://egeria-project.org/practices/coco-pharmaceuticals/).
The purpose of these workbooks is to help you understand how to use Egeria and explore its capabilities using real-world examples.

## Where to start

- **Getting Started**: Begin with the [Quickstart Guide](https://egeria-project.org/egeria-workspaces/quick-start/overview/) to set up your environment.
- **Exploring Workbooks**: The numbering of the workbook folders offers a logical flow through the workbooks. However, you can run them in the order that interests you.  There are some dependencies between the workbooks and these are explicitly called out.

  - [0. Data Governance Program](0.%20data-governance-program/README.md) - load core governance definitions created by the governance leaders.  In this set of workbooks we demonstrate the power of collaboration between governance officers.
  - [1. Coco Data Hub](1.%20coco-data-hub/README.md) - focuses on the efforts to integrate Coco's systems.  These systems are split between three estates representing the original company and two acquisitions.  They need to be integrated to support the new business strategy of personalized medicine.  Specifically, the workbooks lay out the solution components for the strategic information supply chains, load Gary Geeke's systems inventory,
    (and the systems of the Austin and Bucharest acquisitions) to map them to real systems, set up a data sharing hub to exchange data between different business units, build the [data field naming glossary](1.%20coco-data-hub/data-field-naming/README.md) used to name its data fields consistently and set up the digital products that will coordinate the data exchange between the different systems.
  - [2. Clinical Trials](2.%20clinical-trials/README.md) - demonstrates an approach to managing data received from external parties under contract as part of a regulated process.  It sets up and runs the clinical trial data pipeline and observes lineage and data quality checks. Builds on the Coco Data Hub.
  - [3. Sustainability](3.%20sustainability/README.md) - configures Egeria to support their sustainability initiative.  This also builds on the Coco Data Hub.
  - [4. Keeping Safe](4.%20keeping-safe/README.md) - looks at security and IT System Management scenarios such as supporting ISO/IEC 27001 and evaluating new security regulations.
  - [5. Sales Forecast Consolidation](5.%20sales-forecast-consolidation/walkthrough.md) - looks at how to consolidate sales forecasting data from multiple sources.
  - [6. Data Privacy](6.%20data-privacy/README.md) - looks at how to protect data privacy.
  - [7. Layout Semantics](7.%20layout-semantics/README.md) - looks at how to extract layout information from directories and files.
  - [8. Manufacturing](8.%20manufacturing/README.md) - checks that a simulation campaign at the Bucharest site follows its directory layout.

<br>

- **Contributing**: This is an ongoing project, developing new scenarios that are of relevance to many organizations - not just in the Pharmaceutical industry.  If you want to contribute, check out the [Egeria Community](https://egeria-project.org/community/).

## Setting up your Obsidian environment

This directory is set up with Egeria's Obsidian plugin that issues Dr.Egeria commands written in a markdown file.

Create a new vault for this directory:

**Select Open Vault from the File menu**
![Select Menu Option](start-up-images/open-vault-menu-option.png)

**Select the Open Folder as Vault option**
![Check Plugins](start-up-images/open-folder-as-vault.png)

**Select the coco-workbooks directory**
![Check Plugins](start-up-images/select-coco-workbooks.png)

**Trust the author of the vault**
![Check Plugins](start-up-images/trust-author-warning.png)

**Check the Egeria plugin is installed and close (top right)**
![Check Plugins](start-up-images/check-plugins.png)

----
License: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/),
Copyright Contributors to the ODPi Egeria project.