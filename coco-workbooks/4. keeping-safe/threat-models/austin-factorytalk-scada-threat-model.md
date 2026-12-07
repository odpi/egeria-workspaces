# Coco Pharmaceuticals - Threat Model for Rockwell FactoryTalk SCADA (Austin)

> **Author:** Simon Burr (Chief Information Security Officer)
> **Version:** 2.0
> **Status:** ACTIVE
> **Date:** 2026-11-25
> **Description:** STRIDE threat model for Rockwell FactoryTalk SCADA (Austin) (AUS-SYS-023): the decision that anchors it, its solution blueprint, the solution components and actors created for the analysis, the data flows marked with the threats that apply, the risks and the controls that treat them. Load as `simonburr`, after `batch-manufacturing-threat-model.md`.

---

## Overview

The supervisory control system at the Austin plant, which monitors and controls the bioreactors, filling lines and environmental systems and is the source of the process parameters in the batch record.  It is the one system in this supply chain where a successful attack changes the product itself, not just the record of it.

In the supply chain it implements Process Historian (`CocoPharma::SolutionComponent::ProcessHistorian`).

What the systems inventory says about it:

* Runs on Windows 10 IoT Enterprise 21H2, last patched on 14 August 2024: the oldest patch level of the systems reviewed.
* Streams equipment status, alarms and setpoint values to the MES over OPC-UA in real time (INT-AUS-001).
* Publishes high-frequency sensor readings to Apache Kafka for the data lake historian (INT-AUS-007).
* Forwards operator setpoint changes, alarm acknowledgements and controller events to the Splunk SIEM as syslog over UDP (INT-AUS-061).
* The equipment vendor provides remote support.  The inventory does not say by what route, so the remote support gateway in the model stands for whatever that route turns out to be.
* The inventory records no directory interface, so operator and engineer accounts are taken to be held in the product's own security directory until Gary Geeke confirms otherwise.

### How the model is put together

* The **decision** `CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA` records what I concluded.  It is the anchor: the blueprint, components and actors below are anchored to it and are deleted with it.
* The **solution blueprint** `CocoPharma::SolutionBlueprint::ThreatModel::AustinFactoryTalkSCADA` is the picture, linked to the decision with `SolutionDesign`.
* 18 **solution components**: the system, 10 parts inside its boundary (nested as subcomponents) and 7 things outside it.  They are new components, not the ones in the supply chain, because their descriptions say what matters for security.
* 7 **actors**: 3 with legitimate access and 4 threats, each linked to the components they touch.
* 22 **solution linking wires**.  Each is one STRIDE threat on one data flow, so a flow exposed to three kinds of threat has three wires.
* 4 **risks**, each linked to its STRIDE threat, scoped to the component it threatens and linked to the controls that treat it.
* **Outcome** links from the decision to those risks and controls.

The link from the system itself to the decision uses the `Assessment` relationship and is in [threat-model-system-assessments.md](threat-model-system-assessments.md), which Gary Geeke loads.

### Inside the system boundary

| Component | Role | Type |
|---|---|---|
| SCADA Operator Workstations | Operator entry point | User Interface |
| SCADA Engineering Workstation | Engineering entry point | User Interface |
| FactoryTalk SCADA Server | Core application | Software Service |
| FactoryTalk Security Directory | Authentication | Data Storage |
| SCADA Setpoint and Tag Database | Process configuration | Data Storage |
| SCADA Alarm and Event Journal | Evidence store | Data Storage |
| SCADA Controller Communication Driver | Control interface | Long Running Daemon |
| SCADA OPC-UA Server Endpoint | Outbound interface | Software Service |
| SCADA Audit Log Forwarder | Outbound interface | Long Running Daemon |
| SCADA Sensor Telemetry Publisher | Outbound interface | Data Distribution |

### Outside the system boundary

| Component | Role in the model | Type |
|---|---|---|
| Process Controllers for the Bioreactors and Filling Lines | Controlled equipment | Automated Action |
| Opcenter MES (telemetry consumer of the SCADA system) | Neighbouring system | Software Service |
| Equipment Vendor Support Environment | Supplier environment | Third Party Process |
| Vendor Remote Support Gateway | Network gateway | Software Service |
| Austin Plant Network (around the SCADA system) | Network zone | Data Distribution |
| Splunk SIEM (audit destination for the SCADA system) | Security monitoring | Software Service |
| Apache Kafka (telemetry destination for the SCADA system) | Neighbouring system | Data Distribution |

### Actors

| Actor | Kind | Interacts with |
|---|---|---|
| Austin Control Room Operator | Legitimate Actor | SCADA Operator Workstations |
| Austin Automation Engineer | Legitimate Actor | SCADA Engineering Workstation; FactoryTalk Security Directory |
| Rockwell Field Support Engineer | Legitimate Actor | Vendor Remote Support Gateway; FactoryTalk SCADA Server |
| Intruder Using Compromised Vendor Access | Threat Actor | Equipment Vendor Support Environment; Vendor Remote Support Gateway; Opcenter MES (telemetry consumer of the SCADA system) |
| Engineer Changing a Setpoint Outside Change Control | Threat Actor | SCADA Engineering Workstation; SCADA Setpoint and Tag Database |
| Operator of a Rogue Device on the Plant Network | Threat Actor | Austin Plant Network (around the SCADA system); SCADA OPC-UA Server Endpoint |
| Operator of Self-Propagating Malware | Threat Actor | Austin Plant Network (around the SCADA system); FactoryTalk SCADA Server |

### STRIDE coverage

| Threat | Data flows exposed | Risks rated |
|---|---|---|
| Spoofing | 6 | Spoofed telemetry reported to the MES as genuine process data |
| Tampering | 5 | Critical setpoint changed without authorisation |
| Repudiation | 4 | - |
| Information Disclosure | 1 | - |
| Denial of Service | 2 | Unpatched control system host taken out of service |
| Elevation of Privilege | 4 | Vendor remote support used to reach other plant systems |

A threat with data flows but no rated risk was considered and not thought serious enough to record on this pass.  It is a prompt for the next review.

---

## Part 1: The decision

The conclusion of the assessment, and the anchor for everything that explains it.

___

## Create Decision

### Display Name
Threat Assessment of Rockwell FactoryTalk SCADA (Austin)

