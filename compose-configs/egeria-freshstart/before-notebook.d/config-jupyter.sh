#!/bin/bash
#
# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the ODPi Egeria project.
#
# Settings for the notebooks and terminals in Freshstart's Jupyter. The container's start-up sources this file.
# The Egeria addresses, the Kroki address and the site's name are set in egeria-freshstart.yaml. The Pyegeria Publishing
# Root comes from config/config_workspaces.json, because it depends on this machine's name and HTTPS port.
# Quickstart has a file of its own: ../../egeria-quickstart/before-notebook.d/config-jupyter.sh.

export EGERIA_METADATA_STORE='fs-metadata-store'
export EGERIA_VIEW_SERVER='fs-view-server'
export EGERIA_INTEGRATION_DAEMON='fs-integration-daemon'
export EGERIA_KAFKA_ENDPOINT='host.docker.internal:9194'
export EGERIA_JUPYTER='True'
export EGERIA_WIDTH='200'
export EGERIA_HOME_GLOSSARY_GUID=
export EGERIA_GLOSSARY_PATH='/home/jovyan/loading-bay/glossary'
export EGERIA_MERMAID_FOLDER='/home/jovyan/work/mermaid_graphs'
export EGERIA_ROOT_PATH='/home/jovyan'
export DR_EGERIA_INBOX_PATH='loading-bay/dr-egeria-inbox'
export DR_EGERIA_OUTBOX_PATH='distribution-hub/dr-egeria-outbox'
export PYEGERIA_ROOT_PATH='/home/jovyan'
export PYEGERIA_CONFIG_FILE='config_workspaces.json'
export PYEGERIA_CONSOLE_WIDTH=260
export PYEGERIA_CONFIG_DIRECTORY='/home/jovyan/config'

# The Egeria account that notebooks use: JUPYTER_EGERIA_USER and JUPYTER_EGERIA_USER_PASSWORD in
# compose-configs/egeria-freshstart/.env (see Start-Here.md). There is no default.
unset EGERIA_USER EGERIA_USER_PASSWORD
if [[ -n "${JUPYTER_EGERIA_USER:-}" ]]; then
  export EGERIA_USER="$JUPYTER_EGERIA_USER"
  export EGERIA_USER_PASSWORD="${JUPYTER_EGERIA_USER_PASSWORD:-}"
fi
unset JUPYTER_EGERIA_USER JUPYTER_EGERIA_USER_PASSWORD
