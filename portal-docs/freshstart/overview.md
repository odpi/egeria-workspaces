# Freshstart Environment

Freshstart is a clean-slate Egeria environment for development and experimentation. Unlike Quickstart, it starts with no pre-loaded metadata — you define your own types, assets, and governance structures from scratch.

---

## What's included

| Service | Port | Purpose |
|---|---|---|
| Apache web server | 7843 (HTTPS) | Portal and documentation. Port 7885 (HTTP) redirects here |
| Egeria platform | 8443 | Metadata store and API server |
| pyegeria-web | 7800 | FastAPI backend — Dr. Egeria MCP |
| Jupyter Lab | 7888 | Interactive Python notebooks |
| Shared PostgreSQL | 5442 | Metadata database |
| Kafka | 9194 | Event bus |

---

## When to use Freshstart vs Quickstart

| Use case | Recommended environment |
|---|---|
| Learning Egeria with realistic data | Quickstart |
| Building a custom metadata model | Freshstart |
| Developing Egeria connectors | Freshstart |
| Running demos for external audiences | Quickstart (demo mode) |
| API exploration with pyegeria | Either |

---

## Starting the stack

From the top of the repository:

```bash
./fresh-start-local
```

It needs one setting first: see [Getting started with Freshstart](getting-started.md).

Open the portal at **https://localhost:7843**. The certificate is self-signed by default, so accept the browser warning once.

---

## Further reading

- [Getting started with Freshstart](getting-started.md)
- [Egeria project documentation](https://egeria-project.org)