### Qualified Name
CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA

### Summary
Rockwell FactoryTalk SCADA (Austin) may stay in operation, but only with an early review.  The assessment found four risks - three critical and one medium - and each is to be treated by the controls recorded as outcomes of this decision.

### Description
The decision reached by the Chief Information Security Officer after threat modelling Rockwell FactoryTalk SCADA (Austin), inventory identifier AUS-SYS-023, with the STRIDE method on 16 November 2026.  The system may stay in operation while the risks are treated, because stopping it stops the plant.  It carries the greatest concentration of critical risk of the four systems reviewed: an unauthorised setpoint change, an unpatched host and vendor remote access that could be used to reach other plant systems.  The review date is therefore three months away, not six.  This decision is the anchor for the threat model: its solution blueprint, solution components and actors exist only to explain the decision and are deleted with it.

### Scope
The SCADA server, the operator and engineering workstations, the setpoint database and event journal, the OPC-UA endpoint, the driver to the process controllers, vendor remote support, and the forwarding of telemetry and audit logs.  The controllers and the equipment they drive are outside the scope, as is the functional safety of the process: they appear only as the other end of a data flow.

### Usage
Start here to find the threat model for the system, the risks it identified and the controls that treat them.  Review the decision when the system, its interfaces or its vendor support arrangements change, and at the next review date.

### Importance
Critical

### Disposition
Operate while the identified risks are treated, with an early review

### Implications
- Standing vendor accounts and vendor-managed remote access tools are replaced by brokered, recorded sessions
- Setpoint and control program changes are made only under an approved change and verified independently
- The SCADA host is patched, or its compensating controls are recorded, within the agreed time
- The OPC-UA endpoint authenticates itself to the MES with a certificate
- The route used for vendor remote support, and where accounts are held, are confirmed and added to the systems inventory

### Notes
Repudiation and information disclosure were considered and the relevant data flows are recorded on the blueprint, but this first pass did not rate a risk under either.  The audit log is forwarded over UDP in the same way as the MES audit trail, so the control chosen there applies here too.

### Category
Threat Model

### Last Review Time
2026-11-16T00:00:00Z

### Next Review Time
2027-02-16T00:00:00Z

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
Rockwell FactoryTalk SCADA (Austin) Threat Model

### Qualified Name
CocoPharma::SolutionBlueprint::ThreatModel::AustinFactoryTalkSCADA

### Description
The security view of Rockwell FactoryTalk SCADA (Austin): the system and the parts inside its boundary, the controllers, neighbouring systems and remote access route it depends on, the people who use it and the attackers considered, and the data flows between them marked with the STRIDE threats that apply.  System inventory identifier: AUS-SYS-023.

### Purpose
Threat model of Rockwell FactoryTalk SCADA (Austin) using the STRIDE method.

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinFactoryTalkSCADA

### Element Id
CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA

### Label
threat-model

### Description
The security view of Rockwell FactoryTalk SCADA (Austin) that explains this decision.

___

---
___

## Link Blueprint Child

### Blueprint
CocoPharma::SolutionBlueprint::ThreatModel::BatchManufacturing

### Blueprint Child
CocoPharma::SolutionBlueprint::ThreatModel::AustinFactoryTalkSCADA

### Membership Type
System threat model

### Membership Rationale
The threat model of one of the systems that implements the supply chain: Rockwell FactoryTalk SCADA (Austin).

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
Rockwell FactoryTalk SCADA (Austin)

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::FactoryTalkSCADA

### Description
The supervisory control and data acquisition system on the Austin manufacturing floor, taken as a whole.  It monitors and controls the bioreactors, filling lines and environmental systems.  Inventory identifier AUS-SYS-023; it implements the Process Historian component of the supply chain.

### Solution Component Type
Software Service

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinFactoryTalkSCADA

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::FactoryTalkSCADA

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
SCADA Operator Workstations

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::OperatorWorkstations

### Description
The control room and line-side screens from which operators watch the process, acknowledge alarms and adjust setpoints within the limits their role allows.  They are logged in for a whole shift.

### Solution Component Type
User Interface

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA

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
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::FactoryTalkSCADA

### Component Child
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::OperatorWorkstations

### Label
Operator entry point

### Description
Where operators see and steer the process: every value shown here is believed.

___

---
___

## Create Solution Component

### Display Name
SCADA Engineering Workstation

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::EngineeringWorkstation

### Description
The workstation from which automation engineers change control programs, alarm limits and setpoints.  It has much broader access than an operator screen, and it is also where engineering files and removable media meet the control system.

### Solution Component Type
User Interface

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA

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
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::FactoryTalkSCADA

### Component Child
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::EngineeringWorkstation

### Label
Engineering entry point

### Description
The most powerful point of access to the process, and the one where a change goes furthest.

___

---
___

## Create Solution Component

### Display Name
FactoryTalk SCADA Server

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::SCADAServer

### Description
The server that hosts supervisory control: it collects values from the controllers, serves the operator screens and passes setpoints down.  It runs on Windows 10 IoT Enterprise 21H2, last patched on 14 August 2024, because every patch has to be validated before it is applied.

### Solution Component Type
Software Service

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA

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
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::FactoryTalkSCADA

### Component Child
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::SCADAServer

### Label
Core application

### Description
Supervisory control of the plant, running on the least-patched host of the systems reviewed.

___

---
___

## Create Solution Component

### Display Name
FactoryTalk Security Directory

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::SecurityDirectory

### Description
The store of user accounts, groups and permissions that decides who may view, operate or engineer.  The inventory records no link to Active Directory, so accounts are taken to be local to the product - which means they are outside the company's joiner, mover and leaver process until shown otherwise.

### Solution Component Type
Data Storage

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA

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
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::FactoryTalkSCADA

### Component Child
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::SecurityDirectory

### Label
Authentication

### Description
Decides who is an operator and who is an engineer.

___

---
___

## Create Solution Component

### Display Name
SCADA Setpoint and Tag Database

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::SetpointDatabase

### Description
Holds the configured setpoints, alarm limits and tag definitions for the bioreactors and filling lines.  A change here alters the product while the batch record continues to look normal.

### Solution Component Type
Data Storage

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA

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
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::FactoryTalkSCADA

### Component Child
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::SetpointDatabase

### Label
Process configuration

