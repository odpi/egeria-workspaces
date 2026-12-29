# Threat Models

Simon Burr's STRIDE threat models for the systems of the **Batch Manufacturing and Release** information supply chain.  There is one workbook for each system, one for the supply chain as a whole, and two that Gary Geeke loads: one to link each system to its assessment, and one to add the systems that the threat models found missing from the systems inventory.

| File | Loaded as | What it holds |
|---|---|---|
| [batch-manufacturing-threat-model.md](batch-manufacturing-threat-model.md) | `simonburr` | The method, the nine governance controls that the threat models call for, the parent blueprint for the supply chain, and its links to Simon's task, the information supply chain and his folio. |
| [austin-opcenter-mes-threat-model.md](austin-opcenter-mes-threat-model.md) | `simonburr` | Siemens Opcenter MES (Austin), AUS-SYS-022. |
| [austin-factorytalk-scada-threat-model.md](austin-factorytalk-scada-threat-model.md) | `simonburr` | Rockwell FactoryTalk SCADA (Austin), AUS-SYS-023. |
| [austin-labware-lims-threat-model.md](austin-labware-lims-threat-model.md) | `simonburr` | LabWare Enterprise LIMS (Austin), AUS-SYS-024. |
| [austin-veeva-vault-ebr-threat-model.md](austin-veeva-vault-ebr-threat-model.md) | `simonburr` | Veeva Vault EBR (Austin), AUS-SYS-026. |
| [threat-model-system-assessments.md](threat-model-system-assessments.md) | `garygeeke` | The `Assessment` link from each system in the inventory to its decision. |
| [missing-systems.md](missing-systems.md) | `garygeeke` | Five systems that the threat models depend on but the Austin systems inventory does not record (AUS-SYS-046 to AUS-SYS-050), the `DataFlow` lineage links that connect them (INT-AUS-076 to INT-AUS-081), and four lineage links missing between systems already in the inventory (INT-AUS-082 to INT-AUS-085). |

## The shape of a threat model

```
SoftwareServer (the system) --Assessment--> Decision <--SolutionDesign-- SolutionBlueprint
                                               |                              |
                                               |-- Outcome --> Risk           |-- CollectionMembership --> SolutionComponent (top level)
                                               |-- Outcome --> Control        |-- CollectionMembership --> SolutionActorRole
                                               |
                                               +-- anchors the blueprint, every component and every actor
```

* The **Decision** is the anchor.  It records what Simon concluded about the system.  The blueprint, the solution components and the actors are anchored to it, so deleting the decision deletes the threat model.
* The **solution components** are new, not the ones in the supply chain, because their descriptions are written for the threat analysis.  The system is one component; the processes, data stores, interfaces and security functions inside its boundary are nested in it with `SolutionComposition`; the neighbouring systems, identity providers, gateways, networks and suppliers outside it are separate top-level components.
* The **actors** are new solution actor roles, specific to the system: the people with legitimate access and the particular attackers considered.  Each is linked to the components it touches with `SolutionComponentActor`, whose role and description say what the interaction is and why it matters for security.
* The `CollectionMembership` from the blueprint to each top-level component and actor says what part the element plays in the model, in its membership type and rationale.
* There is one `SolutionLinkingWire` for **each STRIDE threat that applies to a data flow**.  Its label is the kind of threat and its description is how the threat would be realised on that flow.
* **Risks** are linked to their STRIDE threat (`GovernanceResponse`), scoped to the threat model component they threaten (`ScopedBy`) and linked to the controls that treat them (`GovernanceMechanism`).  The decision is linked to the risks and the controls with `Outcome`.  Risks and controls are not anchored to the decision: they outlive it.

## Loading

The workbooks need `0. data-governance-program`, `1. coco-data-hub/strategic-supply-chain-analysis.md`, and `onboarding-simon-burr.md` and `statement-of-applicability.md` from the parent directory.  Load them in the order of the table above:

```bash
dr_egeria --directive process --userid simonburr --user_pass secret batch-manufacturing-threat-model.md
```

then each system threat model as `simonburr`, and finally, because the systems are in the `business-systems` zone that Simon cannot read:

```bash
dr_egeria --directive process --userid garygeeke --user_pass secret threat-model-system-assessments.md
```

`threat-model-system-assessments.md` also needs the systems from the `1. coco-data-hub/extending-the-systems-inventory` notebook.

