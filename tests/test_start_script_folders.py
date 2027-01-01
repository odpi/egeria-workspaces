"""Every folder a compose file mounts exists before Docker starts: git holds it, or the start script makes it.

Docker creates a missing one itself, owned by root, and then neither Egeria, Jupyter nor the person who installed it can
write there."""
import os
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = [("quickstart", "quick-start-local"), ("freshstart", "fresh-start-local"),
           ("quickstart", "quick-start-multi-host"), ("freshstart", "fresh-start-multi-host")]
# Files, not folders: mounted by name, and written by the start script or install-secrets.py before Docker starts.
FILES = {"runtime-volumes/quickstart-apache-web/ssl-define.conf", "runtime-volumes/freshstart-apache-web/ssl-define.conf",
         "runtime-volumes/freshstart-platform-data/secrets/egeria-user-directory.omsecrets"}
# Mounted by the Let's Encrypt overlay only, whose own script (letsencrypt-cert.sh) makes it.
ELSEWHERE = {"runtime-volumes/quickstart-apache-web/acme-challenge"}


def held_by_git():
    held = set()
    for name in subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split("\0"):
        while name:
            held.add(name)
            name = name.rpartition("/")[0]
    return held


def mounts(stack, script):
    """What the compose files that the script names mount."""
    folder = ROOT / f"compose-configs/egeria-{stack}"
    return {os.path.relpath(os.path.normpath(folder / source), ROOT) for compose in folder.glob("egeria-*.yaml")
            if f"-f {compose.name}" in (ROOT / script).read_text() for source in re.findall(r"""^\s+- ["']?(\.\.?/[^:"']+):""", compose.read_text(), re.M)}


def made_by(script):
    """[(folder, line number)] for each folder `mkdir -p` makes, with the script's own variables filled in."""
    text = re.sub(r"\\\n\s*", " ", (ROOT / script).read_text())
    known = dict(re.findall(r'^\s*(\w+)="([^"$]*)"$', text, re.M))
    made = []
    for number, line in enumerate(text.splitlines()):
        if line.strip().startswith("mkdir -p "):
            for name in line.split()[2:]:
                name = re.sub(r"\$\{?(\w+)\}?", lambda m: known.get(m[1], m[0]), name.strip('"'))
                made.append((name.removeprefix("../../"), number))
    return made, text.splitlines()


@pytest.mark.parametrize("stack, script", SCRIPTS)
def test_every_mounted_folder_is_in_git_or_made_by_the_start_script(stack, script):
    made = {name for name, _ in made_by(script)[0]}
    made |= {re.sub(r"/+$", "", name) for name in re.findall(r'^prepare_runtime_dir "([^"$]+)"', (ROOT / script).read_text(), re.M)}
    wanted = mounts(stack, script)
    assert len(wanted) > 20
    assert sorted(wanted - held_by_git() - made - FILES - ELSEWHERE) == []


@pytest.mark.parametrize("stack, script", SCRIPTS)
def test_the_exchange_folders_are_made_before_their_permissions_are_set(stack, script):
    made, lines = made_by(script)
    permissions = lines.index(f'prepare_runtime_dir "exchange-{stack}"')
    exchange = {name: number for name, number in made if name.startswith(f"exchange-{stack}/")}
    assert f"exchange-{stack}/landing-area" in exchange and f"exchange-{stack}/distribution-hub/surveys" in exchange
    assert max(exchange.values()) < permissions


@pytest.mark.parametrize("stack, script", SCRIPTS)
def test_the_secrets_can_be_written_after_they_are_installed(stack, script):
    """Egeria keeps changed passwords in its user directory, one of these files."""
    lines = (ROOT / script).read_text().splitlines()
    installed = next(n for n, line in enumerate(lines) if line.startswith("python3 compose-configs/shared-infra/install-secrets.py"))
    started = next(n for n, line in enumerate(lines) if line.startswith("compose-configs/shared-infra/ensure-shared-infra.sh"))
    assert installed < lines.index('prepare_runtime_dir "$RUNTIME_SECRETS_DIR"') < started


@pytest.mark.parametrize("stack, script", SCRIPTS[:2])
def test_the_guide_for_a_new_checkout_names_every_folder_and_settings_file(stack, script):
    guide = (ROOT / "portal-docs/Internals/moving-to-a-new-checkout.md").read_text()
    data = mounts(stack, script) - held_by_git() - FILES - ELSEWHERE
    # The last folder is enough: the guide's table groups them. data and logs are named as runtime-volumes/*/data and /logs.
    missing = [f for f in sorted(data) if f.rsplit("/", 1)[1] not in guide and f.rsplit("/", 2)[1] not in guide]
    assert len(data) > 5 and missing == []
    settings = set(re.findall(r"^compose-configs/egeria-" + stack + r"/(\.env\S*)$", (ROOT / ".gitignore").read_text(), re.M)) | {".env.pyegeria"}
    line, = [l for l in guide.splitlines() if f"`compose-configs/egeria-{stack}/.env`" in l]
    assert {".env", ".env.ssl"} <= settings and [s for s in sorted(settings) if f"{s}`" not in line] == []