### Description
The values that decide how the product is made.

___

---
___

## Create Solution Component

### Display Name
SCADA Alarm and Event Journal

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::EventJournal

### Description
The system's own record of setpoint changes, alarm acknowledgements and controller events.  It is the evidence of who changed what, and it is held on the server it describes.

### Solution Component Type
Data Storage

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA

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
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::FactoryTalkSCADA

### Component Child
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::EventJournal

### Label
Evidence store

### Description
The record that makes a setpoint change attributable.

___

---
___

## Create Solution Component

### Display Name
SCADA Controller Communication Driver

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::ControllerDriver

### Description
The service that reads process values from the programmable controllers and writes setpoints to them.  Industrial protocols at this level generally trust whatever is on the control network.

### Solution Component Type
Long Running Daemon

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA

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
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::FactoryTalkSCADA

### Component Child
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::ControllerDriver

### Label
Control interface

### Description
The path by which a value on a screen becomes a physical action.

___

---
___

## Create Solution Component

### Display Name
SCADA OPC-UA Server Endpoint

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::OPCUAEndpoint

### Description
The endpoint that streams equipment status, line speeds, alarms and setpoint values to the MES.  If the MES cannot be sure that it is talking to this endpoint, it cannot be sure the process data is genuine.

### Solution Component Type
Software Service

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA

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
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::FactoryTalkSCADA

### Component Child
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::OPCUAEndpoint

### Label
Outbound interface

### Description
The source of the process parameters that enter the batch record.

___

---
___

## Create Solution Component

### Display Name
SCADA Audit Log Forwarder

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::AuditForwarder

### Description
Forwards setpoint changes, alarm acknowledgements and controller events to the Splunk SIEM as syslog over UDP, with no guarantee of delivery and no authentication of the sender.

### Solution Component Type
Long Running Daemon

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA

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
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::FactoryTalkSCADA

### Component Child
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::AuditForwarder

### Label
Outbound interface

### Description
Produces the independent copy of the record of setpoint changes.

___

---
___

## Create Solution Component

### Display Name
SCADA Sensor Telemetry Publisher

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::TelemetryPublisher

### Description
Publishes raw temperature, pressure, flow and motor current readings to Apache Kafka for the data lake.  Taken together, those readings describe the manufacturing process in detail.

### Solution Component Type
Data Distribution

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA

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
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::FactoryTalkSCADA

### Component Child
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::TelemetryPublisher

### Label
Outbound interface

### Description
Carries process data to an audience much wider than the control room.

___

---
### 3.3 Outside the system boundary

The neighbouring systems, security services, networks and suppliers that the system depends on or is exposed to.  Each is a member of the blueprint, and the membership says what part it plays in the model.

___

## Create Solution Component

### Display Name
Process Controllers for the Bioreactors and Filling Lines

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::ProcessControllers

### Description
The programmable controllers that directly drive the bioreactors, filling lines and environmental equipment.  They act on the setpoints they are given and report the values they measure.

### Solution Component Type
Automated Action

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinFactoryTalkSCADA

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::ProcessControllers

### Membership Type
Controlled equipment

### Membership Rationale
The physical process: where a tampered setpoint becomes an out-of-specification batch or a safety hazard.

### Membership Status
VALIDATED

___

---
___

## Create Solution Component

### Display Name
Opcenter MES (telemetry consumer of the SCADA system)

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::MES

### Description
The manufacturing execution system (AUS-SYS-022), which attaches the process values it receives to the batch in progress.  It has its own threat model; here it matters as the consumer of the telemetry and as the next system an intruder would reach.

### Solution Component Type
Software Service

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinFactoryTalkSCADA

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::MES

### Membership Type
Neighbouring system

### Membership Rationale
Receives the process data, and is the next step for an attacker moving through the plant.

### Membership Status
VALIDATED

___

---
___

## Create Solution Component

### Display Name
Equipment Vendor Support Environment

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::VendorSupportEnvironment

### Description
The equipment vendor's own network, staff and tools from which remote support sessions start.  The company has no control over its security and no visibility of who uses it.

### Solution Component Type
Third Party Process

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinFactoryTalkSCADA

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::VendorSupportEnvironment

### Membership Type
Supplier environment

### Membership Rationale
Trusted access that the company does not control.

### Membership Status
VALIDATED

___

---
___

## Create Solution Component

### Display Name
Vendor Remote Support Gateway

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::RemoteSupportGateway

### Description
The route by which the equipment vendor reaches the control system for diagnosis and support.  The inventory does not record what it is - a VPN, a vendor-managed remote access tool or a modem - so this component stands for whatever is found.

### Solution Component Type
Software Service

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinFactoryTalkSCADA

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::RemoteSupportGateway

### Membership Type
Network gateway

### Membership Rationale
The door through which a supplier - or whoever has compromised the supplier - enters the plant.

### Membership Status
VALIDATED

___

---
___

## Create Solution Component

### Display Name
Austin Plant Network (around the SCADA system)

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::PlantNetwork

### Description
The network on the manufacturing floor that connects the control system, the MES, engineering laptops and other plant equipment.  Anything on it can attempt to reach the SCADA server and the OPC-UA endpoint.

### Solution Component Type
Data Distribution

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinFactoryTalkSCADA

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::PlantNetwork

### Membership Type
Network zone

### Membership Rationale
The place from which a rogue device or spreading malware reaches the control system.

### Membership Status
VALIDATED

___

---
___

## Create Solution Component

### Display Name
Splunk SIEM (audit destination for the SCADA system)

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::SIEM

### Description
Splunk Enterprise SIEM (AUS-SYS-038), where the security team keeps the independent copy of the control system's audit log for industrial cybersecurity monitoring.

### Solution Component Type
Software Service

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinFactoryTalkSCADA

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::SIEM

### Membership Type
Security monitoring

### Membership Rationale
Holds the copy of the audit log that the automation engineers cannot alter.

### Membership Status
VALIDATED

___

---
___

## Create Solution Component

### Display Name
Apache Kafka (telemetry destination for the SCADA system)

### Qualified Name
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::Kafka

### Description
The Apache Kafka cluster (AUS-SYS-007) that carries raw sensor telemetry to the Austin data lake historian.

### Solution Component Type
Data Distribution

### Category
Threat Model

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinFactoryTalkSCADA

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::Kafka

