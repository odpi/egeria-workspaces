# Coco Pharmaceuticals - Threat Model for Veeva Vault EBR (Austin)

> **Author:** Simon Burr (Chief Information Security Officer)
> **Version:** 2.0
> **Status:** ACTIVE
> **Date:** 2026-11-25
> **Description:** STRIDE threat model for Veeva Vault EBR (Austin) (AUS-SYS-026): the decision that anchors it, its solution blueprint, the solution components and actors created for the analysis, the data flows marked with the threats that apply, the risks and the controls that treat them. Load as `simonburr`, after `batch-manufacturing-threat-model.md`.

---

## Overview

The cloud electronic batch record service used by the Austin plant, in which each batch record is assembled, reviewed and certified for release by a Qualified Person.  It is a service the company rents, not a server it runs: the boundary is the edge of the company's Vault tenancy, and the threats arrive through identities and through sharing, not through the network.

In the supply chain it implements Electronic Batch Record (`CocoPharma::SolutionComponent::ElectronicBatchRecord`) and Batch Review and Certification (`CocoPharma::SolutionComponent::BatchReviewAndCertification`).

What the systems inventory says about it:

* Software as a service, on the supplier's release 2024.10, updated on 1 October 2024.  The company does not choose when it is patched.
* Users sign in through Microsoft Entra ID using SAML 2.0, with multi-factor authentication enforced for all quality users (INT-AUS-049).  Entra ID is synchronised with the on-premises Active Directory (INT-AUS-042).
* Exchanges batch record events and review and e-signature status with the MES in real time over REST/HTTPS (INT-AUS-003).
* Receives batch disposition decisions and Qualified Person release approvals from Veeva Vault QMS over REST/HTTPS (INT-AUS-064).
* The inventory records no forwarding of the Vault audit trail to the SIEM.
* The inventory does not say which multi-factor methods are permitted, whether sign-in is restricted to managed devices, or which partner organizations have users in the tenancy.  All three are to be confirmed.

### How the model is put together

* The **decision** `CocoPharma::Decision::ThreatModel::AustinVeevaVaultEBR` records what I concluded.  It is the anchor: the blueprint, components and actors below are anchored to it and are deleted with it.
* The **solution blueprint** `CocoPharma::SolutionBlueprint::ThreatModel::AustinVeevaVaultEBR` is the picture, linked to the decision with `SolutionDesign`.
* 14 **solution components**: the system, 8 parts inside its boundary (nested as subcomponents) and 5 things outside it.  They are new components, not the ones in the supply chain, because their descriptions say what matters for security.
* 8 **actors**: 5 with legitimate access and 3 threats, each linked to the components they touch.
* 19 **solution linking wires**.  Each is one STRIDE threat on one data flow, so a flow exposed to three kinds of threat has three wires.
* 4 **risks**, each linked to its STRIDE threat, scoped to the component it threatens and linked to the controls that treat it.
* **Outcome** links from the decision to those risks and controls.

The link from the system itself to the decision uses the `Assessment` relationship and is in [threat-model-system-assessments.md](threat-model-system-assessments.md), which Gary Geeke loads.

### Inside the system boundary

| Component | Role | Type |
|---|---|---|
| Vault EBR Web Application | User entry point | User Interface |
| Vault EBR Single Sign-On Endpoint | Authentication | Software Service |
| Vault EBR Review and Release Workflow | Release decision | Multi-Step Process |
| Vault EBR Electronic Signature Service | Signature control | Software Service |
| Vault EBR Batch Record Store | Record store | Data Storage |
| Vault EBR Integration API | Inbound interface | Software Service |
| Vault EBR Security Profiles and Sharing Settings | Authorisation | Data Storage |
| Vault EBR Audit Trail | Evidence store | Data Storage |

### Outside the system boundary

| Component | Role in the model | Type |
|---|---|---|
| Microsoft Entra ID (identity provider for Vault EBR) | Identity provider | Third Party Process |
| Qualified Person's Laptop and Browser | User device | User Interface |
| Opcenter MES (batch event source for Vault EBR) | Neighbouring system | Software Service |
| Veeva Vault QMS (disposition source for Vault EBR) | Neighbouring system | Third Party Process |
| Veeva Hosting and Support Operations | Supplier environment | Third Party Process |

### Actors

| Actor | Kind | Interacts with |
|---|---|---|
| Austin Qualified Person | Legitimate Actor | Qualified Person's Laptop and Browser; Vault EBR Electronic Signature Service |
| Austin Batch Record Reviewer | Legitimate Actor | Vault EBR Web Application |
| Vault EBR Business Administrator | Legitimate Actor | Vault EBR Security Profiles and Sharing Settings; Vault EBR Review and Release Workflow |
| Contract Manufacturing Partner User | Legitimate Actor | Vault EBR Web Application |
| Veeva Support Engineer | Legitimate Actor | Veeva Hosting and Support Operations |
| Phishing Crew Targeting Qualified Persons | Threat Actor | Qualified Person's Laptop and Browser; Microsoft Entra ID (identity provider for Vault EBR); Vault EBR Electronic Signature Service |
| External User with Access Beyond Their Need | Threat Actor | Vault EBR Batch Record Store |
| Signer Disputing a Release Decision | Threat Actor | Vault EBR Integration API; Vault EBR Audit Trail |

### STRIDE coverage

| Threat | Data flows exposed | Risks rated |
|---|---|---|
| Spoofing | 5 | Batch released under a Qualified Person's stolen identity |
| Tampering | 3 | - |
| Repudiation | 3 | Release decision cannot be proved to be the Qualified Person's |
| Information Disclosure | 3 | Batch records exposed through over-broad access in the cloud service |
| Denial of Service | 3 | Batch release blocked by an outage of the service or its identity provider |
| Elevation of Privilege | 2 | - |

A threat with data flows but no rated risk was considered and not thought serious enough to record on this pass.  It is a prompt for the next review.

---

## Part 1: The decision

The conclusion of the assessment, and the anchor for everything that explains it.

___

## Create Decision

### Display Name
Threat Assessment of Veeva Vault EBR (Austin)

### Qualified Name
CocoPharma::Decision::ThreatModel::AustinVeevaVaultEBR

### Summary
Veeva Vault EBR (Austin) may stay in use for batch review and release.  The assessment found four risks - one critical, two high and one medium - and each is to be treated by the controls recorded as outcomes of this decision.

### Description
The decision reached by the Chief Information Security Officer after threat modelling Veeva Vault EBR (Austin), inventory identifier AUS-SYS-026, with the STRIDE method on 16 November 2026.  The service may stay in use while the risks are treated.  The critical finding is that a batch could be certified for release under a Qualified Person's stolen identity: multi-factor authentication is enforced, but not in a form that resists phishing.  The others are that a release decision arriving through an interface cannot be proved to be the Qualified Person's, that batch records are exposed by sharing that widens over time, and that release stops if either the service or Entra ID is unavailable.  This decision is the anchor for the threat model: its solution blueprint, solution components and actors exist only to explain the decision and are deleted with it.

