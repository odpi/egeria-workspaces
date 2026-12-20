# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the Egeria project.
"""Notebook 08: it runs from top to bottom with no Egeria, its numbers match the planted faults, and Part 2 is run twice against a
stand-in that follows folder links as Egeria's folder survey does (a folder with no link is left out, with no error).

Running the notebook needs a pyegeria that carries a profile's ignore rules into a layout (6.3.13); without it those tests skip."""
import contextlib
import io
import json
import os
import re
import sys
import uuid
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import layout_egeria as le  # noqa: E402

NB = HERE / "08 one-store-many-layouts.ipynb"
SEES = "/deployments/work"


def cells():
    return json.loads(NB.read_text(encoding="utf-8"))["cells"]


@pytest.fixture
def needs_new_pyegeria():
    layout = pytest.importorskip("pyegeria.layout")
    import yaml
    from pyegeria.layout.profiles import SHIPPED_DIR
    from samples import fea_sweep_gen
    load = lambda n: yaml.safe_load((SHIPPED_DIR / f"{n}.yaml").read_text())  # noqa: E731
    template = layout.profile_to_template(load("fea-sweep"), {"generic-relevance": load("generic-relevance")}).template
    if layout.check_layout(template, sorted(fea_sweep_gen.generate(1)[0]))["violationCount"]:
        pytest.skip("this pyegeria does not carry a profile's ignore rules into a layout")


def run(monkeypatch, shared=None, egeria=None, switch=True):
    """Run every code cell but the install, with Part 2 switched on unless `switch` is False. Returns (the notebook's variables, what it
    printed)."""
    monkeypatch.chdir(HERE)
    for name in [n for n in os.environ if n.startswith(("EGERIA_", "LAYOUT_TRIAL_"))]:
        monkeypatch.delenv(name)
    monkeypatch.setenv("LAYOUT_TRIAL_DIR", str(shared or HERE / "no-such-folder"))
    monkeypatch.setattr("getpass.getpass", lambda *a: "")
    if egeria is not None:
        monkeypatch.setenv("EGERIA_USER_PASSWORD", "not-a-password")
        monkeypatch.setattr(le, "Egeria", lambda *a: egeria)
        monkeypatch.setattr(le.time, "sleep", lambda s: None)
    names, out = {"__name__": "__main__"}, io.StringIO()
    with contextlib.redirect_stdout(out):
        for c in cells():
            source = "".join(c["source"])
            if switch:
                source = source.replace("WRITE_TO_EGERIA = False ", "WRITE_TO_EGERIA = True ")
            if c["cell_type"] == "code" and not source.startswith("%"):
                exec(compile(source, c["id"], "exec"), names)
    return names, out.getvalue()


# ---- with no Egeria ---------------------------------------------------------------------------------------------------------------------

@pytest.mark.usefixtures("needs_new_pyegeria")
def test_it_runs_with_no_egeria_and_matches_the_planted_faults(monkeypatch):
    names, out = run(monkeypatch)
    counts = {n: c["violationCount"] for n, c in names["checks"].items()}
    assert counts == {"research-store": 0, "sweep-a": 0, "sweep-b": 3, "study-1": 0}
    assert names["checks"]["research-store"]["checkedCount"] == 5, "the store's layout judges its own folders only"
    assert sorted(f["class"] for f in names["planted"]) == [
        "missing-input-deck", "off-grammar-case-name", "off-grid-value", "unexpected-top-level-folder"]
    assert [f["status"] for f in names["only_profile"]["sweep-b"]] == ["off-grid"]
    assert out.count("Not run:") == 3 and "Not compared" in out and "NOT CHECKED" not in out
    assert not names["WORK"].exists()


@pytest.mark.usefixtures("needs_new_pyegeria")
def test_run_all_writes_nothing_until_it_is_switched_on(monkeypatch, tmp_path):
    monkeypatch.setattr(le, "Egeria", lambda *a: None)
    fake = Fake(tmp_path)           # with this, run() sets a password, as the quickstart does for every notebook
    names, out = run(monkeypatch, shared=tmp_path, egeria=fake, switch=False)
    assert names["egeria"] is None and "WRITE_TO_EGERIA is False" in out and "Signed in" not in out
    assert fake.writes == [] and list(tmp_path.iterdir()) == []


