"""The cataloguing and subscribing notebooks, run cell by cell against a fake Egeria.

Each must run to its end when every process completes, wait for each process before it starts the next, and stop with
Egeria's message when one fails. The fake knows the process names Egeria's content packs define, so a name that does not
exist fails here too."""
from __future__ import annotations

import ast
import asyncio
import json
import sys
import time
import types
from pathlib import Path
from unittest.mock import MagicMock

import pytest

ROOT = Path(__file__).resolve().parent.parent
UC = "workbooks/cataloguing-and-surveys/unity-catalog/survey-and-catalog-uc.ipynb"
POSTGRES = "workbooks/cataloguing-and-surveys/postgres/survey-and-catalog-postgres.ipynb"
ODS = "workbooks/subscribing-to-digital-products/build-egeria-ods.ipynb"
HUB = "coco-workbooks/1. coco-data-hub/setting-up-the-data-hub.ipynb"

SUBSCRIBE = "GovernanceActionProcess::Departments::DAILY-REFRESH-SUBSCRIPTION"
POSTGRES_DATABASE = "PostgreSQLDatabase::CreateAsCatalogTargetGovernanceActionProcess"
UC_CATALOG = "UnityCatalogServer::CreateAsCatalogTargetGovernanceActionProcess"
PROCESSES = {
    UC: ["UnityCatalogServer:CreateAndSurveyGovernanceActionProcess", UC_CATALOG,
         "Provision::UnityCatalogCatalog::GovernanceActionProcess", "Provision::UnityCatalogSchema::GovernanceActionProcess",
         "Provision::UnityCatalogVolume::GovernanceActionProcess", "UnityCatalogServer:DeleteAssetWithTemplateGovernanceActionProcess"],
    POSTGRES: ["PostgreSQLServer:CreateAndSurveyGovernanceActionProcess", "PostgreSQLServer::CreateAsCatalogTargetGovernanceActionProcess"],
    ODS: [POSTGRES_DATABASE, SUBSCRIBE],
    HUB: ["FileDirectory::CreateAsCatalogTargetGovernanceActionProcess", POSTGRES_DATABASE, UC_CATALOG],
}
# What Egeria's provisioning step refuses to run without
VOLUME_NEEDS = {"serverNetworkAddress", "ucCatalogName", "ucSchemaName", "ucVolumeName", "description", "versionIdentifier",
                "directoryPathName", "ucStorageLocation", "localStorageLocation", "ucVolumeType"}
CONNECTORS = ["Egeria:IntegrationGroup:Files::GeneralFilesMonitorIntegrationConnector",
              "Egeria:IntegrationGroup:Database::JDBCIntegrationConnector",
              "Egeria:IntegrationGroup:UnityCatalog::UnityCatalogServerIntegrationConnector"]


