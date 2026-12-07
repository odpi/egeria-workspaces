# Coco Pharmaceuticals - Threat Model for Siemens Opcenter MES (Austin)

> **Author:** Simon Burr (Chief Information Security Officer)
> **Version:** 2.0
> **Status:** ACTIVE
> **Date:** 2026-11-25
> **Description:** STRIDE threat model for Siemens Opcenter MES (Austin) (AUS-SYS-022): the decision that anchors it, its solution blueprint, the solution components and actors created for the analysis, the data flows marked with the threats that apply, the risks and the controls that treat them. Load as `simonburr`, after `batch-manufacturing-threat-model.md`.

---

## Overview

The manufacturing execution system at the Austin plant, which directs and records each production step.  It is where the batch record begins: an error or a falsehood introduced here is carried, signed and timestamped, all the way to the release decision.

In the supply chain it implements Manufacturing Execution (`CocoPharma::SolutionComponent::ManufacturingExecution`).

What the systems inventory says about it:

* Runs on Windows Server 2022, last patched on 20 September 2024.
* Authenticates users against Active Directory over LDAPS at every login (INT-AUS-043).
* Exchanges production orders and confirmations with SAP S/4HANA hourly over RFC/HTTPS (INT-AUS-005).
* Receives telemetry from FactoryTalk SCADA over OPC-UA (INT-AUS-001) and cleanroom conditions from Honeywell Building Manager over BACnet/MQTT (INT-AUS-002).
* Exchanges batch record events with Veeva Vault EBR in real time (INT-AUS-003) and posts batch completion and deviations to Veeva Vault QMS (INT-AUS-004), both over REST/HTTPS.
* Publishes production events to Apache Kafka for the data lake (INT-AUS-006).
* Forwards its 21 CFR Part 11 audit trail to the Splunk SIEM as syslog over UDP, which is neither authenticated nor reliable (INT-AUS-060).
* The inventory lists the Palo Alto firewall (AUS-SYS-037) and Veeam Backup & Replication (AUS-SYS-036) but records no interface between either and the MES.  They are in the model because the ransomware threat turns on them; what they actually do for the MES is to be confirmed with Gary Geeke.

### How the model is put together

* The **decision** `CocoPharma::Decision::ThreatModel::AustinOpcenterMES` records what I concluded.  It is the anchor: the blueprint, components and actors below are anchored to it and are deleted with it.
* The **solution blueprint** `CocoPharma::SolutionBlueprint::ThreatModel::AustinOpcenterMES` is the picture, linked to the decision with `SolutionDesign`.
* 23 **solution components**: the system, 11 parts inside its boundary (nested as subcomponents) and 11 things outside it.  They are new components, not the ones in the supply chain, because their descriptions say what matters for security.
* 8 **actors**: 4 with legitimate access and 4 threats, each linked to the components they touch.
* 27 **solution linking wires**.  Each is one STRIDE threat on one data flow, so a flow exposed to three kinds of threat has three wires.
* 4 **risks**, each linked to its STRIDE threat, scoped to the component it threatens and linked to the controls that treat it.
* **Outcome** links from the decision to those risks and controls.

The link from the system itself to the decision uses the `Assessment` relationship and is in [threat-model-system-assessments.md](threat-model-system-assessments.md), which Gary Geeke loads.

### Inside the system boundary

| Component | Role | Type |
|---|---|---|
| MES Shop-Floor Terminals | Operator entry point | User Interface |
| Opcenter Execution Server | Core application | Software Service |
| MES Electronic Signature Service | Signature control | Software Service |
| MES Production Database | Record store | Data Storage |
| MES Audit Trail | Evidence store | Data Storage |
| MES Directory Authentication Adapter | Authentication | Software Service |
| MES SAP Order Interface | Inbound interface | Automated Action |
| MES Batch Record API Client | Outbound interface | Software Service |
| MES Telemetry Collector | Inbound interface | Long Running Daemon |
| MES Audit Log Forwarder | Outbound interface | Long Running Daemon |
| MES Production Event Publisher | Outbound interface | Data Distribution |

### Outside the system boundary

| Component | Role in the model | Type |
|---|---|---|
| SAP S/4HANA (source of production orders for the MES) | Neighbouring system | Software Service |
| FactoryTalk SCADA (telemetry source for the MES) | Neighbouring system | Software Service |
| Honeywell Building Manager (cleanroom conditions for the MES) | Neighbouring system | Software Service |
| Veeva Vault EBR (batch record destination for the MES) | Neighbouring system | Third Party Process |
| Veeva Vault QMS (deviation destination for the MES) | Neighbouring system | Third Party Process |
| Active Directory (identity provider for the MES) | Identity provider | Software Service |
| Splunk SIEM (audit destination for the MES) | Security monitoring | Software Service |
| Apache Kafka (event destination for the MES) | Neighbouring system | Data Distribution |
| Austin Corporate Network (as a route to the MES) | Network zone | Data Distribution |
| Plant Network Firewall (in front of the MES) | Network gateway | Software Service |
| Veeam Backup Service (for the MES) | Recovery service | Software Service |

### Actors

| Actor | Kind | Interacts with |
|---|---|---|
| Austin Line Operator | Legitimate Actor | MES Shop-Floor Terminals; MES Electronic Signature Service |
| Austin Production Shift Supervisor | Legitimate Actor | MES Shop-Floor Terminals |
| Austin MES Administrator | Legitimate Actor | Opcenter Execution Server; MES Production Database; MES Audit Log Forwarder |
| Austin Production Planner | Legitimate Actor | SAP S/4HANA (source of production orders for the MES) |
| Operator Using a Colleague's Login | Threat Actor | MES Shop-Floor Terminals; MES Electronic Signature Service |
| Insider Altering an Order or Recipe | Threat Actor | MES SAP Order Interface; MES Production Database |
| Ransomware Crew Entering from the Corporate Network | Threat Actor | Austin Corporate Network (as a route to the MES); Opcenter Execution Server; Veeam Backup Service (for the MES) |
| Intruder on the Austin Plant Network | Threat Actor | Splunk SIEM (audit destination for the MES); MES Telemetry Collector |

### STRIDE coverage

| Threat | Data flows exposed | Risks rated |
|---|---|---|
| Spoofing | 7 | Batch steps signed under a shared operator login |
| Tampering | 6 | Production order or recipe altered between SAP and the shop floor |
| Repudiation | 5 | MES audit trail lost or forged on its way to the SIEM |
| Information Disclosure | 3 | - |
| Denial of Service | 4 | Ransomware on the MES server halts the Austin lines |
| Elevation of Privilege | 2 | - |

A threat with data flows but no rated risk was considered and not thought serious enough to record on this pass.  It is a prompt for the next review.

---

## Part 1: The decision

The conclusion of the assessment, and the anchor for everything that explains it.

___

## Create Decision

### Display Name
Threat Assessment of Siemens Opcenter MES (Austin)

### Qualified Name
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

### Summary
Siemens Opcenter MES (Austin) may stay in operation.  The assessment found four risks - one critical and three high - and each is to be treated by the controls recorded as outcomes of this decision.

