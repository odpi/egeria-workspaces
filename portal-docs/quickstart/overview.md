# Quickstart Environment

The Quickstart stack is a fully-configured Egeria environment pre-loaded with Coco Pharmaceuticals data. It is designed for demos, learning, and hands-on exploration.

---

## What's included

| Service | Port on your machine | Purpose |
|---|---|---|
| Apache web server | 8843 (HTTPS); 8885 redirects to it | Portal, documentation, static content |
| Egeria platform | 9443 | Metadata store and API server |
| pyegeria-web | 8800 | FastAPI backend — Dr. Egeria MCP, portal API |
| Jupyter Lab | 8888 | Interactive Python notebooks |
| Obsidian (container) | 8860 (HTTP), 8861 (HTTPS) | Obsidian in the browser |
| My Egeria | 8820 | Also in the Portal at `/my-egeria/` |
| Shared PostgreSQL | 5442 | Metadata + demo auth database |
| Kafka | 9194 | Event bus for Egeria integration daemons |

These are the ports in local mode. In [demo mode](demo/overview.md) the Portal is on port 443, and Jupyter and Obsidian open only through the Portal.

---

## Operating modes

| Mode | Who | How to enable |
|---|---|---|
| **Local** | Single developer on their own machine | `DEMO_MODE=false` (default) |
| **Demo** | Multiple external users via registration | `DEMO_MODE=true` |

- [Local setup guide](local/overview.md)
- [Demo environment guide](demo/overview.md)

---

## Starting the stack

```bash
./quick-start-local
```

Run it from the repository root, then open the Portal at `https://localhost:8843`. Plain `docker compose -f egeria-quickstart.yaml up` leaves out HTTPS, so nothing answers on 8843.

When the script finishes, Egeria's servers are still starting, although the platform already reports that it is healthy. Allow about 4 minutes before you pick a persona. The Catalog keeps filling in for a few minutes after that.

---

## Pre-loaded data

The Quickstart stack starts with:

- **Coco Pharmaceuticals** metadata — glossaries, governance zones, data assets, lineage, and supply chains
- **Demo users** (in demo mode) — pre-configured admin account via `ADMIN_BOOTSTRAP_EMAIL`
- **Personas** — 11 Coco employees with different roles and perspectives

See [Coco Pharmaceuticals](coco/overview.md) for background on the scenario.
