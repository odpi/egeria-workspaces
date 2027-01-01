# Quickstart — Local Setup

Local mode runs the full Quickstart stack on your own machine for personal exploration and development. There is no user registration — you access all tools directly.

---

## Prerequisites

- Docker Desktop (Mac/Windows) or Docker Engine + Compose (Linux), or Podman with podman-compose
- 8 GB RAM allocated to the container engine (16 GB recommended)
- These ports free on your machine:

  | For | Ports |
  |---|---|
  | Portal | 8843, 8885, 8800 |
  | Egeria | 9443, 5005 |
  | Jupyter | 8888, 8889 |
  | My Egeria | 8820 |
  | Obsidian | 8860, 8861 |
  | Shared services: PostgreSQL, Kafka, proxy, Kroki | 5442, 9192–9194, 6000–6002 |
  | Unity Catalog, which starts by default | 8087, 8187, 3010, 3020 |
  | Airflow and Marquez, if you start them | 8072, 3000, 5050, 5051 |

---

## Start the stack

On Linux with the `ufw` firewall active, first [let the containers reach this machine](https://github.com/odpi/egeria-workspaces#linux-with-the-ufw-firewall).

From the repository root:

```bash
./quick-start-local
```

On Docker Desktop the stack answers on `localhost` only: its ports are bound to `127.0.0.1`, so they aren't exposed to your network. To open it by your machine's name, or from another machine, run `./quick-start-local --lan` instead. This binds every interface, so use it on a trusted network.

The script handles everything:
- Detects your container engine (Docker or Podman)
- Generates `compose-configs/egeria-quickstart/.env` with your hostname and Kafka config
- Generates `exchange-quickstart/config/config_workspaces.json` from the template (sets hostnames and service names for Jupyter / pyegeria)
- Seeds Obsidian vault config on first run
- Starts Egeria, pyegeria-web, Jupyter, Apache, and Obsidian
- Waits until the Egeria platform answers, typically 2–5 minutes

Then allow about 4 more minutes for Egeria's servers to start.

Open the portal at **https://\<your-hostname\>:8843** or **https://localhost:8843** (self-signed by default — accept the browser warning once; see [`docs/SECURITY-CONFIGURATION.md`](https://github.com/odpi/egeria-workspaces/blob/main/docs/SECURITY-CONFIGURATION.md) at the repo root for using a real certificate). The plain-HTTP port (8885) 301-redirects to the HTTPS one.

### Load the Coco workbooks

Open **Admin** in the Portal and use its **Data Initialization** tab. Load the Coco sets in the order that the tab lists them, which isn't the order of their numbers: 0 (Data Governance Program), 6 (Data Privacy), 1 (Data Field Naming), 1 (Data Hub), then the rest.

The Data Hub set (1) and the clinical trials notebook also need Airflow and Marquez, which don't start by default:

```bash
./quick-start-local --with-airflow-marquez
```

Airflow is then at `http://localhost:8072` and Marquez at `http://localhost:3000`.

### My Egeria opens as one person

My Egeria opens as Peter Profile, not as the persona you picked in the Portal. To act as someone else, use **Change User** there.

### Stop the stack

```bash
docker compose -p egeria-quickstart stop
```

Your data is kept, and `./quick-start-local` starts it again. The [README](https://github.com/odpi/egeria-workspaces#stop-it) also says how to stop the shared services.

---

## Accessing from a non-localhost hostname

If you open the portal via a hostname (e.g. `https://myserver.local:8843`) rather than `localhost`, you need to set `SITE_URL` so the myEgeria service emits the right WebSocket origin:

```bash
# compose-configs/egeria-quickstart/.env.ssl — NOT .env, which is regenerated on every run
SITE_URL=https://myserver.local:8843
```

Without this, `textual-serve` emits `localhost` WebSocket URLs that the browser blocks, causing the myEgeria page to appear blank. The fallback is `https://localhost:8843`, so no change is needed for single-machine local access.

---

## Configuration files

| File | Purpose |
|------|---------|
| `compose-configs/egeria-quickstart/.env` | Rewritten on every run. The settings you add that `egeria-quickstart.yaml` reads are kept; do not commit it |
| `compose-configs/egeria-quickstart/.env.example` | Documents all available variables |
| `exchange-quickstart/config/config_workspaces.json` | Generated on every run — pyegeria / Jupyter config with your hostname |
| `exchange-quickstart/config/config_workspaces.json.template` | Tracked template with `localhost` placeholders — edit this to change defaults |

To change a persistent default (e.g. `console_width`, Egeria paths, logging), edit the `.template` file. The runtime `config_workspaces.json` is regenerated fresh on each startup.

### The user directory and secrets

| File | Purpose |
|------|---------|
| `compose-configs/egeria-quickstart/secrets/*.omsecrets` | Tracked templates: the Coco user directory (users, groups, governance zones and their access lists) and server credentials |
| `runtime-volumes/quickstart-platform-data/secrets/*.omsecrets` | What the Egeria platform actually reads (`/deployments/secrets`) |

**`quick-start-local` and `quick-start-multi-host` keep the accounts in Quickstart's user directory, and add the new ones that a release brings.** A password you change is kept at the next start. A change that a release makes to an account you already have does not arrive by itself. To have the shipped user directory again, delete the runtime copy and run the script: your own accounts and changed passwords are then gone.

**The other templates are written over their runtime copies on every run**, so change the template, not the copy. Any other file in the runtime folder is kept. To pick up a template change, run `./quick-start-local` and then `docker restart quickstart-egeria-main`. Restarting the platform interrupts anyone using Egeria for about a minute, so warn other users first.

### The Portal's Egeria password

The Portal (`pyegeria-web`) and `my-profile` sign in to Egeria with `QUICKSTART_PERSONA_PASSWORD` from `compose-configs/egeria-quickstart/.env`. There is no built-in default: without it, `docker compose` refuses to start, and the Portal never falls back to a well-known password.

`./quick-start-local` takes care of it. An exported `QUICKSTART_PERSONA_PASSWORD` wins and is written to `.env`. Otherwise the value already in `.env` is kept. Otherwise the Coco demo persona password is written, because the quickstart is the Coco demo and its personas share one password. The value is never printed, and `.env` is written with mode 600.

To use a different password, change it **together with the user directory**: the personas (`PyegeriaWebHandler/personas.json`) and the `.omsecrets` files above. Then export it, or set it in `.env`, before `./quick-start-local`. Use **letters and digits only**: `.env` is written unquoted and `docker compose` reads `$`, quotes, spaces and `#` specially, so any of them would reach the Portal as a different password. `./quick-start-local` warns if the password has any other character, without showing it.

**Upgrading (6.3):** if you start the stack with plain `docker compose` rather than `./quick-start-local`, add `QUICKSTART_PERSONA_PASSWORD` to `.env` first. Running `./quick-start-local` once writes it for you.

---

## Key differences from demo mode

| Feature | Local | Demo |
|---|---|---|
| User registration / login | No — open access | Yes — email + password |
| HTTPS / TLS | Yes — port 8843, self-signed certificate by default | Yes — port 443, with your certificate |
| Persona selection | Stored in browser (localStorage) | Stored per account |
| Admin panel | `/admin`, to load content (Data Initialization) | `/admin`, also for accounts |
| Email notifications | Not needed | Requires Resend API key |

---

## Updating to the latest version

To pull the latest egeria-workspaces, rebuild all images, and restart cleanly:

```bash
./refresh-local
```

This stops the running stack, removes locally-built images, runs `git pull`, then calls `quick-start-local` to rebuild and restart. Options:

```bash
./refresh-local --demo           # Refresh and restart in demo mode (auth, HTTPS)
./refresh-local --no-freshstart  # Skip the freshstart stack
./refresh-local --infra          # Also cycle Kafka / Postgres / proxy
./refresh-local --no-pull        # Skip git pull (rebuild from current local code)
```

---

## Useful flags

```bash
./quick-start-local --demo             # Enable demo mode (auth, HTTPS, SSL certs)
./quick-start-local --refresh-platform # Force pull of latest Egeria base image
./quick-start-local --no-build         # Start the images already here (default: a cached build of each, every run)
./quick-start-local --pyegeria-version 6.4.0  # Pin pyegeria (default: latest from PyPI every run); `latest` clears
./quick-start-local --no-refresh-pyegeria      # Keep the pyegeria already in the images (e.g. offline)
./quick-start-local --help
```
