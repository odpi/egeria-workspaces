# Coco Pharmaceuticals - Systems Missing from the Systems Inventory

> **Author:** Gary Geeke (IT Infrastructure Leader), from the threat models of Simon Burr (Chief Information Security Officer)
> **Version:** 4.0
> **Status:** ACTIVE
> **Date:** 2026-12-07
> **Description:** Catalogues five systems that Simon Burr's threat models depend on but the Austin systems inventory does not record, with the lineage links that connect them to the systems already there, and four lineage links that are missing between systems the inventory does record. Load as `garygeeke`, after the `1. coco-data-hub/extending-the-systems-inventory` notebook. Needs Egeria 6.4 and a pyegeria later than 6.3.12: see the [README](README.md).

---

## Overview

A threat model has to follow every path into a system, so it finds the things an inventory built from purchase records and interface lists leaves out.  Simon's threat models of four Austin systems (see [batch-manufacturing-threat-model.md](batch-manufacturing-threat-model.md)) needed solution components for systems that I could not find in the inventory, and wires for connections that the inventory's interaction list does not have.

This workbook adds them to the inventory.  Nothing here has been verified on site: each entry says what is known, where it came from and what is to be confirmed.  I would rather have an entry that says "to be confirmed" than no entry, because an entry can be given an owner and a date.

Each system is created with `Create Software Server Element`, which fills in Egeria's Software Server template, so that it is catalogued in the same way as the rest of the Austin inventory (see the `extending-the-systems-inventory` notebook and [naming-conventions.md](../../1.%20coco-data-hub/extending-the-systems-inventory/naming-conventions.md)):

* each is a `SoftwareServer` with the next free `AUS-SYS-{NNN}` identifier as its *Resource Name* and a qualified name of `SoftwareServer::{identifier}::{serial number}`;
* each is linked to the Austin data centre by a `KnownLocation` relationship, which is set up as the parent relationship when the system is created;
* `Classify Zone Membership` then puts it in the `business-systems` zone;
* each is a member of the IT subsystem it belongs with;
* each connection is a `DataFlow` lineage relationship whose label is the next free `INT-AUS-{NNN}` interaction identifier.

The template also creates a software capability, an endpoint and a connection for each server.  The *Network Address* is required and is not known, so the endpoint says "To be confirmed".

The serial number in each qualified name ends in `TBC` because the serial number is not known.  When it is, the qualified name should be left alone and the serial number recorded in the `Identifier`.

No lineage link names an information supply chain.  These systems are not yet members of the Batch Manufacturing and Release supply chain, and a link names a supply chain only when both of its ends are members.

### The missing systems

| Identifier | System | Subsystem | Found by the threat model of | Threat model component |
|---|---|---|---|---|
| AUS-SYS-046 | Bioreactor and Filling Line Process Controllers | SS-AUS-002 | [Rockwell FactoryTalk SCADA (Austin)](austin-factorytalk-scada-threat-model.md) | Process Controllers for the Bioreactors and Filling Lines |
| AUS-SYS-047 | Vendor Remote Support Gateway (Austin) | SS-AUS-011 | [Rockwell FactoryTalk SCADA (Austin)](austin-factorytalk-scada-threat-model.md) | Vendor Remote Support Gateway |
| AUS-SYS-048 | Rockwell Automation Remote Support Service | SS-AUS-002 | [Rockwell FactoryTalk SCADA (Austin)](austin-factorytalk-scada-threat-model.md) | Equipment Vendor Support Environment |
| AUS-SYS-049 | Qualified Person Workstations | SS-AUS-010 | [Veeva Vault EBR (Austin)](austin-veeva-vault-ebr-threat-model.md) | Qualified Person's Laptop and Browser |
| AUS-SYS-050 | Veeva Vault Hosting and Support Service | SS-AUS-003 | [Veeva Vault EBR (Austin)](austin-veeva-vault-ebr-threat-model.md) | Veeva Hosting and Support Operations |

### The lineage links