### Description
The decision reached by the Chief Information Security Officer after threat modelling Siemens Opcenter MES (Austin), inventory identifier AUS-SYS-022, with the STRIDE method on 16 November 2026.  The system may stay in operation while the risks are treated.  The most serious finding is that ransomware arriving from the corporate network could halt the Austin lines; the most likely is that the independent copy of the audit trail is incomplete, because it is forwarded over UDP.  This decision is the anchor for the threat model: its solution blueprint, solution components and actors exist only to explain the decision and are deleted with it.

### Scope
The MES server and its shop-floor terminals at the Austin plant, its production database and audit trail, its authentication against Active Directory, and its interfaces to SAP S/4HANA, FactoryTalk SCADA, Honeywell Building Manager, Veeva Vault EBR, Veeva Vault QMS, Apache Kafka and the Splunk SIEM.  The neighbouring systems are outside the scope: they appear only as the other end of a data flow.

### Usage
Start here to find the threat model for the system, the risks it identified and the controls that treat them.  Review the decision when the system, its interfaces or its suppliers change, and at the next review date.

### Importance
Critical

### Disposition
Operate while the identified risks are treated

### Implications
- Shared and generic logins are removed from the shop-floor terminals
- The interface from SAP S/4HANA authenticates both ends and detects a changed order
- Audit forwarding to the SIEM moves from UDP to an authenticated, sequenced transport
- The MES can be restored from a backup that ransomware on the server cannot reach
- The paths from the corporate network to the MES server are confirmed and reduced

### Notes
Information disclosure and elevation of privilege were considered and the relevant data flows are recorded on the blueprint, but this first pass did not rate a risk under either.  Both are prompts for the next review, as are the firewall rules and backup arrangements that the inventory does not yet describe.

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
Siemens Opcenter MES (Austin) Threat Model

### Qualified Name
CocoPharma::SolutionBlueprint::ThreatModel::AustinOpcenterMES

### Description
The security view of Siemens Opcenter MES (Austin): the system and the parts inside its boundary, the neighbouring systems and security services it depends on, the people who use it and the attackers considered, and the data flows between them marked with the STRIDE threats that apply.  System inventory identifier: AUS-SYS-022.

### Purpose
Threat model of Siemens Opcenter MES (Austin) using the STRIDE method.

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinOpcenterMES

### Element Id
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

### Label
threat-model

### Description
The security view of Siemens Opcenter MES (Austin) that explains this decision.

___

---
___

## Link Blueprint Child

### Blueprint
CocoPharma::SolutionBlueprint::ThreatModel::BatchManufacturing

### Blueprint Child
CocoPharma::SolutionBlueprint::ThreatModel::AustinOpcenterMES

### Membership Type
System threat model

### Membership Rationale
The threat model of one of the systems that implements the supply chain: Siemens Opcenter MES (Austin).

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
Siemens Opcenter MES (Austin)

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::OpcenterMES

### Description
The manufacturing execution system at the Austin plant, taken as a whole.  Everything inside its boundary is administered by the site automation team and validated as one computerised system.  It directs and records each production step, so its integrity is the integrity of the batch record at source.  Inventory identifier AUS-SYS-022; it implements the Manufacturing Execution component of the supply chain.

### Solution Component Type
Software Service

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinOpcenterMES

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::OpcenterMES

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
MES Shop-Floor Terminals

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::ShopFloorTerminals

### Description
The shared touch-screen terminals on the Austin production lines where operators call up work instructions, record in-process checks and sign each step.  They stand in an open area and are used by a whole shift.  This is the point at which a person's identity enters the batch record.

### Solution Component Type
User Interface

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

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
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::OpcenterMES

### Component Child
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::ShopFloorTerminals

### Label
Operator entry point

### Description
Where people authenticate and sign: the trust boundary between the shop floor and the system.

___

---
___

## Create Solution Component

### Display Name
Opcenter Execution Server

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::ExecutionServer

### Description
The application server that runs production orders, enforces the recipe and the sequence of steps, and coordinates every interface.  It runs on Windows Server 2022, last patched on 20 September 2024.  If it is unavailable no production step can be authorised or recorded.

### Solution Component Type
Software Service

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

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
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::OpcenterMES

### Component Child
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::ExecutionServer

### Label
Core application

### Description
Holds the business logic, and is the single point of failure for production at the site.

___

---
___

## Create Solution Component

### Display Name
MES Electronic Signature Service

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::SignatureService

### Description
The function that binds an operator's identity to a completed step as a 21 CFR Part 11 electronic signature.  It relies on the session established at the terminal, so a signature is only as trustworthy as the login behind it.

### Solution Component Type
Software Service

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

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
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::OpcenterMES

### Component Child
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::SignatureService

### Label
Signature control

### Description
Turns an authenticated session into an attributable entry in the batch record.

___

---
___

## Create Solution Component

### Display Name
MES Production Database

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::ProductionDatabase

### Description
Holds the production orders received from SAP, the master recipes and bills of materials, the shop-floor genealogy and the in-process records of each batch.  Anyone who can write to it directly can change what is made, or what is recorded, without passing through the application's controls.

### Solution Component Type
Data Storage

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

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
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::OpcenterMES

### Component Child
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::ProductionDatabase

### Label
Record store

### Description
The data whose integrity the system exists to protect.

___

---
___

## Create Solution Component

### Display Name
MES Audit Trail

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::AuditTrailStore

### Description
The system's own 21 CFR Part 11 audit trail of operator actions, batch record edits and signature events.  It is the evidence of who did what and when - and it is held on the same server, under the same administrators, as the records it describes.

### Solution Component Type
Data Storage

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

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
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::OpcenterMES

### Component Child
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::AuditTrailStore

### Label
Evidence store

### Description
The record that makes every other record attributable.

___

---
___

## Create Solution Component

### Display Name
MES Directory Authentication Adapter

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::DirectoryAdapter

### Description
Checks a user's credentials and group memberships against Active Directory over LDAPS at every login, and maps directory groups to MES roles.  The MES holds no passwords of its own, so its authentication is exactly as strong, and as available, as the directory.

### Solution Component Type
Software Service

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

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
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::OpcenterMES

### Component Child
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::DirectoryAdapter

### Label
Authentication

### Description
Decides who a user is and which MES role they hold.

___

---
___

## Create Solution Component

### Display Name
MES SAP Order Interface

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::OrderInterface

### Description
The hourly RFC/HTTPS exchange with SAP S/4HANA.  Production orders arrive; yield and material consumption are confirmed back.  Whatever arrives here becomes the instruction that the line executes.

### Solution Component Type
Automated Action

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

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
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::OpcenterMES

### Component Child
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::OrderInterface

### Label
Inbound interface

### Description
The route by which approved orders - or altered ones - enter the system.

___

---
___

## Create Solution Component

### Display Name
MES Batch Record API Client

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::BatchRecordClient

### Description
Sends batch record events, in-process checks and operator actions to Veeva Vault EBR over REST/HTTPS in real time and receives review and e-signature status in return.  It also posts batch completion summaries and in-process deviations to Veeva Vault QMS.  It holds the credentials that the MES uses to call both cloud services.

### Solution Component Type
Software Service

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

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
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::OpcenterMES

### Component Child
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::BatchRecordClient

### Label
Outbound interface

### Description
Carries the batch record out of the plant to the systems where it is reviewed.

___

---
___

