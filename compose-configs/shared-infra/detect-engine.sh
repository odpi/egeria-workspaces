#!/usr/bin/env bash

# 1. Smart Engine Detection
if [[ -z "${CONTAINER_ENGINE:-}" ]]; then
    if command -v podman &> /dev/null && ! docker version 2>&1 | grep -q "Docker Engine"; then
        echo "[Engine] Podman detected as the primary container runtime."
        CONTAINER_ENGINE="podman"
        
        # Auto-detect the active rootless user socket path
        USER_ID=$(id -u)
        if [ -S "/run/user/$USER_ID/podman/podman.sock" ]; then
            export DOCKER_HOST="unix:///run/user/$USER_ID/podman/podman.sock"
        elif [ -S "/run/podman/podman.sock" ]; then
            export DOCKER_HOST="unix:///run/podman/podman.sock"
        fi
    else
        echo "[Engine] Standard Docker Engine detected."
        CONTAINER_ENGINE="docker"
    fi
fi

if [[ -z "${COMPOSE_CMD:-}" ]]; then
    if [[ "$CONTAINER_ENGINE" == "podman" ]]; then
        if command -v podman-compose &> /dev/null; then
            COMPOSE_CMD="podman-compose"
        else
            COMPOSE_CMD="docker compose"
        fi
    else
        COMPOSE_CMD="docker compose"
    fi
fi

export CONTAINER_ENGINE
export COMPOSE_CMD

if [[ "$COMPOSE_CMD" == "podman-compose" ]]; then
    # podman-compose does not support --pull as an argument to build/up
    export COMPOSE_PULL_FLAGS=""
    export COMPOSE_BUILD_PULL_FLAGS=""
else
    # "missing" (not "always") — the CLI --pull flag overrides each service's own
    # pull_policy in the compose file, so "always" here forced a doomed pull attempt
    # on every locally-built image (egeria-quickstart-*/egeria-freshstart-*/
    # egeria-shared-infra-proxy, none of which are published to any registry) on
    # every single run, regardless of pull_policy: never being set on those services.
    # "missing" still lets genuinely registry-hosted images (obsidian, kafka, postgres)
    # pull on a fresh machine where they don't exist yet; it just stops re-checking a
    # registry for images that already exist locally. Run `docker compose pull <service>`
    # manually if you want to force-refresh a published image's :latest tag.
    export COMPOSE_PULL_FLAGS="--pull missing"
    export COMPOSE_BUILD_PULL_FLAGS="--pull"
fi

if [[ "$CONTAINER_ENGINE" == "podman" ]]; then
    # Podman uses .State.Healthcheck.Status, Docker uses .State.Health.Status
    export INSPECT_STATUS_FORMAT='{{if .State.Healthcheck.Status}}{{.State.Healthcheck.Status}}{{else}}{{.State.Status}}{{end}}'
    # podman-compose ignores external: true networks and attaches containers to the default
    # 'podman' bridge instead. Use the default podman network gateway for host resolution.
    GW_IP=$(podman network inspect podman 2>/dev/null | grep '"gateway"' | cut -d'"' -f4 | head -n 1 || true)
    export HOST_GATEWAY_IP="${GW_IP:-10.88.0.1}"
else
    export INSPECT_STATUS_FORMAT='{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}'
    export HOST_GATEWAY_IP="host-gateway"
fi

# How containers reach each other. Plain TCP (Postgres 5442, Kafka 9192, the OpenLineage proxy 6000) uses
# container names on egeria_network, so it does not pass through the host: on Docker Desktop that route is the
# Mac-to-VM network link, which failed under about 1,700 connections (Airflow was ~99% of them). HTTPS to Egeria
# (9443) stays on host.docker.internal, because the certificate names only localhost and host.docker.internal.
# The Egeria platform follows the same rule: its repository database and Kafka endpoints are
# repositoryDatabaseURL and kafkaEndpoint in runtime-volumes/*-platform-data/*.application.properties (and the
# chart's copies, which the chart drift test keeps identical). If shared-infra runs on another machine, set
# SHARED_POSTGRES_HOST, SHARED_KAFKA_INTERNAL and OPENLINEAGE_PROXY_URL to the published-port route (see
# shared-infra/.env.example) and change those two properties.
#
# Host address that published ports bind to. The compose files default to
# 127.0.0.1 so a bare `docker compose up` does not expose Egeria, Kafka and
# Postgres to the whole network. Containers call each other back through
# host.docker.internal: Docker Desktop routes that to the host's loopback, so
# loopback-only ports still answer; native Docker Engine and Podman route it to
# a bridge gateway, which a 127.0.0.1-bound port does not answer, so those
# bind 0.0.0.0. An EGERIA_BIND_IP already in the environment always wins.
if [[ -z "${EGERIA_BIND_IP:-}" ]]; then
    if [[ "$CONTAINER_ENGINE" == "docker" ]] \
        && docker info --format '{{.OperatingSystem}}' 2>/dev/null | grep -q 'Docker Desktop'; then
        EGERIA_BIND_IP="127.0.0.1"
    else
        EGERIA_BIND_IP="0.0.0.0"
    fi
    EGERIA_BIND_IP_AUTO=1
fi
export EGERIA_BIND_IP

