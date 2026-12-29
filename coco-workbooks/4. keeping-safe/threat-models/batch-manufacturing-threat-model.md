# Coco Pharmaceuticals - Threat Model for Batch Manufacturing and Release

> **Author:** Simon Burr (Chief Information Security Officer)
> **Version:** 2.0
> **Status:** ACTIVE
> **Date:** 2026-11-25
> **Description:** The threat model for the Batch Manufacturing and Release information supply chain as a whole: the method, the parent solution blueprint that gathers the system threat models, and the governance controls that those threat models call for. Load as `simonburr` before the system threat models, after `0. data-governance-program`, `1. coco-data-hub/strategic-supply-chain-analysis.md`, `onboarding-simon-burr.md` and `statement-of-applicability.md`.

---

## Overview

One of the tasks in the second month of my [ninety-day plan](../onboarding-simon-burr.md) is to *threat model the strategic information supply chains*.  I have started with **Batch Manufacturing and Release**, because it is where a failure does the most harm: it decides whether a treatment reaches a patient, and whether what reaches them is what was approved.

The supply chain is described by solution components, and the same component is implemented by different systems in each of our three estates.  A threat model has to be about a real system, with its own operating system, interfaces and suppliers, so there is one threat model for each system.  The first four are systems at Austin, chosen because between them they carry a batch from the production line to the release decision:

| System | Inventory id | Threat model | Decision |
|---|---|---|---|
| Siemens Opcenter MES (Austin) | AUS-SYS-022 | [austin-opcenter-mes-threat-model.md](austin-opcenter-mes-threat-model.md) | `CocoPharma::Decision::ThreatModel::AustinOpcenterMES` |
| Rockwell FactoryTalk SCADA (Austin) | AUS-SYS-023 | [austin-factorytalk-scada-threat-model.md](austin-factorytalk-scada-threat-model.md) | `CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA` |
| LabWare Enterprise LIMS (Austin) | AUS-SYS-024 | [austin-labware-lims-threat-model.md](austin-labware-lims-threat-model.md) | `CocoPharma::Decision::ThreatModel::AustinLabWareLIMS` |
| Veeva Vault EBR (Austin) | AUS-SYS-026 | [austin-veeva-vault-ebr-threat-model.md](austin-veeva-vault-ebr-threat-model.md) | `CocoPharma::Decision::ThreatModel::AustinVeevaVaultEBR` |

The facts about each system - its platform, patch level and interfaces - come from the systems inventory that Gary Geeke loaded in [extending-the-systems-inventory](../../1.%20coco-data-hub/extending-the-systems-inventory/README.md).  Where the inventory is silent the threat model says so, and says what needs to be confirmed.

### The shape of a threat model

My first version of these threat models reused the solution components of the supply chain as the members of each blueprint.  That drew the right boxes, but the descriptions on them were the business's, not mine: nothing said what a component trusts, what it holds or how it could be abused.  This version gives each threat model its own elements:

1. **A decision is the anchor.**  A threat model exists to support a conclusion: may this system carry on as it is, and what has to change?  That conclusion is a `Decision`.  The system is linked to it with `Assessment`, because the system is what was assessed.
2. **A solution blueprint is the picture.**  It is linked to the decision with `SolutionDesign`.
3. **New solution components** represent the system, the processes, data stores, interfaces and security functions inside its boundary - nested in it as subcomponents - and the neighbouring systems, identity providers, gateways and networks outside it.
4. **New actors** represent the people with legitimate access and the specific attackers considered.  Each is linked to the components they touch with a role and a description of the interaction.
5. **Each data flow is drawn once for every kind of threat that applies to it.**  The wire's label is the STRIDE threat and its description is how the threat would be realised on that flow.
6. **The memberships of the blueprint say what part each element plays**: system under assessment, neighbouring system, identity provider, network gateway, legitimate actor, threat actor.
7. **Risks and controls are the outcomes.**  Each concrete threat worth recording is a *risk*, linked to its STRIDE threat, scoped to the component it threatens and linked to the *governance controls* that treat it.  The decision is linked to those risks and controls with `Outcome`.