| Interaction | From | To | Direction | What flows |
|---|---|---|---|---|
| INT-AUS-076 | Rockwell FactoryTalk SCADA (AUS-SYS-023) | Bioreactor and Filling Line Process Controllers (AUS-SYS-046) | bidirectional | Setpoints and control commands to the controllers; measured process values and equipment status back |
| INT-AUS-077 | Rockwell Automation Remote Support Service (AUS-SYS-048) | Vendor Remote Support Gateway (Austin) (AUS-SYS-047) | one-way | Remote support sessions |
| INT-AUS-078 | Vendor Remote Support Gateway (Austin) (AUS-SYS-047) | Rockwell FactoryTalk SCADA (AUS-SYS-023) | one-way | Remote support sessions |
| INT-AUS-079 | Qualified Person Workstations (AUS-SYS-049) | Microsoft Entra ID (AUS-SYS-032) | one-way | Credentials and multi-factor responses |
| INT-AUS-080 | Qualified Person Workstations (AUS-SYS-049) | Veeva Vault EBR (AUS-SYS-026) | bidirectional | Batch records, comments and signature requests |
| INT-AUS-081 | Veeva Vault Hosting and Support Service (AUS-SYS-050) | Veeva Vault EBR (AUS-SYS-026) | bidirectional | Batch records and attachments; service availability |
| INT-AUS-082 | Microsoft Entra ID (AUS-SYS-032) | Veeva Vault EBR (AUS-SYS-026) | one-way | Authentication tokens and user attribute assertions for Veeva Vault EBR |
| INT-AUS-083 | Siemens Opcenter MES (AUS-SYS-022) | Veeam Backup & Replication (AUS-SYS-036) | one-way | Server and database backups |
| INT-AUS-084 | Palo Alto Networks NGFW (AUS-SYS-037) | Siemens Opcenter MES (AUS-SYS-022) | one-way | Any traffic permitted from corporate systems to the MES |
| INT-AUS-085 | Cisco Catalyst / Meraki Network (AUS-SYS-040) | Rockwell FactoryTalk SCADA (AUS-SYS-023) | one-way | Any traffic on the plant network |

INT-AUS-076 to INT-AUS-081 connect the missing systems.  INT-AUS-082 to INT-AUS-085 are between systems that were already in the inventory.

### What is not here

Some threat model components have no inventory entry and do not need one, because they are parts of a system that is already recorded: the FactoryTalk security directory, the shop-floor terminals and the operator and engineering workstations of the control system, for example.  They stay as subcomponents in the threat models.

---

## Part 1: The missing systems

Each system is created and linked to the Austin data centre, put in the `business-systems` zone and then added to its IT subsystem.

# AUS-SYS-046 Bioreactor and Filling Line Process Controllers

Every tampering and denial of service threat to the SCADA system ends at a controller.  Without an entry there is nothing to hang a firmware level, a patch date or an owner on.

___

## Create Software Server Element

### Server Name
Bioreactor and Filling Line Process Controllers

### Qualified Name
SoftwareServer::AUS-SYS-046::SN-PLC-AU-TBC

### Identifier
SN-PLC-AU-TBC

### Resource Name
AUS-SYS-046

### Description
The programmable controllers that run the bioreactors and filling lines on the Austin manufacturing floor.  They act on the setpoints and commands sent by the FactoryTalk SCADA system and return the measured process values.  Identified by the threat model of AUS-SYS-023: a setpoint changed on the path to a controller changes the product, and the inventory has no entry for the controllers, their firmware or who maintains them.  Make, model, firmware level and count are to be confirmed.

### Category
Acquired Systems

### Network Address
To be confirmed

### Capability Name
Process Control

### Additional Properties
- operatingSystem: To be confirmed
- latestPatchLevel: To be confirmed
- latestPatchDate: To be confirmed
- inventoryStatus: Identified by threat model, to be confirmed on site

### Parent ID
Data centre::AUS-DC

### Parent Relationship Type Name
KnownLocation