class Egeria:
    def __init__(self, notebook, fails=None, attaches=True, linked_before_failing=False, missing=""):
        self.processes, self.fails, self.attaches = PROCESSES[notebook], fails, attaches
        self.linked_before_failing, self.missing = linked_before_failing, missing
        self.started, self.parameters, self.reads = [], {}, {}

    def initiate_gov_action_process(self, action_type_qualified_name, request_source_guids=None, action_targets=None, start_time=None,
                                    request_parameters=None, orig_service_name=None, orig_engine_name=None):
        assert action_type_qualified_name in self.processes, action_type_qualified_name
        for n, name in enumerate(self.started):
            assert self.reads.get(f"process-{n}", 0) >= 2, f"{action_type_qualified_name} was started before {name} had ended"
        self.started.append(action_type_qualified_name)
        self.parameters[action_type_qualified_name] = request_parameters
        return f"process-{len(self.started) - 1}"

    def get_all_related_elements(self, guid, graph_query_depth=5):
        kind, n = guid.split("-")
        failed = self.started[int(n)] == self.fails
        if kind == "process":
            self.reads[guid] = self.reads.get(guid, 0) + 1
        ended = self.reads[f"process-{n}"] >= 2                      # still running on the first read
        status = ("FAILED" if failed else "COMPLETED") if ended else "IN_PROGRESS"
        step = {"elementGUID": f"step-{n}", "type": {"typeName": "EngineAction"}, "elementProperties": {"propertiesAsStrings": {
            "activityStatus": status, "completionMessage": "the server said no" if failed and ended else ""}}}
        if kind == "step":
            return {"startingElement": step, "elementList": []}
        return {"startingElement": {"type": {"typeName": "GovernanceActionProcessInstance"},
                                    "elementProperties": {"propertiesAsStrings": {"activityStatus": status}}},
                "elementList": [{"type": {"typeName": "ActionRequester"}, "elementAtEnd1": False, "element": step}]}

    def get_element_guid_by_unique_name(self, name, *args, **kwargs):
        if "GovernanceActionProcess" in name and name not in self.processes:
            return "No elements found"
        if self.missing and name.endswith(self.missing):
            return "No elements found"
        if name.startswith("PostgreSQL Relational Database::") and POSTGRES_DATABASE not in self.started:
            return "No elements found"
        return "guid of " + name

    def get_related_elements(self, guid, relationship_type=None, start_at_end=1, **kwargs):
        if relationship_type == "CatalogTarget":
            return [{"relatedElement": {"properties": {"qualifiedName": name}}} for name in CONNECTORS] if self.attaches else "No elements found"
        if relationship_type == "DigitalSubscriber" and (
                SUBSCRIBE not in self.started or (self.fails == SUBSCRIBE and not self.linked_before_failing)):
            return "No elements found"
        return [{"relatedElement": {"elementHeader": {"guid": "g", "type": {"typeName": "T"}}, "properties": {"displayName": "x", "y": None}}}]

    def get_element_by_unique_name(self, name, *args, output_format="JSON", **kwargs):
        return "text" if output_format != "JSON" else {"elementHeader": {"guid": "g", "type": {"typeName": "T"}}, "properties": {"displayName": name}}

    def get_technology_type_elements(self, *args, **kwargs):
        return [self.get_element_by_unique_name("catalog")]

    def get_governance_action_process_graph(self, guid, *args, **kwargs):
        return {"governanceActionProcessMermaidGraph": "graph"}

    def find_in_asset_domain(self, *args, **kwargs):
        return "No elements found"

    def find_elements_by_property_value(self, *args, **kwargs):
        """The processes whose names match: one of them has no description."""
        return [{"properties": {"qualifiedName": "P1", "description": "about P1"}}, {"properties": {"qualifiedName": "P2"}}]

    def get_asset_lineage_graph_by_guid(self, *args, **kwargs):
        return {}

    def get_collection_by_guid(self, guid, *args, **kwargs):
        return {"collectionMembers": [{"relatedElement": {"elementHeader": {"guid": "family", "type": {"typeName": "DigitalProductFamily"}},
                                                          "properties": {"displayName": "Departments"}}}]}

    def get_digital_product_by_guid(self, *args, **kwargs):
        return {"resourceList": [{"relatedElement": {"elementHeader": {"type": {"typeName": "SubscribingActionProcess"}},
                                                     "properties": {"qualifiedName": SUBSCRIBE}}}]}

    def get_my_profile(self):
        return {"elementHeader": {"guid": "me"}, "properties": {}}

    def get_servers_by_name(self, *args, **kwargs):
        return [{"elementHeader": {"guid": "daemon"}}]

    def get_collections_by_name(self, *args, **kwargs):
        return [{"elementHeader": {"guid": "hub"}}]

    async def _async_refresh_integration_connector(self, **kwargs):
        self.started_refresh = True

    def __getattr__(self, name):
        if name in ("create_egeria_bearer_token", "set_bearer_token", "create_elem_from_template", "add_to_collection"):
            return lambda *args, **kwargs: "ok"
        raise AttributeError(name)


class _Cursor:
    description = [types.SimpleNamespace(name="table_schema"), types.SimpleNamespace(name="table_name")]
    __enter__ = lambda self: self
    __exit__ = lambda self, *exc: None
    execute = lambda self, *args: None
    fetchall = lambda self: []


