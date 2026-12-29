# Dr. Egeria — Basic Templates

Ready-to-use command templates for common Egeria operations. Copy any template into an Obsidian note and run it with the [Call Dr. Egeria](../obsidian.md) plugin.

Browse and copy individual files from the full template library:
[Basic templates](/Dr-Egeria-Samples/templates/basic) · [Advanced templates](/Dr-Egeria-Samples/templates/advanced)

---

## Glossary

### View all glossaries
```markdown
## View Glossaries
```

### View terms in a glossary
```markdown
## View Glossary Terms
### Glossary Name
Business Glossary
```

### Create a glossary term
```markdown
## Create Glossary Term
### Display Name
Customer

### Glossary Name
Business Glossary

### Summary
A person or organisation that purchases products or services.
```

### Create an informal tag
```markdown
## Create Informal Tag
### Display Name
confidential

### Description
Marks assets containing sensitive information.
```

---

## Governance

### View governance zones
```markdown
## View Governance Zones
```

### View governance definitions
```markdown
## View Governance Definitions
```

---

## Security Officer

### Create a statement of applicability
```markdown
## Create Statement of Applicability
### Display Name
Coco Pharmaceuticals ISMS

### Scope
The information security management system for Coco Pharmaceuticals.

### Content Status
DRAFT

### Certification Standard
CertificationType::ISO/IEC 27001:2022

### Scoped By
[qualified name of the organization the statement covers]
```

### Record whether a control applies
```markdown
## Link Control Applicability
### Statement of Applicability
StatementOfApplicability::Coco Pharmaceuticals ISMS

### Control
[qualified name of the control, e.g. NIST SP 800-53 Rev 5::AC-2]

### Label
AC-2

### Justification
Account management is needed to treat the insider-threat risk.

### Inclusion Reasons
Risk Treatment

### Implementation Status
PARTIALLY_IMPLEMENTED
```
Re-running the Link for the same statement and control updates it — only the
values you give change, so a new `Implementation Status` and `Review Date` keep
the justification and the rest.

### View the control table
```markdown
## View Report
### Report Spec
Statement-of-Applicability-Controls

### Output Format
LIST

### Report Parameters
soa_guid: StatementOfApplicability::Coco Pharmaceuticals ISMS
```

---

## Feedback

### Create a comment
```markdown
## Create Comment
### Commented On Element
[GUID or qualified name]

### Description
This dataset needs quality review before use in reporting.
```

### Create a journal entry
```markdown
## Create Journal Entry
### Display Name
Data quality review — Q2 2026

### Description
Completed initial review of clinical trial datasets. Three tables flagged for remediation.
```
A private entry in your own activity journal — see also `Create Activity
Entry` (public, tracks completion status) and `Create Blog Entry` (public,
broadcasts more widely). All three post to your own profile; use `Create
Note` instead to attach an opinion/annotation to any *other* element.

---

## Solution Architect

### View solution blueprints
```markdown
## View Solution Blueprint
```

### Create a solution blueprint
```markdown
## Create Solution Blueprint
### Display Name
Clinical Data Pipeline

### Description
End-to-end pipeline from lab systems to analytics platform.
```

### Create a design pattern
```markdown
## Create Design Pattern
### Display Name
Batch Ingestion Pattern

### Description
Periodic bulk load of source data into a staging area.

### Problem Statement
Source systems only expose full-file exports on a schedule, not real-time events.

### Solution Description
Land the file in staging, validate, then merge into the target on a fixed cadence.
```

### Link two design patterns as nested
```markdown
## Link Nested Design Patterns
### Parent Design Pattern
DesignPattern::Batch Ingestion Pattern

### Nested Design Pattern
DesignPattern::File Validation Pattern
```

### Link a specialized design pattern
```markdown
## Link Specialized Design Patterns
### General Design Pattern
DesignPattern::Batch Ingestion Pattern

### Specialized Design Pattern
DesignPattern::CSV Batch Ingestion Pattern
```

### Link two related design patterns
```markdown
## Link Related Design Patterns
### Design Pattern 1
DesignPattern::Batch Ingestion Pattern

### Design Pattern 2
DesignPattern::Event Streaming Pattern
```

---

## Project management

### Create a project
```markdown
## Create Project
### Display Name
Data Governance Initiative 2026

### Description
Programme to improve data quality across all Coco systems.
```

### Create a personal project
```markdown
## Create Personal Project
### Display Name
Glossary review — finance terms
```

---

## Reports & Dashboards

### View a report
```markdown
## View Report
### Report Spec
[report spec name, e.g. 'Digital-Products', 'Collections']
```

### Create a report (with default parameters, for placing on a dashboard)
```markdown
## Create Report
### Display Name
Governance Coverage

### Report Spec
Analytic Demo - Governance Coverage

### Output Format
DICT
```