@pytest.mark.usefixtures("needs_new_pyegeria")
def test_a_real_egeria_found_what_the_notebook_finds(monkeypatch):
    """tests/fixtures/notebook08_first_run.json: both surveys of the notebook's first run against a real Egeria, without its GUIDs."""
    real = json.loads((HERE / "tests" / "fixtures" / "notebook08_first_run.json").read_text(encoding="utf-8"))
    names, _ = run(monkeypatch)
    assert [n for n, r in real["first"].items() if r is None] == ["sweep-b"], "not linked, so left out"
    for name, check in names["checks"].items():
        there = real["second"][name]
        assert there["checkedCount"] == check["checkedCount"]
        assert names["problems"](there["findings"]) == names["problems"](check["findings"])
        assert real["first"][name] in (None, there)


@pytest.mark.usefixtures("needs_new_pyegeria")
def test_with_no_password_nothing_is_signed_in(monkeypatch, tmp_path):
    monkeypatch.setattr(le, "Egeria", lambda *a: pytest.fail("signed in without a password"))
    names, out = run(monkeypatch, shared=tmp_path)
    assert names["egeria"] is None and "no password was given" in out


# ---- with a stand-in for Egeria ---------------------------------------------------------------------------------------------------------

class Fake:
    """Enough of Egeria for Part 2. Nothing can be made twice, and a survey checks the folders it reaches through folder links."""

    def __init__(self, shared):
        self.shared = Path(shared)
        self.by_name, self.writes, self.segments, self.rule_of, self.governed = {}, [], {}, {}, {}
        self.parent, self.path, self.reports, self.modes = {}, {}, {}, set()
        self.assets = self.curation = self.discovery = self.explorer = self.governance = self.schema = self

    specifications = False             # a platform without folder layout specifications (model 0583)

    def has_specifications(self):
        return self.specifications

    def _new(self, qualified_name, what):
        assert qualified_name not in self.by_name, f"duplicate {qualified_name}"
        self.writes.append(what)
        self.by_name[qualified_name] = str(uuid.uuid4())
        return self.by_name[qualified_name]

    def name_of(self, guid):
        return next(n for n, g in self.by_name.items() if g == guid)

    def find_guid(self, qualified_name):
        return self.by_name.get(qualified_name)

    def create_directory_schema_type(self, qualified_name, *args, **kwargs):
        return self._new(qualified_name, "layout")

    def create_path_segment(self, parent, position, segment_type, pattern, *, qualified_name, required, multiple, **kwargs):
        guid = self._new(qualified_name, "segment")
        self.segments.setdefault(parent, []).append(
            {"guid": guid, "segmentType": segment_type, "namePattern": pattern, "required": required, "multiple": multiple})
        return guid

    def _tree(self, guid):
        return [dict(s, children=self._tree(s["guid"])) for s in self.segments.get(guid, [])]

    def get_directory_layout(self, guid):
        rule = self.rule_of.get(guid)
        return {"segments": self._tree(guid), "rule": rule and {"qualifiedName": self.name_of(rule)}}

    def create_layout_standard_rule(self, qualified_name, *args, enforcement_mode, **kwargs):
        self.modes.add(enforcement_mode)
        return self._new(qualified_name, "rule")

    def link_design_to_implementation(self, rule, schema):
        self.writes.append("implemented-by")
        self.rule_of[schema] = rule

    def create_folder_element_from_template(self, path, name, file_system, **kwargs):
        guid = self._new(f"FileFolder::{file_system}:{path}", "folder")
        self.path[guid] = path
        return guid

    def attach_governed_by_definition(self, folder, rule):
        self.writes.append("governed-by")
        self.governed[folder] = next(s for s, r in self.rule_of.items() if r == rule)

    def get_folder_layout(self, folder):
        schema = self.governed.get(folder)
        return schema and {"rule": self.get_directory_layout(schema)["rule"], "schemaType": {"qualifiedName": self.name_of(schema)}}

    def link_folder_hierarchy(self, outer, inner):
        assert inner not in self.parent, "a second parent"
        self.writes.append("folder-link")
        self.parent[inner] = outer

    def related(self, guid, relationship, start_at_end):
        assert start_at_end == 2
        if relationship == "FolderHierarchy":
            return [{"elementHeader": {"guid": self.parent[guid]}}] if guid in self.parent else []
        return [{"elementHeader": {"guid": self.reports[guid][0]}}]

    def initiate_file_folder_survey(self, folder, request_parameters):
        from pyegeria.core import directory_layout as dl
        from pyegeria.layout import check_layout
        assert request_parameters == {"layoutAnalysis": "VALIDATE", "changeDetection": "NONE"}
        report, reached = str(uuid.uuid4()), [folder]
        for outer in reached:
            reached += [inner for inner, parent in self.parent.items() if parent == outer]
            if outer not in self.governed:
                continue
            root = self.shared / Path(self.path[outer]).relative_to(SEES)
            files = sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())
            found = check_layout(dl.segments_to_template(self._tree(self.governed[outer])), files)
            data = {"layoutStandard": self.name_of(self.governed[outer]), "checkedCount": found["checkedCount"],
                    "violationCount": found["violationCount"], "violations": found["findings"]}
            self.reports[str(uuid.uuid4())] = (report, outer, {
                "annotationType": le.CONFORMANCE, "conformanceScore": found["conformanceScore"], "jsonProperties": json.dumps(data)})
        return str(uuid.uuid4())

    def get_element_by_guid(self, action):
        return {"properties": {"activityStatus": "COMPLETED"}}

    def get_layout_conformance(self, folder, start_from, page_size):
        found = [{"guid": g, "properties": p} for g, (_, about, p) in self.reports.items() if about == folder]
        return found[start_from:start_from + page_size]

    def get_path_violations(self, survey_report_guid, page_size):
        return []


