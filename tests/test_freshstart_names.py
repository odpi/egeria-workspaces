"""New items in Freshstart are named after the site, not after pyegeria's sample company, Coco Pharmaceuticals."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
COMPOSE = (ROOT / "compose-configs/egeria-freshstart/egeria-freshstart.yaml").read_text()
HOOK = "compose-configs/egeria-{}/before-notebook.d/config-jupyter.sh"


def _service(name):
    return re.search(rf"^  {name}:\n(.*?)(?=^  \S|\Z)", COMPOSE, re.M | re.S).group(1)


@pytest.mark.parametrize("service", ["freshstart-pyegeria-web", "freshstart-jupyter-hub"])
def test_the_portal_and_notebooks_name_items_after_the_site(service):
    site = re.search(r"EGERIA_ORG_NAME: (.+)", COMPOSE).group(1)
    for name in ("EGERIA_ORGANIZATION_NAME", "EGERIA_LOCAL_QUALIFIER"):
        assert re.findall(rf"^      {name}: (.+)$", _service(service), re.M) == [site]


@pytest.mark.parametrize("stack, given, used", [("quickstart", "My Site", "My Site"), ("quickstart", None, "CocoPharma"),
                                                ("freshstart", "My Site", "My Site")])
def test_the_notebook_start_script_keeps_a_name_it_is_given(stack, given, used):
    env = {"PATH": "/usr/bin:/bin", **({"EGERIA_LOCAL_QUALIFIER": given} if given else {})}
    done = subprocess.run(["bash", "-c", f'. "{ROOT / HOOK.format(stack)}"; echo "$EGERIA_LOCAL_QUALIFIER"'], env=env, capture_output=True, text=True)
    assert done.stdout.strip() == used


@pytest.fixture
def gen_env(tmp_path):
    """gen-env.sh on a scratch copy; returns the name in .env and the two in config_workspaces.json."""
    stack, shared = tmp_path / "compose-configs/egeria-freshstart", tmp_path / "compose-configs/shared-infra"
    config, props = tmp_path / "exchange-freshstart/config", tmp_path / "runtime-volumes/freshstart-platform-data"
    for folder in (stack, shared, config, props):
        folder.mkdir(parents=True)
    shutil.copy(ROOT / "compose-configs/egeria-freshstart/gen-env.sh", stack)
    (shared / "detect-engine.sh").write_text("HOST_GATEWAY_IP=host-gateway\n")
    shutil.copy(ROOT / "exchange-freshstart/config/config_workspaces.json.template", config)

    def run(env_file=None, properties="", rc=0, **env):
        if env_file is not None:
            (stack / ".env").write_text(env_file)
        (props / "freshstart.application.properties").write_text(f"platform.organization.name={properties}\n")
        done = subprocess.run(["bash", str(stack / "gen-env.sh")], capture_output=True, text=True,
                              env={"PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin", **env})
        assert done.returncode == rc, done.stderr
        if rc:
            return done.stderr
        made = json.loads((config / "config_workspaces.json").read_text())
        kept = re.findall(r"^EGERIA_ORG_NAME=(.*)$", (stack / ".env").read_text(), re.M)
        return kept, made["Environment"]["Organization Name"], made["User Profile"]["Egeria Local Qualifier"]
    return run


@pytest.mark.parametrize("line", ["Acme Labs", '"Acme Labs"', "'Acme Labs'", "Acme Labs   # shown in the header"])
def test_the_name_in_env_is_kept_on_every_run(gen_env, line):
    for env_file in (f"EGERIA_ORG_NAME={line}\n", None):
        assert gen_env(env_file) == (['"Acme Labs"'], "Acme Labs", "Acme Labs")


def test_the_name_comes_from_where_the_portal_reads_it(gen_env):
    """application.properties first, as get_org_name does; then an exported value; then .env."""
    assert gen_env("EGERIA_ORG_NAME=Old\n", EGERIA_ORG_NAME="Dan's Site")[1:] == ("Dan's Site", "Dan's Site")
    assert gen_env("EGERIA_ORG_NAME=Old\n", properties=" From Properties ", EGERIA_ORG_NAME="X")[1:] == ("From Properties",) * 2


def test_with_no_name_the_default_is_the_portals(gen_env):
    assert gen_env("") == ([], "My Organisation", "My Organisation")
    assert "${EGERIA_ORG_NAME:-My Organisation}" in COMPOSE


def test_a_name_that_env_cannot_hold_is_refused(gen_env):
    assert "can't contain" in gen_env("", rc=1, EGERIA_ORG_NAME='A "quoted" $name')


def test_the_account_for_notebooks_is_kept_on_every_run(gen_env, tmp_path):
    """gen-env.sh rewrites .env; the two lines somebody added for Jupyter stay as they wrote them."""
    account = "JUPYTER_EGERIA_USER=notebooks\nJUPYTER_EGERIA_USER_PASSWORD='a$b c'\n"
    for env_file in ("EGERIA_ORG_NAME=Acme\n" + account, None, None):
        gen_env(env_file)
        assert (tmp_path / "compose-configs/egeria-freshstart/.env").read_text().count(account) == 1
    gen_env("")
    assert "JUPYTER" not in (tmp_path / "compose-configs/egeria-freshstart/.env").read_text()
