"""
SPDX-License-Identifier: Apache-2.0
Copyright Contributors to the ODPi Egeria project.

The tables and columns of a database schema whose asset graph doesn't list them.

Egeria's asset graph holds what is anchored to the asset that was opened. When a whole database is catalogued at once, its
tables and columns are anchored to the database, so the graph of one of its schemas stops at the schema type. This reads
them from the schema type instead: the tables, then each table's columns, one read at a time so that a large schema doesn't
load Egeria heavily. What could not be read, or was left out, is always said (see the facts below).
"""
from typing import Callable, Optional

from loguru import logger

DATABASE_SCHEMA_TYPES = {"RelationalDBSchemaType"}
MAX_TABLES = 300          # tables whose columns are read and shown
_PAGE = 500
_MAX_PAGES = 10           # of one list; a list this long is counted as "at least"
_GIVE_UP_AFTER = 5        # tables in a row whose columns can't be read: Egeria is not answering, so stop asking


def _children(client, guid: str, relationship: str, as_of_time: Optional[str]) -> tuple:
    """(elements at the far end, whether that is all of them). Raises when they can't be read. Only an empty page ends the
    list: a short page is not the last one."""
    out: list = []
    for page in range(_MAX_PAGES):
        body = {"class": "ResultsRequestBody", "startFrom": page * _PAGE, "pageSize": _PAGE, "graphQueryDepth": 0}
        if as_of_time:
            body["asOfTime"] = as_of_time
        got = client.get_related_elements(element_guid=guid, relationship_type=relationship, start_at_end=1,
                                          start_from=page * _PAGE, page_size=_PAGE, output_format="JSON", body=body)
        if not isinstance(got, list) or not got:          # an empty page, or pyegeria's "none found" words
            return out, True
        out.extend(e for e in got if isinstance(e, dict))
    return out, False


def _position(element: dict) -> Optional[int]:
    props = (element.get("relatedBy") or {}).get("relationshipProperties") or {}
    try:
        return int(props.get("position"))
    except (TypeError, ValueError):
        return None


def _nodes(elements: list, node: Callable[[dict], dict]) -> list:
    made = [{**node(e), "position": _position(e)} for e in elements]
    made = [n for n in {n["guid"]: n for n in made if n.get("guid")}.values()]
    return sorted(made, key=lambda n: (n["position"] is None, n["position"] or 0, (n.get("displayName") or "").lower()))


def read_tables(client, schema_type_guid: str, node: Callable[[dict], dict], as_of_time: Optional[str] = None) -> tuple:
    """(tables with their columns as `children`, facts). `node` turns an element into a schema tree node.
    facts: tablesStatus "read" or "failed" (the tables themselves couldn't be read); tablesTotal, with tablesTotalAtLeast
    when there may be more; tablesShown; tablesUnread, how many of those shown have columns that couldn't be read."""
    try:
        found, all_found = _children(client, schema_type_guid, "AttributeForSchema", as_of_time)
    except Exception as exc:
        logger.warning(f"schema tables: the tables can't be read ({type(exc).__name__})")
        return [], {"tablesStatus": "failed"}
    every = _nodes(found, node)
    tables, unread, in_a_row = every[:MAX_TABLES], 0, 0
    for table in tables:
        if in_a_row >= _GIVE_UP_AFTER:
            unread += 1
            continue
        try:
            columns, complete = _children(client, table["guid"], "NestedSchemaAttribute", as_of_time)
        except Exception as exc:
            logger.warning(f"schema tables: a table's columns can't be read ({type(exc).__name__})")
            unread, in_a_row = unread + 1, in_a_row + 1
            continue
        in_a_row = 0
        table["children"] = _nodes(columns, node)
        unread += 0 if complete else 1
    return tables, {"tablesStatus": "read", "tablesTotal": len(every), "tablesTotalAtLeast": not all_found,
                    "tablesShown": len(tables), "tablesUnread": unread}