## Create Solution Component

### Display Name
MES Telemetry Collector

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::TelemetryCollector

### Description
Receives equipment status, alarms and setpoint values from FactoryTalk SCADA over OPC-UA, and cleanroom conditions from Honeywell Building Manager over BACnet/MQTT, and attaches them to the production order in progress.

### Solution Component Type
Long Running Daemon

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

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
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::OpcenterMES

### Component Child
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::TelemetryCollector

### Label
Inbound interface

### Description
The route by which process and environmental data - genuine or not - enter the batch record.

___

---
___

## Create Solution Component

### Display Name
MES Audit Log Forwarder

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::AuditForwarder

### Description
Forwards the audit trail to the Splunk SIEM as syslog over UDP.  UDP gives no guarantee of delivery and does not authenticate the sender, so the independent copy can be incomplete, or contain forged events, without either end knowing.

### Solution Component Type
Long Running Daemon

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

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
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::OpcenterMES

### Component Child
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::AuditForwarder

### Label
Outbound interface

### Description
Produces the independent copy of the audit trail, and is the weakest link in it.

___

---
___

## Create Solution Component

### Display Name
MES Production Event Publisher

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::EventPublisher

### Description
Publishes production events, cycle times, equipment states and throughput to Apache Kafka for the Austin data lake.  The events describe how product is made, and they leave the validated boundary.

### Solution Component Type
Data Distribution

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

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
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::OpcenterMES

### Component Child
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::EventPublisher

### Label
Outbound interface

### Description
Carries production data to an audience much wider than the users of the MES.

___

---
### 3.3 Outside the system boundary

The neighbouring systems, security services, networks and suppliers that the system depends on or is exposed to.  Each is a member of the blueprint, and the membership says what part it plays in the model.

___

## Create Solution Component

### Display Name
SAP S/4HANA (source of production orders for the MES)

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::SAP

### Description
The enterprise resource planning system (AUS-SYS-009) in which production orders are planned and released.  The MES trusts what it sends.  It sits on the corporate network, so the interface to it is also a path from there into the plant.

### Solution Component Type
Software Service

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinOpcenterMES

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::SAP

### Membership Type
Neighbouring system

### Membership Rationale
Sends the production orders and receives the confirmations.  The source of the instructions the line follows.

### Membership Status
VALIDATED

___

---
___

## Create Solution Component

### Display Name
FactoryTalk SCADA (telemetry source for the MES)

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::SCADA

### Description
The supervisory control system (AUS-SYS-023) that reports equipment status, alarms and setpoints.  It has its own threat model; here it matters only as a source that the MES does not strongly authenticate.

### Solution Component Type
Software Service

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinOpcenterMES

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::SCADA

### Membership Type
Neighbouring system

### Membership Rationale
Supplies the process data that the MES attaches to each batch.

### Membership Status
VALIDATED

___

---
___

## Create Solution Component

### Display Name
Honeywell Building Manager (cleanroom conditions for the MES)

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::BMS

### Description
The building management system (AUS-SYS-028) that monitors cleanroom temperature, humidity, differential pressure and particle counts.  Its readings are evidence that a batch was made in controlled conditions.

### Solution Component Type
Software Service

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinOpcenterMES

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::BMS

### Membership Type
Neighbouring system

### Membership Rationale
Supplies the environmental conditions recorded against each batch.

### Membership Status
VALIDATED

___

---
___

## Create Solution Component

### Display Name
Veeva Vault EBR (batch record destination for the MES)

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::EBR

### Description
The cloud electronic batch record service (AUS-SYS-026) where the batch record is reviewed and signed.  It is operated by a supplier and is reached over the internet.

### Solution Component Type
Third Party Process

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinOpcenterMES

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::EBR

### Membership Type
Neighbouring system

### Membership Rationale
Receives the batch record events and returns the review and signature status that the MES acts on.

### Membership Status
VALIDATED

___

---
___

## Create Solution Component

### Display Name
Veeva Vault QMS (deviation destination for the MES)

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::QMS

### Description
The cloud quality management system (AUS-SYS-025) that manages deviations and batch disposition.  A deviation that does not arrive here is never investigated.

### Solution Component Type
Third Party Process

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinOpcenterMES

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::QMS

### Membership Type
Neighbouring system

### Membership Rationale
Receives batch completion summaries and the in-process deviations raised by the MES.

### Membership Status
VALIDATED

___

---
___

## Create Solution Component

### Display Name
Active Directory (identity provider for the MES)

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::AD

### Description
Microsoft Active Directory (AUS-SYS-031), the directory against which every MES login is checked.  Control of an account or a group here is control of a role in the MES.

### Solution Component Type
Software Service

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinOpcenterMES

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::AD

### Membership Type
Identity provider

### Membership Rationale
Authenticates every MES user and supplies the group memberships that become MES roles.

### Membership Status
VALIDATED

___

---
___

## Create Solution Component

### Display Name
Splunk SIEM (audit destination for the MES)

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::SIEM

### Description
Splunk Enterprise SIEM (AUS-SYS-038), where the security team keeps the independent copy of the MES audit trail for monitoring and as compliance evidence.  It accepts whatever arrives on the syslog port.

### Solution Component Type
Software Service

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinOpcenterMES

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::SIEM

### Membership Type
Security monitoring

### Membership Rationale
Holds the copy of the audit trail that the MES administrators cannot alter.

### Membership Status
VALIDATED

___

---
___

## Create Solution Component

### Display Name
Apache Kafka (event destination for the MES)

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::Kafka

### Description
The Apache Kafka cluster (AUS-SYS-007) that carries production events to the Austin data lake, where analysts and data scientists can read them.

### Solution Component Type
Data Distribution

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinOpcenterMES

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::Kafka

### Membership Type
Neighbouring system

### Membership Rationale
Takes production events outside the validated boundary.

### Membership Status
VALIDATED

___

---
___

## Create Solution Component

### Display Name
Austin Corporate Network (as a route to the MES)

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::CorporateNetwork

### Description
The office network at Austin: staff workstations, email and the corporate systems.  It is where malware is most likely to arrive, and the MES exchanges data with systems on it every hour.

### Solution Component Type
Data Distribution

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinOpcenterMES

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::CorporateNetwork

### Membership Type
Network zone

### Membership Rationale
The place an external attacker reaches first, and the origin of the ransomware threat.

### Membership Status
VALIDATED

___

---
___

## Create Solution Component

### Display Name
Plant Network Firewall (in front of the MES)

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::PlantFirewall

### Description
The Palo Alto Networks firewall (AUS-SYS-037) at the boundary between the corporate network and the plant network.  Segmentation here is what limits the paths from corporate systems to the MES server.  The inventory does not record the rules that apply to the MES.

### Solution Component Type
Software Service

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinOpcenterMES

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::PlantFirewall

### Membership Type
Network gateway

### Membership Rationale
The control point between the network where attackers arrive and the network where the MES runs.

### Membership Status
VALIDATED

___

---
___

## Create Solution Component

### Display Name
Veeam Backup Service (for the MES)

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::BackupService

### Description
Veeam Backup & Replication (AUS-SYS-036).  A backup that ransomware cannot reach is the difference between an outage of hours and one of weeks.  The inventory records no interface between it and the MES, so how the MES is backed up, and whether those backups can be reached from the server, is to be confirmed.

