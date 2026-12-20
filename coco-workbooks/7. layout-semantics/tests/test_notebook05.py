# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the Egeria project.
"""Notebook 05, Part 2: the three-way comparison on results recorded from Egeria folder surveys, the hand-written template against the
generated study, running the Egeria steps twice against a stand-in, and the committed notebook's form.

The tests that need pyegeria's directory-layout code or its layout recognizer skip without it."""
import contextlib
import io
import json
import re
import sys
import uuid
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import layout_egeria as le  # noqa: E402

NB = HERE / "05 conformance-and-drift.ipynb"
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "nb05"


def recorded(name):
    return le.conformance_result(json.loads((FIXTURES / f"{name}.json").read_text()))


# ---- reading Egeria's result --------------------------------------------------------------------------------------------------------

def test_recorded_results_are_read():
    assert (recorded("cae-clean")["violationCount"], recorded("cae-clean")["findings"]) == (0, [])
    faulty = recorded("cae-faulty")
    assert (faulty["violationCount"], faulty["checkedCount"], faulty["conformanceScore"]) == (3, 42, 92)
    assert ("missing", "run_2/report.pdf") in le.layout_keys(recorded("private")["findings"])


@pytest.mark.parametrize("properties", [
    {"conformanceScore": 100},
    {"conformanceScore": 100, "jsonProperties": "not json"},
    {"conformanceScore": 90, "jsonProperties": '{"checkedCount": 5, "violationCount": 2, "violations": []}'},
])
def test_an_unreadable_or_partial_result_is_not_zero_violations(properties):
    with pytest.raises(RuntimeError):
        le.conformance_result({"properties": properties})


# ---- the comparison -----------------------------------------------------------------------------------------------------------------

def rec(path, status, kind="structure", rule="R"):
    return {"path": path, "status": status, "kind": kind, "rule_id": rule}


def as_recognizer(findings):
    out = []
    for kind, path in le.layout_keys(findings):
        out.append(rec(path, "missing" if kind == "missing" else "unexpected"))
    return out


def test_three_engines_agree_on_a_recorded_result():
    found = recorded("private")["findings"]
    rows = le.compare(found, as_recognizer(found), found)
    assert len(rows) == 3 and {r["label"] for r in rows} == {"agree"}


def test_known_gaps_and_unexplained_differences_are_labelled():
    egeria = recorded("cae-faulty")["findings"]
    first, second, third = (f["offendingPath"] for f in egeria)
    recognizer = [rec(first, "misnamed", "naming"), rec(second, "unexpected"),
                  rec("manifest.json", "invalid-value", "content-type", "CT-x")]
    rows = {r["path"]: r for r in le.compare(egeria, recognizer, egeria)}
    assert rows[first]["label"].startswith("known gap 2")
    assert rows[second]["label"] == "agree"
    assert rows["manifest.json (CT-x)"]["label"].startswith("known gap 5")
    assert (rows[third]["label"], rows[third]["recognizer"]) == ("unexplained", "—")


def test_egeria_alone_missing_a_finding_is_unexplained():
    found = recorded("cae-faulty")["findings"]
    rows = le.compare(found, as_recognizer(found), found[:2])
    assert sorted(r["label"] for r in rows) == ["agree", "agree", "unexplained"]


def test_egeria_not_run_is_not_egeria_found_nothing():
    found = recorded("cae-faulty")["findings"]
    assert {r["Egeria"] for r in le.compare(found, as_recognizer(found))} == {"not run"}
    assert {r["label"] for r in le.compare(found, as_recognizer(found), [])} == {"unexplained"}


# ---- the hand-written template ------------------------------------------------------------------------------------------------------

def test_template_accepts_the_study_and_finds_exactly_the_injected_name_faults():
    layout = pytest.importorskip("pyegeria.layout")
    from samples import bids_gen

    template = (HERE / "bids-study-template.txt").read_text()
    clean, _ = bids_gen.generate(1, 6, 2, [])
    assert layout.check_layout(template, sorted(clean))["violationCount"] == 0
    spec = HERE / "samples" / "specs" / "drift-a.yaml"
    drifted, truth = bids_gen.generate(1, 6, 2, bids_gen.load_spec(spec))
    found = le.layout_keys(layout.check_layout(template, sorted(drifted))["findings"])
    assert {path for _, path in found} == {t["path"] for t in truth if t["kind"] != "content-type"}


