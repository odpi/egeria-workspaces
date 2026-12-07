"""
SPDX-License-Identifier: Apache-2.0
Copyright Contributors to the ODPi Egeria project.

Global catalog search — FastAPI router.

Endpoints:
  GET /api/catalog/search?q=...  → cross-type keyword search via ClassificationExplorer
"""

from egeria_auth import service_password  # PO-45: no built-in service password
import os
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import JSONResponse
from loguru import logger

from egeria_error_mapping import (
    AUTH_401_DETAIL, AUTH_403_DETAIL, EGERIA_ERROR_RESPONSES, auth_error_status, raise_egeria_http_error,
)

from egeria_auth import apply_token
from result_cache import request_identity
from pyegeria.omvs.classification_explorer import ClassificationExplorer
from valid_values_handler import _extract_name_from_element as _vv_property_name
from pyegeria_docs_handler import search_pyegeria_docs
from rest_api_handler import search_rest_apis

router = APIRouter(tags=["catalog-search"])

# Properties searched across all element types
_SEARCH_PROPS = ["displayName", "qualifiedName", "description", "name"]

# Maximum results returned per search (keep snappy; caller can increase via page_size)
_DEFAULT_PAGE_SIZE = 100

# Map from Egeria typeName → UI category bucket.
# Keys are exact typeNames; values are {id, label} matching the tech-catalog SECTIONS/TABS.
# Types not listed fall into "other".
_TYPE_CATEGORY: dict[str, dict] = {
    # Glossary
    "Glossary":          {"id": "glossary",    "label": "Glossary"},
    "GlossaryCategory":  {"id": "glossary",    "label": "Glossary"},
    "GlossaryTerm":      {"id": "glossary",    "label": "Glossary"},
    # Technology types
    "TechnologyType":           {"id": "tech-types", "label": "Technology Types"},
    "DeployedImplementationType": {"id": "tech-types", "label": "Technology Types"},
    # Infrastructure
    "ITInfrastructure":         {"id": "infrastructure", "label": "Infrastructure"},
    "Host":                     {"id": "infrastructure", "label": "Infrastructure"},
    "BareMetalComputer":        {"id": "infrastructure", "label": "Infrastructure"},
    "VirtualMachine":           {"id": "infrastructure", "label": "Infrastructure"},
    "VirtualContainer":         {"id": "infrastructure", "label": "Infrastructure"},
    "HostCluster":              {"id": "infrastructure", "label": "Infrastructure"},
    "StorageVolume":            {"id": "infrastructure", "label": "Infrastructure"},
    "Server":                   {"id": "infrastructure", "label": "Infrastructure"},
    "SoftwareCapability":       {"id": "infrastructure", "label": "Infrastructure"},
    "DataEngine":               {"id": "infrastructure", "label": "Infrastructure"},
    "DatabaseManager":          {"id": "infrastructure", "label": "Infrastructure"},
    "FileSystem":               {"id": "infrastructure", "label": "Infrastructure"},
    "EventBroker":              {"id": "infrastructure", "label": "Infrastructure"},
    "Endpoint":                 {"id": "infrastructure", "label": "Infrastructure"},
    "Connection":               {"id": "infrastructure", "label": "Infrastructure"},
    "VirtualConnection":        {"id": "infrastructure", "label": "Infrastructure"},
    "ConnectorType":            {"id": "infrastructure", "label": "Infrastructure"},
    # Data assets
    "DataStore":                {"id": "data-assets", "label": "Data Assets"},
    "Database":                 {"id": "data-assets", "label": "Data Assets"},
    "RelationalDatabase":       {"id": "data-assets", "label": "Data Assets"},
    "DataFile":                 {"id": "data-assets", "label": "Data Assets"},
    "CSVFile":                  {"id": "data-assets", "label": "Data Assets"},
    "SpreadsheetFile":          {"id": "data-assets", "label": "Data Assets"},
    "DataFileCollection":       {"id": "data-assets", "label": "Data Assets"},
    "DataFolder":               {"id": "data-assets", "label": "Data Assets"},
    "DataSet":                  {"id": "data-assets", "label": "Data Assets"},
    "RelationalTable":          {"id": "data-assets", "label": "Data Assets"},
    "RelationalColumn":         {"id": "data-assets", "label": "Data Assets"},
    "DataFeed":                 {"id": "data-assets", "label": "Data Assets"},
    "Topic":                    {"id": "data-assets", "label": "Data Assets"},
    "KafkaTopic":               {"id": "data-assets", "label": "Data Assets"},
    "SchemaType":               {"id": "data-assets", "label": "Data Assets"},
    "TabularSchemaType":        {"id": "data-assets", "label": "Data Assets"},
    "RelationalDBSchemaType":   {"id": "data-assets", "label": "Data Assets"},
    # APIs
    "DeployedAPI":              {"id": "apis", "label": "APIs"},
    "APISchemaType":            {"id": "apis", "label": "APIs"},
    "APIOperation":             {"id": "apis", "label": "APIs"},
    # Processes
    "DeployedSoftwareComponent": {"id": "processes", "label": "Processes"},
    "Application":              {"id": "processes", "label": "Processes"},
    "DataMovementEngine":       {"id": "processes", "label": "Processes"},
    "GovernanceActionProcess":  {"id": "processes", "label": "Processes"},
    "GovernanceActionType":     {"id": "processes", "label": "Processes"},
    "EngineAction":             {"id": "processes", "label": "Processes"},
    "GovernanceActionProcessInstance": {"id": "processes", "label": "Processes"},
    # Projects (Campaign/StudyProject/PersonalProject/Task/GlossaryProject are
    # classifications on a Project entity, not distinct typeNames — so "Project"
    # alone covers all of them here).
    "Project":                  {"id": "projects", "label": "Projects"},
    # Surveys
    "SurveyReport":             {"id": "surveys", "label": "Surveys", "tab": "survey-reports"},
    "Annotation":               {"id": "surveys", "label": "Surveys", "tab": "annotations"},
    "SchemaAnalysisAnnotation": {"id": "surveys", "label": "Surveys", "tab": "annotations"},
    "ResourceMeasureAnnotation": {"id": "surveys", "label": "Surveys", "tab": "annotations"},
    "DataFieldAnnotation":      {"id": "surveys", "label": "Surveys", "tab": "annotations"},
    "ClassificationAnnotation": {"id": "surveys", "label": "Surveys", "tab": "annotations"},
    "QualityAnnotation":        {"id": "surveys", "label": "Surveys", "tab": "annotations"},
    # Type-system metadata (Egeria's internal ValidMetadataValue registry —
    # every entity/relationship/classification typeName also exists as one of
    # these, which is why an unrelated-looking search like "SmartQuery" can
    # legitimately match one). Bucketed on its own rather than "other" so it
    # routes to the Valid Values viewer instead of a dead-end Catalog link —
    # see _serialize_search_result's validValueProperty and
    # type-explorer.html's _elementIsLinkable/onNavigateToElement.
    "ValidMetadataValue":       {"id": "valid-values", "label": "Valid Values"},
}