@pytest.fixture
def run(monkeypatch):
    clock = {"now": 1000.0}
    monkeypatch.setattr(time, "monotonic", lambda: clock["now"])
    monkeypatch.setattr(time, "time", lambda: clock["now"])
    monkeypatch.setattr(time, "sleep", lambda s: clock.__setitem__("now", clock["now"] + s))
    monkeypatch.setenv("EGERIA_USER", "someone")

    def run(notebook, **kwargs):
        if notebook == ODS:
            pytest.importorskip("pandas")
        egeria = Egeria(notebook, **kwargs)
        pyegeria = types.ModuleType("pyegeria")
        for name in ("EgeriaTech", "EgeriaCat", "AutomatedCuration", "ClassificationExplorer", "CollectionManager", "MetadataExpert", "MyProfile",
                     "ProductManager", "AssetMaker", "RuntimeManager", "GovernanceOfficer", "SolutionArchitect"):
            setattr(pyegeria, name, lambda *args, **kwargs: egeria)
        pyegeria.load_mermaid = pyegeria.render_mermaid = lambda *args: None
        pyegeria.settings = MagicMock()
        pyegeria.settings.Environment.egeria_view_server = pyegeria.settings.Environment.egeria_view_server_url = "x"
        psycopg2 = types.ModuleType("psycopg2")
        psycopg2.OperationalError = type("OperationalError", (Exception,), {})
        psycopg2.connect = lambda **kwargs: types.SimpleNamespace(cursor=_Cursor, close=lambda: None)
        fakes = {"pyegeria": pyegeria, "psycopg2": psycopg2, "IPython": MagicMock(), "IPython.display": MagicMock()}
        fakes.update({name: MagicMock() for name in ("commands", "commands.ops", "commands.ops.monitor_daemon_status", "commands.ops.list_catalog_targets",
                                                     "commands.ops.monitor_engine_activity", "commands.ops.monitor_engine_status",
                                                     "md_processing", "md_processing.dr_egeria", "pyegeria.core", "pyegeria.core.config")})
        for name, module in fakes.items():
            monkeypatch.setitem(sys.modules, name, module)
        namespace = {}

        async def cells():
            for number, cell in enumerate(json.loads((ROOT / notebook).read_text())["cells"]):
                if cell["cell_type"] == "code":
                    code = compile("".join(cell["source"]), f"cell {number}", "exec", flags=ast.PyCF_ALLOW_TOP_LEVEL_AWAIT)
                    result = eval(code, namespace)
                    if result is not None:
                        await result

        egeria.error = None
        try:
            asyncio.run(cells())
        except (RuntimeError, TimeoutError) as error:
            egeria.error = error
        return egeria

    return run


@pytest.mark.parametrize("notebook", PROCESSES)
def test_a_run_in_which_everything_completes_reaches_the_end(run, notebook):
    egeria = run(notebook)
    assert egeria.error is None
    assert egeria.started == PROCESSES[notebook]


@pytest.mark.parametrize("notebook, process", [(n, p) for n, processes in PROCESSES.items() for p in processes])
def test_a_failed_process_stops_the_notebook_with_egerias_message(run, notebook, process):
    egeria = run(notebook, fails=process)
    assert "the server said no" in str(egeria.error).splitlines()[0]
    assert "FAILED" in str(egeria.error)
    assert egeria.started[-1] == process                             # nothing was started after it


def test_the_volume_has_every_value_egeria_needs(run):
    egeria = run(UC)
    assert VOLUME_NEEDS <= set(egeria.parameters["Provision::UnityCatalogVolume::GovernanceActionProcess"])


def test_the_data_hub_stops_when_the_connector_never_gets_its_target(run):
    egeria = run(HUB, attaches=False)
    assert isinstance(egeria.error, TimeoutError)
    assert "is not a catalog target of" in str(egeria.error).splitlines()[0]
    assert not hasattr(type(egeria), "started_refresh") and "started_refresh" not in vars(egeria)


def test_the_data_hub_stops_when_the_clinical_trials_catalog_is_never_catalogued(run):
    egeria = run(HUB, missing="::clinical_trials")
    assert isinstance(egeria.error, TimeoutError)
    assert "clinical_trials was not catalogued after 300 s" in str(egeria.error)


def test_a_subscription_whose_process_fails_after_the_link_is_made_is_not_reported_as_subscribed(run, capsys):
    egeria = run(ODS, fails=SUBSCRIBE, linked_before_failing=True)
    assert "the server said no" in str(egeria.error)
    assert "Subscribed to" not in capsys.readouterr().out


def test_the_data_store_stops_first_when_the_person_has_no_profile(run, monkeypatch):
    monkeypatch.setattr(Egeria, "get_my_profile", lambda self: "No elements found")      # what pyegeria answers then
    egeria = run(ODS)
    assert "someone has no profile in Egeria" in str(egeria.error)
    assert egeria.started == []


def test_the_data_hub_can_wait_and_still_say_why_within_the_batch_runners_limit():
    batches = (ROOT / "compose-configs/egeria-quickstart/PyegeriaWebHandler/bootstrap_batches.py").read_text()
    assert '"BOOTSTRAP_NOTEBOOK_CELL_TIMEOUT_SECONDS", "600"' in batches
    assert "ACTION_WAIT_SECONDS = 300" in "".join("".join(c["source"]) for c in json.loads((ROOT / HUB).read_text())["cells"])
