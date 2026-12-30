# Configuring and Using the Call Dr. Egeria Obsidian Plugin

**Call Dr. Egeria** is the Obsidian plugin for executing Dr. Egeria markdown commands directly from your notes. It communicates with the backend via the **Model Context Protocol (MCP)** over SSE — no shared Docker volumes required.

---

## How to access Obsidian

The portal (`https://localhost:8843`) offers three paths depending on your setup:

| Scenario | How to open |
|---|---|
| You have Obsidian installed locally | Click **Open in local Obsidian** — launches the vault via the `obsidian://` protocol |
| You don't have Obsidian installed | Click **Open in browser** — opens the containerized Obsidian at port 8860, or at the portal's own address in demo mode |
| Container is in use (demo mode) | Container shows a timer; fallback link to **Browse vault on GitHub** is shown |

---

## MCP Server URL — by deployment

The single most important setting. Use the correct URL for where Obsidian is running:

| Where Obsidian is running | MCP Server URL |
|---|---|
| Native Obsidian, same machine as Quickstart | `http://localhost:8800/sse` |
| Native Obsidian, same machine as Freshstart | `http://localhost:7800/sse` |
| Native Obsidian, another machine | `http://localhost:8800/sse`, through an SSH tunnel: `ssh -L 8800:localhost:8800 <host>` (Quickstart's port 8800 answers only on the server itself) |
| Containerized Obsidian (KasmVNC / quickstart) | `http://pyegeria-web:8000/sse` |

When you deploy the plugin via `npm run deploy:coco`, the containerized URL is written automatically as the default — no manual setup needed inside the container. In native Obsidian the plugin starts with Quickstart's address, `http://localhost:8800/sse`. For Freshstart, change it to `http://localhost:7800/sse`. If you set up an older version of the plugin, check the address: it used port 8000.

---

## Installation

The plugin source is at `obsidian-plugins/call-dr-egeria/`.

### Build

```bash
cd obsidian-plugins/call-dr-egeria
npm install
npm run build
```

### Deploy

```bash
# Container use (coco-workbooks vault, sets pyegeria-web URL as default)
npm run deploy:coco

# Native use against coco-workbooks vault
npm run deploy:coco:local

# Work-Obsidian vault (native)
npm run deploy:work
```

After deploying: **Settings → Community Plugins → Call Dr. Egeria → Reload**.

---

## Configuration

Open **Settings → Call Dr. Egeria Settings (MCP)**:

### MCP Settings
- **MCP Server URL** — See table above. Auto-set by `deploy:coco` for container use.
- **MCP Access Token** — Must match `MCP_ACCESS_TOKEN` in the backend container. There is no default: `quick-start-local` (or `fresh-start-local`) generates one into the stack's `.env` on the first run; copy it from there. With it unset the MCP endpoints are off; the value the stack used to publish is refused.

### Egeria Settings
- **User ID / Password** — Your Egeria persona credentials. In demo mode the portal writes these automatically when you acquire the Obsidian session.
- **Platform URL** — Default: `https://host.docker.internal:9443` (Quickstart). For Freshstart use `https://host.docker.internal:8443`.
- **View Server** — Default: `qs-view-server`. For Freshstart use `fs-view-server`.
- **Default Directive** — `process` (execute), `validate` (check syntax), or `display` (view metadata).
- **Outbox Path** — Where results are saved, relative to vault root. Default: `dr-egeria-outbox`.
- **Input Path** — Optional subfolder within the vault for the current note (e.g. `keeping-safe/martyns-law`).
- **Vault Root** — Absolute path to the vault inside the **pyegeria-web** container (e.g. `/coco-workbooks` or `/work/Work-Obsidian`).
- **Verbose Output** — Disable to hide internal log lines from the results modal.

---

## Persona auto-configuration (demo mode)

In demo mode the portal manages an Obsidian session lock. When you acquire the lock, the portal writes your persona's credentials (`userId`, `userPass`, `mcpToken`) directly into the plugin's `data.json`. The plugin detects this change via a file-watcher and reloads settings automatically — a notice appears: *"Dr. Egeria: session updated — persona is now `{userId}`"*. No manual settings change is needed.

---

## Usage

1. Open a note containing a Dr. Egeria command (e.g. `# View Glossaries`).
2. Click the **Briefcase** icon in the left ribbon, or use **Command Palette → Run Note via MCP**.
3. A notice appears while the backend processes the note.
4. Results appear in a resizable modal. If the directive is `process`, output is also saved to the outbox with a timestamp: `<name>-processed-YYYYMMDD-HHmmss.md`.

---

## Architecture

```mermaid
sequenceDiagram
    participant User
    participant Obsidian as Obsidian (local or KasmVNC)
    participant Backend as pyegeria-web (Docker)
    participant Egeria as Egeria Platform

    User->>Obsidian: Click Briefcase
    Obsidian->>Backend: SSE connect (token)
    Backend-->>Obsidian: Connection accepted
    Obsidian->>Backend: MCP tool call (note content + persona)
    Backend->>Egeria: Execute commands
    Egeria-->>Backend: Results
    Backend-->>Obsidian: Markdown result
    Obsidian->>Obsidian: Write to vault (Obsidian API)
    Obsidian->>User: Show modal + notice
```

### Deployment patterns

```mermaid
graph TD
    subgraph "Docker host"
        PWH[pyegeria-web, 8800 on the host]
        EP[Egeria platform :9443]
        OC[Obsidian container, 8860 on the host]
        PWH --> EP
        OC -->|pyegeria-web:8000/sse| PWH
    end
    NL[Native Obsidian\nsame machine] -->|localhost:8800/sse| PWH
    NR[Native Obsidian\nremote machine] -->|SSH tunnel to 8800/sse| PWH
```

---

## Troubleshooting

| Symptom | Resolution |
|---|---|
| 403 Forbidden | MCP Access Token mismatch — check plugin settings vs. `MCP_ACCESS_TOKEN` env var |
| Connection refused | `quickstart-pyegeria-web` container not running |
| Timeout | Backend still processing — check outbox after a moment |
| Wrong persona | Portal hasn't written `data.json` yet — check Obsidian lock status in the portal |
| CORS error | Verify MCP Server URL; ensure backend container is up |
| "No active file" | Open a note before triggering the plugin |

---

For advanced MCP integration see [Using MCP in Egeria-Workspaces](../design-docs/Using%20MCP%20in%20Egeria-Workspaces.md).
