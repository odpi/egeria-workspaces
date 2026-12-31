<!-- SPDX-License-Identifier: CC-BY-4.0 -->
<!-- Copyright Contributors to the ODPi Egeria project. -->

# Demo Mode — Setup and Operations Guide

---

## Overview

Demo mode adds user registration, authentication, and persona-based access control to the Egeria demo portal and Egeria Explorer. It is designed for public-facing deployments pre-loaded with Coco Pharmaceuticals data, where you want attendees to register, pick a named persona, and explore the metadata environment from that character's perspective.

When `DEMO_MODE=false` (the default), all demo machinery is dormant. The Explorer behaves as a local development tool: no login required, no persona picker, no auth gate on `/egeria-explorer`. All demo page routes (`/login`, `/register`, `/admin`, `/privacy`) still exist but redirect immediately to `/egeria-explorer`.

---

## Quick start

From the repository root, run:

```bash
./quick-start-local --demo
```

On first run the script will prompt for:

- **TLS certificate directory** — a host directory containing `server.crt`, `server.key`, and `server-ca.crt`. **Leave blank** to have the script request one from **Let's Encrypt** automatically instead (needs `SITE_URL`'s domain to already resolve to this host and port 80 reachable from the internet) — see [SSL / HTTPS](#ssl--https).
- **Admin bootstrap email and password** — the initial admin account created on first startup (the email also doubles as the Let's Encrypt contact address if you use the automatic option above)

> **Run demo mode behind a firewall.** Demo mode opens the database port (5442) to your network, not only to this
> computer. Run it only behind a firewall that blocks that port from outside your network.

Answers are saved to `compose-configs/egeria-quickstart/.env.demo` (mode 600, gitignored) and reused on subsequent `--demo` runs. To change any value, edit `.env.demo` directly.

The script also generates a JWT secret automatically if one is not already set, and writes a runtime `ssl-define.conf` that tells Apache the SSL server name (derived from the current `HOST_FQDN`).

> **`.env` is managed automatically — do not edit it by hand for demo params.**
> `compose-configs/egeria-quickstart/.env` is regenerated from scratch on every `quick-start-local` run. Any demo credentials you write directly into `.env` will be lost on the next startup. The correct place for persistent demo secrets (`JWT_SECRET`, `CERT_DIR`, `ADMIN_BOOTSTRAP_EMAIL`, etc.) is `.env.demo`, which `--demo` creates and manages for you.

Once started, the following services are running:

- HTTP portal (301-redirects to HTTPS): `http://<HOST_FQDN>:8885`
- HTTPS portal: `https://<HOST_FQDN>` (port 443)
- Login: `https://<HOST_FQDN>/login`
- Jupyter and Obsidian: `https://<HOST_FQDN>/jupyter/lab` and `/obsidian/`, for the current Portal session holder only — see [Workbench gate](#workbench-gate-jupyter-and-obsidian) below
- Airflow and Marquez (localhost only) — see [Airflow and Marquez](#airflow-and-marquez) below

On first startup the container creates the admin account from the bootstrap credentials. If an admin already exists those values are ignored, so it is safe to leave them set.

Log in at `/login` with those credentials to access the admin panel, then navigate to `/portal` to see the demo portal.

> **Rootless Podman note:** Port 443 is a privileged port. Before running `--demo` with rootless Podman, allow it once:
> ```bash
> sudo sysctl -w net.ipv4.ip_unprivileged_port_start=443
> ```
> To make this permanent across reboots:
> ```bash
> echo 'net.ipv4.ip_unprivileged_port_start=443' | sudo tee /etc/sysctl.d/99-rootless-podman.conf
> sudo sysctl --system
> ```
> Alternatively set `HTTPS_PORT=8443` in `.env.demo` to use a non-privileged port — see [SSL / HTTPS](#ssl--https).

> **Bootstrap race condition (Podman + uvicorn `--reload`):** The admin account is created during the FastAPI startup event, but uvicorn's file-watcher may restart the worker process before startup completes. If login fails with valid credentials, check whether the admin exists and create it manually:
> ```bash
> podman exec quickstart-pyegeria-web python3 -c "
> import sys; sys.path.insert(0, '/app')
> from demo_db import bootstrap_admin; bootstrap_admin()
> print('done')
> "
> ```

---

### Manual `.env` configuration (without the script)

If you prefer to configure demo mode without using `./quick-start-local --demo`, set these values in `compose-configs/egeria-quickstart/.env.demo` (create it if it doesn't exist) before running the stack manually:

```ini
JWT_SECRET=your-random-32-plus-char-string
SITE_URL=https://egeria-demo.example.com
ADMIN_BOOTSTRAP_EMAIL=you@example.com
ADMIN_BOOTSTRAP_PASSWORD=changeme
RESEND_API_KEY=re_...                   # from resend.com — leave blank to skip email
RESEND_FROM=Egeria Demo <noreply@your-domain.com>
CERT_DIR=/absolute/path/to/certs
```

Then run `./quick-start-local --demo` (it will read `.env.demo` and skip prompts).

---

## Configuration reference

All settings are read from container environment variables at startup.

**Secrets belong in `.env.demo`, not `.env` and not the yaml.** The compose yaml uses variable substitution (`${JWT_SECRET}`, `${SMTP_PASSWORD}`, etc.). Docker Compose reads `compose-configs/egeria-quickstart/.env` automatically, but that file is regenerated by `quick-start-local` on every run. Store real secret values in `.env.demo` instead — `--demo` reads from there and appends them to `.env` after regeneration.

### Core

| Variable | Default | Description |
|----------|---------|-------------|
| `DEMO_MODE` | `false` | Set `true` to activate demo auth gating |
| `SITE_URL` | `https://localhost:8843` | Base URL used for email verification/reset links and as the public URL for the myEgeria service (textual-serve WebSocket origin). Must match what the browser uses to reach the portal. No trailing slash. |
| `JWT_SECRET` | none: `./quick-start-local` generates one into `.env` on the first run and keeps it; with `--demo` it is kept in `.env.demo` (either published example value is refused) | HS256 signing key for Portal sessions — never in yaml |
| `JWT_EXPIRY_USER_SECONDS` | `7200` | User session lifetime in seconds (2 h) |
| `JWT_EXPIRY_ADMIN_SECONDS` | `604800` | Admin session lifetime in seconds (7 d) |

### Demo auth database (PostgreSQL)

The demo auth tables (`users`, `events`, `config`) live in the **`demo_auth` schema** of the **`coco_pharma`** database on the shared PostgreSQL instance (`egeria-shared-postgres:5442`). This is the same host as the Egeria metadata store but a separate database/schema — the two are independent.

| Variable | Default | Description |
|----------|---------|-------------|
| `DEMO_DB_HOST` | `egeria-shared-postgres` | PostgreSQL host |
| `DEMO_DB_PORT` | `5442` | PostgreSQL port |
| `DEMO_DB_NAME` | `coco_pharma` | Database name |
| `DEMO_DB_SCHEMA` | `demo_auth` | Schema for auth tables |
| `DEMO_DB_USER` | `demo_user` | DB user |
| `DEMO_DB_PASSWORD` | none: `./quick-start-local` generates one into `compose-configs/shared-infra/.env` on the first run and keeps it | Password of the DB user. Both stacks share the login and this one value; see ["The Portal's database login"](../../shared-infra/README.md#the-portals-database-login) — never in yaml |

Schema and tables are created automatically on first startup via SQLAlchemy (`Base.metadata.create_all`).

### Demo reset (Egeria metadata)

Admin-triggered reset: stops the Egeria container, drops the metadata store schema from PostgreSQL so Egeria re-seeds fresh Coco Pharmaceuticals data on restart.

| Variable | Default | Description |
|----------|---------|-------------|
| `EGERIA_CONTAINER_NAME` | `quickstart-egeria-main` | Docker container name for the Egeria platform |
| `EGERIA_META_DB_NAME` | `egeria` | Database holding Egeria's metadata store |
| `EGERIA_META_DB_USER` | `egeria_admin` | DB user for the metadata store |
| `EGERIA_META_DB_PASSWORD` | `admin4egeria` | DB password — **set in `.env`, never in yaml** |

The Docker socket must be mounted into the container (`/var/run/docker.sock:/var/run/docker.sock`) for reset to work.

### Egeria Advisor integration

Egeria Advisor is a separate AI-assistant service (its own repo/process, not part of this compose stack). The portal shows it as a tile and brokers an SSO handoff to it. Advisor is multi-user (its own login, Postgres session store, per-user namespaces as of 2026-09-05), so the portal does not serialize access to it — no exclusive lock, no session/keepalive/reservation machinery. (An earlier single-user Advisor was fronted by an exclusive-access lock here; removed once Advisor went multi-user — see `advisor_handler.py`'s docstring.)

| Variable | Default | Description |
|----------|---------|-------------|
| `EGERIA_ADVISOR_URL` | `http://localhost:8880/` | Base URL of the Advisor service. Used both for the server-side reachability check and as the base of the SSO handoff link opened in the attendee's browser — **must be reachable from attendees' browsers**, not just from this host. For a public deployment (`SITE_URL` on a public domain), set this to Advisor's public HTTPS URL (e.g. `https://your-domain.com:8881/`), not `localhost` — `localhost` only works when the browser and the Advisor process are on the same machine. |
| `EGERIA_ADVISOR_SSO_SECRET` | _(blank)_ | HS256 secret shared with Advisor's own `ADVISOR_PORTAL_SECRET` (**not** this app's `JWT_SECRET`). Signs the short-lived token that lets an attendee land in Advisor already logged in as their persona. Leave blank to disable SSO — the tile then shows **Not configured** and `/api/advisor/handoff` returns 503. |

**Why Advisor needs to bind `0.0.0.0`, not `127.0.0.1`:** if Advisor is started via its own CLI default (`egeria-advisor-web`, no flags), it binds `127.0.0.1` only — reachable from the host but not from the `quickstart-pyegeria-web` container's reachability check, nor from any other machine. Start it with `scripts/run_web.sh` (from the Advisor repo) instead, which honors `ADVISOR_BIND_HOST=0.0.0.0` from its own `.env`, or pass `--host 0.0.0.0` explicitly. HTTPS (`ADVISOR_HTTPS_PORT`, default 8881) only starts if `ADVISOR_SSL_CERTFILE`/`ADVISOR_SSL_KEYFILE` are set and exist.

### Email (verification, password reset, welcome, workbench alerts)

The Portal sends mail through **Resend if `RESEND_API_KEY` is set, otherwise SMTP if `SMTP_HOST` is set, otherwise not at all** (`demo_auth_handler._send_email`; infra-check uses the same keys and order). A Resend key without `RESEND_FROM` skips the mail; it does not fall back to SMTP. Every skip is logged in words, e.g. `Email not configured (RESEND_API_KEY + RESEND_FROM, or SMTP_HOST, unset) — skipped email to …`. Secrets are never logged, and a failed send has the password and API key masked. A failed send never fails the request that triggered it (registration still succeeds).

#### Resend

| Variable | Default | Description |
|----------|---------|-------------|
| `RESEND_API_KEY` | _(blank)_ | Resend.com API key. If set, Resend is used and SMTP is ignored |
| `RESEND_FROM` | _(blank)_ | Sender address; must be on a domain verified in Resend. Required with the key |

#### SMTP (when `RESEND_API_KEY` is blank)

| Variable | Default | Description |
|----------|---------|-------------|
| `SMTP_HOST` | _(blank)_ | SMTP server hostname. If blank (and no Resend key), email sending is skipped |
| `SMTP_PORT` | `587`, or `465` with `SMTP_SSL=true` | SMTP port. A value that isn't a number falls back to the default |
| `SMTP_SSL` | `false` | `true` = implicit TLS (SMTPS). Otherwise the connection is upgraded with STARTTLS, which is required: there is no plain-text mode |
| `SMTP_USER` | `ADMIN_BOOTSTRAP_EMAIL` | Login user. No login is attempted unless both a user and `SMTP_PASSWORD` are set |
| `SMTP_PASSWORD` | _(blank)_ | SMTP password — **set in `.env` / `.env.demo`, never in yaml** (the compose file passes `${SMTP_PASSWORD:-}` with no default) |
| `SMTP_FROM` | the login user | Sender address. If it resolves to blank, the mail is skipped in words |

Server certificates are verified (Python's default TLS context), and the connect and each SMTP command time out after 20 s. A `bcc` (the welcome mail's) goes in the envelope only, never in a header. `quick-start-local` carries all of these keys through its rewrite of `.env`, in both plain and `--demo` runs.

### Bootstrap admin

| Variable | Default | Description |
|----------|---------|-------------|
| `ADMIN_BOOTSTRAP_EMAIL` | _(blank)_ | Email for the auto-created admin. Only used when no admin exists yet |
| `ADMIN_BOOTSTRAP_PASSWORD` | _(blank)_ | Password for the auto-created admin — **set in `.env`, never in yaml** |

**Development without email:** Leave `RESEND_API_KEY` and `SMTP_HOST` blank. Registrations will not receive a verification email. Use the admin panel to manually verify accounts.

---

## Pages and routes

| Route | Behaviour |
|-------|-----------|
| `GET /portal` | Demo portal — persona picker, app launcher tiles, resource links. Requires authentication |
| `GET /login` | Login form. Auto-redirects to `/portal` if already authenticated |
| `GET /register` | Registration form |
| `GET /reset-password?token=…` | Password reset form — token arrives via email from the forgot-password flow |
| `GET /egeria-explorer` | Egeria Explorer. Auth-gated when `DEMO_MODE=true`; redirects to `/login` if no valid session |
| `GET /admin` | Admin panel. Requires `role=admin`; redirects to `/login` otherwise |
| `GET /privacy` | Privacy policy (always accessible, no auth required) |

---

## REST API reference (demo)

### Authentication

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| `POST` | `/api/auth/register` | Public | Register a new account. Body: `{display_name, email, password, org?}` |
| `GET` | `/api/auth/verify/{token}` | Public | Verify email, set cookie, redirect to portal |
| `POST` | `/api/auth/login` | Public | Log in. Body: `{email, password}`. Sets `demo_token` cookie |
| `POST` | `/api/auth/logout` | Public | Clear session cookie |
| `GET` | `/api/auth/me` | Optional | Returns `{authenticated, id, display_name, email, role}` or `{authenticated: false}` |
| `POST` | `/api/auth/forgot-password` | Public | Send reset link. Body: `{email}` |
| `POST` | `/api/auth/reset-password` | Public | Reset password. Body: `{token, password}` |

### Personas

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| `GET` | `/api/demo/personas` | Public | List all personas (passwords excluded) |
| `POST` | `/api/demo/select-persona` | Verified user | Select a persona. Body: `{persona}`. Returns Egeria credentials |

### Portal config

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| `GET` | `/api/demo/portal-config` | Verified user | Returns `{obsidian_vault_url, obsidian_github_url}` for the portal tile |

### Demo reset

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| `GET` | `/api/demo/reset/status` | Admin | Returns `{state, last_reset_at, reset_interval_hours}` |
| `POST` | `/api/demo/reset` | Admin | Trigger an immediate demo reset (async — returns `{status: "reset_started"}`) |

### Egeria Advisor handoff

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| `GET` | `/api/advisor/status` | Public | Reachability + whether SSO is configured |
| `POST` | `/api/advisor/handoff` | Verified user | Mint an SSO handoff URL for the caller's persona. Body: `{persona, display_name}`. Returns `{ok, advisor_sso_url}` |

### Admin

All admin endpoints require `role=admin`.

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/api/demo/users` | List all registered users |
| `POST` | `/api/demo/users/{id}/role` | Set role. Body: `{role: "user"\|"admin"}` |
| `POST` | `/api/demo/users/{id}/disable` | Disable account (sets `verified=false`) |
| `GET` | `/api/demo/events?limit=200` | Recent event log |
| `GET` | `/api/demo/config` | Current runtime config |
| `POST` | `/api/demo/config` | Update config. Body: `{key, value}` |

---

## Demo portal

The portal (`/portal`) is the landing page for authenticated demo users. It shows:

- **Hero banner** — welcome text, resource links (Documentation, GitHub, Coco Pharmaceuticals), and repo star prompts.
- **Persona card** — currently selected persona with display name, role, difficulty badge, and a link to their profile on egeria-project.org.
- **App launcher tiles** — one tile per integrated tool (Egeria Explorer, Jupyter, web resources, Obsidian workbooks).
- **Footer** — links to documentation, GitHub, Coco Pharmaceuticals, and Privacy Policy.

### Persona picker

Click **Switch** on the persona card to open the persona picker modal. It lists all available personas with role, difficulty, and a Starter badge for recommended entry-level personas. The description at the top links to the Coco Pharmaceuticals practice overview on egeria-project.org.

Selecting a persona:
1. Stores display info in `localStorage` (`egeria-persona`).
2. Calls `POST /api/demo/select-persona` to retrieve the matching Egeria credentials.
3. Stores those credentials in `localStorage` (`egeria-creds`) so Egeria Explorer can connect immediately without a separate login step.

### Workbench gate (Jupyter and Obsidian)

JupyterLab and the Obsidian desktop both give whoever uses them code execution in a container, and in demo mode that is anyone who registers. So in demo mode (`egeria-quickstart-demo.yaml`) they are reachable only through Apache on 443, and only by the user currently holding that workbench's Portal session lock:

- **Acquire** (`POST /api/jupyter/acquire`, `/api/obsidian/acquire`) mints a random key, sets it as an `HttpOnly`/`Secure` cookie (`wb_jupyter` on `/jupyter/`, `wb_obsidian` on `/obsidian/`) and publishes it in `runtime-volumes/quickstart-workbench-access/access.map`.
- **Apache** (`sites-available/workbench-locations.conf`) compares the cookie with the map on every request, WebSocket upgrades included, and returns 403 on a mismatch. It then injects the upstream credential, `WORKBENCH_SECRET` (the Jupyter token and the Obsidian basic-auth password), which browsers never see.
- **Release, expiry and eviction** revoke the key, so the next request is refused, and cut live connections: Jupyter's kernels and terminals are shut down, and the Obsidian container is restarted through docker-proxy.

`quick-start-local --demo` generates `WORKBENCH_SECRET` (saved in `.env.demo`) and seeds `access.map`. The overlay also limits each workbench (2 CPUs, 4 GB / 3 GB memory, 1024 processes); runs Jupyter as `jovyan` with no capabilities (`pip install --upgrade pyegeria` still works, since jovyan owns `/opt/conda`); publishes no workbench ports (My Egeria's 8820 stays on loopback); and moves docker-proxy onto a network shared only with pyegeria-web. Workspaces persist between sessions.

**Isolated network.** Both workbenches sit on `workbench`, an internal Docker network with no route to the host, the LAN or the internet. Its only other members are Apache (which proxies `/jupyter/` and `/obsidian/`) and `workbench-gateway` (`workbench-gateway/nginx.conf`), which joins under the names notebooks already use, so they need no changes. The gateway forwards only:

| From a workbench | Goes to |
|---|---|
| `https://host.docker.internal:9443`, `https://${HOST_FQDN}:9443` | Egeria platform (TLS passed through) |
| `http://host.docker.internal:8087` | Unity Catalog |
| `http://egeria-shared-kroki:8000` | Kroki (`render_mermaid()`) |
| `http://pyegeria-web:8000/sse`, `/messages` | The Portal's MCP endpoint (Obsidian's Call Dr. Egeria plugin); every other pyegeria-web path is refused |
| `pypi.org`, `files.pythonhosted.org` (443) | PyPI, chosen by TLS server name without decrypting; any other name is refused |

Everything else is unreachable from a workbench: the shared Postgres (which holds the Portal's accounts), Kafka, the host's native databases, Ollama, docker-proxy, and the internet at large. Notebook steps that connect to Postgres *directly* (for example `5. sales-forecast-consolidation/1. generate-sales-data.ipynb`) therefore fail in demo mode; steps that only pass Postgres details to Egeria are unaffected, because Egeria makes the connection. pyegeria-web reaches Jupyter's API (to end sessions) through the gateway's port 7888, so it never joins `workbench` itself, where it would be reachable without Apache's edge header.

**CPU watchdog.** `workbench_watchdog.py` samples each workbench's CPU once a minute through docker-proxy. A workbench at 90% or more of its cap (`WORKBENCH_CPU_CAP`, which must match its `cpus:`) for `WORKBENCH_WATCHDOG_MINUTES` (10) consecutive minutes has its Portal lock released, if anyone holds it, and its container restarted. That ends whatever was burning the CPU, including processes started from a terminal, which survive a kernel shutdown. It then emails `ALERT_EMAIL_TO`. A pinned workbench with no lock holder is handled the same way, and the email flags it as suspicious, since an unattended miner looks like that. Its log lines go to `/app/logs/pyegeria.log` in pyegeria-web.

Local (non-demo) mode is unchanged: the gate is off, and Jupyter is at `http://localhost:8888` with token `egeria`.

### Obsidian tile

The **Coco Pharmaceuticals Workbooks** tile links to the `coco-workbooks` Obsidian vault:

- **Local access** (localhost/127.0.0.1): shows an **Open in Obsidian** button that launches the vault via the `obsidian://` protocol handler (requires Obsidian installed locally).
- **Remote access**: shows a **GitHub ↗** link pointing to the workbooks folder in the canonical repo (configurable).

Configure the tile via the admin Config panel:

| Config key | Description |
|------------|-------------|
| `obsidian_vault_url` | Vault name or `obsidian://` URI for local users. If not a full URI, it is wrapped as `obsidian://open?vault=<name>`. Leave blank to hide the local button. |
| `obsidian_github_url` | GitHub URL for remote users. Defaults to `https://github.com/odpi/egeria-workspaces/tree/main/coco-workbooks`. |

### Egeria Advisor tile

The **Egeria Advisor** tile links to a separate AI-assistant service that answers natural-language questions about the connected Egeria environment (see [Egeria Advisor use cases](../../../portal-docs/tools/egeria-advisor.md)). Advisor is multi-user, so the tile is just an SSO handoff — see [Egeria Advisor integration](#egeria-advisor-integration) above:

- **Not configured** — `EGERIA_ADVISOR_SSO_SECRET` is unset.
- **Not running** — the service isn't reachable at `EGERIA_ADVISOR_URL`.
- **Select a persona first** — shown until the attendee picks a persona (Advisor's SSO handoff needs a persona's Egeria credentials to mint the token).
- **Available** — a green **Ask Advisor →** button. Clicking it calls `POST /api/advisor/handoff`, opens a new tab, and navigates that tab to the returned SSO handoff URL so the attendee lands in Advisor already authenticated as their persona.
- **Session may be idle** — shown once the holder's keepalive has lapsed past `ADVISOR_IDLE_HARD_MINUTES`; an admin can force-release it from the admin panel.

---

## Egeria Explorer

When accessed via the demo portal (demo mode active), Egeria Explorer behaves differently from standalone use:

- **Auto-credentials**: When a persona is selected in the portal, credentials are stored in `localStorage`. Explorer reads them automatically on load — no manual connection form needed.
- **Connection form hidden**: On the Home/splash screen in demo mode, the connection form is hidden. Users arriving from the portal are already connected.
- **Grouped navigation**: The top nav bar collapses the 10+ section buttons into three dropdown groups:
  - **Reference** — Type Explorer, REST APIs, Valid Values
  - **Review** — Glossary, Reference Data, Data Design, Solution Architect, Supply Chains, Perspectives
  - **Act** — Report Specs, Digital Products, Dr. Egeria
- **Type-system sub-toolbar**: When the Type Explorer is active, a secondary bar below the main nav provides the area filter and Attribute Index toggle, keeping the main nav clean.
- **Back to Portal**: A **Portal** button in the top-right header returns the user to `/portal`.
- **Persona badge**: The current persona name is shown in the header.

---

## Admin panel guide

Navigate to `/admin` while logged in as an account with `role=admin`.

### Users tab

Shows all registered users with role badge, verification status, and last login time. Available actions:

- **Promote** — elevate a `user` to `admin`.
- **Demote** — reduce an `admin` to `user`.
- **Disable** — blocks login by setting `verified=false`. The user record is retained for audit purposes.

### Events tab

Shows the 200 most recent events (register, verify, login, persona_select) with timestamps and detail JSON. Use this to diagnose registration problems or confirm that email verification completed.

### Config tab

Key/value pairs from the `config` table. All values are strings. Editable in place.

| Key | Default | Description |
|-----|---------|-------------|
| `obsidian_vault_url` | _(blank)_ | Vault name or `obsidian://` URI for local Obsidian launch |
| `obsidian_github_url` | `https://github.com/odpi/egeria-workspaces/tree/main/coco-workbooks` | GitHub fallback for remote users |
| `reset_interval_hours` | `0` | Auto-reset interval; 0 = disabled. Set > 0 to enable scheduled resets |
| `directive_cap` | `validate` | Maximum Dr. Egeria directive level for demo users |
| `session_lifetime_user` | `7200` | Informational; actual lifetime is set by `JWT_EXPIRY_USER_SECONDS` |
| `session_lifetime_admin` | `604800` | Informational; actual lifetime is set by `JWT_EXPIRY_ADMIN_SECONDS` |
| `last_reset_at` | _(blank)_ | ISO timestamp of the last successful demo reset (set automatically) |
| `reset_state` | `ready` | `ready` or `resetting` — reflects current reset progress |

---

## Demo reset (Egeria metadata)

The demo reset wipes the Egeria metadata store and restarts it fresh with Coco Pharmaceuticals data. User accounts and config are unaffected.

**What it does:**
1. Stops the `quickstart-egeria-main` container.
2. Drops the `repository_qs_metadata_store` schema from the `egeria` database on `egeria-shared-postgres:5442`.
3. Restarts the container — Egeria re-seeds all Coco Pharmaceuticals data from scratch (~5 min).

**Triggering manually** (admin only):

```
POST /api/demo/reset
```

Returns immediately with `{status: "reset_started"}`. Check progress via:

```
GET /api/demo/reset/status
```

**Scheduled resets**: Set `reset_interval_hours` > 0 in the Config tab. The scheduler checks every 5 minutes and triggers a reset when the elapsed time exceeds the interval.

**Docker socket requirement**: Mount `/var/run/docker.sock` into the `quickstart-pyegeria-web` container (configured in `egeria-quickstart.yaml`).

---

## Personas reference

All personas use the Egeria password `"secret"` — the well-known Coco Pharmaceuticals demo default. This is not a security concern as the Egeria instance is pre-populated with non-sensitive fictional data.

| ID | Display Name | Title | Difficulty | Starter | Focus Areas |
|----|-------------|-------|-----------|---------|-------------|
| `erinoverview` | Erin Overview | IT Project Leader | Business | Yes | Full view; best entry point for new users |
| `peterprofile` | Peter Profile | Chief Data Officer | Business | Yes | Solution Architect, Perspectives, ISC |
| `calliequartile` | Callie Quartile | Data Scientist | Technical | Yes | Data Design, Glossary, ISC |
| `ivorpadlock` | Ivor Padlock | Information Security Officer | Business | Yes | Governance, Perspectives, Glossary |
| `garygeeke` | Gary Geeke | IT Infrastructure Director | Technical | — | Type System, Governance, Digital Products |
| `faithbroker` | Faith Broker | Head of Human Resources | Business | — | Perspectives, Governance, Glossary |
| `pollytasker` | Polly Tasker | Project Leader | Business | — | Solution Architect, ISC, Perspectives |
| `tomtally` | Tom Tally | Accounts Manager | Business | — | ISC lineage, Glossary, Data Design |
| `lemmiestage` | Lemmie Stage | Data Staging Manager | Technical | — | ISC pipeline flows, Data Design, Governance |
| `juleskeeper` | Jules Keeper | Records Manager | Business | — | Governance retention, Glossary, Perspectives |
| `stewfaster` | Stew Faster | Data Steward | Business | — | Glossary curation, Data Design, Governance |

**Starter personas** are highlighted in the persona picker with a green "Starter" badge and are recommended as first picks for demo attendees new to Egeria.

Persona credentials come from `personas.json` in the container. To add or update a persona, edit `personas.json` and restart the container (or hot-reload via uvicorn `--reload`).

---

## Database maintenance

The demo auth database is **PostgreSQL** — the `demo_auth` schema in the `coco_pharma` database on the shared Postgres instance (port 5442). The schema is created automatically on first startup.

> **Container engine note:** Docker and Podman store named volumes in separate locations (`/var/lib/docker/volumes/` vs `~/.local/share/containers/storage/volumes/`). If you switch engines, the database starts empty — all user registrations from the previous engine are inaccessible. There is no automated migration path; re-register users after an engine switch.

### Connecting directly

From inside the container (replace `docker` with `podman` as appropriate):

```bash
docker exec -it egeria-shared-postgres psql -h localhost -p 5442 -U demo_user -d coco_pharma
```

From the host (port 5442 is exposed by default). It asks for the password, which is `DEMO_DB_PASSWORD` in `compose-configs/shared-infra/.env`:

```bash
psql -h localhost -p 5442 -U demo_user -d coco_pharma
```

### Clearing users and events (preserving config)

```bash
docker exec egeria-shared-postgres psql -h localhost -p 5442 -U demo_user -d coco_pharma \
  -c "DELETE FROM demo_auth.events; DELETE FROM demo_auth.users;"
```

After clearing, credentials in `.env.demo` are used to bootstrap a fresh admin on the next container restart.

### Full schema reset (nuclear option)

```bash
docker exec egeria-shared-postgres psql -h localhost -p 5442 -U demo_user -d coco_pharma \
  -c "DROP SCHEMA IF EXISTS demo_auth CASCADE;"
```

The schema and tables are recreated automatically on the next `quickstart-pyegeria-web` startup.

### Syncing demo data between machines

If you move the live Portal between two machines that never run it at the same time (e.g. this box and a laptop running Egeria Advisor / Resource Explorer instead), use the root `user-sync` command to carry `demo_auth` + `demo` (feedback) forward via pg_dump/pg_restore:

```bash
# On the machine you're about to start the Portal on, pull from the source:
./user-sync --sync-from <remote-host>:<remote-dir>

# Or push to the target machine:
./user-sync --sync-to <remote-host>:<remote-dir>
```

You can also pull automatically at startup with `./quick-start-local --demo --sync-from <host>:<remote-dir>`.

**Two different rules, by design:**
- `demo_auth` (users, events, favorites, config) is a **full replace** (`pg_restore --clean`). Only one Portal is ever live, so there's no concurrent-write conflict to resolve — whatever's in the dump becomes the local truth. This also means whichever admin account is *in the dump* is the one that works after import; local `ADMIN_BOOTSTRAP_EMAIL`/`PASSWORD` become irrelevant once any admin row exists.
- `demo.feedback` is **merged by id**, not replaced — existing local rows are kept, and rows present in the dump but missing locally are added. Feedback is independently-generated, append-only data either machine can produce, so a sync should never be able to lose it.

**Transport prerequisites:**
- The remote host needs SSH reachable — either a normal `sshd`, or Tailscale SSH (`sudo tailscale up --ssh` on the remote machine; no separate key management needed, authenticated via Tailscale identity/ACLs).
- First connection to a new host will fail non-interactively on host key verification (`Host key verification failed`) unless the key is already trusted — connect once with `ssh -o StrictHostKeyChecking=accept-new <host>` (or a plain interactive `ssh <host>`) before scripting `push`/`pull`.
- Use `--remote-user` and `--remote-password` if your local environment doesn't have SSH keys configured for the remote machine (requires `sshpass` installed on the local host).

---

## SSL / HTTPS

HTTPS is **on by every run**, demo or not — `./quick-start-local` always brings up Apache's
HTTPS listener. Without `--demo` it defaults to port 8843 with a self-signed certificate,
auto-generated on first run if `CERT_DIR` isn't configured. The plain-HTTP port (8885)
always 301-redirects to the HTTPS one.

`--demo` moves HTTPS to port 443 and requires a **real** certificate — either supply one
yourself, or leave the prompt blank and let it request one from **Let's Encrypt**
automatically. See [`docs/SECURITY-CONFIGURATION.md`](../../../docs/SECURITY-CONFIGURATION.md)
at the repo root for the full mechanism (self-signed generation, `.env.ssl`, Let's Encrypt
acquisition/renewal); this section covers only the `--demo`-specific parts.

### Prerequisites (real certificate, whether supplied or via Let's Encrypt)

- DNS pointing your domain (`SITE_URL`'s host) at this host's IP address.
- Port 443 open on any firewall between users and the host (or use `HTTPS_PORT=8443` for
  rootless Podman — see below). Let's Encrypt also needs port **80** reachable from the
  internet on that domain — `quick-start-local` opens it automatically when it detects
  `CERT_DIR` is the Let's Encrypt output path.

### Enabling SSL (automated via `--demo`)

Run:

```bash
./quick-start-local --demo
```

When prompted for a certificate directory:
- **Supply a path** to a directory containing `server.crt`, `server.key`, `server-ca.crt`
  for a cert you already have, **or**
- **Leave it blank** to have Let's Encrypt obtain one automatically for `SITE_URL`'s domain
  (reusing the admin email you already provided as the contact address).

The script:
1. Saves the cert path to `.env.demo` as `CERT_DIR`
2. Generates `runtime-volumes/quickstart-apache-web/ssl-define.conf` containing
   `Define SSL_SERVER_NAME <HOST_FQDN>` and `Define HTTPS_REDIRECT_PORT <HTTPS_PORT>`
3. Applies `egeria-quickstart-demo.yaml` (DEMO_MODE) and `egeria-quickstart-ssl.yaml`
   (port 443, the cert mount, the SSL vhost config) — and, if using Let's Encrypt,
   `egeria-quickstart-letsencrypt.yaml` (port 80 + the ACME webroot)

`SITE_URL` is automatically set to `https://<HOST_FQDN>` (or `https://<HOST_FQDN>:<port>` when `HTTPS_PORT` is non-443).

#### Using a non-standard HTTPS port (rootless Podman)

Rootless Podman cannot bind privileged ports (<1024) without a sysctl change. To use port 8443 instead:

Add to `compose-configs/egeria-quickstart/.env.demo`:
```ini
HTTPS_PORT=8443
```

Then run `./quick-start-local --demo`. The script sets `SITE_URL=https://<HOST_FQDN>:8443` automatically. Users reach the portal at `https://<HOST_FQDN>:8443`.

### Cookie security

Cookies are set with `Secure=true` automatically when `SITE_URL` starts with `https://` —
true by default in every mode now that HTTPS is always on.

### Certificate renewal

**Let's Encrypt certificates**: schedule `renew-certs.sh` via cron/systemd — see
`docs/SECURITY-CONFIGURATION.md`. It's safe to run daily; it only reissues (and only
restarts Apache) when the cert is actually close to its 90-day expiry.

**Supplied certificates**: replace the files at `CERT_DIR` and restart Apache — no rebuild
required:

```bash
docker restart quickstart-web-server
```

---

## Obsidian browser container

The `obsidian` service (container `obsidian-quickstart`) runs a full desktop Obsidian instance streamed to the browser via [Selkies](https://github.com/selkies-project/selkies) (WebRTC). It starts automatically with `quick-start-local` in all modes.

### Why `http://<HOST_FQDN>:8860` shows a black screen

Selkies uses WebRTC for streaming. Browsers enforce that WebRTC only works in a **secure context** — HTTPS or `localhost`. Accessing via a plain HTTP hostname (e.g. `http://cray:8860`) gives a black screen with a "needs a secure connection" error from the browser, even though the server is running correctly.

### Access options

**The ports are bound to `127.0.0.1` by default, and the web desktop has no login unless you set one.**
This container is a full Linux desktop with a terminal, running as the host user with write access to
`coco-workbooks/`, `templates/` and `runtime-volumes/obsidian-config/`, and a seat on `egeria_network`.
On 2026-10-17 a demo host that published it on all interfaces, with no login, had it found from the
internet and used to run a cryptominer. Never expose it publicly.

| Scenario | URL | Notes |
|----------|-----|-------|
| On the server itself | `http://localhost:8860` | `localhost` is always a secure context — no cert needed |
| Remote, via SSH tunnel (recommended) | `http://localhost:8860` | `ssh -L 8860:localhost:8860 <host>` first; still a secure context, no ports opened |
| Remote, on a private network (e.g. Tailscale) | `https://<address>:8861` | Export `OBSIDIAN_BIND_ADDR=<that address>` **and** `OBSIDIAN_PASSWORD` (optionally `OBSIDIAN_USER`, default `abc`) before running `quick-start-local`; self-signed cert, accept the warning once |
| Demo mode | `https://<HOST_FQDN>/obsidian/` | Opened from the portal tile; no separate port |

Set these in `compose-configs/egeria-quickstart/.env`: `quick-start-local` keeps them when it rewrites the file. Both
modes use the image's self-signed certificate: the demo overlay no longer mounts `CERT_DIR` into this
container, so the site's private key is never readable from inside it.

In local mode the portal tile opens `http://localhost:8860` on the server and `https://<HOST_FQDN>:8861` for remote
browsers; with the default loopback binding the remote link only works through a tunnel or a widened
`OBSIDIAN_BIND_ADDR`.

### Vault access

`coco-workbooks/` is mounted as the vault root at `/config/vaults` inside the container. On the very first launch Obsidian shows a vault-selector screen — click **Open** (the path `/config/vaults` is pre-configured). This is a one-time step; the selection is saved to `runtime-volumes/obsidian-config/` and the vault opens directly on every subsequent restart.

---

## Airflow and Marquez

`--demo` also starts Airflow and Marquez from
[`optional-associated-runtimes/airflow-marquez`](../../optional-associated-runtimes/airflow-marquez/README.md)
(`--skip-airflow-marquez` leaves them out). Airflow runs the Coco Pharmaceuticals DAGs, and each task's
OpenLineage events go both to Marquez and, through the OpenLineage proxy and the `openlineage.events` Kafka
topic, to Egeria, which catalogs them as processes and lineage. The Portal's *OpenLineage Events* bootstrap
batch reconnects Egeria to that topic after every demo reset.

| Service | URL on the host | Login |
|---------|-----------------|-------|
| Airflow | `http://localhost:8072` | `airflow` / `airflow` |
| Marquez UI | `http://localhost:3000` | none |
| Marquez API | `http://localhost:5050` | none |

**These ports stay on `127.0.0.1` in demo mode**, unlike the rest of the demo: Airflow's admin login can run
code, and Marquez has no login. From another machine, tunnel in:

```bash
ssh -L 8072:localhost:8072 -L 3000:localhost:3000 <demo-host>
```

To publish the Marquez UI on the internet later, give it its own hostname behind Apache with a login and
read-only methods; do not forward port 3000. The README's
[Opening the Marquez UI to the internet](../../optional-associated-runtimes/airflow-marquez/README.md#opening-the-marquez-ui-to-the-internet)
lists what is needed.

---

## Security checklist

Before making a deployment public:

- [ ] `JWT_SECRET` in `.env.demo` is a random 32+ character string (auto-generated by `--demo` if not set)
- [ ] `CERT_DIR` in `.env.demo` points to a directory with valid TLS certs (`server.crt`, `server.key`, `server-ca.crt`)
- [ ] `RESEND_API_KEY` (or SMTP credentials) set in `.env.demo` if email verification is required
- [ ] `SITE_URL` is `https://your.domain.com` — set automatically by `--demo` from `HOST_FQDN`; verify it is correct
- [ ] Port 8000 (FastAPI) NOT exposed to the internet; all traffic via Apache on port 443
- [ ] Obsidian ports 8860/8861 NOT exposed to the internet (default `127.0.0.1`); if `OBSIDIAN_BIND_ADDR` is widened, `OBSIDIAN_PASSWORD` is set
- [ ] Airflow (8072) and Marquez (3000, 5050, 5051) NOT exposed to the internet (`127.0.0.1` in demo mode); Marquez published only through an authenticated, read-only Apache vhost
- [ ] Router/firewall forwards only 443 (and 80 for ACME) to this host — every quickstart service publishes on all interfaces by default
- [ ] `DEMO_DB_PASSWORD` is in `compose-configs/shared-infra/.env` (the start script generates it); `EGERIA_META_DB_PASSWORD` set in `.env.demo` if changed from its default
- [ ] Egeria data store pre-loaded with Coco Pharmaceuticals data before announcing the demo
- [ ] `ADMIN_BOOTSTRAP_EMAIL` and `ADMIN_BOOTSTRAP_PASSWORD` set in `.env.demo` so admin is created on first startup

---

## Troubleshooting

**"rootlessport cannot expose privileged port 443"** (Podman only) — Rootless Podman cannot bind ports below 1024 without a sysctl change. Either lower the limit (`sudo sysctl -w net.ipv4.ip_unprivileged_port_start=443`) or set `HTTPS_PORT=8443` in `.env.demo` and re-run `./quick-start-local --demo`.

**Login fails with correct credentials / admin account not created** — The `bootstrap_admin()` startup event may have been interrupted by uvicorn's file-watcher reloading the worker process (Podman + `--reload` race condition). Run manually:
```bash
podman exec quickstart-pyegeria-web python3 -c "
import sys; sys.path.insert(0, '/app')
from demo_db import bootstrap_admin; bootstrap_admin()
print('done')
"
```

**All user accounts are gone after restarting / switching container engines** — Docker and Podman store named volumes in separate locations. Switching engines creates a fresh database volume; prior registrations are not migrated. Re-register users and re-run the bootstrap.

**"SSLCertificateFile: file '/etc/ssl/egeria/server.crt' does not exist"** — `CERT_DIR` in `.env.demo` points to an empty or missing directory. Provide real certs at that path, or update `CERT_DIR` in `.env.demo` to the correct directory and restart with `./quick-start-local --demo`.

**"Authentication required" on /egeria-explorer or /portal** — `DEMO_MODE` is true and the session cookie is missing or expired. Visit `/login` to sign in.

**Email verification link not arriving** — Neither `SMTP_HOST` nor `RESEND_API_KEY` is configured. Log into the admin panel and manually verify the account (Users tab), or promote it to admin.

**Admin panel shows "Admin access required"** — The signed-in account has `role=user`. Use the bootstrap env vars and restart the container to auto-create an admin, then log in with those credentials.

**Demo auth tables not found / schema errors** — The `demo_auth` schema has not been created yet. Restart the `quickstart-pyegeria-web` container — `get_engine()` creates the schema and tables on first call.

**Persona picker not appearing** — Either `DEMO_MODE` is false, or a persona was previously selected and stored in `localStorage`. Clear `egeria-persona` (and `egeria-creds`) from browser localStorage, or click **Switch** in the header persona badge.

**Egeria Advisor tile always shows "Not running"** — `GET /api/advisor/status` does a plain `httpx` HEAD against `EGERIA_ADVISOR_URL` from inside the `quickstart-pyegeria-web` container, with no `localhost` → `host.docker.internal` fallback (unlike the older `advisor_running` check in `pyegeria_handler.py`). Two common causes:
  1. Advisor is bound to `127.0.0.1` (the bare `egeria-advisor-web` CLI default) instead of `0.0.0.0` — the container can't reach a loopback-only socket on the host at all, regardless of hostname. Restart Advisor via its `scripts/run_web.sh` (honors `ADVISOR_BIND_HOST=0.0.0.0`).
  2. `EGERIA_ADVISOR_URL` is set to `http://localhost:...` while the container isn't on host networking — point it at `host.docker.internal:<port>` for the container to reach it, or (for a public deployment) at Advisor's public HTTPS URL, which every network hop can resolve.

**Egeria Advisor tile shows "Not configured"** — `EGERIA_ADVISOR_SSO_SECRET` is unset. Set it in `.env.demo` to match Advisor's own `ADVISOR_PORTAL_SECRET` exactly.

**"Ask Advisor" opens a tab that fails to load for remote attendees** — `EGERIA_ADVISOR_URL` is set to `localhost`, which resolves in the *attendee's* browser to their own machine, not the demo host. For any deployment reachable by people other than you on this machine, set `EGERIA_ADVISOR_URL` to Advisor's public HTTPS URL instead.

**"Persona not found" error** — The persona ID sent to `/api/demo/select-persona` does not match any key in `personas.json`. Ensure the frontend is using the correct persona IDs (lowercase, no spaces: `erinoverview`, `peterprofile`, etc.).

**Egeria Explorer shows "Connect" tab with a form in demo mode** — The persona has not been selected yet, or `egeria-creds` was cleared from localStorage. Return to `/portal` and select a persona — Explorer will pick up the credentials automatically.

**Demo reset fails: "Cannot reach Docker daemon"** — `/var/run/docker.sock` is not mounted into the `quickstart-pyegeria-web` container. Check the volume mount in `egeria-quickstart.yaml`.

**No containers start at all / docker compose parse error** — A YAML syntax error in `egeria-quickstart.yaml` prevents `docker compose` from parsing the file, so nothing starts even with `--demo`. Run `docker compose -f compose-configs/egeria-quickstart/egeria-quickstart.yaml config` to identify the offending line. Common cause: a duplicate `environment:` key in a service block.

**Obsidian container not starting / port 8860 unreachable** — Obsidian is started automatically by `quick-start-local` alongside the core services (no separate flag required). If it fails to start, check that the `lscr.io/linuxserver/obsidian:latest` image can be pulled and that ports 8860/8861 are not already in use.

**Obsidian shows black screen / "needs a secure connection"** — This is a browser WebRTC restriction, not a container error. Selkies (the streaming engine) requires a secure context. Use `http://localhost:8860` on the server itself, or through an SSH tunnel from another machine. See [Obsidian browser container](#obsidian-browser-container).

**Obsidian tile shows only GitHub link when I'm local** — `obsidian_vault_url` is not set in the Config tab. Set it to your vault name (e.g. `coco-workbooks`) or a full `obsidian://` URI. Local vs. remote detection is based on `window.location.hostname`; ensure you are accessing the portal via `localhost` or `127.0.0.1`.
