#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

REPO_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"

HOST_FQDN="$(hostname -f 2>/dev/null || hostname)"

source "${SCRIPT_DIR}/detect-engine.sh"

read_existing_env() {
  local key="$1" val
  if [[ -f .env ]]; then
    val="$(grep -E "^${key}=" .env | head -n1 | cut -d= -f2- || true)"
    # The alerting values below are written single-quoted so this file stays
    # safe to `source` (ensure-shared-infra.sh does). Strip that quoting on the
    # way back in — otherwise each regeneration would wrap the value in another
    # layer of quotes.
    val="${val%\'}"; val="${val#\'}"
    val="${val%\"}"; val="${val#\"}"
    printf '%s' "$val"
  fi
}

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

SHARED_KAFKA_IMAGE_VAL="${SHARED_KAFKA_IMAGE:-}"
if [[ -z "$SHARED_KAFKA_IMAGE_VAL" ]]; then
  SHARED_KAFKA_IMAGE_VAL="$(read_existing_env SHARED_KAFKA_IMAGE)"
fi
if [[ "$SHARED_KAFKA_IMAGE_VAL" == bitnamilegacy/kafka* || "$SHARED_KAFKA_IMAGE_VAL" == cleanstart/kafka* ]]; then
  SHARED_KAFKA_IMAGE_VAL=""
fi
# Move an existing .env off the Kafka 4.1.1 pin, but only when the value came from .env: its group coordinator
# can stick a __consumer_offsets partition for good (see kafka-entrypoint.sh). A value passed in the environment
# is left alone, so the README's rollback command still works.
KAFKA_4_1_1_DIGEST="sha256:3bfad519feac67e6bd1ae2b18b3e4770cdf2fedf53ecff7b38a520a7c5d77564"
if [[ -z "${SHARED_KAFKA_IMAGE:-}" && "$SHARED_KAFKA_IMAGE_VAL" == *"$KAFKA_4_1_1_DIGEST" ]]; then
  SHARED_KAFKA_IMAGE_VAL=""
fi
if [[ -z "$SHARED_KAFKA_IMAGE_VAL" ]]; then
  # cleanstart/kafka 4.4.0 (multi-arch index), 2026-11-24.
  SHARED_KAFKA_IMAGE_VAL="docker.io/cleanstart/kafka@sha256:84c3c05ef52cf5bca344705224ab20729c26b63f588b1ee7d71eedb57daf1812"
fi

SHARED_POSTGRES_IMAGE_VAL="${SHARED_POSTGRES_IMAGE:-}"
if [[ -z "$SHARED_POSTGRES_IMAGE_VAL" ]]; then
  SHARED_POSTGRES_IMAGE_VAL="$(read_existing_env SHARED_POSTGRES_IMAGE)"
fi
# Migrate away from plain postgres images to pgvector
if [[ "$SHARED_POSTGRES_IMAGE_VAL" == postgres:* || "$SHARED_POSTGRES_IMAGE_VAL" == "postgres@sha256:"* || "$SHARED_POSTGRES_IMAGE_VAL" == "pgvector/pgvector"* ]]; then
  SHARED_POSTGRES_IMAGE_VAL=""
fi
if [[ -z "$SHARED_POSTGRES_IMAGE_VAL" ]]; then
  SHARED_POSTGRES_IMAGE_VAL="docker.io/pgvector/pgvector:pg17"
fi

HARDENED_KAFKA_DATA_DIR_VAL="${HARDENED_KAFKA_DATA_DIR:-}"
if [[ -z "$HARDENED_KAFKA_DATA_DIR_VAL" ]]; then
  HARDENED_KAFKA_DATA_DIR_VAL="$(read_existing_env HARDENED_KAFKA_DATA_DIR)"
fi
if [[ -z "$HARDENED_KAFKA_DATA_DIR_VAL" ]]; then
  HARDENED_KAFKA_DATA_DIR_VAL="${REPO_ROOT}/runtime-volumes/shared-infra-hardened-kafka"
fi

HARDENED_KAFKA_LOG_DIR_VAL="${HARDENED_KAFKA_LOG_DIR:-}"
if [[ -z "$HARDENED_KAFKA_LOG_DIR_VAL" ]]; then
  HARDENED_KAFKA_LOG_DIR_VAL="$(read_existing_env HARDENED_KAFKA_LOG_DIR)"
fi
if [[ -z "$HARDENED_KAFKA_LOG_DIR_VAL" ]]; then
  HARDENED_KAFKA_LOG_DIR_VAL="/var/lib/kafka-data/kraft-logs"
fi

# Alerting credentials for the autoheal service. These have no sensible
# default and are deliberately not generated — they are carried through from
# the environment or from the existing .env so that regenerating this file
# (which happens on every startup) does not silently wipe them. Left empty,
# autoheal still heals; it just logs instead of emailing.
RESEND_API_KEY_VAL="${RESEND_API_KEY:-}"
if [[ -z "$RESEND_API_KEY_VAL" ]]; then
  RESEND_API_KEY_VAL="$(read_existing_env RESEND_API_KEY)"
fi

RESEND_FROM_VAL="${RESEND_FROM:-}"
if [[ -z "$RESEND_FROM_VAL" ]]; then
  RESEND_FROM_VAL="$(read_existing_env RESEND_FROM)"
fi

ALERT_EMAIL_TO_VAL="${ALERT_EMAIL_TO:-}"
if [[ -z "$ALERT_EMAIL_TO_VAL" ]]; then
  ALERT_EMAIL_TO_VAL="$(read_existing_env ALERT_EMAIL_TO)"
