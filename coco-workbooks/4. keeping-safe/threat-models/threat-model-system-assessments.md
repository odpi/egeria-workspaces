# Coco Pharmaceuticals - Linking Systems to their Threat Assessments

> **Author:** Gary Geeke (IT Infrastructure Leader), for Simon Burr (Chief Information Security Officer)
> **Version:** 2.0
> **Status:** ACTIVE
> **Date:** 2026-11-25
> **Description:** Links four Austin systems in the systems inventory to the decisions that anchor their threat models, using the Assessment relationship. Load as `garygeeke`, after the system threat models and the `1. coco-data-hub/extending-the-systems-inventory` notebook.

---

## Overview

Simon Burr has threat modelled four Austin systems in the Batch Manufacturing and Release information supply chain: see [batch-manufacturing-threat-model.md](batch-manufacturing-threat-model.md).  Each threat model is anchored to a decision that records what he concluded about the system.

A system that has been assessed should lead to the decision that the assessment contributed to.  The links below do that with the `Assessment` relationship: the system is the *Assessed Element* and the decision is the *Decision*.  From the decision, `SolutionDesign` leads to the threat model's blueprint and `Outcome` leads to the risks and controls.

They are in a workbook of their own because of who can load them.  The systems are in the `business-systems` governance zone.  Simon cannot read that zone, so he cannot link to the systems; I maintain the systems inventory, so I can.  That is a finding for the security program, not just an inconvenience: the security team cannot scope a penetration test, check a patch level or investigate an incident for a system it cannot read.  Simon has asked Ivor Padlock and me to agree read access to the infrastructure zones for the security team.

| System | Qualified name | Decision |
|---|---|---|
| Siemens Opcenter MES (Austin) | `SoftwareServer::AUS-SYS-022::SN-MES-AU-20180601` | `CocoPharma::Decision::ThreatModel::AustinOpcenterMES` |
| Rockwell FactoryTalk SCADA (Austin) | `SoftwareServer::AUS-SYS-023::SN-SCA-AU-20180610` | `CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA` |
| LabWare Enterprise LIMS (Austin) | `SoftwareServer::AUS-SYS-024::SN-LIM-AU-20190820` | `CocoPharma::Decision::ThreatModel::AustinLabWareLIMS` |
| Veeva Vault EBR (Austin) | `SoftwareServer::AUS-SYS-026::SN-EBR-AU-20200301` | `CocoPharma::Decision::ThreatModel::AustinVeevaVaultEBR` |

---

## Part 1: The assessment of each system

___

## Link Assessment

### Assessed Element
SoftwareServer::AUS-SYS-022::SN-MES-AU-20180601

### Decision
CocoPharma::Decision::ThreatModel::AustinOpcenterMES

### Label
threat-model

### Description
Siemens Opcenter MES (Austin) was assessed with the STRIDE method.  The decision records the conclusion and leads to the threat model, the risks identified and the controls that treat them.

### Assessor
simonburr

### Assessor Type Name
UserIdentity

### Assessor Property Name
userId

### Assessment Time
2026-11-16T00:00:00Z

### Expiry Time
2027-05-16T00:00:00Z

### Notes
Based on the systems inventory entry for AUS-SYS-022 as it stood on 16 November 2026.  The assessment should be repeated by the expiry time, or sooner if the system's platform, interfaces or suppliers change.

___

---
___

## Link Assessment

### Assessed Element
SoftwareServer::AUS-SYS-023::SN-SCA-AU-20180610

### Decision
CocoPharma::Decision::ThreatModel::AustinFactoryTalkSCADA

### Label
threat-model

### Description
Rockwell FactoryTalk SCADA (Austin) was assessed with the STRIDE method.  The decision records the conclusion and leads to the threat model, the risks identified and the controls that treat them.

### Assessor
simonburr

### Assessor Type Name
UserIdentity

### Assessor Property Name
userId

### Assessment Time
2026-11-16T00:00:00Z

### Expiry Time
2027-02-16T00:00:00Z

### Notes
Based on the systems inventory entry for AUS-SYS-023 as it stood on 16 November 2026.  The assessment should be repeated by the expiry time, or sooner if the system's platform, interfaces or suppliers change.

___

---
___

## Link Assessment

### Assessed Element
SoftwareServer::AUS-SYS-024::SN-LIM-AU-20190820

### Decision
CocoPharma::Decision::ThreatModel::AustinLabWareLIMS

### Label
threat-model

### Description
LabWare Enterprise LIMS (Austin) was assessed with the STRIDE method.  The decision records the conclusion and leads to the threat model, the risks identified and the controls that treat them.

### Assessor
simonburr

### Assessor Type Name
UserIdentity

### Assessor Property Name
userId

### Assessment Time
2026-11-16T00:00:00Z

### Expiry Time
2027-05-16T00:00:00Z

### Notes
Based on the systems inventory entry for AUS-SYS-024 as it stood on 16 November 2026.  The assessment should be repeated by the expiry time, or sooner if the system's platform, interfaces or suppliers change.

___

---
___

## Link Assessment

### Assessed Element
SoftwareServer::AUS-SYS-026::SN-EBR-AU-20200301

### Decision
CocoPharma::Decision::ThreatModel::AustinVeevaVaultEBR

### Label
threat-model

### Description
Veeva Vault EBR (Austin) was assessed with the STRIDE method.  The decision records the conclusion and leads to the threat model, the risks identified and the controls that treat them.

### Assessor
simonburr

### Assessor Type Name
UserIdentity

### Assessor Property Name
userId

### Assessment Time
2026-11-16T00:00:00Z

### Expiry Time
2027-05-16T00:00:00Z

### Notes
Based on the systems inventory entry for AUS-SYS-026 as it stood on 16 November 2026.  The assessment should be repeated by the expiry time, or sooner if the system's platform, interfaces or suppliers change.

___

---
