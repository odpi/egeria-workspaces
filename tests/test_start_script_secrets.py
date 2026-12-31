# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the ODPi Egeria project.
"""The quickstart start scripts refresh the secrets they ship and keep every other file in Egeria's secrets folder.
Resource Explorer keeps its own secrets file there. The part of the script that does it is run here, in an empty folder."""
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SHIPPED = Path("compose-configs/egeria-quickstart/secrets")
RUNTIME = Path("runtime-volumes/quickstart-platform-data/secrets")


@pytest.mark.parametrize("script", ["quick-start-local", "quick-start-multi-host"])
def test_files_from_elsewhere_stay_and_shipped_ones_are_refreshed(script, tmp_path):
    text = (ROOT / script).read_text()
    part = text[text.index("RUNTIME_SECRETS_DIR="):text.index("compose-configs/shared-infra/ensure-shared-infra.sh\n")]
    shutil.copytree(ROOT / SHIPPED, tmp_path / SHIPPED)
    infra = tmp_path / "compose-configs/shared-infra"
    infra.mkdir()
    (infra / "gen-env.sh").write_text("#!/bin/sh\n")
    (infra / "gen-env.sh").chmod(0o755)
    (infra / "install-secrets.py").write_text(
        "import shutil, sys; shutil.copytree(sys.argv[1], sys.argv[2], dirs_exist_ok=True)\n")
    (tmp_path / RUNTIME).mkdir(parents=True)
    shipped = sorted(p.name for p in (ROOT / SHIPPED).iterdir())
    (tmp_path / RUNTIME / shipped[0]).write_text("old")
    (tmp_path / RUNTIME / "resource-explorer.omsecrets").write_text("theirs")
    folder = os.stat(tmp_path / RUNTIME).st_ino

    helpers = 'safe_rm_rf() { rm -rf "$1"; }\nprepare_runtime_dir() { chmod -R a+rwX "$1"; }\n'
    subprocess.run(["bash", "-euo", "pipefail", "-c", helpers + part], cwd=tmp_path, check=True, timeout=30)

    assert sorted(p.name for p in (tmp_path / RUNTIME).iterdir()) == sorted([*shipped, "resource-explorer.omsecrets"])
    assert (tmp_path / RUNTIME / "resource-explorer.omsecrets").read_text() == "theirs"
    assert (tmp_path / RUNTIME / shipped[0]).read_text() == (ROOT / SHIPPED / shipped[0]).read_text()
    assert os.stat(tmp_path / RUNTIME).st_ino == folder         # a running platform mounts this very folder