### Scope
The company's Vault EBR tenancy: its web application, the review and release workflow, the electronic signature service, the batch record store, the integration API, the security profiles and sharing settings, the audit trail and single sign-on; together with Entra ID, the devices that Qualified Persons sign from, and the interfaces with the MES and Veeva Vault QMS.  The supplier's own infrastructure is outside the scope: it is governed by the supplier agreement and appears as one component.

### Usage
Start here to find the threat model for the service, the risks it identified and the controls that treat them.  Review the decision when the service, its interfaces, the supplier agreement or the sign-in policy change, and at the next review date.

### Importance
Critical

### Disposition
Operate while the identified risks are treated

### Implications
- Qualified Persons sign with a hardware security key and re-authenticate at the point of signing
- A release signature is bound to the identity of the signer and to the content of the record that was signed
- Access to batch records is limited to named roles and reviewed, including partner and supplier support users
- A validated fallback allows batches to be certified when the service or Entra ID is unavailable
- The permitted multi-factor methods, the device restrictions and the partner users in the tenancy are confirmed

### Notes
Tampering and elevation of privilege were considered and the relevant data flows are recorded on the blueprint, but this first pass did not rate a risk under either.  The interface from the MES is the place to look for tampering at the next review, and the administration of security profiles for elevation of privilege.

### Category
Threat Model

### Last Review Time
2026-11-16T00:00:00Z

### Next Review Time
2027-05-16T00:00:00Z

### Authors
- Simon Burr

### Version Identifier
2.0

### Content Status
ACTIVE

___

---
## Part 2: The blueprint

The blueprint is anchored to the decision and linked to it as its solution design.  It is also a child of the threat model for the supply chain.

___

## Create Solution Blueprint

### Display Name
Veeva Vault EBR (Austin) Threat Model

### Qualified Name
CocoPharma::SolutionBlueprint::ThreatModel::AustinVeevaVaultEBR

### Description
The security view of Veeva Vault EBR (Austin): the company's tenancy and the parts inside its boundary, the identity provider, devices, neighbouring systems and supplier it depends on, the people who use it and the attackers considered, and the data flows between them marked with the STRIDE threats that apply.  System inventory identifier: AUS-SYS-026.

### Purpose
Threat model of Veeva Vault EBR (Austin) using the STRIDE method.

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinVeevaVaultEBR

### Is Own Anchor
False

### Authors
- Simon Burr

### Version Identifier
2.0

### Content Status
ACTIVE

___

---
___

## Link Solution Design

### Blueprint
CocoPharma::SolutionBlueprint::ThreatModel::AustinVeevaVaultEBR

### Element Id
CocoPharma::Decision::ThreatModel::AustinVeevaVaultEBR

### Label
threat-model

### Description
The security view of Veeva Vault EBR (Austin) that explains this decision.

___

---
___

## Link Blueprint Child

### Blueprint
CocoPharma::SolutionBlueprint::ThreatModel::BatchManufacturing

### Blueprint Child
CocoPharma::SolutionBlueprint::ThreatModel::AustinVeevaVaultEBR

### Membership Type
System threat model

### Membership Rationale
The threat model of one of the systems that implements the supply chain: Veeva Vault EBR (Austin).

### Membership Status
VALIDATED

___

---
## Part 3: The components

Every component is anchored to the decision.  The descriptions say what the component is *from a security point of view*: what it trusts, what it holds and what goes wrong if it is abused.

### 3.1 The system

The system as a whole.  It is a member of the blueprint, and the parts inside its boundary are nested within it.

___

## Create Solution Component

### Display Name
Veeva Vault EBR (Austin)

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::VeevaVaultEBR

### Description
The company's tenancy of the Veeva Vault electronic batch record service, used by the Austin plant for paperless batch review and release.  Inventory identifier AUS-SYS-026; it implements the Electronic Batch Record and the Batch Review and Certification components of the supply chain.

### Solution Component Type
Software Service

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinVeevaVaultEBR

### Is Own Anchor
False

### Authors
- Simon Burr

### Version Identifier
2.0

### Content Status
ACTIVE

___

---
___

## Link Solution Component to Blueprint

### Blueprint
CocoPharma::SolutionBlueprint::ThreatModel::AustinVeevaVaultEBR

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::VeevaVaultEBR

### Membership Type
System under assessment

### Membership Rationale
The service whose boundary this threat model draws.  The components nested inside it are the parts of the tenancy that the company configures and is accountable for.

### Membership Status
VALIDATED

___

---
### 3.2 Inside the system boundary

Each part is created and then nested in the system as a subcomponent.  The label and description on the nesting say what the part does for the system.

___

## Create Solution Component

### Display Name
Vault EBR Web Application

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::VaultWebApplication

### Description
The browser application through which reviewers and Qualified Persons read batch records, raise comments and sign.  It can be reached from anywhere on the internet by anyone holding a valid session.

### Solution Component Type
User Interface

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinVeevaVaultEBR

### Is Own Anchor
False

### Authors
- Simon Burr

### Version Identifier
2.0

### Content Status
ACTIVE

___

---
___

## Link SubComponent

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::VeevaVaultEBR

### Component Child
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::VaultWebApplication

### Label
User entry point

### Description
Where a batch record is read and a release is signed.

___

---
___

## Create Solution Component

### Display Name
Vault EBR Single Sign-On Endpoint

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::SingleSignOnEndpoint

### Description
The SAML 2.0 service provider that accepts an assertion from Entra ID and turns it into a Vault session.  It believes whatever Entra ID asserts, and the session it creates lasts until it expires.

### Solution Component Type
Software Service

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinVeevaVaultEBR

### Is Own Anchor
False

### Authors
- Simon Burr

### Version Identifier
2.0

### Content Status
ACTIVE

___

---
___

## Link SubComponent

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::VeevaVaultEBR

### Component Child
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::SingleSignOnEndpoint

### Label
Authentication

### Description
Turns an assertion from the identity provider into access.

___

---
___

## Create Solution Component

### Display Name
Vault EBR Review and Release Workflow

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::ReleaseWorkflow

### Description
The workflow that takes a completed batch record through review by exception, resolution of comments and deviations, and certification by a Qualified Person.  Nothing is released unless it completes.

### Solution Component Type
Multi-Step Process

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinVeevaVaultEBR

### Is Own Anchor
False

### Authors
- Simon Burr

### Version Identifier
2.0

### Content Status
ACTIVE

___

---
___

## Link SubComponent

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::VeevaVaultEBR

### Component Child
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::ReleaseWorkflow

### Label
Release decision

