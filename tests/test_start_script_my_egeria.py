"""On a demo site, My Egeria needs pyegeria 6.4.1 or later. quick-start-local checks its image before it starts it."""
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = (ROOT / "quick-start-local").read_text()
HELPERS = ROOT / "compose-configs/shared-infra/service-image.sh"
IMAGE = "egeria-quickstart-my-profile:local"
ENV = {"PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin"}

CHECK = SCRIPT[SCRIPT.index('  MY_EGERIA_NEEDS="'):SCRIPT.index("  # Optional: alerts on egeria-main crashing")]
_at = SCRIPT.index('pushd compose-configs/egeria-quickstart >/dev/null\nif [[ "$START_MY_EGERIA"')
START = SCRIPT[_at:SCRIPT.index("popd >/dev/null\n", _at)].split("\n", 1)[1]

ENGINE = """#!/usr/bin/env bash
echo "ENGINE $*" >> "$LOG"
case "$1" in
  run) for a in "$@"; do case "$a" in
         %s) [[ "$IN_IMAGE" != none ]] || { echo "a value in an error" >&2; exit 125; }; echo "$IN_IMAGE"; exit ;;
         sha256:running) echo "$IN_RUNNING"; exit ;;
       esac; done; exit 9 ;;
  inspect) [[ -n "$IN_RUNNING" ]] || exit 1; echo sha256:running ;;
  stop) [[ "${STOP_FAILS:-0}" == 0 ]] ;;
esac
""" % IMAGE


def start(tmp_path, demo, image, running="", engine="docker", pull_fails=False, stop_fails=False):
    """Run the script's own two parts, with the engine and compose stood in for. What it did, and what it said."""
    log, bin_ = tmp_path / "log", tmp_path / "bin"
    bin_.mkdir()
    log.touch()
    for name, text in {engine: ENGINE, "compose": '#!/usr/bin/env bash\necho "COMPOSE $*" >> "$LOG"\n[[ -z "$PULL_FAILS" || "$*" != *"--pull missing"* ]]\n'}.items():
        (bin_ / name).write_text(text)
        (bin_ / name).chmod(0o755)
    done = subprocess.run(["bash", "-euo", "pipefail", "-c", "\n".join([
        f"DEMO_MODE_FLAG={demo}", f"CONTAINER_ENGINE={engine}", "COMPOSE_CMD=compose", "COMPOSE_FILES=(-f a.yaml)", 'COMPOSE_PULL_FLAGS="--pull missing"',
        'timeout() { shift; "$@"; }', "_podman_fix_network() { :; }", "_podman_restart_apache() { :; }", f'source "{HELPERS}"', CHECK, START])],
        capture_output=True, text=True, timeout=30,
        env={"PATH": f"{bin_}:{ENV['PATH']}", "LOG": str(log), "IN_IMAGE": image, "IN_RUNNING": running,
             "PULL_FAILS": "1" if pull_fails else "", "STOP_FAILS": str(int(stop_fails))})
    lines = log.read_text().splitlines()
    return done, sum("up -d" in l and l.endswith("my-profile") for l in lines), sum(l == "ENGINE stop quickstart-my-profile" for l in lines), lines


@pytest.mark.parametrize("engine", ["docker", "podman"])
@pytest.mark.parametrize("image", ["6.4.0", "6.3.20", "5.9", "6.4", "6.4.0.dev9", "none", "", "unknown", "6", "v6.4.1", "1!6.4.1"])
def test_a_demo_does_not_start_an_older_or_unreadable_one(image, engine, tmp_path):
    done, started, stopped, _ = start(tmp_path, 1, image, engine=engine)
    assert done.returncode == 0 and (started, stopped) == (0, 0)
    assert "On a demo site, My Egeria needs pyegeria 6.4.1 or later" in done.stderr
    assert "--demo --pyegeria-version latest" in done.stderr and "a value in an error" not in done.stderr
    assert "Starting my-profile" not in done.stdout


@pytest.mark.parametrize("engine, pull_fails, ups", [("docker", False, 1), ("docker", True, 2), ("podman", False, 1)])
@pytest.mark.parametrize("image", ["6.4.1", "6.4.1.dev0", "6.4.1rc1", "6.4.10", "6.5", "6.10.0", "7.0.0.dev1", "6.4.1+local"])
def test_a_demo_starts_a_new_enough_one(image, engine, pull_fails, ups, tmp_path):
    done, started, stopped, _ = start(tmp_path, 1, image, engine=engine, pull_fails=pull_fails)
    assert done.returncode == 0 and (started, stopped) == (ups, 0) and "needs pyegeria" not in done.stderr


@pytest.mark.parametrize("image, running, starts, stops", [
    ("6.4.0", "6.4.0", 0, 1),      # kept, pinned, or PyPI out of reach
    ("none", "6.4.1", 0, 1),
    ("6.4.1", "6.4.0", 1, 1),      # built just now: the old one doesn't stay until the new one starts
    ("6.4.1", "6.4.1", 1, 0)])
def test_one_that_is_running_is_stopped_when_it_is_older(image, running, starts, stops, tmp_path):
    done, started, stopped, _ = start(tmp_path, 1, image, running)
    assert done.returncode == 0 and (started, stopped) == (starts, stops)


def test_the_start_stops_when_an_older_one_cannot_be_stopped(tmp_path):
    done, started, _, _ = start(tmp_path, 1, "6.4.0", "6.4.0", stop_fails=True)
    assert done.returncode == 1 and started == 0 and "could not be stopped" in done.stderr


@pytest.mark.parametrize("engine", ["docker", "podman"])
@pytest.mark.parametrize("image", ["6.4.0", "none", "6.4.1"])
def test_without_demo_nothing_is_checked(image, engine, tmp_path):
    done, started, stopped, lines = start(tmp_path, 0, image, "6.4.0", engine=engine)
    assert done.returncode == 0 and (started, stopped) == (1, 0) and not [l for l in lines if l.startswith("ENGINE")]
    assert "needs pyegeria" not in done.stderr


def test_the_check_comes_after_the_build_and_covers_every_start():
    assert SCRIPT.index("  ensure_service_image my-profile ") < SCRIPT.index(CHECK) < SCRIPT.index("Starting core quickstart stack")
    ups = [m.start() for m in re.finditer(r"up -d [^\n]*my-profile", SCRIPT)]
    assert len(ups) == 3 and all(_at < u < _at + len(START) + 60 for u in ups)
    # Nothing else that is started depends on it, and no other script has --demo and starts it itself.
    for file in (ROOT / "compose-configs/egeria-quickstart").glob("egeria-quickstart*.yaml"):
        assert not re.search(r"^      (- )?my-profile:?$", file.read_text(), re.M), file.name
    assert "--demo" not in (ROOT / "quick-start-multi-host").read_text()
