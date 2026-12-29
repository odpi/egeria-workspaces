# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the ODPi Egeria project.
"""What the Portal answers when one resource can't be added or copied to a list: a 207 whose `failed` map gives a plain
sentence, which the page shows as it is.

The two endpoints are extracted with ast and run with stand-ins for the calls to Egeria; the words come from the real
egeria_error_mapping."""
import ast
import asyncio
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("fastapi")
exceptions = pytest.importorskip("pyegeria.core._exceptions")

_HERE = Path(__file__).resolve().parent.parent
_REFUSED = "You don't have permission to do this."


class _Response(SimpleNamespace):
    def __init__(self, data, status_code=200):
        super().__init__(body=json.dumps(data).encode(), status_code=status_code)


class _Log:
    def warning(self, *_):
        pass


def _endpoint(name: str, error: Exception):
    sys.path.insert(0, str(_HERE))
    try:
        sys.modules.pop("egeria_error_mapping", None)
        import egeria_error_mapping as mapping
    finally:
        sys.path.remove(str(_HERE))
        sys.modules.pop("egeria_error_mapping", None)
    node = next(n for n in ast.parse((_HERE / "resource_browser_handler.py").read_text(encoding="utf-8")).body
                if isinstance(n, ast.AsyncFunctionDef) and n.name == name)
    node.decorator_list = []
    for arg in node.args.args:
        arg.annotation = None

    async def nothing(*_a, **_k):
        return None

    async def add(_list, guid, body=None):
        if guid == "bad":
            raise error

    async def collections():
        return SimpleNamespace(_async_add_to_collection=add)

    async def get_list(guid):
        return _Response({"guid": guid})

    ns = {"json": json, "HTTPException": RuntimeError, "JSONResponse": _Response, "logger": _Log(), "_ADD_CAP": 50,
          "describe_bulk_item_error": mapping.describe_bulk_item_error, "_explorer_async": nothing, "_my_list": nothing,
          "_read_list": nothing, "_collections_async": collections, "get_list": get_list,
          "_membership_body": lambda *a: {}, "_require_signed_in": lambda: "me",
          "_list_record": lambda *a: {"displayName": "From", "description": "", "qualifiedName": "q"},
          "_list_members": lambda _s: [{"guid": g, "rationale": "", "confidence": None} for g in ("good", "bad")]}
    exec(compile(ast.Module(body=[node], type_ignores=[]), name, "exec"), ns)
    return ns[name]


_CALLS = [("add_members", SimpleNamespace(guids=["good", "bad"], rationale=None)),
          ("copy_list", SimpleNamespace(members=None, name=None, into="L2"))]


def _refusal():
    response = SimpleNamespace(status_code=403, url="https://localhost/x", text="", reason_phrase="Forbidden")
    return exceptions.PyegeriaUnauthorizedException(
        response=response, context={"caller method": "add"}, additional_info={"userid": "me"})


@pytest.mark.parametrize("name,body", _CALLS)
def test_a_refusal_is_answered_in_plain_words(name, body):
    out = asyncio.run(_endpoint(name, _refusal())("L1", body))
    assert out.status_code == 207
    assert json.loads(out.body)["failed"] == {"bad": _REFUSED}


@pytest.mark.parametrize("name,body", _CALLS)
def test_any_other_failure_is_answered_in_plain_words(name, body):
    out = asyncio.run(_endpoint(name, RuntimeError("something else"))("L1", body))
    assert json.loads(out.body)["failed"] == {"bad": "Operation failed for this item -- see server logs for details."}
