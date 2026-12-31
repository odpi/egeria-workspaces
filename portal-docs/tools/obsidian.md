# Obsidian Vault

Obsidian is a note-taking app that doubles as the primary interface for writing and running [Dr. Egeria](dr-egeria/overview.md) commands. The **Call Dr. Egeria** plugin connects Obsidian to the Egeria backend via the Model Context Protocol (MCP).

---

## How to access Obsidian

The portal Obsidian tile offers three paths depending on your setup:

| Scenario | How it opens |
|---|---|
| `obsidian_vault_url` set in Admin → Config | Launches your local Obsidian app via `obsidian://` |
| Container available (lock free) | Opens Obsidian in the browser: port 8860 or 8861, or the portal's own address in demo mode |
| Container in use | Shows "in use" status and a **Browse on GitHub** fallback |

---

## Option A — Local Obsidian (recommended for regular use)

Install [Obsidian](https://obsidian.md) on your machine. In the Admin panel → Config tab, set:

```
obsidian_vault_url = coco-workbooks
```

The portal tile will launch `obsidian://open?vault=coco-workbooks`. No session lock is involved.

---

## Option B — Containerised Obsidian (browser-based)

No install needed. The Quickstart stack automatically starts an Obsidian desktop session using **Selkies** (WebRTC-based streaming). It is always started by `quick-start-local` alongside the core services.

### Access URLs

| From | URL | Notes |
|------|-----|-------|
| On the server itself, local mode | `http://localhost:8860` | `localhost` is a secure context — WebRTC works |
| Another machine, local mode | `http://localhost:8860`, through an SSH tunnel: `ssh -L 8860:localhost:8860 <host>` | Ports 8860 and 8861 answer only on the server itself, also with `--lan` |
| Demo mode | `https://<HOST_FQDN>/obsidian/` | Opened from the portal tile. It uses the portal's certificate, and there is no separate port |

To open the ports to other machines in local mode, set both `OBSIDIAN_BIND_ADDR` and `OBSIDIAN_PASSWORD` in `compose-configs/egeria-quickstart/.env` before you run `quick-start-local`. Without a password, anyone who reaches the port can use the desktop. Then use `https://<HOST_FQDN>:8861` and accept its self-signed certificate.

> **Why port 8860 does not work by machine name:** Selkies uses WebRTC for video streaming. Browsers only allow WebRTC in a *secure context* — either `https://` or `localhost`. Accessing `http://<hostname>:8860` from any non-localhost machine gives a black screen with a "needs a secure connection" error.

### Vault

`coco-workbooks/` is mounted as the vault root at `/config/vaults`. On the very first launch Obsidian shows a vault-selector screen — click **Open** (the path `/config/vaults` is already configured). This is a one-time step; the selection is saved to the mounted config volume and the vault opens directly on every subsequent restart.

The `templates/` folder appears at the vault root as a symlink to the shared `templates/` directory in the repo — browse `templates/basic/` and `templates/advanced/` directly from the Obsidian file explorer.

### Session lock

Because there is only one containerised Obsidian instance, the portal manages exclusive access with a session lock:

1. The tile shows **● Available** when free. Click **Use Obsidian →** to acquire a session.
2. Your session has a configurable timer (default 20 min). Click **Extend** to add another block if no reservation is blocking.
3. Click **Release** when done so others can use it.
4. If you close the browser without releasing, the session expires automatically after the idle timeout (default 10 min hard, 5 min warning).

In demo mode the portal also writes your persona's Egeria credentials into the plugin's settings file when you acquire the lock — see [Persona auto-configuration](#persona-auto-configuration).

---

## Call Dr. Egeria plugin

### MCP Server URL

| Where Obsidian is running | URL to use |
|---|---|
| Local Obsidian, same machine as Quickstart | `http://localhost:8800/sse` |
| Local Obsidian, same machine as Freshstart | `http://localhost:7800/sse` |
| Local Obsidian, another machine | `http://localhost:8800/sse`, through an SSH tunnel: `ssh -L 8800:localhost:8800 <host>`. Quickstart's port 8800 answers only on the server itself |
| Containerised Obsidian (Selkies) | `http://pyegeria-web:8000/sse` |

### Settings

Open **Settings → Call Dr. Egeria Settings (MCP)**:

- **MCP Server URL** — see table above
- **MCP Access Token** — must match `MCP_ACCESS_TOKEN` in the backend. There is no default: the stack generates one into its `.env` (`compose-configs/egeria-quickstart/.env`) on the first run; copy it from there. In demo mode the portal fills it in when you take the Obsidian lock.
- **Egeria User ID / Password** — your persona credentials; auto-populated by the portal in demo mode
- **Default Directive** — `process` / `validate` / `display`
- **Outbox Path** — where results are saved (relative to vault root, default: `dr-egeria-outbox`)
- **Vault Root** — absolute path to the vault inside the pyegeria-web container (e.g. `/coco-workbooks`)

### Running a command

1. Open a note containing a Dr. Egeria command.
2. Click the **Briefcase** icon in the left ribbon, or use **Command Palette → Run Note via MCP**.
3. Results appear in a resizable modal. If the directive is `process`, output is also saved to the outbox.

---

## Lock management — local and small-team mode

In local mode (`DEMO_MODE=false`) the session lock is still active, which matters when Quickstart is shared by a small team.

**To release a stuck lock without restarting:**

Go to **`/admin`** (no login required in local mode). The Local Admin page shows the current lock state and provides **Force Release** and **Evict** buttons.

**To disable locking entirely** for a single-user local install, set in your `.env`:

```
OBSIDIAN_LOCK_ENABLED=false
```

The portal tile will still appear but skips the lock handshake.

---

## Persona auto-configuration

In demo mode, when you select a persona in the portal and acquire the Obsidian lock, the portal writes your persona's Egeria credentials (`userId`, `userPass`) into the plugin's `data.json`. The plugin's file-watcher detects the change and reloads settings automatically — you'll see a notice: *"Dr. Egeria: session updated — persona is now `{userId}`"*.

This means you don't need to manually configure the plugin when switching personas.

---

## Troubleshooting

| Symptom | Resolution |
|---|---|
| Black screen / "needs a secure connection" on port 8860 | Use `http://localhost:8860`, on the server or through an SSH tunnel — Selkies/WebRTC requires a secure context |
| Self-signed cert warning on port 8861 | Local mode only — accept it once. In demo mode Obsidian opens at the portal's own address and uses its certificate. |
| Vault selector appears on first open | Expected one-time step — click **Open** to confirm `/config/vaults`. The selection persists in `runtime-volumes/obsidian-config/` for all subsequent restarts. |
| 403 Forbidden in Dr. Egeria plugin | MCP Access Token mismatch — check plugin settings vs `MCP_ACCESS_TOKEN` env var |
| Connection refused in Dr. Egeria plugin | `quickstart-pyegeria-web` container not running |
| Timeout in Dr. Egeria plugin | Backend still processing — check outbox after a moment |
| Wrong persona credentials | Wait for file-watcher notice, or re-acquire the lock |