The blueprint, components and actors are anchored to the decision.  They say things that are true only for this analysis, so when the decision is deleted they go with it.  The risks and controls are not anchored: they belong to the risk register and the statement of applicability and outlive the analysis that found them.

The six STRIDE threats are in Egeria's Core Content Pack, so every model links to the same six: `Threat::STRIDE::Spoofing`, `Threat::STRIDE::Tampering`, `Threat::STRIDE::Repudiation`, `Threat::STRIDE::InformationDisclosure`, `Threat::STRIDE::DenialOfService` and `Threat::STRIDE::ElevationOfPrivilege`.

### What is in the threat models

| System | Components | Actors | Threats on data flows | Actor interactions | Risks | Controls |
|---|---|---|---|---|---|---|
| Siemens Opcenter MES (Austin) | 23 | 8 | 27 | 16 | 4 | 9 |
| Rockwell FactoryTalk SCADA (Austin) | 18 | 7 | 22 | 14 | 4 | 7 |
| LabWare Enterprise LIMS (Austin) | 18 | 7 | 20 | 14 | 3 | 4 |
| Veeva Vault EBR (Austin) | 14 | 8 | 19 | 13 | 4 | 5 |

### The risks rated so far

| System | S | T | R | I | D | E |
|---|---|---|---|---|---|---|
| Siemens Opcenter MES (Austin) | Batch steps signed under a shared operator login | Production order or recipe altered between SAP and the shop floor | MES audit trail lost or forged on its way to the SIEM | - | Ransomware on the MES server halts the Austin lines | - |
| Rockwell FactoryTalk SCADA (Austin) | Spoofed telemetry reported to the MES as genuine process data | Critical setpoint changed without authorisation | - | - | Unpatched control system host taken out of service | Vendor remote support used to reach other plant systems |
| LabWare Enterprise LIMS (Austin) | - | Test result altered to pass an out-of-specification batch | - | Bulk extraction of quality control and formulation data | - | LIMS administrator grants themselves approval rights |
| Veeva Vault EBR (Austin) | Batch released under a Qualified Person's stolen identity | - | Release decision cannot be proved to be the Qualified Person's | Batch records exposed through over-broad access in the cloud service | Batch release blocked by an outage of the service or its identity provider | - |

An empty cell does not mean that the category does not apply.  The data flows exposed to that kind of threat are on the system's blueprint; the first pass did not find a risk among them worth recording, and it is a prompt for the next review.

---

## Part 1: The controls

The controls that the threat models call for and that were not already defined.  They are here, not in the system threat models, because most of them treat risks in more than one system.  Each system threat model links its risks to them, and its decision to them as outcomes.

___

## Create Governance Control

### Display Name
Individual Identification on the Shop Floor

### Qualified Name
CocoPharma::GovernanceControl::IndividualShopFloorIdentity

### Domain Identifier
Security

### Summary
Every action in a manufacturing system is taken under an individual account.  Shared and generic logins are removed from shop-floor terminals, and each electronic signature needs the operator's badge and a personal PIN.

### Description
Every action in a manufacturing system is taken under an individual account.  Shared and generic logins are removed from shop-floor terminals, and each electronic signature needs the operator's badge and a personal PIN.

### Implementation Description
Owned by the site automation teams.  Individual accounts are provisioned from Active Directory; shared terminals lock when the badge is removed.

### Category
Threat Model Mitigation

### Authors
- Simon Burr

### Version Identifier
1.0

### Content Status
ACTIVE

___

---
___

## Create Governance Control

### Display Name
Authenticated and Integrity-Protected System Interfaces

### Qualified Name
CocoPharma::GovernanceControl::InterfaceMessageIntegrity

### Domain Identifier
Security

### Summary
The interfaces between the manufacturing and quality systems authenticate both ends and protect each message against change, so that a record cannot be injected or altered between systems.

### Description
The interfaces between the manufacturing and quality systems authenticate both ends and protect each message against change, so that a record cannot be injected or altered between systems.

### Implementation Description
Owned by the integration team.  Mutual TLS on the REST and OPC-UA interfaces, with each system holding its own certificate, and reconciliation reports between sender and receiver.

### Category
Threat Model Mitigation

### Authors
- Simon Burr

### Version Identifier
1.0

