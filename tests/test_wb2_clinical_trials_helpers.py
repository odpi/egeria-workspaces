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
    ns = {"datetime": datetime, "project_identifier": "PROJ-X", "catalog_guid": "cat-1", "onboarding_pipeline_guid": "pipe-1"}
    for name in ("data_lake_volume_template_guid", "data_lake_schema_template_guid", "data_lake_file_template_guid",
                 "landing_area_directory_template_guid", "landing_area_file_template_guid",
                 "validated_weekly_files_template_guid", "postgres_server_name", "postgres_host_identifier",
                 "postgres_port_number", "secrets_store_path_name", "postgres_secrets_collection_name",
                 "postgres_database_name"):
        ns[name] = name
    exec(_cell("def wait_for_element_guid("), ns)
    exec(_cell("def add_file_to_landing_area("), ns)
    return ns


def _action(status, message=""):
    """An engine action element as Egeria's metadata expert returns it: every property as a string; no status at first."""
    props = {"requestType": "x", **({"activityStatus": status} if status else {}), **({"completionMessage": message} if message else {})}
    return {"elementGUID": "ea-1", "type": {"typeName": "EngineAction"}, "elementProperties": {"propertiesAsStrings": props}}


def process_graph(*actions):
    """What Egeria returns for a process of one step, as the reads the notebook makes: the process, linked to its step."""
    over = bool(actions) and actions[-1][0] in ("COMPLETED", "INVALID", "FAILED", "CANCELLED", "ABANDONED", "IGNORED")
    props = {"activityStatus": actions[-1][0], "completionTime": "2"} if over else {}
    return {"startingElement": {"elementGUID": "pi-1", "type": {"typeName": "GovernanceActionProcessInstance"},
                                "elementProperties": {"propertiesAsStrings": props}},
            "elementList": [{"type": {"typeName": "GovernanceActionExecutor"}, "element": {"type": {"typeName": "GovernanceEngine"}}}]
            + [{"type": {"typeName": "ActionRequester"}, "elementAtEnd1": False, "element": _action(*a)} for a in actions]}


def action_graph(status, message=""):
    """An engine action that was started on its own: nothing is linked to it, so Egeria finds no related elements for it, and
    it is answered only when it is read itself."""
    return _action(status, message)


REFUSED = ("GOVERNANCE-ACTION-SAMPLES-400-002 The onboard-hospital governance action service has detected that hospital Old Market "
           "is not certified")


ONBOARDING = "Coco::GovernanceActionProcess::PROJ-X::Oak Dene Hospital::WeeklyMeasurements::Onboarding"


