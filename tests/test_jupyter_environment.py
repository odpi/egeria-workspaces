"""What the notebooks in each stack's Jupyter end up with: the container's own settings, then the start-up script Jupyter
sources (before-notebook.d). Quickstart's Jupyter uses quickstart's Egeria, and freshstart's uses freshstart's."""
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1] / "compose-configs"
SERVICES = {"quickstart": "jupyter-hub", "freshstart": "freshstart-jupyter-hub"}


def service(stack):
    text = (ROOT / f"egeria-{stack}/egeria-{stack}.yaml").read_text()
    return re.search(rf"^  {SERVICES[stack]}:\n(.*?)(?=^  \S|\Z)", text, re.M | re.S).group(1)


def jupyter(stack, **dotenv):
    """The container's environment (values from .env filled in, as compose does), after its start-up script has run."""
    def fill(value):
        return re.sub(r"\$\{(\w+):-([^}]*)\}", lambda m: dotenv.get(m[1]) or m[2], value)
    settings = dict(re.findall(r'^      (\w+): "([^"]*)"', service(stack), re.M))
    hook, = re.findall(r"^      - (\S+):/usr/local/bin/before-notebook\.d$", service(stack), re.M)
    done = subprocess.run(["bash", "-c", f'. "{ROOT / f"egeria-{stack}" / hook}/config-jupyter.sh" && env -0'], capture_output=True, text=True,
                          check=True, env={"PATH": "/usr/bin:/bin", **{k: fill(v) for k, v in settings.items()}})
    return dict(line.split("=", 1) for line in done.stdout.split("\0") if "=" in line)


def test_quickstart():
    got = jupyter("quickstart")
    assert {name: got[name] for name in got if name.startswith("EGERIA_") and "PASSWORD" not in name} == {
        "EGERIA_PLATFORM_URL": "https://host.docker.internal:9443",
        "EGERIA_VIEW_SERVER_URL": "https://host.docker.internal:9443",
        "EGERIA_INTEGRATION_DAEMON_URL": "https://egeria-main:9443",
        "EGERIA_VIEW_SERVER": "qs-view-server",
        "EGERIA_METADATA_STORE": "qs-metadata-store",
        "EGERIA_INTEGRATION_DAEMON": "qs-integration-daemon",
        "EGERIA_KAFKA_ENDPOINT": "host.docker.internal:9192",
        "EGERIA_KROKI_URL": "http://egeria-shared-kroki:8000",
        "EGERIA_LOCAL_QUALIFIER": "CocoPharma",
        "EGERIA_USER": "erinoverview",
        "EGERIA_JUPYTER": "True", "EGERIA_WIDTH": "200", "EGERIA_HOME_GLOSSARY_GUID": "",
        "EGERIA_GLOSSARY_PATH": "/home/jovyan/loading-bay/glossary",
        "EGERIA_MERMAID_FOLDER": "/home/jovyan/work/mermaid_graphs", "EGERIA_ROOT_PATH": "/home/jovyan"}
    assert got["PYEGERIA_PUBLISHING_ROOT"] == "/home/jovyan/config/report_specs"


def test_freshstart():
    got = jupyter("freshstart")
    assert {name: got[name] for name in got if name.startswith("EGERIA_")} == {
        "EGERIA_PLATFORM_URL": "https://freshstart-egeria-main:8443",
        "EGERIA_VIEW_SERVER_URL": "https://freshstart-egeria-main:8443",
        "EGERIA_INTEGRATION_DAEMON_URL": "https://freshstart-egeria-main:8443",
        "EGERIA_VIEW_SERVER": "fs-view-server",
        "EGERIA_METADATA_STORE": "fs-metadata-store",
        "EGERIA_INTEGRATION_DAEMON": "fs-integration-daemon",
        "EGERIA_KAFKA_ENDPOINT": "host.docker.internal:9194",
        "EGERIA_KROKI_URL": "http://egeria-shared-kroki:8000",
        "EGERIA_LOCAL_QUALIFIER": "My Organisation", "EGERIA_ORGANIZATION_NAME": "My Organisation",
        "EGERIA_JUPYTER": "True", "EGERIA_WIDTH": "200", "EGERIA_HOME_GLOSSARY_GUID": "",
        "EGERIA_GLOSSARY_PATH": "/home/jovyan/loading-bay/glossary",
        "EGERIA_MERMAID_FOLDER": "/home/jovyan/work/mermaid_graphs", "EGERIA_ROOT_PATH": "/home/jovyan"}
    assert "PYEGERIA_PUBLISHING_ROOT" not in got                    # its config_workspaces.json has it
    assert not any("qs-" in value or "9443" in value or "Coco" in value for value in got.values())


def test_the_same_settings_in_both_unless_said_here():
    quickstart, freshstart = set(jupyter("quickstart")), set(jupyter("freshstart"))
    assert quickstart - freshstart == {"EGERIA_USER", "EGERIA_USER_PASSWORD", "PYEGERIA_PUBLISHING_ROOT"}
    assert freshstart - quickstart == {"EGERIA_ORGANIZATION_NAME"}


def test_freshstart_uses_the_account_from_env():
    got = jupyter("freshstart", JUPYTER_EGERIA_USER="notebooks", JUPYTER_EGERIA_USER_PASSWORD="a b$c'd")
    assert (got["EGERIA_USER"], got["EGERIA_USER_PASSWORD"]) == ("notebooks", "a b$c'd")
    assert not any(name.startswith("JUPYTER_EGERIA") for name in got)


def test_freshstart_shows_its_own_start_page():
    assert "./Start-Here.md:/home/jovyan/Start-Here.md:ro" in service("freshstart")
    page = (ROOT / "egeria-freshstart/Start-Here.md").read_text()
    assert "JUPYTER_EGERIA_USER=" in page and "JUPYTER_EGERIA_USER_PASSWORD=" in page
