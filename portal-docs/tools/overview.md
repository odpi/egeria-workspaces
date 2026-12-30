# Tools Overview

The Egeria Workspaces portal includes several integrated tools for exploring, managing, and analysing your metadata environment. Some are in both the Quickstart and Freshstart environments, and some are in Quickstart only: the table says which.

---

## Available tools

| Tool | URL | Environment | Purpose |
|---|---|---|---|
| [Egeria Overview](egeria-overview.md) | `/egeria-overview` | Both | Executive summary dashboard — scale, governance coverage, quality, AI-readiness, and trends, each tied to a business-value lens with drill-through |
| [Tech Catalog](tech-catalog.md) | `/tech-catalog` | Both | Search and browse technical assets — infrastructure, data stores, APIs, processes, and technology types — with schemas, context diagrams, and lineage |
| [Egeria Explorer](egeria-explorer.md) | `/egeria-explorer` | Both | Browse the type system, glossary terms, governance structures, digital products, information supply chains, external identifiers, and more — one tab per element category |
| [Lineage Explorer](lineage-explorer.md) | `/lineage` | Both | Trace data flow end-to-end; local and full lineage graphs, field-level mappings, time-travel queries, and information supply chain filtering |
| [Egeria Audit](egeria-audit.md) | `/egeria-audit` | Both | Review exceptions, certifications, and licenses in use across the metadata landscape, plus who has access to Egeria |
| [Local Dashboards](local-dashboards.md) | `/local-dashboards` | Quickstart | User-authored reporting portal — compose custom dashboards from Egeria metadata and analytic trends using Dr.Egeria commands |
| [Egeria Operations](egeria-operations.md) | `/egeria-operations` | Both | Monitor and operate the Egeria runtime — servers, integration connectors, governance engines, and engine actions |
| [Resource Locator](resource-locator.md) | `/resource-locator` | Both | Shop for resources: search, browse, read about one, keep working sets, and leave notes |
| [Resource Explorer](resource-explorer.md) | from its tile | Quickstart | Scout, survey, publish and curate repositories, databases, file systems and open data. A separate service *(alpha)* |
| [My Egeria](my-egeria.md) | `/my-egeria/` | Quickstart | Textual (terminal-style) view of your own Egeria profile, roles, teams, and actions |
| [Dr. Egeria](dr-egeria/overview.md) | from Obsidian or an MCP client | Both | Write Egeria commands as Markdown and send them from the portal or Obsidian to read and update metadata |
| [Egeria Advisor](egeria-advisor.md) | from its tile | Both | AI-powered guidance for navigating and querying your Egeria metadata environment. A separate service *(alpha)* |
| [Jupyter Lab](jupyter.md) | port 8888 (Quickstart), 7888 (Freshstart) | Both | Interactive Python notebooks for data exploration and hands-on Egeria API work |
| [Obsidian Vault](obsidian.md) | port 8860 | Quickstart | Containerised Obsidian for vault-based note-taking and Dr. Egeria command authoring. In Freshstart the tile opens your own Obsidian, or the vault on GitHub |

---

## Navigation between tools

The tools are designed to work together. Common cross-tool flows:

- **Tech Catalog → Lineage Explorer** — click "Open in Lineage Explorer" on any asset's lineage pane to trace the full data flow
- **Lineage Explorer → Egeria Explorer** — click "View in Explorer" on an information supply chain to see its full definition
- **Lineage Explorer / Egeria Explorer → Tech Catalog** — "View in Catalog" links bring you directly to the correct asset section and detail view
- **Egeria Operations → Tech Catalog** — "Open in The Catalog" on a server row jumps to that server's asset detail
- **Bookmarking** — most tools let you bookmark a specific screen or item (☐ / ☑ toggle) to **My Bookmarks** on the portal home page, for one-click return later
- **Portal → any tool** — all tools are accessible as tiles on the main portal page
- **Portal search** — the search bar in the portal header searches the whole metadata catalog (the same cross-type search Tech Catalog and Egeria Explorer each already offer, see [Searching](tech-catalog.md#searching)) and opens each result directly in whichever tool owns that element type. Use it when you don't yet know which tool has what you're looking for; once you're inside a tool, its own in-app search stays the faster option since it doesn't leave the page.

---

## Further reading

- [Quickstart environment overview](../quickstart/overview.md)
- [Freshstart environment overview](../freshstart/overview.md)
- [Egeria project documentation](https://egeria-project.org)
