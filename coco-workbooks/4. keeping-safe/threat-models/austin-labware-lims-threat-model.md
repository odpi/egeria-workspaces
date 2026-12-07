# Coco Pharmaceuticals - Threat Model for LabWare Enterprise LIMS (Austin)

> **Author:** Simon Burr (Chief Information Security Officer)
> **Version:** 2.0
> **Status:** ACTIVE
> **Date:** 2026-11-25
> **Description:** STRIDE threat model for LabWare Enterprise LIMS (Austin) (AUS-SYS-024): the decision that anchors it, its solution blueprint, the solution components and actors created for the analysis, the data flows marked with the threats that apply, the risks and the controls that treat them. Load as `simonburr`, after `batch-manufacturing-threat-model.md`.

---

## Overview

The laboratory information management system in the Austin quality control laboratory, which holds the test results that decide whether raw materials and finished product meet their specification.  The people best placed to attack it are the people who use it every day, and the pressure to release a batch is the motive.

In the supply chain it implements Laboratory Information Management (`CocoPharma::SolutionComponent::LaboratoryInformationManagement`).

What the systems inventory says about it:

* Runs on Red Hat Enterprise Linux 8.9, last patched on 2 October 2024.
* Authenticates users against Active Directory over LDAPS at login (INT-AUS-044).
* Receives completed chromatography results from Waters Empower over REST/HTTPS at the end of each run (INT-AUS-062).
* Raises a deviation in Veeva Vault QMS automatically for each out-of-specification or out-of-trend result (INT-AUS-063).
* Informatica extracts results, sample data and instrument metadata daily over JDBC for the data lake (INT-AUS-018), and Power BI reads quality metrics daily over ODBC (INT-AUS-075).  Both connect straight to the database.
* The inventory records no forwarding of the LIMS audit trail to the SIEM, unlike the MES and the control system.
* The inventory records no interface that carries certificates of analysis to the electronic batch record, so how they get there is to be confirmed.

### How the model is put together

* The **decision** `CocoPharma::Decision::ThreatModel::AustinLabWareLIMS` records what I concluded.  It is the anchor: the blueprint, components and actors below are anchored to it and are deleted with it.
* The **solution blueprint** `CocoPharma::SolutionBlueprint::ThreatModel::AustinLabWareLIMS` is the picture, linked to the decision with `SolutionDesign`.
* 18 **solution components**: the system, 12 parts inside its boundary (nested as subcomponents) and 5 things outside it.  They are new components, not the ones in the supply chain, because their descriptions say what matters for security.
* 7 **actors**: 4 with legitimate access and 3 threats, each linked to the components they touch.
* 20 **solution linking wires**.  Each is one STRIDE threat on one data flow, so a flow exposed to three kinds of threat has three wires.
* 3 **risks**, each linked to its STRIDE threat, scoped to the component it threatens and linked to the controls that treat it.
* **Outcome** links from the decision to those risks and controls.

The link from the system itself to the decision uses the `Assessment` relationship and is in [threat-model-system-assessments.md](threat-model-system-assessments.md), which Gary Geeke loads.

### Inside the system boundary

| Component | Role | Type |
|---|---|---|
| LIMS Analyst Web Client | User entry point | User Interface |
| LIMS Application Server | Core application | Software Service |
| LIMS Result Entry and Approval Workflow | Quality decision | Multi-Step Process |
| LIMS Results Database | Record store | Data Storage |
| LIMS Specification and Method Library | Reference data | Data Storage |
| LIMS Roles and Permissions | Authorisation | Data Storage |
| LIMS Audit Trail | Evidence store | Data Storage |
| LIMS Directory Authentication Adapter | Authentication | Software Service |
| LIMS Instrument Results API | Inbound interface | Software Service |
| LIMS Deviation Notifier | Outbound interface | Automated Action |
| LIMS Database Listener for Extract and Reporting | Bulk access point | Software Service |
| LIMS Certificate of Analysis Generator | Published output | Publishing |

### Outside the system boundary

| Component | Role in the model | Type |
|---|---|---|
| Waters Empower (chromatography source for the LIMS) | Neighbouring system | Software Service |
| Veeva Vault QMS (deviation destination for the LIMS) | Neighbouring system | Third Party Process |
| Active Directory (identity provider for the LIMS) | Identity provider | Software Service |
| Informatica Extract Job (reading the LIMS) | Data consumer | Automated Action |
| Power BI Quality Dashboards (reading the LIMS) | Data consumer | User Interface |

### Actors

| Actor | Kind | Interacts with |
|---|---|---|
| Austin QC Analyst | Legitimate Actor | LIMS Analyst Web Client; Waters Empower (chromatography source for the LIMS) |
| Austin QC Reviewer | Legitimate Actor | LIMS Result Entry and Approval Workflow |
| Austin LIMS Administrator | Legitimate Actor | LIMS Roles and Permissions; LIMS Specification and Method Library; LIMS Audit Trail |
| Austin Data Integration Engineer | Legitimate Actor | Informatica Extract Job (reading the LIMS) |
| Analyst Under Pressure to Pass a Batch | Threat Actor | LIMS Result Entry and Approval Workflow; Waters Empower (chromatography source for the LIMS); LIMS Deviation Notifier |
| LIMS Administrator Holding a Laboratory Role | Threat Actor | LIMS Roles and Permissions; LIMS Specification and Method Library |
| Intruder Using the Extract Service Account | Threat Actor | Informatica Extract Job (reading the LIMS); LIMS Database Listener for Extract and Reporting |

### STRIDE coverage

| Threat | Data flows exposed | Risks rated |
|---|---|---|
| Spoofing | 3 | - |
| Tampering | 8 | Test result altered to pass an out-of-specification batch |
| Repudiation | 2 | - |
| Information Disclosure | 4 | Bulk extraction of quality control and formulation data |
| Denial of Service | 1 | - |
| Elevation of Privilege | 2 | LIMS administrator grants themselves approval rights |