### Membership Type
Neighbouring system

### Membership Rationale
Takes process telemetry outside the control network.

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
Austin Control Room Operator

### Qualified Name
CocoPharma::SolutionRole::ThreatModel::AustinFactoryTalkSCADA::ControlRoomOperator

### Description
Watches the process, acknowledges alarms and adjusts setpoints within operating limits from an operator workstation.  Is logged in for a shift, often on a screen shared with the rest of the crew.

### Category
Legitimate Actor

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinFactoryTalkSCADA

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinFactoryTalkSCADA::ControlRoomOperator

### Membership Type
Legitimate actor

### Membership Rationale
The everyday user, whose actions must be distinguishable from an attacker's.

### Membership Status
VALIDATED

___

---
___

## Create Solution Role

### Display Name
Austin Automation Engineer

### Qualified Name
CocoPharma::SolutionRole::ThreatModel::AustinFactoryTalkSCADA::AutomationEngineer

### Description
A member of the site automation team who maintains control programs, alarm limits and setpoints from the engineering workstation and administers the system's accounts.  Has the access to change anything, and the knowledge to do it quietly.

### Category
Legitimate Actor

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinFactoryTalkSCADA

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinFactoryTalkSCADA::AutomationEngineer

### Membership Type
Legitimate actor

### Membership Rationale
Holds the most powerful access to the process.

### Membership Status
VALIDATED

___

---
___

## Create Solution Role

### Display Name
Rockwell Field Support Engineer

### Qualified Name
CocoPharma::SolutionRole::ThreatModel::AustinFactoryTalkSCADA::VendorSupportEngineer

### Description
An engineer employed by the equipment vendor who connects remotely to diagnose faults and apply updates.  Uses the vendor's own laptop and network, under an account that may be shared within the vendor's support team.

### Category
Legitimate Actor

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinFactoryTalkSCADA

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinFactoryTalkSCADA::VendorSupportEngineer

### Membership Type
Legitimate actor

### Membership Rationale
A legitimate user whose access the company does not fully control.

### Membership Status
VALIDATED

___

---
### 4.2 Threats

___

## Create Solution Role

### Display Name
Intruder Using Compromised Vendor Access

### Qualified Name
CocoPharma::SolutionRole::ThreatModel::AustinFactoryTalkSCADA::VendorCompromiseIntruder

### Description
An attacker who has compromised the equipment vendor - its support network, a support engineer's laptop or its remote access credentials - and uses the vendor's trusted route into customers' plants.  Arrives already inside the control network, looking like routine support.

### Category
Threat Actor

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinFactoryTalkSCADA

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinFactoryTalkSCADA::VendorCompromiseIntruder

### Membership Type
Threat actor

### Membership Rationale
The elevation of privilege threat: the supplier's access used as the way in.

### Membership Status
VALIDATED

___

---
___

## Create Solution Role

### Display Name
Engineer Changing a Setpoint Outside Change Control

### Qualified Name
CocoPharma::SolutionRole::ThreatModel::AustinFactoryTalkSCADA::EngineerBypassingChangeControl

### Description
An automation engineer or an operator with engineering access who changes a temperature, pressure or fill-volume setpoint without an approved change - to fix a problem quickly, by mistake, or deliberately.  Has every right in the system to do so.

### Category
Threat Actor

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinFactoryTalkSCADA

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinFactoryTalkSCADA::EngineerBypassingChangeControl

### Membership Type
Threat actor

### Membership Rationale
The tampering threat: authorised access used without authorisation.

### Membership Status
VALIDATED

___

---
___

## Create Solution Role

### Display Name
Operator of a Rogue Device on the Plant Network

### Qualified Name
CocoPharma::SolutionRole::ThreatModel::AustinFactoryTalkSCADA::RogueDeviceOperator

### Description
Somebody who has connected a device to the plant network - a compromised engineering laptop or an unmanaged device - and uses it to impersonate the control system to the MES.

### Category
Threat Actor

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinFactoryTalkSCADA

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinFactoryTalkSCADA::RogueDeviceOperator

### Membership Type
Threat actor

### Membership Rationale
The spoofing threat: false process data presented as genuine.

### Membership Status
VALIDATED

___

---
___

## Create Solution Role

### Display Name
Operator of Self-Propagating Malware

### Qualified Name
CocoPharma::SolutionRole::ThreatModel::AustinFactoryTalkSCADA::CommodityMalwareOperator

### Description
A criminal whose malware spreads by itself across flat networks by exploiting known operating system vulnerabilities.  Is not aiming at the plant; the control system host is simply reachable and unpatched.

### Category
Threat Actor

### Anchor ID
CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA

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
CocoPharma::SolutionBlueprint::ThreatModel::AustinFactoryTalkSCADA

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinFactoryTalkSCADA::CommodityMalwareOperator

### Membership Type
Threat actor

### Membership Rationale
The denial of service threat: the control system as collateral damage.

### Membership Status
VALIDATED

___

---
## Part 5: The data flows and their threats

One wire for each STRIDE threat that applies to a data flow.  The label is the kind of threat and the description is how it would happen here.

