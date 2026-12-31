"""
SPDX-License-Identifier: Apache-2.0
Copyright Contributors to the ODPi Egeria project.

Lineage Explorer — FastAPI router.

Serves the lineage-explorer SPA and provides backend API endpoints for
data lineage traversal centred on a "focus asset".

Endpoints:
  GET /lineage                              → serve lineage-explorer.html SPA
  GET /api/lineage/search?q=               → search for assets (AssetMaker.find_assets)
  GET /api/lineage/asset/{guid}/graph      → get_asset_graph (local lineage + ISC data)
  GET /api/lineage/asset/{guid}/lineage-graph → get_asset_lineage_graph (full lineage)

Auth: token only (X-Egeria-Token header). No user_id/user_pwd query params.
Credentials for pyegeria client construction come from env vars only.
"""

from egeria_auth import service_password  # PO-45: no built-in service password
import inspect
import os
import re
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from loguru import logger

from egeria_auth import check_client_platform, use_token
from egeria_error_mapping import _is_auth_error, auth_http_exception

router = APIRouter(tags=["lineage"])

_HERE = Path(__file__).parent
_HTML = _HERE / "lineage-explorer.html"


# ── Credential helpers ─────────────────────────────────────────────────────────

def _creds(url, server):
    """Resolve platform URL and server name from params or environment."""
    return (
        url    or os.environ.get("EGERIA_PLATFORM_URL", "https://localhost:9443"),
        server or os.environ.get("EGERIA_VIEW_SERVER",  "qs-view-server"),
        os.environ.get("EGERIA_USER",          "erinoverview"),
        service_password(),
    )


def _token_from_request(request: Request) -> Optional[str]:
    """Extract pre-obtained Egeria bearer token from X-Egeria-Token header."""
    return request.headers.get("X-Egeria-Token") or None


def _apply_token(client, token: Optional[str]):
    """Set a pre-obtained bearer token on a pyegeria client, or obtain a fresh one.
    Refuses (PlatformRefused) a platform the credentials may not go to; see egeria_auth.resolve_platform."""
    check_client_platform(client, token)
    if token:
        use_token(client, token)   # never falls back to the service user; see egeria_auth.use_token
    else:
        client.create_egeria_bearer_token()


def _is_no_data_error(exc: Exception) -> bool:
    """Return True if the exception represents an empty-result response (400/404)."""
    exc_str = str(exc)
    return any(code in exc_str for code in (
        "400", "404", "CLIENT_ERROR_400", "CLIENT_ERROR_404", "No elements",
    ))


_EGERIA_ERROR_MESSAGE = re.compile(r"exceptionErrorMessage=\s*`([^`]*)`")


def _egeria_error_message(exc: Exception) -> Optional[str]:
    """The Egeria server's own error message carried in a pyegeria exception, if any.

    _is_no_data_error matches any "400"/"404" in the text, and Egeria reports
    real failures with those codes too (e.g. OMAG-REPOSITORY-HANDLER-404-001
    when a lineage traversal reaches a DigitalProduct, which is not an Asset).
    An empty result never carries an Egeria error message, so its presence
    means the call failed and the caller should say so rather than show "no
    lineage".
    """
    m = _EGERIA_ERROR_MESSAGE.search(str(exc))
    return m.group(1).strip() if m else None


def _is_timeout(exc: Exception) -> bool:
    try:
        from pyegeria.core._exceptions import PyegeriaTimeoutException
    except ImportError:
        return False
    return isinstance(exc, PyegeriaTimeoutException)


def _asset_catalog(url, server, token=None, timeout=None):
    from pyegeria import AssetCatalog
    u, s, uid, pwd = _creds(url, server)
    ac = AssetCatalog(view_server=s, platform_url=u, user_id=uid, user_pwd=pwd, timeout=timeout)
    _apply_token(ac, token)
    return ac


# The lineage walk can take minutes on a large estate (an unfiltered graph, or
# maxHops=0 on Egeria 6.3+), far beyond pyegeria's 30 s client default. Stay
# under Apache's 300 s ProxyPass timeout so a slow walk ends in a clean 504
# from here rather than a proxy error page.
_LINEAGE_TIMEOUT_S = 280


def _lineage_kwargs_supported() -> set:
    """The optional lineage-graph parameters this pyegeria accepts.

    max_hops/skip_relationships arrive with Egeria 6.3's hop-limited walk
    (odpi/egeria#9420) and a later pyegeria. Older pyegeria swallows unknown
    keyword arguments via **kwargs, so passing them would be silently ignored
    rather than rejected; check the signature instead.
    """
    from pyegeria import AssetCatalog
    params = inspect.signature(AssetCatalog.get_asset_lineage_graph_by_guid).parameters
    return {name for name in ("max_hops", "skip_relationships") if name in params}