_CATEGORY_ORDER = [
    "glossary", "tech-types", "data-assets", "infrastructure", "apis", "processes", "projects", "surveys",
    "valid-values", "other", "python-api", "rest-apis",
]

_CATEGORY_LABELS = {
    "glossary":     "Glossary",
    "tech-types":   "Technology Types",
    "data-assets":  "Data Assets",
    "infrastructure": "Infrastructure",
    "apis":         "APIs",
    "processes":    "Processes",
    "projects":     "Projects",
    "surveys":      "Surveys",
    "valid-values": "Valid Values",
    "other":        "Other",
    "python-api":   "Python API",
    "rest-apis":    "REST APIs",
}

# Cap on pyegeria class/method hits merged into a search response -- these
# aren't Egeria elements (no live query cost either way, _build_docs() is
# introspected once and cached), just kept modest so one very common word
# (e.g. "get") doesn't swamp the panel.
_PYEGERIA_HIT_LIMIT = 15

# Same idea for REST API endpoint hits -- search_rest_apis() reads from an
# already-cached, already-processed OpenAPI spec (no live query), just capped
# so one common word doesn't swamp the panel.
_REST_API_HIT_LIMIT = 15


def _creds(url, server, user_id, user_pwd):
    return (
        url      or os.environ.get("EGERIA_PLATFORM_URL", "https://localhost:9443"),
        server   or os.environ.get("EGERIA_VIEW_SERVER",  "qs-view-server"),
        user_id  or os.environ.get("EGERIA_USER",         "erinoverview"),
        user_pwd or service_password(),
    )


def _is_unrecognized_type_error(exc: Exception) -> bool:
    """True if `exc` looks like Egeria's OMAG-COMMON-400-018 ("type name ...
    is not recognized"), the error a bad/stale metadata_element_subtypes entry
    produces. Used to fall back to an unrestricted search rather than 500 the
    whole request when a scoped re-search's type turns out to be invalid
    (e.g. the connected server's type system changed since a stale typeFacets
    value was cached client-side)."""
    s = str(exc)
    return "OMAG-COMMON-400-018" in s or "is not recognized" in s