### Solution Component Type
Software Service

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinOpcenterMES

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::BackupService

### Membership Type
Recovery service

### Membership Rationale
The means of restoring the MES after a destructive attack.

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
Austin Line Operator

### Qualified Name
CocoPharma::SolutionRole::ThreatModel::AustinOpcenterMES::LineOperator

### Description
A trained operator on an Austin production line who executes and signs the steps of a batch at a shared terminal.  Has an individual Active Directory account, physical access to the line and no administrative rights.  Works under shift pressure alongside colleagues who use the same terminal.

### Category
Legitimate Actor

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinOpcenterMES

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinOpcenterMES::LineOperator

### Membership Type
Legitimate actor

### Membership Rationale
The person whose identity the batch record must capture correctly at every step.

### Membership Status
VALIDATED

___

---
___

## Create Solution Role

### Display Name
Austin Production Shift Supervisor

### Qualified Name
CocoPharma::SolutionRole::ThreatModel::AustinOpcenterMES::ShiftSupervisor

### Description
Leads a shift on the line, verifies critical steps as the second signer and resolves exceptions.  Has wider rights than an operator, including the right to correct or override a step with a reason.

### Category
Legitimate Actor

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinOpcenterMES

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinOpcenterMES::ShiftSupervisor

### Membership Type
Legitimate actor

### Membership Rationale
Holds the override rights that could be misused to sign on an operator's behalf.

### Membership Status
VALIDATED

___

---
___

## Create Solution Role

### Display Name
Austin MES Administrator

### Qualified Name
CocoPharma::SolutionRole::ThreatModel::AustinOpcenterMES::MESAdministrator

### Description
A member of the site automation team who configures the MES, maintains master recipes under change control and manages its interfaces.  Holds privileged application and Windows accounts and can reach the production database directly.

### Category
Legitimate Actor

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinOpcenterMES

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinOpcenterMES::MESAdministrator

### Membership Type
Legitimate actor

### Membership Rationale
Holds the privileged access that every tampering and repudiation threat has to be measured against.

### Membership Status
VALIDATED

___

---
___

## Create Solution Role

### Display Name
Austin Production Planner

### Qualified Name
CocoPharma::SolutionRole::ThreatModel::AustinOpcenterMES::ProductionPlanner

### Description
Plans and releases production orders in SAP S/4HANA.  Never logs in to the MES, but what they release becomes the instruction that the line follows.

### Category
Legitimate Actor

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinOpcenterMES

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinOpcenterMES::ProductionPlanner

### Membership Type
Legitimate actor

### Membership Rationale
The legitimate origin of every production order.

### Membership Status
VALIDATED

___

---
### 4.2 Threats

___

## Create Solution Role

### Display Name
Operator Using a Colleague's Login

### Qualified Name
CocoPharma::SolutionRole::ThreatModel::AustinOpcenterMES::BorrowedLoginOperator

### Description
An operator who executes or signs a step under a session that a colleague left open, or with a shared password, to save time or to cover for somebody who is not qualified for the step.  Rarely malicious, but the batch record then names the wrong person.  Starts at a shop-floor terminal with physical access and knowledge of the routine.

### Category
Threat Actor

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinOpcenterMES

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinOpcenterMES::BorrowedLoginOperator

### Membership Type
Threat actor

### Membership Rationale
The spoofing threat: an insider whose shortcut breaks the attribution of the batch record.

### Membership Status
VALIDATED

___

---
___

## Create Solution Role

### Display Name
Insider Altering an Order or Recipe

### Qualified Name
CocoPharma::SolutionRole::ThreatModel::AustinOpcenterMES::RecipeInsider

### Description
A person with legitimate access to the integration or to the production database - a process engineer, an administrator or a contractor - who changes a quantity, a parameter or a recipe after approval, to hit a yield target or to hide a mistake.  Knows the process and knows where the checks are.

### Category
Threat Actor

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinOpcenterMES

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinOpcenterMES::RecipeInsider

### Membership Type
Threat actor

### Membership Rationale
The tampering threat: someone who can change what is made while the record continues to look normal.

### Membership Status
VALIDATED

___

---
___

## Create Solution Role

### Display Name
Ransomware Crew Entering from the Corporate Network

### Qualified Name
CocoPharma::SolutionRole::ThreatModel::AustinOpcenterMES::RansomwareCrew

### Description
A criminal group that gains a foothold on an office workstation by phishing, moves across the corporate network with stolen credentials, encrypts every server it can reach and demands payment.  Has no interest in the batch record - only in stopping production, because that is what gets paid.

### Category
Threat Actor

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinOpcenterMES

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinOpcenterMES::RansomwareCrew

### Membership Type
Threat actor

### Membership Rationale
The denial of service threat, and the most damaging one found.

### Membership Status
VALIDATED

___

---
___

## Create Solution Role

### Display Name
Intruder on the Austin Plant Network

### Qualified Name
CocoPharma::SolutionRole::ThreatModel::AustinOpcenterMES::PlantNetworkIntruder

### Description
Someone with a device on the Austin plant network - a compromised engineering laptop, an unmanaged device or a vendor connection - who can send traffic to the MES and to the SIEM.  Can forge or suppress any traffic that is not authenticated, such as syslog over UDP.

### Category
Threat Actor

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinOpcenterMES

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinOpcenterMES::PlantNetworkIntruder

### Membership Type
Threat actor

### Membership Rationale
The source of forged audit events and false telemetry.

### Membership Status
VALIDATED

___

---
## Part 5: The data flows and their threats

One wire for each STRIDE threat that applies to a data flow.  The label is the kind of threat and the description is how it would happen here.

