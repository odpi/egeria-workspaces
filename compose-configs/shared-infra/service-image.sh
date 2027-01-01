# shellcheck shell=bash
# Make sure a stack service's image is built from this checkout before the stack starts.
# Sourced by quick-start-local and fresh-start-local, which set, before calling it:
#   SERVICE_IMAGE_LOG       the log prefix, e.g. "[quick-start-local]"
#   SERVICE_IMAGE_COMPOSE   array: the compose project and file, e.g. (-p egeria-quickstart -f egeria-quickstart.yaml)
#   NO_BUILD                1 for --no-build: reuse an existing local image, as these scripts used to
# and, from detect-engine.sh and compose-build-flags.sh: CONTAINER_ENGINE, COMPOSE_CMD, COMPOSE_BUILD_FLAGS.
#
# Every run does a cached build of each service it starts. Docker's layer cache makes that quick
# when nothing changed, and it means a checkout's Dockerfile changes (a new Egeria pin, a new
# pyegeria floor) reach the running stack. Before, an existing local image with the same name was
# used as it was, so a machine that already had one kept running it after an update.

service_image_exists() {
  $CONTAINER_ENGINE image inspect "$1" >/dev/null 2>&1
}

# services_without_image SERVICE IMAGE [SERVICE IMAGE ...]: print each service whose image isn't on this machine
services_without_image() {
  while [[ $# -ge 2 ]]; do
    service_image_exists "$2" || echo "$1"
    shift 2
  done
}

# pyegeria_in_image IMAGE: print the version of the pyegeria installed in an image, or nothing when it can't be read
pyegeria_in_image() {
  $CONTAINER_ENGINE run --rm --pull=never --network none --entrypoint python "$1" \
    -c 'from importlib.metadata import version; print(version("pyegeria"))' </dev/null 2>/dev/null | tail -n 1 || true
}

# version_at_least VERSION X.Y.Z: a development version of X.Y.Z counts as X.Y.Z. False when VERSION can't be read.
version_at_least() {
  local have want i
  [[ "$1" =~ ^([0-9]+)\.([0-9]+)(\.([0-9]+))?([^0-9].*)?$ ]] || return 1
  have=("${BASH_REMATCH[1]}" "${BASH_REMATCH[2]}" "${BASH_REMATCH[4]:-0}")
  IFS=. read -r -a want <<< "$2"
  for i in 0 1 2; do
    if (( 10#${have[i]} != 10#${want[i]} )); then
      (( 10#${have[i]} > 10#${want[i]} ))
      return
    fi
  done
}

# ensure_service_image SERVICE IMAGE [REQUIRED=1] [FORCE_REBUILD=0] [BUILT_ABOVE=0]
#   REQUIRED       1: a failure stops the start (returns 1); 0: it warns, then returns 0 and the
#                  existing image starts, or returns 2 when there is no image to start
#   FORCE_REBUILD  1: build with --pull too (--refresh-platform)
#   BUILT_ABOVE    1: the caller has just built this image itself (the pyegeria layer, with its
#                  version arguments), or chose to keep the existing one (--no-refresh-pyegeria);
#                  a second build here, without those arguments, would undo that
ensure_service_image() {
  local service_name="$1"
  local image_ref="$2"
  local required="${3:-1}"
  local force_rebuild="${4:-0}"
  local built_above="${5:-0}"

  if [[ "$force_rebuild" -eq 0 ]] && service_image_exists "$image_ref"; then
    if [[ "${NO_BUILD:-0}" -eq 1 ]]; then
      echo "${SERVICE_IMAGE_LOG} --no-build: using the existing local image for ${service_name}: ${image_ref}"
      return 0
    fi
    if [[ "$built_above" -eq 1 ]]; then
      echo "${SERVICE_IMAGE_LOG} ${service_name}: image already settled above (${image_ref})"
      return 0
    fi
    # A cached build: no --pull (base images are pinned by digest, and this keeps an unchanged
    # run quick and offline), but NO_CACHE=1 still means no cache.
    local cached_flags=() flag
    for flag in ${COMPOSE_BUILD_FLAGS[@]+"${COMPOSE_BUILD_FLAGS[@]}"}; do
      [[ "$flag" == "--pull" ]] || cached_flags+=("$flag")
    done
    echo "${SERVICE_IMAGE_LOG} Building ${service_name} (${image_ref}) from this checkout (cached)..."
    if $COMPOSE_CMD "${SERVICE_IMAGE_COMPOSE[@]}" build ${cached_flags[@]+"${cached_flags[@]}"} "$service_name"; then
      return 0
    fi
    if [[ "$required" -eq 1 ]]; then
      echo "${SERVICE_IMAGE_LOG} ERROR: building required service '${service_name}' failed. Starting the old local image (${image_ref}) instead could run an older version than this checkout; fix the build, or run with --no-build to use it knowingly." >&2
      return 1
    fi
    echo "${SERVICE_IMAGE_LOG} WARNING: building optional service '${service_name}' failed; starting the existing local image (${image_ref}), which may be older than this checkout."
    return 0
  fi

  if [[ "$force_rebuild" -eq 1 ]]; then
    echo "${SERVICE_IMAGE_LOG} Refreshing ${service_name} image (${image_ref}) to pull latest base image..."
  else
    echo "${SERVICE_IMAGE_LOG} Local image missing for ${service_name} (${image_ref}); attempting build..."
  fi
  if ! $COMPOSE_CMD "${SERVICE_IMAGE_COMPOSE[@]}" build ${COMPOSE_BUILD_FLAGS[@]+"${COMPOSE_BUILD_FLAGS[@]}"} "$service_name"; then
    echo "${SERVICE_IMAGE_LOG} Pull-enabled build failed for ${service_name}; retrying without pull..."
    if ! $COMPOSE_CMD "${SERVICE_IMAGE_COMPOSE[@]}" build "$service_name"; then
      if [[ "$required" -eq 1 ]]; then
        echo "${SERVICE_IMAGE_LOG} ERROR: unable to build required service '${service_name}' and no local image exists (${image_ref})." >&2
        return 1
      fi
      echo "${SERVICE_IMAGE_LOG} WARNING: unable to build optional service '${service_name}'."
      return 2
    fi
  fi

  if service_image_exists "$image_ref"; then
    return 0
  fi

  if [[ "$required" -eq 1 ]]; then
    echo "${SERVICE_IMAGE_LOG} ERROR: build finished but local image still not found for ${service_name} (${image_ref})." >&2
    return 1
  fi

  return 2
}
