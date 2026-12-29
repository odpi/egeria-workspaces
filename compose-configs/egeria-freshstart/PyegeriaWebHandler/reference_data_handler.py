"""
SPDX-License-Identifier: Apache-2.0
Copyright Contributors to the ODPi Egeria project.

Reference Data Explorer — FastAPI router.

Endpoints:
  GET /api/reference-data               → list all valid value definitions (with optional search)
  GET /api/reference-data/{guid}        → full detail for a single valid value definition
  GET /api/reference-data/metadata-values → valid values for a specific property/type name
"""

from egeria_auth import service_password  # PO-45: no built-in service password
import os
from egeria_auth import apply_token
from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import JSONResponse
from loguru import logger

from common_serialize import _authored_fields, _header_summary, _generic_relationships, _classifications

router = APIRouter(tags=["reference-data"])


def _get_manager(url=None, server=None, user_id=None, user_pwd=None):
    from pyegeria import ReferenceDataManager
    url     = url     or os.environ.get("EGERIA_PLATFORM_URL",  "https://localhost:9443")
    server  = server  or os.environ.get("EGERIA_VIEW_SERVER",   "qs-view-server")
    user_id = user_id or os.environ.get("EGERIA_USER",          "erinoverview")
    user_pwd = user_pwd or service_password()
    mgr = ReferenceDataManager(view_server=server, platform_url=url, user_id=user_id, user_pwd=user_pwd)
    apply_token(mgr)
    return mgr


def _props(element: dict) -> dict:
    return element.get("properties") or {}


def _header(element: dict) -> dict:
    return element.get("elementHeader") or {}


def _is_template(element: dict) -> bool:
    for val in (element.get("elementHeader") or {}).values():
        if isinstance(val, dict) and val.get("class") == "ElementClassification":
            name = val.get("classificationName") or (val.get("type") or {}).get("typeName") or ""
            if name == "Template":
                return True
    return False


# Built-in and known custom Egeria set types
_SET_TYPES = {"ValidValueSet", "ReferenceDataSet"}


def _serialize_vv_def(element: dict) -> dict:
    props  = _props(element)
    header = _header(element)
    type_info = header.get("type") or {}
    type_name = type_info.get("typeName", "") or ""
    super_types = type_info.get("superTypeNames") or []
    is_set = type_name in _SET_TYPES or bool(_SET_TYPES.intersection(set(super_types)))

    # Extract parent set memberships (present when graph_query_depth=1)
    parent_sets = []
    for rel in (element.get("memberOfValidValueSets") or []):
        re  = rel.get("relatedElement") or {}
        reh = re.get("elementHeader") or {}
        rep = re.get("properties") or {}
        g   = reh.get("guid", "")
        n   = rep.get("displayName", "") or rep.get("name", "")
        if g:
            on_link = rel.get("relationshipProperties") or {}
            parent_sets.append({"guid": g, "displayName": n, "ordinal": on_link.get("ordinal")})

    return {
        "guid":           header.get("guid", ""),
        "typeName":       type_name,
        "superTypeNames": super_types,
        "isSet":          is_set,
        "displayName":    props.get("displayName", "") or props.get("name", "") or "",
        "qualifiedName":  props.get("qualifiedName", "") or "",
        "description":    props.get("description", "") or "",
        "preferredValue": props.get("preferredValue", "") or "",
        "category":       props.get("category", "") or "",
        "dataType":       props.get("dataType", "") or "",
        "usage":          props.get("usage", "") or "",
        "scope":          props.get("scope", "") or "",
        "status":         header.get("status", "") or "",
        "ordinal":        props.get("ordinal"),
        "isDeprecated":   props.get("isDeprecated", False),
        "isCaseSensitive":props.get("isCaseSensitive", False),
        "mermaidGraph":   element.get("mermaidGraph", "") or props.get("mermaidGraph", "") or "",
        "parentSets":     parent_sets,
        "_header":        _header_summary(element),
        **_authored_fields(element),
        "classifications": _classifications(element),
        "relationships":  _generic_relationships(element, skip=("memberOfValidValueSets",)),
    }


