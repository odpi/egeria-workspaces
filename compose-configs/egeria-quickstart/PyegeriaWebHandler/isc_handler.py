"""
SPDX-License-Identifier: Apache-2.0
Copyright Contributors to the ODPi Egeria project.

Information Supply Chain Explorer — FastAPI router.

Endpoints:
  GET /api/isc       → list all information supply chains
  GET /api/isc/{guid} → full detail for an ISC
"""

from egeria_auth import service_password  # PO-45: no built-in service password
import os
import re
from egeria_auth import apply_token
from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import JSONResponse
from loguru import logger
from pyegeria import PyegeriaNotFoundException

from common_serialize import _authored_fields, _header_summary, _classifications

router = APIRouter(tags=["isc"])

# pyegeria's shared find/get request helpers (_server_client.py) default
# graph_query_depth=3 and, critically, max_mermaid_node_count=5 -- the server
# truncates the generated mermaid flowchart to at most 5 nodes unless told
# otherwise. Any information supply chain with more than a handful of
# collectionMembers/segments (the norm for the Coco Pharmaceuticals demo data)
# gets a visibly incomplete chain diagram as a result. Override both explicitly
# for ISC detail -- this is a "show me everything about one chain" view, not a
# broad unbounded listing, so a generous cap is safe here.
_ISC_GRAPH_QUERY_DEPTH = 10
_ISC_MAX_MERMAID_NODES = 250

# The LIST endpoint used to reuse the detail settings above verbatim --
# add_implementation=True + graph_query_depth=10 + a 250-node mermaid cap,
# walked and generated for EVERY information supply chain in the catalog just
# to populate a sidebar row that only ever reads displayName/qualifiedName/
# segments/lifecycleStatus/guid (type-explorer.html's InformationSupplyChainView).
# The mermaid graphs and deep implementation walk _serialize_isc() computes are
# never rendered from the list response -- pure wasted server-side work that
# was the reported cause of the "Supply Chains" card taking a long time to
# load. depth=1 is enough for the direct "segments" relationship the sidebar
# actually shows; add_implementation/mermaid generation are skipped entirely.
_ISC_LIST_GRAPH_QUERY_DEPTH = 1


def _get_manager(url=None, server=None, user_id=None, user_pwd=None):
    from pyegeria import SolutionArchitect
    import pyegeria
    pyegeria.enable_ssl_check = False
    pyegeria.disable_ssl_warnings = True
    url      = url      or os.environ.get("EGERIA_PLATFORM_URL",  "https://localhost:9443")
    server   = server   or os.environ.get("EGERIA_VIEW_SERVER",   "qs-view-server")
    user_id  = user_id  or os.environ.get("EGERIA_USER",          "erinoverview")
    user_pwd = user_pwd or service_password()
    mgr = SolutionArchitect(view_server=server, platform_url=url, user_id=user_id, user_pwd=user_pwd)
    apply_token(mgr)
    return mgr


def _get_classifier(url=None, server=None, user_id=None, user_pwd=None):
    from pyegeria import ClassificationExplorer
    import pyegeria
    pyegeria.enable_ssl_check = False
    pyegeria.disable_ssl_warnings = True
    url      = url      or os.environ.get("EGERIA_PLATFORM_URL",  "https://localhost:9443")
    server   = server   or os.environ.get("EGERIA_VIEW_SERVER",   "qs-view-server")
    user_id  = user_id  or os.environ.get("EGERIA_USER",          "erinoverview")
    user_pwd = user_pwd or service_password()
    mgr = ClassificationExplorer(view_server=server, platform_url=url, user_id=user_id, user_pwd=user_pwd)
    apply_token(mgr)
    return mgr


def _is_template(element: dict) -> bool:
    """Return True if the element carries the Egeria 'Template' classification."""
    for val in (element.get("elementHeader") or {}).values():
        if isinstance(val, dict) and val.get("class") == "ElementClassification":
            name = val.get("classificationName") or (val.get("type") or {}).get("typeName") or ""
            if name == "Template":
                return True
    return False


def _props(element: dict) -> dict:
    return element.get("properties") or {}


def _header(element: dict) -> dict:
    return element.get("elementHeader") or {}


def _type_name(element: dict) -> str:
    return (_header(element).get("type") or {}).get("typeName", "") or ""


def _rel_list(element: dict, key: str) -> list:
    return element.get(key) or []


def _serialize_rel_entries(rel_list: list) -> list:
    result = []
    for rel in rel_list:
        re = rel.get("relatedElement") or {}
        rh = re.get("elementHeader") or {}
        rp = re.get("properties") or {}
        rtype = rh.get("type") or {}
        rel_hdr_type = (rel.get("relationshipHeader") or {}).get("type") or {}
        g = rh.get("guid", "")
        if g:
            result.append({
                "guid":             g,
                "displayName":      rp.get("displayName") or rp.get("name") or "",
                "qualifiedName":    rp.get("qualifiedName") or "",
                "description":      rp.get("description") or "",
                "typeName":         rtype.get("typeName") or "",
                "superTypeNames":   rtype.get("superTypeNames") or [],
                "relationshipType": rel_hdr_type.get("typeName") or "",
            })
    return result