@pytest.mark.usefixtures("needs_new_pyegeria")
def test_a_missing_link_leaves_a_study_out_and_a_second_run_adds_nothing(monkeypatch, tmp_path):
    fake = Fake(tmp_path)
    names, out = run(monkeypatch, shared=tmp_path, egeria=fake)
    assert {n: bool(r) for n, r in names["first"].items()} == {"research-store": True, "sweep-a": True, "sweep-b": False, "study-1": True}
    assert "NOT CHECKED" in out and "One survey checked all four folders" in out
    assert {n: r["violationCount"] for n, r in names["second"].items()} == {"research-store": 0, "sweep-a": 0, "sweep-b": 3, "study-1": 0}
    assert {w: fake.writes.count(w) for w in ("layout", "rule", "folder", "folder-link")} == {
        "layout": 3, "rule": 3, "folder": 6, "folder-link": 5}, "what Part 2 says it writes"
    assert fake.modes == {"advisory"} and "Signed in as peterprofile (the default)." in out
    assert all(name.startswith("trial-nb08-") or "/trial-nb08-" in name for name in fake.by_name)
    assert "not-a-password" not in out

    writes = len(fake.writes)
    names, out = run(monkeypatch, shared=tmp_path, egeria=fake)
    assert len(fake.writes) == writes and "linked by an earlier run" in out and all(names["first"].values())


def test_every_page_of_results_is_read():
    class Pages:
        def get_layout_conformance(self, folder, start_from, page_size):
            return {0: ["a"] * 99, 100: [], 200: ["newest"]}.get(start_from, [])

    egeria = type("E", (), {"discovery": Pages()})
    assert le._conformance(egeria, "f")[-1] == "newest", "a short or an empty page is not the end"
    with pytest.raises(RuntimeError, match="partial"):
        le._conformance(egeria, "f", most=3)


def test_a_folder_with_another_parent_is_left_alone():
    fake = Fake(".")
    fake.parent["inner"] = "elsewhere"
    with pytest.raises(RuntimeError, match="expected one parent"):
        le.ensure_link(fake, "outer", "inner", "outer to inner", say=lambda *a: None)
    assert fake.writes == []


# ---- the committed notebook -------------------------------------------------------------------------------------------------------------

def test_notebook_is_committed_clean_and_holds_no_secret_or_local_path():
    assert all(not c.get("outputs") and c.get("execution_count") is None for c in cells() if c["cell_type"] == "code")
    text = "\n".join("".join(c["source"]) for c in cells())
    assert not re.search(r"/Users/|user_pass\s*=\s*['\"]|PASSWORD['\"]\s*,\s*['\"]", text)
    assert '%pip install -q "pyegeria==6.3.15"' in text
    assert "08%20one-store-many-layouts.ipynb" in (HERE / "README.md").read_text(encoding="utf-8")


@pytest.mark.usefixtures("needs_new_pyegeria")
def test_on_a_platform_with_specifications_part_2_says_why_and_records_nothing(monkeypatch, tmp_path):
    fake = Fake(tmp_path)
    fake.specifications = True
    names, out = run(monkeypatch, shared=tmp_path, egeria=fake)
    assert fake.writes == [] and names["egeria"] is None
    assert "Not run: this platform has folder layout specifications (model 0583)" in out
    fake.specifications = None
    names, out = run(monkeypatch, shared=tmp_path, egeria=fake)
    assert fake.writes == [] and "could not be read" in out