### Description
The process that decides whether a batch reaches a patient.

___

---
___

## Create Solution Component

### Display Name
Vault EBR Electronic Signature Service

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::SignatureService

### Description
Applies a 21 CFR Part 11 electronic signature to a review or release decision.  The legal weight of a certification rests on this signature being made by the named Qualified Person, about the record they actually saw.

### Solution Component Type
Software Service

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinVeevaVaultEBR

### Is Own Anchor
False

### Authors
- Simon Burr

### Version Identifier
2.0

### Content Status
ACTIVE

___

---
___

## Link SubComponent

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::VeevaVaultEBR

### Component Child
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::SignatureService

### Label
Signature control

### Description
Binds a Qualified Person's identity to a release decision.

___

---
___

## Create Solution Component

### Display Name
Vault EBR Batch Record Store

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::BatchRecordStore

### Description
Holds the completed batch records and their attachments.  It is the most complete record of how a product is made, and for personalised treatments a record can be linked to a patient.

### Solution Component Type
Data Storage

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinVeevaVaultEBR

### Is Own Anchor
False

### Authors
- Simon Burr

### Version Identifier
2.0

### Content Status
ACTIVE

___

---
___

## Link SubComponent

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::VeevaVaultEBR

### Component Child
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::BatchRecordStore

### Label
Record store

### Description
The records that the service exists to keep, and the most valuable thing in it.

___

---
___

## Create Solution Component

### Display Name
Vault EBR Integration API

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::IntegrationAPI

### Description
The REST interface through which the MES sends batch record events and Veeva Vault QMS sends disposition decisions and release approvals.  A decision that arrives here was signed somewhere else.

### Solution Component Type
Software Service

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinVeevaVaultEBR

### Is Own Anchor
False

### Authors
- Simon Burr

### Version Identifier
2.0

### Content Status
ACTIVE

___

---
___

## Link SubComponent

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::VeevaVaultEBR

### Component Child
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::IntegrationAPI

### Label
Inbound interface

### Description
The route by which records and decisions enter without a person signing them in this system.

___

---
___

## Create Solution Component

### Display Name
Vault EBR Security Profiles and Sharing Settings

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::SecurityProfiles

### Description
The configuration that decides which users, groups and external parties can see which batch records.  It is changed by business administrators, in small steps, each of which seems reasonable.

### Solution Component Type
Data Storage

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinVeevaVaultEBR

### Is Own Anchor
False

### Authors
- Simon Burr

### Version Identifier
2.0

### Content Status
ACTIVE

___

---
___

## Link SubComponent

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::VeevaVaultEBR

### Component Child
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::SecurityProfiles

### Label
Authorisation

### Description
Decides who can see a batch record.

___

---
___

## Create Solution Component

### Display Name
Vault EBR Audit Trail

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::AuditTrailStore

### Description
The service's record of views, edits and signature events.  It is held by the supplier, and the inventory records no forwarding of it to the SIEM.

### Solution Component Type
Data Storage

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinVeevaVaultEBR

### Is Own Anchor
False

### Authors
- Simon Burr

### Version Identifier
2.0

### Content Status
ACTIVE

___

---
___

## Link SubComponent

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::VeevaVaultEBR

### Component Child
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::AuditTrailStore

### Label
Evidence store

### Description
The evidence that a named person signed a particular record.

___

---
### 3.3 Outside the system boundary

The neighbouring systems, security services, networks and suppliers that the system depends on or is exposed to.  Each is a member of the blueprint, and the membership says what part it plays in the model.

___

## Create Solution Component

### Display Name
Microsoft Entra ID (identity provider for Vault EBR)

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::EntraID

### Description
The Microsoft Entra ID tenant (AUS-SYS-032) that authenticates quality users, enforces multi-factor authentication and issues the SAML assertion that Vault accepts.  It is synchronised with the on-premises Active Directory, so an account compromised there is compromised here.

### Solution Component Type
Third Party Process

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinVeevaVaultEBR

### Is Own Anchor
False

### Authors
- Simon Burr

### Version Identifier
2.0

### Content Status
ACTIVE

___

---
___

## Link Solution Component to Blueprint

### Blueprint
CocoPharma::SolutionBlueprint::ThreatModel::AustinVeevaVaultEBR

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::EntraID

### Membership Type
Identity provider

### Membership Rationale
Authenticates every user of the service.  Whoever can satisfy it can sign a release.

### Membership Status
VALIDATED

___

---
___

## Create Solution Component

### Display Name
Qualified Person's Laptop and Browser

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::QualifiedPersonDevice

### Description
The device from which a Qualified Person signs in and certifies.  Whether it has to be a managed company device is not recorded.  A session token taken from its browser is as good as the person.

### Solution Component Type
User Interface

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinVeevaVaultEBR

### Is Own Anchor
False

### Authors
- Simon Burr

### Version Identifier
2.0

### Content Status
ACTIVE

___

---
___

## Link Solution Component to Blueprint

### Blueprint
CocoPharma::SolutionBlueprint::ThreatModel::AustinVeevaVaultEBR

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::QualifiedPersonDevice

### Membership Type
User device

### Membership Rationale
Where the Qualified Person's credentials are typed and where their session lives.

### Membership Status
VALIDATED

___

---
___

## Create Solution Component

### Display Name
Opcenter MES (batch event source for Vault EBR)

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::MES

### Description
The manufacturing execution system (AUS-SYS-022), which supplies batch record events, in-process checks and operator actions and receives review and signature status in return.

### Solution Component Type
Software Service

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinVeevaVaultEBR

### Is Own Anchor
False

### Authors
- Simon Burr

### Version Identifier
2.0

### Content Status
ACTIVE

___

---
___

## Link Solution Component to Blueprint

### Blueprint
CocoPharma::SolutionBlueprint::ThreatModel::AustinVeevaVaultEBR

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::MES

### Membership Type
Neighbouring system

### Membership Rationale
Supplies the content of the batch record.

### Membership Status
VALIDATED

___

---
___

## Create Solution Component

### Display Name
Veeva Vault QMS (disposition source for Vault EBR)

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::QMS

### Description
The cloud quality management system (AUS-SYS-025), which pushes the final batch disposition and the Qualified Person's release decision to complete the batch record.

### Solution Component Type
Third Party Process

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinVeevaVaultEBR

### Is Own Anchor
False

### Authors
- Simon Burr

### Version Identifier
2.0

### Content Status
ACTIVE

___

---
___

## Link Solution Component to Blueprint

### Blueprint
CocoPharma::SolutionBlueprint::ThreatModel::AustinVeevaVaultEBR

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::QMS

### Membership Type
Neighbouring system

### Membership Rationale
Supplies the disposition of deviations and the release approval.

### Membership Status
VALIDATED

___

---
___

## Create Solution Component

### Display Name
Veeva Hosting and Support Operations

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::VeevaOperations

