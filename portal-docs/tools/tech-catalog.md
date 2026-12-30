# Tech Catalog

The Tech Catalog is a searchable browser for all technical metadata registered in Egeria. It surfaces IT infrastructure, data assets, APIs, processes, technology types, and business glossary terms in a unified view with context diagrams, schemas, and lineage.

Access it from the portal tile or directly at `/catalog`.

---

## Sections

| Section | What it shows | Sub-tabs |
|---|---|---|
| **Search** | Cross-catalog keyword search — every element type in one call, with results headed by real type and toggleable type facets computed from what's actually found. See [Searching](#searching) below | — |
| **IT Infrastructure** | Servers, hosts, applications, and their software capabilities | IT Infrastructure, Software Capabilities, Endpoints |
| **Capability Hierarchy** | Software capability types (e.g. `SoftwareService`, `SoftwareServer`) and their deployed instances, browsed as a type tree with per-type instance counts and point-in-time (`asOfTime`) views | — |
| **Data Assets** | Data stores, feeds, and sets | Data Stores, Data Feeds, Data Sets |
| **APIs** | Deployed API definitions | APIs |
| **Processes** | Running software components, actions, and governance action process definitions | Software Components, Actions, Governance Processes |
| **Discovery & Analysis** | Survey run results and the individual findings (annotations) they produced | Survey Reports, Annotations |
| **Models and Runs** | Analytics models and each run of them, with its parameters, results and signature. In both Quickstart and Freshstart. The links to decisions and configuration values need Egeria 6.4 | Models, Model runs |
| **Configuration Values** | Values that configure a process, model or run, such as a threshold, and what uses each one. Needs Egeria 6.4; in both Quickstart and Freshstart | Configuration Values |
| **Technology Types** | Egeria's registered technology classifications | Types list, Hierarchy |
| **Glossary** | Business terms, folders, and their relationships — a term's detail includes **"Where is this used?"**, listing every physical (schema column) and logical (Data Field) element assigned that term | Glossary terms |

---

## Detail pane

Selecting any item opens a detail pane on the right. For most asset types this includes:

