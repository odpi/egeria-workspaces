"""fresh-start-local looks for the Portal's Egeria password before it builds or starts anything."""
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
MESSAGE = "STOP: EGERIA_ADMIN_CALLER_PASSWORD is not set."


def start(tmp_path, env_file=None, exported=None):
    """Run the script in a copy, where the first script it calls after the check only says that it was reached."""
    shutil.copy(ROOT / "fresh-start-local", tmp_path)
    infra = tmp_path / "compose-configs/shared-infra"
    shutil.copytree(ROOT / "compose-configs/shared-infra", infra, ignore=lambda d, names: [n for n in names if not n.endswith(".sh")])
    (infra / "service-image.sh").write_text("echo REACHED; exit 0\n")
    stack = tmp_path / "compose-configs/egeria-freshstart"
    stack.mkdir()
    if env_file is not None:
        (stack / ".env").write_text(env_file)
    tools = tmp_path / "tools"
    tools.mkdir()
    for tool in ("docker", "podman"):
        (tools / tool).write_text(f'#!/bin/sh\necho "$@" >> {tmp_path}/engine-calls\n')
        (tools / tool).chmod(0o755)
    env = {k: v for k, v in os.environ.items() if k != "EGERIA_ADMIN_CALLER_PASSWORD"} | {"PATH": f"{tools}:{os.environ['PATH']}"}
    if exported is not None:
        env["EGERIA_ADMIN_CALLER_PASSWORD"] = exported
    run = subprocess.run(["bash", "./fresh-start-local"], cwd=tmp_path, env=env, capture_output=True, text=True, timeout=60)
    calls = (tmp_path / "engine-calls").read_text() if (tmp_path / "engine-calls").exists() else ""
    assert not any(word in calls.split() for word in ("build", "up", "pull", "run"))
    return run


@pytest.mark.parametrize("env_file", [None, "", "JWT_SECRET=x\n", "EGERIA_ADMIN_CALLER_PASSWORD=\n", 'EGERIA_ADMIN_CALLER_PASSWORD=""\n'])
def test_it_stops_and_says_what_to_set(tmp_path, env_file):
    run = start(tmp_path, env_file)
    assert run.returncode == 1 and MESSAGE in run.stderr and "REACHED" not in run.stdout


@pytest.mark.parametrize("how", [{"env_file": "EGERIA_ADMIN_CALLER_PASSWORD=Sentinel123\n"}, {"exported": "Sentinel123"}])
def test_it_goes_on_with_a_password_and_never_prints_it(tmp_path, how):
    run = start(tmp_path, **how)
    assert MESSAGE not in run.stderr and "REACHED" in run.stdout, run.stderr
    assert "Sentinel123" not in run.stdout + run.stderr