| From | To | Threat | How |
|---|---|---|---|
| SAP S/4HANA (source of production orders for the MES) | MES SAP Order Interface | Tampering | A production order, bill of materials or quantity is altered between release in SAP and receipt by the MES, so the line makes something other than what was approved. |
| SAP S/4HANA (source of production orders for the MES) | MES SAP Order Interface | Spoofing | A system other than SAP presents itself to the order interface and injects an order that planning never released. |
| MES SAP Order Interface | MES Production Database | Tampering | An order or a recipe parameter is changed after it has been received and before it is executed, by somebody with access to the interface queue or to the database. |
| MES SAP Order Interface | SAP S/4HANA (source of production orders for the MES) | Repudiation | Yield and consumption confirmations cannot be shown to have come from the MES unaltered, so a discrepancy in inventory or cost can be disputed. |
| MES Shop-Floor Terminals | Opcenter Execution Server | Spoofing | A step is executed under a session that belongs to somebody else, because a login was shared or a terminal was left unlocked. |
| MES Shop-Floor Terminals | Opcenter Execution Server | Repudiation | An operator denies having performed a step, and the shared terminal makes the denial plausible. |
| Opcenter Execution Server | MES Electronic Signature Service | Spoofing | A signature is applied in the name of the session owner without checking, at the moment of signing, that the person present is that owner. |
| MES Electronic Signature Service | MES Audit Trail | Repudiation | A signature event is recorded only on a server that an administrator controls, so it cannot be proved independently. |
| MES Directory Authentication Adapter | Active Directory (identity provider for the MES) | Spoofing | Credentials captured at a terminal are replayed, or a group membership is changed in the directory, giving somebody an MES role they should not hold. |
| MES Directory Authentication Adapter | Active Directory (identity provider for the MES) | Denial of Service | Active Directory cannot be reached, so nobody can log in to the MES and the line stops although the MES itself is healthy. |
| Opcenter Execution Server | MES Production Database | Tampering | Records or recipes are changed directly in the database with a privileged account, bypassing the application's checks and its audit trail. |
| Opcenter Execution Server | MES Production Database | Elevation of Privilege | A flaw in the application, or a stolen service credential, gives a user of the application the full rights of the database. |
| FactoryTalk SCADA (telemetry source for the MES) | MES Telemetry Collector | Spoofing | A device on the plant network impersonates the control system and reports false equipment status or process values, which the MES attaches to the batch. |
| Honeywell Building Manager (cleanroom conditions for the MES) | MES Telemetry Collector | Tampering | Cleanroom temperature, humidity, pressure or particle counts are altered or replayed in transit, so a batch made in poor conditions appears to have been made in good ones. |
| MES Batch Record API Client | Veeva Vault EBR (batch record destination for the MES) | Tampering | Batch record events or in-process checks are changed or dropped between the MES and the electronic batch record, so the record that is reviewed is not the record of what was made. |
| MES Batch Record API Client | Veeva Vault EBR (batch record destination for the MES) | Information Disclosure | The credential that the MES uses to call the cloud service is exposed, giving its holder access to batch records from outside the plant. |
| Veeva Vault EBR (batch record destination for the MES) | MES Batch Record API Client | Spoofing | A false review or signature status is returned to the MES, so the line proceeds as though a step had been reviewed. |
| MES Batch Record API Client | Veeva Vault QMS (deviation destination for the MES) | Tampering | A flagged in-process deviation is removed from the batch completion summary before it reaches the quality management system, so it is never investigated. |
| MES Audit Trail | MES Audit Log Forwarder | Repudiation | Audit events are filtered, or the forwarder is stopped, by somebody with administrative rights on the server before the events leave it. |
| MES Audit Log Forwarder | Splunk SIEM (audit destination for the MES) | Repudiation | Events sent over UDP are lost without trace, so the independent copy of the audit trail has gaps that cannot be told apart from inactivity. |
| MES Audit Log Forwarder | Splunk SIEM (audit destination for the MES) | Spoofing | Forged events are sent to the SIEM in the name of the MES, since the sender is not authenticated, to mislead an investigation or to bury a real event. |
| MES Audit Log Forwarder | Splunk SIEM (audit destination for the MES) | Information Disclosure | The audit trail crosses the network in clear text, showing anyone who can observe the traffic who is working on which batch. |
| Austin Corporate Network (as a route to the MES) | Plant Network Firewall (in front of the MES) | Denial of Service | Malware spreading on the corporate network reaches the boundary of the plant network and tries every path that the firewall allows. |
| Plant Network Firewall (in front of the MES) | Opcenter Execution Server | Denial of Service | Ransomware passes through a permitted path, encrypts the MES server and stops the Austin lines. |
| Plant Network Firewall (in front of the MES) | Opcenter Execution Server | Elevation of Privilege | A corporate credential that is also valid on the MES server lets an intruder arrive with administrative rights. |
| Opcenter Execution Server | Veeam Backup Service (for the MES) | Denial of Service | Backups that can be reached from the MES server are encrypted or deleted along with it, so the system cannot be restored within its recovery objective. |
| MES Production Event Publisher | Apache Kafka (event destination for the MES) | Information Disclosure | Production events that reveal volumes, cycle times and process behaviour are published to a platform with a much wider audience than the MES. |

___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::SAP

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::OrderInterface

### Label
Tampering

### Description
A production order, bill of materials or quantity is altered between release in SAP and receipt by the MES, so the line makes something other than what was approved.

### Protocol
RFC/HTTPS

### Data Exchanged
Production orders, material consumption, goods movements and yield confirmations

### Frequency
hourly

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::SAP

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::OrderInterface

### Label
Spoofing

### Description
A system other than SAP presents itself to the order interface and injects an order that planning never released.

### Protocol
RFC/HTTPS

### Data Exchanged
Production orders

### Frequency
hourly

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::OrderInterface

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::ProductionDatabase

### Label
Tampering

### Description
An order or a recipe parameter is changed after it has been received and before it is executed, by somebody with access to the interface queue or to the database.

### Data Exchanged
Production orders, bills of materials and recipe parameters

### Frequency
hourly

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::OrderInterface

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::SAP

### Label
Repudiation

### Description
Yield and consumption confirmations cannot be shown to have come from the MES unaltered, so a discrepancy in inventory or cost can be disputed.

### Protocol
RFC/HTTPS

### Data Exchanged
Yield confirmations and material consumption

### Frequency
hourly

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::ShopFloorTerminals

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::ExecutionServer

### Label
Spoofing

### Description
A step is executed under a session that belongs to somebody else, because a login was shared or a terminal was left unlocked.

### Data Exchanged
Operator logins, work instruction steps and in-process checks

### Frequency
real-time

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::ShopFloorTerminals

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::ExecutionServer

### Label
Repudiation

### Description
An operator denies having performed a step, and the shared terminal makes the denial plausible.

### Data Exchanged
Operator logins, work instruction steps and in-process checks

### Frequency
real-time

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::ExecutionServer

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::SignatureService

### Label
Spoofing

### Description
A signature is applied in the name of the session owner without checking, at the moment of signing, that the person present is that owner.

### Data Exchanged
Signature requests for completed steps

### Frequency
real-time

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::SignatureService

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::AuditTrailStore

### Label
Repudiation

### Description
A signature event is recorded only on a server that an administrator controls, so it cannot be proved independently.

### Data Exchanged
Electronic signature events

### Frequency
real-time

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::DirectoryAdapter

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::AD

### Label
Spoofing

### Description
Credentials captured at a terminal are replayed, or a group membership is changed in the directory, giving somebody an MES role they should not hold.

### Protocol
LDAP/S

### Data Exchanged
User credentials and group memberships for MES role authorisation

### Frequency
real-time

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::DirectoryAdapter

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::AD

### Label
Denial of Service

### Description
Active Directory cannot be reached, so nobody can log in to the MES and the line stops although the MES itself is healthy.

### Protocol
LDAP/S

### Data Exchanged
User credentials and group memberships for MES role authorisation

### Frequency
real-time

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::ExecutionServer

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::ProductionDatabase

### Label
Tampering

### Description
Records or recipes are changed directly in the database with a privileged account, bypassing the application's checks and its audit trail.

### Data Exchanged
Batch records, recipes and genealogy

### Frequency
real-time

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::ExecutionServer

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::ProductionDatabase

### Label
Elevation of Privilege

### Description
A flaw in the application, or a stolen service credential, gives a user of the application the full rights of the database.

### Data Exchanged
Batch records, recipes and genealogy

### Frequency
real-time

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::SCADA

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::TelemetryCollector

### Label
Spoofing

### Description
A device on the plant network impersonates the control system and reports false equipment status or process values, which the MES attaches to the batch.

### Protocol
OPC-UA