- **Properties** — all metadata properties with classifications
- **Context Diagram** — Mermaid diagram showing the element in its broader context (rendered immediately when available)
- **Additional diagrams** — lineage, field-level, supply-chain, and other diagrams where present
- **Relationships** — related elements with "View →" navigation links (see [Cross-navigation](#cross-navigation)), grouped into folded [relationship purpose](egeria-explorer.md#relationship-purposes) families with purpose badges
- **Schema** — column / attribute list (data assets only). A column carrying a glossary-term assignment shows a 🧠 badge — click to expand and jump straight to that term. Every column, and the schema type above the table, has a **View →** button that opens it in the element detail popup
- **Lineage** — direct lineage graph and link to Lineage Explorer
- **Data scope** — the asset's data scope, which a signed-in user can set, change or clear (see [Data scope](#data-scope))

---

## Data scope

The **Data scope** section of an asset's detail pane shows its `DataScope` classification: the time and place the asset's data covers. Data lenses in the [Resource Locator](resource-locator.md#data-lenses) are matched against it.

- **Set a data scope** or **Edit** opens an editor with every dimension Egeria defines for DataScope: periods (when the data was collected, when it is valid, what period it covers; type a year (`2026`), a month (`2026-03`) or a day (`2026-03-14`), which means the whole of it: a start is its first moment and an end its last, in UTC; add a time, `2026-03-14 09:30`, only when it matters), bounds (latitude −90 to 90, longitude −180 to 180, height), and scope elements (a name and the GUID of an Egeria element that defines the scope, such as a Location). Fill in what you know; an empty field clears that dimension, and emptying every field then saving clears the data scope.
- **Clear** (beside Edit, and **Clear data scope** in the editor) removes the time and place, after a confirmation.
- You must be signed in; the change is made as you. Without a sign-in the section is read-only.

The fields come from Egeria's own DataScope type definition, so when Egeria adds a dimension it appears here with no change to the Portal. A start date after its end, a minimum above its maximum, or a latitude or longitude out of range is refused, and nothing is written.

**Usage readings.** Egeria's OpenLineage data scope governance service keeps read counts in the DataScope's `additionalProperties`. The section shows them as **usage readings** and every change keeps them: clearing a data scope that holds them leaves only the readings.

---

## Governance Action Processes

The **Governance Processes** sub-tab (under **Processes**) lists `GovernanceActionProcess` definitions — the reusable, chained-step processes described in the Egeria type model [0462 Governance Action Processes](https://egeria-project.org/types/4/0462-governance-action-processes/). Unlike the generic asset detail pane, this view is built from the process's actual structure rather than a plain property/relationship graph, so it shows:

- **Flow diagram** — a Mermaid diagram of the process and its steps, generated directly from the step sequence
- **Process Steps** — every `GovernanceActionProcessStep` in the process, with the first step marked
- **Step Flow** — each `NextGovernanceActionProcessStep` link between steps, including the **guard** that triggers it and whether the guard is mandatory
- **Request Parameters**, **Produced Guards**, **Supported Action Targets**, and **Produced Action Targets** — the process's specification, i.e. what inputs it needs and what it hands off to the next step

This gives a full picture of what a governance action process does, how its steps are linked, and what data flows in and out — information that isn't visible from the Software Components or Actions tabs (which cover deployed/running elements rather than process definitions).

---

## Survey Reports and Annotations

Both **Survey Reports** and **Annotations** (under Discovery & Analysis) show when each item was created, and let you filter on it:

- **Survey Reports** — each entry in the list shows its creation timestamp under the display name. A **Created** date-range filter (in addition to the existing name filter) narrows the list to reports run within a given window.
- **Annotations** — the table already has a sortable **Created** column and a **Report** column (the survey report the annotation belongs to). A **Filter by survey report name…** text box and a **Created** date-range filter let you narrow the list to annotations from a specific survey run, alongside the existing free-text search and annotation-type filters.

Relationship cards in the Survey Report detail pane (e.g. its reported annotations) now show more than a type badge — each card surfaces the related element's own key details (for an annotation: its summary, annotation type, confidence, and analysis step) instead of just a GUID, which annotations don't have a display name of their own to show.

---

## Cross-navigation

Clicking **"View →"** on a relationship card jumps directly to that element in its correct section, even when the related element is a different type (e.g. following a relationship from a Data Store to a Software Server navigates to IT Infrastructure).

When the related element is a type no Catalog section owns (a schema type or attribute, for example), **"View →"** opens it in an **element detail popup** instead. The popup shows the same detail pane — properties, classifications, diagrams, schema, relationships, comments — over the page you were on. A **View →** inside the popup drills further (column → schema type → annotation), with a breadcrumb and **← Back**. A View to a type that does have a Catalog section closes the popup and navigates there. Press **Esc**, click **✕**, or click outside the popup to close it.

Clicking **"View in Catalog"** from another tool (e.g. Lineage Explorer, Egeria Explorer) brings you to the correct section and detail view for any asset GUID automatically.

---

## Lineage

The **Lineage** sub-pane shows the direct lineage graph (Mermaid). The **Open in Lineage Explorer** button opens the full [Lineage Explorer](lineage-explorer.md) view for the selected asset.

---

## Copying raw JSON

Every detail pane has a **`{ } Copy JSON`** button in its header row. Clicking it copies the full raw JSON payload for the selected element to the clipboard — useful for pasting into notebooks, debugging API responses, or feeding data into other tools.

The button shows **✓ Copied** (green) on success or **✕ Failed** (red) on failure, then resets after two seconds.

---

## Searching

Two different kinds of search, worth telling apart:

- **Per-section filter box** — each section (IT Infrastructure, Data Assets, etc.) has its own search box that filters *within that section's already-loaded list* by display name, qualified name, and description. Leaving it empty returns all elements in that section. A **↻ Refresh** button next to the filter box reloads that section's list on demand, without a full page reload.
- **Search section** (top of the section list, 🔎) — a global keyword search across *every* element type at once, not limited to one section. After it runs, a row of type chips ("Types in these results") shows the real types actually found, each with a count; clicking one re-searches scoped to that exact type and headings switch to the real type name (so a less-common type like `PersonRole` gets its own clear heading instead of a generic "Other" bucket). There's no pre-search category picker — Egeria has several hundred entity types, more than any fixed list could usefully cover.

---

## Personas

The persona selected in the portal determines which Egeria user identity is used for catalog queries. Different personas may have different visibility into governance zones and classified assets.

---

## Further resources

- [Lineage Explorer](lineage-explorer.md) — full-featured lineage tracing tool
- [Egeria Explorer](egeria-explorer.md) — type system, governance, digital products, and ISC views
- [Coco Pharmaceuticals scenarios](../quickstart/coco/scenarios.md) — guided catalog walk-throughs
- [Layout standards and formats](layout-standards.md) — the folder layouts pyegeria recognises and what Egeria can validate of each