from graph_keys import extract_graph_fields as _extract_graph_fields


def _extract_mermaid(element: dict) -> dict:
    """Every non-empty diagram field at the top level of an element (found by shape, so a new Egeria graph
    kind such as activityMermaidGraph appears without a code change; see graph_keys.py)."""
    return _extract_graph_fields(element)


# Relationship keys rendered as their own named sections; everything else falls
# into the generic "relationships" map so new keys surface automatically.
_ISC_NAMED_RELS = {"segments", "implementations"}
_ISC_SKIP_KEYS = {"elementHeader", "properties", "class"}


def _extract_all_rels(element: dict) -> dict:
    """All other relationship lists on the element → {key: [serialized entries]}.
    Excludes the keys rendered as their own sections and non-relationship fields."""
    result = {}
    for key, val in element.items():
        if key in _ISC_SKIP_KEYS or key in _ISC_NAMED_RELS:
            continue
        if not isinstance(val, list) or not val or not isinstance(val[0], dict):
            continue
        entries = _serialize_rel_entries(val)
        if entries:
            result[key] = entries
    return result


_GUID_RE = re.compile(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}", re.I)


def _owner_ref(element: dict) -> dict | None:
    """The Ownership classification's owner: a cross-linkable reference when it is stored as a GUID.

    An owner may also be stored by name (a user id, a person's name, a qualified name). That can't be looked up as an
    element, so the name is the text to show and guid is empty: the page then offers no link."""
    own = _header(element).get("ownership") or {}
    cp = own.get("classificationProperties") or {}
    g = cp.get("owner")
    if not g:
        return None
    is_guid = bool(_GUID_RE.fullmatch(str(g)))
    return {
        "guid":           g if is_guid else "",
        "displayName":    "" if is_guid else str(g),  # a GUID's name is filled in by the detail route
        "typeName":       cp.get("ownerTypeName") or "",
        "superTypeNames": [],
        "ownerPropertyName": cp.get("ownerPropertyName") or "",
    }


def _serialize_isc(element: dict) -> dict:
    """Full serializer — used for both list and detail; includes mermaid fields and relationships."""
    props  = _props(element)
    header = _header(element)
    d = {
        "guid":              header.get("guid", ""),
        "displayName":       props.get("displayName") or props.get("name") or "",
        "qualifiedName":     props.get("qualifiedName") or "",
        "description":       props.get("description") or "",
        "scope":             props.get("scope") or "",
        "versionIdentifier": props.get("versionIdentifier") or "",
        "lifecycleStatus":   props.get("lifecycleStatus") or "",
        "status":            header.get("status") or "",
        "typeName":          _type_name(element),
        "segments":          _serialize_rel_entries(_rel_list(element, "segments")),
        "implementations":   _serialize_rel_entries(_rel_list(element, "implementations")),
        "relationships":     _extract_all_rels(element),
        "owner":             _owner_ref(element),
        "_header":           _header_summary(element),
        **_authored_fields(element),
        "classifications": _classifications(element),
    }
    d.update(_extract_mermaid(element))
    return d


def _isc_detail_body(for_lineage: bool, as_of_time: Optional[str]) -> dict:
    """The explicit AnyTimeRequestBody for the ISC detail get, used when the
    request carries forLineage and/or a point-in-time (the view's As-of slider)."""
    body = {
        "class": "AnyTimeRequestBody",
        "graphQueryDepth": _ISC_GRAPH_QUERY_DEPTH,
        "maxMermaidNodeCount": _ISC_MAX_MERMAID_NODES,
    }
    if for_lineage:
        body["forLineage"] = True
    if as_of_time:
        body["asOfTime"] = as_of_time
    return body


