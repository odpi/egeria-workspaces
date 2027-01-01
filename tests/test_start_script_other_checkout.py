# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the ODPi Egeria project.
"""quick-start-local leaves Unity Catalog's containers alone when another checkout on this machine made them. The script's own
part is run here with stand-ins for the container engine and compose; no container is touched."""
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FOLDER = "compose-configs/optional-associated-runtimes/unity-catalog"
UP = f"compose -f {FOLDER}/uc-ui-compose.yaml -p unitycatalog-egeria up -d"


@pytest.fixture
def start(tmp_path):
    text = (ROOT / "quick-start-local").read_text()
    begin = text.index('if [[ "$SKIP_UNITY_CATALOG" -eq 0 ]]; then\n  echo "[quick-start-local] Starting Unity')
    part = text[begin:text.index("\nfi\n", begin) + 4]
    here = tmp_path / "here"
    (here / FOLDER).mkdir(parents=True)
    (here / FOLDER / "uc-ui-compose.yaml").write_text("")
    (here / "compose-configs/shared-infra").mkdir()
    (here / "compose-configs/shared-infra/other-checkout.sh").write_text((ROOT / "compose-configs/shared-infra/other-checkout.sh").read_text())
    log = tmp_path / "log"
    # The containers are named c0, c1 … and folders/<name> holds the folder each was made from.
    (tmp_path / "folders").mkdir()
    (tmp_path / "engine").write_text(f"""#!/usr/bin/env bash
case "$1" in
  ps) [[ "$*" == *"label=com.docker.compose.project=unitycatalog-egeria"* ]] && ls "{tmp_path}/folders" ;;
  inspect) cat "{tmp_path}/folders/$4" ;;
  *) echo "engine $*" >> "{log}"; exit "${{START_RC:-0}}" ;;
esac
""")
    (tmp_path / "compose").write_text(f'#!/usr/bin/env bash\necho "compose $*" >> "{log}"\n')
    for tool in ("engine", "compose"):
        (tmp_path / tool).chmod(0o755)

    def run(*made_from, start_rc=0):
        for n, folder in enumerate(made_from):
            (tmp_path / "folders" / f"c{n}").write_text(f"{folder}\n")
        done = subprocess.run(["bash", "-euo", "pipefail", "-c", f'SKIP_UNITY_CATALOG=0\nCONTAINER_ENGINE="{tmp_path}/engine"\n'
                               f'COMPOSE_CMD="{tmp_path}/compose"\n{part}'], cwd=here, capture_output=True, text=True, timeout=30,
                              env={"PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin", "START_RC": str(start_rc)})
        assert done.returncode == 0, done.stderr
        return done, log.read_text().splitlines() if log.exists() else []

    run.here, run.tmp = here, tmp_path
    return run


def test_the_first_start_makes_them(start):
    assert start()[1] == [UP]


def test_containers_from_this_checkout_are_started_as_before(start):
    (start.tmp / "link").symlink_to(start.here)                       # the same folder by another name
    assert start(start.here / FOLDER, start.tmp / "link" / FOLDER)[1] == [UP]


def test_containers_from_another_checkout_are_left_as_they_are(start):
    other = start.tmp / "other" / FOLDER
    other.mkdir(parents=True)
    done, calls = start(other, other)
    assert calls == ["engine start c0 c1"]
    assert str(other) in done.stdout and "up -d" in done.stdout       # where they came from, and how to move them


def test_containers_whose_checkout_is_gone_are_made_again_from_this_one(start):
    assert start(start.tmp / "gone" / FOLDER)[1] == [UP]


def test_containers_without_the_label_are_handled_as_before(start):
    assert start("")[1] == [UP]


def test_a_container_that_does_not_start_is_a_warning_only(start):
    other = start.tmp / "other"
    other.mkdir()
    done, _ = start(other, start_rc=1)
    assert "WARNING: Unity Catalog containers did not start" in done.stderr
