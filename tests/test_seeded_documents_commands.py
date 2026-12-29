"""The documents the data-initialization batches run hold only commands that can succeed on a fresh install.

A batch runs every command Dr.Egeria finds in its files, tutorials included, whether the author meant it as an example or
not. This reads each file with Dr.Egeria's own parser, with no platform, and refuses what can only fail: a command cut out of
an indented example, a placeholder left as a value, text after a command read as part of its last value, and, in a tutorial,
a dashboard sheet or report that nothing before it creates.
"""
import json
import re
from pathlib import Path

import pytest

extraction = pytest.importorskip("md_processing.v2.extraction")

ROOT = Path(__file__).resolve().parent.parent
INBOXES = [ROOT / f"exchange-{stack}" / "loading-bay" / "dr-egeria-inbox" for stack in ("quickstart", "freshstart")]
TUTORIAL = INBOXES[0] / "Local Dashboards" / "LOCAL_DASHBOARDS_TUTORIAL.md"


def seeded_files() -> list[Path]:
    out = []
    for batch in sorted(b for inbox in INBOXES for b in inbox.rglob("_batch.json")):
        for entry in json.loads(batch.read_text(encoding="utf-8")).get("files", []):
            name = entry if isinstance(entry, str) else entry.get("file") or entry.get("name") or ""
            if name.endswith(".md"):
                out.append(batch.parent / name)
    return out


def commands(text: str) -> list:
    return [c for c in extraction.UniversalExtractor(text).extract_commands() if c.is_command]


def problems(text: str) -> list[str]:
    out = []
    for c in commands(text):
        where = f"line {c.start_line} ({c.verb} {c.object_type})"
        heading = next(ln for ln in c.raw_block.splitlines() if ln.strip() and not re.match(r"^\s*[_-]{3,}\s*$", ln))
        if heading[:1].isspace():
            out.append(f"{where}: an indented example is run as a command; a rule (___) inside it starts a new block")
        for label, value in c.attributes.items():
            if re.search(r"^<[^>\n]+>\s*$", value.strip().split("\n")[0]):
                out.append(f"{where}: {label} is still a placeholder")
            if value.count("```") % 2:
                out.append(f"{where}: {label} runs on past its code block; end the command with ___")
    return out


@pytest.mark.parametrize("path", seeded_files(), ids=lambda p: p.name)
def test_every_command_in_a_seeded_document_can_run(path):
    assert path.exists(), path
    assert problems(path.read_text(encoding="utf-8")) == []


def test_the_dashboards_tutorial_makes_what_it_links():
    sheets, reports, names = set(), set(), []
    for c in commands(TUTORIAL.read_text(encoding="utf-8")):
        name = f"{c.verb} {c.object_type}"
        names.append(name)
        a = c.attributes
        if name == "Create Dashboard Sheet":
            sheets.add(a["Display Name"])
        elif name == "Create Report":
            reports.add(a["Display Name"])
        else:
            assert a["Dashboard Sheet Name"] in sheets, (c.start_line, a["Dashboard Sheet Name"])
            assert "Report Name" not in a or a["Report Name"] in reports, (c.start_line, a["Report Name"])
    assert names == ["Create Dashboard Sheet", "Create Report", "Link Report to Dashboard Sheet",
                     "Add Text on Dashboard Sheet", "Link Report to Dashboard Sheet"]


def test_the_portals_copy_of_the_tutorial_has_the_same_commands():
    """That copy has a section of its own as well, which no batch runs."""
    copy = [(c.verb, c.object_type, c.attributes) for c in commands((ROOT / "portal-docs/tutorials/local-dashboards.md").read_text(encoding="utf-8"))]
    for c in commands(TUTORIAL.read_text(encoding="utf-8")):
        assert (c.verb, c.object_type, c.attributes) in copy, c.start_line


def test_the_check_sees_each_fault():
    indented = "    ## Create Report\n    ### Display Name\n    A\n\n    ___\n\n    ## Create Report\n    ### Display Name\n    B\n"
    assert "indented example" in problems(indented)[0]
    open_ended = "```markdown\n## Create Report\n### Display Name\n<your-report>\n```\n\nText after it.\n"
    said = " ".join(problems(open_ended))
    assert "placeholder" in said and "past its code block" in said
