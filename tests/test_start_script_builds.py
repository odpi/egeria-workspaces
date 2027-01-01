"""quick-start-local and fresh-start-local build each service's image on every run.

Before, an existing local image with the same name was started as it was, so a machine that already
had one kept running it after the checkout moved to a new Egeria pin or pyegeria floor. Now
compose-configs/shared-infra/service-image.sh does a cached build of every service a run starts;
--no-build keeps the old behaviour.

The function is run in bash with stand-ins for the container engine and compose, which log their
calls; no container engine is needed.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SHARED = ROOT / "compose-configs" / "shared-infra" / "service-image.sh"
SCRIPTS = {"quick-start-local": ("pyegeria-web", "jupyter-hub", "my-profile"),
           "fresh-start-local": ("freshstart-pyegeria-web", "freshstart-jupyter-hub")}

pytestmark = pytest.mark.skipif(shutil.which("bash") is None, reason="bash is not available")


def _run(tmp_path: Path, call: str, *, existing=(), no_build=0, build_flags="--pull", compose_fails=False):
    """Run `call` after sourcing the shared file; return (exit code, output, compose calls)."""
    log = tmp_path / "compose.log"
    engine = tmp_path / "engine"
    engine.write_text('#!/usr/bin/env bash\n'
                      '[[ "$1 $2" == "image inspect" ]] || exit 3\n'
                      'for i in $EXISTING; do [[ "$i" == "$3" ]] && exit 0; done\nexit 1\n')
    compose = tmp_path / "compose"
    compose.write_text(f'#!/usr/bin/env bash\necho "$*" >> "{log}"\n'
                       + ("exit 1\n" if compose_fails else "exit 0\n"))
    for f in (engine, compose):
        f.chmod(0o755)
    script = (f'set -u\nsource "{SHARED}"\n'
              f'CONTAINER_ENGINE="{engine}"\nCOMPOSE_CMD="{compose}"\n'
              f'COMPOSE_BUILD_FLAGS=({build_flags})\nNO_BUILD={no_build}\n'
              'SERVICE_IMAGE_LOG="[test]"\nSERVICE_IMAGE_COMPOSE=(-p proj -f stack.yaml)\n'
              f'{call}\necho "rc=$?"\n')
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "EXISTING": " ".join(existing)}
    r = subprocess.run(["bash", "-c", script], capture_output=True, text=True, env=env, timeout=30)
    calls = log.read_text().splitlines() if log.exists() else []
    rc = int(re.search(r"rc=(\d+)", r.stdout).group(1))
    return rc, r.stdout + r.stderr, calls


def test_an_existing_image_gets_a_cached_build(tmp_path):
    rc, out, calls = _run(tmp_path, "ensure_service_image egeria-main img:local 1", existing=["img:local"])
    assert rc == 0
    assert calls == ["-p proj -f stack.yaml build egeria-main"]       # cached: no --pull
    assert "from this checkout (cached)" in out


def test_no_build_reuses_an_existing_image(tmp_path):
    rc, out, calls = _run(tmp_path, "ensure_service_image egeria-main img:local 1",
                          existing=["img:local"], no_build=1)
    assert rc == 0 and calls == []
    assert "--no-build: using the existing local image" in out


def test_no_build_still_builds_a_missing_image(tmp_path):
    rc, _, calls = _run(tmp_path, "ensure_service_image egeria-main img:local 0", no_build=1)
    assert calls == ["-p proj -f stack.yaml build --pull egeria-main"]


def test_an_image_built_above_is_not_built_again(tmp_path):
    rc, _, calls = _run(tmp_path, "ensure_service_image pyegeria-web web:latest 1 0 1", existing=["web:latest"])
    assert rc == 0 and calls == []


def test_a_missing_image_is_built_with_pull(tmp_path):
    rc, _, calls = _run(tmp_path, "ensure_service_image egeria-main img:local 0")
    assert calls == ["-p proj -f stack.yaml build --pull egeria-main"]


def test_refresh_platform_builds_with_pull_even_when_the_image_exists(tmp_path):
    rc, _, calls = _run(tmp_path, "ensure_service_image egeria-main img:local 1 1", existing=["img:local"])
    assert rc == 0 and calls == ["-p proj -f stack.yaml build --pull egeria-main"]


def test_no_cache_is_kept_in_the_cached_build(tmp_path):
    rc, _, calls = _run(tmp_path, "ensure_service_image egeria-main img:local 1",
                        existing=["img:local"], build_flags="--pull --no-cache")
    assert calls == ["-p proj -f stack.yaml build --no-cache egeria-main"]


def test_a_failed_build_stops_a_required_service_and_warns_for_an_optional_one(tmp_path):
    rc, out, _ = _run(tmp_path, "ensure_service_image egeria-main img:local 1",
                      existing=["img:local"], compose_fails=True)
    assert rc == 1 and "ERROR: building required service 'egeria-main' failed" in out
    rc, out, _ = _run(tmp_path, "ensure_service_image apache-web web:latest 0",
                      existing=["web:latest"], compose_fails=True)
    assert rc == 0 and "WARNING: building optional service 'apache-web' failed" in out


@pytest.mark.parametrize("name", SCRIPTS)
def test_the_start_scripts_use_the_shared_function_and_offer_no_build(name):
    text = (ROOT / name).read_text()
    assert 'source "$REPO_ROOT/compose-configs/shared-infra/service-image.sh"' in text
    assert "ensure_service_image() {" not in text            # one copy, in the shared file
    assert re.search(r"^\s+--no-build\)\n\s+NO_BUILD=1$", text, re.M)
    assert re.search(r"^  --no-build\s", text, re.M)         # in the help text
    for service in SCRIPTS[name]:                            # the pyegeria images keep their version arguments
        assert re.search(rf"^\s+ensure_service_image {re.escape(service)} \S+ 1 0 1$", text, re.M), service


@pytest.mark.parametrize("no_cache, expected", [("", ""), ("0", ""), ("1", "--no-cache "), ("yes", "--no-cache ")])
@pytest.mark.parametrize("name", SCRIPTS)
def test_no_cache_reaches_the_pyegeria_images(name, no_cache, expected, tmp_path):
    """The pyegeria images have a build of their own in the start scripts; NO_CACHE=1 must reach it too."""
    text = (ROOT / name).read_text()
    block = re.search(r'  if \[\[ \$\{#PYEGERIA_BUILD_ARGS\[@\]\} -gt 0 \]\]; then\n.*?\n  fi\n', text, re.S).group(0)
    log = tmp_path / "compose.log"
    compose = tmp_path / "compose"
    compose.write_text(f'#!/usr/bin/env bash\necho "$*" >> "{log}"\n')
    compose.chmod(0o755)
    flags = ROOT / "compose-configs" / "shared-infra" / "compose-build-flags.sh"
    done = subprocess.run(["bash", "-c", f'set -euo pipefail\nsource "{flags}"\nCOMPOSE_CMD="{compose}"\nCOMPOSE_FILES=(-f a.yaml)\n'
                                         f'PYEGERIA_BUILD_ARGS=(--build-arg X=1)\nPYEGERIA_SERVICES=({" ".join(SCRIPTS[name])})\n{block}'],
                          capture_output=True, text=True, timeout=30,
                          env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "NO_CACHE": no_cache, "COMPOSE_BUILD_PULL_FLAGS": "--pull"})
    assert done.returncode == 0, done.stderr
    calls = log.read_text().splitlines()
    assert len(calls) == 1 and f"build {expected}--build-arg X=1 {' '.join(SCRIPTS[name])}" in calls[0]


@pytest.mark.parametrize("options, missing, looked_up, built", [
    ("", [], True, "all"),                                                  # a plain start: the latest pyegeria in all of them
    ("NO_BUILD=1", [], False, []),
    ("NO_BUILD=1", ["last"], True, ["last"]),                               # with the version arguments, so a pin holds
    ("NO_BUILD=1", ["first", "last"], True, ["first", "last"]),
    ("NO_BUILD=1 PYEGERIA_VERSION_REQUEST=6.4.0", [], True, "all"),         # asked for
    ("NO_BUILD=1 REFRESH_PYEGERIA=force", [], True, "all"),
    ("NO_BUILD=1 REFRESH_PYEGERIA=skip", ["last"], False, []),              # ensure_service_image builds the missing one
])
@pytest.mark.parametrize("name", SCRIPTS)
def test_no_build_builds_only_a_missing_pyegeria_image(name, options, missing, looked_up, built, tmp_path):
    text = (ROOT / name).read_text()
    start = text.index("  PYEGERIA_SERVICES=(")
    block = text[start:text.index("\n  fi\n", text.index("PYEGERIA_BUILD_ARGS[@]} -gt 0", start)) + 6]
    services = SCRIPTS[name]
    images = dict(re.findall(r"^\s+ensure_service_image (\S+) (\S+) 1 0 1$", text, re.M))
    pick = {"first": services[0], "last": services[-1]}
    missing = [pick[m] for m in missing]
    log = tmp_path / "calls.log"
    for tool, body in (("engine", 'for i in $EXISTING; do [[ "$i" == "$3" ]] && exit 0; done\nexit 1'), ("compose", f'echo "$*" >> "{log}"')):
        (tmp_path / tool).write_text(f"#!/usr/bin/env bash\n{body}\n")
        (tmp_path / tool).chmod(0o755)
    settings = f"NO_BUILD=0 REFRESH_PYEGERIA=default PYEGERIA_VERSION_REQUEST= {options}".replace(" ", "\n")
    stand_in = ('resolve_pyegeria_build_args() { PYEGERIA_BUILD_ARGS=(); echo LOOKED_UP; '
                '[[ "$3" == skip ]] || PYEGERIA_BUILD_ARGS=(--build-arg X=1); }')
    done = subprocess.run(["bash", "-euo", "pipefail", "-c",
                           f'source "{SHARED}"\nREPO_ROOT=x\nCONTAINER_ENGINE="{tmp_path}/engine"\nCOMPOSE_CMD="{tmp_path}/compose"\n'
                           f'COMPOSE_FILES=(-f a.yaml)\nCOMPOSE_NO_CACHE_FLAGS=()\n{settings}\n{stand_in}\n{block}'],
                          capture_output=True, text=True, timeout=30,
                          env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"),
                               "EXISTING": " ".join(images[s] for s in services if s not in missing)})
    assert done.returncode == 0, done.stderr
    calls = log.read_text().splitlines() if log.exists() else []
    wanted = services if built == "all" else [pick[b] for b in built]
    assert [c.partition("--build-arg X=1 ")[2].split() for c in calls] == ([list(wanted)] if wanted else [])
    if "skip" not in options:
        assert ("LOOKED_UP" in done.stdout) == looked_up
        assert ("keeping the pyegeria in the existing images" in done.stdout) == (not looked_up)
