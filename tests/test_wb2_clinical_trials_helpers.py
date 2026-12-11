# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the ODPi Egeria project.
"""WB2 (coco-workbooks/2. clinical-trials/receive-data-from-hospitals.ipynb): the helper cells wait for the processes
set-up-clinical-trial creates in the background, stop with a clear error when one never comes, and reuse a project that
already exists. The helper cells are run from the notebook itself, with a fake Egeria client and a fake clock."""
import json
import time
from datetime import datetime
from pathlib import Path

import pytest

NOTEBOOK = Path(__file__).resolve().parents[1] / "coco-workbooks" / "2. clinical-trials" / "receive-data-from-hospitals.ipynb"
NOT_FOUND = "No elements found"


def _cell(marker: str) -> str:
    cells = [c for c in json.loads(NOTEBOOK.read_text())["cells"] if c["cell_type"] == "code"]
    found = [("".join(c["source"])) for c in cells if marker in "".join(c["source"])]
    assert len(found) == 1, marker
    return found[0]


@pytest.fixture
def clock(monkeypatch):
    """time.monotonic and time.sleep on a fake clock: sleeping moves it on, nothing really waits."""
    state = {"now": 1000.0, "sleeps": []}
    monkeypatch.setattr(time, "monotonic", lambda: state["now"])

    def sleep(seconds):
        state["sleeps"].append(seconds)
        state["now"] += seconds
    monkeypatch.setattr(time, "sleep", sleep)
    return state


@pytest.fixture
def wb2(clock):
    """The notebook's helper cells, run as the notebook runs them (the globals they read are set here)."""
    ns = {"datetime": datetime, "catalog_guid": "cat-1", "onboarding_pipeline_guid": "pipe-1"}
    for name in ("data_lake_volume_template_guid", "data_lake_schema_template_guid", "data_lake_file_template_guid",
                 "landing_area_directory_template_guid", "landing_area_file_template_guid",
                 "validated_weekly_files_template_guid", "postgres_server_name", "postgres_host_identifier",
                 "postgres_port_number", "secrets_store_path_name", "postgres_secrets_collection_name",
                 "postgres_database_name"):
        ns[name] = name
    exec(_cell("def wait_for_element_guid("), ns)
    exec(_cell("def add_file_to_landing_area("), ns)
    return ns


class FakeEgeria:
    """Answers each qualified name from a list of answers, one per lookup (the last answer repeats)."""

    def __init__(self, answers=None):
        self.answers = {k: list(v) for k, v in (answers or {}).items()}
        self.lookups, self.started = [], []

    def get_element_guid_by_unique_name(self, name):
        self.lookups.append(name)
        queue = self.answers.get(name, [NOT_FOUND])
        answer = queue.pop(0) if len(queue) > 1 else queue[0]
        if isinstance(answer, Exception):
            raise answer
        return answer

    def initiate_gov_action_process(self, name, *args):
        self.started.append(("process", name, args))
        return "action-" + name

    def initiate_gov_action_type(self, name, *args):
        self.started.append(("type", name, args))
        return "action-" + name


# ---- wait_for_element_guid ---------------------------------------------------------------------------------------------------------------
def test_an_element_already_there_is_returned_at_once(wb2, clock):
    client = FakeEgeria({"P": ["guid-1"]})
    assert wb2["wait_for_element_guid"](client, "P") == "guid-1"
    assert clock["sleeps"] == [] and client.lookups == ["P"]


def test_an_element_that_appears_later_is_waited_for_with_back_off(wb2, clock):
    client = FakeEgeria({"P": [NOT_FOUND, NOT_FOUND, None, NOT_FOUND, "guid-1"]})
    assert wb2["wait_for_element_guid"](client, "P") == "guid-1"
    assert clock["sleeps"] == [1.0, 2.0, 4.0, 8.0]


def test_a_not_found_exception_counts_as_not_there_yet(wb2, clock):
    client = FakeEgeria({"P": [wb2["PyegeriaNotFoundException"](None) if wb2["PyegeriaNotFoundException"] is not LookupError
                               else LookupError("nf"), "guid-1"]})
    assert wb2["wait_for_element_guid"](client, "P") == "guid-1"


def test_an_element_that_never_appears_stops_with_a_clear_error_after_the_limit(wb2, clock):
    client = FakeEgeria()
    with pytest.raises(TimeoutError) as raised:
        wb2["wait_for_element_guid"](client, "ClinicalTrials::PROJ-X::set-up-data-lake")
    message = str(raised.value)
    assert "ClinicalTrials::PROJ-X::set-up-data-lake" in message and "120 s" in message and "PROCESS_WAIT_SECONDS" in message
    assert sum(clock["sleeps"]) == pytest.approx(120.0) and max(clock["sleeps"]) == 10.0


