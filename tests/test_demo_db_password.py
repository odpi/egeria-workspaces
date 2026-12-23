"""The Portal's database login (demo_user) has a generated password, in both stacks.

The scripts are run for real against a stand-in container engine; the live behaviour (role, sign-in, a second stack) is
checked by hand against real containers.
"""
import os
import re
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CONF = ROOT / "compose-configs"
INFRA = CONF / "shared-infra"
VALUE = "Abc123generatedForThisTest"
START = {"quick-start-local": "quickstart", "quick-start-multi-host": "quickstart",
         "fresh-start-local": "freshstart", "fresh-start-multi-host": "freshstart"}

ENGINE = r"""#!/usr/bin/env bash
printf '%s\n' "$*" >> "$LOG"
case "$1" in
  exec) cat > "$LOG.stdin"; [[ -n "${DEMO_DB_PASSWORD:-}" ]] && echo "$DEMO_DB_PASSWORD" > "$LOG.value"; exit "${EXEC_RC:-0}" ;;
  inspect) [[ -n "${OTHER_ENV:-}" ]] && printf '%s\n' "$OTHER_ENV"; exit 0 ;;
  version|info|compose) echo "Docker 29"; exit 0 ;;
esac
exit 0
"""


@pytest.fixture
def infra(tmp_path):
    conf = tmp_path / "compose-configs"
    for d in ("shared-infra", "egeria-quickstart", "egeria-freshstart"):
        (conf / d).mkdir(parents=True)
        for p in (CONF / d).iterdir():
            if p.suffix == ".sh":
                shutil.copy2(p, conf / d)
    for d in ("exchange-quickstart", "exchange-freshstart"):
        if (ROOT / d / "config").is_dir():
            shutil.copytree(ROOT / d / "config", tmp_path / d / "config")
    bindir = tmp_path / "bin"
    bindir.mkdir()
    (bindir / "docker").write_text(ENGINE)
    (bindir / "docker").chmod(0o755)
    (bindir / "grep").write_text(f'#!/bin/bash\nprintf "%s\\n" "$*" >> "{tmp_path}/grep-args"\nexec /usr/bin/grep "$@"\n')
    (bindir / "grep").chmod(0o755)
    env = {"PATH": f"{bindir}:/usr/bin:/bin", "HOME": str(tmp_path), "LOG": str(tmp_path / "log"),
           "CONTAINER_ENGINE": "docker", "DEMO_DB_PASSWORD_ATTEMPTS": "1"}

    def run(script, *args, **extra):
        return subprocess.run(["bash", str(conf / script), *args], env={**env, **extra}, capture_output=True, text=True,
                              timeout=60)
    run.conf, run.log = conf, tmp_path / "log"
    return run


def value_in(path):
    m = re.search(r"^DEMO_DB_PASSWORD=(.*)$", path.read_text(), re.M)
    return m and m.group(1).strip("'")


def test_generated_once_kept_after_and_never_printed(infra):
    r = infra("shared-infra/gen-env.sh")
    assert r.returncode == 0, r.stderr
    env = infra.conf / "shared-infra/.env"
    first = value_in(env)
    assert re.fullmatch(r"[0-9a-f]{48}", first)
    assert stat.S_IMODE(env.stat().st_mode) == 0o600
    again = infra("shared-infra/gen-env.sh")
    assert value_in(env) == first
    assert first not in r.stdout + r.stderr + again.stdout + again.stderr


def test_an_exported_value_wins_and_is_kept(infra):
    infra("shared-infra/gen-env.sh")
    infra("shared-infra/gen-env.sh", DEMO_DB_PASSWORD=VALUE)
    assert value_in(infra.conf / "shared-infra/.env") == VALUE
    infra("shared-infra/gen-env.sh")
    assert value_in(infra.conf / "shared-infra/.env") == VALUE


def test_a_value_that_env_files_cannot_hold_is_refused_unseen(infra):
    r = infra("shared-infra/gen-env.sh", DEMO_DB_PASSWORD="has$dollar'quote")
    assert r.returncode != 0 and "letters and digits" in r.stderr
    assert "has$dollar" not in r.stdout + r.stderr


@pytest.mark.parametrize("stack", ["quickstart", "freshstart"])
def test_each_stack_gets_the_one_shared_value(infra, stack):
    infra("shared-infra/gen-env.sh")
    shared = value_in(infra.conf / "shared-infra/.env")
    stack_env = infra.conf / f"egeria-{stack}/.env"
    stack_env.write_text("DEMO_DB_PASSWORD=stale\n")
    r = infra(f"egeria-{stack}/gen-env.sh", QUICKSTART_PERSONA_PASSWORD="placeholder")
    assert r.returncode == 0, r.stderr
    assert value_in(stack_env) == shared
    assert shared not in r.stdout + r.stderr