### Content Status
ACTIVE

___

---
___

## Create Governance Control

### Display Name
Reliable and Tamper-Evident Audit Forwarding

### Qualified Name
CocoPharma::GovernanceControl::ReliableAuditForwarding

### Domain Identifier
Security

### Summary
The audit trail of each regulated system reaches the security monitoring system complete and in order, and a gap is detected.  The source system keeps its own copy for the retention period.

### Description
The audit trail of each regulated system reaches the security monitoring system complete and in order, and a gap is detected.  The source system keeps its own copy for the retention period.

### Implementation Description
Owned by the security operations team.  Syslog over TLS with sequence numbers in place of UDP, a daily completeness check, and write-once storage for the retained copy.

### Category
Threat Model Mitigation

### Authors
- Simon Burr

### Version Identifier
1.0

### Content Status
ACTIVE

___

---
___

## Create Governance Control

### Display Name
Brokered and Recorded Supplier Remote Access

### Qualified Name
CocoPharma::GovernanceControl::BrokeredSupplierRemoteAccess

### Domain Identifier
Security

### Summary
A supplier reaches a system only through a broker that the company controls: access is requested for a stated purpose, approved, limited in time, restricted to the named system and recorded.

### Description
A supplier reaches a system only through a broker that the company controls: access is requested for a stated purpose, approved, limited in time, restricted to the named system and recorded.

### Implementation Description
Owned by the security team with the site automation teams.  Standing vendor accounts and vendor-managed remote access tools on the plant network are removed.

### Category
Threat Model Mitigation

### Authors
- Simon Burr

### Version Identifier
1.0

### Content Status
ACTIVE

___

---
___

## Create Governance Control

### Display Name
Segregation of Duties in the Quality Systems

### Qualified Name
CocoPharma::GovernanceControl::SegregationOfDutiesInQualitySystems

### Domain Identifier
Security

### Summary
Nobody can both create a quality record and approve it, and nobody who administers a quality system has a business role in it.  Changes to roles, specifications and result calculations need a second person.

### Description
Nobody can both create a quality record and approve it, and nobody who administers a quality system has a business role in it.  Changes to roles, specifications and result calculations need a second person.

### Implementation Description
Owned by quality assurance.  Role design is reviewed at each periodic access review; administrative actions are reported to quality assurance weekly.

### Category
Threat Model Mitigation

### Authors
- Simon Burr

### Version Identifier
1.0

### Content Status
ACTIVE

___

---
___

## Create Governance Control

### Display Name
Phishing-Resistant Authentication for Release Signatures

### Qualified Name
CocoPharma::GovernanceControl::PhishingResistantReleaseSignature

### Domain Identifier
Security

### Summary
A batch release decision is signed with authentication that cannot be replayed or relayed by an attacker who has captured a password or a session, and the signature is bound to the content that was signed.

### Description
A batch release decision is signed with authentication that cannot be replayed or relayed by an attacker who has captured a password or a session, and the signature is bound to the content that was signed.

### Implementation Description
Owned by the identity team.  Hardware security keys for Qualified Persons, re-authentication at the point of signing, and conditional access restricted to managed devices.

### Category
Threat Model Mitigation

### Authors
- Simon Burr

### Version Identifier
1.0

### Content Status
ACTIVE

___

---
___

## Create Governance Control

### Display Name
Least Privilege for Service Accounts

### Qualified Name
CocoPharma::GovernanceControl::LeastPrivilegeServiceAccounts

### Domain Identifier
Security

### Summary
Each service account can reach only the data its interface needs, from the host that runs the interface, and its use is monitored for unusual volume or timing.

### Description
Each service account can reach only the data its interface needs, from the host that runs the interface, and its use is monitored for unusual volume or timing.

### Implementation Description
Owned by the database and integration teams.  Read-only views in place of table access, credentials held in a secrets store and rotated, and alerts on bulk extraction.

### Category
Threat Model Mitigation

### Authors
- Simon Burr

### Version Identifier
1.0

### Content Status
ACTIVE

___

---
___

## Create Governance Control

### Display Name
Batch Release Continuity Procedure

### Qualified Name
CocoPharma::GovernanceControl::BatchReleaseContinuityProcedure