| From | To | Threat | How |
|---|---|---|---|
| SCADA Operator Workstations | FactoryTalk SCADA Server | Spoofing | A setpoint is adjusted or an alarm acknowledged under a session that the whole crew shares, so the journal cannot say who did it. |
| SCADA Engineering Workstation | FactoryTalk SCADA Server | Tampering | A control program, alarm limit or setpoint is changed from the engineering workstation outside an approved change. |
| SCADA Engineering Workstation | FactoryTalk SCADA Server | Elevation of Privilege | Malware or a stolen session on the engineering workstation inherits its broad rights over the whole control system. |
| SCADA Engineering Workstation | FactoryTalk SCADA Server | Repudiation | A change made under a shared engineering account cannot be attributed to a person. |
| FactoryTalk SCADA Server | FactoryTalk Security Directory | Elevation of Privilege | An account is added, or given engineering rights, in a directory that nobody outside the automation team reviews. |
| FactoryTalk SCADA Server | SCADA Setpoint and Tag Database | Tampering | A critical setpoint is moved outside its validated range while every screen continues to look normal. |
| FactoryTalk SCADA Server | SCADA Controller Communication Driver | Tampering | A changed setpoint is written to a controller and becomes a physical change in the process. |
| SCADA Controller Communication Driver | Process Controllers for the Bioreactors and Filling Lines | Tampering | A device on the control network writes directly to a controller, bypassing the SCADA system and its journal altogether. |
| SCADA Controller Communication Driver | Process Controllers for the Bioreactors and Filling Lines | Denial of Service | Supervisory control of the controllers is lost, so the lines must be brought to a safe stop. |
| Process Controllers for the Bioreactors and Filling Lines | SCADA Controller Communication Driver | Spoofing | False process values are reported to the SCADA system in place of the controllers' real measurements. |
| SCADA OPC-UA Server Endpoint | Opcenter MES (telemetry consumer of the SCADA system) | Spoofing | A device on the plant network impersonates the control system and sends false equipment status or process values to the MES. |
| SCADA OPC-UA Server Endpoint | Opcenter MES (telemetry consumer of the SCADA system) | Tampering | Process values are altered between the control system and the MES, so the batch record does not show what really happened. |
| FactoryTalk SCADA Server | Opcenter MES (telemetry consumer of the SCADA system) | Elevation of Privilege | An intruder who controls the SCADA server uses its trusted connection to move on to the MES and beyond. |
| Equipment Vendor Support Environment | Vendor Remote Support Gateway | Spoofing | Stolen or shared vendor credentials are used by somebody who is not the vendor's engineer. |
| Vendor Remote Support Gateway | FactoryTalk SCADA Server | Elevation of Privilege | A support session intended for one system is used to reach others on the plant network. |
| Vendor Remote Support Gateway | FactoryTalk SCADA Server | Repudiation | A support session is not recorded, so what the vendor did cannot be established afterwards. |
| Austin Plant Network (around the SCADA system) | FactoryTalk SCADA Server | Denial of Service | A known vulnerability in the unpatched host is exploited, or self-propagating malware reaches it, and supervisory control is lost. |
| Austin Plant Network (around the SCADA system) | SCADA OPC-UA Server Endpoint | Spoofing | A rogue device presents itself on the network as the OPC-UA endpoint. |
| SCADA Alarm and Event Journal | SCADA Audit Log Forwarder | Repudiation | Events are filtered, or the forwarder is stopped, by somebody with administrative rights on the server before the events leave it. |
| SCADA Audit Log Forwarder | Splunk SIEM (audit destination for the SCADA system) | Repudiation | Events sent over UDP are lost without trace, so a setpoint change can be missing from the independent record. |
| SCADA Audit Log Forwarder | Splunk SIEM (audit destination for the SCADA system) | Spoofing | Forged events are sent to the SIEM in the name of the control system, since the sender is not authenticated. |
| SCADA Sensor Telemetry Publisher | Apache Kafka (telemetry destination for the SCADA system) | Information Disclosure | Raw sensor readings that describe the manufacturing process in detail are published to a platform with a much wider audience. |

___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::OperatorWorkstations

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::SCADAServer

### Label
Spoofing

### Description
A setpoint is adjusted or an alarm acknowledged under a session that the whole crew shares, so the journal cannot say who did it.

### Data Exchanged
Operator commands, alarm acknowledgements and setpoint adjustments

### Frequency
real-time

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::EngineeringWorkstation

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::SCADAServer

### Label
Tampering

### Description
A control program, alarm limit or setpoint is changed from the engineering workstation outside an approved change.

### Data Exchanged
Control program, alarm limit and setpoint changes

### Frequency
on change

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::EngineeringWorkstation

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::SCADAServer

### Label
Elevation of Privilege

### Description
Malware or a stolen session on the engineering workstation inherits its broad rights over the whole control system.

### Data Exchanged
Control program, alarm limit and setpoint changes

### Frequency
on change

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::EngineeringWorkstation

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::SCADAServer

### Label
Repudiation

### Description
A change made under a shared engineering account cannot be attributed to a person.

### Data Exchanged
Control program, alarm limit and setpoint changes

### Frequency
on change

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::SCADAServer

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::SecurityDirectory

### Label
Elevation of Privilege

### Description
An account is added, or given engineering rights, in a directory that nobody outside the automation team reviews.

### Data Exchanged
Accounts, groups and permissions

### Frequency
on change

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::SCADAServer

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::SetpointDatabase

### Label
Tampering

### Description
A critical setpoint is moved outside its validated range while every screen continues to look normal.

### Data Exchanged
Setpoints, alarm limits and tag definitions

### Frequency
on change

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::SCADAServer

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::ControllerDriver

### Label
Tampering

### Description
A changed setpoint is written to a controller and becomes a physical change in the process.

### Data Exchanged
Setpoints written to the controllers

### Frequency
real-time

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::ControllerDriver

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::ProcessControllers

### Label
Tampering

### Description
A device on the control network writes directly to a controller, bypassing the SCADA system and its journal altogether.

### Data Exchanged
Setpoints and control commands

### Frequency
real-time

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::ControllerDriver

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::ProcessControllers

### Label
Denial of Service

### Description
Supervisory control of the controllers is lost, so the lines must be brought to a safe stop.

### Data Exchanged
Setpoints and control commands

### Frequency
real-time

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::ProcessControllers

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::ControllerDriver

### Label
Spoofing

### Description
False process values are reported to the SCADA system in place of the controllers' real measurements.

### Data Exchanged
Measured process values and equipment status

### Frequency
real-time

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::OPCUAEndpoint

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::MES

### Label
Spoofing

### Description
A device on the plant network impersonates the control system and sends false equipment status or process values to the MES.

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
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::OPCUAEndpoint

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::MES

### Label
Tampering

### Description
Process values are altered between the control system and the MES, so the batch record does not show what really happened.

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
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::SCADAServer

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::MES

### Label
Elevation of Privilege

### Description
An intruder who controls the SCADA server uses its trusted connection to move on to the MES and beyond.

### Protocol
OPC-UA

### Data Exchanged
Any traffic permitted between the two systems

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::VendorSupportEnvironment

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::RemoteSupportGateway

### Label
Spoofing

### Description
Stolen or shared vendor credentials are used by somebody who is not the vendor's engineer.

### Data Exchanged
Remote support sessions

### Frequency
on request

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::RemoteSupportGateway

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::SCADAServer