### Description
The supplier's own staff, infrastructure and support processes that run the service.  They can reach the tenancy for support, and the service is available only when they keep it so.

### Solution Component Type
Third Party Process

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinVeevaVaultEBR

### Is Own Anchor
False

### Authors
- Simon Burr

### Version Identifier
2.0

### Content Status
ACTIVE

___

---
___

## Link Solution Component to Blueprint

### Blueprint
CocoPharma::SolutionBlueprint::ThreatModel::AustinVeevaVaultEBR

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::VeevaOperations

### Membership Type
Supplier environment

### Membership Rationale
Operates the service, and holds access that the company controls only by contract.

### Membership Status
VALIDATED

___

---
## Part 4: The actors

The actors are specific to this system and anchored to the decision.  Each is a member of the blueprint, and the membership says why they are in the model.

### 4.1 People with legitimate access

___

## Create Solution Role

### Display Name
Austin Qualified Person

### Qualified Name
CocoPharma::SolutionRole::ThreatModel::AustinVeevaVaultEBR::QualifiedPerson

### Description
One of the few named individuals legally responsible for certifying that a batch may be released.  Their names are on regulatory filings, so they are easy to identify and to target.  Signs from a laptop, often under time pressure for products with a short shelf life.

### Category
Legitimate Actor

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinVeevaVaultEBR

### Is Own Anchor
False

### Authors
- Simon Burr

### Version Identifier
2.0

### Content Status
ACTIVE

___

---
___

## Link Actor to Blueprint

### Blueprint
CocoPharma::SolutionBlueprint::ThreatModel::AustinVeevaVaultEBR

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinVeevaVaultEBR::QualifiedPerson

### Membership Type
Legitimate actor

### Membership Rationale
The person whose signature the whole model exists to protect.

### Membership Status
VALIDATED

___

---
___

## Create Solution Role

### Display Name
Austin Batch Record Reviewer

### Qualified Name
CocoPharma::SolutionRole::ThreatModel::AustinVeevaVaultEBR::BatchRecordReviewer

### Description
A member of quality assurance who reviews the batch record by exception and resolves comments before it goes to the Qualified Person.

### Category
Legitimate Actor

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinVeevaVaultEBR

### Is Own Anchor
False

### Authors
- Simon Burr

### Version Identifier
2.0

### Content Status
ACTIVE

___

---
___

## Link Actor to Blueprint

### Blueprint
CocoPharma::SolutionBlueprint::ThreatModel::AustinVeevaVaultEBR

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinVeevaVaultEBR::BatchRecordReviewer

### Membership Type
Legitimate actor

### Membership Rationale
An everyday user with read access to every batch record.

### Membership Status
VALIDATED

___

---
___

## Create Solution Role

### Display Name
Vault EBR Business Administrator

### Qualified Name
CocoPharma::SolutionRole::ThreatModel::AustinVeevaVaultEBR::VaultBusinessAdministrator

### Description
A member of the quality systems team who manages users, security profiles, sharing and workflow configuration in the tenancy.

### Category
Legitimate Actor

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinVeevaVaultEBR

### Is Own Anchor
False

### Authors
- Simon Burr

### Version Identifier
2.0

### Content Status
ACTIVE

___

---
___

## Link Actor to Blueprint

### Blueprint
CocoPharma::SolutionBlueprint::ThreatModel::AustinVeevaVaultEBR

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinVeevaVaultEBR::VaultBusinessAdministrator

### Membership Type
Legitimate actor

### Membership Rationale
Controls who can see what, and how the release workflow behaves.

### Membership Status
VALIDATED

___

---
___

## Create Solution Role

### Display Name
Contract Manufacturing Partner User

### Qualified Name
CocoPharma::SolutionRole::ThreatModel::AustinVeevaVaultEBR::ContractManufacturingPartnerUser

### Description
A member of staff at a partner organization who has been given an account in the tenancy to work on particular batches.  Is managed by their own employer's joiner and leaver process, not the company's.

### Category
Legitimate Actor

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinVeevaVaultEBR

### Is Own Anchor
False

### Authors
- Simon Burr

### Version Identifier
2.0

### Content Status
ACTIVE

___

---
___

## Link Actor to Blueprint

### Blueprint
CocoPharma::SolutionBlueprint::ThreatModel::AustinVeevaVaultEBR

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinVeevaVaultEBR::ContractManufacturingPartnerUser

### Membership Type
Legitimate actor

### Membership Rationale
A user from outside the company with access inside the tenancy.

### Membership Status
VALIDATED

___

---
___

## Create Solution Role

### Display Name
Veeva Support Engineer

### Qualified Name
CocoPharma::SolutionRole::ThreatModel::AustinVeevaVaultEBR::VeevaSupportEngineer

### Description
A member of the supplier's support staff who can be given access to the tenancy to resolve a problem.

### Category
Legitimate Actor

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinVeevaVaultEBR

### Is Own Anchor
False

### Authors
- Simon Burr

### Version Identifier
2.0

### Content Status
ACTIVE

___

---
___

## Link Actor to Blueprint

### Blueprint
CocoPharma::SolutionBlueprint::ThreatModel::AustinVeevaVaultEBR

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinVeevaVaultEBR::VeevaSupportEngineer

### Membership Type
Legitimate actor

### Membership Rationale
The supplier's access to the company's records.

### Membership Status
VALIDATED

___

---
### 4.2 Threats

___

## Create Solution Role

### Display Name
Phishing Crew Targeting Qualified Persons

### Qualified Name
CocoPharma::SolutionRole::ThreatModel::AustinVeevaVaultEBR::QualifiedPersonPhisher

### Description
An external group that identifies the company's Qualified Persons from public filings and sends them convincing sign-in pages that relay their password and multi-factor prompt in real time, capturing a live session.  Could be criminal, or acting for somebody with an interest in a particular batch being released.

### Category
Threat Actor

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinVeevaVaultEBR

### Is Own Anchor
False

### Authors
- Simon Burr

### Version Identifier
2.0

### Content Status
ACTIVE

___

---
___

## Link Actor to Blueprint

### Blueprint
CocoPharma::SolutionBlueprint::ThreatModel::AustinVeevaVaultEBR

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinVeevaVaultEBR::QualifiedPersonPhisher

### Membership Type
Threat actor

### Membership Rationale
The spoofing threat: a release certified by somebody who is not the Qualified Person.

### Membership Status
VALIDATED

___

---
___

## Create Solution Role

### Display Name
External User with Access Beyond Their Need

### Qualified Name
CocoPharma::SolutionRole::ThreatModel::AustinVeevaVaultEBR::OverPrivilegedExternalUser

### Description
A partner's or contractor's member of staff whose access has widened over time, or who has left their employer but still has an account, and who reads or copies batch records they have no need to see.