# --lan / --demo: publish on every interface so this machine's name and other
# machines can reach the ports. Only replaces the automatic choice above; an
# EGERIA_BIND_IP exported in the shell still wins (with a warning).
# Usage: egeria_widen_bind <script-name>
egeria_widen_bind() {
    if [[ "${EGERIA_BIND_IP_AUTO:-0}" -eq 1 ]]; then
        export EGERIA_BIND_IP="0.0.0.0"
    elif [[ "$EGERIA_BIND_IP" != "0.0.0.0" ]]; then
        echo "[$1] WARNING: EGERIA_BIND_IP=${EGERIA_BIND_IP} is exported in your shell, so it is kept; other machines may not reach these ports." >&2
    fi
    egeria_resolve_bind_ip6
}

# True when this host can accept IPv6 connections at all.
egeria_host_has_ipv6() {
    if [[ "$(uname -s)" == "Linux" ]]; then
        [[ -r /proc/sys/net/ipv6/conf/all/disable_ipv6 ]] \
            && [[ "$(cat /proc/sys/net/ipv6/conf/all/disable_ipv6)" == "0" ]]
    else
        return 0
    fi
}

# IPv6 companion to a widened EGERIA_BIND_IP. A port published on 0.0.0.0
# answers on IPv4 only, but a host name such as <machine>.local usually
# resolves to IPv6 addresses as well, and a browser that picks one of those is
# refused -- it shows up as an intermittent "network error" on some requests.
# When ports are published on every IPv4 interface, EGERIA_BIND_IP6 is set to
# "::" and the start scripts add the stack's *-ipv6.yaml overlay, which
# publishes the browser-facing ports a second time on IPv6. It stays empty (no
# overlay) for loopback or a specific address, on a host without IPv6, and on
# Podman, where an IPv6 port entry has not been tried. An EGERIA_BIND_IP6
# exported in the shell wins: an address to use it, "none" to switch this off.
egeria_resolve_bind_ip6() {
    if [[ -n "${EGERIA_BIND_IP6:-}" ]]; then
        if [[ "$EGERIA_BIND_IP6" == "none" ]]; then
            EGERIA_BIND_IP6=""
        fi
    elif [[ "${EGERIA_BIND_IP:-}" == "0.0.0.0" && "$CONTAINER_ENGINE" == "docker" ]] \
        && egeria_host_has_ipv6; then
        EGERIA_BIND_IP6="::"
    else
        EGERIA_BIND_IP6=""
    fi
    export EGERIA_BIND_IP6
}

# Text for the "Published ports bind to" messages.
egeria_bind_description() {
    if [[ -n "${EGERIA_BIND_IP6:-}" ]]; then
        echo "${EGERIA_BIND_IP} and [${EGERIA_BIND_IP6}]"
    else
        echo "${EGERIA_BIND_IP}"
    fi
}

# True when published ports answer only on this machine's loopback.
egeria_bind_is_loopback() {
    case "${EGERIA_BIND_IP:-}" in
        127.*|localhost|::1) return 0 ;;
        *) return 1 ;;
    esac
}

# Host name to print in URLs: a loopback-bound port answers on localhost, not on
# HOST_FQDN (which resolves to this machine's network address).
# Usage: egeria_url_host <HOST_FQDN>
egeria_url_host() {
    if egeria_bind_is_loopback; then
        echo "localhost"
    else
        echo "${1:-localhost}"
    fi
}

if [[ "$CONTAINER_ENGINE" == "podman" && -n "${DOCKER_HOST:-}" ]]; then
    echo "[Engine] Directing API traffic to: $DOCKER_HOST"
fi

# Helper to prepare a directory with proper permissions for containers
# Handles both Docker and Podman (including rootless)
prepare_runtime_dir() {
    local dir="$1"
    mkdir -p "$dir"
    local success=0
    if [[ "$CONTAINER_ENGINE" == "podman" ]]; then
        # In rootless Podman, unshare enters the user namespace where container-owned files are manageable
        $CONTAINER_ENGINE unshare chmod -R a+rwX "$dir" 2>/dev/null || chmod -R a+rwX "$dir" 2>/dev/null || success=1
    else
        chmod -R a+rwX "$dir" 2>/dev/null || success=1
    fi
    if [[ $success -ne 0 ]]; then
         echo "[Engine] Warning: Could not fully set permissions on $dir. If you encounter errors, you may need to use sudo to fix ownership (e.g. sudo chown -R $(id -u):$(id -g) $dir)" >&2
    fi
    return 0
}

# Helper to safely remove a directory that might be owned by a container user
# If deletion fails (e.g. root-owned leftovers from Docker), it attempts to move it aside.
safe_rm_rf() {
    local dir="$1"
    [[ ! -e "$dir" ]] && return 0

    if [[ "$CONTAINER_ENGINE" == "podman" ]]; then
        $CONTAINER_ENGINE unshare rm -rf "$dir" 2>/dev/null || rm -rf "$dir" 2>/dev/null || true
    else
        rm -rf "$dir" 2>/dev/null || true
    fi

    if [[ -e "$dir" ]]; then
        # If it still exists, try moving it aside as a last resort if we have write access to parent
        local parent="$(dirname "$dir")"
        if [[ -w "$parent" ]]; then
            local timestamp=$(date +%Y%m%d%H%M%S)
            local junk="${dir}.root-owned.${timestamp}"
            if mv "$dir" "$junk" 2>/dev/null; then
                echo "[Engine] Warning: Could not delete $dir (likely root-owned). Moved it to $junk to allow progress." >&2
                return 0
            fi
        fi
        echo "[Engine] ERROR: Could not remove $dir. If this was created by a different container engine (e.g. Docker), you must remove it with sudo." >&2
        return 1
    fi
    return 0
}