A threat with data flows but no rated risk was considered and not thought serious enough to record on this pass.  It is a prompt for the next review.

---

## Part 1: The decision

The conclusion of the assessment, and the anchor for everything that explains it.

___

## Create Decision

### Display Name
Threat Assessment of LabWare Enterprise LIMS (Austin)

### Qualified Name
CocoPharma::Decision::ThreatModel::AustinLabWareLIMS

### Summary
LabWare Enterprise LIMS (Austin) may stay in operation.  The assessment found three risks - one critical, one high and one medium - and each is to be treated by the controls recorded as outcomes of this decision.

### Description
The decision reached by the Chief Information Security Officer after threat modelling LabWare Enterprise LIMS (Austin), inventory identifier AUS-SYS-024, with the STRIDE method on 16 November 2026.  The system may stay in operation while the risks are treated.  The critical finding is that a test result could be altered, or an out-of-specification result suppressed, so that a failing batch appears to pass.  The others are bulk extraction of laboratory data through the service account used for the daily extract, and an administrator giving themselves approval rights.  This decision is the anchor for the threat model: its solution blueprint, solution components and actors exist only to explain the decision and are deleted with it.

### Scope
The LIMS application server and analyst client, the result entry and approval workflow, the results database, the specification and method library, the roles and permissions, the audit trail, authentication against Active Directory, the instrument interface from Waters Empower, the deviation interface to Veeva Vault QMS, and the database access used by Informatica and Power BI.  The instruments and the neighbouring systems are outside the scope: they appear only as the other end of a data flow.

### Usage
Start here to find the threat model for the system, the risks it identified and the controls that treat them.  Review the decision when the system, its interfaces or its roles change, and at the next review date.

### Importance
Critical

### Disposition
Operate while the identified risks are treated

### Implications
- Nobody can both enter a result and approve it, and nobody who administers the LIMS holds a laboratory role in it
- An out-of-specification result always reaches the quality management system, and a failure to deliver it is noticed
- The extract and reporting accounts read views of what they need, not the tables
- Bulk reads of the results database are detected
- The LIMS audit trail is forwarded to the SIEM, as the MES and control system audit trails are

### Notes
Spoofing, repudiation and denial of service were considered and the relevant data flows are recorded on the blueprint, but this first pass did not rate a risk under any of them.  The absence of audit forwarding to the SIEM is the most significant of these and should be rated at the next review.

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
LabWare Enterprise LIMS (Austin) Threat Model

### Qualified Name
CocoPharma::SolutionBlueprint::ThreatModel::AustinLabWareLIMS

### Description
The security view of LabWare Enterprise LIMS (Austin): the system and the parts inside its boundary, the instruments, neighbouring systems and reporting tools that connect to it, the people who use it and the attackers considered, and the data flows between them marked with the STRIDE threats that apply.  System inventory identifier: AUS-SYS-024.

### Purpose
Threat model of LabWare Enterprise LIMS (Austin) using the STRIDE method.

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinLabWareLIMS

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinLabWareLIMS

### Element Id
CocoPharma::Decision::ThreatModel::AustinLabWareLIMS

### Label
threat-model

### Description
The security view of LabWare Enterprise LIMS (Austin) that explains this decision.

___

---
___

## Link Blueprint Child

### Blueprint
CocoPharma::SolutionBlueprint::ThreatModel::BatchManufacturing

### Blueprint Child
CocoPharma::SolutionBlueprint::ThreatModel::AustinLabWareLIMS

### Membership Type
System threat model

### Membership Rationale
The threat model of one of the systems that implements the supply chain: LabWare Enterprise LIMS (Austin).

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
LabWare Enterprise LIMS (Austin)

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::LabWareLIMS

### Description
The laboratory information management system in the Austin quality control laboratory, taken as a whole.  It manages the life of each sample, receives instrument results, records test results and generates certificates of analysis.  Inventory identifier AUS-SYS-024; it implements the Laboratory Information Management component of the supply chain.

### Solution Component Type
Software Service

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinLabWareLIMS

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinLabWareLIMS

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::LabWareLIMS

### Membership Type
System under assessment

### Membership Rationale
The system whose boundary this threat model draws.  The components nested inside it are the parts that an attacker would have to reach or abuse.

### Membership Status
VALIDATED

___

---
### 3.2 Inside the system boundary

Each part is created and then nested in the system as a subcomponent.  The label and description on the nesting say what the part does for the system.

___

## Create Solution Component

### Display Name
LIMS Analyst Web Client

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::AnalystClient

### Description
The screens that analysts and reviewers use to register samples, enter and review results and approve them.  The same client serves every role, so what a person can do depends entirely on the role they hold.

### Solution Component Type
User Interface

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinLabWareLIMS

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
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::LabWareLIMS

### Component Child
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::AnalystClient

### Label
User entry point

### Description
Where a result is entered, changed and approved by a person.

___

---
___

## Create Solution Component

### Display Name
LIMS Application Server

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::ApplicationServer

### Description
The server that runs the LIMS application and its interfaces, on Red Hat Enterprise Linux 8.9, last patched on 2 October 2024.

### Solution Component Type
Software Service

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinLabWareLIMS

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
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::LabWareLIMS

### Component Child
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::ApplicationServer

### Label
Core application

### Description
Enforces the workflow and the roles, when requests come through it.

___

---
___

## Create Solution Component

### Display Name
LIMS Result Entry and Approval Workflow

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::ResultWorkflow

### Description
The sequence that takes a result from entry or instrument import, through calculation and comparison with the specification, to second-person review and approval - and raises a deviation if the result is out of specification.  Reprocessing, re-entry and invalidation of a result are all part of it.