### Label
Elevation of Privilege

### Description
A support session intended for one system is used to reach others on the plant network.

### Data Exchanged
Remote support sessions

### Frequency
on request

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::RemoteSupportGateway

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::SCADAServer

### Label
Repudiation

### Description
A support session is not recorded, so what the vendor did cannot be established afterwards.

### Data Exchanged
Remote support sessions

### Frequency
on request

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::PlantNetwork

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::SCADAServer

### Label
Denial of Service

### Description
A known vulnerability in the unpatched host is exploited, or self-propagating malware reaches it, and supervisory control is lost.

### Data Exchanged
Any traffic on the plant network

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::PlantNetwork

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::OPCUAEndpoint

### Label
Spoofing

### Description
A rogue device presents itself on the network as the OPC-UA endpoint.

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
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::EventJournal

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::AuditForwarder

### Label
Repudiation

### Description
Events are filtered, or the forwarder is stopped, by somebody with administrative rights on the server before the events leave it.

### Data Exchanged
Setpoint changes, alarm acknowledgements and controller events

### Frequency
real-time

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::AuditForwarder

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::SIEM

### Label
Repudiation

### Description
Events sent over UDP are lost without trace, so a setpoint change can be missing from the independent record.

### Protocol
Syslog/UDP

### Data Exchanged
OT audit logs - operator setpoint changes, alarm acknowledgements and controller events

### Frequency
real-time

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::AuditForwarder

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::SIEM

### Label
Spoofing

### Description
Forged events are sent to the SIEM in the name of the control system, since the sender is not authenticated.

### Protocol
Syslog/UDP

### Data Exchanged
OT audit logs - operator setpoint changes, alarm acknowledgements and controller events

### Frequency
real-time

___

---
___

## Link Solution Components

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::TelemetryPublisher

### Component2
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::Kafka

### Label
Information Disclosure

### Description
Raw sensor readings that describe the manufacturing process in detail are published to a platform with a much wider audience.

### Protocol
Kafka Producer API

### Data Exchanged
High-frequency sensor readings - temperature, pressure, flow rates and motor current

### Frequency
real-time

___

---
## Part 6: The actors and the components they touch

Each link says what the actor does with the component and why that matters for security.

___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::OperatorWorkstations

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinFactoryTalkSCADA::ControlRoomOperator

### Label
Monitors and adjusts the process

### Description
Works within operating limits under a session that should be theirs alone.  Their adjustments are legitimate, so they are the background against which an unauthorised change has to stand out.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::EngineeringWorkstation

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinFactoryTalkSCADA::AutomationEngineer

### Label
Changes control programs and setpoints

### Description
Has the rights to change anything.  The security question is not whether they can, but whether each change traces to an approval and is verified by somebody else.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::SecurityDirectory

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinFactoryTalkSCADA::AutomationEngineer

### Label
Administers accounts

### Description
Creates and changes the accounts of operators, engineers and the vendor, with no independent review.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::RemoteSupportGateway

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinFactoryTalkSCADA::VendorSupportEngineer

### Label
Connects for remote support

### Description
Connects from the vendor's environment for diagnosis and updates.  Access should be requested, approved, limited to this system and time, and recorded.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::SCADAServer

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinFactoryTalkSCADA::VendorSupportEngineer

### Label
Diagnoses and updates the system

### Description
Works on the server with rights close to an engineer's, for as long as the session lasts.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::VendorSupportEnvironment

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinFactoryTalkSCADA::VendorCompromiseIntruder

### Label
Compromises the vendor

### Description
Takes over a support engineer's laptop, account or the vendor's remote access service.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::RemoteSupportGateway

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinFactoryTalkSCADA::VendorCompromiseIntruder

### Label
Enters as the vendor

### Description
Uses the vendor's standing access to arrive inside the control network, looking like routine support.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::MES

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinFactoryTalkSCADA::VendorCompromiseIntruder

### Label
Moves on to other plant systems

### Description
Uses the control system as a stepping stone to the MES and whatever it can reach.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::EngineeringWorkstation

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinFactoryTalkSCADA::EngineerBypassingChangeControl

### Label
Makes an unapproved change

### Description
Changes a setpoint or control program with legitimate access but without an approved change record.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::SetpointDatabase

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinFactoryTalkSCADA::EngineerBypassingChangeControl

### Label
Moves a critical setpoint

### Description
Sets a temperature, pressure or fill volume to a value outside what was validated.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::PlantNetwork

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinFactoryTalkSCADA::RogueDeviceOperator

### Label
Connects a rogue device

### Description
Places a device on the plant network that can speak OPC-UA.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::OPCUAEndpoint

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinFactoryTalkSCADA::RogueDeviceOperator

### Label
Impersonates the endpoint

### Description
Answers the MES in place of the real endpoint and supplies false process values.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::PlantNetwork

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinFactoryTalkSCADA::CommodityMalwareOperator

### Label
Spreads across the network

### Description
The malware arrives on any connected device and scans for hosts with known vulnerabilities.

___

---
___

## Link Component to Actor

### Component1
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::SCADAServer

### Solution Role
CocoPharma::SolutionRole::ThreatModel::AustinFactoryTalkSCADA::CommodityMalwareOperator

### Label
Disables the host

### Description
Exploits the unpatched operating system and takes the server out of service.

___

---
## Part 7: The risks

Each risk is created, linked to the STRIDE threat that gives rise to it, and scoped to the component in this threat model that it threatens.  The likelihood and impact are in the description and the overall rating is the importance.

___

## Create Risk

### Display Name
Spoofed telemetry reported to the MES as genuine process data

### Qualified Name
CocoPharma::Risk::ThreatModel::AustinFactoryTalkSCADA::SpoofedTelemetry

### Domain Identifier
Security

### Summary
A device on the plant network impersonates the control system and sends false equipment status or process values to the MES, which records them in the batch record.

### Description
A device on the plant network impersonates the control system and sends false equipment status or process values to the MES, which records them in the batch record.  **System:** Rockwell FactoryTalk SCADA (Austin) (AUS-SYS-023).  **Likelihood:** Low - needs a presence on the plant network.  **Impact:** High - a batch record containing false process data cannot be certified.  **Overall rating:** Medium.

### Implications
- The MES accepts process data only from authenticated control systems