### Data Exchanged
Equipment status, line speeds, alarms and setpoint values

### Frequency
real-time

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::BMS

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::TelemetryCollector

### Label
Tampering

### Description
Cleanroom temperature, humidity, pressure or particle counts are altered or replayed in transit, so a batch made in poor conditions appears to have been made in good ones.

### Protocol
BACnet/MQTT

### Data Exchanged
Cleanroom temperature, humidity, differential pressure and particle counts

### Frequency
real-time

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::BatchRecordClient

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::EBR

### Label
Tampering

### Description
Batch record events or in-process checks are changed or dropped between the MES and the electronic batch record, so the record that is reviewed is not the record of what was made.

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
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::BatchRecordClient

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::EBR

### Label
Information Disclosure

### Description
The credential that the MES uses to call the cloud service is exposed, giving its holder access to batch records from outside the plant.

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
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::EBR

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::BatchRecordClient

### Label
Spoofing

### Description
A false review or signature status is returned to the MES, so the line proceeds as though a step had been reviewed.

### Protocol
REST/HTTPS

### Data Exchanged
Review and e-signature status

### Frequency
real-time

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::BatchRecordClient

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::QMS

### Label
Tampering

### Description
A flagged in-process deviation is removed from the batch completion summary before it reaches the quality management system, so it is never investigated.

### Protocol
REST/HTTPS

### Data Exchanged
Completed batch record summary and in-process deviations

### Frequency
on batch completion

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::AuditTrailStore

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::AuditForwarder

### Label
Repudiation

### Description
Audit events are filtered, or the forwarder is stopped, by somebody with administrative rights on the server before the events leave it.

### Data Exchanged
Operator actions, batch record edits and e-signature events

### Frequency
real-time

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::AuditForwarder

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::SIEM

### Label
Repudiation

### Description
Events sent over UDP are lost without trace, so the independent copy of the audit trail has gaps that cannot be told apart from inactivity.

### Protocol
Syslog/UDP

### Data Exchanged
MES audit trail - operator actions, batch record edits and e-signature events

### Frequency
real-time

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::AuditForwarder

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::SIEM

### Label
Spoofing

### Description
Forged events are sent to the SIEM in the name of the MES, since the sender is not authenticated, to mislead an investigation or to bury a real event.

### Protocol
Syslog/UDP

### Data Exchanged
MES audit trail - operator actions, batch record edits and e-signature events

### Frequency
real-time

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::AuditForwarder

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::SIEM

### Label
Information Disclosure

### Description
The audit trail crosses the network in clear text, showing anyone who can observe the traffic who is working on which batch.

### Protocol
Syslog/UDP

### Data Exchanged
MES audit trail - operator actions, batch record edits and e-signature events

### Frequency
real-time

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::CorporateNetwork

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::PlantFirewall

### Label
Denial of Service

### Description
Malware spreading on the corporate network reaches the boundary of the plant network and tries every path that the firewall allows.

### Data Exchanged
Any traffic permitted from corporate systems to the plant

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::PlantFirewall

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::ExecutionServer

### Label
Denial of Service

### Description
Ransomware passes through a permitted path, encrypts the MES server and stops the Austin lines.

### Data Exchanged
Any traffic permitted from corporate systems to the MES server

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::PlantFirewall

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::ExecutionServer

### Label
Elevation of Privilege

### Description
A corporate credential that is also valid on the MES server lets an intruder arrive with administrative rights.

### Data Exchanged
Remote administration sessions

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::ExecutionServer

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::BackupService

### Label
Denial of Service

### Description
Backups that can be reached from the MES server are encrypted or deleted along with it, so the system cannot be restored within its recovery objective.

### Data Exchanged
Server and database backups

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::EventPublisher

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::Kafka

### Label
Information Disclosure

### Description
Production events that reveal volumes, cycle times and process behaviour are published to a platform with a much wider audience than the MES.

### Protocol
Kafka Producer API

### Data Exchanged
Production events, cycle times, equipment states and shift throughput metrics

### Frequency
real-time

___

---
## Part 6: The actors and the components they touch

Each link says what the actor does with the component and why that matters for security.

___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::ShopFloorTerminals

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinOpcenterMES::LineOperator

### Label
Executes batch steps

### Description
Authenticates with an individual account at a shared terminal.  What matters for security is that the session is theirs alone for as long as it is open, and that it closes when they walk away.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::SignatureService

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinOpcenterMES::LineOperator

### Label
Signs completed steps

### Description
Their signature is the attribution of the step.  It must be impossible to apply without the operator being present and identified at the moment of signing.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::ShopFloorTerminals

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinOpcenterMES::ShiftSupervisor

### Label
Verifies and overrides steps

### Description
Acts as second signer for critical steps and can correct a step with a reason.  The override right must not be usable to sign on an operator's behalf.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::ExecutionServer

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinOpcenterMES::MESAdministrator

### Label
Administers the application

### Description
Has privileged access to configuration, recipes and interfaces.  Every change should trace to an approved change record, and be visible to somebody outside the automation team.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::ProductionDatabase

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinOpcenterMES::MESAdministrator

### Label
Has direct database access

### Description
Can change records outside the application and therefore outside its audit trail.  This access needs monitoring that does not depend on the server the administrator controls.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::AuditForwarder

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinOpcenterMES::MESAdministrator

### Label
Controls audit forwarding

### Description
Can stop or filter the forwarding of the evidence of their own actions, which is why a gap in the forwarded trail has to be detected at the receiving end.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::SAP

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinOpcenterMES::ProductionPlanner

### Label
Releases production orders

### Description
The legitimate origin of every order.  The MES has no way to check that an order it receives is the one the planner released, other than trusting the interface.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::ShopFloorTerminals

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinOpcenterMES::BorrowedLoginOperator

### Label
Uses an open session

### Description
Carries on under a session that a colleague left logged in, or logs in with a password that the shift shares.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::SignatureService

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinOpcenterMES::BorrowedLoginOperator

### Label
Signs as somebody else

### Description
Signs a step in the name of the session owner.  The batch record then attributes the step to a person who did not perform it.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::OrderInterface

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinOpcenterMES::RecipeInsider

### Label
Alters an order in transit

### Description
Changes a quantity or a parameter in the interface between SAP and the MES, where no reconciliation would show the difference.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::ProductionDatabase

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinOpcenterMES::RecipeInsider

### Label
Edits a recipe or record directly

### Description
Uses database access to change a recipe or an in-process record without passing through change control or the application's audit trail.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::CorporateNetwork

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinOpcenterMES::RansomwareCrew

### Label
Gains a foothold by phishing

### Description
Compromises an office workstation and harvests credentials, then looks for servers that those credentials or open paths will reach.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::ExecutionServer

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinOpcenterMES::RansomwareCrew

### Label
Encrypts the server

### Description
Reaches the MES server through a permitted path from the corporate network and encrypts it, halting production.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::BackupService

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinOpcenterMES::RansomwareCrew

### Label
Destroys reachable backups

### Description
Deletes or encrypts any backup that can be reached with the credentials found on the server, to make paying the only way to recover.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::SIEM

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinOpcenterMES::PlantNetworkIntruder

### Label
Injects forged audit events