### Solution Component Type
Multi-Step Process

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinLabWareLIMS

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
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::LabWareLIMS

### Component Child
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::ResultWorkflow

### Label
Quality decision

### Description
The place where a failing result either becomes a deviation or is made to disappear.

___

---
___

## Create Solution Component

### Display Name
LIMS Results Database

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::ResultsDatabase

### Description
Holds samples, test results, instrument run metadata and the status of every test.  It is read directly by the extract and reporting tools, which do not pass through the application.

### Solution Component Type
Data Storage

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinLabWareLIMS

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
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::LabWareLIMS

### Component Child
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::ResultsDatabase

### Label
Record store

### Description
The results that decide whether a batch meets its specification.

___

---
___

## Create Solution Component

### Display Name
LIMS Specification and Method Library

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::SpecificationLibrary

### Description
Holds the test methods, the calculations and the acceptance limits for each material and product.  For personalised treatments these reveal the formulation.  Changing a limit changes the outcome of every test compared against it.

### Solution Component Type
Data Storage

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinLabWareLIMS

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
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::LabWareLIMS

### Component Child
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::SpecificationLibrary

### Label
Reference data

### Description
Defines what 'pass' means - and is valuable intellectual property.

___

---
___

## Create Solution Component

### Display Name
LIMS Roles and Permissions

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::RoleStore

### Description
The assignment of people to LIMS roles - analyst, reviewer, approver, administrator - and of permissions to roles.  Control of this store is control of who reviews whom.

### Solution Component Type
Data Storage

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinLabWareLIMS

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
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::LabWareLIMS

### Component Child
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::RoleStore

### Label
Authorisation

### Description
Decides who may enter, review and approve results.

___

---
___

## Create Solution Component

### Display Name
LIMS Audit Trail

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::AuditTrailStore

### Description
The system's record of every result entered, changed, reprocessed or invalidated, with who did it, when and the reason given.  The inventory records no forwarding of it to the SIEM, so the only copy is under the control of the LIMS administrators.

### Solution Component Type
Data Storage

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinLabWareLIMS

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
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::LabWareLIMS

### Component Child
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::AuditTrailStore

### Label
Evidence store

### Description
The record that makes a changed result visible.

___

---
___

## Create Solution Component

### Display Name
LIMS Directory Authentication Adapter

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::DirectoryAdapter

### Description
Checks a user's credentials and group memberships against Active Directory over LDAPS at login.

### Solution Component Type
Software Service

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinLabWareLIMS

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
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::LabWareLIMS

### Component Child
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::DirectoryAdapter

### Label
Authentication

### Description
Decides who a user is.

___

---
___

## Create Solution Component

### Display Name
LIMS Instrument Results API

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::InstrumentResultsAPI

### Description
The REST endpoint to which Waters Empower pushes completed chromatography results, integration parameters and instrument metadata at the end of each run.  Results that arrive here are not typed by a person, so they tend to be trusted more than they deserve.

### Solution Component Type
Software Service

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinLabWareLIMS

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
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::LabWareLIMS

### Component Child
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::InstrumentResultsAPI

### Label
Inbound interface

### Description
The route by which instrument results - as integrated, and possibly as reprocessed - enter the system.

___

---
___

## Create Solution Component

### Display Name
LIMS Deviation Notifier

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::DeviationNotifier

### Description
Raises a deviation record in Veeva Vault QMS whenever a result falls outside its specification or trend.  It is the only automatic link between a failing result and its investigation.

### Solution Component Type
Automated Action

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinLabWareLIMS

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
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::LabWareLIMS

### Component Child
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::DeviationNotifier

### Label
Outbound interface

### Description
Makes sure a failing result cannot be quietly ignored.

___

---
___

## Create Solution Component

### Display Name
LIMS Database Listener for Extract and Reporting

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::DatabaseListener

### Description
The database connection point used by Informatica over JDBC and by Power BI over ODBC.  The service accounts that connect here read tables directly, with rights much broader than their purpose needs, and their credentials are stored in the tools that use them.

### Solution Component Type
Software Service

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinLabWareLIMS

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
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::LabWareLIMS

### Component Child
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::DatabaseListener

### Label
Bulk access point

### Description
A way to read the laboratory's data in bulk without touching the application.

___

---
___

## Create Solution Component

### Display Name
LIMS Certificate of Analysis Generator

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::CertificateGenerator

### Description
Produces the certificate of analysis for a batch from its approved results.  The certificate is what the Qualified Person sees.

### Solution Component Type
Publishing

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinLabWareLIMS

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
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::LabWareLIMS

### Component Child
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::CertificateGenerator

### Label
Published output

### Description
Turns approved results into the document that release relies on.

___

---
### 3.3 Outside the system boundary

The neighbouring systems, security services, networks and suppliers that the system depends on or is exposed to.  Each is a member of the blueprint, and the membership says what part it plays in the model.

___

## Create Solution Component

### Display Name
Waters Empower (chromatography source for the LIMS)

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::Empower

### Description
The chromatography data system (AUS-SYS-027) that controls the HPLC and UPLC instruments and integrates their output.  How a peak is integrated decides the result, and integration can be repeated until the answer is acceptable.

### Solution Component Type
Software Service

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinLabWareLIMS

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinLabWareLIMS

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::Empower

### Membership Type
Neighbouring system

### Membership Rationale
Supplies analytical results, and is where a result can be reprocessed before the LIMS ever sees it.

### Membership Status
VALIDATED

___

---
___

## Create Solution Component

### Display Name
Veeva Vault QMS (deviation destination for the LIMS)

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::QMS

### Description
The cloud quality management system (AUS-SYS-025) in which out-of-specification results are investigated.  A deviation that does not arrive is never investigated.

### Solution Component Type
Third Party Process

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinLabWareLIMS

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinLabWareLIMS

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::QMS