### Domain Identifier
Security

### Summary
A tested procedure allows batches to be reviewed and certified when the electronic batch record service or its identity provider is unavailable, without weakening the record that is kept.

### Description
A tested procedure allows batches to be reviewed and certified when the electronic batch record service or its identity provider is unavailable, without weakening the record that is kept.

### Implementation Description
Owned by quality assurance.  A validated paper fallback with later reconciliation into the electronic record, exercised annually, and a contractual recovery objective with the service provider.

### Category
Threat Model Mitigation

### Authors
- Simon Burr

### Version Identifier
1.0

### Content Status
ACTIVE

___

---
___

## Create Governance Control

### Display Name
Authorised and Verified Process Control Changes

### Qualified Name
CocoPharma::GovernanceControl::ProcessControlChangeAuthorisation

### Domain Identifier
Security

### Summary
A change to a setpoint, recipe or control program is made only under an approved change, by a named person, and is independently verified against the approved value.

### Description
A change to a setpoint, recipe or control program is made only under an approved change, by a named person, and is independently verified against the approved value.

### Implementation Description
Owned by the site automation teams with quality assurance.  Engineering workstations are restricted, critical setpoints have limits enforced in the controller, and changes are compared daily with approved change records.

### Category
Threat Model Mitigation

### Authors
- Simon Burr

### Version Identifier
1.0

### Content Status
ACTIVE

___

---
## Part 2: The supply chain threat model

The blueprint for the supply chain as a whole.  It has no components of its own: it holds the system threat models as its children, so that the picture for the supply chain is the sum of the pictures for its systems.  It is not anchored to a decision, because no single decision covers the supply chain; each child is anchored to its own.

___

## Create Solution Blueprint

### Display Name
Batch Manufacturing and Release Threat Model

### Qualified Name
CocoPharma::SolutionBlueprint::ThreatModel::BatchManufacturing

### Description
The threat model for the Batch Manufacturing and Release information supply chain.  It brings together the threat models of the systems that implement the supply chain's components.  The first four cover the Austin systems that carry a batch from the production line to the release decision; the Bucharest and original Coco Pharmaceuticals systems follow.

### Purpose
Threat model of the Batch Manufacturing and Release information supply chain using the STRIDE method.

### Category
Threat Model

### Authors
- Simon Burr

### Version Identifier
2.0

### Content Status
ACTIVE

___

---
## Part 3: Connecting the threat model

The supply chain threat model is the output of my task, it is more information about the supply chain, and it belongs in my folio.

___

## Link Resource To Element

### Target Element
SimonBurr::Task::Next30DaysEstablishingPhase::ThreatModelSupplyChains

### Resource
CocoPharma::SolutionBlueprint::ThreatModel::BatchManufacturing

### Label
threat-model

### Description
The threat model for the Batch Manufacturing and Release information supply chain, the first of the strategic supply chains to be modelled.

### Resource Use
Related Information

___

---
___

## Link More Information

### Target Element
InformationSupplyChain::Batch Manufacturing and Release Information Supply Chain

### More Information Resource
CocoPharma::SolutionBlueprint::ThreatModel::BatchManufacturing

### Label
threat-model

### Description
The STRIDE threat model for this information supply chain.

___

---
___

## Add Member to Collection

### Collection Id
CocoPharma::Folio::ChiefInformationSecurityOfficer

### Element Id
CocoPharma::SolutionBlueprint::ThreatModel::BatchManufacturing

### Membership Type
Threat model

### Membership Rationale
The threat model for an information supply chain, maintained by the Chief Information Security Officer.

### Membership Status
VALIDATED

___

---
## What comes next

* Confirming with Gary Geeke the things the inventory does not yet say: the firewall rules and backup arrangements for the MES, the route used for vendor remote support and where the control system's accounts are held, how certificates of analysis reach the batch record, and the sign-in policy and partner users for the batch record service.
* The same four systems at Bucharest, where the products are the same but the suppliers and the patch levels are not.
* The quality management system and the equipment qualification register, which complete the supply chain.
* A second pass on the STRIDE categories with data flows but no rated risk.
* Taking the new controls into the statement of applicability as the organization's implementation of the Annex A controls they support.