### Description
Sends syslog messages that claim to come from the MES.  The SIEM has no means of telling them from the real ones.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::TelemetryCollector

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinOpcenterMES::PlantNetworkIntruder

### Label
Sends false telemetry

### Description
Impersonates a control or building system to feed false equipment or cleanroom data into the batch record.

___

---
## Part 7: The risks

Each risk is created, linked to the STRIDE threat that gives rise to it, and scoped to the component in this threat model that it threatens.  The likelihood and impact are in the description and the overall rating is the importance.

___

## Create Risk

### Display Name
Batch steps signed under a shared operator login

### Qualified Name
CocoPharma::Risk::ThreatModel::AustinOpcenterMES::SharedOperatorLogin

### Domain Identifier
Security

### Summary
A shared or borrowed login on a shop-floor terminal is used to execute and sign a production step, so the batch record names the wrong person.

### Description
A shared or borrowed login on a shop-floor terminal is used to execute and sign a production step, so the batch record names the wrong person.  **System:** Siemens Opcenter MES (Austin) (AUS-SYS-022).  **Likelihood:** Medium - shared terminals and shift pressure make it tempting.  **Impact:** High - a signature that cannot be trusted undermines the whole batch record.  **Overall rating:** High.

### Implications
- Every step in a batch record is attributable to one identified, qualified person
- Shared and generic accounts are not present on shop-floor terminals

### Importance
High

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
CocoPharma::Risk::ThreatModel::AustinOpcenterMES::SharedOperatorLogin

### Rationale
A step can be signed by somebody other than the person named.

___

---
___

## Link Element To Scope

### Target Element
CocoPharma::Risk::ThreatModel::AustinOpcenterMES::SharedOperatorLogin

### Scope Reference
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::ShopFloorTerminals

### Label
threatened-component

### Description
Operators sign production steps at shared terminals on the line.

___

---
___

## Create Risk

### Display Name
Production order or recipe altered between SAP and the shop floor

### Qualified Name
CocoPharma::Risk::ThreatModel::AustinOpcenterMES::ProductionOrderAltered

### Domain Identifier
Security

### Summary
A production order, bill of materials or recipe parameter is changed in transit or in the MES after approval, so a batch is made to something other than the approved process.

### Description
A production order, bill of materials or recipe parameter is changed in transit or in the MES after approval, so a batch is made to something other than the approved process.  **System:** Siemens Opcenter MES (Austin) (AUS-SYS-022).  **Likelihood:** Low - needs access to the interface or the MES database.  **Impact:** Critical - product made outside its specification may reach patients.  **Overall rating:** High.

### Implications
- Production orders and recipes executed on the line match what was approved
- Changes between approval and execution are detected

### Importance
High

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
CocoPharma::Risk::ThreatModel::AustinOpcenterMES::ProductionOrderAltered

### Rationale
Orders and recipes can be changed after approval without detection.

___

---
___

## Link Element To Scope

### Target Element
CocoPharma::Risk::ThreatModel::AustinOpcenterMES::ProductionOrderAltered

### Scope Reference
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::OrderInterface

### Label
threatened-component

### Description
The interface receives production orders hourly from SAP, and what it delivers is what the line executes.

___

---
___

## Create Risk

### Display Name
MES audit trail lost or forged on its way to the SIEM

### Qualified Name
CocoPharma::Risk::ThreatModel::AustinOpcenterMES::AuditTrailLostInTransit

### Domain Identifier
Security

### Summary
Audit events sent as syslog over UDP are dropped, or forged events are injected, so an operator or administrator can plausibly deny an action and an investigation cannot rely on the record.

### Description
Audit events sent as syslog over UDP are dropped, or forged events are injected, so an operator or administrator can plausibly deny an action and an investigation cannot rely on the record.  **System:** Siemens Opcenter MES (Austin) (AUS-SYS-022).  **Likelihood:** High - UDP gives no delivery guarantee and no authentication.  **Impact:** Medium - the MES keeps its own trail, but the independent copy is what makes it credible.  **Overall rating:** High.

### Implications
- The independent copy of the audit trail is complete and its origin is authenticated
- A gap in the audit trail is detected within a day

### Importance
High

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
CocoPharma::Risk::ThreatModel::AustinOpcenterMES::AuditTrailLostInTransit

### Rationale
The independent record of who did what can be incomplete or forged.

___

---
___

## Link Element To Scope

### Target Element
CocoPharma::Risk::ThreatModel::AustinOpcenterMES::AuditTrailLostInTransit

### Scope Reference
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::AuditForwarder

### Label
threatened-component

### Description
The forwarder sends operator actions, batch record edits and e-signature events to the SIEM over UDP.

___

---
___

## Create Risk

### Display Name
Ransomware on the MES server halts the Austin lines

### Qualified Name
CocoPharma::Risk::ThreatModel::AustinOpcenterMES::RansomwareHaltsMES

### Domain Identifier
Security

### Summary
Ransomware reaches the MES server from the corporate network and encrypts it.  Without the MES no production step can be authorised or recorded, so the lines stop.

### Description
Ransomware reaches the MES server from the corporate network and encrypts it.  Without the MES no production step can be authorised or recorded, so the lines stop.  **System:** Siemens Opcenter MES (Austin) (AUS-SYS-022).  **Likelihood:** Medium - the MES talks to corporate systems hourly.  **Impact:** Critical - production stops and batches in progress may be lost.  **Overall rating:** Critical.

### Implications
- The MES can be restored within its recovery objective from a backup that ransomware cannot reach
- Malware on the corporate network cannot reach the MES

### Importance
Critical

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
CocoPharma::Risk::ThreatModel::AustinOpcenterMES::RansomwareHaltsMES

### Rationale
It is a single point of failure for production at the site.

___

---
___

## Link Element To Scope

### Target Element
CocoPharma::Risk::ThreatModel::AustinOpcenterMES::RansomwareHaltsMES

### Scope Reference
CocoPharma::SolutionComponent::ThreatModel::AustinOpcenterMES::ExecutionServer

### Label
threatened-component

### Description
The execution server is a Windows server that exchanges data with corporate systems every hour.

___

---
## Part 8: The mitigations

Each risk is linked to the governance controls that treat it.  The new controls are defined in [batch-manufacturing-threat-model.md](batch-manufacturing-threat-model.md); the Annex A controls are in the [statement of applicability](../statement-of-applicability.md).

___

## Link Governance Mechanism

### Policy
CocoPharma::Risk::ThreatModel::AustinOpcenterMES::SharedOperatorLogin

### Mechanism
CocoPharma::GovernanceControl::IndividualShopFloorIdentity

### Rationale
Removes the shared logins and ties each signature to a badge and a personal PIN.

___

---
___

## Link Governance Mechanism

### Policy
CocoPharma::Risk::ThreatModel::AustinOpcenterMES::SharedOperatorLogin

### Mechanism
CocoPharma::GovernanceControl::ISO27001-A-5-15-AccessControl

### Rationale
The access control policy requires individual accountability.

___

---
___

## Link Governance Mechanism

### Policy
CocoPharma::Risk::ThreatModel::AustinOpcenterMES::ProductionOrderAltered

### Mechanism
CocoPharma::GovernanceControl::InterfaceMessageIntegrity

### Rationale
Authenticates the interface and detects a message changed in transit.

___

---
___