### Membership Type
Neighbouring system

### Membership Rationale
Receives the deviations that the LIMS raises.

### Membership Status
VALIDATED

___

---
___

## Create Solution Component

### Display Name
Active Directory (identity provider for the LIMS)

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::AD

### Description
Microsoft Active Directory (AUS-SYS-031), the directory against which every LIMS login is checked.

### Solution Component Type
Software Service

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinLabWareLIMS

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinLabWareLIMS

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::AD

### Membership Type
Identity provider

### Membership Rationale
Authenticates every LIMS user.

### Membership Status
VALIDATED

___

---
___

## Create Solution Component

### Display Name
Informatica Extract Job (reading the LIMS)

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::Informatica

### Description
The Informatica IDMC job (AUS-SYS-042) that copies results, sample data and instrument run metadata to the data lake every day.  It holds the credentials of a service account with broad read access.

### Solution Component Type
Automated Action

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinLabWareLIMS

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinLabWareLIMS

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::Informatica

### Membership Type
Data consumer

### Membership Rationale
The legitimate bulk reader, and the holder of credentials that would let anyone else read in bulk.

### Membership Status
VALIDATED

___

---
___

## Create Solution Component

### Display Name
Power BI Quality Dashboards (reading the LIMS)

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::PowerBI

### Description
Power BI Premium (AUS-SYS-041) dashboards of right-first-time rates, turnaround times and pass and fail trends, refreshed daily over ODBC.

### Solution Component Type
User Interface

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinLabWareLIMS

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinLabWareLIMS

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::PowerBI

### Membership Type
Data consumer

### Membership Rationale
A second direct connection to the database, with its own stored credentials.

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
Austin QC Analyst

### Qualified Name
CocoPharma::SolutionRole::ThreatModel::AustinLabWareLIMS::QCAnalyst

### Description
A laboratory analyst who registers samples, runs tests, enters results and starts instrument runs.  Has an individual account with the analyst role.  Knows which results are close to the limit, and feels the pressure when a batch is waiting.

### Category
Legitimate Actor

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinLabWareLIMS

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinLabWareLIMS

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinLabWareLIMS::QCAnalyst

### Membership Type
Legitimate actor

### Membership Rationale
The person who creates the results on which release depends.

### Membership Status
VALIDATED

___

---
___

## Create Solution Role

### Display Name
Austin QC Reviewer

### Qualified Name
CocoPharma::SolutionRole::ThreatModel::AustinLabWareLIMS::QCReviewer

### Description
A senior analyst who reviews and approves results entered by others.  The independence of this second pair of eyes is the main control against a wrong or altered result.

### Category
Legitimate Actor

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinLabWareLIMS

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinLabWareLIMS

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinLabWareLIMS::QCReviewer

### Membership Type
Legitimate actor

### Membership Rationale
The second person whose independence the system has to protect.

### Membership Status
VALIDATED

___

---
___

## Create Solution Role

### Display Name
Austin LIMS Administrator

### Qualified Name
CocoPharma::SolutionRole::ThreatModel::AustinLabWareLIMS::LIMSAdministrator

### Description
Maintains the LIMS configuration, the specification and method library, user roles and interfaces.  In a small laboratory team, may also be a working analyst.

### Category
Legitimate Actor

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinLabWareLIMS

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinLabWareLIMS

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinLabWareLIMS::LIMSAdministrator

### Membership Type
Legitimate actor

### Membership Rationale
Holds the access that could undo segregation of duties.

### Membership Status
VALIDATED

___

---
___

## Create Solution Role

### Display Name
Austin Data Integration Engineer

### Qualified Name
CocoPharma::SolutionRole::ThreatModel::AustinLabWareLIMS::DataIntegrationEngineer

### Description
Builds and runs the Informatica jobs that extract from the LIMS, and manages the service account credentials stored in the tool.

### Category
Legitimate Actor

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinLabWareLIMS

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinLabWareLIMS

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinLabWareLIMS::DataIntegrationEngineer

### Membership Type
Legitimate actor

### Membership Rationale
Looks after the credentials that give bulk access to laboratory data.

### Membership Status
VALIDATED

___

---
### 4.2 Threats

___

## Create Solution Role

### Display Name
Analyst Under Pressure to Pass a Batch

### Qualified Name
CocoPharma::SolutionRole::ThreatModel::AustinLabWareLIMS::AnalystUnderReleasePressure

### Description
An analyst or reviewer who, under pressure to release a batch on time, reprocesses, re-enters or invalidates a failing result until it passes, or stops an out-of-specification result from raising a deviation.  Acts with legitimate access, and can usually offer a plausible scientific reason.

### Category
Threat Actor

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinLabWareLIMS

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinLabWareLIMS

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinLabWareLIMS::AnalystUnderReleasePressure

### Membership Type
Threat actor

### Membership Rationale
The tampering threat: the most likely and the most damaging in this model.

### Membership Status
VALIDATED

___

---
___

## Create Solution Role

### Display Name
LIMS Administrator Holding a Laboratory Role

### Qualified Name
CocoPharma::SolutionRole::ThreatModel::AustinLabWareLIMS::AdministratorWithLaboratoryRole

### Description
An administrator who is also an analyst, or an analyst who obtains an administrator's access, and who changes their own role so that they can approve their own results or alter a specification.

### Category
Threat Actor

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinLabWareLIMS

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinLabWareLIMS

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinLabWareLIMS::AdministratorWithLaboratoryRole

### Membership Type
Threat actor

### Membership Rationale
The elevation of privilege threat: control of the roles used to remove the reviewer.

### Membership Status
VALIDATED

___

---
___

## Create Solution Role

### Display Name
Intruder Using the Extract Service Account

### Qualified Name
CocoPharma::SolutionRole::ThreatModel::AustinLabWareLIMS::ExtractCredentialThief

