#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the ODPi Egeria project.
#
# usage: set-demo-db-password.sh quickstart|freshstart     (the stack being started)
#
# Sets the demo_user role's password from DEMO_DB_PASSWORD in shared-infra/.env (gen-env.sh generates it). The start
# scripts run this just before they recreate the Portal, which is given the same value: until then a running Portal
# still signs in with the value it was started with. If it fails, the start script stops before the Portal is
# recreated, so a Portal is never started with a password the database does not have.
#
# The value is passed to psql by NAME and read there with \getenv, so it is on no command line. Safe to run again.
set -euo pipefail

STACK="${1:-}"
case "$STACK" in
  quickstart) OTHER_CONTAINER=freshstart-pyegeria-web; OTHER_START="./fresh-start-local (or ./fresh-start-multi-host)" ;;
  freshstart) OTHER_CONTAINER=quickstart-pyegeria-web; OTHER_START="./quick-start-local (or ./quick-start-multi-host), with the options you normally use" ;;
  *) echo "usage: $(basename "$0") quickstart|freshstart" >&2; exit 2 ;;
esac

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/detect-engine.sh"

# The one value both stacks use. .env wins over the environment here: gen-env.sh has already written an exported value
# into it, and it is what the Portal is given.
DEMO_DB_PASSWORD="$(grep -E '^DEMO_DB_PASSWORD=' "${SCRIPT_DIR}/.env" 2>/dev/null | head -n1 | cut -d= -f2- || true)"
DEMO_DB_PASSWORD="${DEMO_DB_PASSWORD%\'}"; DEMO_DB_PASSWORD="${DEMO_DB_PASSWORD#\'}"
DEMO_DB_PASSWORD="${DEMO_DB_PASSWORD%\"}"; DEMO_DB_PASSWORD="${DEMO_DB_PASSWORD#\"}"
if [[ -z "$DEMO_DB_PASSWORD" ]]; then
  echo "[shared-infra] STOP: DEMO_DB_PASSWORD is not set in compose-configs/shared-infra/.env. Run compose-configs/shared-infra/gen-env.sh, then start again." >&2
  exit 1
fi
export DEMO_DB_PASSWORD

_set_password() {
  $CONTAINER_ENGINE exec -i -e PGOPTIONS="-c client_min_messages=warning" -e DEMO_DB_PASSWORD egeria-shared-postgres \
    psql -p 5442 -U postgres -d postgres -X -q -v ON_ERROR_STOP=1 >/dev/null <<'SQL'
\getenv demo_password DEMO_DB_PASSWORD
SELECT NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'demo_user') AS need_role \gset
\if :need_role
    CREATE ROLE demo_user WITH LOGIN;
\endif
-- psql puts the value into the statement text on the client side, so keep this statement out of the server's log and
-- out of pg_stat_statements' query-text file. A dotted name is accepted even when that extension is not loaded.
SET log_statement = 'none';
SET log_min_duration_statement = -1;
SET log_min_duration_sample = -1;
SET log_transaction_sample_rate = 0;
SET log_min_error_statement = 'panic';
SET pg_stat_statements.track_utility = off;
ALTER ROLE demo_user WITH PASSWORD :'demo_password';
SQL
}

_attempts="${DEMO_DB_PASSWORD_ATTEMPTS:-5}"
for (( _i=1; _i<=_attempts; _i++ )); do
  if _set_password; then
    echo "[shared-infra] The demo database login has the password in shared-infra/.env (not shown)."
    break
  fi
  if (( _i == _attempts )); then
    echo "[shared-infra] STOP: could not set the demo database login's password (see the error above)." >&2
    echo "[shared-infra]   The Portal has not been recreated. Fix the error and run the start script again." >&2
    exit 1
  fi
  sleep 2
done

# The login is shared, and a running container keeps the value it was created with.
_other_env="$($CONTAINER_ENGINE inspect -f '{{if .State.Running}}{{range .Config.Env}}{{println .}}{{end}}{{end}}' "$OTHER_CONTAINER" 2>/dev/null || true)"
# Compared in bash: a grep for it would put the value on a command line.
if [[ -n "$_other_env" && $'\n'"$_other_env"$'\n' != *$'\n'"DEMO_DB_PASSWORD=${DEMO_DB_PASSWORD}"$'\n'* ]]; then
  echo "[shared-infra] NOTE: ${OTHER_CONTAINER} is also running, with an earlier password for the demo database login." >&2
  echo "[shared-infra]   Its new database connections fail until you run its own start script: ${OTHER_START}." >&2
fi