#: PO-25: the browser gets a fixed sentence per status, never the exception text (which can carry host names,
#: qualified names or raw HTTP bodies); the exception itself goes to the log only.
_SEARCH_ERROR_DETAIL = {
    400: "Egeria rejected the search request; check the search term and filters.",
    401: AUTH_401_DETAIL,
    403: AUTH_403_DETAIL,
    404: "Egeria could not find what the search asked for.",
    502: "Egeria could not be reached or returned an error for this search; see the server log.",
    504: "Egeria did not respond in time; the server may be busy. Try again in a moment.",
}
_SEARCH_ERROR_FALLBACK = "Catalog search failed; see the server log."


def _search_http_error(exc: Exception) -> HTTPException:
    """PO-25: the HTTPException for a failed search. An Egeria auth refusal is 401/403 (PO-9, by class and code), any
    other Egeria error keeps the status raise_egeria_http_error maps it to, and only an unexpected exception is 500.
    The detail is always a fixed sentence (_SEARCH_ERROR_DETAIL), never str(exc)."""
    status = auth_error_status(exc)
    if status is None:
        try:
            raise_egeria_http_error(exc)
        except HTTPException as mapped:
            status = mapped.status_code
        else:                                    # raise_egeria_http_error always raises; defensive only
            status = 500
    return HTTPException(status_code=status, detail=_SEARCH_ERROR_DETAIL.get(status, _SEARCH_ERROR_FALLBACK))


def _classification_explorer(url, server, user_id, user_pwd):
    resolved_url, resolved_server, resolved_uid, resolved_pwd = _creds(url, server, user_id, user_pwd)
    ce = ClassificationExplorer(
        view_server=resolved_server,
        platform_url=resolved_url,
        user_id=resolved_uid,
        user_pwd=resolved_pwd,
    )
    apply_token(ce)
    return ce


def _serialize_search_result(el: dict) -> Optional[dict]:
    """Serialize a ClassificationExplorer element to a lightweight search result."""
    if not isinstance(el, dict):
        return None
    hdr   = el.get("elementHeader") or {}
    props = el.get("properties") or {}
    type_info = hdr.get("type") or {}
    type_name = type_info.get("typeName") or props.get("typeName") or ""
    guid = hdr.get("guid") or ""
    display_name = (
        props.get("displayName") or
        props.get("name") or
        props.get("qualifiedName") or
        guid
    )
    qualified_name = props.get("qualifiedName") or ""
    description = props.get("description") or ""

    cat_info = _TYPE_CATEGORY.get(type_name, {"id": "other", "label": "Other"})
    result = {
        "guid":          guid,
        "typeName":      type_name,
        "superTypeNames": type_info.get("superTypeNames") or [],
        "displayName":   display_name,
        "qualifiedName": qualified_name,
        "description":   description,
        "categoryId":    cat_info["id"],
        "categoryLabel": cat_info["label"],
    }
    if "tab" in cat_info:
        result["tab"] = cat_info["tab"]
    if type_name == "ValidMetadataValue":
        # The Valid Values viewer is keyed by Egeria property name (e.g.
        # "typeName"), not guid — extract it the same way valid_values_handler
        # does for its own lookups, so a search hit can route straight there
        # instead of falling back to a generic/broken catalog link.
        prop_name = _vv_property_name(el)
        if prop_name:
            result["validValueProperty"] = prop_name
    return result


def _serialize_pyegeria_hit(hit: dict) -> dict:
    """Shape a search_pyegeria_docs() hit into the same result-item shape the
    frontend already renders (displayName/typeName/description), plus the
    pyClass/pyMethod fields PyegeriaDocsView's deep link needs -- there's no
    guid/qualifiedName since this isn't an Egeria element."""
    is_method = hit["kind"] == "method"
    display_name = f"{hit['className']}.{hit['methodName']}()" if is_method else hit["className"]
    result = {
        "guid":          "",
        "typeName":      hit["domain"],
        "superTypeNames": [],
        "displayName":   display_name,
        "qualifiedName": "",
        "description":   hit.get("summary") or "",
        "categoryId":    "python-api",
        "categoryLabel": "Python API",
        "pyClass":       hit["className"],
    }
    if is_method:
        result["pyMethod"] = hit["methodName"]
    return result


def _serialize_rest_api_hit(hit: dict) -> dict:
    """Shape a search_rest_apis() hit into the same result-item shape the
    frontend already renders, plus the restMethod/restPath fields
    RestApiView's deep link needs -- there's no guid since this isn't an
    Egeria element."""
    return {
        "guid":          "",
        "typeName":      hit["tag"],
        "superTypeNames": [],
        "displayName":   f"{hit['method']} {hit['path']}",
        "qualifiedName": "",
        "description":   hit.get("summary") or "",
        "categoryId":    "rest-apis",
        "categoryLabel": "REST APIs",
        "restMethod":    hit["method"],
        "restPath":      hit["path"],
    }