class FakeEgeria:
    """Answers each qualified name from a list of answers, one per lookup (the last answer repeats). `ends` does the same
    for what each started step's status read returns; a step without one has completed."""

    def __init__(self, answers=None, ends=None):
        self.answers = {k: list(v) for k, v in (answers or {}).items()}
        self.ends = {"action-" + k: list(v) for k, v in (ends or {}).items()}
        self.lookups, self.started, self.reads, self.onboarding = [], [], [], "onboarding"
        self.refreshes, self.refresh_error, self.ignored, self.found = 0, None, 0, 0
        self.hospital = NOT_FOUND
        self.runs, self.run_ends, self.appears_after = ["run-0"], process_graph(("COMPLETED",)), 0       # one earlier run

    def get_all_related_elements(self, guid, graph_query_depth=5):
        if guid == "ea-1":                      # the step of the process that was read last
            return {"startingElement": self.step, "elementList": []}
        if guid.startswith("run-"):
            self.step = self.run_ends["elementList"][-1]["element"]
            return self.run_ends
        self.reads.append(guid)
        if guid == "hosp-1":
            if isinstance(self.hospital, Exception):
                raise self.hospital
            return self.hospital
        queue = self.ends.get(guid, [process_graph(("COMPLETED",))])
        graph = queue.pop(0) if len(queue) > 1 else queue[0]
        self.alone = NOT_FOUND
        if isinstance(graph, dict) and "startingElement" not in graph:
            self.alone = graph
            return NOT_FOUND
        self.step = next((e["element"] for e in graph["elementList"] if e["type"]["typeName"] == "ActionRequester"), None) \
            if isinstance(graph, dict) else None
        return graph

    def get_servers_by_name(self, filter_string):
        assert filter_string == "qs-integration-daemon"
        return [{"elementHeader": {"guid": "daemon"}}]

    def refresh_integration_connector(self, connector_name, server_guid):
        """As in Egeria, the connector finds a delivered file only when it refreshes. `ignored` requests have no effect first."""
        assert (connector_name, server_guid) == ("FilesCataloguer", "daemon")
        self.refreshes += 1
        if self.refresh_error:
            raise self.refresh_error
        if self.ignored:
            self.ignored -= 1
        else:
            self._refresh()

    def _refresh(self):
        self.found = sum("simulate-ftp" in str(step) for step in self.started)

    def get_related_elements(self, guid, relationship_type, start_at_end=1):
        """The onboarding process's runs: one for each delivered file that a refresh has found, `appears_after` reads later.
        As in Egeria, the process is at end 2 of its GovernedBy links and nothing is found from end 1."""
        assert (guid, relationship_type) == ("onboarding", "GovernedBy")
        if start_at_end != 2:
            return NOT_FOUND
        while len(self.runs) <= self.found:
            if self.appears_after:
                self.appears_after -= 1
                break
            self.runs.append("run-" + str(len(self.runs)))
        # As Egeria answers: each run is the entry itself, not under "relatedElement".
        return [{"class": "OpenMetadataRootElement", "elementHeader": {"guid": run, "type": {"typeName": "GovernanceActionProcessInstance"}},
                 "requestedActions": [], "governedBy": []} for run in self.runs] \
            + [{"elementHeader": {"guid": "x", "type": {"typeName": "Asset"}}}]

    def get_metadata_element_by_guid(self, guid):
        return self.alone

    def get_element_guid_by_unique_name(self, name):
        if name == ONBOARDING:
            return self.onboarding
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
        wb2["add_file_to_landing_area"](client, "loading-bay/sample-data/x", None, "1", "Oak Dene Hospital")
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


# ---- each step waits for its own work, and a refused step says so --------------------------------------------------------------------------
STEPS = {**HELPERS, "set_up_clinical_trial": (SETUP_ARGS, SET_UP),
         "add_file_to_landing_area": (("sample-data/x", "landing-area/x", "1", "Oak Dene Hospital"), "ClinicalTrials@CocoPharmaceuticals::simulate-ftp")}


def _client(name, ends):
    return FakeEgeria({name: ["proc-guid"]}, {name: ends})


@pytest.mark.parametrize("step", sorted(STEPS))
def test_a_step_returns_only_when_its_work_has_completed(step, wb2, clock, capsys):
    args, name = STEPS[step]
    client = _client(name, [NOT_FOUND, process_graph(), process_graph(("",)), process_graph(("REQUESTED",)),
                            process_graph(("IN_PROGRESS",)), process_graph(("COMPLETED",))])
    wb2[step](client, *args)
    assert len(client.reads) == 6 and clock["sleeps"] == [1.0, 2.0, 4.0, 8.0, 10.0]
    assert "completed after 25 s" in capsys.readouterr().out


@pytest.mark.parametrize("status", ["INVALID", "FAILED", "CANCELLED", "ABANDONED", "IGNORED"])
@pytest.mark.parametrize("step", sorted(STEPS))
def test_a_step_that_did_not_complete_stops_with_the_step_and_egerias_message(step, status, wb2, clock):
    args, name = STEPS[step]
    client = _client(name, [process_graph(("IN_PROGRESS",)), process_graph((status, "null value for informationSupplyChain"))])
    with pytest.raises(RuntimeError) as why:
        wb2[step](client, *args)
    said = str(why.value)
    assert status in said and "null value for informationSupplyChain" in said
    assert ("PROJ-X" in said) or ("sample-data/x" in said)


DELIVERY = "ClinicalTrials@CocoPharmaceuticals::simulate-ftp"