# ---- the Egeria steps, run twice --------------------------------------------------------------------------------------------------------

class Fake:
    """Just enough of Egeria for the ensure_* and survey steps: it remembers what was created and counts every write."""

    def __init__(self, dl, statuses=("IN_PROGRESS", "COMPLETED")):
        self.dl, self.by_name, self.writes, self.links, self.segments = dl, {}, [], {}, {}
        self.statuses, self.reports = list(statuses), []
        self.schema = self.governance = self.curation = self.explorer = self.discovery = self

    specifications = False             # a platform without folder layout specifications (model 0583)

    def has_specifications(self):
        return self.specifications

    def _new(self, qualified_name, what):
        assert qualified_name not in self.by_name, f"duplicate {qualified_name}"
        self.writes.append(what)
        self.by_name[qualified_name] = str(uuid.uuid4())
        return self.by_name[qualified_name]

    def find_guid(self, qualified_name):
        return self.by_name.get(qualified_name)

    def create_directory_schema_type(self, qualified_name, *args, **kwargs):
        return self._new(qualified_name, "layout")

    def create_path_segment(self, parent, position, segment_type, name_pattern, *, qualified_name, required, multiple, **kwargs):
        guid = self._new(qualified_name, "segment")
        self.segments.setdefault(parent, []).append(
            {"guid": guid, "segmentType": segment_type, "namePattern": name_pattern, "required": required, "multiple": multiple})
        return guid

    def _tree(self, guid):
        return [dict(s, children=self._tree(s["guid"])) for s in self.segments.get(guid, [])]

    def get_directory_layout(self, guid):
        return {"segments": self._tree(guid), "rule": self.links.get(guid)}

    def create_layout_standard_rule(self, qualified_name, *args, **kwargs):
        return self._new(qualified_name, "rule")

    def link_design_to_implementation(self, rule, schema):
        self.writes.append("implemented-by")
        self.links[schema] = {"qualifiedName": le.RULE_QN}

    def create_folder_element_from_template(self, path, name, file_system, **kwargs):
        return self._new(f"FileFolder::{file_system}:{path}", "folder")

    def get_folder_layout(self, folder):
        if folder not in self.links:
            return None
        return {"rule": {"qualifiedName": le.RULE_QN}, "schemaType": {"qualifiedName": le.LAYOUT_QN}}

    def attach_governed_by_definition(self, folder, rule):
        self.writes.append("governed-by")
        self.links[folder] = True

    def initiate_file_folder_survey(self, folder, request_parameters):
        assert request_parameters == {"layoutAnalysis": "VALIDATE", "changeDetection": "NONE"}
        self.pending = str(uuid.uuid4())
        return str(uuid.uuid4())

    def get_element_by_guid(self, action):
        status = self.statuses.pop(0) if len(self.statuses) > 1 else self.statuses[0]
        if status == "COMPLETED":
            self.reports.append(self.pending)
        return {"properties": {"activityStatus": status}}

    def get_layout_conformance(self, folder, start_from, page_size):
        if start_from:
            return []
        data = {"layoutStandard": le.LAYOUT_QN, "checkedCount": 4, "violationCount": 0, "violations": []}
        return [{"guid": "annotation", "properties": {"annotationType": le.CONFORMANCE, "conformanceScore": 100,
                                                      "jsonProperties": json.dumps(data)}}] if self.reports else []

    def related(self, guid, relationship, start_at_end):
        # As Egeria does: ReportedAnnotation is (end 1 survey report, end 2 annotation), so from the wrong end there is nothing.
        if (relationship, start_at_end, guid) != ("ReportedAnnotation", 2, "annotation"):
            return []
        return [{"elementHeader": {"guid": report}} for report in self.reports]

    def get_path_violations(self, survey_report_guid, page_size):
        return []


def record(fake):
    template = (HERE / "bids-study-template.txt").read_text()
    quiet = lambda *a: None  # noqa: E731
    schema = le.ensure_layout(fake, template, say=quiet)
    rule = le.ensure_rule(fake, schema, say=quiet)
    return le.ensure_folder(fake, "trial-nb05-clean", "/deployments/work/trial-nb05-layouts/trial-nb05-clean", rule, say=quiet)