### Parent at End1
False

___

---
___

## Classify Zone Membership

### Target Element
SoftwareServer::AUS-SYS-046::SN-PLC-AU-TBC

### Zone Membership
- business-systems

___

---
___

## Add Member to Collection

### Collection Id
ITSubsystem::SS-AUS-002::Manufacturing & Process Control

### Element Id
SoftwareServer::AUS-SYS-046::SN-PLC-AU-TBC

### Membership Type
Member system

### Membership Rationale
Identified by the threat model of Rockwell FactoryTalk SCADA (Austin) and added to the Manufacturing & Process Control subsystem (SS-AUS-002) until its owner confirms where it belongs.

___

---

# AUS-SYS-047 Vendor Remote Support Gateway (Austin)

It is a path from outside the company straight into the plant network that bypasses the corporate route.  It is the most likely way in for a compromised supplier, and it cannot be controlled until it is known.

___

## Create Software Server Element

### Server Name
Vendor Remote Support Gateway (Austin)

### Qualified Name
SoftwareServer::AUS-SYS-047::SN-RSG-AU-TBC

### Identifier
SN-RSG-AU-TBC

### Resource Name
AUS-SYS-047

### Description
The route by which the equipment vendor reaches the Austin control systems for diagnosis and support.  Identified by the threat model of AUS-SYS-023.  The inventory does not record what it is - a VPN concentrator, a vendor-managed remote access tool or a modem - nor who approves a session, so this entry stands for whatever is found.  Product, location on the network and session controls are to be confirmed.

### Category
Acquired Systems

### Network Address
To be confirmed

### Capability Name
Remote Access

### Additional Properties
- operatingSystem: To be confirmed
- latestPatchLevel: To be confirmed
- latestPatchDate: To be confirmed
- inventoryStatus: Identified by threat model, to be confirmed on site

### Parent ID
Data centre::AUS-DC

### Parent Relationship Type Name
KnownLocation

### Parent at End1
False

___

---
___

## Classify Zone Membership

### Target Element
SoftwareServer::AUS-SYS-047::SN-RSG-AU-TBC

### Zone Membership
- business-systems

___

---
___

## Add Member to Collection

### Collection Id
ITSubsystem::SS-AUS-011::Security

### Element Id
SoftwareServer::AUS-SYS-047::SN-RSG-AU-TBC

### Membership Type
Member system

### Membership Rationale
Identified by the threat model of Rockwell FactoryTalk SCADA (Austin) and added to the Security subsystem (SS-AUS-011) until its owner confirms where it belongs.

___

---

# AUS-SYS-048 Rockwell Automation Remote Support Service

The company trusts this environment every time a support session is opened.  The inventory lists the SCADA system as if nobody outside the company could reach it.

___

## Create Software Server Element

### Server Name
Rockwell Automation Remote Support Service

### Qualified Name
SoftwareServer::AUS-SYS-048::SN-RAS-AU-TBC

### Identifier
SN-RAS-AU-TBC

### Resource Name
AUS-SYS-048

### Description
The environment operated by the equipment vendor from which its field support engineers connect to the Austin control systems.  It is outside the company and outside its control.  Identified by the threat model of AUS-SYS-023.  It is recorded in the same way as the other supplier-operated services in the inventory, so that the supplier's access has an owner and a contract to refer to.  The contract terms, named engineers and the vendor's own access controls are to be confirmed.

### Category
Acquired Systems

### Network Address
To be confirmed

### Capability Name
Remote Support

### Additional Properties
- operatingSystem: To be confirmed
- latestPatchLevel: To be confirmed
- latestPatchDate: To be confirmed
- inventoryStatus: Identified by threat model, to be confirmed on site

### Parent ID
Data centre::AUS-DC

### Parent Relationship Type Name
KnownLocation

### Parent at End1
False

___

---
___

## Classify Zone Membership

### Target Element
SoftwareServer::AUS-SYS-048::SN-RAS-AU-TBC