def _deliver(wb2, client):
    return wb2["add_file_to_landing_area"](client, *STEPS["add_file_to_landing_area"][0])


def test_a_delivery_waits_for_the_onboarding_run_it_starts(wb2, clock, capsys):
    client = _client(DELIVERY, [action_graph("COMPLETED")])
    client.appears_after = 3
    _deliver(wb2, client)
    said = capsys.readouterr().out
    assert clock["sleeps"] == [5, 5, 5]
    assert "Deliver sample-data/x/week1.csv: completed" in said and "Onboard sample-data/x/week1.csv: completed" in said


def test_every_delivery_asks_for_a_refresh_at_once(wb2, clock, capsys):
    client = _client(DELIVERY, [action_graph("COMPLETED")])
    for deliveries in (1, 2, 3):                # a later delivery needs one too: the connector does not watch the folder
        _deliver(wb2, client)
        assert client.refreshes == deliveries and clock["sleeps"] == []
    assert capsys.readouterr().out.count("Onboard sample-data/x/week1.csv: completed") == 3


def test_a_refresh_that_was_ignored_is_asked_for_again_after_five_minutes(wb2, clock):
    client = _client(DELIVERY, [action_graph("COMPLETED")])
    client.ignored = 1
    _deliver(wb2, client)
    assert client.refreshes == 2 and sum(clock["sleeps"]) == 300


def test_a_refused_refresh_shows_what_egeria_said_and_the_wait_goes_on(wb2, clock, capsys):
    refused = RuntimeError("refused")
    refused.response, refused.response_egeria_msg = object(), "OPEN-METADATA-SECURITY-403-001 not authorized to operate the server"
    client = _client(DELIVERY, [action_graph("COMPLETED")])
    client.refresh_error = refused
    with pytest.raises(TimeoutError, match="its onboarding had not started after 3900 s"):
        _deliver(wb2, client)
    said = capsys.readouterr().out
    assert "Egeria refused the refresh. It says: OPEN-METADATA-SECURITY-403-001 not authorized" in said and "No answer" not in said


def test_a_refresh_with_no_answer_is_said_as_that(wb2, clock, capsys):
    client = _client(DELIVERY, [action_graph("COMPLETED")])
    client.refresh_error = OSError("timed out")
    with pytest.raises(TimeoutError):
        _deliver(wb2, client)
    assert "No answer to the refresh request (OSError)" in capsys.readouterr().out


def test_a_failed_onboarding_stops_the_notebook(wb2, clock):
    client = _client(DELIVERY, [action_graph("COMPLETED")])
    client.run_ends = process_graph(("FAILED", "the file could not be moved"))
    with pytest.raises(RuntimeError, match="Onboard sample-data/x/week1.csv: ended as FAILED. Egeria says: the file could not be moved"):
        _deliver(wb2, client)


def test_an_onboarding_that_never_starts_stops_after_the_connectors_hourly_refresh(wb2, clock):
    client = _client(DELIVERY, [action_graph("COMPLETED")])
    client.refresh_error = OSError("no answer")
    with pytest.raises(TimeoutError, match="was delivered, but its onboarding had not started after 3900 s"):
        _deliver(wb2, client)


def test_nothing_is_delivered_when_the_hospital_has_no_onboarding_process(wb2, clock):
    client = _client(DELIVERY, [action_graph("COMPLETED")])
    client.onboarding = NOT_FOUND
    with pytest.raises(RuntimeError, match="the hospital was not onboarded"):
        _deliver(wb2, client)
    assert client.started == []


def test_every_delivery_names_its_own_hospital():
    calls = [line for c in json.loads(NOTEBOOK.read_text())["cells"] for line in c["source"] if line.startswith("add_file_to_landing_area(")]
    assert len(calls) == 16
    for call in calls:
        hospital = call.split(", ")[1].removesuffix("_source_folder")
        assert f"{hospital}_landing_area_directory_name" in call and f"{hospital}_hospital_name)" in call