### Category
Threat Actor

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinVeevaVaultEBR

### Is Own Anchor
False

### Authors
- Simon Burr

### Version Identifier
2.0

### Content Status
ACTIVE

___

---
___

## Link Actor to Blueprint

### Blueprint
CocoPharma::SolutionBlueprint::ThreatModel::AustinVeevaVaultEBR

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinVeevaVaultEBR::OverPrivilegedExternalUser

### Membership Type
Threat actor

### Membership Rationale
The information disclosure threat: sharing that has drifted.

### Membership Status
VALIDATED

___

---
___

## Create Solution Role

### Display Name
Signer Disputing a Release Decision

### Qualified Name
CocoPharma::SolutionRole::ThreatModel::AustinVeevaVaultEBR::SignerDisputingARelease

### Description
A Qualified Person, or the company itself after a recall, who needs to show that a release decision was or was not made by a particular person about a particular record - and finds that the evidence crosses an interface.

### Category
Threat Actor

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinVeevaVaultEBR

### Is Own Anchor
False

### Authors
- Simon Burr

### Version Identifier
2.0

### Content Status
ACTIVE

___

---
___

## Link Actor to Blueprint

### Blueprint
CocoPharma::SolutionBlueprint::ThreatModel::AustinVeevaVaultEBR

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinVeevaVaultEBR::SignerDisputingARelease

### Membership Type
Threat actor

### Membership Rationale
The repudiation threat: a decision that cannot be proved.

### Membership Status
VALIDATED

___

---
## Part 5: The data flows and their threats

One wire for each STRIDE threat that applies to a data flow.  The label is the kind of threat and the description is how it would happen here.

| From | To | Threat | How |
|---|---|---|---|
| Qualified Person's Laptop and Browser | Microsoft Entra ID (identity provider for Vault EBR) | Spoofing | A Qualified Person's password and multi-factor response are relayed through a fake sign-in page, and the attacker receives the session. |
| Qualified Person's Laptop and Browser | Microsoft Entra ID (identity provider for Vault EBR) | Denial of Service | Entra ID is unavailable, so nobody can sign in and no batch can be reviewed or certified. |
| Microsoft Entra ID (identity provider for Vault EBR) | Vault EBR Single Sign-On Endpoint | Spoofing | An assertion or session token obtained by an attacker is accepted as proof that the Qualified Person is present. |
| Microsoft Entra ID (identity provider for Vault EBR) | Vault EBR Single Sign-On Endpoint | Elevation of Privilege | A group or attribute changed in the directory gives a user a more powerful role in the tenancy than they should hold. |
| Qualified Person's Laptop and Browser | Vault EBR Web Application | Spoofing | A session token stolen from the browser is replayed from the attacker's device. |
| Qualified Person's Laptop and Browser | Vault EBR Web Application | Information Disclosure | Batch records are viewed or downloaded on a device the company does not manage. |
| Vault EBR Web Application | Vault EBR Review and Release Workflow | Denial of Service | The service is unavailable, so batches with a short shelf life expire before they can be certified. |
| Vault EBR Review and Release Workflow | Vault EBR Electronic Signature Service | Spoofing | A release is signed in a hijacked session, without the signer being re-authenticated at the moment of signing. |
| Vault EBR Review and Release Workflow | Vault EBR Electronic Signature Service | Repudiation | The signature is not bound to the content of the record as the signer saw it, so the decision can later be disputed. |
| Vault EBR Electronic Signature Service | Vault EBR Audit Trail | Repudiation | The only record of the signing event is held by the supplier, with no independent copy. |
| Opcenter MES (batch event source for Vault EBR) | Vault EBR Integration API | Tampering | Batch record events or in-process checks are changed or dropped on their way from the MES, so the record reviewed is not the record of what was made. |
| Opcenter MES (batch event source for Vault EBR) | Vault EBR Integration API | Spoofing | Something other than the MES uses its credentials to add events to a batch record. |
| Veeva Vault QMS (disposition source for Vault EBR) | Vault EBR Integration API | Repudiation | A disposition and release approval arrives through the interface, so the batch record shows a decision without a signature made in this system. |
| Veeva Vault QMS (disposition source for Vault EBR) | Vault EBR Integration API | Tampering | A disposition is altered between the quality management system and the batch record. |
| Vault EBR Integration API | Vault EBR Batch Record Store | Tampering | Content written through the interface replaces or contradicts what was already in the record, with nothing to mark it as machine-written. |
| Vault EBR Security Profiles and Sharing Settings | Vault EBR Batch Record Store | Information Disclosure | Sharing that has widened over time makes batch records visible to contract staff, partner users or support staff beyond what they need. |
| Vault EBR Security Profiles and Sharing Settings | Vault EBR Batch Record Store | Elevation of Privilege | A business administrator gives themselves, or another user, a profile that can change the release workflow or sign. |
| Veeva Hosting and Support Operations | Vault EBR Batch Record Store | Information Disclosure | The supplier's support staff can read batch records, including those linked to a patient, when resolving a problem. |
| Veeva Hosting and Support Operations | Vault EBR Web Application | Denial of Service | An outage, or a release that the supplier schedules, makes the service unavailable when a batch needs to be certified. |

___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::QualifiedPersonDevice

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::EntraID

### Label
Spoofing

### Description
A Qualified Person's password and multi-factor response are relayed through a fake sign-in page, and the attacker receives the session.

### Protocol
HTTPS

### Data Exchanged
Credentials and multi-factor responses

### Frequency
at sign-in

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::QualifiedPersonDevice

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::EntraID

### Label
Denial of Service

### Description
Entra ID is unavailable, so nobody can sign in and no batch can be reviewed or certified.

### Protocol
HTTPS

### Data Exchanged
Credentials and multi-factor responses

### Frequency
at sign-in

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::EntraID

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::SingleSignOnEndpoint

### Label
Spoofing

### Description
An assertion or session token obtained by an attacker is accepted as proof that the Qualified Person is present.

### Protocol
SAML 2.0/HTTPS

### Data Exchanged
Authentication tokens and user attribute assertions for Veeva Vault login

### Frequency
real-time

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::EntraID

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::SingleSignOnEndpoint

### Label
Elevation of Privilege

### Description
A group or attribute changed in the directory gives a user a more powerful role in the tenancy than they should hold.

### Protocol
SAML 2.0/HTTPS

### Data Exchanged
Authentication tokens and user attribute assertions for Veeva Vault login

### Frequency
real-time

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::QualifiedPersonDevice

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::VaultWebApplication

### Label
Spoofing

### Description
A session token stolen from the browser is replayed from the attacker's device.

### Protocol
HTTPS

### Data Exchanged
Batch records, comments and signature requests

### Frequency
real-time

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::QualifiedPersonDevice

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::VaultWebApplication

### Label
Information Disclosure