### Zone Membership
- business-systems

___

---
___

## Add Member to Collection

### Collection Id
ITSubsystem::SS-AUS-002::Manufacturing & Process Control

### Element Id
SoftwareServer::AUS-SYS-048::SN-RAS-AU-TBC

### Membership Type
Member system

### Membership Rationale
Identified by the threat model of Rockwell FactoryTalk SCADA (Austin) and added to the Manufacturing & Process Control subsystem (SS-AUS-002) until its owner confirms where it belongs.

___

---

# AUS-SYS-049 Qualified Person Workstations

Batch release is certified from these devices.  The spoofing and repudiation threats to the batch record start here, and the control that answers them - a managed device requirement - has nothing in the inventory to apply to.

___

## Create Software Server Element

### Server Name
Qualified Person Workstations

### Qualified Name
SoftwareServer::AUS-SYS-049::SN-QPW-AU-TBC

### Identifier
SN-QPW-AU-TBC

### Resource Name
AUS-SYS-049

### Description
The laptops and browsers from which the Qualified Persons sign in to Veeva Vault EBR, review batch records and certify release.  Identified by the threat model of AUS-SYS-026.  The inventory has no entry for end-user devices and does not record whether a Qualified Person must use a managed company device.  A session token taken from one of these browsers is as good as the person.  Device management, the conditional access policy that applies and the number of devices are to be confirmed.

### Category
Acquired Systems

### Network Address
To be confirmed

### Capability Name
End User Computing

### Additional Properties
- operatingSystem: To be confirmed
- latestPatchLevel: To be confirmed
- latestPatchDate: To be confirmed
- inventoryStatus: Identified by threat model, to be confirmed on site

### Parent ID
Data centre::AUS-DC

### Parent Relationship Type Name
KnownLocation

### Parent at End1
False

___

---
___

## Classify Zone Membership

### Target Element
SoftwareServer::AUS-SYS-049::SN-QPW-AU-TBC

### Zone Membership
- business-systems

___

---
___

## Add Member to Collection

### Collection Id
ITSubsystem::SS-AUS-010::IT Infrastructure

### Element Id
SoftwareServer::AUS-SYS-049::SN-QPW-AU-TBC

### Membership Type
Member system

### Membership Rationale
Identified by the threat model of Veeva Vault EBR (Austin) and added to the IT Infrastructure subsystem (SS-AUS-010) until its owner confirms where it belongs.

___

---

# AUS-SYS-050 Veeva Vault Hosting and Support Service

The confidentiality and availability of the batch record rest on a supplier operation that the inventory does not name, so nothing records the assurance the company has about it.

___

## Create Software Server Element

### Server Name
Veeva Vault Hosting and Support Service

### Qualified Name
SoftwareServer::AUS-SYS-050::SN-VHS-AU-TBC

### Identifier
SN-VHS-AU-TBC

### Resource Name
AUS-SYS-050

### Description
The hosting platform and support operation that the supplier runs behind Veeva Vault EBR.  The supplier's staff and tooling can reach the batch record store and control the availability of the service.  Identified by the threat model of AUS-SYS-026.  The inventory records Vault EBR as a system but not the supplier operation it depends on.  The hosting region, the supplier's access procedures and the assurance reports held are to be confirmed.

### Category
Acquired Systems

### Network Address
To be confirmed

### Capability Name
Application Hosting

### Additional Properties
- operatingSystem: To be confirmed
- latestPatchLevel: To be confirmed
- latestPatchDate: To be confirmed
- inventoryStatus: Identified by threat model, to be confirmed on site

### Parent ID
Data centre::AUS-DC

### Parent Relationship Type Name
KnownLocation

### Parent at End1
False

___

---
___

## Classify Zone Membership

### Target Element
SoftwareServer::AUS-SYS-050::SN-VHS-AU-TBC

### Zone Membership
- business-systems

___

---
___

## Add Member to Collection

### Collection Id
ITSubsystem::SS-AUS-003::Quality & Regulatory