## Link Governance Mechanism

### Policy
CocoPharma::Risk::ThreatModel::AustinOpcenterMES::ProductionOrderAltered

### Mechanism
CocoPharma::GovernanceControl::ProcessControlChangeAuthorisation

### Rationale
Requires recipe changes to be approved and independently verified.

___

---
___

## Link Governance Mechanism

### Policy
CocoPharma::Risk::ThreatModel::AustinOpcenterMES::AuditTrailLostInTransit

### Mechanism
CocoPharma::GovernanceControl::ReliableAuditForwarding

### Rationale
Replaces UDP with an authenticated, sequenced transport and checks for gaps.

___

---
___

## Link Governance Mechanism

### Policy
CocoPharma::Risk::ThreatModel::AustinOpcenterMES::AuditTrailLostInTransit

### Mechanism
CocoPharma::GovernanceControl::ISO27001-A-8-16-MonitoringActivities

### Rationale
Monitoring depends on the audit trail being complete.

___

---
___

## Link Governance Mechanism

### Policy
CocoPharma::Risk::ThreatModel::AustinOpcenterMES::RansomwareHaltsMES

### Mechanism
CocoPharma::GovernanceControl::ISO27001-A-8-7-ProtectionAgainstMalware

### Rationale
Malware protection on the server.

___

---
___

## Link Governance Mechanism

### Policy
CocoPharma::Risk::ThreatModel::AustinOpcenterMES::RansomwareHaltsMES

### Mechanism
CocoPharma::GovernanceControl::ISO27001-A-8-13-InformationBackup

### Rationale
Offline backups allow the MES to be restored.

___

---
___

## Link Governance Mechanism

### Policy
CocoPharma::Risk::ThreatModel::AustinOpcenterMES::RansomwareHaltsMES

### Mechanism
CocoPharma::GovernanceControl::ISO27001-A-8-20-NetworksSecurity

### Rationale
Segmentation limits the paths from the corporate network.

___

---
## Part 9: The outcomes of the decision

The decision is linked to what it led to: the risks it identified and the controls it calls for or relies on.

### 9.1 Risks identified

___

## Link Decision Outcome

### Decision
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

### Outcome
CocoPharma::Risk::ThreatModel::AustinOpcenterMES::SharedOperatorLogin

### Label
identified-risk

### Description
A shared or borrowed login on a shop-floor terminal is used to execute and sign a production step, so the batch record names the wrong person.  (STRIDE - Spoofing.)

### Importance
High

### Disposition
To be treated

___

---
___

## Link Decision Outcome

### Decision
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

### Outcome
CocoPharma::Risk::ThreatModel::AustinOpcenterMES::ProductionOrderAltered

### Label
identified-risk

### Description
A production order, bill of materials or recipe parameter is changed in transit or in the MES after approval, so a batch is made to something other than the approved process.  (STRIDE - Tampering.)

### Importance
High

### Disposition
To be treated

___

---
___

## Link Decision Outcome

### Decision
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

### Outcome
CocoPharma::Risk::ThreatModel::AustinOpcenterMES::AuditTrailLostInTransit

### Label
identified-risk

### Description
Audit events sent as syslog over UDP are dropped, or forged events are injected, so an operator or administrator can plausibly deny an action and an investigation cannot rely on the record.  (STRIDE - Repudiation.)

### Importance
High

### Disposition
To be treated

___

---
___

## Link Decision Outcome

### Decision
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

### Outcome
CocoPharma::Risk::ThreatModel::AustinOpcenterMES::RansomwareHaltsMES

### Label
identified-risk

### Description
Ransomware reaches the MES server from the corporate network and encrypts it.  Without the MES no production step can be authorised or recorded, so the lines stop.  (STRIDE - Denial of service.)

### Importance
Critical

### Disposition
To be treated

___

---
### 9.2 Controls

___

## Link Decision Outcome

### Decision
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

### Outcome
CocoPharma::GovernanceControl::IndividualShopFloorIdentity

### Label
required-control

### Description
For the risk "Batch steps signed under a shared operator login": Removes the shared logins and ties each signature to a badge and a personal PIN.

### Importance
High

### Disposition
To be implemented

___

---
___

## Link Decision Outcome

### Decision
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

### Outcome
CocoPharma::GovernanceControl::ISO27001-A-5-15-AccessControl

### Label
relied-upon-control

### Description
For the risk "Batch steps signed under a shared operator login": The access control policy requires individual accountability.

### Importance
High

### Disposition
Relied upon, as assessed in the statement of applicability

___

---
___

## Link Decision Outcome

### Decision
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

### Outcome
CocoPharma::GovernanceControl::InterfaceMessageIntegrity

### Label
required-control

### Description
For the risk "Production order or recipe altered between SAP and the shop floor": Authenticates the interface and detects a message changed in transit.

### Importance
High

### Disposition
To be implemented

___

---
___

## Link Decision Outcome

### Decision
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

### Outcome
CocoPharma::GovernanceControl::ProcessControlChangeAuthorisation

### Label
required-control

### Description
For the risk "Production order or recipe altered between SAP and the shop floor": Requires recipe changes to be approved and independently verified.

### Importance
High

### Disposition
To be implemented

___

---
___

## Link Decision Outcome

### Decision
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

### Outcome
CocoPharma::GovernanceControl::ReliableAuditForwarding

### Label
required-control

### Description
For the risk "MES audit trail lost or forged on its way to the SIEM": Replaces UDP with an authenticated, sequenced transport and checks for gaps.

### Importance
High

### Disposition
To be implemented

___

---
___

## Link Decision Outcome

### Decision
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

### Outcome
CocoPharma::GovernanceControl::ISO27001-A-8-16-MonitoringActivities

### Label
relied-upon-control

### Description
For the risk "MES audit trail lost or forged on its way to the SIEM": Monitoring depends on the audit trail being complete.

### Importance
High

### Disposition
Relied upon, as assessed in the statement of applicability

___

---
___

## Link Decision Outcome

### Decision
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

### Outcome
CocoPharma::GovernanceControl::ISO27001-A-8-7-ProtectionAgainstMalware

### Label
relied-upon-control

### Description
For the risk "Ransomware on the MES server halts the Austin lines": Malware protection on the server.

### Importance
Critical

### Disposition
Relied upon, as assessed in the statement of applicability

___

---
___

## Link Decision Outcome

### Decision
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

### Outcome
CocoPharma::GovernanceControl::ISO27001-A-8-13-InformationBackup

### Label
relied-upon-control

### Description
For the risk "Ransomware on the MES server halts the Austin lines": Offline backups allow the MES to be restored.

### Importance
Critical

### Disposition
Relied upon, as assessed in the statement of applicability

___

---
___

## Link Decision Outcome

### Decision
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

### Outcome
CocoPharma::GovernanceControl::ISO27001-A-8-20-NetworksSecurity

### Label
relied-upon-control

### Description
For the risk "Ransomware on the MES server halts the Austin lines": Segmentation limits the paths from the corporate network.

### Importance
Critical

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
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

### Membership Type
Threat assessment decision

### Membership Rationale
The decision, and with it the threat model, for Siemens Opcenter MES (Austin), maintained by the Chief Information Security Officer.

### Membership Status
VALIDATED

___

---
