#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the Egeria project
#
# Makes this install's own Superset key, once, in docker/.env-local. An existing file is never changed.
set -euo pipefail
out="$(cd "$(dirname "$0")" && pwd)/docker/.env-local"
if [ -e "$out" ]; then
  echo "docker/.env-local already exists; nothing changed."
  exit 0
fi
key="$(openssl rand -base64 42 | tr -d '\n')"
if [ -z "$key" ]; then
  echo "Could not make a key: is openssl installed?" >&2
  exit 1
fi
umask 077
printf 'SUPERSET_SECRET_KEY=%s\n' "$key" > "$out"
echo "Made this install's own Superset key in docker/.env-local."