### Description
Batch records are viewed or downloaded on a device the company does not manage.

### Protocol
HTTPS

### Data Exchanged
Batch records and attachments

### Frequency
real-time

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::VaultWebApplication

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::ReleaseWorkflow

### Label
Denial of Service

### Description
The service is unavailable, so batches with a short shelf life expire before they can be certified.

### Data Exchanged
Review comments and release decisions

### Frequency
real-time

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::ReleaseWorkflow

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::SignatureService

### Label
Spoofing

### Description
A release is signed in a hijacked session, without the signer being re-authenticated at the moment of signing.

### Data Exchanged
Release signature requests

### Frequency
on release

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::ReleaseWorkflow

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::SignatureService

### Label
Repudiation

### Description
The signature is not bound to the content of the record as the signer saw it, so the decision can later be disputed.

### Data Exchanged
Release signature requests

### Frequency
on release

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::SignatureService

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::AuditTrailStore

### Label
Repudiation

### Description
The only record of the signing event is held by the supplier, with no independent copy.

### Data Exchanged
Signature events

### Frequency
on release

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::MES

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::IntegrationAPI

### Label
Tampering

### Description
Batch record events or in-process checks are changed or dropped on their way from the MES, so the record reviewed is not the record of what was made.

### Protocol
REST/HTTPS

### Data Exchanged
Electronic batch record events, in-process checks and operator actions

### Frequency
real-time

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::MES

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::IntegrationAPI

### Label
Spoofing

### Description
Something other than the MES uses its credentials to add events to a batch record.

### Protocol
REST/HTTPS

### Data Exchanged
Electronic batch record events, in-process checks and operator actions

### Frequency
real-time

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::QMS

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::IntegrationAPI

### Label
Repudiation

### Description
A disposition and release approval arrives through the interface, so the batch record shows a decision without a signature made in this system.

### Protocol
REST/HTTPS

### Data Exchanged
Batch disposition decisions and QP release approvals

### Frequency
on disposition

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::QMS

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::IntegrationAPI

### Label
Tampering

### Description
A disposition is altered between the quality management system and the batch record.

### Protocol
REST/HTTPS

### Data Exchanged
Batch disposition decisions and QP release approvals

### Frequency
on disposition

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::IntegrationAPI

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::BatchRecordStore

### Label
Tampering

### Description
Content written through the interface replaces or contradicts what was already in the record, with nothing to mark it as machine-written.

### Data Exchanged
Batch record content and dispositions

### Frequency
real-time

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::SecurityProfiles

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::BatchRecordStore

### Label
Information Disclosure

### Description
Sharing that has widened over time makes batch records visible to contract staff, partner users or support staff beyond what they need.

### Data Exchanged
Access rules for batch records

### Frequency
on change

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::SecurityProfiles

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::BatchRecordStore

### Label
Elevation of Privilege

### Description
A business administrator gives themselves, or another user, a profile that can change the release workflow or sign.

### Data Exchanged
Access rules for batch records

### Frequency
on change

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::VeevaOperations

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::BatchRecordStore

### Label
Information Disclosure

### Description
The supplier's support staff can read batch records, including those linked to a patient, when resolving a problem.

### Data Exchanged
Batch records and attachments

### Frequency
on support request

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::VeevaOperations

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::VaultWebApplication

### Label
Denial of Service

### Description
An outage, or a release that the supplier schedules, makes the service unavailable when a batch needs to be certified.

### Data Exchanged
Service availability

___

---
## Part 6: The actors and the components they touch

Each link says what the actor does with the component and why that matters for security.

___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::QualifiedPersonDevice

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinVeevaVaultEBR::QualifiedPerson

### Label
Signs in to certify batches

### Description
Types their credentials and answers the multi-factor prompt here.  The device and the method of authentication together decide whether those can be stolen.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::SignatureService

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinVeevaVaultEBR::QualifiedPerson

### Label
Certifies batches for release

### Description
Applies the signature that carries legal responsibility.  It must be impossible to apply without the Qualified Person being present, and it must be tied to the record they saw.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::VaultWebApplication

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinVeevaVaultEBR::BatchRecordReviewer

### Label
Reviews batch records

### Description
Reads every batch record in the course of the job, so their account is a way to all of them.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::SecurityProfiles

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinVeevaVaultEBR::VaultBusinessAdministrator

### Label
Manages access and sharing

### Description
Decides who can see which records.  Each change should be recorded, and the whole set reviewed periodically by somebody else.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::ReleaseWorkflow

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinVeevaVaultEBR::VaultBusinessAdministrator

### Label
Configures the release workflow

### Description
Can change the steps and the signatories of the workflow, under change control.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::VaultWebApplication

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinVeevaVaultEBR::ContractManufacturingPartnerUser

### Label
Works on shared batches

### Description
Uses an account in the company's tenancy that the company does not manage through its own joiner and leaver process.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::VeevaOperations

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinVeevaVaultEBR::VeevaSupportEngineer

### Label
Supports the service

### Description
Reaches the tenancy under the terms of the supplier agreement.  Their access should be requested, limited in time and logged.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::QualifiedPersonDevice

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinVeevaVaultEBR::QualifiedPersonPhisher

### Label
Phishes the Qualified Person

### Description
Sends a convincing sign-in page to a named Qualified Person and relays what they type.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::EntraID

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinVeevaVaultEBR::QualifiedPersonPhisher

### Label
Relays the sign-in

### Description
Passes the captured password and multi-factor response to Entra ID in real time and receives a valid session.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::SignatureService

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinVeevaVaultEBR::QualifiedPersonPhisher

### Label
Certifies a batch in their name

### Description
Uses the session to sign a release decision as the Qualified Person.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::BatchRecordStore

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinVeevaVaultEBR::OverPrivilegedExternalUser

### Label
Reads records beyond their need

### Description
Views or downloads batch records for products and batches they have nothing to do with, using access that nobody has reviewed.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::IntegrationAPI

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinVeevaVaultEBR::SignerDisputingARelease

### Label
Disputes a decision that arrived by interface

### Description
Points out that the release approval in the record came from another system, and asks for proof of who made it and what they saw.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::AuditTrailStore

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinVeevaVaultEBR::SignerDisputingARelease

### Label
Challenges the evidence

### Description
Asks for the record of the signing event, which the company holds only through the supplier.

___

---
## Part 7: The risks

Each risk is created, linked to the STRIDE threat that gives rise to it, and scoped to the component in this threat model that it threatens.  The likelihood and impact are in the description and the overall rating is the importance.

___

## Create Risk

### Display Name
Batch released under a Qualified Person's stolen identity

### Qualified Name
CocoPharma::Risk::ThreatModel::AustinVeevaVaultEBR::ReleaseUnderStolenIdentity

### Domain Identifier
Security

