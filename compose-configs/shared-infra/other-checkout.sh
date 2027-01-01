# shellcheck shell=bash
# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the Egeria project.
#
# Sourced by quick-start-local. A machine has one set of a compose project's containers, and compose recreates them when
# they are started from another checkout, because their bind mounts name the checkout's folders. Needs CONTAINER_ENGINE
# (detect-engine.sh). Compose writes both labels used here on every container it makes.

_project_containers() {
  $CONTAINER_ENGINE ps -aq --filter "label=com.docker.compose.project=$1"
}

# other_checkout_of PROJECT COMPOSE_DIR: print the folder PROJECT's containers were made from, when that isn't COMPOSE_DIR
# and it still exists. Prints nothing when there are no containers, they were made from here, or their folder is gone.
other_checkout_of() {
  local id dir
  for id in $(_project_containers "$1"); do
    dir="$($CONTAINER_ENGINE inspect -f '{{index .Config.Labels "com.docker.compose.project.working_dir"}}' "$id" 2>/dev/null || true)"
    if [[ -d "$dir" && ! "$dir" -ef "$2" ]]; then
      echo "$dir"
      return 0
    fi
  done
}

# start_project_containers PROJECT: start the containers that are there, without changing them
start_project_containers() {
  # shellcheck disable=SC2046
  $CONTAINER_ENGINE start $(_project_containers "$1") >/dev/null
}