`missing-systems.md` is loaded as `garygeeke` in the same way.  It needs only that notebook: it adds to the systems inventory and does not refer to the threat models, so it can be loaded before or after them.

### What these workbooks need from Egeria and Dr.Egeria

These workbooks use the `Decision` type and the `Assessment` and `Outcome` relationships (open metadata model 0018), which are in Egeria from the build of 21 November 2026 (6.4).  The Dr.Egeria commands for them are in pyegeria from 6.3.3, in the Governance Officer family:

| Command | Open metadata type | Attributes used here |
|---|---|---|
| `Create Decision` | `Decision` | Display Name, Qualified Name, Summary, Description, Scope, Usage, Importance, Disposition, Implications, Notes, Category, Last Review Time, Next Review Time, Authors, Version Identifier, Content Status |
| `Link Assessment` | `Assessment` (end 1 the assessed element, end 2 the decision; a multi-link) | Assessed Element, Decision, Label, Description, Assessor, Assessor Type Name, Assessor Property Name, Assessment Time, Expiry Time, Notes |
| `Link Decision Outcome` | `Outcome` (end 1 the decision, end 2 the outcome) | Decision, Outcome, Label, Description, Importance, Disposition |

Two things to know when using them:

* `Assessment Time` must be an ISO 8601 date and time with a time zone, such as `2026-11-16T00:00:00Z`; a date alone is refused.  The other times in these workbooks are written the same way.
* `Assessment` is a multi-link.  `Link Assessment` writes an `Assessment GUID` into the processed document, and running that processed document again updates the same assessment.  Running the original `threat-model-system-assessments.md` a second time adds a second assessment of each system.

`missing-systems.md` uses three commands from other families:

| Command | What it does here | Attributes used here |
|---|---|---|
| `Create Software Server Element` (Asset Maker; needs Egeria 6.4) | Creates a `SoftwareServer` from Egeria's Software Server template, with its software capability, endpoint and connection, and links it to `Data centre::AUS-DC` with `KnownLocation` as its parent relationship | Server Name, Qualified Name, Identifier, Resource Name, Description, Category, Network Address, Capability Name, Additional Properties, Parent ID, Parent Relationship Type Name, Parent at End1 |
| `Classify Zone Membership` (Curation) | Puts the new server in the `business-systems` zone | Target Element, Zone Membership |
| `Link Data Flow` (Lineage Linker) | Adds the `DataFlow` lineage links | Element One, Element Two, Label, Description, One Way, Integration Style, Protocol, Frequency, Data Exchanged |

**It does not load completely with pyegeria 6.3.12.**  The command's advanced template offers every attribute used here.  In 6.3.12 the command sends the template's placeholders (Server Name, Resource Name, Description, Network Address and Capability Name here) and the parent relationship, so the `KnownLocation` link to the data centre is set.  It uses *Qualified Name* only to look for an existing server, and reports Identifier, Category and Additional Properties as not applied.  Until it sends those too:

* the servers are created with the qualified name `Software Server::{Server Name}`, not `SoftwareServer::{identifier}::{serial number}`.  The `Classify Zone Membership`, `Add Member to Collection` and `Link Data Flow` commands in this file still find them, because they run in the same load as the commands that create the servers, but a command in another file or a later run does not find that name;
* the identifier, category and additional properties are not set.

One thing in the existing Solution Architect commands also matters to these workbooks (as of pyegeria 6.3.12):

* `Link Component to Actor` should put the `Label` into the relationship's `role` property.  It looks first at `Solution Role`, which is the attribute that names the actor, so the role holds the actor's qualified name.

### Replacing the earlier threat models

Version 1 of these threat models was a single workbook, `batch-manufacturing-threat-models.md`, whose blueprints had the supply chain's own solution components and seven shared actors as members, and whose systems were linked to the blueprints with `MoreInformation`.  The blueprints and the risks keep their qualified names in this version, but a blueprint that already exists is not re-anchored by loading it again, and its old memberships stay.  On a repository that has version 1 loaded, delete the five `CocoPharma::SolutionBlueprint::ThreatModel::*` blueprints and the seven `CocoPharma::SolutionRole::ThreatModel::*` actors before loading these workbooks.

----
License: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/),
Copyright Contributors to the ODPi Egeria project.