### Summary
An attacker phishes a Qualified Person's credentials or hijacks their session and certifies a batch for release in their name.

### Description
An attacker phishes a Qualified Person's credentials or hijacks their session and certifies a batch for release in their name.  **System:** Veeva Vault EBR (Austin) (AUS-SYS-026).  **Likelihood:** Medium - Qualified Persons are named individuals and are easy to target.  **Impact:** Critical - a batch is released without the legally required certification.  **Overall rating:** Critical.

### Implications
- A release signature cannot be made with a stolen password or a hijacked session
- A release signed from an unexpected device or place is blocked

### Importance
Critical

### Category
STRIDE - Spoofing

### Authors
- Simon Burr

### Version Identifier
1.0

### Content Status
ACTIVE

___

---
___

## Link Governance Response

### Driver
Threat::STRIDE::Spoofing

### Policy
CocoPharma::Risk::ThreatModel::AustinVeevaVaultEBR::ReleaseUnderStolenIdentity

### Rationale
The signature is only as strong as the authentication behind it.

___

---
___

## Link Element To Scope

### Target Element
CocoPharma::Risk::ThreatModel::AustinVeevaVaultEBR::ReleaseUnderStolenIdentity

### Scope Reference
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::SignatureService

### Label
threatened-component

### Description
The certification decision is an electronic signature made in a cloud service, in whatever session presents itself.

___

---
___

## Create Risk

### Display Name
Release decision cannot be proved to be the Qualified Person's

### Qualified Name
CocoPharma::Risk::ThreatModel::AustinVeevaVaultEBR::ReleaseDecisionDenied

### Domain Identifier
Security

### Summary
The disposition and release approval arrive from the quality management system through an interface, so the batch record shows a decision without a signature that is bound to what the Qualified Person saw.  The decision can later be disputed.

### Description
The disposition and release approval arrive from the quality management system through an interface, so the batch record shows a decision without a signature that is bound to what the Qualified Person saw.  The decision can later be disputed.  **System:** Veeva Vault EBR (Austin) (AUS-SYS-026).  **Likelihood:** Low - disputes are rare.  **Impact:** High - an unprovable certification is a regulatory finding and weakens the company's position after a recall.  **Overall rating:** Medium.

### Implications
- Each release decision is bound to the identity of the signer and to the content of the record that was signed

### Importance
Medium

### Category
STRIDE - Repudiation

### Authors
- Simon Burr

### Version Identifier
1.0

### Content Status
ACTIVE

___

---
___

## Link Governance Response

### Driver
Threat::STRIDE::Repudiation

### Policy
CocoPharma::Risk::ThreatModel::AustinVeevaVaultEBR::ReleaseDecisionDenied

### Rationale
The link between the signer, the decision and the record crosses an interface.

___

---
___

## Link Element To Scope

### Target Element
CocoPharma::Risk::ThreatModel::AustinVeevaVaultEBR::ReleaseDecisionDenied

### Scope Reference
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::IntegrationAPI

### Label
threatened-component

### Description
Release approvals are passed from the quality management system to the batch record through this interface.

___

---
___

## Create Risk

### Display Name
Batch records exposed through over-broad access in the cloud service

### Qualified Name
CocoPharma::Risk::ThreatModel::AustinVeevaVaultEBR::BatchRecordsOverShared

### Domain Identifier
Security

### Summary
Batch records, which for personalised treatments can be linked to a patient, are visible to contract staff, partner users or the provider's support staff beyond what they need.

### Description
Batch records, which for personalised treatments can be linked to a patient, are visible to contract staff, partner users or the provider's support staff beyond what they need.  **System:** Veeva Vault EBR (Austin) (AUS-SYS-026).  **Likelihood:** Medium - sharing in cloud services tends to widen over time.  **Impact:** High - disclosure of intellectual property and patient-linked data.  **Overall rating:** High.

### Implications
- Access to batch records is limited to named roles and reviewed
- Access by the provider's staff is controlled by contract and logged

### Importance
High

### Category
STRIDE - Information disclosure

### Authors
- Simon Burr

### Version Identifier
1.0

### Content Status
ACTIVE

___

---
___

## Link Governance Response

### Driver
Threat::STRIDE::InformationDisclosure

### Policy
CocoPharma::Risk::ThreatModel::AustinVeevaVaultEBR::BatchRecordsOverShared

### Rationale
It is the most complete record of how a product is made.

___

---
___

## Link Element To Scope

### Target Element
CocoPharma::Risk::ThreatModel::AustinVeevaVaultEBR::BatchRecordsOverShared

### Scope Reference
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::SecurityProfiles

### Label
threatened-component

### Description
These settings decide which of the company's, its partners' and the supplier's staff can see a batch record.

___

---
___

## Create Risk

### Display Name
Batch release blocked by an outage of the service or its identity provider

### Qualified Name
CocoPharma::Risk::ThreatModel::AustinVeevaVaultEBR::ReleaseBlockedByOutage

### Domain Identifier
Security

### Summary
The electronic batch record service or Entra ID is unavailable, so no batch can be reviewed or certified.  Personalised treatments have a short shelf life and cannot wait.

### Description
The electronic batch record service or Entra ID is unavailable, so no batch can be reviewed or certified.  Personalised treatments have a short shelf life and cannot wait.  **System:** Veeva Vault EBR (Austin) (AUS-SYS-026).  **Likelihood:** Medium - outages of cloud services happen every year.  **Impact:** High - treatments expire before they can be released.  **Overall rating:** High.

### Implications
- Batches can be certified during an outage using a validated fallback
- The provider's recovery objective matches the shelf life of the product

### Importance
High

### Category
STRIDE - Denial of service

### Authors
- Simon Burr

### Version Identifier
1.0

### Content Status
ACTIVE

___

---
___

## Link Governance Response

### Driver
Threat::STRIDE::DenialOfService

### Policy
CocoPharma::Risk::ThreatModel::AustinVeevaVaultEBR::ReleaseBlockedByOutage

### Rationale
Neither is under the company's operational control.

___

---
___

## Link Element To Scope

### Target Element
CocoPharma::Risk::ThreatModel::AustinVeevaVaultEBR::ReleaseBlockedByOutage

### Scope Reference
CocoPharma::SolutionComponent::ThreatModel::AustinVeevaVaultEBR::ReleaseWorkflow

### Label
threatened-component

### Description
Certification depends on two cloud services - the batch record service and Entra ID - both being available.

___

---
## Part 8: The mitigations

Each risk is linked to the governance controls that treat it.  The new controls are defined in [batch-manufacturing-threat-model.md](batch-manufacturing-threat-model.md); the Annex A controls are in the [statement of applicability](../statement-of-applicability.md).

___

## Link Governance Mechanism

### Policy
CocoPharma::Risk::ThreatModel::AustinVeevaVaultEBR::ReleaseUnderStolenIdentity

