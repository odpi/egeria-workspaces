#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

HOST_FQDN="$(hostname -f 2>/dev/null || hostname)"

source "${SCRIPT_DIR}/../shared-infra/detect-engine.sh"

EXCHANGE_CONFIG_JSON="../../exchange-freshstart/config/config_workspaces.json"
EXCHANGE_CONFIG_TEMPLATE="${EXCHANGE_CONFIG_JSON}.template"

# HTTPS_PORT for the "Pyegeria Publishing Root" link below. fresh-start-local
# writes .env.ssl (with the effective HTTPS_PORT) before calling this script,
# so read it from there; default to the self-signed default (7843) otherwise.
HTTPS_PORT_VAL=""
[[ -f .env.ssl ]] && HTTPS_PORT_VAL="$(grep -E '^HTTPS_PORT=' .env.ssl | head -n1 | cut -d= -f2- || true)"
[[ -z "$HTTPS_PORT_VAL" ]] && HTTPS_PORT_VAL="7843"

# EGERIA_ORG_NAME: the site's name. The Portal shows it, and new items' qualified names start with it. As the Portal does,
# take it from application.properties first; else an exported value, else the one in .env, which this script rewrites.
_plain() {   # a value as written in .env or application.properties, without its quotes or the comment after it
  local v="$1"
  v="${v#"${v%%[![:space:]]*}"}"
  case "$v" in
    \"*) v="${v#\"}"; v="${v%%\"*}" ;;
    \'*) v="${v#\'}"; v="${v%%\'*}" ;;
    *)   v="${v%%[[:space:]]#*}" ;;
  esac
  printf '%s' "${v%"${v##*[![:space:]]}"}"
}
APP_PROPS="../../runtime-volumes/freshstart-platform-data/freshstart.application.properties"
ORG_NAME=""
[[ -f "$APP_PROPS" ]] && ORG_NAME="$(sed -n 's/^[[:space:]]*platform\.organization\.name[[:space:]]*=//p' "$APP_PROPS" | head -n1)"
ORG_NAME="$(_plain "$ORG_NAME")"
[[ -z "$ORG_NAME" ]] && ORG_NAME="${EGERIA_ORG_NAME:-}"
[[ -z "$ORG_NAME" && -f .env ]] && ORG_NAME="$(_plain "$(sed -n 's/^EGERIA_ORG_NAME=//p' .env | head -n1)")"
if [[ "$ORG_NAME" == *[\"\\\$\`]* ]]; then
  echo "[gen-env.sh] STOP: the organisation name can't contain a double quote, a backslash, a dollar sign or a backtick." >&2
  exit 1
fi

if [[ ! -f "$EXCHANGE_CONFIG_TEMPLATE" ]]; then
  echo "[gen-env.sh] WARNING: template not found at ${EXCHANGE_CONFIG_TEMPLATE}; skipping config generation" >&2
else
  cp "$EXCHANGE_CONFIG_TEMPLATE" "$EXCHANGE_CONFIG_JSON"
  if command -v python3 >/dev/null 2>&1; then
    # Substitute HOST_FQDN for localhost/127.0.0.1 and inject fs-* service names.
    python3 - "$EXCHANGE_CONFIG_JSON" "$HOST_FQDN" "$HTTPS_PORT_VAL" "$ORG_NAME" <<'PY'
import json
import sys

path = sys.argv[1]
host = sys.argv[2]
https_port = sys.argv[3]
org_name = sys.argv[4]

def rewrite(obj):
    if isinstance(obj, dict):
        return {k: rewrite(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [rewrite(v) for v in obj]
    if isinstance(obj, str):
        return obj.replace("127.0.0.1", host).replace("localhost", host)
    return obj

with open(path, "r", encoding="utf-8") as f:
    data = json.load(f)

new_data = rewrite(data)

env = new_data.get("Environment")
if isinstance(env, dict):
    env["Egeria Engine Host"] = "fs-engine-host"
    env["Egeria Integration Daemon"] = "fs-integration-daemon"
    env["Egeria Metadata Store"] = "fs-metadata-store"
    env["Egeria View Server"] = "fs-view-server"
    env["Egeria Platform URL"] = f"https://{host}:8443"
    env["Egeria Integration Daemon URL"] = f"https://{host}:8443"
    env["Egeria View Server URL"] = f"https://{host}:8443"
    env["Egeria Kafka Endpoint"] = "host.docker.internal:9194"
    port_suffix = "" if https_port == "443" else f":{https_port}"
    env["Pyegeria Publishing Root"] = f"https://{host}{port_suffix}/dr-egeria-outbox"
    if org_name:
        env["Organization Name"] = org_name
        new_data["User Profile"]["Egeria Local Qualifier"] = org_name

tmp_path = path + ".tmp"
with open(tmp_path, "w", encoding="utf-8") as f:
    json.dump(new_data, f, indent=2, ensure_ascii=False)
    f.write("\n")

import os
os.replace(tmp_path, path)
PY
  else
    echo "[gen-env.sh] python3 not found; skipping host substitution in ${EXCHANGE_CONFIG_JSON}" >&2
  fi
fi

CONFIG_JSON_RAW=""
if [[ -f "$EXCHANGE_CONFIG_JSON" ]]; then
  if command -v python3 >/dev/null 2>&1; then
    CONFIG_JSON_RAW="$({ python3 -c 'import json; print(json.dumps(json.load(open("'"$EXCHANGE_CONFIG_JSON"'")), separators=(",", ":")))'; })"
  else
    CONFIG_JSON_RAW="$(tr -d '\n\r' < "$EXCHANGE_CONFIG_JSON")"
  fi
fi

CONFIG_JSON_ESCAPED="$(printf '%s' "$CONFIG_JSON_RAW" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g')"

KAFKA_CLUSTER_ID_VAL="${KAFKA_CLUSTER_ID:-}"
if [[ -z "$KAFKA_CLUSTER_ID_VAL" && -f .env ]]; then
  EXISTING_ID="$(grep -E '^KAFKA_CLUSTER_ID=' .env | head -n1 | cut -d= -f2- || true)"
  if [[ -n "$EXISTING_ID" && "$EXISTING_ID" != "<stable-cluster-id>" && "$EXISTING_ID" =~ ^[0-9A-Za-z_.-]+$ ]]; then
    KAFKA_CLUSTER_ID_VAL="$EXISTING_ID"
  fi
fi
if [[ -z "$KAFKA_CLUSTER_ID_VAL" || "$KAFKA_CLUSTER_ID_VAL" == "<stable-cluster-id>" ]]; then
  KAFKA_CLUSTER_ID_VAL="42"
fi

# Determine EGERIA_MEM_LIMIT (freshstart-egeria-main's mem_limit — see
# egeria-freshstart.yaml, mirrored from quickstart). Same priority as
# KAFKA_CLUSTER_ID above: already-exported env var (set by
# ./fresh-start-local --egeria-memory) > existing .env value (so a value set
# once persists across plain re-runs without the flag) > default 6g.
EGERIA_MEM_LIMIT_VAL="${EGERIA_MEM_LIMIT:-}"
if [[ -z "$EGERIA_MEM_LIMIT_VAL" && -f .env ]]; then
  EXISTING_MEM="$(grep -E '^EGERIA_MEM_LIMIT=' .env | head -n1 | cut -d= -f2- || true)"
  if [[ -n "$EXISTING_MEM" ]]; then
    EGERIA_MEM_LIMIT_VAL="$EXISTING_MEM"
  fi
fi
if [[ -z "$EGERIA_MEM_LIMIT_VAL" ]]; then
  EGERIA_MEM_LIMIT_VAL="6g"
fi

# EGERIA_ADMIN_CALLER_PASSWORD (PO-45): the Portal's own Egeria account password. The compose file has no
# default for it, and fresh-start-local NEVER makes one up (freshstart has real users): an exported value
# wins, else the value already in .env is carried over (this script rewrites .env every run, which used to
# drop it), else nothing is written and compose refuses to start until it is set. Never printed.
EGERIA_ADMIN_CALLER_PASSWORD_VAL="${EGERIA_ADMIN_CALLER_PASSWORD:-}"
if [[ -z "$EGERIA_ADMIN_CALLER_PASSWORD_VAL" && -f .env ]]; then
  EGERIA_ADMIN_CALLER_PASSWORD_VAL="$(grep -E '^EGERIA_ADMIN_CALLER_PASSWORD=' .env | head -n1 | cut -d= -f2- || true)"
fi

# DEMO_DB_PASSWORD: the password of the Postgres login the Portal keeps its own data with. Both stacks share the login, so
# there is one value, in shared-infra/.env (shared-infra/gen-env.sh generates it); it is copied here for compose. An
# exported value wins, as there. Without a shared-infra/.env (shared-infra on another machine) this .env's value is kept.
DEMO_DB_PASSWORD_VAL="${DEMO_DB_PASSWORD:-}"
for _demo_db_file in "${SCRIPT_DIR}/../shared-infra/.env" .env; do
  if [[ -z "$DEMO_DB_PASSWORD_VAL" && -f "$_demo_db_file" ]]; then
    DEMO_DB_PASSWORD_VAL="$(grep -E '^DEMO_DB_PASSWORD=' "$_demo_db_file" | head -n1 | cut -d= -f2- || true)"
    DEMO_DB_PASSWORD_VAL="${DEMO_DB_PASSWORD_VAL%\'}"; DEMO_DB_PASSWORD_VAL="${DEMO_DB_PASSWORD_VAL#\'}"
  fi
done

# JWT_SECRET (RK-24b, 2026-11-18): signs the Portal's session cookies. This script rewrites .env every run, which
# used to drop it, so the compose default (a value published in the repo) signed every freshstart's sessions.
# An exported value wins, else the one already in .env is kept, else a random one is generated on this first run.
# The published default is never kept. Never printed.
# PO-46b: the quickstart compose file published a second value; refuse both.
_PUBLIC_JWT_DEFAULTS=("change-me-before-going-public" "change-me-before-going-public-meow")
_is_public_jwt() { local v="$1" p; for p in "${_PUBLIC_JWT_DEFAULTS[@]}"; do [[ "$v" == "$p" ]] && return 0; done; return 1; }
if [[ -n "${JWT_SECRET:-}" ]] && _is_public_jwt "$JWT_SECRET"; then
  # An exported value wins at compose too, so it can't be replaced here: stop rather than start a Portal that
  # refuses every sign-in (read-back M1).
  echo "[gen-env.sh] STOP: the exported JWT_SECRET is a published example value, which anyone could use to forge sessions." >&2
  echo "[gen-env.sh]   Unset it (unset JWT_SECRET) and re-run: a random one is generated into .env and kept." >&2
  exit 1
fi
JWT_SECRET_VAL="${JWT_SECRET:-}"
if [[ -z "$JWT_SECRET_VAL" && -f .env ]]; then
  JWT_SECRET_VAL="$(grep -E '^JWT_SECRET=' .env | head -n1 | cut -d= -f2- || true)"
fi
JWT_SECRET_VAL="${JWT_SECRET_VAL%\"}"; JWT_SECRET_VAL="${JWT_SECRET_VAL#\"}"
if [[ -z "$JWT_SECRET_VAL" ]] || _is_public_jwt "$JWT_SECRET_VAL"; then
  if command -v openssl >/dev/null 2>&1; then
    JWT_SECRET_VAL="$(openssl rand -hex 32)"
  else
    JWT_SECRET_VAL="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
  fi
  echo "[gen-env.sh] JWT_SECRET: generated a new random value into .env (kept on later runs)." >&2
fi

# MCP_ACCESS_TOKEN (PO-79): the token the Portal's MCP endpoints require. It used to be a value published in the compose file, so
# anyone who could reach the port could drive the MCP tools. Same rules as JWT_SECRET: an exported value wins (refused if it is the
# published one), else the one already in .env is kept, else a random one is generated on this first run. Never printed.
_PUBLIC_MCP_TOKENS=("egeria-secret-mcp-token")
_is_public_mcp() { local v="$1" p; for p in "${_PUBLIC_MCP_TOKENS[@]}"; do [[ "$v" == "$p" ]] && return 0; done; return 1; }
if [[ -n "${MCP_ACCESS_TOKEN:-}" ]] && _is_public_mcp "$MCP_ACCESS_TOKEN"; then
  echo "[gen-env.sh] STOP: the exported MCP_ACCESS_TOKEN is a published example value, which anyone could use to drive the MCP tools." >&2
  echo "[gen-env.sh]   Unset it (unset MCP_ACCESS_TOKEN) and re-run: a random one is generated into .env and kept." >&2
  exit 1
fi
MCP_ACCESS_TOKEN_VAL="${MCP_ACCESS_TOKEN:-}"
if [[ -z "$MCP_ACCESS_TOKEN_VAL" && -f .env ]]; then
  MCP_ACCESS_TOKEN_VAL="$(grep -E '^MCP_ACCESS_TOKEN=' .env | head -n1 | cut -d= -f2- || true)"
fi
MCP_ACCESS_TOKEN_VAL="${MCP_ACCESS_TOKEN_VAL%\"}"; MCP_ACCESS_TOKEN_VAL="${MCP_ACCESS_TOKEN_VAL#\"}"
if [[ -z "$MCP_ACCESS_TOKEN_VAL" ]] || _is_public_mcp "$MCP_ACCESS_TOKEN_VAL"; then
  if command -v openssl >/dev/null 2>&1; then
    MCP_ACCESS_TOKEN_VAL="$(openssl rand -hex 32)"
  else
    MCP_ACCESS_TOKEN_VAL="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
  fi
  echo "[gen-env.sh] MCP_ACCESS_TOKEN: generated a new random value into .env (kept on later runs)." >&2
fi

TMP_ENV=".env.tmp"
( umask 077; : > "$TMP_ENV" )
cat > "$TMP_ENV" <<EOF
HOST_FQDN=${HOST_FQDN}
KAFKA_CLUSTER_ID=${KAFKA_CLUSTER_ID_VAL}
KAFKA_BOOTSTRAP_SERVERS=egeria-shared-kafka:9192
HOST_GATEWAY_IP=${HOST_GATEWAY_IP}
EGERIA_MEM_LIMIT=${EGERIA_MEM_LIMIT_VAL}
CONFIG_JSON="${CONFIG_JSON_ESCAPED}"
DEMO_DB_PASSWORD=${DEMO_DB_PASSWORD_VAL}
EOF
[[ -n "$ORG_NAME" ]] && printf 'EGERIA_ORG_NAME="%s"\n' "$ORG_NAME" >> "$TMP_ENV"
printf 'JWT_SECRET=%s\n' "$JWT_SECRET_VAL" >> "$TMP_ENV"
printf 'MCP_ACCESS_TOKEN=%s\n' "$MCP_ACCESS_TOKEN_VAL" >> "$TMP_ENV"
if [[ -n "$EGERIA_ADMIN_CALLER_PASSWORD_VAL" ]]; then
  printf 'EGERIA_ADMIN_CALLER_PASSWORD=%s\n' "$EGERIA_ADMIN_CALLER_PASSWORD_VAL" >> "$TMP_ENV"
else
  echo "[gen-env.sh] WARNING: EGERIA_ADMIN_CALLER_PASSWORD is not set. It is the password of the Egeria account the Portal acts as (EGERIA_ADMIN_CALLER_ID, \"bootstrap\" by default). Add EGERIA_ADMIN_CALLER_PASSWORD=<that password> to compose-configs/egeria-freshstart/.env, or export it; see the freshstart README, \"Required .env settings\"." >&2
fi
# Settings that people put in .env themselves: the compose file reads them, and nothing here or in the start scripts writes
# them. This script rewrites .env, so it carries their lines over as they were written. Never printed.
# tests/test_env_settings_kept.py compares this list with the compose file.
_CARRIED_SETTINGS="EGERIA_ADMIN_CALLER_ID EGERIA_ADVISOR_URL EGERIA_BIND_IP EGERIA_JAVA_OPTS_APPEND EGERIA_LIST_EDITORS JUPYTER_EGERIA_USER JUPYTER_EGERIA_USER_PASSWORD PORTAL_DIAGRAM_RENDERER PORTAL_TRUSTED_PROXIES"
if [[ -f .env ]]; then
  grep -E "^[[:space:]]*(export[[:space:]]+)?(${_CARRIED_SETTINGS// /|})[[:space:]]*=" .env >> "$TMP_ENV" || true
fi
mv -f "$TMP_ENV" .env
chmod 600 .env

echo "[gen-env.sh] Wrote .env with HOST_FQDN=${HOST_FQDN}, KAFKA_CLUSTER_ID=${KAFKA_CLUSTER_ID_VAL}, EGERIA_MEM_LIMIT=${EGERIA_MEM_LIMIT_VAL}" >&2