### Element Id
SoftwareServer::AUS-SYS-050::SN-VHS-AU-TBC

### Membership Type
Member system

### Membership Rationale
Identified by the threat model of Veeva Vault EBR (Austin) and added to the Quality & Regulatory subsystem (SS-AUS-003) until its owner confirms where it belongs.

___

---

---

## Part 2: Lineage links for the missing systems

One `DataFlow` for each connection, from the system that starts the exchange to the system that receives it.  *One Way* is `False` where data moves in both directions.

___

## Link Data Flow

### Element One
SoftwareServer::AUS-SYS-023::SN-SCA-AU-20180610

### Element Two
SoftwareServer::AUS-SYS-046::SN-PLC-AU-TBC

### Label
INT-AUS-076

### Description
SCADA sends setpoints and control commands to the process controllers and reads back the measured process values and equipment status that become the telemetry in INT-AUS-001 and INT-AUS-007.  Identified by the threat model of Rockwell FactoryTalk SCADA (Austin).

### One Way
False

### Integration Style
control network

### Protocol
To be confirmed

### Frequency
real-time

### Data Exchanged
Setpoints and control commands to the controllers; measured process values and equipment status back

___

---

___

## Link Data Flow

### Element One
SoftwareServer::AUS-SYS-048::SN-RAS-AU-TBC

### Element Two
SoftwareServer::AUS-SYS-047::SN-RSG-AU-TBC

### Label
INT-AUS-077

### Description
Field support engineers at the equipment vendor open remote support sessions through the gateway.  Identified by the threat model of Rockwell FactoryTalk SCADA (Austin).

### One Way
True

### Integration Style
remote access

### Protocol
To be confirmed

### Frequency
on support request

### Data Exchanged
Remote support sessions

___

---

___

## Link Data Flow

### Element One
SoftwareServer::AUS-SYS-047::SN-RSG-AU-TBC

### Element Two
SoftwareServer::AUS-SYS-023::SN-SCA-AU-20180610

### Label
INT-AUS-078

### Description
The gateway passes vendor support sessions on to the SCADA server, where the engineer can view and change the control system.  Identified by the threat model of Rockwell FactoryTalk SCADA (Austin).

### One Way
True

### Integration Style
remote access

### Protocol
To be confirmed

### Frequency
on support request

### Data Exchanged
Remote support sessions

___

---

___

## Link Data Flow

### Element One
SoftwareServer::AUS-SYS-049::SN-QPW-AU-TBC

### Element Two
SoftwareServer::AUS-SYS-032::SN-AAD-AU-20200601

### Label
INT-AUS-079

### Description
A Qualified Person signs in from their workstation to Entra ID, which decides whether the device and the person are allowed through to Vault EBR.  Identified by the threat model of Veeva Vault EBR (Austin).

### One Way
True

### Integration Style
SSO

### Protocol
HTTPS

### Frequency
on sign-in

### Data Exchanged
Credentials and multi-factor responses

___

---

___

## Link Data Flow

### Element One
SoftwareServer::AUS-SYS-049::SN-QPW-AU-TBC

### Element Two
SoftwareServer::AUS-SYS-026::SN-EBR-AU-20200301

### Label
INT-AUS-080

### Description
A Qualified Person reviews batch records, adds comments and applies electronic signatures from their workstation.  Identified by the threat model of Veeva Vault EBR (Austin).

### One Way
False

### Integration Style
user session

### Protocol
HTTPS

### Frequency
on batch review

### Data Exchanged
Batch records, comments and signature requests

___

---

___

## Link Data Flow

### Element One
SoftwareServer::AUS-SYS-050::SN-VHS-AU-TBC

### Element Two
SoftwareServer::AUS-SYS-026::SN-EBR-AU-20200301

### Label
INT-AUS-081

### Description
The supplier hosts and operates Vault EBR: its platform holds the batch records and attachments, and its support staff can reach them.  Identified by the threat model of Veeva Vault EBR (Austin).

### One Way
False