def test_the_role_is_set_without_the_value_on_a_command_line_or_in_the_output(infra):
    (infra.conf / "shared-infra/.env").write_text(f"DEMO_DB_PASSWORD='{VALUE}'\n")
    r = infra("shared-infra/set-demo-db-password.sh", "quickstart")
    assert r.returncode == 0, r.stderr
    assert Path(f"{infra.log}.value").read_text().strip() == VALUE      # reaches the engine by name
    sql = Path(f"{infra.log}.stdin").read_text()
    assert "ALTER ROLE demo_user WITH PASSWORD :'demo_password'" in sql
    assert sql.index("log_statement = 'none'") < sql.index("ALTER ROLE")
    assert sql.index("track_utility = off") < sql.index("ALTER ROLE")
    assert VALUE not in infra.log.read_text() + sql + r.stdout + r.stderr


def test_a_failure_stops_with_words(infra):
    (infra.conf / "shared-infra/.env").write_text(f"DEMO_DB_PASSWORD='{VALUE}'\n")
    r = infra("shared-infra/set-demo-db-password.sh", "freshstart", EXEC_RC="3")
    assert r.returncode == 1 and "The Portal has not been recreated" in r.stderr
    assert VALUE not in r.stdout + r.stderr


def test_a_missing_value_stops_before_the_database_is_touched(infra):
    (infra.conf / "shared-infra/.env").write_text("KAFKA_CLUSTER_ID=42\n")
    r = infra("shared-infra/set-demo-db-password.sh", "quickstart")
    assert r.returncode == 1 and "DEMO_DB_PASSWORD is not set" in r.stderr
    assert "exec" not in (infra.log.read_text() if infra.log.exists() else "")


@pytest.mark.parametrize("other,noted", [("DEMO_MODE=false", True), ("DEMO_DB_PASSWORD=old", True),
                                         (f"DEMO_DB_PASSWORD={VALUE}", False), ("", False)])
def test_it_says_when_the_other_stack_needs_its_own_start(infra, other, noted):
    (infra.conf / "shared-infra/.env").write_text(f"DEMO_DB_PASSWORD='{VALUE}'\n")
    r = infra("shared-infra/set-demo-db-password.sh", "quickstart", OTHER_ENV=other)
    assert r.returncode == 0
    assert ("freshstart-pyegeria-web is also running" in r.stderr) is noted
    assert VALUE not in r.stdout + r.stderr
    if (infra.log.parent / "grep-args").exists():       # nor on the command line of the comparison
        assert VALUE not in (infra.log.parent / "grep-args").read_text()


@pytest.mark.parametrize("script,stack", START.items())
def test_the_start_script_sets_it_just_before_the_portal_is_recreated(script, stack):
    text = (ROOT / script).read_text()
    assert text.startswith("#!/usr/bin/env bash\nset -euo pipefail")        # a failure stops the script
    call = f"\n  ../shared-infra/set-demo-db-password.sh {stack}\n"
    assert text.count(call) == 1
    at = text.index(call)
    assert at > max(m.start() for m in re.finditer(r"ensure-shared-infra\.sh|\bbuild \\\n|ensure_service_image ", text))
    ups = [m.start() for m in re.finditer(r"\n\s+up -d ", text)]
    removals = [m.start() for m in re.finditer(r"rm -f \"\$_cname\"", text)]
    assert ups and at < min(ups + removals)


@pytest.mark.parametrize("path", ["egeria-quickstart/egeria-quickstart.yaml", "egeria-freshstart/egeria-freshstart.yaml"])
def test_compose_requires_it(path):
    assert re.search(r'DEMO_DB_PASSWORD: "\$\{DEMO_DB_PASSWORD:\?[^}]*run \./(quick|fresh)-start-local', (CONF / path).read_text())


def test_the_demo_overlay_connects_by_container_name():
    assert "DEMO_DB_HOST" not in (CONF / "egeria-quickstart/egeria-quickstart-demo.yaml").read_text()


def test_no_sql_or_config_file_gives_the_login_a_literal_password():
    literal = re.compile(r"demo_user\b[^\n;]*\bpassword\s+'[^']+'|DEMO_DB_PASSWORD\"\s*,\s*\"[^\"]+\"", re.I)
    files = [p for p in CONF.rglob("*.sql") if "init" in p.name or "migrate" in p.name] + list(CONF.rglob("demo_config.py"))
    assert len(files) > 4
    assert not [str(p) for p in files if literal.search(p.read_text(errors="replace"))]