### Description
An external intruder, or an insider with access to the integration tool, who obtains the credentials of the extract service account and uses them to copy test methods, specifications and results in bulk.  Wants the company's intellectual property - and, for personalised batches, data that can be linked to a patient.

### Category
Threat Actor

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinLabWareLIMS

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinLabWareLIMS

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinLabWareLIMS::ExtractCredentialThief

### Membership Type
Threat actor

### Membership Rationale
The information disclosure threat: a broad service account used as a way to the laboratory's data.

### Membership Status
VALIDATED

___

---
## Part 5: The data flows and their threats

One wire for each STRIDE threat that applies to a data flow.  The label is the kind of threat and the description is how it would happen here.

| From | To | Threat | How |
|---|---|---|---|
| LIMS Analyst Web Client | LIMS Application Server | Tampering | A result is re-entered or changed by the person who entered it, with a reason that nobody questions. |
| LIMS Analyst Web Client | LIMS Application Server | Repudiation | An analyst denies having changed a result, and the only record of the change is one that an administrator could have altered. |
| LIMS Application Server | LIMS Result Entry and Approval Workflow | Tampering | A failing result is reprocessed, invalidated or replaced so that an out-of-specification batch appears to pass. |
| LIMS Result Entry and Approval Workflow | LIMS Results Database | Tampering | A result is changed directly in the database, bypassing review and the audit trail. |
| LIMS Result Entry and Approval Workflow | LIMS Specification and Method Library | Tampering | An acceptance limit or a calculation is changed so that a result which would have failed now passes. |
| LIMS Result Entry and Approval Workflow | LIMS Audit Trail | Repudiation | The record of a changed result exists only inside the LIMS, where its administrators can reach it, and is not forwarded to the SIEM. |
| Waters Empower (chromatography source for the LIMS) | LIMS Instrument Results API | Tampering | A chromatogram is re-integrated in Empower until the result is acceptable, and only the final answer is pushed to the LIMS. |
| Waters Empower (chromatography source for the LIMS) | LIMS Instrument Results API | Spoofing | Results are pushed to the endpoint by something other than the chromatography system and are accepted as instrument data. |
| LIMS Result Entry and Approval Workflow | LIMS Deviation Notifier | Tampering | An out-of-specification result is suppressed, or its status changed, before the deviation is raised. |
| LIMS Deviation Notifier | Veeva Vault QMS (deviation destination for the LIMS) | Denial of Service | The call to the quality management system fails and is not retried or noticed, so a failing result is never investigated. |
| LIMS Deviation Notifier | Veeva Vault QMS (deviation destination for the LIMS) | Tampering | The content of a deviation is altered or diluted on its way to the quality management system. |
| LIMS Directory Authentication Adapter | Active Directory (identity provider for the LIMS) | Spoofing | A reviewer's credentials are used by the analyst whose work they are supposed to review. |
| LIMS Application Server | LIMS Roles and Permissions | Elevation of Privilege | An administrator gives themselves, or a colleague, a role that lets them approve their own results or change a specification. |
| Informatica Extract Job (reading the LIMS) | LIMS Database Listener for Extract and Reporting | Information Disclosure | The extract service account, or its stored credentials, is used to copy test methods, specifications and results in bulk. |
| Informatica Extract Job (reading the LIMS) | LIMS Database Listener for Extract and Reporting | Spoofing | Somebody other than the extract job connects with its credentials, from another host, and is indistinguishable from it. |
| Power BI Quality Dashboards (reading the LIMS) | LIMS Database Listener for Extract and Reporting | Information Disclosure | The reporting connection is used to read far more than the quality metrics the dashboards need. |
| LIMS Database Listener for Extract and Reporting | LIMS Results Database | Information Disclosure | Table-level read access exposes every result for every product, including personalised batches that can be linked to a patient. |
| LIMS Database Listener for Extract and Reporting | LIMS Specification and Method Library | Information Disclosure | Test methods and specifications, which reveal formulations, are readable by accounts that need only results. |
| LIMS Database Listener for Extract and Reporting | LIMS Results Database | Elevation of Privilege | A service account intended for reading turns out to have rights to write, or to read tables it was never meant to see. |
| LIMS Results Database | LIMS Certificate of Analysis Generator | Tampering | A certificate of analysis is produced from results that were altered after approval, or is edited after it is produced. |

___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::AnalystClient

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::ApplicationServer

### Label
Tampering

### Description
A result is re-entered or changed by the person who entered it, with a reason that nobody questions.

### Data Exchanged
Sample registrations, test results and approvals

### Frequency
real-time

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::AnalystClient

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::ApplicationServer

### Label
Repudiation

### Description
An analyst denies having changed a result, and the only record of the change is one that an administrator could have altered.

### Data Exchanged
Sample registrations, test results and approvals

### Frequency
real-time

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::ApplicationServer

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::ResultWorkflow

### Label
Tampering

### Description
A failing result is reprocessed, invalidated or replaced so that an out-of-specification batch appears to pass.

### Data Exchanged
Test results and their status

### Frequency
real-time

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::ResultWorkflow

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::ResultsDatabase

### Label
Tampering

### Description
A result is changed directly in the database, bypassing review and the audit trail.

### Data Exchanged
Test results and their status

### Frequency
real-time

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::ResultWorkflow

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::SpecificationLibrary

### Label
Tampering

### Description
An acceptance limit or a calculation is changed so that a result which would have failed now passes.

### Data Exchanged
Test methods, calculations and acceptance limits

### Frequency
on change

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::ResultWorkflow

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::AuditTrailStore

### Label
Repudiation

### Description
The record of a changed result exists only inside the LIMS, where its administrators can reach it, and is not forwarded to the SIEM.

### Data Exchanged
Result entries, changes, reprocessing and invalidations

### Frequency
real-time

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::Empower

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::InstrumentResultsAPI