@router.get("/api/catalog/search", responses=EGERIA_ERROR_RESPONSES)
def catalog_search(
    q: str = Query(..., min_length=1, description="Search query"),
    types: Optional[List[str]] = Query(
        None,
        description="Restrict to these exact typeNames — expected to come from a prior "
                    "response's typeFacets (already-validated real type names), not a "
                    "client-guessed list. See docstring for why."),
    page_size: int = Query(_DEFAULT_PAGE_SIZE, ge=1, le=500),
    url: Optional[str] = Query(None),
    server: Optional[str] = Query(None),
    user_id: Optional[str] = Query(None),
):
    """Search across all element types using ClassificationExplorer.

    Returns results grouped by category (glossary, data-assets, infrastructure, etc.),
    plus ``typeFacets`` — the distinct real typeNames actually present in this
    result set, each with a count. There's no pre-search category filter: Egeria
    has several hundred entity types, so a fixed pre-search picker can only ever
    cover a curated, incomplete slice (and, worse, one that's easy to get subtly
    wrong -- see git history on this file for a type that turned out to be a
    classification, not an entity type, and 400'd the whole search the moment it
    was used as a metadata_element_subtypes filter).

    ``types``, by contrast, IS applied server-side via metadata_element_subtypes
    -- it's populated from a real prior result set, so it's known-valid (or was,
    as of that response) rather than curated/guessed. This also fixes a
    completeness gap plain client-side facet filtering has: `page_size` caps the
    unrestricted first search, so a less-common type can be crowded out of that
    page entirely; scoping the search itself to one type gets a complete count
    for it, not whatever survived the cap. If the type turns out to be stale
    (server's type system changed since the caller's typeFacets were fetched),
    _is_unrecognized_type_error() catches Egeria's rejection and this endpoint
    retries unrestricted rather than 500ing.
    """
    # Egeria treats '*' as None in the request body → 400 error.
    user_pwd = None  # never from the URL: a password in a query string lands in access logs
    if q.strip() in ("*", ""):
        raise HTTPException(status_code=400, detail="Wildcard '*' search is not supported. Enter a specific search term.")

    subtypes = sorted(set(types)) if types else None
    type_filter_dropped = False

    def _do_search(subtypes_):
        ce = _classification_explorer(url, server, user_id, user_pwd)
        return ce.find_elements_by_property_value(
            property_value=q,
            property_names=_SEARCH_PROPS,
            metadata_element_subtypes=subtypes_,
            starts_with=False,
            ends_with=False,
            ignore_case=True,
            # Search results (_serialize_search_result) only ever read
            # elementHeader/properties, never relationship-graph data -- asking
            # Egeria for the default graph_query_depth=3 traversal on every
            # keystroke search was pure waste.
            graph_query_depth=0,
            page_size=page_size,
            output_format="JSON",
        )

    try:
        raw = _do_search(subtypes)
    except Exception as exc:
        if subtypes and _is_unrecognized_type_error(exc):
            logger.warning(f"catalog_search: type filter {subtypes} rejected by server, retrying unrestricted: {exc}")
            type_filter_dropped = True
            try:
                raw = _do_search(None)
            except Exception as exc2:
                # loguru formats with str.format: the query is an ARGUMENT, never part of the format string (a query
                # holding "{" or "}" is logged literally). printf-style "%r" was never filled in by loguru.
                logger.exception("catalog_search failed for q={!r} (unrestricted retry)", q)
                raise _search_http_error(exc2) from exc2
        else:
            logger.exception("catalog_search failed for q={!r}", q)
            raise _search_http_error(exc) from exc

    items = []
    for el in (raw if isinstance(raw, list) else []):
        r = _serialize_search_result(el)
        if r:
            items.append(r)

    # Deduplicate by GUID (search may return duplicates across property matches)
    seen: set[str] = set()
    unique: list[dict] = []
    for item in items:
        key = item["guid"] or item["qualifiedName"]
        if key not in seen:
            seen.add(key)
            unique.append(item)

    # Group by category in defined order
    by_cat: dict[str, list] = {cid: [] for cid in _CATEGORY_ORDER}
    for item in unique:
        cat = item["categoryId"] if item["categoryId"] in by_cat else "other"
        by_cat[cat].append(item)

    # pyegeria class/method hits (Python API page) -- kept out of `unique`'s
    # guid-based dedup entirely: these have no guid, so an empty-string dedup
    # key would collapse every pyegeria hit into just the first one.
    try:
        by_cat["python-api"] = [
            _serialize_pyegeria_hit(h) for h in search_pyegeria_docs(q, limit=_PYEGERIA_HIT_LIMIT)
        ]
    except Exception:
        logger.exception("catalog_search: pyegeria docs search failed for q={!r}", q)

    # REST API endpoint hits (REST APIs page) -- same reasoning as python-api
    # above: no guid, kept out of the dedup pass, reads an already-cached
    # spec (warm_openapi_cache() at startup) rather than fetching live.
    try:
        by_cat["rest-apis"] = [
            _serialize_rest_api_hit(h) for h in search_rest_apis(q, limit=_REST_API_HIT_LIMIT)
        ]
    except Exception:
        logger.exception("catalog_search: REST API search failed for q={!r}", q)

    groups = [
        {
            "categoryId":    cid,
            "categoryLabel": _CATEGORY_LABELS[cid],
            "items":         by_cat[cid],
            "count":         len(by_cat[cid]),
        }
        for cid in _CATEGORY_ORDER
        if by_cat[cid]
    ]

    # Facet on the real typeNames present in this result set (not the curated
    # category list) -- see docstring above for why.
    type_counts: dict[str, dict] = {}
    for item in unique:
        tn = item["typeName"] or "(unknown)"
        entry = type_counts.setdefault(tn, {"typeName": tn, "categoryId": item["categoryId"], "count": 0})
        entry["count"] += 1
    type_facets = sorted(type_counts.values(), key=lambda t: (-t["count"], t["typeName"]))

    return JSONResponse({
        "query":  q,
        "typeFacets": type_facets,
        "total":  len(unique) + len(by_cat["python-api"]) + len(by_cat["rest-apis"]),
        "groups": groups,
        "typeFilterDropped": type_filter_dropped,
    })