def test_recording_twice_creates_nothing_new():
    dl = pytest.importorskip("pyegeria.core.directory_layout")
    pytest.importorskip("pyegeria.layout")
    fake = Fake(dl)
    first = record(fake)
    writes = len(fake.writes)
    assert record(fake) == first and len(fake.writes) == writes
    assert all(name.startswith("trial-nb05-") or "/trial-nb05-" in name for name in fake.by_name)


def test_survey_returns_only_this_runs_report_and_says_when_it_fails():
    pytest.importorskip("pyegeria.layout")
    quiet = lambda *a: None  # noqa: E731
    fake = Fake(None)
    for _ in range(2):                                    # a second run: the earlier report must not be picked up
        fake.statuses = ["IN_PROGRESS", "COMPLETED"]
        assert le.survey_folder(fake, "f", every=0, say=quiet)["violationCount"] == 0
    with pytest.raises(RuntimeError, match="FAILED"):
        le.survey_folder(Fake(None, ["FAILED"]), "f", every=0, say=quiet)
    with pytest.raises(TimeoutError):
        le.survey_folder(Fake(None, ["IN_PROGRESS"]), "f", limit_seconds=0.01, every=0.02, say=quiet)


# ---- the switch ---------------------------------------------------------------------------------------------------------------------

class Signed(Fake):
    """The stand-in above, which also remembers who signed in."""

    def __init__(self):
        super().__init__(None)
        self.signed_in_as = []


def run_notebook(monkeypatch, shared, egeria, switch, user="someone", password="not-a-password"):
    """Run every code cell but the install, and return its names and what it printed."""
    monkeypatch.chdir(HERE)
    for name, value in {"LAYOUT_TRIAL_DIR": str(shared), "EGERIA_USER": user, "EGERIA_USER_PASSWORD": password}.items():
        monkeypatch.setenv(name, value) if value else monkeypatch.delenv(name, raising=False)

    def sign_in(server, url, as_user, secret):
        egeria.signed_in_as.append(as_user)
        return egeria

    def survey(explorer, folder, **kwargs):
        study = "changed" if folder == names["folders"]["trial-nb05-drifted"] else "clean"
        return dict(names["offline"][study], requestsForAction=names["offline"][study]["violationCount"])

    monkeypatch.setattr(le, "Egeria", sign_in)
    monkeypatch.setattr(le, "survey_folder", survey)
    names, out = {"__name__": "__main__"}, io.StringIO()
    with contextlib.redirect_stdout(out):
        for c in json.loads(NB.read_text(encoding="utf-8"))["cells"]:
            source = "".join(c["source"])
            if switch:
                source = source.replace("WRITE_TO_EGERIA = False ", "WRITE_TO_EGERIA = True ")
            if c["cell_type"] == "code" and not source.startswith("%"):
                exec(compile(source, c["id"], "exec"), names)
    return names, out.getvalue()


def test_run_all_writes_nothing_until_it_is_switched_on(monkeypatch, tmp_path):
    pytest.importorskip("pyegeria.layout")
    egeria = Signed()           # the password is set, as the quickstart does for every notebook
    names, out = run_notebook(monkeypatch, tmp_path, egeria, switch=False)
    assert names["egeria"] is None and egeria.signed_in_as == [] and egeria.writes == []
    assert list(tmp_path.iterdir()) == [], "nothing is copied to the shared folder"
    assert "WRITE_TO_EGERIA is False" in out and "Signed in" not in out
    assert out.count("Not run: WRITE_TO_EGERIA is False") == 2 and "Egeria was NOT checked: WRITE_TO_EGERIA is False" in out


@pytest.mark.parametrize("user, says", [("someone", "Signed in as someone (from EGERIA_USER)."),
                                        (None, "Signed in as peterprofile (the default).")])
def test_switched_on_it_records_and_says_who_is_signed_in(monkeypatch, tmp_path, user, says):
    pytest.importorskip("pyegeria.core.directory_layout")
    pytest.importorskip("pyegeria.layout")
    egeria = Signed()
    names, out = run_notebook(monkeypatch, tmp_path, egeria, switch=True, user=user)
    assert says in out and egeria.signed_in_as == [user or "peterprofile"]
    assert [egeria.writes.count(w) for w in ("layout", "rule", "folder", "governed-by")] == [1, 1, 2, 2]
    assert sorted(p.name for p in (tmp_path / "trial-nb05-layouts").iterdir()) == ["trial-nb05-clean", "trial-nb05-drifted"]
    assert "check_layout, the recognizer and Egeria." in out and "not-a-password" not in out