### Integration Style
hosted service operation

### Protocol
To be confirmed

### Frequency
continuous

### Data Exchanged
Batch records and attachments; service availability

___

---

---

## Part 3: Lineage links missing between systems already in the inventory

Both ends of these links are in the inventory, but the interaction list has no entry for the connection.

___

## Link Data Flow

### Element One
SoftwareServer::AUS-SYS-032::SN-AAD-AU-20200601

### Element Two
SoftwareServer::AUS-SYS-026::SN-EBR-AU-20200301

### Label
INT-AUS-082

### Description
Entra ID provides SAML single sign-on to Veeva Vault EBR.  The inventory records this for Veeva Vault QMS (INT-AUS-049) but not for Vault EBR.  Identified by the threat model of Veeva Vault EBR (Austin).

### One Way
True

### Integration Style
SSO

### Protocol
SAML 2.0/HTTPS

### Frequency
real-time

### Data Exchanged
Authentication tokens and user attribute assertions for Veeva Vault EBR

___

---

___

## Link Data Flow

### Element One
SoftwareServer::AUS-SYS-022::SN-MES-AU-20180601

### Element Two
SoftwareServer::AUS-SYS-036::SN-VBR-AU-20190101

### Label
INT-AUS-083

### Description
Veeam backs up the MES server and its production database.  The inventory records Veeam taking snapshots from VMware vSphere (INT-AUS-053) but nothing that says the MES is covered, or whether the backups can be reached from the MES server.  Identified by the threat model of Siemens Opcenter MES (Austin).

### One Way
True

### Integration Style
backup

### Protocol
To be confirmed

### Frequency
daily

### Data Exchanged
Server and database backups

___

---

___

## Link Data Flow

### Element One
SoftwareServer::AUS-SYS-037::SN-FW-AU-20210601

### Element Two
SoftwareServer::AUS-SYS-022::SN-MES-AU-20180601

### Label
INT-AUS-084

### Description
The firewall at the boundary between the corporate and plant networks decides which corporate systems can reach the MES server.  The inventory records traffic arriving at the firewall (INT-AUS-055) but not the rules that apply to the MES.  Identified by the threat model of Siemens Opcenter MES (Austin).

### One Way
True

### Integration Style
network routing

### Protocol
To be confirmed

### Frequency
real-time

### Data Exchanged
Any traffic permitted from corporate systems to the MES

___

---

___

## Link Data Flow

### Element One
SoftwareServer::AUS-SYS-040::SN-NET-AU-20210601

### Element Two
SoftwareServer::AUS-SYS-023::SN-SCA-AU-20180610

### Label
INT-AUS-085

### Description
The plant network carries all traffic to and from the SCADA server and its OPC-UA endpoint.  The inventory describes the network as segmented but does not say which segment the SCADA system is on or what else shares it.  Identified by the threat model of Rockwell FactoryTalk SCADA (Austin).

### One Way
True

### Integration Style
network routing

### Protocol
To be confirmed

### Frequency
real-time

### Data Exchanged
Any traffic on the plant network

___

---

---

## What comes next

* **Confirm each entry on site.**  Every "to be confirmed" in this workbook is a question for the owner of the subsystem: Maria Santos for manufacturing and process control, Dr. Patricia Chen for quality, Kevin Park for security and James Whitfield for infrastructure.
* **Add the same rows to the inventory spreadsheets.**  The notebook loads `coco_austin_systems.csv` and `coco_austin_system_interactions.csv`; they should gain these five systems and ten interactions so that the spreadsheets and the catalogue agree.
* **Decide whether the systems join the supply chain.**  The process controllers are where batch telemetry begins.  If they become members of the Batch Manufacturing and Release information supply chain, INT-AUS-076 should then name it.
* **Tell Simon.**  The threat model components that stand for these systems can then refer to real inventory entries, and the "to be confirmed" notes in the threat models can be closed one by one.

----
License: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/),
Copyright Contributors to the ODPi Egeria project.