def _split_types(raw: Optional[str]) -> Optional[list]:
    """Comma-separated relationship type names → list, or None when empty."""
    names = [t.strip() for t in (raw or "").split(",") if t.strip()]
    return names or None


def _asset_maker(url, server, token=None):
    from pyegeria import AssetMaker
    u, s, uid, pwd = _creds(url, server)
    mgr = AssetMaker(view_server=s, platform_url=u, user_id=uid, user_pwd=pwd)
    _apply_token(mgr, token)
    return mgr


# ── Serialisation helpers ─────────────────────────────────────────────────────

def _safe_list(raw) -> list:
    if isinstance(raw, list):
        return raw
    if isinstance(raw, dict):
        return [raw]
    return []


def _serialize_search_item(el: dict) -> dict:
    """Flatten a find_assets result element into a simple search result."""
    hdr   = el.get("elementHeader") or {}
    props = el.get("properties") or {}
    typ   = (hdr.get("type") or {}).get("typeName", "")
    return {
        "guid":          hdr.get("guid", ""),
        "typeName":      typ,
        "displayName":   props.get("displayName") or props.get("name") or props.get("qualifiedName", ""),
        "qualifiedName": props.get("qualifiedName", ""),
        "description":   props.get("description", ""),
    }


# ── Routes ────────────────────────────────────────────────────────────────────

@router.get("/lineage")
def serve_lineage_explorer():
    """Serve the Lineage Explorer SPA."""
    return FileResponse(_HTML, headers={"Cache-Control": "no-cache"})


