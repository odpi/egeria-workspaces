# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the ODPi Egeria project.
"""The tables of a database schema whose asset graph lists none (schema_tables.py), in the server and on the page."""
import json

import pytest

import schema_tables as st
import tech_catalog_handler as tc


def element(guid, name, kind="RelationalColumn", position=None):
    out = {"elementHeader": {"guid": guid, "type": {"typeName": kind}}, "properties": {"displayName": name}}
    if position is not None:
        out["relatedBy"] = {"relationshipProperties": {"position": position}}
    return out


class Client:
    """`tables` maps a table's guid to its columns, or to what reading them raises. `page` caps what one read returns."""
    def __init__(self, tables, page=None, broken=None):
        self.tables, self.page, self.broken, self.asked = tables, page, broken, []

    def get_related_elements(self, element_guid, relationship_type, start_at_end, start_from, page_size, output_format, body):
        assert start_at_end == 1 and body["startFrom"] == start_from and body["pageSize"] == page_size
        self.asked.append((element_guid, relationship_type, start_from, body.get("asOfTime")))
        if relationship_type == "AttributeForSchema":
            if self.broken:
                raise self.broken
            every = [element(g, g, "RelationalTable") for g in self.tables]
        else:
            every = self.tables[element_guid]
            if isinstance(every, Exception):
                raise every
        got = every[start_from:start_from + (self.page or page_size)]
        return got or "No elements found"


def read(client, as_of=None):
    return st.read_tables(client, "schema", tc._node_from_related_element, as_of)


def test_tables_come_with_their_columns_in_order():
    client = Client({"b": [element("b2", "second", position=2), element("b1", "first", position=1)], "a": []})
    tables, facts = read(client, "2026-12-01T00:00:00Z")
    assert [t["guid"] for t in tables] == ["a", "b"]
    assert [c["displayName"] for c in tables[1]["children"]] == ["first", "second"] and tables[0]["children"] == []
    assert facts == {"tablesStatus": "read", "tablesTotal": 2, "tablesTotalAtLeast": False, "tablesShown": 2, "tablesUnread": 0}
    assert {a[3] for a in client.asked} == {"2026-12-01T00:00:00Z"}, "every read is at the time the page shows"


def test_a_full_list_is_read_to_its_empty_page(monkeypatch):
    monkeypatch.setattr(st, "_PAGE", 2)
    tables, facts = read(Client({f"t{i}": [] for i in range(5)}))
    assert len(tables) == facts["tablesTotal"] == 5 and not facts["tablesTotalAtLeast"]


def test_a_list_that_never_ends_is_at_least(monkeypatch):
    monkeypatch.setattr(st, "_PAGE", 1); monkeypatch.setattr(st, "_MAX_PAGES", 3)
    _, facts = read(Client({f"t{i}": [] for i in range(9)}))
    assert facts["tablesTotal"] == 3 and facts["tablesTotalAtLeast"]


def test_only_the_first_tables_are_read(monkeypatch):
    monkeypatch.setattr(st, "MAX_TABLES", 2)
    client = Client({"a": [], "b": [], "c": []})
    tables, facts = read(client)
    assert [t["guid"] for t in tables] == ["a", "b"] and (facts["tablesShown"], facts["tablesTotal"]) == (2, 3)
    assert "c" not in {a[0] for a in client.asked}


def test_a_table_that_cant_be_read_is_counted_and_the_rest_shown():
    tables, facts = read(Client({"a": RuntimeError("no"), "b": [element("b1", "x")]}))
    assert [len(t["children"]) for t in tables] == [0, 1] and facts["tablesUnread"] == 1


def test_it_stops_asking_an_egeria_that_doesnt_answer():
    client = Client({f"t{i}": RuntimeError("down") for i in range(20)})
    tables, facts = read(client)
    assert len(tables) == facts["tablesUnread"] == 20
    assert sum(a[1] == "NestedSchemaAttribute" for a in client.asked) == st._GIVE_UP_AFTER


def test_tables_that_cant_be_read_are_not_none():
    assert read(Client({}, broken=RuntimeError("no"))) == ([], {"tablesStatus": "failed"})


# ── In the schema tree ────────────────────────────────────────────────────────

def graph(kind="RelationalDBSchemaType", tables=()):
    return {"schemaType": {"relatedElement": {"elementHeader": {"guid": "schema", "type": {"typeName": kind}}, "properties": {}}},
            "relationships": [{"relationshipHeader": {"type": {"typeName": "AttributeForSchema"}}, "startingElementGUID": "schema",
                               "relatedElementAtEnd1": False, "relatedElement": element(t, t, "RelationalTable")} for t in tables]}


@pytest.fixture
def explorer(monkeypatch):
    client = Client({"t1": [element("c1", "people_id")]})
    monkeypatch.setattr(tc, "_classification_explorer_from_asset_maker", lambda mgr: client)
    import semantic_links
    badged = []
    def badge(make, nodes, *a, **k):
        badged.extend(c["guid"] for n in nodes for c in n["children"])
        return {"termsStatus": "complete", "classesStatus": "complete"}
    monkeypatch.setattr(semantic_links, "badge_tree", badge)
    client.badged = badged
    return client


def test_a_schema_without_tables_in_its_graph_gets_them_and_they_are_badged(explorer):
    got = tc._serialize_schema(graph(), mgr=object())
    assert [t["displayName"] for t in got["attributes"]] == ["t1"] and got["attributes"][0]["children"][0]["displayName"] == "people_id"
    assert got["tablesStatus"] == "read" and explorer.badged == ["c1"]


@pytest.mark.parametrize("el", [graph(tables=["t9"]), graph(kind="TabularSchemaType")])
def test_any_other_schema_is_as_before(explorer, el):
    got = tc._serialize_schema(el, mgr=object())
    assert "tablesStatus" not in got and not [a for a in explorer.asked if a[1] == "AttributeForSchema"]


# ── On the page ───────────────────────────────────────────────────────────────

@pytest.mark.parametrize("facts, words", [
    ({"tablesStatus": "failed"}, ["The tables couldn\u2019t be read. Refresh to try again."]),
    ({"tablesStatus": "read", "tablesTotal": 512, "tablesShown": 300, "tablesUnread": 0}, ["Showing the first 300 of 512 tables."]),
    ({"tablesStatus": "read", "tablesTotal": 5000, "tablesTotalAtLeast": True, "tablesShown": 300, "tablesUnread": 2},
     ["Showing the first 300 of at least 5,000 tables.", "The columns of 2 tables couldn\u2019t all be read."]),
    ({"tablesStatus": "read", "tablesTotal": 3, "tablesShown": 3, "tablesUnread": 1}, ["The columns of 1 table couldn\u2019t all be read."]),
    ({"tablesStatus": "read", "tablesTotal": 0, "tablesShown": 0, "tablesUnread": 0}, []), ({}, [])])
@pytest.mark.parametrize("stack", ["quickstart", "freshstart"])
def test_the_page_says_what_is_missing(stack, facts, words):
    import subprocess
    from pathlib import Path
    page = (Path(__file__).resolve().parents[3] / f"egeria-{stack}/PyegeriaWebHandler/tech-catalog.html").read_text()
    a = page.index("function schemaTableNotes("); source = page[a:page.index("\nfunction SchemaTable(", a)]
    out = subprocess.run(["node", "-e", f"{source}\nconsole.log(JSON.stringify(schemaTableNotes({json.dumps(facts)})))"], capture_output=True, text=True, check=True)
    assert json.loads(out.stdout) == words