### Label
Tampering

### Description
A chromatogram is re-integrated in Empower until the result is acceptable, and only the final answer is pushed to the LIMS.

### Protocol
REST/HTTPS

### Data Exchanged
Chromatography results, integration parameters and instrument metadata

### Frequency
on analysis completion

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::Empower

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::InstrumentResultsAPI

### Label
Spoofing

### Description
Results are pushed to the endpoint by something other than the chromatography system and are accepted as instrument data.

### Protocol
REST/HTTPS

### Data Exchanged
Chromatography results, integration parameters and instrument metadata

### Frequency
on analysis completion

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::ResultWorkflow

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::DeviationNotifier

### Label
Tampering

### Description
An out-of-specification result is suppressed, or its status changed, before the deviation is raised.

### Data Exchanged
Out-of-specification and out-of-trend results

### Frequency
on out-of-spec result

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::DeviationNotifier

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::QMS

### Label
Denial of Service

### Description
The call to the quality management system fails and is not retried or noticed, so a failing result is never investigated.

### Protocol
REST/HTTPS

### Data Exchanged
Out-of-specification and out-of-trend analytical results

### Frequency
on out-of-spec result

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::DeviationNotifier

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::QMS

### Label
Tampering

### Description
The content of a deviation is altered or diluted on its way to the quality management system.

### Protocol
REST/HTTPS

### Data Exchanged
Out-of-specification and out-of-trend analytical results

### Frequency
on out-of-spec result

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::DirectoryAdapter

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::AD

### Label
Spoofing

### Description
A reviewer's credentials are used by the analyst whose work they are supposed to review.

### Protocol
LDAP/S

### Data Exchanged
User credentials and group memberships for LIMS role authorisation

### Frequency
real-time

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::ApplicationServer

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::RoleStore

### Label
Elevation of Privilege

### Description
An administrator gives themselves, or a colleague, a role that lets them approve their own results or change a specification.

### Data Exchanged
Role assignments and permissions

### Frequency
on change

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::Informatica

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::DatabaseListener

### Label
Information Disclosure

### Description
The extract service account, or its stored credentials, is used to copy test methods, specifications and results in bulk.

### Protocol
JDBC

### Data Exchanged
QC test results, sample lifecycle data and instrument run metadata

### Frequency
daily

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::Informatica

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::DatabaseListener

### Label
Spoofing

### Description
Somebody other than the extract job connects with its credentials, from another host, and is indistinguishable from it.

### Protocol
JDBC

### Data Exchanged
QC test results, sample lifecycle data and instrument run metadata

### Frequency
daily

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::PowerBI

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::DatabaseListener

### Label
Information Disclosure

### Description
The reporting connection is used to read far more than the quality metrics the dashboards need.

### Protocol
ODBC

### Data Exchanged
Right-first-time rates, test turnaround times and QC pass/fail trends

### Frequency
daily

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::DatabaseListener

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::ResultsDatabase

### Label
Information Disclosure

### Description
Table-level read access exposes every result for every product, including personalised batches that can be linked to a patient.

### Data Exchanged
QC test results, sample lifecycle data and instrument run metadata

### Frequency
daily

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::DatabaseListener

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::SpecificationLibrary

### Label
Information Disclosure

### Description
Test methods and specifications, which reveal formulations, are readable by accounts that need only results.

### Data Exchanged
Test methods, calculations and acceptance limits

### Frequency
daily

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::DatabaseListener

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::ResultsDatabase

### Label
Elevation of Privilege

### Description
A service account intended for reading turns out to have rights to write, or to read tables it was never meant to see.

### Data Exchanged
QC test results, sample lifecycle data and instrument run metadata

### Frequency
daily

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::ResultsDatabase

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::CertificateGenerator

### Label
Tampering

### Description
A certificate of analysis is produced from results that were altered after approval, or is edited after it is produced.

### Data Exchanged
Approved results for a batch

### Frequency
on batch completion

___

---
## Part 6: The actors and the components they touch

Each link says what the actor does with the component and why that matters for security.

___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::AnalystClient

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinLabWareLIMS::QCAnalyst

### Label
Enters test results

### Description
Enters and corrects results under their own account.  Every change should carry a reason, and be visible to somebody who did not make it.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::Empower

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinLabWareLIMS::QCAnalyst

### Label
Runs and integrates analyses

### Description
Controls how a chromatogram is integrated before the result reaches the LIMS, which is why reprocessing has to be visible.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::ResultWorkflow

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinLabWareLIMS::QCReviewer

### Label
Reviews and approves results

### Description
Provides the independent second check.  The system must make sure the reviewer is never the person who entered the result.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::RoleStore

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinLabWareLIMS::LIMSAdministrator

### Label
Assigns roles

### Description
Decides who holds which role.  Role changes need review by somebody outside the laboratory's own reporting line.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::SpecificationLibrary

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinLabWareLIMS::LIMSAdministrator

### Label
Maintains specifications and methods

### Description
Changes acceptance limits and calculations under change control.  A change here needs a second person.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::AuditTrailStore

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinLabWareLIMS::LIMSAdministrator

### Label
Can reach the audit trail

### Description
Administers the system that holds the only copy of the evidence of changes to results.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::Informatica

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinLabWareLIMS::DataIntegrationEngineer

### Label
Runs the daily extract

### Description
Manages the job and the service account credentials stored in it.  Those credentials should be in a secrets store and rotated.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::ResultWorkflow

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinLabWareLIMS::AnalystUnderReleasePressure

### Label
Makes a failing result pass

### Description
Reprocesses, re-enters or invalidates a result until it meets the specification, or prevents the out-of-specification status from being recorded.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::Empower

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinLabWareLIMS::AnalystUnderReleasePressure

### Label
Re-integrates until it passes