def test_the_clinical_trial_is_set_up_before_the_next_step_can_start(wb2, clock):
    """The fault: the data lake's process can be found before set-up-clinical-trial has linked what it needs."""
    client = _client(SET_UP, [action_graph("IN_PROGRESS"), action_graph("COMPLETED")])
    wb2["set_up_clinical_trial"](client, *SETUP_ARGS)
    assert client.reads == ["action-" + SET_UP] * 2


def test_a_step_that_never_ends_stops_after_the_limit(wb2, clock):
    args, name = STEPS["set_up_data_lake"]
    with pytest.raises(TimeoutError, match="Set up data lake for PROJ-X: still IN_PROGRESS after 300 s"):
        wb2["set_up_data_lake"](_client(name, [process_graph(("IN_PROGRESS",))]), *args)
    assert clock["now"] == 1300.0


def test_a_step_egeria_did_not_start_is_said(wb2, clock):
    for nothing in ("Action not initiated", "", None):
        with pytest.raises(RuntimeError, match="did not start"):
            wb2["wait_for_action"](FakeEgeria(), nothing, "Certify hospital")


def test_the_expected_refusal_is_shown_and_does_not_stop_the_notebook(wb2, clock, capsys):
    args, name = STEPS["onboard_hospital"]
    folder = wb2["onboard_hospital"](_client(name, [process_graph(("FAILED", REFUSED))]), *args, expected_refusal=wb2["NOT_CERTIFIED"])
    assert folder == "landing-area/hospitals/oak-dene/clinical-trials/project-x"
    assert "refused, as expected here" in capsys.readouterr().out


def test_another_failure_of_that_same_step_still_stops_it(wb2, clock):
    args, name = STEPS["onboard_hospital"]
    client = _client(name, [process_graph(("INVALID", "null value for landingAreaFileTemplateGUID"))])
    with pytest.raises(RuntimeError, match="landingAreaFileTemplateGUID"):
        wb2["onboard_hospital"](client, *args, expected_refusal=wb2["NOT_CERTIFIED"])


def hospital_graph(project, **dates):
    """A hospital's certification for a trial, as Egeria returns it (the dates are on the relationship)."""
    return {"startingElement": {"type": {"typeName": "Organization"}}, "elementList": [
        {"type": {"typeName": "Certification"}, "relationshipProperties": {"propertiesAsStrings": {"coverageStart": "1", **dates}},
         "element": {"type": {"typeName": "CertificationType"},
                     "elementProperties": {"propertiesAsStrings": {"qualifiedName": "CT_APPROVED_HOSPITAL::" + project}}}}]}


@pytest.mark.parametrize("hospital, second_run", [
    (hospital_graph("PROJ-X", coverageEnd="2"), True),
    (hospital_graph("PROJ-X"), False),
    (hospital_graph("PROJ-OTHER", coverageEnd="2"), False),
    (NOT_FOUND, False),
    (PermissionError("no"), False),
])
def test_a_refusal_after_the_certification_ended_says_it_looks_like_a_second_run(hospital, second_run, wb2, clock):
    args, name = STEPS["onboard_hospital"]
    client = _client(name, [process_graph(("FAILED", REFUSED))])
    client.hospital = hospital
    with pytest.raises(RuntimeError, match="is not certified") as why:
        wb2["onboard_hospital"](client, *args)
    assert ("looks like a second run" in str(why.value)) is second_run


def test_the_notebook_says_near_the_top_which_egeria_it_can_run_again_on():
    first = "".join(json.loads(NOTEBOOK.read_text())["cells"][0]["source"])
    assert "You can run this notebook again on Egeria 6.4" in first.split("## Introduction")[0]


def test_only_old_markets_first_onboarding_expects_a_refusal():
    cells = ["".join(c["source"]) for c in json.loads(NOTEBOOK.read_text())["cells"] if c["cell_type"] == "code"]
    lines = [line for cell in cells for line in cell.splitlines() if "expected_refusal=NOT_CERTIFIED" in line]
    assert len(lines) == 1 and "old_market_hospital_guid" in lines[0]


def test_the_notebook_has_no_outputs():
    cells = json.loads(NOTEBOOK.read_text())["cells"]
    assert not any(c.get("outputs") for c in cells if c["cell_type"] == "code")