### Importance
Medium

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
CocoPharma::Risk::ThreatModel::AustinFactoryTalkSCADA::SpoofedTelemetry

### Rationale
The source of the process data is not strongly authenticated.

___

---
___

## Link Element To Scope

### Target Element
CocoPharma::Risk::ThreatModel::AustinFactoryTalkSCADA::SpoofedTelemetry

### Scope Reference
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::OPCUAEndpoint

### Label
threatened-component

### Description
Process parameters flow from this endpoint to the MES in real time, and the MES does not strongly authenticate it.

___

---
___

## Create Risk

### Display Name
Critical setpoint changed without authorisation

### Qualified Name
CocoPharma::Risk::ThreatModel::AustinFactoryTalkSCADA::SetpointChanged

### Domain Identifier
Security

### Summary
A temperature, pressure or fill-volume setpoint is changed from an engineering workstation, deliberately or by mistake, outside an approved change.

### Description
A temperature, pressure or fill-volume setpoint is changed from an engineering workstation, deliberately or by mistake, outside an approved change.  **System:** Rockwell FactoryTalk SCADA (Austin) (AUS-SYS-023).  **Likelihood:** Medium - engineering workstations have broad access.  **Impact:** Critical - a batch may be out of specification, or equipment and people put at risk.  **Overall rating:** Critical.

### Implications
- Setpoints and control programs change only under an approved change
- Critical setpoints cannot be moved outside validated limits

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
CocoPharma::Risk::ThreatModel::AustinFactoryTalkSCADA::SetpointChanged

### Rationale
A changed setpoint alters the product while the record continues to look normal.

___

---
___

## Link Element To Scope

### Target Element
CocoPharma::Risk::ThreatModel::AustinFactoryTalkSCADA::SetpointChanged

### Scope Reference
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::EngineeringWorkstation

### Label
threatened-component

### Description
Setpoints for the bioreactors and filling lines can be changed from the engineering workstation, which has broad access.

___

---
___

## Create Risk

### Display Name
Unpatched control system host taken out of service

### Qualified Name
CocoPharma::Risk::ThreatModel::AustinFactoryTalkSCADA::UnpatchedControlHost

### Domain Identifier
Security

### Summary
A known vulnerability in the operating system of the control system host is exploited, or the host is caught by malware spreading on the plant network, and supervisory control is lost.

### Description
A known vulnerability in the operating system of the control system host is exploited, or the host is caught by malware spreading on the plant network, and supervisory control is lost.  **System:** Rockwell FactoryTalk SCADA (Austin) (AUS-SYS-023).  **Likelihood:** Medium - the host is more than two years behind on patches.  **Impact:** Critical - the lines must stop safely and batches in progress may be lost.  **Overall rating:** Critical.

### Implications
- Control system hosts are patched, or compensating controls are in place and recorded, within the agreed time
- The plant network is isolated from networks where malware is likely to arrive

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
CocoPharma::Risk::ThreatModel::AustinFactoryTalkSCADA::UnpatchedControlHost

### Rationale
Its patch level is the weakest of the systems reviewed.

___

---
___

## Link Element To Scope

### Target Element
CocoPharma::Risk::ThreatModel::AustinFactoryTalkSCADA::UnpatchedControlHost

### Scope Reference
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::SCADAServer

### Label
threatened-component

### Description
The server runs an operating system that is patched infrequently because of the validation effort.

___

---
___

## Create Risk

### Display Name
Vendor remote support used to reach other plant systems

### Qualified Name
CocoPharma::Risk::ThreatModel::AustinFactoryTalkSCADA::VendorAccessPivot

### Domain Identifier
Security

### Summary
The remote access given to the equipment vendor for support is used, by the vendor's staff or by an attacker who has compromised the vendor, to move from the control system to the MES and beyond.

### Description
The remote access given to the equipment vendor for support is used, by the vendor's staff or by an attacker who has compromised the vendor, to move from the control system to the MES and beyond.  **System:** Rockwell FactoryTalk SCADA (Austin) (AUS-SYS-023).  **Likelihood:** Medium - supplier compromise is a common route into operational technology.  **Impact:** Critical - an attacker gains control of production systems.  **Overall rating:** Critical.

### Implications
- A supplier can reach only the named system, for an approved purpose and time
- Supplier sessions are recorded and reviewed

### Importance
Critical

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
CocoPharma::Risk::ThreatModel::AustinFactoryTalkSCADA::VendorAccessPivot

### Rationale
Vendor access is trusted access that the company does not fully control.

___

---
___

## Link Element To Scope

### Target Element
CocoPharma::Risk::ThreatModel::AustinFactoryTalkSCADA::VendorAccessPivot

### Scope Reference
CocoPharma::SolutionComponent::ThreatModel::AustinFactoryTalkSCADA::RemoteSupportGateway

### Label
threatened-component

### Description
The equipment vendor reaches the control system through this route for support.

___

---
## Part 8: The mitigations

Each risk is linked to the governance controls that treat it.  The new controls are defined in [batch-manufacturing-threat-model.md](batch-manufacturing-threat-model.md); the Annex A controls are in the [statement of applicability](../statement-of-applicability.md).

___

## Link Governance Mechanism

### Policy
CocoPharma::Risk::ThreatModel::AustinFactoryTalkSCADA::SpoofedTelemetry

### Mechanism
CocoPharma::GovernanceControl::InterfaceMessageIntegrity

### Rationale
OPC-UA security with certificates authenticates the control system to the MES.

___

---
___

## Link Governance Mechanism

### Policy
CocoPharma::Risk::ThreatModel::AustinFactoryTalkSCADA::SpoofedTelemetry

### Mechanism
CocoPharma::GovernanceControl::ISO27001-A-8-20-NetworksSecurity

### Rationale
Segmentation limits what can reach the OPC-UA endpoint.

___

---
___

## Link Governance Mechanism

### Policy
CocoPharma::Risk::ThreatModel::AustinFactoryTalkSCADA::SetpointChanged

### Mechanism
CocoPharma::GovernanceControl::ProcessControlChangeAuthorisation

### Rationale
Requires approval and independent verification, and enforces limits in the controller.

___

---
___

## Link Governance Mechanism

### Policy
CocoPharma::Risk::ThreatModel::AustinFactoryTalkSCADA::SetpointChanged