### Create a dashboard sheet
```markdown
## Create Dashboard Sheet
### Display Name
Governance Overview

### Dashboard Sheet Heading
Governance Overview
```

### Place a report on a dashboard sheet
```markdown
## Link Report to Dashboard Sheet
### Dashboard Sheet Name
Governance Overview

### Report Name
Governance Coverage

### Placement Span
full

### Placement Emphasis
panel
```

### Add explanatory text to a dashboard sheet
```markdown
## Add Text on Dashboard Sheet
### Dashboard Sheet Name
Governance Overview

### Placement Name
Intro Caption

### MD Content
This dashboard tracks **governance classification coverage** across the catalog.

### Placement Span
full

### Placement Emphasis
panel
```

---

## Asset Maker

Running one of these again updates the element it finds (by GUID, Qualified
Name or name, of the command's type) from the same catalog template, instead
of creating a second one; a blank value keeps the element's value. Updating
needs Egeria 6.4 or later.

### Create a CSV data file element from its catalog template
```markdown
## Create CSV Data File Element
### File Name
CustomerExport.csv

### File Type
CSV Data File

### File Path Name
exports/CustomerExport.csv

### Version Identifier
V1.0
```

### Create a Kafka server element from its catalog template
```markdown
## Create Kafka Server Element
### Kafka Server Name
sales-kafka-01

### Host Name
kafka01.example.com

### Port
9092
```

## Location Arena

Locations, how they nest and border each other, and what they are: a
physical place (Fixed), a network one (Cyber) or a secured one (Secure).
Running `Create Location` again updates the location it finds.

### Create a location
```markdown
## Create Location
### Display Name
Head Office

### Description
The company's main office building.
```

### Put one location inside another
```markdown
## Link Nested Location
### Parent Location
Head Office

### Nested Location
Head Office Data Centre
```

### Say where a location is
```markdown
## Classify Location as Fixed Location
### Location
Head Office

### Postal Address
1 Main Street, Springfield

### Location Time Zone
America/Chicago
```

## Schema Maker

### Create a schema type
```markdown
## Create Schema Type
### Display Name
Customer Record Schema

### Description
Schema type describing a customer record.
```

### Create a schema attribute
```markdown
## Create Schema Attribute
### Display Name
Customer ID

### Element Position
0
```

### Nest one schema attribute inside another
```markdown
## Link Nested Schema Attribute
### Schema Attribute GUID
Customer Record Schema

### Nested Schema Attribute GUID
Customer ID
```

### Publish a folder layout to Egeria
```markdown
## Publish Layout Specification
### Layout Profile
bids-dataset
```

Running it again updates the published copy instead of making a second one.

### View a published folder layout
```markdown
## View Layout Specification
### Layout Profile
bids-dataset
```

Both need Egeria 6.4.


---

## Automation

### Run a survey of a database
```markdown
## Initiate Survey
### Survey Type
PostgreSQLSurvey::survey-postgres-database

### Resource to Survey
PostgreSQL Relational Database::host.docker.internal:5432::adventureworks
```

### Subscribe to a digital product
```markdown
## Initiate Subscription
### Subscription Type
ProvisioningActionProcess::Reference Data Set: facilityType::Create Subscription::EVALUATION-SUBSCRIPTION

### Subscription Requester
Person::TomTally

### Destination Data Set
My Landing Table
```

### Cancel a subscription
```markdown
## Cancel Subscription
### Digital Subscription
My Subscription
```

### Run a governance action process
```markdown
## Initiate Governance Action Process
### Governance Action Process
GovActionProcess::DatabaseScoutingSurvey

### Action Targets
postgresDatabase: PostgreSQL Relational Database::host.docker.internal:5432::adventureworks
```
---

## Reference Data

Business value lists, such as order statuses or country codes, stored as
`ReferenceDataSet` and `ReferenceDataValue` elements.

### Create a reference data set with its values
`Values` takes one value per line; commas are part of the value. Re-running
the note updates the set in place, and a value removed from the list is
unlinked from the set, not deleted.
```markdown
## Create Reference Data Set
### Display Name
Order Status

### Description
The stages an order moves through.

### Values
- PENDING
- ON HOLD, AWAITING STOCK
- SHIPPED
```

### Give each value its own properties
```markdown
## Create Reference Data Set
### Display Name
Order Status

### Value Table
| Value     | Display Name | Description         | Default | Ordinal |
|-----------|--------------|---------------------|---------|---------|
| PENDING   | Pending      | Order received      | true    | 1       |
| SHIPPED   | Shipped      | Left the warehouse  |         | 2       |
```

### Say which value set a data field uses
```markdown
## Link Element to Valid Values
### Element Id
Order Status Field

### Valid Value Set
Order Status
```

---

> **Tip:** Set **Default Directive** to `validate` in the plugin settings while drafting new commands. Switch to `process` when ready to execute.

See also: [Advanced Templates](templates-advanced.md)