### Mechanism
CocoPharma::GovernanceControl::PhishingResistantReleaseSignature

### Rationale
Hardware keys and re-authentication at signing defeat stolen passwords and sessions.

___

---
___

## Link Governance Mechanism

### Policy
CocoPharma::Risk::ThreatModel::AustinVeevaVaultEBR::ReleaseDecisionDenied

### Mechanism
CocoPharma::GovernanceControl::PhishingResistantReleaseSignature

### Rationale
Binds the signature to the signer and to the content signed.

___

---
___

## Link Governance Mechanism

### Policy
CocoPharma::Risk::ThreatModel::AustinVeevaVaultEBR::ReleaseDecisionDenied

### Mechanism
CocoPharma::GovernanceControl::ReliableAuditForwarding

### Rationale
Keeps an independent record of the signing event.

___

---
___

## Link Governance Mechanism

### Policy
CocoPharma::Risk::ThreatModel::AustinVeevaVaultEBR::BatchRecordsOverShared

### Mechanism
CocoPharma::GovernanceControl::ISO27001-A-5-15-AccessControl

### Rationale
Access is granted by role and reviewed.

___

---
___

## Link Governance Mechanism

### Policy
CocoPharma::Risk::ThreatModel::AustinVeevaVaultEBR::BatchRecordsOverShared

### Mechanism
CocoPharma::GovernanceControl::ISO27001-A-5-19-SupplierRelationships

### Rationale
The provider's access is governed by the supplier agreement.

___

---
___

## Link Governance Mechanism

### Policy
CocoPharma::Risk::ThreatModel::AustinVeevaVaultEBR::ReleaseBlockedByOutage

### Mechanism
CocoPharma::GovernanceControl::BatchReleaseContinuityProcedure

### Rationale
Provides a tested fallback for review and certification.

___

---
## Part 9: The outcomes of the decision

The decision is linked to what it led to: the risks it identified and the controls it calls for or relies on.

### 9.1 Risks identified

___

## Link Decision Outcome

### Decision
CocoPharma::Decision::ThreatModel::AustinVeevaVaultEBR

### Outcome
CocoPharma::Risk::ThreatModel::AustinVeevaVaultEBR::ReleaseUnderStolenIdentity

### Label
identified-risk

### Description
An attacker phishes a Qualified Person's credentials or hijacks their session and certifies a batch for release in their name.  (STRIDE - Spoofing.)

### Importance
Critical

### Disposition
To be treated

___

---
___

## Link Decision Outcome

### Decision
CocoPharma::Decision::ThreatModel::AustinVeevaVaultEBR

### Outcome
CocoPharma::Risk::ThreatModel::AustinVeevaVaultEBR::ReleaseDecisionDenied

### Label
identified-risk

### Description
The disposition and release approval arrive from the quality management system through an interface, so the batch record shows a decision without a signature that is bound to what the Qualified Person saw.  The decision can later be disputed.  (STRIDE - Repudiation.)

### Importance
Medium

### Disposition
To be treated

___

---
___

## Link Decision Outcome

### Decision
CocoPharma::Decision::ThreatModel::AustinVeevaVaultEBR

### Outcome
CocoPharma::Risk::ThreatModel::AustinVeevaVaultEBR::BatchRecordsOverShared

### Label
identified-risk

### Description
Batch records, which for personalised treatments can be linked to a patient, are visible to contract staff, partner users or the provider's support staff beyond what they need.  (STRIDE - Information disclosure.)

### Importance
High

### Disposition
To be treated

___

---
___

## Link Decision Outcome

### Decision
CocoPharma::Decision::ThreatModel::AustinVeevaVaultEBR

### Outcome
CocoPharma::Risk::ThreatModel::AustinVeevaVaultEBR::ReleaseBlockedByOutage

### Label
identified-risk

### Description
The electronic batch record service or Entra ID is unavailable, so no batch can be reviewed or certified.  Personalised treatments have a short shelf life and cannot wait.  (STRIDE - Denial of service.)

### Importance
High

### Disposition
To be treated

___

---
### 9.2 Controls

___

## Link Decision Outcome

### Decision
CocoPharma::Decision::ThreatModel::AustinVeevaVaultEBR

### Outcome
CocoPharma::GovernanceControl::PhishingResistantReleaseSignature

### Label
required-control

### Description
For the risk "Batch released under a Qualified Person's stolen identity": Hardware keys and re-authentication at signing defeat stolen passwords and sessions.  For the risk "Release decision cannot be proved to be the Qualified Person's": Binds the signature to the signer and to the content signed.

### Importance
Critical

### Disposition
To be implemented

___

---
___

## Link Decision Outcome

### Decision
CocoPharma::Decision::ThreatModel::AustinVeevaVaultEBR

### Outcome
CocoPharma::GovernanceControl::ReliableAuditForwarding

### Label
required-control

### Description
For the risk "Release decision cannot be proved to be the Qualified Person's": Keeps an independent record of the signing event.

### Importance
Medium

### Disposition
To be implemented

___

---
___

## Link Decision Outcome

### Decision
CocoPharma::Decision::ThreatModel::AustinVeevaVaultEBR

### Outcome
CocoPharma::GovernanceControl::ISO27001-A-5-15-AccessControl

### Label
relied-upon-control

### Description
For the risk "Batch records exposed through over-broad access in the cloud service": Access is granted by role and reviewed.

### Importance
High

### Disposition
Relied upon, as assessed in the statement of applicability

___

---
___

## Link Decision Outcome

### Decision
CocoPharma::Decision::ThreatModel::AustinVeevaVaultEBR

### Outcome
CocoPharma::GovernanceControl::ISO27001-A-5-19-SupplierRelationships

### Label
relied-upon-control

### Description
For the risk "Batch records exposed through over-broad access in the cloud service": The provider's access is governed by the supplier agreement.

### Importance
High

### Disposition
Relied upon, as assessed in the statement of applicability

___

---
___

## Link Decision Outcome

### Decision
CocoPharma::Decision::ThreatModel::AustinVeevaVaultEBR

### Outcome
CocoPharma::GovernanceControl::BatchReleaseContinuityProcedure

### Label
required-control

### Description
For the risk "Batch release blocked by an outage of the service or its identity provider": Provides a tested fallback for review and certification.

### Importance
High

### Disposition
To be implemented

___

---
### 9.3 The Chief Information Security Officer's folio

___

## Add Member to Collection

### Collection Id
CocoPharma::Folio::ChiefInformationSecurityOfficer

### Element Id
CocoPharma::Decision::ThreatModel::AustinVeevaVaultEBR

### Membership Type
Threat assessment decision

### Membership Rationale
The decision, and with it the threat model, for Veeva Vault EBR (Austin), maintained by the Chief Information Security Officer.

### Membership Status
VALIDATED

___

---