@router.get("/api/lineage/search")
def search_assets(
    request: Request,
    q: str = Query("*"),
    url: Optional[str] = Query(None),
    server: Optional[str] = Query(None),
    include_templates: bool = Query(False, description="When False, elements with the Template classification are excluded"),
):
    """Search for assets to use as a lineage focus asset.

    Uses AssetMaker.find_assets with graph_query_depth=0 (list-only, no graph data).
    Returns: {"items": [{guid, typeName, displayName, qualifiedName, description}]}
    """
    try:
        mgr = _asset_maker(url, server, _token_from_request(request))
        raw = mgr.find_assets(
            search_string=q or "*",
            graph_query_depth=0,
            output_format="JSON",
            skip_classified_elements=[] if include_templates else ["Template"],
        )
        items = [_serialize_search_item(e) for e in _safe_list(raw) if isinstance(e, dict)]
        return JSONResponse({"items": items})
    except Exception as exc:
        if _is_no_data_error(exc):
            return JSONResponse({"items": []})
        logger.exception("lineage search failed for q=%r", q)
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/api/lineage/asset/{guid}/graph")
def get_asset_graph(
    request: Request,
    guid: str,
    as_of_time: Optional[str] = Query(None),
    for_lineage: bool = Query(False),
    url: Optional[str] = Query(None),
    server: Optional[str] = Query(None),
):
    """Return the full asset graph for a lineage focus asset.

    Calls AssetCatalog.get_asset_graph with output_format="JSON".
    The response is returned as-is; the frontend extracts:
      - elementHeader (guid, createTime, updateTime, type)
      - properties (displayName, qualifiedName, description, …)
      - localLineageGraph (Mermaid string — direct lineage)
      - fieldLevelLineageGraph (Mermaid string — field mappings)
      - lineageLinkage (list — related elements via lineage relationships)
      - partOfInformationSupplyChains (list — ISC membership)

    as_of_time: ISO 8601 string for historical query; null/absent = "now".
    """
    try:
        ac = _asset_catalog(url, server, _token_from_request(request))
        # max_mermaid_node_count defaults to 5 (pyegeria shared results-body helper),
        # truncating localLineageGraph/fieldLevelLineageGraph -- see egeria-python
        # PYEGERIA_ISSUES.md ISSUE-23.
        raw = ac.get_asset_graph_by_guid(
            guid,
            output_format="JSON",
            as_of_time=as_of_time or None,
            max_mermaid_node_count=250,
            **({"for_lineage": True} if for_lineage else {}),
        )
        if isinstance(raw, list):
            el = raw[0]
        elif isinstance(raw, dict) and 'element' in raw:
            el = raw['element']
        else:
            el = raw
        if not isinstance(el, dict):
            return JSONResponse({"error": "not_found"}, status_code=404)
        return JSONResponse(el)
    except Exception as exc:
        if _is_auth_error(exc) and not _egeria_error_message(exc):
            # Expired token: a 401 lets the page mint a new one for its own user and retry. A 403 is "Not
            # permitted": the user is signed in and a new token will not help (PO-9).
            raise auth_http_exception(exc, "Egeria rejected the token")
        if _is_no_data_error(exc):
            return JSONResponse({"error": "not_found"}, status_code=404)
        logger.exception("get_asset_graph failed for guid=%s", guid)
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/api/lineage/asset/{guid}/lineage-graph")
def get_asset_lineage_graph(
    request: Request,
    guid: str,
    as_of_time: Optional[str] = Query(None),
    limit_to_isc: Optional[str] = Query(None),
    highlight_isc: Optional[str] = Query(None),
    all_anchors: Optional[str] = Query(None),
    for_lineage: bool = Query(False),
    max_hops: Optional[int] = Query(None, ge=0, le=100, description="Egeria 6.3+: hops to follow each way; 0 = no limit; unset = Egeria's default (8)"),
    include_relationships: Optional[str] = Query(None, description="Comma-separated relationship types; replaces Egeria's defaults"),
    skip_relationships: Optional[str] = Query(None, description="Egeria 6.3+: comma-separated relationship types to skip"),
    url: Optional[str] = Query(None),
    server: Optional[str] = Query(None),
):
    """Return the full and edge lineage graphs plus linked assets table.

    Only called when the focus asset has a non-null localLineageGraph.
    Calls AssetCatalog.get_asset_lineage_graph with output_format="JSON".
    The response is returned as-is; the frontend extracts:
      - mermaidGraph / fullLineageMermaidGraph (end-to-end Mermaid lineage)
      - edgeMermaidGraph (extreme source/destination nodes)
      - linkedAssets (list — all nodes in the full graph)

    ISC filtering options (mutually exclusive):
      limit_to_isc: qualifiedName — restrict to this supply chain only
      highlight_isc: qualifiedName — highlight this supply chain in the graph

    all_anchors: "true" to include field-level detail in the graphs.
    as_of_time: ISO 8601 string; null/absent = "now".

    Hop limit and relationship scope (Egeria 6.3+ walks at most maxHops each
    way, default 8, and marks the nodes where it stopped with hopLimitReached;
    each node also carries hopsFromStart). The element is returned unchanged,
    so those fields reach the page as-is; on 6.2 they are simply absent.
      max_hops: hops to follow; 0 = no limit; unset = Egeria's default.
      include_relationships: replaces Egeria's default relationship types.
      skip_relationships: removes types (and subtypes) from the walk.

    If this pyegeria predates max_hops/skip_relationships, they are not sent
    and the X-Lineage-Ignored-Params response header names them, so the page
    can say the hop setting was not applied instead of implying it was.
    """
    _empty = {"mermaidGraph": "", "edgeMermaidGraph": "", "linkedAssets": []}
    supported = _lineage_kwargs_supported()
    optional = {}
    ignored = []
    for name, value in (("max_hops", max_hops), ("skip_relationships", _split_types(skip_relationships))):
        if value is None:
            continue
        if name in supported:
            optional[name] = value
        else:
            ignored.append(name)
    headers = {"X-Lineage-Ignored-Params": ",".join(ignored)} if ignored else None
    try:
        ac = _asset_catalog(url, server, _token_from_request(request), timeout=_LINEAGE_TIMEOUT_S)
        raw = ac.get_asset_lineage_graph_by_guid(
            guid,
            as_of_time=as_of_time or None,
            relationship_types=_split_types(include_relationships),
            limit_to_isc_q_name=limit_to_isc or None,
            hilight_isc_q_name=highlight_isc or None,
            all_anchors=(all_anchors == "true"),
            **({"for_lineage": True} if for_lineage else {}),
            **optional,
            output_format="JSON",
        )
        el = raw[0] if isinstance(raw, list) else raw
        if not isinstance(el, dict):
            return JSONResponse(_empty, headers=headers)
        return JSONResponse(el, headers=headers)
    except Exception as exc:
        if _is_timeout(exc):
            logger.warning(f"get_asset_lineage_graph: timed out after {_LINEAGE_TIMEOUT_S}s for guid={guid}")
            raise HTTPException(
                status_code=504,
                detail=f"Egeria did not finish the lineage walk within {_LINEAGE_TIMEOUT_S} s. "
                       "Try a smaller hop limit or limit the graph to a supply chain.",
            )
        egeria_msg = _egeria_error_message(exc)
        if egeria_msg:
            logger.warning(f"get_asset_lineage_graph: Egeria failed for guid={guid}: {egeria_msg}")
            raise HTTPException(status_code=502, detail=f"Egeria could not build the lineage graph: {egeria_msg}")
        if _is_auth_error(exc):
            # Expired token: a 401 lets the page mint a new one for its own user and retry. A 403 is "Not
            # permitted": the user is signed in and a new token will not help (PO-9).
            raise auth_http_exception(exc, "Egeria rejected the token")
        if _is_no_data_error(exc):
            return JSONResponse(_empty)
        logger.exception("get_asset_lineage_graph failed for guid=%s", guid)
        raise HTTPException(status_code=500, detail=str(exc))