fi

# egeria_advisor's password (Trellis). Taken from the environment or the existing
# .env. A random one is generated ONLY for a brand-new install (no shared Postgres
# volume yet): Postgres's init scripts run only then, so a value generated for an
# existing volume would not match the real password. Never a built-in default.
PGVECTOR_PASSWORD_VAL="${PGVECTOR_PASSWORD:-}"
if [[ -z "$PGVECTOR_PASSWORD_VAL" ]]; then
  PGVECTOR_PASSWORD_VAL="$(read_existing_env PGVECTOR_PASSWORD)"
fi
if [[ -z "$PGVECTOR_PASSWORD_VAL" ]] && ! ${CONTAINER_ENGINE:-docker} volume inspect egeria-shared-infra_shared_postgres_data >/dev/null 2>&1; then
  PGVECTOR_PASSWORD_VAL="$(openssl rand -hex 24 2>/dev/null || python3 -c 'import secrets; print(secrets.token_hex(24))')"
  echo "[shared-infra/gen-env.sh] Generated PGVECTOR_PASSWORD for the new egeria_advisor role (in .env; give Trellis the same value)." >&2
fi

# provisioner's password: the Postgres user that Egeria's provisioning services and Airflow's coco_data_hub
# connection sign in with (TR-28). Taken from the environment or the existing .env, and generated when there is
# neither - on an existing install too, because ensure-shared-infra.sh sets the role's password from this value on
# every start (init_egeria_ods.sql), and the start scripts put the same value into the Egeria secrets and the
# Airflow connection. Never a built-in default.
PROVISIONER_PASSWORD_VAL="${PROVISIONER_PASSWORD:-}"
if [[ -z "$PROVISIONER_PASSWORD_VAL" ]]; then
  PROVISIONER_PASSWORD_VAL="$(read_existing_env PROVISIONER_PASSWORD)"
fi
if [[ -z "$PROVISIONER_PASSWORD_VAL" ]]; then
  PROVISIONER_PASSWORD_VAL="$(openssl rand -hex 24 2>/dev/null || python3 -c 'import secrets; print(secrets.token_hex(24))')"
  echo "[shared-infra/gen-env.sh] Generated PROVISIONER_PASSWORD for the provisioner role (in .env)." >&2
fi

# demo_user's password: the Postgres user the Portal keeps its own data with (demo accounts, favorites, feedback), in both
# stacks. Same rules as PROVISIONER_PASSWORD: the environment, then the existing .env, then a new random value, on an
# existing install too. set-demo-db-password.sh sets the role's password from it just before the Portal is recreated,
# and each stack's gen-env.sh copies it into that stack's .env for compose. Never a built-in default.
DEMO_DB_PASSWORD_VAL="${DEMO_DB_PASSWORD:-}"
if [[ -z "$DEMO_DB_PASSWORD_VAL" ]]; then
  DEMO_DB_PASSWORD_VAL="$(read_existing_env DEMO_DB_PASSWORD)"
fi
if [[ -z "$DEMO_DB_PASSWORD_VAL" ]]; then
  DEMO_DB_PASSWORD_VAL="$(openssl rand -hex 24 2>/dev/null || python3 -c 'import secrets; print(secrets.token_hex(24))')"
  echo "[shared-infra/gen-env.sh] Generated DEMO_DB_PASSWORD for the demo_user role (in .env)." >&2
fi
if [[ ! "$DEMO_DB_PASSWORD_VAL" =~ ^[A-Za-z0-9]+$ ]]; then
  echo "[shared-infra/gen-env.sh] STOP: DEMO_DB_PASSWORD may hold letters and digits only (it is written into .env files as it is)." >&2
  exit 1
fi

TMP_ENV=".env.tmp"
cat > "$TMP_ENV" <<EOF
HOST_FQDN=${HOST_FQDN}
KAFKA_CLUSTER_ID=${KAFKA_CLUSTER_ID_VAL}
KAFKA_BOOTSTRAP_SERVERS=egeria-shared-kafka:9192
SHARED_KAFKA_IMAGE=${SHARED_KAFKA_IMAGE_VAL}
SHARED_POSTGRES_IMAGE=${SHARED_POSTGRES_IMAGE_VAL}
HARDENED_KAFKA_DATA_DIR='${HARDENED_KAFKA_DATA_DIR_VAL}'
HARDENED_KAFKA_LOG_DIR='${HARDENED_KAFKA_LOG_DIR_VAL}'
HOST_GATEWAY_IP=${HOST_GATEWAY_IP}
RESEND_API_KEY='${RESEND_API_KEY_VAL}'
RESEND_FROM='${RESEND_FROM_VAL}'
ALERT_EMAIL_TO='${ALERT_EMAIL_TO_VAL}'
PGVECTOR_PASSWORD='${PGVECTOR_PASSWORD_VAL}'
PROVISIONER_PASSWORD='${PROVISIONER_PASSWORD_VAL}'
DEMO_DB_PASSWORD='${DEMO_DB_PASSWORD_VAL}'
EOF
mv -f "$TMP_ENV" .env
# This file can now hold a Resend API key and the egeria_advisor, provisioner and demo_user passwords, so it must not be world-readable.
# The temp file above is created under the caller's umask (typically 0664), so
# the mode has to be set explicitly after the move — same reasoning as
# quick-start-local's `chmod 600` on .env.demo.
chmod 600 .env

echo "[shared-infra/gen-env.sh] Wrote .env with HOST_FQDN=${HOST_FQDN}, KAFKA_CLUSTER_ID=${KAFKA_CLUSTER_ID_VAL}" >&2