def test_the_limit_is_a_named_setting(wb2, clock):
    assert wb2["PROCESS_WAIT_SECONDS"] == 120
    with pytest.raises(TimeoutError, match="after waiting 5 s"):
        wb2["wait_for_element_guid"](FakeEgeria(), "P", timeout=5)


def test_another_error_is_not_swallowed(wb2, clock):
    client = FakeEgeria({"P": [PermissionError("401")]})
    with pytest.raises(PermissionError):
        wb2["wait_for_element_guid"](client, "P")


# ---- the process helpers raise instead of returning None ---------------------------------------------------------------------------------
HELPERS = {
    "nominate_hospital": (("PROJ-X", "hosp-1", "person-1"), "ClinicalTrials::PROJ-X::nominate-hospital"),
    "set_up_data_lake": (("PROJ-X", "Project X", "project-x", "project_x"), "ClinicalTrials::PROJ-X::set-up-data-lake"),
    "certify_hospital": (("PROJ-X", "hosp-1"), "ClinicalTrials::PROJ-X::certify-hospital"),
    "onboard_hospital": (("PROJ-X", "project-x", "hosp-1", "oak-dene"), "ClinicalTrials::PROJ-X::onboard-hospital"),
}


@pytest.mark.parametrize("helper", sorted(HELPERS))
def test_a_helper_whose_process_never_appears_raises_and_starts_nothing(helper, wb2, clock):
    args, process = HELPERS[helper]
    client = FakeEgeria()
    with pytest.raises(TimeoutError, match=process):
        wb2[helper](client, *args)
    assert client.started == []


@pytest.mark.parametrize("helper", sorted(HELPERS))
def test_a_helper_waits_for_its_process_then_starts_it(helper, wb2, clock):
    args, process = HELPERS[helper]
    client = FakeEgeria({process: [NOT_FOUND, NOT_FOUND, "proc-guid"]})
    result = wb2[helper](client, *args)
    assert result is not None
    assert [s[1] for s in client.started] == [process]


def test_onboarding_returns_the_landing_area_folder(wb2, clock):
    client = FakeEgeria({"ClinicalTrials::PROJ-X::onboard-hospital": ["proc-guid"]})
    folder = wb2["onboard_hospital"](client, "PROJ-X", "project-x", "hosp-1", "oak-dene")
    assert folder == "landing-area/hospitals/oak-dene/clinical-trials/project-x"


def test_a_file_without_a_landing_area_folder_is_refused_with_the_cause(wb2, clock):
    client = FakeEgeria()
    with pytest.raises(ValueError, match="not onboarded"):
        wb2["add_file_to_landing_area"](client, "loading-bay/sample-data/x", None, "1")
    assert client.started == []


# ---- set_up_clinical_trial always runs (Egeria's set-up finds each element before it creates it) ------------------------------------------
SETUP_ARGS = ("parent", "owner", "manager", "pm", "de", "id", "ds", "PROJ-X", "Project X", "about X")
SET_UP = "ClinicalTrials@CocoPharmaceuticals::set-up-clinical-trial"


def test_a_new_project_is_set_up(wb2, clock):
    client = FakeEgeria()
    assert wb2["set_up_clinical_trial"](client, *SETUP_ARGS) == "action-" + SET_UP
    assert [s[:2] for s in client.started] == [("type", SET_UP)]


def test_a_project_that_exists_without_its_processes_is_set_up_again_and_then_its_processes_are_found(wb2, clock):
    """The half-done case: the project exists, its processes don't. Set-up runs again (it creates only what is missing),
    and the helpers then wait for the processes it creates."""
    client = FakeEgeria({"Project::PROJ-X::Project X": ["proj-guid"],
                         "ClinicalTrials::PROJ-X::set-up-data-lake": [NOT_FOUND, NOT_FOUND, "proc-guid"]})
    assert wb2["set_up_clinical_trial"](client, *SETUP_ARGS) == "action-" + SET_UP
    assert wb2["set_up_data_lake"](client, "PROJ-X", "Project X", "project-x", "project_x") == "populate_project_x_sandbox"
    assert [s[1] for s in client.started] == [SET_UP, "ClinicalTrials::PROJ-X::set-up-data-lake"]


def test_set_up_does_not_look_for_the_project_first(wb2, clock):
    client = FakeEgeria({"Project::PROJ-X::Project X": ["proj-guid"]})
    wb2["set_up_clinical_trial"](client, *SETUP_ARGS)
    assert client.lookups == []


def test_the_notebook_has_no_outputs():
    cells = json.loads(NOTEBOOK.read_text())["cells"]
    assert not any(c.get("outputs") for c in cells if c["cell_type"] == "code")