### Description
Repeats the integration of a chromatogram and lets only the acceptable answer reach the LIMS.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::DeviationNotifier

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinLabWareLIMS::AnalystUnderReleasePressure

### Label
Stops a deviation being raised

### Description
Changes or clears a result before the deviation is sent to the quality management system.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::RoleStore

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinLabWareLIMS::AdministratorWithLaboratoryRole

### Label
Grants themselves approval rights

### Description
Changes their own role, or uses a second account, so that they can approve their own work.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::SpecificationLibrary

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinLabWareLIMS::AdministratorWithLaboratoryRole

### Label
Alters a specification

### Description
Widens an acceptance limit so that a result passes without the result itself being touched.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::Informatica

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinLabWareLIMS::ExtractCredentialThief

### Label
Obtains the service account credentials

### Description
Finds the credentials of the extract account in the integration tool, a script or a configuration file.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::DatabaseListener

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinLabWareLIMS::ExtractCredentialThief

### Label
Copies laboratory data in bulk

### Description
Connects as the service account and reads methods, specifications and results at leisure, looking like the daily extract.

___

---
## Part 7: The risks

Each risk is created, linked to the STRIDE threat that gives rise to it, and scoped to the component in this threat model that it threatens.  The likelihood and impact are in the description and the overall rating is the importance.

___

## Create Risk

### Display Name
Test result altered to pass an out-of-specification batch

### Qualified Name
CocoPharma::Risk::ThreatModel::AustinLabWareLIMS::TestResultAltered

### Domain Identifier
Security

### Summary
A result is changed, reprocessed or re-entered so that an out-of-specification batch appears to pass, or the out-of-specification result is suppressed before a deviation is raised.

### Description
A result is changed, reprocessed or re-entered so that an out-of-specification batch appears to pass, or the out-of-specification result is suppressed before a deviation is raised.  **System:** LabWare Enterprise LIMS (Austin) (AUS-SYS-024).  **Likelihood:** Medium - the pressure to release a batch is real and the opportunity exists.  **Impact:** Critical - a failing product is certified and reaches patients.  **Overall rating:** Critical.

### Implications
- Every change to a result is recorded with who made it, when and why
- An out-of-specification result always raises a deviation

### Importance
Critical

### Category
STRIDE - Tampering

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
Threat::STRIDE::Tampering

### Policy
CocoPharma::Risk::ThreatModel::AustinLabWareLIMS::TestResultAltered

### Rationale
A changed result changes the release decision.

___

---
___

## Link Element To Scope

### Target Element
CocoPharma::Risk::ThreatModel::AustinLabWareLIMS::TestResultAltered

### Scope Reference
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::ResultWorkflow

### Label
threatened-component

### Description
The workflow holds the results that decide whether a batch meets its specification, and decides whether a failing result raises a deviation.

___

---
___

## Create Risk

### Display Name
Bulk extraction of quality control and formulation data

### Qualified Name
CocoPharma::Risk::ThreatModel::AustinLabWareLIMS::BulkExtractionOfQCData

### Domain Identifier
Security

### Summary
The service account used for the daily extract, or its credentials, is used to copy test methods, specifications and results in bulk.  For personalised treatments these reveal the formulation.

### Description
The service account used for the daily extract, or its credentials, is used to copy test methods, specifications and results in bulk.  For personalised treatments these reveal the formulation.  **System:** LabWare Enterprise LIMS (Austin) (AUS-SYS-024).  **Likelihood:** Medium - the account has broad read access and its credentials are in an integration tool.  **Impact:** High - loss of intellectual property, and of patient-linked data for personalised batches.  **Overall rating:** High.

### Implications
- Service accounts can read only what their interface needs
- Unusual extraction is detected and investigated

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
CocoPharma::Risk::ThreatModel::AustinLabWareLIMS::BulkExtractionOfQCData

### Rationale
A broad service account is a route to the laboratory's data in bulk.

___

---
___

## Link Element To Scope

### Target Element
CocoPharma::Risk::ThreatModel::AustinLabWareLIMS::BulkExtractionOfQCData

### Scope Reference
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::DatabaseListener

### Label
threatened-component

### Description
A service account connects here daily to read the LIMS database for the data lake.

___

---
___

## Create Risk

### Display Name
LIMS administrator grants themselves approval rights

### Qualified Name
CocoPharma::Risk::ThreatModel::AustinLabWareLIMS::AdministratorApprovesOwnResults

### Domain Identifier
Security

### Summary
An analyst who also administers the LIMS, or who obtains an administrator's access, changes their own role so that they can approve results or alter a specification.

### Description
An analyst who also administers the LIMS, or who obtains an administrator's access, changes their own role so that they can approve results or alter a specification.  **System:** LabWare Enterprise LIMS (Austin) (AUS-SYS-024).  **Likelihood:** Low - few people have administrative access.  **Impact:** High - the independence of review in the laboratory is lost.  **Overall rating:** Medium.

### Implications
- Administrative and business roles in the quality systems are held by different people
- Role changes are reviewed independently

### Importance
Medium

### Category
STRIDE - Elevation of privilege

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
Threat::STRIDE::ElevationOfPrivilege

### Policy
CocoPharma::Risk::ThreatModel::AustinLabWareLIMS::AdministratorApprovesOwnResults

### Rationale
Control of the roles is control of the review.

___

---
___

## Link Element To Scope

### Target Element
CocoPharma::Risk::ThreatModel::AustinLabWareLIMS::AdministratorApprovesOwnResults

### Scope Reference
CocoPharma::SolutionComponent::ThreatModel::AustinLabWareLIMS::RoleStore

### Label
threatened-component

### Description
Roles in the LIMS decide who may enter, review and approve results.

___

---
## Part 8: The mitigations