# Oldest element creation time (the time sliders' left bound). Egeria has no
# "min(createTime)" query, but it can sort by creation date, so the first row is the answer (a page of
# _OLDEST_PAGE_SIZE is asked for, not one row: bug B5, below).
# Repository-wide, so cache it -- it only ever moves earlier when older data is
# loaded.
_OLDEST_TTL = 3600
#: The oldest-createTime lookup's page (see oldest_create_time): 25, the canary lookups' size (B5).
_OLDEST_PAGE_SIZE = 25
_oldest_cache: dict = {}


@router.get("/api/catalog/oldest-create-time")
def oldest_create_time(
    url: Optional[str] = Query(None),
    server: Optional[str] = Query(None),
    user_id: Optional[str] = Query(None),
):
    """Creation time of the oldest element the caller can see, or null.

    The time sliders use this as their left bound when the view's own data
    carries no createTime. ``{"createTime": null}`` means "could not tell" (not
    "nothing exists") -- the slider then falls back to its default window.
    """
    user_pwd = None  # never from the URL: a password in a query string lands in access logs
    import time
    who = request_identity(user_id, user_pwd)  # hashed credential; None = expired token, bypass the cache
    key = f"{url or ''}|{server or ''}|{who}"
    hit = (_oldest_cache.get(key) if who else None)
    if hit and time.time() - hit[0] < _OLDEST_TTL:
        return JSONResponse({"createTime": hit[1]})
    try:
        ce = _classification_explorer(url, server, user_id, user_pwd)
        # find_root_elements takes sequencing only via an explicit body (kwargs
        # are not forwarded to it); a plain wildcard property search is rejected
        # by Egeria (null propertyValue).
        # A page of _OLDEST_PAGE_SIZE, not 1: Egeria 8840035f answers a find with pageSize 1 with "No
        # elements found" even when matches exist (bug B5, 2026-11-12), which read here as "could not tell".
        # The results are sorted oldest first, so the oldest is still raw[0].
        raw = ce.find_root_elements(
            body={"class": "FindRequestBody", "sequencingOrder": "CREATION_DATE_OLDEST",
                  "pageSize": _OLDEST_PAGE_SIZE, "graphQueryDepth": 0},
            output_format="JSON",
        )
    except Exception:
        logger.exception("oldest-create-time lookup failed")
        return JSONResponse({"createTime": None})
    created = None
    if isinstance(raw, list) and raw and isinstance(raw[0], dict):
        created = ((raw[0].get("elementHeader") or {}).get("versions") or {}).get("createTime")
    if created:
        if who:
            _oldest_cache[key] = (time.time(), created)
    return JSONResponse({"createTime": created})