@router.get("/api/isc", summary="List all information supply chains")
def list_isc(
    start_from: int = Query(0,   ge=0),
    page_size:  int = Query(200, ge=1, le=500),
    url:      Optional[str] = Query(None),
    server:   Optional[str] = Query(None),
    user_id:  Optional[str] = Query(None),
    include_templates: bool = Query(False, description="When False, elements with the Template classification are excluded"),
    for_lineage: bool = Query(False, description="When True, also return elements classified with Memento/Promise (hidden by default)"),
    as_of_time: Optional[str] = Query(None, description="ISO 8601; null/absent = now"),
):
    user_pwd = None  # never from the URL: a password in a query string lands in access logs
    try:
        mgr = _get_manager(url, server, user_id, user_pwd)
    except Exception as exc:
        logger.exception("Failed to create SolutionArchitect manager for ISC list")
        raise HTTPException(status_code=500, detail=f"Connection failed: {exc}")

    try:
        raw = mgr.find_information_supply_chains(
            search_string="*",
            output_format="JSON",
            start_from=start_from,
            page_size=page_size,
            add_implementation=False,
            sequencing_order="PROPERTY_ASCENDING",
            sequencing_property="displayName",
            graph_query_depth=_ISC_LIST_GRAPH_QUERY_DEPTH,
            as_of_time=as_of_time or None,  # point-in-time (the view's As-of slider)
            **({"for_lineage": True} if for_lineage else {}),
        )
    except Exception as exc:
        logger.exception("find_information_supply_chains failed")
        raise HTTPException(status_code=500, detail=f"ISC retrieval failed: {exc}")

    if not isinstance(raw, list):
        raw = []

    if not include_templates:
        raw = [e for e in raw if isinstance(e, dict) and not _is_template(e)]

    iscs = [_serialize_isc(e) for e in raw if isinstance(e, dict)]
    iscs.sort(key=lambda x: (x.get("displayName") or x.get("qualifiedName") or "").lower())
    return JSONResponse({"supply_chains": iscs, "total": len(iscs)})


@router.get("/api/isc/{guid}", summary="Get full detail for an information supply chain")
def get_isc(
    guid: str,
    url:      Optional[str] = Query(None),
    server:   Optional[str] = Query(None),
    user_id:  Optional[str] = Query(None),
    for_lineage: bool = Query(False, description="When True, also return elements classified with Memento/Promise (hidden by default)"),
    as_of_time: Optional[str] = Query(None, description="ISO 8601; null/absent = now"),
):
    user_pwd = None  # never from the URL: a password in a query string lands in access logs
    try:
        mgr = _get_manager(url, server, user_id, user_pwd)
    except Exception as exc:
        logger.exception("Failed to create SolutionArchitect manager for ISC detail")
        raise HTTPException(status_code=500, detail=f"Connection failed: {exc}")

    try:
        # Use SolutionArchitect's native get, not ClassificationExplorer's generic
        # get_element_by_guid ("metadata expert") -- the generic get doesn't run
        # the type-specific mermaid-graph generation, so it never populates
        # informationSupplyChainMermaidGraph/edgeMermaidGraph/etc. The native
        # get_info_supply_chain_by_guid does, matching find_information_supply_chains
        # above (see list_isc). Same fix applied to solution blueprints/components.
        element = mgr.get_info_supply_chain_by_guid(
            guid, output_format="JSON",
            add_implementation=True,
            graph_query_depth=_ISC_GRAPH_QUERY_DEPTH,
            max_mermaid_node_count=_ISC_MAX_MERMAID_NODES,
            # An explicit body is needed to carry forLineage or asOfTime; it
            # replaces the default body pyegeria builds, so graph settings are
            # repeated here.
            **({"body": _isc_detail_body(for_lineage, as_of_time)} if (for_lineage or as_of_time) else {}),
        )
    except PyegeriaNotFoundException:
        # A stale GUID -- typically a page still open across a demo store
        # reset. Not a server fault, so no traceback.
        logger.info(f"ISC {guid} not found")
        raise HTTPException(status_code=404, detail=f"ISC {guid!r} not found")
    except Exception as exc:
        logger.exception(f"get_info_supply_chain_by_guid failed for ISC {guid}")
        raise HTTPException(status_code=500, detail=f"ISC detail retrieval failed: {exc}")

    if not isinstance(element, dict):
        raise HTTPException(status_code=404, detail=f"ISC {guid!r} not found")

    serialized = _serialize_isc(element)

    # Resolve the owner's display name + supertypes so the detail can cross-link it.
    # The owner can be any element type (not necessarily an ISC), so the generic
    # ClassificationExplorer get is the right tool here -- unlike the ISC element
    # itself above, which needs SolutionArchitect's type-specific get for its
    # mermaid graphs.
    owner = serialized.get("owner")
    if owner and owner.get("guid"):
        try:
            exp = _get_classifier(url, server, user_id, user_pwd)
            owner_el = exp.get_element_by_guid(owner["guid"], output_format="JSON",
                                               as_of_time=as_of_time or None)
            if isinstance(owner_el, dict):
                op = owner_el.get("properties") or {}
                oh = (owner_el.get("elementHeader") or {}).get("type") or {}
                owner["displayName"]    = op.get("displayName") or op.get("name") or op.get("qualifiedName") or ""
                owner["typeName"]       = oh.get("typeName") or owner.get("typeName") or ""
                owner["superTypeNames"] = oh.get("superTypeNames") or []
        except Exception:
            logger.debug(f"could not resolve ISC owner {owner.get('guid')}")

    return JSONResponse(serialized)