Each risk is linked to the governance controls that treat it.  The new controls are defined in [batch-manufacturing-threat-model.md](batch-manufacturing-threat-model.md); the Annex A controls are in the [statement of applicability](../statement-of-applicability.md).

___

## Link Governance Mechanism

### Policy
CocoPharma::Risk::ThreatModel::AustinLabWareLIMS::TestResultAltered

### Mechanism
CocoPharma::GovernanceControl::SegregationOfDutiesInQualitySystems

### Rationale
The person who enters a result cannot approve it, and changes need a second person.

___

---
___

## Link Governance Mechanism

### Policy
CocoPharma::Risk::ThreatModel::AustinLabWareLIMS::TestResultAltered

### Mechanism
CocoPharma::GovernanceControl::InterfaceMessageIntegrity

### Rationale
Protects results arriving from the instruments and deviations leaving for the QMS.

___

---
___

## Link Governance Mechanism

### Policy
CocoPharma::Risk::ThreatModel::AustinLabWareLIMS::BulkExtractionOfQCData

### Mechanism
CocoPharma::GovernanceControl::LeastPrivilegeServiceAccounts

### Rationale
Restricts the account to views of what the extract needs and alerts on bulk reads.

___

---
___

## Link Governance Mechanism

### Policy
CocoPharma::Risk::ThreatModel::AustinLabWareLIMS::BulkExtractionOfQCData

### Mechanism
CocoPharma::GovernanceControl::ISO27001-A-5-15-AccessControl

### Rationale
The access control policy applies to service accounts as well as people.

___

---
___

## Link Governance Mechanism

### Policy
CocoPharma::Risk::ThreatModel::AustinLabWareLIMS::AdministratorApprovesOwnResults

### Mechanism
CocoPharma::GovernanceControl::SegregationOfDutiesInQualitySystems

### Rationale
Separates administration from laboratory roles and reports role changes to quality assurance.

___

---
## Part 9: The outcomes of the decision

The decision is linked to what it led to: the risks it identified and the controls it calls for or relies on.

### 9.1 Risks identified

___

## Link Decision Outcome

### Decision
CocoPharma::Decision::ThreatModel::AustinLabWareLIMS

### Outcome
CocoPharma::Risk::ThreatModel::AustinLabWareLIMS::TestResultAltered

### Label
identified-risk

### Description
A result is changed, reprocessed or re-entered so that an out-of-specification batch appears to pass, or the out-of-specification result is suppressed before a deviation is raised.  (STRIDE - Tampering.)

### Importance
Critical

### Disposition
To be treated

___

---
___

## Link Decision Outcome

### Decision
CocoPharma::Decision::ThreatModel::AustinLabWareLIMS

### Outcome
CocoPharma::Risk::ThreatModel::AustinLabWareLIMS::BulkExtractionOfQCData

### Label
identified-risk

### Description
The service account used for the daily extract, or its credentials, is used to copy test methods, specifications and results in bulk.  For personalised treatments these reveal the formulation.  (STRIDE - Information disclosure.)

### Importance
High

### Disposition
To be treated

___

---
___

## Link Decision Outcome

### Decision
CocoPharma::Decision::ThreatModel::AustinLabWareLIMS

### Outcome
CocoPharma::Risk::ThreatModel::AustinLabWareLIMS::AdministratorApprovesOwnResults

### Label
identified-risk

### Description
An analyst who also administers the LIMS, or who obtains an administrator's access, changes their own role so that they can approve results or alter a specification.  (STRIDE - Elevation of privilege.)

### Importance
Medium

### Disposition
To be treated

___

---
### 9.2 Controls

___

## Link Decision Outcome

### Decision
CocoPharma::Decision::ThreatModel::AustinLabWareLIMS

### Outcome
CocoPharma::GovernanceControl::SegregationOfDutiesInQualitySystems

### Label
required-control

### Description
For the risk "Test result altered to pass an out-of-specification batch": The person who enters a result cannot approve it, and changes need a second person.  For the risk "LIMS administrator grants themselves approval rights": Separates administration from laboratory roles and reports role changes to quality assurance.

### Importance
Critical

### Disposition
To be implemented

___

---
___

## Link Decision Outcome

### Decision
CocoPharma::Decision::ThreatModel::AustinLabWareLIMS

### Outcome
CocoPharma::GovernanceControl::InterfaceMessageIntegrity

### Label
required-control

### Description
For the risk "Test result altered to pass an out-of-specification batch": Protects results arriving from the instruments and deviations leaving for the QMS.

### Importance
Critical

### Disposition
To be implemented

___

---
___

## Link Decision Outcome

### Decision
CocoPharma::Decision::ThreatModel::AustinLabWareLIMS

### Outcome
CocoPharma::GovernanceControl::LeastPrivilegeServiceAccounts

### Label
required-control

### Description
For the risk "Bulk extraction of quality control and formulation data": Restricts the account to views of what the extract needs and alerts on bulk reads.

### Importance
High

### Disposition
To be implemented

___

---
___

## Link Decision Outcome

### Decision
CocoPharma::Decision::ThreatModel::AustinLabWareLIMS

### Outcome
CocoPharma::GovernanceControl::ISO27001-A-5-15-AccessControl

### Label
relied-upon-control

### Description
For the risk "Bulk extraction of quality control and formulation data": The access control policy applies to service accounts as well as people.

### Importance
High

### Disposition
Relied upon, as assessed in the statement of applicability

___

---
### 9.3 The Chief Information Security Officer's folio

___

## Add Member to Collection

### Collection Id
CocoPharma::Folio::ChiefInformationSecurityOfficer

### Element Id
CocoPharma::Decision::ThreatModel::AustinLabWareLIMS

### Membership Type
Threat assessment decision

### Membership Rationale
The decision, and with it the threat model, for LabWare Enterprise LIMS (Austin), maintained by the Chief Information Security Officer.

### Membership Status
VALIDATED

___

---
