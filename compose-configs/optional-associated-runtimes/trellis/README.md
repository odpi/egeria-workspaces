<!-- SPDX-License-Identifier: CC-BY-4.0 -->
<!-- Copyright Contributors to the ODPi Egeria project. -->

# Trellis: Resource Explorer and Egeria Advisor (optional runtime)

This runs [Trellis](https://github.com/odpi/egeria-trellis) in containers beside the QuickStart: Resource Explorer on
port 8810 and Egeria Advisor on port 8880. Both are a Tech Preview.

For every setting, the developer setups, and how to check that it works, see the
[full deployment guide](https://github.com/odpi/egeria-trellis/blob/main/docs/deploying-trellis-with-quickstart.md).

## Before you start

- Start the QuickStart first, from the repository root: `./quick-start-local`. It also starts the shared Postgres and
  Kroki that Trellis uses.
- Run every command below from this folder, `compose-configs/optional-associated-runtimes/trellis/`.

## 1. Settings

```bash
cp .env.example .env && chmod 600 .env
```

Fill in the values that have no default. Compose won't start until they are set, and names the one that is missing:

| Setting | Where the value comes from |
|---|---|
| `PGVECTOR_PASSWORD` | copy it from `../../shared-infra/.env` |
| `TRELLIS_JWT_SECRET`, `TRELLIS_DB_CREDENTIAL_KEY` | generate each one once with `openssl rand -hex 32`, and keep it |
| `RE_DAEMON_USER_PASSWORD`, `EA_DAEMON_USER_PASSWORD` | the passwords of the two service accounts, `resourceexplorernpa` and `egeriaadvisornpa`, in the QuickStart's user directory |

Set `GITHUB_TOKEN` too if you will survey GitHub repositories: without one, GitHub's hourly limit is used up by a single
survey. The service accounts belong to the apps. Don't put a person's account there, and never commit `.env`.

## 2. Images

`.env.example` names the published images for this release:

```
ghcr.io/odpi/trellis-resource-explorer:6.4.0
ghcr.io/odpi/trellis-egeria-advisor:6.4.0
```

To build them yourself instead, run `make images` in a Trellis checkout, and remove `TRELLIS_RE_IMAGE` and
`TRELLIS_EA_IMAGE` from `.env`. Compose then uses the images you built, `trellis/resource-explorer:local` and
`trellis/egeria-advisor:local`.

## 3. Start, by kind of machine

The answers come from a model that runs in [Ollama](https://ollama.com). Set `TRELLIS_MODEL_TIER` in `.env` as shown,
then use the command for your machine.

| Your machine | Where Ollama runs | `TRELLIS_MODEL_TIER` | What to expect |
|---|---|---|---|
| A Mac, or any machine where Ollama is already installed | on the machine itself | `demo-gpu` | answers start within seconds |
| Linux with an NVIDIA graphics card | in a container | `demo-gpu` | answers start within seconds |
| Linux with an AMD graphics card (ROCm) | in a container | `demo-gpu` | seconds, up to about 20 on a small built-in graphics chip |
| No graphics card | in a container | `demo-cpu` | several minutes before an answer starts; surveys, publishing and reports are not affected |

**Ollama on the machine itself.** It must listen on every interface (`OLLAMA_HOST=0.0.0.0:11434`), so that the
containers can reach it:

```bash
docker compose -p trellis -f docker-compose.yaml -f docker-compose.ollama-host.yaml --env-file .env up -d
```

**NVIDIA.** This needs the NVIDIA driver, the
[NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html)
and Docker Engine (Docker Desktop for Linux can't see the card):

```bash
docker compose -p trellis -f ../ollama/docker-compose.yaml -f docker-compose.ollama-container.yaml \
  -f docker-compose.ollama-nvidia.yaml -f docker-compose.yaml --env-file .env up -d
```

**AMD.** This needs ROCm on the machine, and your user in its `video` and `render` groups:

```bash
docker compose -p trellis -f ../ollama/docker-compose.yaml -f docker-compose.ollama-container.yaml \
  -f docker-compose.ollama-rocm.yaml -f docker-compose.yaml --env-file .env up -d
```

**No graphics card:**

```bash
docker compose -p trellis -f ../ollama/docker-compose.yaml -f docker-compose.ollama-container.yaml \
  -f docker-compose.yaml --env-file .env up -d
```

Always pass `--env-file .env`: without it, Compose reads the `.env` beside the first file in the command.

## 4. Fetch the model

Ollama starts with no models. One is enough, and it needs about 5 GB of disk and 8 GB of memory:

```bash
docker exec ollama ollama pull llama3.1:8b     # Ollama in a container
ollama pull llama3.1:8b                        # Ollama on the machine itself
```

## 5. Open the apps

- Resource Explorer: `http://localhost:8810`
- Egeria Advisor: `http://localhost:8880`

Sign in with a QuickStart demo user, such as `peterprofile`. To reach the apps from other machines, set
`EGERIA_BIND_IP=0.0.0.0` in `.env` and start them again. That also opens Ollama's port if it runs in a container, so use
it only on a network you trust.

Egeria Advisor needs its knowledge base built once before it can answer. The guide's "Check that it works" section has
the commands, and the app shows them until it is done.

To open the apps from their tiles in the Egeria Portal, set these in `../../egeria-quickstart/.env` and run
`./quick-start-local` again:

```
EGERIA_RESOURCE_EXPLORER_URL=http://<this machine's name>:8810/
EGERIA_ADVISOR_URL=http://<this machine's name>:8880/
EGERIA_ADVISOR_SSO_SECRET=<the same value as ADVISOR_PORTAL_SECRET in this folder's .env>
```

With the same secret on both sides, a tile signs you in to the app. Without it, the app asks you to sign in.

## What is different here

- **Surveys run inside Resource Explorer**, not on Prefect (`PREFECT_ENABLED=false`). The Prefect runtime in
  `../prefect` doesn't have Resource Explorer's code, so it can't run its steps.
- **There is no agent-to-agent service** in this setup.
- **Trellis Studio is not included.** It runs from a Trellis checkout only.
