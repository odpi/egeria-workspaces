# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the ODPi Egeria project.
"""quick-start-local runs under set -euo pipefail. egeria-watchdog is optional: ensure_service_image returns 2 when its
build fails and there is no existing image, and that used to end the whole start. Now the stack starts without the
watchdog and says so. These run the shared ensure_service_image (compose-configs/shared-infra/service-image.sh, which
quick-start-local sources) and the script's own watchdog block in bash, with the build and the image check stubbed;
nothing is built and no container is touched."""
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = (ROOT / "quick-start-local").read_text(encoding="utf-8")
SERVICE_IMAGE = (ROOT / "compose-configs" / "shared-infra" / "service-image.sh").read_text(encoding="utf-8")


def _function() -> str:
    m = re.search(r"^ensure_service_image\(\) \{\n.*?^\}\n", SERVICE_IMAGE, re.S | re.M)
    assert m, "ensure_service_image not found"
    return m.group(0)


def _watchdog_block() -> str:
    m = re.search(r"^  WATCHDOG_SERVICE=\"egeria-watchdog\"\n.*?^  fi\n", SCRIPT, re.S | re.M)
    assert m, "the optional watchdog block not found"
    return m.group(0)


def _run(build_ok: bool, image_there: bool) -> subprocess.CompletedProcess:
    script = "\n".join([
        "set -euo pipefail",
        f"COMPOSE_CMD={'true' if build_ok else 'false'}",
        'SERVICE_IMAGE_LOG="[quick-start-local]"',
        "SERVICE_IMAGE_COMPOSE=(-p egeria-quickstart -f egeria-quickstart.yaml)",
        f"service_image_exists() {{ return {0 if image_there else 1}; }}",
        _function(), _watchdog_block(),
        'echo "SERVICES=egeria-main obsidian ${WATCHDOG_SERVICE}"',
    ])
    return subprocess.run(["bash", "-c", script], capture_output=True, text=True, timeout=30)


def test_a_failed_watchdog_build_with_no_image_does_not_stop_the_start():
    r = _run(build_ok=False, image_there=False)
    assert r.returncode == 0, r.stderr
    assert "starting without egeria-watchdog" in r.stdout
    assert r.stdout.rstrip().endswith("SERVICES=egeria-main obsidian")


@pytest.mark.parametrize("build_ok,image_there", [(True, False), (False, True)])
def test_a_watchdog_image_that_is_there_starts_with_the_stack(build_ok, image_there):
    # (True, False) still has no image after the build, so it is left out too; only an image that is there starts.
    r = _run(build_ok=build_ok, image_there=image_there)
    assert r.returncode == 0, r.stderr
    if image_there:
        assert r.stdout.rstrip().endswith("SERVICES=egeria-main obsidian egeria-watchdog")


@pytest.mark.parametrize("image_there", [False, True])
def test_an_unset_build_flags_list_does_not_stop_a_build_under_set_u(image_there):
    # compose-build-flags.sh sets COMPOSE_BUILD_FLAGS to an empty array, and an empty array is "unbound variable" under
    # set -u in bash before 4.4 (macOS ships 3.2); left unset here, the stricter case. Both builds read it: the first
    # build of a missing image, and the cached build of one that is there.
    r = _run(build_ok=True, image_there=image_there)
    assert "unbound variable" not in r.stderr and r.returncode == 0


def test_every_start_of_the_core_stack_names_the_watchdog_only_through_the_variable():
    ups = [line for line in SCRIPT.splitlines() if "up -d" in line and "obsidian" in line]
    assert len(ups) == 3
    for line in ups:
        assert "${WATCHDOG_SERVICE}" in line and "egeria-watchdog" not in line
