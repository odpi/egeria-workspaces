"""The start scripts rewrite .env on every run. A setting that somebody put there, and that the compose file reads, is kept."""
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
STACKS = {"quickstart": "quick-start-local", "freshstart": "fresh-start-local"}


def compose_reads(stack):
    text = (ROOT / f"compose-configs/egeria-{stack}/egeria-{stack}.yaml").read_text()
    return set(re.findall(r"(?<!\$)\$\{?([A-Za-z_]\w*)", text))


def gen_env(stack):
    return (ROOT / f"compose-configs/egeria-{stack}/gen-env.sh").read_text()


def carried(stack):
    return re.search(r'^_CARRIED_SETTINGS="([^"]+)"$', gen_env(stack), re.M)[1].split()


def written(stack):
    """What gen-env.sh writes, and for each `{ … } >> .env` in the start script what that block writes: one for each mode."""
    file = gen_env(stack)
    always = set(re.findall(r"(?:^|printf ')([A-Z][A-Z0-9_]*)=", file[file.index('TMP_ENV=".env.tmp"'):], re.M))
    script = (ROOT / STACKS[stack]).read_text()
    mail = re.search(r'^\s*_CARRY_MAIL_KEYS="([^"]+)"$', script, re.M)
    blocks = [set(re.findall(r'echo "([A-Z][A-Z0-9_]*)=', block)) | set(mail[1].split() if "_carried_mail_lines" in block else ())
              for block in re.findall(r"^\s*\{\n((?:(?!^\s*\{\n).)*?)^\s*\} >> \.env$", script, re.M | re.S)]
    return always, blocks


@pytest.mark.parametrize("stack, modes", [("quickstart", 2), ("freshstart", 1)])
def test_every_setting_the_compose_file_reads_is_written_or_carried_over(stack, modes):
    always, blocks = written(stack)
    assert len(blocks) == modes and "HOST_FQDN" in always and all("SITE_URL" in block for block in blocks)
    for block in blocks:
        assert sorted(compose_reads(stack) - always - block - set(carried(stack))) == []


@pytest.mark.parametrize("stack", STACKS)
def test_only_settings_that_nothing_else_writes_are_carried_over(stack):
    always, blocks = written(stack)
    assert sorted(set(carried(stack)) - compose_reads(stack)) == []
    assert sorted(set(carried(stack)) & always.union(*blocks)) == []


@pytest.mark.parametrize("stack", STACKS)
def test_the_lines_are_kept_as_written_and_never_printed(stack, tmp_path):
    folder, shared = tmp_path / f"compose-configs/egeria-{stack}", tmp_path / "compose-configs/shared-infra"
    shutil.copytree(ROOT / f"compose-configs/egeria-{stack}", folder,
                    ignore=lambda at, names: [n for n in names if n not in ("gen-env.sh", "persona-password.sh", "personas.json", "PyegeriaWebHandler")])
    shared.mkdir()
    (shared / "detect-engine.sh").write_text("HOST_GATEWAY_IP=host-gateway\n")
    lines = [f"{name}='kept-value $1 \"{n}\" # {name}'  # why" for n, name in enumerate(carried(stack))]
    (folder / ".env").write_text("# a comment\nSOMETHING_ELSE=dropped\nexport " + "\n".join(lines))
    for _ in range(2):
        done = subprocess.run(["bash", str(folder / "gen-env.sh")], capture_output=True, text=True,
                              env={"PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin"})
        assert done.returncode == 0, done.stderr
        assert "kept-value" not in done.stdout + done.stderr
        made = (folder / ".env").read_text().splitlines()
        assert [line for line in made if "kept-value" in line] == ["export " + lines[0], *lines[1:]]
        assert not any("SOMETHING_ELSE" in line for line in made)
    assert (folder / ".env").stat().st_mode & 0o777 == 0o600
