"""The wait for a background step that several notebooks carry (`read_action_status`, `wait_for_action`).

Each notebook stands alone, so each has its own copy: the first test holds them to one text. The rest run it against a small
fake of the elements Egeria returns: a process instance is linked to its FIRST step only (ActionRequester), and each step to
the next (ControlFlow). An element with nothing linked to it has no related elements to read, only itself."""
from __future__ import annotations

import ast
import json
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
NOTEBOOKS = sorted(p for folder in ("coco-workbooks", "workbooks") for p in (ROOT / folder).rglob("*.ipynb")
                   if "def wait_for_action(" in p.read_text())
FIRST, LAST = "# A step that runs in the background is an engine action", "        delay = min(delay * 2, max_delay)\n"


def _wait_code(path):
    code = "".join("".join(c["source"]) + "\n" for c in json.loads(path.read_text())["cells"] if c["cell_type"] == "code")
    start = code.index(FIRST)
    return code[start:code.index(LAST, code.index("def wait_for_action(")) + len(LAST)]


class Egeria:
    """`steps` = [(status, message)], in order; `process` = the process instance's own properties."""

    def __init__(self, steps, process):
        self.steps, self.process = steps, process

    def _step(self, n):
        status, message = self.steps[n]
        return {"elementGUID": f"step-{n}", "type": {"typeName": "EngineAction"},
                "elementProperties": {"propertiesAsStrings": {"activityStatus": status, "completionMessage": message}}}

    def get_all_related_elements(self, guid, graph_query_depth=5):
        def link(kind, n, at_end_1=False):
            return {"type": {"typeName": kind}, "elementAtEnd1": at_end_1, "element": self._step(n)}

        if guid == "process":
            return {"startingElement": {"type": {"typeName": "GovernanceActionProcessInstance"},
                                        "elementProperties": {"propertiesAsStrings": self.process}},
                    "elementList": [link("ActionRequester", 0)] if self.steps else []}
        n = int(guid.split("-")[1])
        if self.process is None:
            return "No elements found"
        return {"startingElement": self._step(n), "elementList": ([link("ControlFlow", n - 1, True)] if n else [])
                + ([link("ControlFlow", n + 1)] if n + 1 < len(self.steps) else [])}


    def get_metadata_element_by_guid(self, guid):
        if not self.steps:
            return "No elements found"
        return self._step(int(guid.split("-")[1]))


@pytest.fixture
def wait():
    namespace = {"time": time}
    exec(_wait_code(NOTEBOOKS[0]), namespace)
    return namespace


def test_every_notebook_carries_the_same_wait():
    assert len({_wait_code(p) for p in NOTEBOOKS}) == 1


DONE, RUNNING = ("COMPLETED", ""), ("IN_PROGRESS", "")


@pytest.mark.parametrize("steps, process, expected", [
    ([], {}, ("", "")),
    ([DONE], {"activityStatus": "IN_PROGRESS"}, ("IN_PROGRESS", "")),                    # the next step is not there yet
    ([DONE, RUNNING], {"activityStatus": "IN_PROGRESS"}, ("IN_PROGRESS", "")),
    ([DONE, DONE], {"activityStatus": "COMPLETED", "completionTime": "2"}, ("COMPLETED", "")),
    ([DONE, DONE], {"completionTime": "2"}, ("COMPLETED", "")),                          # Egeria 6.2: an end time, no status
    ([DONE, ("FAILED", "no server there")], {"activityStatus": "FAILED"}, ("FAILED", "no server there")),
    ([("INVALID", "null value")], {}, ("INVALID", "null value")),
    ([DONE, ("INVALID", "bad"), RUNNING], {}, ("IN_PROGRESS", "")),                      # a step that handles the failure
])
def test_a_process_has_ended_only_when_all_its_steps_have(wait, steps, process, expected):
    assert wait["read_action_status"](Egeria(steps, process), "process") == expected


def test_a_failed_second_step_stops_the_notebook_with_its_message(wait):
    with pytest.raises(RuntimeError, match="Catalog the server: ended as FAILED. Egeria says: no server there"):
        wait["wait_for_action"](Egeria([DONE, ("FAILED", "no server there")], {"activityStatus": "FAILED"}), "process", "Catalog the server")


def test_an_engine_action_started_on_its_own(wait):
    """The file delivery is one: nothing is linked to it, so Egeria finds no related elements and it is read directly."""
    assert wait["read_action_status"](Egeria([("FAILED", "why")], {}), "step-0") == ("FAILED", "why")
    assert wait["read_action_status"](Egeria([("FAILED", "why")], None), "step-0") == ("FAILED", "why")
    assert wait["read_action_status"](Egeria([RUNNING], None), "step-0") == ("IN_PROGRESS", "")
    assert wait["wait_for_action"](Egeria([DONE], None), "step-0", "Deliver week1.csv") is True


def test_an_engine_action_that_cannot_be_read_yet_is_still_waited_for(wait):
    assert wait["read_action_status"](Egeria([], None), "step-0") == ("", "")


# The types at each end of a relationship, from Egeria's own definitions (OpenMetadataTypesArchive*.java), and what each
# notebook starts from. A read from the wrong end finds nothing, and Egeria does not call that an error.
ENDS = {
    "CatalogTarget": ("IntegrationConnector", "OpenMetadataRoot"),
    "DigitalSubscriber": ("Referenceable", "DigitalSubscription"),
    "ExternalIdLink": ("OpenMetadataRoot", "ExternalId"),
    "GovernedBy": ("Referenceable", "GovernanceDefinition"),
}
STARTS_FROM = {                                              # the variable that holds the guid: (relationship, its type)
    "asset_guid": ("CatalogTarget", "OpenMetadataRoot"),
    "data_set_guid": ("DigitalSubscriber", "Referenceable"),
    "element['elementHeader']['guid']": ("ExternalIdLink", "OpenMetadataRoot"),
    "process_guid": ("GovernedBy", "GovernanceDefinition"),
}


def test_every_relationship_is_read_from_the_end_its_starting_element_is_at():
    seen = set()
    for path in NOTEBOOKS:
        for cell in json.loads(path.read_text())["cells"]:
            if "get_related_elements(" not in "".join(cell["source"]) or cell["cell_type"] != "code":
                continue
            for call in ast.walk(ast.parse("".join(cell["source"]))):
                if not (isinstance(call, ast.Call) and getattr(call.func, "attr", "") == "get_related_elements"):
                    continue
                end = next((k.value.value for k in call.keywords if k.arg == "start_at_end"), 1)
                if len(call.args) == 1:                          # it asks for every relationship, so for either end
                    assert end == 0, path.name
                    continue
                start, relationship = ast.unparse(call.args[0]), call.args[1].value
                assert STARTS_FROM[start][0] == relationship, (path.name, start, relationship)
                assert ENDS[relationship][end - 1] == STARTS_FROM[start][1], (path.name, relationship, end)
                seen.add(relationship)
    assert seen == set(ENDS)