@router.get("/api/reference-data", summary="Search valid value definitions")
def get_valid_value_definitions(
    q:          Optional[str] = Query(None, description="Search string (substring match, case-insensitive). Defaults to all."),
    start_from: int           = Query(0,   ge=0),
    page_size:  int           = Query(200, ge=1, le=1000),
    url:      Optional[str] = Query(None),
    server:   Optional[str] = Query(None),
    user_id:  Optional[str] = Query(None),
    include_templates: bool = Query(False, description="When False, elements with the Template classification are excluded"),
):
    """
    Return valid value definitions from Egeria.

    Searches by display name / description using `find_valid_value_definitions`.
    Returns a flat list suitable for client-side grouping by typeName (ValidValueSet vs ValidValueDefinition).
    """
    user_pwd = None  # never from the URL: a password in a query string lands in access logs
    try:
        mgr = _get_manager(url, server, user_id, user_pwd)
    except Exception as exc:
        logger.exception("Failed to create ReferenceDataManager")
        raise HTTPException(status_code=500, detail=f"Connection failed: {exc}")

    search_string = q.strip() if q and q.strip() else "*"
    try:
        raw = mgr.find_valid_value_definitions(
            search_string=search_string,
            starts_with=False,
            ignore_case=True,
            output_format="JSON",
            start_from=start_from,
            page_size=page_size,
            graph_query_depth=1,
            sequencing_order="PROPERTY_ASCENDING",
            sequencing_property="displayName",
        )
    except Exception as exc:
        logger.exception("find_valid_value_definitions failed")
        raise HTTPException(status_code=500, detail=f"Valid value retrieval failed: {exc}")

    if not isinstance(raw, list):
        raw = []

    if not include_templates:
        raw = [e for e in raw if not _is_template(e)]

    definitions = [_serialize_vv_def(e) for e in raw]
    definitions.sort(key=lambda d: (d.get("typeName", ""), d.get("displayName", "").lower()))

    sets   = [d for d in definitions if d["isSet"]]
    values = [d for d in definitions if not d["isSet"]]

    return JSONResponse({
        "definitions": definitions,
        "sets":        sets,
        "values":      values,
        "total":       len(definitions),
        "start_from":  start_from,
        "page_size":   page_size,
    })


@router.get("/api/reference-data/metadata-values", summary="Valid values for a property/type")
def get_metadata_values(
    property_name: str           = Query(..., description="Property name to look up valid values for"),
    type_name:     Optional[str] = Query(None, description="Optional: restrict to a specific open metadata type"),
    url:      Optional[str] = Query(None),
    server:   Optional[str] = Query(None),
    user_id:  Optional[str] = Query(None),
):
    """
    Return the valid metadata values registered for a given property name.
    Optionally restricted to a specific open metadata type.
    Does not require Egeria connection (uses local ValidMetadataManager registry).
    """
    user_pwd = None  # never from the URL: a password in a query string lands in access logs
    try:
        mgr = _get_manager(url, server, user_id, user_pwd)
    except Exception as exc:
        logger.exception("Failed to create ReferenceDataManager")
        raise HTTPException(status_code=500, detail=f"Connection failed: {exc}")

    try:
        raw = mgr.get_valid_metadata_values(property_name=property_name, type_name=type_name)
    except Exception as exc:
        logger.exception("get_valid_metadata_values failed")
        raise HTTPException(status_code=500, detail=f"Metadata values retrieval failed: {exc}")

    if not isinstance(raw, list):
        raw = []

    return JSONResponse({
        "property_name": property_name,
        "type_name":     type_name,
        "values":        raw,
        "total":         len(raw),
    })


@router.get("/api/reference-data/{vv_guid}", summary="Get a valid value definition by GUID")
def get_valid_value_definition(
    vv_guid: str,
    url:      Optional[str] = Query(None),
    server:   Optional[str] = Query(None),
    user_id:  Optional[str] = Query(None),
):
    """Return full detail for a single valid value definition."""
    user_pwd = None  # never from the URL: a password in a query string lands in access logs
    try:
        mgr = _get_manager(url, server, user_id, user_pwd)
    except Exception as exc:
        logger.exception("Failed to create ReferenceDataManager")
        raise HTTPException(status_code=500, detail=f"Connection failed: {exc}")

    try:
        # max_mermaid_node_count defaults to 5 (pyegeria shared get-by-guid helper),
        # truncating any mermaid diagram for this element -- see egeria-python
        # PYEGERIA_ISSUES.md ISSUE-23.
        raw = mgr.get_valid_value_definition_by_guid(vv_guid, output_format="JSON", graph_query_depth=5, max_mermaid_node_count=250)
    except Exception as exc:
        logger.exception("get_valid_value_definition_by_guid failed")
        raise HTTPException(status_code=500, detail=f"Valid value retrieval failed: {exc}")

    if not raw:
        raise HTTPException(status_code=404, detail=f"Valid value definition {vv_guid!r} not found")

    return JSONResponse(_serialize_vv_def(raw))