def test_switched_on_with_no_password_nobody_is_signed_in(monkeypatch, tmp_path):
    pytest.importorskip("pyegeria.layout")
    monkeypatch.setattr("getpass.getpass", lambda *a: "")
    egeria = Signed()
    names, out = run_notebook(monkeypatch, tmp_path, egeria, switch=True, password=None)
    assert egeria.signed_in_as == [] and egeria.writes == [] and "no password was given" in out


# ---- the committed notebook ---------------------------------------------------------------------------------------------------------

def test_notebook_is_committed_clean_and_holds_no_secret_or_local_path():
    cells = json.loads(NB.read_text())["cells"]
    assert all(not c.get("outputs") and c.get("execution_count") is None for c in cells if c["cell_type"] == "code")
    text = "\n".join("".join(c["source"]) for c in cells) + (HERE / "layout_egeria.py").read_text()
    assert not re.search(r"/Users/|user_pass\s*=\s*['\"]|PASSWORD['\"]\s*,\s*['\"]", text)
    assert "\nWRITE_TO_EGERIA = False " in text, "committed switched off"
    assert "Not wired up yet" not in text
    assert '%pip install -q "pyegeria==6.3.15"' in text, "the release pin at the top"
    assert not re.search(r"github\.com/odpi/egeria-python@[0-9a-f]{40}", text) and "Trial only" not in text, "no trial install left"


# ---- folder layout specifications (model 0583) ------------------------------------------------------------------------------------------

def spec_result(violations, checked=12, unchecked=3):
    """A conformance annotation in the form Egeria's folder survey writes against a specification: layoutSpecification, uncheckedCount
    and a ruleId on each violation (Egeria FolderSurveyService, origin/main 486eaf83f1, lines 1164-1195). The values are made up."""
    data = {"layoutSpecification": "DataFolderLayoutSpecification::trial-nb05-bids-dataset::1.0", "rule": "r", "checkedCount": checked,
            "uncheckedCount": unchecked, "violationCount": len(violations), "violations": violations, "enforcementMode": "ENFORCED"}
    return {"guid": "a", "properties": {"annotationType": le.CONFORMANCE, "conformanceScore": 90, "jsonProperties": json.dumps(data)}}


def test_a_specification_result_is_read_with_its_rules_and_new_kinds():
    found = [{"violationType": "MISNAMED", "offendingPath": "sub-01/anat/x.nii", "expectedPattern": "", "ruleId": "bids:NG-bids"},
             {"violationType": "INVALID_CONTENT_VALUE", "offendingPath": "dataset_description.json", "expectedPattern": "",
              "ruleId": "bids:CT-bidsversion"},
             {"violationType": "MISSING_REQUIRED", "offendingPath": "", "expectedPattern": "CHANGES", "ruleId": "bids:RQ-changes"}]
    r = le.conformance_result(spec_result(found))
    assert r["layoutModel"] == "specification" and r["layoutStandard"].startswith(le.SPECIFICATION_PREFIX)
    assert r["uncheckedCount"] == 3 and r["ruleIds"] == ["bids:CT-bidsversion", "bids:NG-bids", "bids:RQ-changes"]
    assert set(le.layout_keys(found)) == {("misnamed", "sub-01/anat/x.nii"), ("file content", "dataset_description.json"),
                                          ("missing", "CHANGES")}
    assert le.by_rule(found + [{"violationType": "TOO_MANY"}]) == {
        "bids:CT-bidsversion": 1, "bids:NG-bids": 1, "bids:RQ-changes": 1, "not recorded": 1}
    assert recorded("cae-clean")["layoutModel"] == "template"


class SpecFake(Fake):
    """The stand-in, on a platform with specifications: publish_specification is replaced, and the rule binding is remembered."""

    specifications = True

    def __init__(self):
        super().__init__(None)
        self.bound, self.governed, self.published = {}, {}, []

    def related(self, guid, relationship, start_at_end):
        if relationship == "DataFolderLayoutDefinition":
            assert start_at_end == 1, "the rule is at end 1"
            return [{"elementHeader": {"guid": g}} for g in self.bound.get(guid, [])]
        if relationship == "GovernedBy":
            assert start_at_end == 2, "the folder is at end 2"
            return [{"elementHeader": {"guid": g}} for g in self.governed.get(guid, [])]
        return super().related(guid, relationship, start_at_end)

    def attach_governed_by_definition(self, folder, rule):
        self.writes.append("governed-by")
        self.governed.setdefault(folder, []).append(rule)


