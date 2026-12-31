"""The notebooks in workbooks/, which both quickstart's and freshstart's Jupyter show: their links lead somewhere, they take
the server names from the environment, and what they sign in as exists."""
import ast
import json
import re
from pathlib import Path
from urllib.parse import unquote

import pytest

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOKS = sorted((ROOT / "workbooks").rglob("*.ipynb"))
SAMPLES = ROOT / "coco-workbooks/egeria-api-samples/pyegeria"
# Says at its top that it does not work yet, and is left as it is.
NOT_WORKING = {"unity_catalog_viewer.ipynb"}


def cells(path, kind):
    return ["".join(c["source"]) for c in json.loads(path.read_text())["cells"] if c["cell_type"] == kind]


def name(path):
    return str(path.relative_to(ROOT))


@pytest.mark.parametrize("path", NOTEBOOKS, ids=name)
def test_links_and_pictures_lead_somewhere(path):
    links = [unquote(link.partition("#")[0]) for text in cells(path, "markdown") for link in re.findall(r"\]\(([^)\s]+)\)", text)]
    links += re.findall(r"^%run (\S+\.ipynb)", "\n".join(cells(path, "code")), re.M)
    assert [link for link in links if link and "://" not in link and not (path.parent / link).exists()] == []


@pytest.mark.parametrize("path", [p for p in NOTEBOOKS if p.name not in NOT_WORKING], ids=name)
def test_server_names_come_from_the_environment(path):
    fixed = [line for text in cells(path, "code") for line in text.splitlines()
             if re.search(r"""["'][^"']*\b[qf]s-""", line) and "os.environ.get(" not in line and "== \"qs-metadata-store\"" not in line]
    assert fixed == []


def test_the_people_who_sign_in_have_accounts():
    accounts = (ROOT / "compose-configs/egeria-quickstart/PyegeriaWebHandler/personas.json").read_text()
    people = {user for path in NOTEBOOKS for text in cells(path, "code") for user in re.findall(r'user_id\s*=\s*"(\w+)"', text)}
    assert "calliequartile" in people
    assert [user for user in people if not re.search(rf"\b{user}\b", accounts)] == []


@pytest.mark.parametrize("path", [p for p in NOTEBOOKS if 'os.environ.get("EGERIA_USER")' in p.read_text().replace('\\"', '"')], ids=name)
def test_a_jupyter_without_a_user_is_told_what_to_do(path, monkeypatch):
    monkeypatch.delenv("EGERIA_USER", raising=False)
    first = cells(path, "code")[0]
    with pytest.raises(RuntimeError, match="Start-Here.md"):
        exec(first[:first.index("egeria_width")], {})


def test_the_sample_company_is_only_loaded_in_quickstart():
    code, = [c for c in cells(ROOT / "workbooks/loading-metadata/loading-content-packs.ipynb", "code") if "CocoCombo" in c]
    for store, loads in (("qs-metadata-store", 1), ("fs-metadata-store", 0)):
        loaded = []
        manager = type("Manager", (), {"add_archive_file": lambda self, *args: loaded.append(args)})()
        exec(code, {"metadata_store": store, "metadata_store_guid": "guid-of-" + store, "runtime_manager": manager})
        assert loaded == [("content-packs/CocoComboArchive.omarchive", "guid-of-" + store)] * loads


@pytest.mark.parametrize("folder", [ROOT / "workbooks/pyegeria", SAMPLES], ids=name)
@pytest.mark.parametrize("notebook", ["working-with-pyegeria.ipynb", "working_with_commands.ipynb"])
def test_glossaries_are_shown_as_a_table(folder, notebook):
    calls = [node for text in cells(folder / notebook, "code") if "display_glossaries(" in text or "help(" in text for node in ast.walk(ast.parse(text))
             if isinstance(node, ast.Call) and getattr(node.func, "id", "") in ("display_glossaries", "help")]
    shown, = [call for call in calls if call.func.id == "display_glossaries"]
    assert {k.arg: getattr(k.value, "value", None) for k in shown.keywords}["output_format"] == "TABLE"
    assert "display_glossaries" in [getattr(call.args[0], "id", "") for call in calls if call.func.id == "help"]


def test_the_starting_page_and_the_notebooks_say_what_does_not_work_yet():
    start = "\n".join(cells(ROOT / "workbooks/egeria-workbooks.ipynb", "markdown"))
    for path in NOTEBOOKS:
        if path.name in ("unity_catalog_viewer.ipynb", "publish-to-marquez.ipynb"):
            assert "not work" in cells(path, "markdown")[0]
            assert str(path.relative_to(ROOT / "workbooks")) in start