### Mechanism
CocoPharma::GovernanceControl::ISO27001-A-8-16-MonitoringActivities

### Rationale
Setpoint changes are monitored and compared with approved changes.

___

---
___

## Link Governance Mechanism

### Policy
CocoPharma::Risk::ThreatModel::AustinFactoryTalkSCADA::UnpatchedControlHost

### Mechanism
CocoPharma::GovernanceControl::ISO27001-A-8-8-ManagementOfTechnicalVulnerabilities

### Rationale
Vulnerability management sets the timescale for patching or compensating.

___

---
___

## Link Governance Mechanism

### Policy
CocoPharma::Risk::ThreatModel::AustinFactoryTalkSCADA::UnpatchedControlHost

### Mechanism
CocoPharma::GovernanceControl::ISO27001-A-8-20-NetworksSecurity

### Rationale
Segmentation is the compensating control while patches wait for validation.

___

---
___

## Link Governance Mechanism

### Policy
CocoPharma::Risk::ThreatModel::AustinFactoryTalkSCADA::VendorAccessPivot

### Mechanism
CocoPharma::GovernanceControl::BrokeredSupplierRemoteAccess

### Rationale
Removes standing vendor access and records each session.

___

---
___

## Link Governance Mechanism

### Policy
CocoPharma::Risk::ThreatModel::AustinFactoryTalkSCADA::VendorAccessPivot

### Mechanism
CocoPharma::GovernanceControl::ISO27001-A-5-19-SupplierRelationships

### Rationale
Supplier security requirements are agreed and monitored.

___

---
## Part 9: The outcomes of the decision

The decision is linked to what it led to: the risks it identified and the controls it calls for or relies on.

### 9.1 Risks identified

___

## Link Decision Outcome

### Decision
CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA

### Outcome
CocoPharma::Risk::ThreatModel::AustinFactoryTalkSCADA::SpoofedTelemetry

### Label
identified-risk

### Description
A device on the plant network impersonates the control system and sends false equipment status or process values to the MES, which records them in the batch record.  (STRIDE - Spoofing.)

### Importance
Medium

### Disposition
To be treated

___

---
___

## Link Decision Outcome

### Decision
CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA

### Outcome
CocoPharma::Risk::ThreatModel::AustinFactoryTalkSCADA::SetpointChanged

### Label
identified-risk

### Description
A temperature, pressure or fill-volume setpoint is changed from an engineering workstation, deliberately or by mistake, outside an approved change.  (STRIDE - Tampering.)

### Importance
Critical

### Disposition
To be treated

___

---
___

## Link Decision Outcome

### Decision
CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA

### Outcome
CocoPharma::Risk::ThreatModel::AustinFactoryTalkSCADA::UnpatchedControlHost

### Label
identified-risk

### Description
A known vulnerability in the operating system of the control system host is exploited, or the host is caught by malware spreading on the plant network, and supervisory control is lost.  (STRIDE - Denial of service.)

### Importance
Critical

### Disposition
To be treated

___

---
___

## Link Decision Outcome

### Decision
CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA

### Outcome
CocoPharma::Risk::ThreatModel::AustinFactoryTalkSCADA::VendorAccessPivot

### Label
identified-risk

### Description
The remote access given to the equipment vendor for support is used, by the vendor's staff or by an attacker who has compromised the vendor, to move from the control system to the MES and beyond.  (STRIDE - Elevation of privilege.)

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
CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA

### Outcome
CocoPharma::GovernanceControl::InterfaceMessageIntegrity

### Label
required-control

### Description
For the risk "Spoofed telemetry reported to the MES as genuine process data": OPC-UA security with certificates authenticates the control system to the MES.

### Importance
Medium

### Disposition
To be implemented

___

---
___

## Link Decision Outcome

### Decision
CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA

### Outcome
CocoPharma::GovernanceControl::ISO27001-A-8-20-NetworksSecurity

### Label
relied-upon-control

### Description
For the risk "Spoofed telemetry reported to the MES as genuine process data": Segmentation limits what can reach the OPC-UA endpoint.  For the risk "Unpatched control system host taken out of service": Segmentation is the compensating control while patches wait for validation.

### Importance
Critical

### Disposition
Relied upon, as assessed in the statement of applicability

___

---
___

## Link Decision Outcome

### Decision
CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA

### Outcome
CocoPharma::GovernanceControl::ProcessControlChangeAuthorisation

### Label
required-control

### Description
For the risk "Critical setpoint changed without authorisation": Requires approval and independent verification, and enforces limits in the controller.

### Importance
Critical

### Disposition
To be implemented

___

---
___

## Link Decision Outcome

### Decision
CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA

### Outcome
CocoPharma::GovernanceControl::ISO27001-A-8-16-MonitoringActivities

### Label
relied-upon-control

### Description
For the risk "Critical setpoint changed without authorisation": Setpoint changes are monitored and compared with approved changes.

### Importance
Critical

### Disposition
Relied upon, as assessed in the statement of applicability

___

---
___

## Link Decision Outcome

### Decision
CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA

### Outcome
CocoPharma::GovernanceControl::ISO27001-A-8-8-ManagementOfTechnicalVulnerabilities

### Label
relied-upon-control

### Description
For the risk "Unpatched control system host taken out of service": Vulnerability management sets the timescale for patching or compensating.

### Importance
Critical

### Disposition
Relied upon, as assessed in the statement of applicability

___

---
___

## Link Decision Outcome

### Decision
CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA

### Outcome
CocoPharma::GovernanceControl::BrokeredSupplierRemoteAccess

### Label
required-control

### Description
For the risk "Vendor remote support used to reach other plant systems": Removes standing vendor access and records each session.

### Importance
Critical

### Disposition
To be implemented

___

---
___

## Link Decision Outcome

### Decision
CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA

### Outcome
CocoPharma::GovernanceControl::ISO27001-A-5-19-SupplierRelationships

### Label
relied-upon-control

### Description
For the risk "Vendor remote support used to reach other plant systems": Supplier security requirements are agreed and monitored.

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
CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA

### Membership Type
Threat assessment decision

### Membership Rationale
The decision, and with it the threat model, for Rockwell FactoryTalk SCADA (Austin), maintained by the Chief Information Security Officer.

### Membership Status
VALIDATED

___

---