@pytest.fixture
def spec_fake(monkeypatch):
    pytest.importorskip("pyegeria.layout.publish")
    import pyegeria.layout.publish as publish
    fake = SpecFake()

    def publish_specification(client, translation, *, rule_guid=None, bases=None):
        assert client is fake
        fake.published.append((translation.qualified_name, rule_guid, dict(bases or {})))
        guid = fake.by_name.setdefault(translation.qualified_name, str(uuid.uuid4()))
        if rule_guid:
            fake.bound.setdefault(rule_guid, [])
            if guid not in fake.bound[rule_guid]:
                fake.bound[rule_guid].append(guid)
        return publish.PublishResult(specification_guid=guid, qualified_name=translation.qualified_name)

    monkeypatch.setattr(publish, "publish_specification", publish_specification)
    return fake


def shipped(name):
    yaml = pytest.importorskip("yaml")
    from pyegeria.layout.profiles import SHIPPED_DIR
    return yaml.safe_load((SHIPPED_DIR / f"{name}.yaml").read_text(encoding="utf-8"))


def publish_bids(fake):
    quiet = lambda *a: None  # noqa: E731
    return le.ensure_specification(fake, shipped("bids-dataset"), "trial-nb05-LayoutStandardRule::bids-dataset::1",
                                   extended={"generic-relevance": shipped("generic-relevance")}, say=quiet)


def test_a_profile_is_published_under_a_trial_name_bound_to_its_rule_and_twice_is_once(spec_fake):
    first = publish_bids(spec_fake)
    profile = shipped("bids-dataset")
    assert first["qualifiedName"] == le.specification_name("trial-nb05-bids-dataset", profile["version"])
    assert spec_fake.bound[first["rule"]] == [first["specification"]]
    names = [n for n, _, _ in spec_fake.published]
    assert all("::trial-nb05-" in n for n in names), "nothing is published under a profile's own name"
    if first["translation"].extends:                        # a base with rules of its own goes first, and its GUID is given by its id
        assert names[0] != first["qualifiedName"] and set(spec_fake.published[-1][2]) == set(first["translation"].extends)
    writes = list(spec_fake.writes)
    again = publish_bids(spec_fake)
    assert (again["specification"], again["rule"]) == (first["specification"], first["rule"]) and spec_fake.writes == writes
    folder = le.ensure_folder(spec_fake, "trial-nb05-clean", "/deployments/work/x", first["rule"], layout_qn=first["qualifiedName"],
                              say=lambda *a: None)
    le.ensure_folder(spec_fake, "trial-nb05-clean", "/deployments/work/x", first["rule"], layout_qn=first["qualifiedName"], say=lambda *a: None)
    assert spec_fake.governed[folder] == [first["rule"]] and spec_fake.writes.count("governed-by") == 1


def test_each_model_refuses_the_other_platform(spec_fake):
    with pytest.raises(RuntimeError, match="0583"):
        le.ensure_layout(spec_fake, (HERE / "bids-study-template.txt").read_text(), say=lambda *a: None)
    spec_fake.specifications = False
    with pytest.raises(RuntimeError, match="no folder layout specifications"):
        publish_bids(spec_fake)
    spec_fake.specifications = None
    with pytest.raises(RuntimeError, match="could not be read"):
        publish_bids(spec_fake)
    assert spec_fake.published == [] and spec_fake.writes == []


def test_switched_on_with_specifications_it_publishes_the_profile_and_does_not_compare_row_by_row(monkeypatch, tmp_path, spec_fake):
    spec_fake.signed_in_as = []
    names, out = run_notebook(monkeypatch, tmp_path, spec_fake, switch=True)
    assert names["model"] == "specification" and names["layout_qn"].startswith("DataFolderLayoutSpecification::trial-nb05-bids-dataset::")
    assert "layout" not in spec_fake.writes and spec_fake.writes.count("governed-by") == 2
    assert "profile rules are not carried by the specification" in out
    assert "compares two checkers, not three" in out and "has no answer key in this notebook yet" in out
