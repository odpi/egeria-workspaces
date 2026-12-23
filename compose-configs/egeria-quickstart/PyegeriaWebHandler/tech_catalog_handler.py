"""
SPDX-License-Identifier: Apache-2.0
Copyright Contributors to the ODPi Egeria project.

Technical Asset Catalog — FastAPI router.

Serves the tech-catalog SPA and provides backend API endpoints for all
nine asset-type sections defined in ../../../design-docs/technical_data_catalog_spec.md.

Endpoints:
  GET /tech-catalog                              → serve tech-catalog.html SPA
  GET /api/tech-catalog/infrastructure           → Infrastructure assets of ?type_name= (default ITInfrastructure)
  GET /api/tech-catalog/infrastructure/types     → direct subtypes of Infrastructure (one tab each)
  GET /api/tech-catalog/software-capabilities    → SoftwareCapability elements
  GET /api/tech-catalog/endpoints                → Endpoint elements
  GET /api/tech-catalog/data-stores              → DataStore assets
  GET /api/tech-catalog/data-feeds               → DataFeed assets
  GET /api/tech-catalog/data-sets                → DataSet assets
  GET /api/tech-catalog/apis                     → DeployedAPI assets
  GET /api/tech-catalog/software-components      → DeployedSoftwareComponent processes
  GET /api/tech-catalog/actions                  → Action processes
  GET /api/tech-catalog/assets/{guid}            → detail for any element by GUID
  GET /api/tech-catalog/assets/{guid}/schema     → schema type + attribute tree (depth=5)

  GET /api/tech-catalog/tech-types               → list / search technology types
  GET /api/tech-catalog/tech-types/hierarchy     → hierarchy tree from root
  GET /api/tech-catalog/tech-types/{qualifiedName}          → detail by qualifiedName
  GET /api/tech-catalog/tech-types/{qualifiedName}/elements → catalog instances of this type

  GET /api/tech-catalog/survey-reports                        → SurveyReport assets
  GET /api/tech-catalog/survey-reports/{guid}/annotations     → Annotations for a report
  GET /api/tech-catalog/annotations                           → All/searched Annotations
  GET /api/tech-catalog/survey-types                          → Survey type definitions (aggregated from TechnologyTypes)
"""

from egeria_auth import service_password  # PO-45: no built-in service password
import asyncio
import contextlib
import os
import time
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Request
from rate_limiter import LOGIN_LIMIT, limiter  # PO-83: per real client IP
from egeria_auth import check_client_platform, lineage_key as _lineage_key, use_token
from result_cache import credential_identity, request_identity
from fastapi.responses import FileResponse, JSONResponse
from loguru import logger

from common_serialize import (_authored_fields, _header_summary, _map_property_value,
                              _property_items, _additional_properties,
                              _relationship_items_once)
from digital_products_handler import _extract_props

router = APIRouter(tags=["tech-catalog"])

_HERE = Path(__file__).parent
_HTML = _HERE / "tech-catalog.html"

_SEQ_ORDER = "PROPERTY_ASCENDING"
_SEQ_PROP  = "displayName"

# List paging (see _page_all). Defined up here: route signatures use _LIST_PAGE.
_LIST_PAGE = 500
_LIST_MAX_PAGES = 25          # 12,500 — far above any current list
# Actions and annotations accumulate without bound (5,000+ each), so they are
# never loaded whole: one page at a time (_SCROLL_PAGE), filtered and searched
# in Egeria, with a "Load more" in the UI.
_SCROLL_PAGE = 200

# Mermaid graph fields Egeria may embed in an element response.
# Must stay in sync with _ALL_MERMAID_FIELDS in tech-catalog.html and mermaid_handler.py.
_MERMAID_FIELDS = {
    "mermaidGraph", "anchorMermaidGraph", "edgeMermaidGraph",
    "localLineageGraph", "fieldLevelLineageGraph",
    "informationSupplyChainMermaidGraph", "iscImplementationMermaidGraph",
    "actionMermaidGraph", "specificationMermaidGraph",
    "solutionBlueprintMermaidGraph", "solutionSubcomponentMermaidGraph",
    "governanceActionProcessMermaidGraph", "organizationTreeMermaidGraph",
    "collectionMermaidMindMap",
}


# ── Credential helpers ────────────────────────────────────────────────────────

def _creds(url, server, user_id, user_pwd):
    return (
        url      or os.environ.get("EGERIA_PLATFORM_URL",  "https://localhost:9443"),
        server   or os.environ.get("EGERIA_VIEW_SERVER",   "qs-view-server"),
        user_id  or os.environ.get("EGERIA_USER",          "erinoverview"),
        user_pwd or service_password(),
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


from egeria_error_mapping import (  # noqa: E402  (PO-9)
    AUTH_403_DETAIL, _auth_status, _is_auth_error, auth_http_exception,
)


def _asset_maker(url, server, user_id, user_pwd, token: Optional[str] = None):
    from pyegeria import AssetMaker
    u, s, uid, pwd = _creds(url, server, user_id, user_pwd)
    mgr = AssetMaker(view_server=s, platform_url=u, user_id=uid, user_pwd=pwd)
    _apply_token(mgr, token)
    return mgr


def _connection_maker(url, server, user_id, user_pwd, token: Optional[str] = None):
    from pyegeria import ConnectionMaker
    u, s, uid, pwd = _creds(url, server, user_id, user_pwd)
    mgr = ConnectionMaker(server_name=s, platform_url=u, user_id=uid, user_pwd=pwd)
    _apply_token(mgr, token)
    return mgr


def _governance_officer(url, server, user_id, user_pwd, token: Optional[str] = None):
    from pyegeria import GovernanceOfficer
    u, s, uid, pwd = _creds(url, server, user_id, user_pwd)
    mgr = GovernanceOfficer(view_server=s, platform_url=u, user_id=uid, user_pwd=pwd)
    _apply_token(mgr, token)
    return mgr


async def _governance_officer_async(url, server, user_id, user_pwd, token: Optional[str] = None):
    """Async twin of _governance_officer -- for async def routes."""
    from pyegeria import GovernanceOfficer
    u, s, uid, pwd = _creds(url, server, user_id, user_pwd)
    mgr = GovernanceOfficer(view_server=s, platform_url=u, user_id=uid, user_pwd=pwd)
    check_client_platform(mgr, token)
    if token:
        use_token(mgr, token)   # never falls back to the service user; see egeria_auth.use_token
    else:
        await mgr._async_create_egeria_bearer_token()
    return mgr


# ── Serialisation ─────────────────────────────────────────────────────────────

def _header(el):
    return el.get("elementHeader") or {}

def _props(el):
    return el.get("properties") or {}

def _type_name(el):
    return (_header(el).get("type") or {}).get("typeName", "")

from graph_keys import is_graph_key as _is_mermaid_key   # one rule for what a diagram key is (graph_keys.py)

# Classifications that are internal infrastructure — never shown in the UI.
_SKIP_CLASSIFICATIONS = frozenset([
    "Anchors", "LatestChange", "Memento", "TemplateSubstitute", "SpineObject",
    "SpineAttribute",
    # ObjectIdentifier is a real, meaningful classification (unlike SpineObject/
    # SpineAttribute above, which are dead names from the removed 6.0 spine-object
    # model and simply never match anything anymore) -- no longer skipped, so it
    # surfaces in classification display like any other real classification.
])

# Some classification "families" (an abstract classification supertype with
# multiple concrete children — ProjectKind, CollectionKind, ExecutionPoint,
# PolicyManagementPoint, per pyegeria's own get_all_classification_defs())
# get bucketed together into one PLURAL list-valued key on elementHeader
# instead of the usual one-singular-key-per-classification shape below,
# since an element can carry more than one member of the same family at
# once (a dict can't have two entries under one key) — e.g.
# elementHeader["projectKinds"], confirmed live carrying Campaign +
# GovernanceProject simultaneously. glossary_handler.py independently found
# and fixed the identical pattern 2026-08-18 for a different bucket,
# "glossaryTermKinds" — generalized here (matching common_serialize.py's
# copy of this same fix) rather than hardcoding a hopefully-complete list of
# known family key names, which already turned out to miss glossaryTermKinds
# once: any list-valued header key whose items look like classifications
# (carry a classificationName) is treated the same way.
def _extract_classifications(header: dict) -> list:
    """Extract governance/business classifications from an elementHeader dict.

    In pyegeria's JSON output, each classification is a named key directly on
    elementHeader (e.g. "dataAssetEncoding", "zoneMembership"), not in a
    "classifications" list.  Every such value has class="ElementClassification"
    and carries classificationName + classificationProperties. Also covers
    the "family" bucket shape (see the comment above).
    """
    def _flatten(cls_props_raw) -> dict:
        flat = {}
        if isinstance(cls_props_raw, dict):
            for k, v in cls_props_raw.items():
                if k in ("class", "typeName"):
                    continue
                if isinstance(v, list):
                    flat[k] = ", ".join(str(i) for i in v)
                elif not isinstance(v, (dict,)):
                    flat[k] = str(v)
                elif (m := _map_property_value(v)) is not None:
                    flat[k] = m
        return flat

    result = []
    for key, val in header.items():
        if isinstance(val, dict) and val.get("class") == "ElementClassification":
            cls_name = (val.get("classificationName")
                        or (val.get("type") or {}).get("typeName")
                        or (key[0].upper() + key[1:]))
            if not cls_name or cls_name in _SKIP_CLASSIFICATIONS:
                continue
            result.append({"typeName": cls_name, "properties": _flatten(val.get("classificationProperties") or {})})
        elif isinstance(val, list):
            for item in val:
                if not isinstance(item, dict):
                    continue
                cls_name = item.get("classificationName") or (item.get("type") or {}).get("typeName")
                if not cls_name or cls_name in _SKIP_CLASSIFICATIONS:
                    continue
                result.append({"typeName": cls_name, "properties": _flatten(item.get("classificationProperties") or {})})
    return result


def _extract_classifications_from_metadata_expert(el: dict) -> list:
    """Extract classifications from MetadataExpert.get_metadata_element_by_guid's
    raw shape — a real top-level `classifications` list, each item carrying
    classificationName + classificationProperties.propertyValueMap. This is a
    different raw shape from AssetCatalog's JSON output (see
    _extract_classifications, which reads classifications encoded as named
    keys directly on elementHeader instead) — a different pyegeria class,
    a different response shape, same recurring pattern in this codebase."""
    result = []
    for c in (el.get("classifications") or []):
        if not isinstance(c, dict):
            continue
        cls_name = c.get("classificationName") or (c.get("type") or {}).get("typeName", "")
        if not cls_name or cls_name in _SKIP_CLASSIFICATIONS:
            continue
        flat = _flat_props(c.get("classificationProperties") or {})
        result.append({"typeName": cls_name, "properties": flat})
    return result


def _is_template(element: dict) -> bool:
    """Return True if the element carries the Egeria 'Template' classification."""
    for val in (element.get("elementHeader") or {}).values():
        if isinstance(val, dict) and val.get("class") == "ElementClassification":
            name = val.get("classificationName") or (val.get("type") or {}).get("typeName") or ""
            if name == "Template":
                return True
    return False


def _flat_props(props_dict: dict) -> dict:
    """Flatten a properties dict that may use propertyValueMap encoding."""
    flat = {}
    prop_map = props_dict.get("propertyValueMap") or {}
    if prop_map:
        for k, v in prop_map.items():
            if (m := _map_property_value(v)) is not None:
                flat[k] = m
                continue
            pv = v.get("primitiveValue", "") if isinstance(v, dict) else v
            # primitiveValue can itself be a nested object — always stringify
            flat[k] = str(pv) if not isinstance(pv, (dict, list)) else ", ".join(str(i) for i in pv) if isinstance(pv, list) else ""
    else:
        for k, v in props_dict.items():
            if k not in ("class", "propertyValueMap", "propertiesAsStrings"):
                m = _map_property_value(v)
                flat[k] = m if m is not None else str(v) if not isinstance(v, (dict, list)) else ""
    return {k: v for k, v in flat.items() if v}


def _unwrap_rel_item(item: dict, key: str) -> Optional[dict]:
    """
    Convert one RelatedMetadataElementSummary into a normalised relationship dict,
    or return None if the item doesn't look like a relationship.
    """
    _ITEM_META = {"relationshipHeader", "relationshipProperties",
                  "relatedElement", "relatedElementAtEnd1", "class"}
    rel_hdr = item.get("relationshipHeader")
    if not isinstance(rel_hdr, dict):
        return None
    rel_type = (rel_hdr.get("type") or {}).get("typeName") or key
    rel_props_raw = item.get("relationshipProperties") or {}
    rel_props = _flat_props(rel_props_raw) if rel_props_raw else {}
    nested = item.get("relatedElement")
    if isinstance(nested, dict) and "elementHeader" in nested:
        elem = nested
    else:
        elem = {k: v for k, v in item.items() if k not in _ITEM_META}
    elem_hdr  = _header(elem)
    elem_props = _props(elem)
    type_info  = elem_hdr.get("type") or {}
    # Some related types (e.g. Annotation) have no displayName/name of their own —
    # fall back through summary/qualifiedName before finally falling back to guid,
    # so relationship cards don't just show a raw GUID.
    display_name = (
        elem_props.get("displayName")
        or elem_props.get("name")
        or elem_props.get("summary")
        or elem_props.get("qualifiedName")
        or elem_hdr.get("guid", "")
    )
    # Pass through the related element's remaining scalar properties so relationship
    # cards can show useful detail (e.g. an Annotation's annotationType/confidence)
    # beyond just displayName/description — especially valuable for types like
    # Annotation that have no displayName of their own.
    _skip_extra = {"class", "displayName", "name", "description", "qualifiedName"}
    extra_props = {}
    for k, v in _property_items(elem_props):
        if k in _skip_extra:
            continue
        if isinstance(v, bool) or isinstance(v, (int, float)):
            extra_props[k] = v
        elif isinstance(v, str) and v.strip():
            extra_props[k] = v
    return {
        "relationshipType": rel_type,
        "relationshipProperties": rel_props,
        "relatedElement": {
            "guid":        elem_hdr.get("guid", ""),
            "typeName":    type_info.get("typeName", ""),
            "superTypes":  type_info.get("superTypeNames") or [],
            "displayName": display_name,
            "description": elem_props.get("description") or "",
            "properties":  extra_props,
        },
    }


def _extract_relationships(el: dict) -> list:
    """
    Extract peer relationships from a graph-queried element.

    Handles both:
    - List-valued keys: each item is a RelatedMetadataElementSummary
    - Single-dict keys: e.g. 'schemaType' which is a single RelatedMetadataElementSummary
    """
    _SKIP_KEYS = {"elementHeader", "properties", "classifications", "class"}
    own_guid = (el.get("elementHeader") or {}).get("guid") if isinstance(el, dict) else None
    result = []
    # Each relationship once -- the graph's flat `relationships` list repeats
    # the ones already under their typed keys (see _relationship_items_once).
    for key, item in _relationship_items_once(el, _SKIP_KEYS):
        # Single-dict values (e.g. schemaType) only count with a relationshipHeader
        if isinstance(el.get(key), dict) and not item.get("relationshipHeader"):
            continue
        # The graph's flat `relationships` list holds the WHOLE reachable subgraph
        # (get_asset_graph_by_guid, depth 5): each entry's startingElementGUID says
        # which element the relationship was recorded from. Only the element's own
        # are its relationships; the rest belong to nested elements (an API's
        # parameters, a schema's attributes) and were shown as the asset's own --
        # e.g. Customer API listed SemanticAssignment -> UniqueCustomerIdentifier
        # twice, once per customerNo parameter. The nested ones are still read by
        # _serialize_schema straight from el["relationships"]. Typed keys are not
        # filtered, and an entry without startingElementGUID is kept.
        if key == "relationships" and own_guid:
            start = item.get("startingElementGUID")
            if start and start != own_guid:
                continue
        r = _unwrap_rel_item(item, key)
        if r:
            result.append(r)
    return result


def _serialize(el, include_relationships: bool = False):
    """Common serialisation for any asset/element."""
    hdr   = _header(el)
    props = _props(el)
    # Fallback: some element shapes return guid/properties at the top level
    guid = hdr.get("guid") or el.get("guid", "")
    if not props:
        props = el  # treat top-level keys as properties when no nested 'properties' dict
    super_types = (hdr.get("type") or {}).get("superTypeNames") or []
    out = {
        "guid":                       guid,
        "typeName":                   _type_name(el),
        "superTypeNames":             super_types,
        "displayName":                props.get("displayName") or props.get("name") or "",
        "qualifiedName":              props.get("qualifiedName") or "",
        "description":                props.get("description") or "",
        "deployedImplementationType": props.get("deployedImplementationType") or "",
        "deploymentStatus":           props.get("deploymentStatus") or "",
        "activityStatus":             props.get("activityStatus") or "",
        "networkAddress":             props.get("networkAddress") or "",
        "classifications":            _extract_classifications(hdr),
        "_header":                    _header_summary(el),
        **_authored_fields(el),
    }
    if include_relationships:
        out["relationships"] = _extract_relationships(el)
    # Signal sub-panes available in the detail view
    out["hasSchema"]  = isinstance(el.get("schemaType"), dict) and "relatedElement" in el.get("schemaType", {})
    # TC-9: lineage only applies to Asset subtypes. Endpoint and SoftwareCapability
    # are Referenceable (not Asset) and have no lineage graph, so suppress the pane.
    out["hasLineage"] = "Asset" in super_types
    # SurveyReports have annotations reachable via the survey-reports/{guid}/annotations endpoint.
    out["hasAnnotations"] = (out["typeName"] == "SurveyReport" or "SurveyReport" in super_types)
    # Pass through ANY non-empty mermaid graph field (generic — from the element or
    # its properties), so all available diagrams surface, consistent with Explorer.
    from graph_keys import extract_graph_fields
    for k, v in extract_graph_fields(el, props).items():     # de-duplicated, canonical spelling (graph_keys.py)
        out.setdefault(k, v)
    # Pass through every remaining scalar property so the detail shows the full
    # property set, not a fixed subset. Skip header/mermaid keys already handled.
    # _property_items also flattens extendedProperties (open-type attributes).
    for k, v in _property_items(props):
        if k in out or k in {"displayName", "name", "qualifiedName", "description", "class"} or _is_mermaid_key(k):
            continue
        if isinstance(v, bool) or isinstance(v, (int, float)):
            out[k] = v
        elif isinstance(v, str) and v.strip():
            out[k] = v
    if ap := _additional_properties(props):
        out["additionalProperties"] = ap
    return out


def _safe_list(raw):
    if isinstance(raw, list):
        return raw
    if isinstance(raw, dict) and "items" in raw:
        return raw["items"]
    return []


def _serialize_annotation(ann: dict) -> dict:
    """Serialise a single Annotation element (any subtype) into a UI-friendly dict."""
    hdr = _header(ann)
    props = _props(ann)
    guid = hdr.get("guid") or ann.get("guid", "")
    type_info = hdr.get("type") or {}
    type_name = type_info.get("typeName", "")
    super_types = type_info.get("superTypeNames") or []
    versions = hdr.get("versions") or {}
    out = {
        "guid":           guid,
        "typeName":       type_name,
        "superTypeNames": super_types,
        "qualifiedName":  props.get("qualifiedName") or "",
        "annotationType": props.get("annotationType") or type_name,
        "summary":        props.get("summary") or "",
        "analysisStep":   props.get("analysisStep") or "",
        "confidence":     props.get("confidence"),
        "explanation":    props.get("explanation") or "",
        "expression":     props.get("expression") or "",
        "createTime":     versions.get("createTime") or "",
    }
    # Pass through remaining scalar properties
    skip = set(out.keys()) | {"class", "typeName"}
    for k, v in props.items():
        if k in skip or _is_mermaid_key(k):
            continue
        if isinstance(v, bool) or isinstance(v, (int, float)):
            out[k] = v
        elif isinstance(v, str) and v.strip():
            out[k] = v
        elif isinstance(v, dict) and v:
            # Flatten simple nested dicts (e.g. resourceProperties)
            for nk, nv in v.items():
                if isinstance(nv, str) and nv.strip():
                    out[f"{k}.{nk}"] = nv
    # Extract links to the SurveyReports that reported this annotation (present
    # when graph_query_depth >= 1).  An annotation that a later survey finds
    # again is reused, so it can belong to many reports; the singular fields
    # name the most recent one for the pages that show a single report link.
    reports = _survey_reports(ann)
    if reports:
        out["surveyReports"] = reports
        out["surveyReportGuid"] = reports[0]["guid"]
        out["surveyReportDisplayName"] = reports[0]["displayName"]
    return out


def _survey_reports(ann: dict) -> list:
    """Return the SurveyReports that reported an annotation, most recent first,
    as dicts of guid, displayName and createTime.

    The platform reports them in the list fromSurveyReports (an annotation can
    be reused by many surveys).  A platform that predates that returns a single
    fromSurveyReport instead; it is read as a one-item list when the list is
    absent or empty, so one code path serves both payloads.  (Only the payload
    pyegeria passes through differs, not any Egeria behaviour this handler
    depends on.)"""
    from_reports = ann.get("fromSurveyReports")
    if not from_reports:
        single = ann.get("fromSurveyReport")
        from_reports = [single] if single else []
    elif isinstance(from_reports, dict):
        from_reports = [from_reports]
    elif not isinstance(from_reports, (list, tuple)):
        from_reports = []
    reports = []
    for from_report in from_reports:
        if not isinstance(from_report, dict):
            continue
        rel_elem = from_report.get("relatedElement") or {}
        rel_hdr = rel_elem.get("elementHeader") or {}
        rel_props = rel_elem.get("properties") or {}
        survey_guid = rel_hdr.get("guid", "")
        if survey_guid:
            reports.append({
                "guid":        survey_guid,
                "displayName": rel_props.get("displayName") or "",
                "createTime":  (rel_hdr.get("versions") or {}).get("createTime") or "",
            })
    reports.sort(key=lambda r: str(r["createTime"]), reverse=True)
    return reports


def _automated_curation(url, server, user_id, user_pwd, token: Optional[str] = None):
    from pyegeria import AutomatedCuration
    u, s, uid, pwd = _creds(url, server, user_id, user_pwd)
    ac = AutomatedCuration(view_server=s, platform_url=u, user_id=uid, user_pwd=pwd)
    _apply_token(ac, token)
    return ac


async def _automated_curation_async(url, server, user_id, user_pwd, token: Optional[str] = None):
    """Async twin of _automated_curation -- for async def routes, which must
    never call the sync _apply_token()'s create_egeria_bearer_token() fallback
    (it internally does asyncio.get_event_loop().run_until_complete(), which
    raises inside an already-running loop). use_token() is a plain
    attribute set and is safe either way, so only the no-token fallback path
    needs the async variant."""
    from pyegeria import AutomatedCuration
    u, s, uid, pwd = _creds(url, server, user_id, user_pwd)
    ac = AutomatedCuration(view_server=s, platform_url=u, user_id=uid, user_pwd=pwd)
    check_client_platform(ac, token)
    if token:
        use_token(ac, token)   # never falls back to the service user; see egeria_auth.use_token
    else:
        await ac._async_create_egeria_bearer_token()
    return ac


def _discovery_client(url, server, user_id, user_pwd, token: Optional[str] = None):
    from pyegeria import DataDiscovery
    u, s, uid, pwd = _creds(url, server, user_id, user_pwd)
    dd = DataDiscovery(view_server=s, platform_url=u, user_id=uid, user_pwd=pwd)
    _apply_token(dd, token)
    return dd


# ── Token exchange endpoint ───────────────────────────────────────────────────

# PO-68: who may ask for a token WITHOUT sending a password. All three modes (ENVIRONMENT_DIVERGENCE.md):
#   - local quickstart (neither flag): anyone, as before (no login gate by design);
#   - demo (DEMO_MODE): a signed-in Portal user; the token is still the Portal's own user's;
#   - freshstart (SERVER_MANAGED_AUTH): a signed-in Portal user, who gets back THEIR OWN Egeria token (the
#     one /api/auth/login minted with their password and keeps in the Portal session), never the service
#     user's. Before this, POST {} minted a token for the service user (bootstrap) for any caller.
SIGN_IN_FIRST_WORDS = ("Sign in to the Portal first, or send your own Egeria user and password: "
                       "this Portal gives out a token without a password only to a signed-in user.")
SESSION_TOKEN_EXPIRED_WORDS = ("Your Egeria sign-in has expired: sign in to the Portal again, "
                               "or send your own Egeria user and password.")
SESSION_NO_TOKEN_WORDS = ("This Portal session holds no Egeria sign-in: send your own Egeria user and "
                          "password.")
SESSION_OTHER_USER_WORDS = ("You are signed in to the Portal as a different user: send that user's own "
                            "password to act as them.")
SESSION_OTHER_PLATFORM_WORDS = ("Your Portal sign-in is for this Portal's own platform only: send your own "
                                "user and password to use another platform.")


def _login_modes() -> tuple:
    """(DEMO_MODE, SERVER_MANAGED_AUTH), read at call time so each mode can be tested."""
    import demo_config
    return bool(demo_config.DEMO_MODE), bool(getattr(demo_config, "SERVER_MANAGED_AUTH", False))


async def _portal_session(request: Request, demo_mode: bool):
    """The signed-in Portal user, or None. Demo: a valid session of an existing, verified account (the same
    check DemoAuthGateMiddleware makes, so a direct :8000 call without the edge header is held to it too).
    Server-managed: the session's user and the Egeria token it carries; quickstart's sessions carry none,
    so that user is asked to send their own password. Returns an object with user_id and egeria_token."""
    from types import SimpleNamespace
    from jwt import PyJWTError
    from demo_auth_handler import _decode_jwt, _token_from_request
    token = _token_from_request(request)
    if not token:
        return None
    if demo_mode:
        from demo_auth_gate import _authenticated
        if not await _authenticated(dict(request.scope["headers"])):
            return None
    try:
        payload = _decode_jwt(token)
    except (PyJWTError, HTTPException):   # PO-46b: no usable session key, so no session can be trusted
        return None
    if not isinstance(payload, dict) or not payload.get("sub"):
        return None
    return SimpleNamespace(user_id=payload["sub"], egeria_token=payload.get("egeria_token") or "")


@router.post("/api/egeria-token", summary="Exchange Egeria credentials for a bearer token")
@limiter.limit(LOGIN_LIMIT)   # PO-83: a sent password is checked by Egeria, so it is a guessing route
async def get_egeria_bearer_token(request: Request):
    """Called once at login. Returns a short-lived Egeria bearer token so that
    subsequent catalog API calls can pass X-Egeria-Token instead of user_pwd.

    The platform gate (egeria_auth.resolve_platform): the service password is only ever used for an
    allow-listed platform; any other `url` needs the caller's own password (and
    PORTAL_ALLOW_CUSTOM_PLATFORMS). The token is bound to the platform it was minted for, and the response
    names that platform. The body is read only as application/json (415 otherwise), so a cross-site
    text/plain "simple" POST cannot reach here."""
    from egeria_auth import (_token_expired as egeria_auth_token_expired, bind_token_platform,
                             default_platform_url, demo_persona_refusal, forget_token, is_caller_password, named_user_refusal, normalize_platform_url,
                             platform_accepts_token, remember_token, resolve_platform, reusable_token, service_user, token_reuse_key,
                             token_reuse_lock)
    ctype = (request.headers.get("content-type") or "").split(";")[0].strip().lower()
    if ctype != "application/json":
        raise HTTPException(status_code=415, detail="Send the credentials as application/json.")
    try:
        body = await request.json()
    except Exception:
        body = {}
    if not isinstance(body, dict):
        body = {}
    caller_pwd = body.get("password") or None
    # Raises PlatformRefused (400) before any outbound call; outside the try below, so it is not a 500.
    url = resolve_platform(body.get("url"), has_caller_password=is_caller_password(caller_pwd))
    # PO-41: with no password sent, the token is for the Portal's own user only. A user_id that is not
    # EGERIA_USER is refused: signing in as a caller-named user with the Portal's password let
    # {user_id: X} mint a token as X whenever X's password equals the service password. A password
    # that is sent (even one equal to the service password, as the demo personas' are) may go with
    # any user_id, as before. "Sent" is tested, not is_caller_password: on the demo every persona
    # password equals the service password, so that test would refuse every persona sign-in.
    # On the demo Portal (DEMO_MODE) that user_id must be a demo persona's (demo_persona_refusal below).
    asked_user = body.get("user_id") or None
    # PO-68: with no password sent, the login-gated modes need a signed-in Portal user (words above).
    demo_mode, server_managed = _login_modes()
    gated = caller_pwd is None and (demo_mode or server_managed)
    session = await _portal_session(request, demo_mode) if gated else None
    if caller_pwd is None and demo_mode:
        if session is None:
            raise HTTPException(status_code=401, detail=SIGN_IN_FIRST_WORDS)
        # then as before: the Portal's own user (PO-41 below)
    elif caller_pwd is None and server_managed:
        if session is None:
            raise HTTPException(status_code=401, detail=SIGN_IN_FIRST_WORDS)
        if asked_user and asked_user != session.user_id:
            raise HTTPException(status_code=400, detail=SESSION_OTHER_USER_WORDS)
        token = session.egeria_token or None
        if token is None:
            raise HTTPException(status_code=401, detail=SESSION_NO_TOKEN_WORDS)
        if egeria_auth_token_expired(token):
            raise HTTPException(status_code=401, detail=SESSION_TOKEN_EXPIRED_WORDS)
        # The sign-in (demo_auth_handler.login) was made at the Portal's own platform, EGERIA_PLATFORM_URL.
        if normalize_platform_url(url) != normalize_platform_url(default_platform_url()):
            raise HTTPException(status_code=400, detail=SESSION_OTHER_PLATFORM_WORDS)
        # The user's own token, minted at sign-in. Nothing is minted here, so `renew` cannot renew it:
        # an expired one is refused above and the user signs in again.
        bind_token_platform(token, url)
        return JSONResponse({"token": token, "user_id": session.user_id, "platform_url": url})
    # else local quickstart: no login gate, unchanged.
    refusal = named_user_refusal(asked_user, caller_pwd is not None, None)
    if refusal is not None:
        raise refusal
    user_id  = asked_user if caller_pwd is not None and asked_user else service_user()
    # On the demo Portal, a sent password goes only with a demo persona's user name (403 otherwise).
    refusal = demo_persona_refusal(user_id, caller_pwd is not None)
    if refusal is not None:
        raise refusal
    user_pwd = caller_pwd           or service_password()
    server   = body.get("server")   or os.environ.get("EGERIA_VIEW_SERVER",    "qs-view-server")
    try:
        # PO-40: the same password sent for the same platform, server and user gets back the token
        # already minted while it has 15 min left, so per-token caches survive a page load. Only when a
        # password was SENT (R1', Architect 2026-11-17): the demo personas' passwords equal the service
        # password, so is_caller_password would never reuse theirs. The key is the RESOLVED (url, server,
        # user, password) after the PO-41 rule above; with nothing sent (the env fallback) it mints per
        # call. `renew: true` (sent by every page's 401 refresher) always mints. The platform gate has
        # already run above, so no lookup happens before it (R4).
        reuse_key = token_reuse_key(url, server, user_id, user_pwd) if caller_pwd is not None else None
        reuse = bool(reuse_key) and body.get("renew") is not True
        # A restarted platform refuses the tokens it issued before, so ask it before handing one back. Outside
        # the lock: a platform that is slow to answer must not make page loads wait for each other.
        stored = reusable_token(reuse_key) if reuse else None
        if stored and not await platform_accepts_token(url, stored):
            forget_token(reuse_key, stored)
        lock = token_reuse_lock(reuse_key) if reuse_key else contextlib.nullcontext()
        async with lock:
            token = reusable_token(reuse_key) if reuse else None
            if token is None:
                from pyegeria import AssetMaker
                mgr = AssetMaker(view_server=server, platform_url=url, user_id=user_id, user_pwd=user_pwd)
                token = await mgr._async_create_egeria_bearer_token()
                bind_token_platform(token, url)
                if reuse_key:
                    remember_token(reuse_key, token)
        return JSONResponse({"token": token, "user_id": user_id, "platform_url": url})
    except Exception as exc:
        # No traceback with locals: user_pwd is in scope here, and a diagnostic traceback prints locals.
        logger.error(f"get_egeria_bearer_token failed: {type(exc).__name__}")
        raise HTTPException(status_code=500, detail=str(exc))


# Relationship types that represent schema *containment* (parent contains
# child schema element) — walked recursively to build the attribute tree.
# Deliberately does NOT include "Schema" (asset -> schemaType; that direction
# is already resolved via el["schemaType"] itself, not walked from here).
_SCHEMA_CONTAINMENT_RELS = {
    "RelationalDBSchema", "AttributeForSchema", "NestedSchemaAttribute",
    "SchemaAttributeType", "MapFromElementType", "MapToElementType",
}


def _to_int(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _node_from_related_element(re_: dict) -> dict:
    hdr = re_.get("elementHeader") or {}
    flat = _flat_props(re_.get("properties") or {})
    return {
        "guid":        hdr.get("guid", ""),
        "typeName":    (hdr.get("type") or {}).get("typeName", ""),
        "displayName": flat.get("displayName") or flat.get("qualifiedName", ""),
        "description": flat.get("description", ""),
        "dataType":    flat.get("dataType", ""),
        "required":    flat.get("isNullable") in ("False", False),
        "extraProps":  {k: v for k, v in flat.items()
                        if k not in ("displayName", "qualifiedName", "description", "dataType", "isNullable")},
        "children":    [],
        "classifications": [],
    }


def _node_from_metadata_expert_element(el: dict) -> dict:
    """Same shape as _node_from_related_element, but for the raw MetadataExpert
    shape (elementGUID/elementProperties.propertyValueMap) returned by the
    supplementary per-guid lookup — a different shape from AssetCatalog's."""
    flat = _flat_props(el.get("elementProperties") or {})
    type_info = (el.get("type") or {})
    return {
        "guid":        el.get("elementGUID", ""),
        "typeName":    type_info.get("typeName", ""),
        "displayName": flat.get("displayName") or flat.get("qualifiedName", ""),
        "description": flat.get("description", ""),
        "dataType":    flat.get("dataType", ""),
        "required":    flat.get("isNullable") in ("False", False),
        "extraProps":  {k: v for k, v in flat.items()
                        if k not in ("displayName", "qualifiedName", "description", "dataType", "isNullable")},
        "children":    [],
        "classifications": _extract_classifications_from_metadata_expert(el),
    }


def _serialize_schema(el: dict, mgr=None, as_of_time: Optional[str] = None,
                      identity_user_id: Optional[str] = None, identity_user_pwd: Optional[str] = None) -> dict:
    """Build the nested schemaType -> attribute -> nested-attribute tree.

    AssetCatalog.get_asset_graph_by_guid's response flattens the ENTIRE
    reachable subgraph into one top-level `relationships` list with no
    indication of which element each relationship attaches from, or which
    end is the container vs the member — both pieces the generic
    relationship extraction used for the "Relationships" section
    (_extract_relationships/_unwrap_rel_item) discards, and both required to
    reassemble a real tree:

    - `startingElementGUID` says which element pyegeria's traversal was
      visiting when it recorded the relationship (NOT reliably "the parent" —
      confirmed live it can be either end).
    - `relatedElementAtEnd1` resolves it: confirmed empirically against
      RETAILSCHEMA's real 3-level hierarchy (DeployedDatabaseSchema
      -[Schema]-> RelationalDBSchemaTypeList -[RelationalDBSchema]->
      RelationalDBSchemaType -[AttributeForSchema]-> RelationalTable
      -[NestedSchemaAttribute]-> RelationalColumn) that the parent is
      `relatedElement` when atEnd1 is True, and `startingElementGUID` when
      atEnd1 is False.

    A further gap: some nodes (e.g. the intermediate RelationalDBSchemaType,
    and columns reached via the atEnd1=True direction) only ever appear as a
    bare `startingElementGUID` in this response — never as a fully-described
    `relatedElement` anywhere in it, so their own displayName/typeName is
    simply not present. Confirmed live these are real schema elements, not
    noise, via a supplementary MetadataExpert.get_metadata_element_by_guid
    lookup (depth 0, cheap) for each one — done here when `mgr` is supplied.
    """
    if not el:
        return {"schemaType": None, "attributes": []}
    st = el.get("schemaType")
    if not isinstance(st, dict):
        return {"schemaType": None, "attributes": []}
    st_elem = st.get("relatedElement") or {}
    st_hdr = st_elem.get("elementHeader") or {}
    st_props = _flat_props(st_elem.get("properties") or {})
    schema_type_guid = st_hdr.get("guid", "")
    schema_type = {
        "guid":        schema_type_guid,
        "typeName":    (st_hdr.get("type") or {}).get("typeName", ""),
        "displayName": st_props.get("displayName") or st_props.get("qualifiedName", ""),
        "description": st_props.get("description", ""),
    }
    if not schema_type_guid:
        return {"schemaType": schema_type, "attributes": []}

    # parent_guid -> list of (child_guid, node-if-known-or-None, position)
    edges: dict = {}
    known_nodes: dict = {}  # guid -> node dict, for children we DO have full data for

    for r in (el.get("relationships") or []):
        if not isinstance(r, dict):
            continue
        rtype = ((r.get("relationshipHeader") or {}).get("type") or {}).get("typeName")
        if rtype not in _SCHEMA_CONTAINMENT_RELS:
            continue
        start = r.get("startingElementGUID")
        re_ = r.get("relatedElement") or {}
        related_guid = (re_.get("elementHeader") or {}).get("guid", "")
        if not start or not related_guid:
            continue
        at_end1 = r.get("relatedElementAtEnd1")
        rel_props = _flat_props(r.get("relationshipProperties") or {})
        position = _to_int(rel_props.get("position"))
        if at_end1:
            parent_guid, child_guid = related_guid, start
        else:
            parent_guid, child_guid = start, related_guid
        edges.setdefault(parent_guid, []).append((child_guid, position))
        # We only have full node data for `related_guid` (the relatedElement
        # side) — if that's the child, keep it; if it's the parent, we
        # already have that from schemaType or an earlier level's own
        # known_nodes entry.
        if child_guid == related_guid:
            known_nodes[child_guid] = _node_from_related_element(re_)

    # Resolve any child guid we don't have full data for via a supplementary
    # by-guid lookup (cheap, depth 0) — see docstring above. Also use this same
    # per-guid lookup to fetch classifications for every node we already know
    # about: AssetCatalog's relatedElement.elementHeader never populates
    # `classifications` for graph-traversal results (confirmed live — always
    # absent even when the top-level asset fetch for the same guid DOES
    # return real classification data), so this is the only way to get real
    # classification data onto schema-tree nodes.
    if mgr is not None:
        missing = set()
        for children in edges.values():
            for child_guid, _pos in children:
                if child_guid not in known_nodes:
                    missing.add(child_guid)
        all_guids = missing | set(known_nodes.keys())
        if all_guids:
            try:
                me = _metadata_expert_from_asset_maker(mgr)
                for guid in all_guids:
                    try:
                        raw_el = me.get_metadata_element_by_guid(guid, graph_query_depth=0, output_format="JSON",
                                                                 **({"as_of_time": as_of_time} if as_of_time else {}))
                    except Exception:
                        logger.debug("schema tree: could not resolve node %s", guid)
                        continue
                    if not isinstance(raw_el, dict):
                        continue
                    if guid in missing:
                        known_nodes[guid] = _node_from_metadata_expert_element(raw_el)
                    else:
                        classifs = _extract_classifications_from_metadata_expert(raw_el)
                        if classifs:
                            known_nodes[guid]["classifications"] = classifs
            except Exception:
                logger.debug("schema tree: could not create MetadataExpert for supplementary lookups")

    def _children_of(guid: str, visited: set) -> list:
        nodes = []
        for child_guid, position in edges.get(guid, []):
            if not child_guid or child_guid in visited:
                continue
            node = known_nodes.get(child_guid)
            if not node:
                continue  # genuinely unresolvable (lookup failed) — skip rather than show a blank row
            node = dict(node)
            node["position"] = position
            visited.add(child_guid)
            node["children"] = _children_of(child_guid, visited)
            nodes.append(node)
        nodes.sort(key=lambda n: (n.get("position") is None, n.get("position") or 0))
        return nodes

    attributes = _children_of(schema_type_guid, {schema_type_guid})

    # Badge each node with its assigned glossary term(s), if any -- one bounded
    # SemanticAssignment fetch for the whole tree (see semantic_links.py), not
    # one relationship call per node. termsStatus says how far to trust the
    # badges, so a missing badge is never silently read as "no term":
    #   "complete" -- every assignment was read; "capped" -- the read stopped at
    #   termsReadLimit, so some badges may be missing; "failed" -- the read failed,
    #   no badges at all; None -- no attributes to badge.
    terms_status = None
    from semantic_links import READ_LIMIT
    if mgr is not None and attributes:
        def _collect_guids(nodes, out):
            for n in nodes:
                if n.get("guid"):
                    out.add(n["guid"])
                _collect_guids(n.get("children") or [], out)
            return out

        try:
            from semantic_links import terms_for_element_guids
            ce = _classification_explorer_from_asset_maker(mgr)
            # identity keys semantic_links' short shared cache of the assignment read; _serialize_schema runs
            # inside the request, so request_identity() sees this request's token (None = expired: no cache)
            terms_by_guid, capped = terms_for_element_guids(ce, _collect_guids(attributes, set()), as_of_time,
                                                            identity=request_identity(identity_user_id, identity_user_pwd))
            terms_status = "capped" if capped else "complete"
        except Exception:
            logger.debug("schema tree: could not resolve assigned glossary terms")
            terms_by_guid, terms_status = {}, "failed"

        if terms_by_guid:
            def _apply_terms(nodes):
                for n in nodes:
                    n["assignedTerms"] = terms_by_guid.get(n.get("guid"), [])
                    _apply_terms(n.get("children") or [])
            _apply_terms(attributes)

    return {"schemaType": schema_type, "attributes": attributes,
            "termsStatus": terms_status, "termsReadLimit": READ_LIMIT}


def _serialize_tech_type(el: dict) -> dict:
    """Serialise a technology type list element (flat ValidMetadataValue dict)."""
    templates = el.get("catalogTemplates") or []
    return {
        "guid":                        el.get("technologyTypeGUID") or el.get("guid") or "",
        "qualifiedName":               el.get("qualifiedName") or "",
        "displayName":                 el.get("displayName") or el.get("name") or "",
        "deployedImplementationType":  el.get("deployedImplementationType") or el.get("displayName") or el.get("name") or "",
        "description":                 el.get("description") or "",
        "category":                    el.get("category") or "",
        "templateCount":               len(templates) if isinstance(templates, list) else 0,
        "classifications":             _extract_classifications(_header(el)),
    }


def _normalize_placeholder(ph: dict) -> dict:
    """Normalise a placeholder property dict — handles both naming conventions."""
    return {
        "name":        ph.get("placeholderPropertyName") or ph.get("name") or "",
        "dataType":    ph.get("placeholderPropertyDataType") or ph.get("dataType") or "string",
        "required":    ph.get("required") is True or ph.get("required") == "true",
        "example":     ph.get("example") or ph.get("exampleValue") or "",
        "description": ph.get("description") or "",
    }


def _normalize_request_param(p: dict) -> dict:
    return {
        "name":        p.get("name") or p.get("parameterName") or "",
        "dataType":    p.get("dataType") or "string",
        "required":    p.get("required") is True or p.get("required") == "true",
        "description": p.get("description") or "",
        "example":     p.get("example") or "",
    }


def _normalize_produced_annotation(a: dict) -> dict:
    other = {}
    raw_other = a.get("otherPropertyValues") or {}
    if isinstance(raw_other, dict):
        other = {k: v for k, v in raw_other.items() if v not in (None, "", [], {})}
    return {
        "name":               a.get("name") or "",
        "description":        a.get("description") or "",
        "analysisStepName":   a.get("analysisStepName") or "",
        "openMetadataTypeName": a.get("openMetadataTypeName") or "",
        "explanation":        a.get("explanation") or "",
        "otherPropertyValues": other,
    }


def _normalize_analysis_step(s: dict) -> dict:
    return {
        "name":        s.get("name") or "",
        "description": s.get("description") or "",
    }


def _normalize_action_target(t: dict) -> dict:
    return {
        "name":        t.get("name") or "",
        "description": t.get("description") or "",
        "required":    t.get("required") is True or t.get("required") == "true",
        "typeName":    t.get("technicalName") or t.get("openMetadataTypeName") or t.get("typeName") or "",
    }


def _normalize_guard(g: dict) -> dict:
    return {
        "guard":           g.get("guard") or "",
        "description":     g.get("description") or "",
        "completionStatus": g.get("completionStatus") or "",
    }


def _extract_survey_spec(spec: dict) -> dict:
    """Extract the survey specification fields from a governanceActionProcesses or resourceList entry."""
    raw_params     = spec.get("supportedRequestParameter") or []
    raw_steps      = spec.get("supportedAnalysisStep") or []
    raw_produced   = spec.get("producedAnnotationType") or []
    raw_guards     = spec.get("producedGuard") or []
    raw_sup_tgts   = spec.get("supportedActionTarget") or []
    raw_prod_tgts  = spec.get("producedActionTarget") or []
    params   = sorted(
        [_normalize_request_param(p) for p in raw_params if isinstance(p, dict)],
        key=lambda p: (not p["required"], p["name"].lower()),
    )
    return {
        "parameters":            params,
        "analysisSteps":         [_normalize_analysis_step(s) for s in raw_steps if isinstance(s, dict)],
        "producedAnnotationTypes": [_normalize_produced_annotation(a) for a in raw_produced if isinstance(a, dict)],
        "producedGuards":        [_normalize_guard(g) for g in raw_guards if isinstance(g, dict)],
        "supportedActionTargets": [_normalize_action_target(t) for t in raw_sup_tgts if isinstance(t, dict)],
        "producedActionTargets": [_normalize_action_target(t) for t in raw_prod_tgts if isinstance(t, dict)],
    }


def _serialize_governance_process_list_item(el: dict) -> dict:
    hdr, props = _header(el), _props(el)
    return {
        "guid":          hdr.get("guid", ""),
        "typeName":      _type_name(el),
        "displayName":   props.get("displayName") or props.get("name") or "",
        "qualifiedName": props.get("qualifiedName") or "",
        "description":   props.get("description") or "",
    }


def _serialize_governance_process_detail(raw: dict) -> dict:
    """Serialise a GovernanceOfficer.get_governance_action_process_graph() response.

    That call returns {governanceActionProcess, firstProcessStep, nextProcessSteps,
    processStepLinks, governanceActionProcessMermaidGraph} — a shape specific to
    process/step structure (0462 Governance Action Processes), not a plain Asset
    element, so it needs its own serializer rather than the generic _serialize().
    """
    gap   = raw.get("governanceActionProcess") or {}
    hdr   = _header(gap)
    props = _props(gap)
    spec  = gap.get("specification") or {}

    steps_by_guid: dict = {}

    # A step's own scalar properties beyond the four named fields already
    # broken out — e.g. ignoreMultipleTriggers, waitTime, additionalProperties.
    # Previously dropped entirely, same rationale as _extract_props for the
    # process's own properties above.
    _STEP_SKIP = {"class", "displayName", "name", "qualifiedName", "description"}

    def _add_step(step_el: dict, is_first: bool = False, start_link_props: Optional[dict] = None):
        s_hdr = _header(step_el)
        s_guid = s_hdr.get("guid", "")
        if not s_guid or s_guid in steps_by_guid:
            return
        s_props = step_el.get("processStepProperties") or _props(step_el)
        steps_by_guid[s_guid] = {
            "guid":          s_guid,
            "typeName":      (s_hdr.get("type") or {}).get("typeName", ""),
            "displayName":   s_props.get("displayName") or s_props.get("name") or "",
            "qualifiedName": s_props.get("qualifiedName") or "",
            "description":   s_props.get("description") or "",
            "isFirst":       is_first,
            "extraProps":    _extract_props({k: v for k, v in s_props.items() if k not in _STEP_SKIP}),
            # Properties of the relationship that starts this step (e.g. guard,
            # if the platform ever populates one on the entry link) — only ever
            # set for the first step; other steps are reached via stepLinks
            # instead, already surfaced in the Step Flow table.
            "startLinkProps": start_link_props or None,
        }

    first_step_rel = raw.get("firstProcessStep") or {}
    first_element = first_step_rel.get("element") or {}
    if first_element:
        # firstProcessStep is {"element": {...}, "linkGUID": "...", maybe more} —
        # everything but "element" describes the relationship that starts this
        # step, captured generically rather than assumed to be empty.
        _FIRST_LINK_SKIP = {"element", "class"}
        start_link_props = _extract_props({k: v for k, v in first_step_rel.items() if k not in _FIRST_LINK_SKIP})
        _add_step(first_element, is_first=True, start_link_props=start_link_props)
    for step_el in _safe_list(raw.get("nextProcessSteps")):
        _add_step(step_el)

    # GovernanceActionProcessFlow relationship properties: guard/mandatoryGuard
    # are named fields because the Step Flow table always shows them, but the
    # relationship can carry other scalar properties too (e.g. a description) --
    # captured generically here rather than silently dropped, same rationale as
    # _extract_props below for the process's own properties.
    _STEP_LINK_SKIP = {"previousProcessStep", "nextProcessStep", "class", "guard", "mandatoryGuard"}

    step_links = []
    for link in _safe_list(raw.get("processStepLinks")):
        prev_stub = link.get("previousProcessStep") or {}
        next_stub = link.get("nextProcessStep") or {}
        prev_guid = prev_stub.get("guid", "")
        next_guid = next_stub.get("guid", "")
        extra_props = _extract_props({k: v for k, v in link.items() if k not in _STEP_LINK_SKIP})
        step_links.append({
            "fromGuid": prev_guid,
            "fromName": steps_by_guid.get(prev_guid, {}).get("displayName") or prev_stub.get("uniqueName") or "",
            "toGuid":   next_guid,
            "toName":   steps_by_guid.get(next_guid, {}).get("displayName") or next_stub.get("uniqueName") or "",
            "guard":    link.get("guard") or "",
            "mandatoryGuard": bool(link.get("mandatoryGuard")),
            "extraProps": extra_props,
        })

    return {
        "guid":          hdr.get("guid", ""),
        "typeName":      (hdr.get("type") or {}).get("typeName", ""),
        "displayName":   props.get("displayName") or props.get("name") or "",
        "qualifiedName": props.get("qualifiedName") or "",
        "description":   props.get("description") or "",
        # The process's own remaining scalar properties (formula,
        # implementationDescription, owner, additionalProperties, …) beyond the
        # four named fields above — previously dropped entirely, with nowhere
        # in the frontend to show them even if they had been kept.
        "props":          _extract_props(props),
        "governanceActionProcessMermaidGraph": raw.get("governanceActionProcessMermaidGraph") or "",
        "steps":          list(steps_by_guid.values()),
        "stepLinks":      step_links,
        "specification":  _extract_survey_spec(spec) if spec else None,
    }


def _serialize_tech_type_detail(el: dict) -> dict:
    """Serialise a technology type detail element for the UI."""
    base = _serialize_tech_type(el)

    # Mermaid graphs
    for field in ("mermaidGraph", "specificationMermaidGraph"):
        val = el.get(field)
        if val and isinstance(val, str) and not val.lower().startswith("no "):
            base[field] = val

    # --- Catalog Templates ---
    raw_templates = el.get("catalogTemplates") or []
    templates = []
    for t in raw_templates:
        if not isinstance(t, dict):
            continue
        rel_el = (t.get("relatedElement") or {})
        rel_props = rel_el.get("properties") or {}
        rel_hdr   = rel_el.get("elementHeader") or {}
        spec = t.get("specification") or {}
        raw_placeholders = spec.get("placeholderProperty") or []
        placeholders = [_normalize_placeholder(p) for p in raw_placeholders if isinstance(p, dict)]
        # Sort: required first
        placeholders.sort(key=lambda p: (not p["required"], p["name"].lower()))
        templates.append({
            "displayName": t.get("displayName") or rel_props.get("displayName") or "",
            "description": t.get("description") or rel_props.get("description") or "",
            "guid":        (rel_hdr.get("guid") or rel_el.get("guid") or
                            t.get("guid") or ""),
            "resourceUse": t.get("resourceUse") or "",
            "placeholders": placeholders,
        })
    base["catalogTemplates"] = templates

    # --- Governance Processes ---
    raw_processes = el.get("governanceActionProcesses") or []
    processes = []
    for gp in raw_processes:
        if not isinstance(gp, dict):
            continue
        rel_el    = (gp.get("relatedElement") or {})
        rel_props = rel_el.get("properties") or {}
        rel_hdr   = rel_el.get("elementHeader") or {}
        spec = gp.get("specification") or {}
        survey_spec = _extract_survey_spec(spec)
        entry = {
            # rel_props.displayName is the actual process name; gp.displayName is the resourceUse label
            "displayName": rel_props.get("displayName") or gp.get("displayName") or "",
            "description": gp.get("description") or rel_props.get("description") or "",
            "guid":        rel_hdr.get("guid") or rel_el.get("guid") or gp.get("guid") or "",
            "resourceUse": gp.get("resourceUse") or "",
            "typeName":    (rel_hdr.get("type") or {}).get("typeName") or "",
        }
        entry.update(survey_spec)
        processes.append(entry)
    base["governanceActionProcesses"] = processes

    # --- Resource List (GovernanceActionTypes) ---
    raw_resources = el.get("resourceList") or []
    resource_list = []
    for r in raw_resources:
        if not isinstance(r, dict):
            continue
        rel_el    = (r.get("relatedElement") or {})
        rel_props = rel_el.get("properties") or {}
        rel_hdr   = rel_el.get("elementHeader") or {}
        spec = r.get("specification") or {}
        survey_spec = _extract_survey_spec(spec)
        entry = {
            "displayName": rel_props.get("displayName") or r.get("displayName") or "",
            "qualifiedName": rel_props.get("qualifiedName") or "",
            "description": r.get("description") or rel_props.get("description") or "",
            "guid":        rel_hdr.get("guid") or rel_el.get("guid") or "",
            "resourceUse": r.get("resourceUse") or "",
            "typeName":    (rel_hdr.get("type") or {}).get("typeName") or "",
        }
        entry.update(survey_spec)
        resource_list.append(entry)
    base["resourceList"] = resource_list

    # --- External References ---
    raw_refs = el.get("externalReferences") or []
    ext_refs = []
    for ref in raw_refs:
        if not isinstance(ref, dict):
            continue
        rel_el    = (ref.get("relatedElement") or {})
        rel_props = rel_el.get("properties") or {}
        rel_hdr   = rel_el.get("elementHeader") or {}
        ext_refs.append({
            "displayName": ref.get("displayName") or rel_props.get("displayName") or "",
            "description": ref.get("description") or rel_props.get("description") or "",
            "url":         ref.get("url") or rel_props.get("url") or "",
            "guid":        rel_hdr.get("guid") or rel_el.get("guid") or "",
        })
    base["externalReferences"] = ext_refs

    return base


# ── Debug / diagnostic endpoints ─────────────────────────────────────────────

@router.get("/api/debug/raw/{guid}", summary="Fetch the raw, unserialized Egeria payload for any GUID")
def debug_raw_element(
    request: Request,
    guid: str,
    depth: int = Query(1, ge=0, le=5, description="graphQueryDepth to request from Egeria"),
    url: Optional[str] = Query(None), server: Optional[str] = Query(None),
    user_id: Optional[str] = Query(None),
    as_of_time: Optional[str] = Query(None, description="ISO 8601; null/absent = now (the view's As-of slider)"),
):
    """Return the raw pyegeria/Egeria element response for any GUID — for advanced
    users who want to see the actual payload Egeria returns, rather than the
    web app's serialized/flattened shape. Works for any element type (asset,
    schema attribute, glossary term, governance definition, community, etc.),
    not just Tech Catalog assets, since MetadataExpert.get_metadata_element_by_guid
    is a generic Open Metadata client-level call — confirmed live against
    assets, schema attributes, and glossary terms alike. Mounted once here but
    reachable from any app in this FastAPI instance (all handlers share one app).

    Response:
    - raw: the full element dict exactly as pyegeria returned it
    - fetch_method: which pyegeria call actually produced it
    - element_type / element_keys: quick-glance summary
    - classifications: normalized (typeName + properties) for convenience,
      alongside the untouched raw classification data inside `raw` itself
    """
    user_pwd = None  # never from the URL: a password in a query string lands in access logs
    token = _token_from_request(request)
    el = None
    fetch_method = "unknown"
    classifications: list = []

    # Primary: MetadataExpert's generic per-guid fetch — works for any
    # element type, not just Assets, so it's the right default for a
    # general-purpose "show me the raw payload" tool.
    try:
        from pyegeria import MetadataExpert
        u, s, uid, pwd = _creds(url, server, user_id, user_pwd)
        me = MetadataExpert(view_server=s, platform_url=u, user_id=uid, user_pwd=pwd)
        _apply_token(me, token)
        raw_el = me.get_metadata_element_by_guid(guid, graph_query_depth=depth, output_format="JSON",
                                                 **({"as_of_time": as_of_time} if as_of_time else {}))
        if isinstance(raw_el, dict) and raw_el:
            el = raw_el
            fetch_method = f"MetadataExpert.get_metadata_element_by_guid(depth={depth})"
            classifications = _extract_classifications_from_metadata_expert(raw_el)
    except Exception:
        logger.debug("debug_raw_element: MetadataExpert lookup failed for %s", guid, exc_info=True)

    # Fallback chain: asset-graph fetch, broader infrastructure search, then
    # GlossaryManager — kept from the original classification-diagnosis
    # version of this endpoint in case MetadataExpert can't resolve a guid
    # for some reason.
    if not el:
        try:
            mgr = _asset_maker(url, server, user_id, user_pwd, token=token)
            raw = mgr.get_asset_by_guid(
                guid=guid,
                output_format="JSON",
                body={"class": "GetRequestBody", "graphQueryDepth": depth,
                      **({"asOfTime": as_of_time} if as_of_time else {})},
            )
            el = raw[0] if isinstance(raw, list) else raw
            fetch_method = f"AssetMaker.get_asset_by_guid(depth={depth})"
            classifications = _extract_classifications(_header(el))
        except Exception:
            pass

    if not el:
        try:
            mgr = _asset_maker(url, server, user_id, user_pwd, token=token)
            raw = mgr.find_infrastructure(search_string="*", output_format="JSON", graph_query_depth=depth,
                                          **({"as_of_time": as_of_time} if as_of_time else {}))
            found = _find_by_guid(raw, guid)
            if found:
                el = found
                fetch_method = "AssetMaker.find_infrastructure"
                classifications = _extract_classifications(_header(el))
        except Exception:
            pass

    if not el:
        try:
            from pyegeria import GlossaryManager
            u, s, uid, pwd = _creds(url, server, user_id, user_pwd)
            gm = GlossaryManager(view_server=s, platform_url=u, user_id=uid, user_pwd=pwd)
            _apply_token(gm, token)
            raw = gm.get_term_by_guid(guid, output_format="JSON", body={"class": "GetRequestBody", "graphQueryDepth": depth,
                                                                     **({"asOfTime": as_of_time} if as_of_time else {})})
            el = raw
            fetch_method = f"GlossaryManager.get_term_by_guid(depth={depth})"
            classifications = _extract_classifications(_header(el))
        except Exception:
            pass

    if not el:
        raise HTTPException(status_code=404, detail=(f"{guid!r} did not exist at {as_of_time}" if as_of_time
                                                     else f"Could not fetch element {guid!r} via any method"))

    return JSONResponse({
        "guid":            guid,
        "fetch_method":     fetch_method,
        "element_type":     (el.get("type") or {}).get("typeName") or _type_name(el),
        "element_keys":     list(el.keys()),
        "classifications":  classifications,
        "raw":              el,
    })


# ── SPA route ─────────────────────────────────────────────────────────────────

@router.get("/tech-catalog", include_in_schema=False)
def serve_spa():
    if not _HTML.exists():
        raise HTTPException(status_code=404, detail="tech-catalog.html not found")
    return FileResponse(_HTML, media_type="text/html",
                        headers={"Cache-Control": "no-store, must-revalidate"})


# ── Common query params ───────────────────────────────────────────────────────

_CRED_PARAMS = dict(
    url      = Query(None),
    server   = Query(None),
    user_id  = Query(None),
)   # no user_pwd: a password never travels in a query string


# ── Infrastructure subtypes ───────────────────────────────────────────────────
# The Infrastructure section has one tab per direct subtype of Infrastructure,
# read from Egeria's type system rather than a fixed list, so a subtype someone
# defines later (say Equipment, beside ITInfrastructure) gets its own tab. The
# entity type map is cached per platform+server for _INFRA_TYPES_TTL seconds;
# ?refresh=true reloads it.
_INFRA_ROOT = "Infrastructure"
_INFRA_DEFAULT = "ITInfrastructure"
_INFRA_TYPES_TTL = 600
_INFRA_TYPES_CACHE: dict = {}  # (url, server) -> (loaded_at, {name: {supertype, abstract, desc}})


def _entity_type_map(url, server, user_id, user_pwd, token: Optional[str] = None, refresh: bool = False) -> dict:
    from pyegeria import ValidMetadataManager
    from type_system_handler import _normalize_raw, _sup_name
    u, s, uid, pwd = _creds(url, server, user_id, user_pwd)
    hit = _INFRA_TYPES_CACHE.get((u, s))
    if hit and not refresh and time.monotonic() - hit[0] < _INFRA_TYPES_TTL:
        return hit[1]
    c = ValidMetadataManager(view_server=s, platform_url=u, user_id=uid, user_pwd=pwd)
    _apply_token(c, token)
    try:
        raw = _normalize_raw(c.get_all_entity_defs(), "Entity definitions")
    finally:
        c.close_session()
    types = {
        td["name"]: {"supertype": _sup_name(td), "abstract": bool(td.get("isAbstract")),
                     "desc": td.get("description") or ""}
        for td in raw if td.get("name")
    }
    _INFRA_TYPES_CACHE[(u, s)] = (time.monotonic(), types)
    return types


def _is_or_descends_from(name: str, root: str, types: dict) -> bool:
    seen = set()
    while name and name not in seen:
        if name == root:
            return True
        seen.add(name)
        name = (types.get(name) or {}).get("supertype")
    return False


@router.get("/api/tech-catalog/infrastructure/types")
def list_infrastructure_types(
    request: Request,
    url: Optional[str] = Query(None), server: Optional[str] = Query(None),
    user_id: Optional[str] = Query(None),
    refresh: bool = Query(False, description="Reload the type system instead of using the cached copy"),
):
    """Direct subtypes of Infrastructure, each with how many types descend from
    it (itself included), for the Infrastructure section's tabs."""
    user_pwd = None  # never from the URL: a password in a query string lands in access logs
    try:
        types = _entity_type_map(url, server, user_id, user_pwd, token=_token_from_request(request), refresh=refresh)
    except Exception as exc:
        if _is_auth_error(exc):
            raise auth_http_exception(exc, str(exc))
        logger.exception("list_infrastructure_types failed")
        raise HTTPException(status_code=500, detail=str(exc))
    subs = []
    for name, t in types.items():
        if t["supertype"] != _INFRA_ROOT:
            continue
        subs.append({
            "name": name, "abstract": t["abstract"], "desc": t["desc"],
            "descendantCount": sum(1 for n in types if _is_or_descends_from(n, name, types)),
        })
    subs.sort(key=lambda t: (t["name"] != _INFRA_DEFAULT, t["name"]))
    root = types.get(_INFRA_ROOT) or {}
    return JSONResponse({"root": _INFRA_ROOT, "rootKnown": bool(root),
                         "rootAbstract": bool(root.get("abstract")), "types": subs})


# ── List endpoints ────────────────────────────────────────────────────────────

@router.get("/api/tech-catalog/infrastructure")
def list_infrastructure(
    request: Request,
    q:          str = Query("*"),
    type_name:  str = Query(_INFRA_DEFAULT, description="Infrastructure or one of its subtypes; subtypes of it are included"),
    start_from: int = Query(0, ge=0),
    page_size:  int = Query(_LIST_PAGE, ge=1, le=500),
    url: Optional[str] = Query(None), server: Optional[str] = Query(None),
    user_id: Optional[str] = Query(None),
    as_of_time: Optional[str] = Query(None, description="ISO 8601; null/absent = now"),
    include_templates: bool = Query(False, description="When False, elements with the Template classification are excluded"),
):
    user_pwd = None  # never from the URL: a password in a query string lands in access logs
    token = _token_from_request(request)
    if type_name != _INFRA_DEFAULT:
        try:
            types = _entity_type_map(url, server, user_id, user_pwd, token=token)
        except Exception as exc:
            logger.exception("tech-catalog: type system lookup failed")
            raise HTTPException(status_code=500, detail=str(exc))
        if not _is_or_descends_from(type_name, _INFRA_ROOT, types):
            raise HTTPException(status_code=400, detail=f"'{type_name}' is not Infrastructure or a subtype of it")
    try:
        mgr = _asset_maker(url, server, user_id, user_pwd, token=token)
    except Exception as exc:
        logger.exception("tech-catalog: AssetMaker connection failed")
        raise HTTPException(status_code=500, detail=str(exc))
    try:
        raw, capped = _page_all(lambda start, size: mgr.find_infrastructure(
            search_string=q or "*",
            metadata_element_type=type_name,
            deployment_status_list=[],
            start_from=start,
            page_size=size,
            output_format="JSON",
            sequencing_order=_SEQ_ORDER,
            sequencing_property=_SEQ_PROP,
            graph_query_depth=0,
            as_of_time=as_of_time or None,
            skip_classified_elements=[] if include_templates else ["Template"],
        ), page_size=page_size, start_from=start_from)
        items = [_serialize(e) for e in _safe_list(raw)]
        return JSONResponse({"items": items, "total": len(items), "capped": capped})
    except Exception as exc:
        logger.exception("list_infrastructure failed")
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/api/tech-catalog/software-capabilities")
def list_software_capabilities(
    request: Request,
    q:          str = Query("*"),
    start_from: int = Query(0, ge=0),
    page_size:  int = Query(_LIST_PAGE, ge=1, le=500),
    url: Optional[str] = Query(None), server: Optional[str] = Query(None),
    user_id: Optional[str] = Query(None),
    as_of_time: Optional[str] = Query(None, description="ISO 8601; null/absent = now"),
    include_templates: bool = Query(False, description="When False, elements with the Template classification are excluded"),
):
    user_pwd = None  # never from the URL: a password in a query string lands in access logs
    try:
        mgr = _asset_maker(url, server, user_id, user_pwd, token=_token_from_request(request))
    except Exception as exc:
        logger.exception("tech-catalog: AssetMaker connection failed")
        raise HTTPException(status_code=500, detail=str(exc))
    try:
        raw, capped = _page_all(lambda start, size: mgr.find_software_capabilities(
            search_string=q or "*",
            start_from=start,
            page_size=size,
            output_format="JSON",
            graph_query_depth=0,
            as_of_time=as_of_time or None,
            skip_classified_elements=[] if include_templates else ["Template"],
        ), page_size=page_size, start_from=start_from)
        items = [_serialize(e) for e in _safe_list(raw)]
        return JSONResponse({"items": items, "total": len(items), "capped": capped})
    except Exception as exc:
        logger.exception("list_software_capabilities failed")
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/api/tech-catalog/endpoints")
def list_endpoints(
    request: Request,
    q:          str = Query("*"),
    start_from: int = Query(0, ge=0),
    page_size:  int = Query(_LIST_PAGE, ge=1, le=500),
    url: Optional[str] = Query(None), server: Optional[str] = Query(None),
    user_id: Optional[str] = Query(None),
    as_of_time: Optional[str] = Query(None, description="ISO 8601; null/absent = now"),
    include_templates: bool = Query(False, description="When False, elements with the Template classification are excluded"),
):
    user_pwd = None  # never from the URL: a password in a query string lands in access logs
    try:
        mgr = _connection_maker(url, server, user_id, user_pwd, token=_token_from_request(request))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    try:
        raw, capped = _page_all(lambda start, size: mgr.find_endpoints(
            search_string=q or "*",
            output_format="JSON",
            start_from=start,
            page_size=size,
            graph_query_depth=0,
            as_of_time=as_of_time or None,
        ), page_size=page_size, start_from=start_from)
        if not include_templates:
            raw = [e for e in _safe_list(raw) if not _is_template(e)]
        items = [_serialize(e) for e in _safe_list(raw)]
        return JSONResponse({"items": items, "total": len(items), "capped": capped})
    except Exception as exc:
        logger.exception("list_endpoints failed")
        raise HTTPException(status_code=500, detail=str(exc))


# List endpoints return every page, not just the first. Egeria's paging
# contract: only an EMPTY page means done. A short page is not the end — the
# server drops Template-classified elements after paging, so a page can come
# back short with more behind it. One page of 100 sorted by name used to show
# only `1.0.yaml`/`6.2.yaml` in Data Stores (hundreds of same-named files sort
# first), 97 of 836 endpoints, 100 of 262 tech types, and so on.
_DATA_ASSET_PAGE = _LIST_PAGE
_DATA_ASSET_MAX_PAGES = _LIST_MAX_PAGES


def _search_regex(q: Optional[str]) -> str:
    """Egeria treats the search string as a regular expression; a user's text
    is literal ("week1.csv" must not match "week1Xcsv")."""
    q = (q or "").strip()
    if not q or q == "*":
        return "*"
    return "".join("\\" + c if c in ".^$*+?()[]{}|\\" else c for c in q)


def _scroll_page(fetch, start_from: int, page_size: int) -> tuple:
    """One page plus whether more exist. A short page is not proof of the end
    (elements can be dropped after paging), so probe one element past it."""
    batch = _safe_list(fetch(start_from, page_size))
    more = bool(batch) and bool(_safe_list(fetch(start_from + page_size, 1)))
    return batch, more


def _page_all(fetch, page_size: int = _LIST_PAGE, max_pages: int = _LIST_MAX_PAGES,
              start_from: int = 0) -> tuple:
    """Call fetch(start_from, page_size) page after page until an empty page,
    de-duplicating by GUID. Returns (raw_elements, capped)."""
    out, seen = [], set()
    for p in range(max_pages):
        batch = _safe_list(fetch(start_from + p * page_size, page_size))
        if not batch:
            return out, False
        for e in batch:
            guid = ((e or {}).get("elementHeader") or {}).get("guid") if isinstance(e, dict) else None
            if guid and guid in seen:
                continue
            if guid:
                seen.add(guid)
            out.append(e)
    return out, True


def _find_all_data_assets(mgr, type_name: str, q: str, as_of_time: Optional[str],
                          include_templates: bool, page_size: int = _DATA_ASSET_PAGE,
                          max_pages: int = _DATA_ASSET_MAX_PAGES) -> tuple:
    """Every data asset of type_name (subtypes included), paged until an empty
    page, de-duplicated by GUID. Returns (raw_elements, capped). Sync: for
    sync callers only."""
    return _page_all(lambda start, size: mgr.find_data_assets(
        **_data_asset_query(type_name, q, as_of_time, include_templates), start_from=start, page_size=size,
    ), page_size=page_size, max_pages=max_pages)


def _data_asset_query(type_name: str, q: str, as_of_time: Optional[str], include_templates: bool) -> dict:
    return dict(
        search_string=q or "*",
        metadata_element_type=type_name,
        content_status_list=[],
        output_format="JSON",
        sequencing_order=_SEQ_ORDER,
        sequencing_property=_SEQ_PROP,
        graph_query_depth=0,
        as_of_time=as_of_time or None,
        skip_classified_elements=[] if include_templates else ["Template"],
    )


# Whole-list cache. Data Stores / Feeds / Sets are shown as a type tree with
# counts, which needs the whole list (Egeria has no cheap count); Software
# Components and Governance Processes are filtered in the browser, which also
# needs the whole list. Loading one takes seconds, so each is cached per user
# (zone access differs) for _DA_TTL and filled in the background — the same
# non-blocking pattern as operations_handler's server report cache:
#   cold     → start one background Task, return {"loading": true}; the UI polls
#   fresh    → return the cached list
#   stale    → return the cached list with {"stale": true}, refresh in background
#   refresh=true (the UI's Refresh button) → drop the entry, load again
# TTL default 15 min (TECH_CATALOG_LIST_CACHE_SECONDS): these lists change
# slowly, the UI shows the data's age, and Refresh forces a reload.
# _get_list_cached must stay sync (no await) so check-and-create-task is
# atomic: exactly one fill Task per key.
_DA_TTL = float(os.environ.get("TECH_CATALOG_LIST_CACHE_SECONDS", "900"))
_da_cache: dict = {}        # key → {"items", "byType", "capped", "ts", "refreshing"}
_da_tasks: dict = {}        # key → asyncio.Task
_da_errors: dict = {}       # key → error text from a failed cold fill


async def _async_asset_maker(url, server, user_id, user_pwd, token: Optional[str] = None):
    """Async twin of _asset_maker (see _automated_curation_async for why)."""
    from pyegeria import AssetMaker
    u, s, uid, pwd = _creds(url, server, user_id, user_pwd)
    mgr = AssetMaker(view_server=s, platform_url=u, user_id=uid, user_pwd=pwd)
    check_client_platform(mgr, token)
    if token:
        use_token(mgr, token)   # never falls back to the service user; see egeria_auth.use_token
    else:
        await mgr._async_create_egeria_bearer_token()
    return mgr


async def _fill_list_cache(key: str, label: str, fetch_page, serialize) -> None:
    """Background Task: load every page of one list into _da_cache[key].
    fetch_page(start, size) returns a coroutine for one page of raw elements."""
    try:
        out, seen, capped = [], set(), True
        for p in range(_LIST_MAX_PAGES):
            batch = _safe_list(await fetch_page(p * _LIST_PAGE, _LIST_PAGE))
            if not batch:
                capped = False
                break
            for e in batch:
                guid = ((e or {}).get("elementHeader") or {}).get("guid") if isinstance(e, dict) else None
                if guid and guid in seen:
                    continue
                if guid:
                    seen.add(guid)
                out.append(e)
        items = [serialize(e) for e in out]
        by_type: dict = {}
        for it in items:
            t = it.get("typeName") or "Unknown"
            by_type[t] = by_type.get(t, 0) + 1
        _da_cache[key] = {"items": items, "byType": by_type, "capped": capped, "ts": time.monotonic(), "refreshing": False}
        _da_errors.pop(key, None)
    except Exception as exc:
        logger.exception("{} background load failed", label)
        entry = _da_cache.get(key)
        if entry:
            entry["refreshing"] = False
        else:
            # An auth refusal keeps its kind (PO-9): "Unauthorized" (401, sign in again) or "Not permitted" (403).
            _da_errors[key] = ((("Not permitted" if _auth_status(exc) == 403 else "Unauthorized")
                                if _is_auth_error(exc) else str(exc)))
    finally:
        _da_tasks.pop(key, None)


def _get_list_cached(key: str, refresh: bool, start_fill):
    """Return (entry_or_None, stale, loading, error). start_fill() returns the
    fill coroutine. Sync — see above."""
    if refresh and key not in _da_tasks:
        _da_cache.pop(key, None)
    entry = _da_cache.get(key)
    if entry is not None:
        if time.monotonic() - entry["ts"] < _DA_TTL:
            return entry, False, False, None
        if not entry["refreshing"]:
            entry["refreshing"] = True
            _da_tasks[key] = asyncio.get_event_loop().create_task(start_fill())
        return entry, True, False, None
    if key not in _da_tasks:
        err = _da_errors.pop(key, None)
        if err:
            return None, False, False, err      # report once; the next poll retries
        _da_tasks[key] = asyncio.get_event_loop().create_task(start_fill())
    return None, False, True, None


def _list_key(kind: str, url, server, user_id, user_pwd, include_templates: bool, as_of_time: Optional[str]) -> str:
    # The hashed credential presented (result_cache.request_identity), not the token's unverified `sub`
    # or a bare user id: zone security shows users different elements and a cache hit checks nothing.
    who = request_identity(user_id, user_pwd)
    if who is None:
        # Expired token: never serve (or start) a cached list for it; these fills read many pages.
        raise HTTPException(status_code=401, detail="Egeria token expired; sign in again")
    return f"{kind}|{who}|{url or ''}|{server or ''}|{include_templates}|{as_of_time or ''}{_lineage_key()}"


def _cached_list_response(key: str, label: str, refresh: bool, fetch_page, serialize,
                          root_type: Optional[str] = None) -> JSONResponse:
    """The whole list from the cache: {"loading": true} while a cold fill runs,
    otherwise the items plus stale/ageSeconds for the UI's status line."""
    entry, stale, loading, err = _get_list_cached(
        key, refresh, lambda: _fill_list_cache(key, label, fetch_page, serialize))
    if err:
        status = 401 if err == "Unauthorized" else 403 if err == "Not permitted" else 500
        raise HTTPException(status_code=status, detail=AUTH_403_DETAIL if status == 403 else err)
    if loading:
        return JSONResponse({"items": [], "loading": True, "rootType": root_type})
    return JSONResponse({"items": entry["items"], "total": len(entry["items"]), "capped": entry["capped"],
                         "byType": entry["byType"], "rootType": root_type, "stale": stale,
                         "ageSeconds": round(time.monotonic() - entry["ts"])})


async def _list_data_assets(request: Request, type_name: str, url, server, user_id, user_pwd,
                            as_of_time: Optional[str], include_templates: bool, refresh: bool) -> JSONResponse:
    try:
        mgr = await _async_asset_maker(url, server, user_id, user_pwd, token=_token_from_request(request))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    query = _data_asset_query(type_name, "*", as_of_time, include_templates)
    return _cached_list_response(
        _list_key(type_name, url, server, user_id, user_pwd, include_templates, as_of_time),
        f"data assets ({type_name})", refresh,
        lambda start, size: mgr._async_find_data_assets(**query, start_from=start, page_size=size),
        _serialize, root_type=type_name)


@router.get("/api/tech-catalog/data-stores")
async def list_data_stores(
    request: Request,
    url: Optional[str] = Query(None), server: Optional[str] = Query(None),
    user_id: Optional[str] = Query(None),
    as_of_time: Optional[str] = Query(None, description="ISO 8601; null/absent = now"),
    include_templates: bool = Query(False, description="When False, elements with the Template classification are excluded"),
    refresh: bool = Query(False, description="Drop the cached list and load it again"),
):
    user_pwd = None  # never from the URL: a password in a query string lands in access logs
    return await _list_data_assets(request, "DataStore", url, server, user_id, user_pwd, as_of_time, include_templates, refresh)


@router.get("/api/tech-catalog/data-feeds")
async def list_data_feeds(
    request: Request,
    url: Optional[str] = Query(None), server: Optional[str] = Query(None),
    user_id: Optional[str] = Query(None),
    as_of_time: Optional[str] = Query(None, description="ISO 8601; null/absent = now"),
    include_templates: bool = Query(False, description="When False, elements with the Template classification are excluded"),
    refresh: bool = Query(False, description="Drop the cached list and load it again"),
):
    user_pwd = None  # never from the URL: a password in a query string lands in access logs
    return await _list_data_assets(request, "DataFeed", url, server, user_id, user_pwd, as_of_time, include_templates, refresh)


@router.get("/api/tech-catalog/data-sets")
async def list_data_sets(
    request: Request,
    url: Optional[str] = Query(None), server: Optional[str] = Query(None),
    user_id: Optional[str] = Query(None),
    as_of_time: Optional[str] = Query(None, description="ISO 8601; null/absent = now"),
    include_templates: bool = Query(False, description="When False, elements with the Template classification are excluded"),
    refresh: bool = Query(False, description="Drop the cached list and load it again"),
):
    user_pwd = None  # never from the URL: a password in a query string lands in access logs
    return await _list_data_assets(request, "DataSet", url, server, user_id, user_pwd, as_of_time, include_templates, refresh)


@router.get("/api/tech-catalog/apis")
def list_apis(
    request: Request,
    q:          str = Query("*"),
    start_from: int = Query(0, ge=0),
    page_size:  int = Query(_LIST_PAGE, ge=1, le=500),
    url: Optional[str] = Query(None), server: Optional[str] = Query(None),
    user_id: Optional[str] = Query(None),
    as_of_time: Optional[str] = Query(None, description="ISO 8601; null/absent = now"),
    include_templates: bool = Query(False, description="When False, elements with the Template classification are excluded"),
):
    user_pwd = None  # never from the URL: a password in a query string lands in access logs
    try:
        mgr = _asset_maker(url, server, user_id, user_pwd, token=_token_from_request(request))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    try:
        raw, capped = _page_all(lambda start, size: mgr.find_assets(
            search_string=q or "*",
            metadata_element_type="DeployedAPI",
            start_from=start,
            page_size=size,
            output_format="JSON",
            sequencing_order=_SEQ_ORDER,
            sequencing_property=_SEQ_PROP,
            graph_query_depth=0,
            as_of_time=as_of_time or None,
            skip_classified_elements=[] if include_templates else ["Template"],
        ), page_size=page_size, start_from=start_from)
        items = [_serialize(e) for e in _safe_list(raw)]
        return JSONResponse({"items": items, "total": len(items), "capped": capped})
    except Exception as exc:
        logger.exception("list_apis failed")
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/api/tech-catalog/software-components")
async def list_software_components(
    request: Request,
    url: Optional[str] = Query(None), server: Optional[str] = Query(None),
    user_id: Optional[str] = Query(None),
    as_of_time: Optional[str] = Query(None, description="ISO 8601; null/absent = now"),
    include_templates: bool = Query(False, description="When False, elements with the Template classification are excluded"),
    refresh: bool = Query(False, description="Drop the cached list and load it again"),
):
    """Every DeployedSoftwareComponent, from the whole-list cache (see _DA_TTL)."""
    user_pwd = None  # never from the URL: a password in a query string lands in access logs
    try:
        mgr = await _async_asset_maker(url, server, user_id, user_pwd, token=_token_from_request(request))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    return _cached_list_response(
        _list_key("DeployedSoftwareComponent", url, server, user_id, user_pwd, include_templates, as_of_time),
        "software components", refresh,
        lambda start, size: mgr._async_find_processes(
            search_string="*",
            metadata_element_type="DeployedSoftwareComponent",
            activity_status_list=[],
            start_from=start,
            page_size=size,
            output_format="JSON",
            sequencing_order=_SEQ_ORDER,
            sequencing_property=_SEQ_PROP,
            graph_query_depth=0,
            as_of_time=as_of_time or None,
            skip_classified_elements=[] if include_templates else ["Template"],
        ),
        _serialize)


@router.get("/api/tech-catalog/actions")
def list_actions(
    request: Request,
    q:          str = Query("*", description="Text to find (literal, matched anywhere, case-insensitive)"),
    type_name:  Optional[str] = Query(None, description="Action subtype, e.g. EngineAction; default all Actions"),
    start_from: int = Query(0, ge=0),
    page_size:  int = Query(_SCROLL_PAGE, ge=1, le=500),
    url: Optional[str] = Query(None), server: Optional[str] = Query(None),
    user_id: Optional[str] = Query(None),
    as_of_time: Optional[str] = Query(None, description="ISO 8601; null/absent = now"),
    include_templates: bool = Query(False, description="When False, elements with the Template classification are excluded"),
):
    """One page of Actions, newest first. There are thousands, so the UI loads
    a page, searches/filters in Egeria, and offers "Load more" (hasMore)."""
    user_pwd = None  # never from the URL: a password in a query string lands in access logs
    try:
        mgr = _asset_maker(url, server, user_id, user_pwd, token=_token_from_request(request))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    search = _search_regex(q)
    try:
        raw, more = _scroll_page(lambda start, size: mgr.find_processes(
            search_string=search,
            starts_with=search == "*",
            ignore_case=True,
            metadata_element_type=type_name or "Action",
            activity_status_list=[],
            start_from=start,
            page_size=size,
            output_format="JSON",
            sequencing_order="CREATION_DATE_RECENT",
            sequencing_property=_SEQ_PROP,
            graph_query_depth=0,
            as_of_time=as_of_time or None,
            skip_classified_elements=[] if include_templates else ["Template"],
        ), start_from, page_size)
        items = [_serialize(e) for e in raw]
        return JSONResponse({"items": items, "startFrom": start_from, "nextStart": start_from + page_size, "hasMore": more})
    except Exception as exc:
        logger.exception("list_actions failed")
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/api/tech-catalog/governance-processes")
async def list_governance_processes(
    request: Request,
    url: Optional[str] = Query(None), server: Optional[str] = Query(None),
    user_id: Optional[str] = Query(None),
    include_templates: bool = Query(False, description="When False, elements with the Template classification are excluded"),
    refresh: bool = Query(False, description="Drop the cached list and load it again"),
):
    """Every GovernanceActionProcess definition (0462 Governance Action
    Processes), from the whole-list cache (see _DA_TTL)."""
    user_pwd = None  # never from the URL: a password in a query string lands in access logs
    try:
        mgr = await _governance_officer_async(url, server, user_id, user_pwd, token=_token_from_request(request))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    return _cached_list_response(
        _list_key("GovernanceActionProcess", url, server, user_id, user_pwd, include_templates, None),
        "governance processes", refresh,
        lambda start, size: mgr._async_find_governance_definitions(
            search_string="*",
            metadata_element_type="GovernanceActionProcess",
            output_format="JSON",
            start_from=start,
            page_size=size,
            graph_query_depth=0,
            sequencing_order=_SEQ_ORDER,
            sequencing_property=_SEQ_PROP,
            skip_classified_elements=[] if include_templates else ["Template"],
        ),
        _serialize_governance_process_list_item)


@router.get("/api/tech-catalog/governance-processes/{guid}")
def get_governance_process_detail(
    request: Request,
    guid: str,
    url: Optional[str] = Query(None), server: Optional[str] = Query(None),
    user_id: Optional[str] = Query(None),
):
    """Full step/flow/target detail for one GovernanceActionProcess, via
    GovernanceOfficer.get_governance_action_process_graph — the 0462 structural API,
    not the generic Asset graph (which has no concept of process steps)."""
    user_pwd = None  # never from the URL: a password in a query string lands in access logs
    try:
        mgr = _governance_officer(url, server, user_id, user_pwd, token=_token_from_request(request))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    try:
        raw = mgr.get_governance_action_process_graph(guid, output_format="JSON")
        if not raw or not isinstance(raw, dict) or not raw.get("governanceActionProcess"):
            raise HTTPException(status_code=404, detail=f"Governance action process {guid!r} not found")
        return JSONResponse(_serialize_governance_process_detail(raw))
    except HTTPException:
        raise
    except Exception as exc:
        if _is_auth_error(exc):
            raise auth_http_exception(exc, "Token expired or unauthorized")
        logger.exception("get_governance_process_detail failed for %s", guid)
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/api/tech-catalog/element-nav")
def get_element_nav(
    request: Request,
    guid: str = Query(...),
    url: Optional[str] = Query(None), server: Optional[str] = Query(None),
    user_id: Optional[str] = Query(None),
):
    """Return typeName and superTypeNames for a GUID so the frontend can route to the correct section."""
    user_pwd = None  # never from the URL: a password in a query string lands in access logs
    try:
        mgr = _asset_maker(url, server, user_id, user_pwd, token=_token_from_request(request))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    try:
        el = _fetch_detail(mgr, guid, None)
        if not el:
            raise HTTPException(status_code=404, detail=f"Element {guid!r} not found")
        hdr = _header(el)
        type_info = hdr.get("type") or {}
        type_name = type_info.get("typeName") or _type_name(el)
        super_types = type_info.get("superTypeNames") or []
        props = _props(el) or {}
        display_name = props.get("displayName") or props.get("name") or guid
        return JSONResponse({
            "guid": guid,
            "typeName": type_name,
            "superTypeNames": super_types,
            "displayName": display_name,
        })
    except HTTPException:
        raise
    except Exception as exc:
        if _is_auth_error(exc):
            raise auth_http_exception(exc, "Token expired or unauthorized")
        logger.exception("get_element_nav failed for %s", guid)
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/api/tech-catalog/assets/{guid}")
def get_asset_detail(
    request: Request,
    guid: str,
    # section tells us which find_* to use for non-Asset types
    section: Optional[str] = Query(None),
    as_of_time: Optional[str] = Query(None, description="ISO 8601; null/absent = now"),
    url: Optional[str] = Query(None), server: Optional[str] = Query(None),
    user_id: Optional[str] = Query(None),
):
    user_pwd = None  # never from the URL: a password in a query string lands in access logs
    try:
        mgr = _asset_maker(url, server, user_id, user_pwd, token=_token_from_request(request))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))

    try:
        el = _fetch_detail(mgr, guid, section, as_of_time)
        if not el:
            raise HTTPException(status_code=404, detail=f"Element {guid!r} not found")
        return JSONResponse(_serialize(el, include_relationships=True))
    except HTTPException:
        raise
    except Exception as exc:
        if _is_auth_error(exc):
            raise auth_http_exception(exc, f"Token expired or user not authorized for element {guid!r}")
        logger.exception("get_asset_detail failed")
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/api/tech-catalog/assets/{guid}/schema")
def get_asset_schema(
    request: Request,
    guid: str,
    url: Optional[str] = Query(None), server: Optional[str] = Query(None),
    user_id: Optional[str] = Query(None),
    as_of_time: Optional[str] = Query(None, description="ISO 8601; null/absent = now (the view's As-of slider)"),
):
    """Return the schema type + nested attribute tree for any asset with a Schema relationship.

    Uses AssetCatalog.get_asset_graph_by_guid (same call _fetch_detail() uses
    for the main asset detail view), NOT AssetMaker.get_asset_by_guid --
    confirmed live that the latter never nests attribute relationships under
    el["schemaType"]["relatedElement"] at any graph depth, which is why this
    section always came back empty. get_asset_graph_by_guid's response
    carries a separate top-level `relationships` list covering the whole
    reachable subgraph, where each entry's `startingElementGUID` says which
    element it actually attaches from -- the piece _serialize_schema() needs
    to walk it into a real tree instead of the schema data being buried
    (unlabeled) in the generic flattened "Relationships" section.
    """
    user_pwd = None  # never from the URL: a password in a query string lands in access logs
    try:
        mgr = _asset_maker(url, server, user_id, user_pwd, token=_token_from_request(request))
        ac = _asset_catalog_from_asset_maker(mgr)
        body = {"class": "ResultsRequestBody", "graphQueryDepth": 5}
        if as_of_time:
            body["asOfTime"] = as_of_time       # the whole tree, its node lookups and term badges share one time
        raw = ac.get_asset_graph_by_guid(guid, output_format="JSON", body=body)
        el = raw[0] if isinstance(raw, list) else raw
        return JSONResponse(_serialize_schema(el or {}, mgr=mgr, as_of_time=as_of_time or None,
                                              identity_user_id=user_id, identity_user_pwd=user_pwd))
    except Exception as exc:
        from pyegeria import PyegeriaNotFoundException
        if as_of_time and isinstance(exc, PyegeriaNotFoundException):
            raise HTTPException(status_code=404, detail=f"{guid!r} did not exist at {as_of_time}")
        logger.exception("get_asset_schema failed")
        raise HTTPException(status_code=500, detail=str(exc))


# ── TC-13: file Data Asset preview ────────────────────────────────────────────
# Backing files live under /deployments/* (mounted read-only into this container
# to mirror the Egeria platform's view), so an asset's pathName resolves directly.
# Only paths under these roots are previewable — realpath() defeats traversal.
_PREVIEW_ROOTS = (
    "/deployments/loading-bay",
    "/deployments/landing-area",
    "/deployments/coco-data-lake",
    "/deployments/distribution-hub",
    "/deployments/treasury-dts-history",
    "/deployments/work",
)
_PREVIEW_MAX_BYTES = 50 * 1024 * 1024  # skip files larger than 50 MB


def _resolve_preview_path(raw_path: str) -> Optional[str]:
    """Return a safe absolute path under an allowed root, or None if disallowed."""
    if not raw_path:
        return None
    p = raw_path
    if p.startswith("file://"):
        p = p[len("file://"):]
        # strip a leading host component (file://host/abs/path)
        if p and not p.startswith("/") and "/" in p:
            p = "/" + p.split("/", 1)[1]
    try:
        real = os.path.realpath(p)
    except Exception:
        return None
    for root in _PREVIEW_ROOTS:
        root_real = os.path.realpath(root)
        if real == root_real or real.startswith(root_real + os.sep):
            return real
    return None


@router.get("/api/tech-catalog/assets/{guid}/preview",
            summary="Preview a bounded page of rows from a file Data Asset (CSV/TSV/JSON)")
def get_asset_preview(
    request: Request,
    guid: str,
    start_from_row: int = Query(0,   ge=0),
    max_row_count:  int = Query(100, ge=1, le=2000),
    section: Optional[str] = Query(None),
    url: Optional[str] = Query(None), server: Optional[str] = Query(None),
    user_id: Optional[str] = Query(None),
):
    """Read a bounded page of rows from a file asset's backing store, normalised to
    {columns, rows, has_more} for the tabular preview modal. The file must be under
    an allowed /deployments root and reachable from this container ('when accessible')."""
    user_pwd = None  # never from the URL: a password in a query string lands in access logs
    try:
        mgr = _asset_maker(url, server, user_id, user_pwd, token=_token_from_request(request))
        el = _fetch_detail(mgr, guid, section)
        if not el:
            raise HTTPException(status_code=404, detail=f"Element {guid!r} not found")
        d = _serialize(el)
    except HTTPException:
        raise
    except Exception as exc:
        if _is_auth_error(exc):
            raise auth_http_exception(exc, "Token expired or not authorized")
        logger.exception("get_asset_preview: detail fetch failed")
        raise HTTPException(status_code=500, detail=str(exc))

    raw_path = d.get("pathName") or d.get("resourceName") or d.get("networkAddress") or ""
    ext = (d.get("fileExtension") or os.path.splitext(raw_path)[1].lstrip(".")).lower()
    path = _resolve_preview_path(raw_path)

    if not path:
        raise HTTPException(status_code=422,
            detail=f"This asset's file isn't previewable from here (path: {raw_path or 'unknown'}).")
    if not os.path.isfile(path):
        raise HTTPException(status_code=404, detail="The backing file isn't accessible from the server.")
    try:
        if os.path.getsize(path) > _PREVIEW_MAX_BYTES:
            raise HTTPException(status_code=413, detail="File is too large to preview.")
    except OSError:
        pass

    try:
        import pandas as pd
        if ext in ("csv", "tsv", "txt"):
            sep = "\t" if ext == "tsv" else ","
            df = pd.read_csv(path, sep=sep,
                             skiprows=range(1, start_from_row + 1) if start_from_row else None,
                             nrows=max_row_count + 1)
        elif ext in ("json", "jsonl", "ndjson"):
            df = pd.read_json(path, lines=ext in ("jsonl", "ndjson"))
            df = df.iloc[start_from_row:start_from_row + max_row_count + 1]
        else:
            raise HTTPException(status_code=415, detail=f"Preview not supported for .{ext or '?'} files.")
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("get_asset_preview: read failed for %s", path)
        raise HTTPException(status_code=500, detail=f"Could not read file: {exc}")

    has_more = len(df) > max_row_count
    df = df.iloc[:max_row_count]
    columns = [str(c) for c in df.columns]
    safe = df.astype(object).where(pd.notnull(df), None)
    rows = safe.values.tolist()
    return JSONResponse({"columns": columns, "rows": rows, "has_more": bool(has_more),
                         "start_from_row": start_from_row, "row_count": len(rows),
                         "fileName": d.get("fileName") or os.path.basename(path)})


# ── Survey Reports & Annotations routes ──────────────────────────────────────

@router.get("/api/tech-catalog/survey-reports")
def list_survey_reports(
    request: Request,
    q:          str = Query("*"),
    start_from: int = Query(0, ge=0),
    page_size:  int = Query(_LIST_PAGE, ge=1, le=500),
    url: Optional[str] = Query(None), server: Optional[str] = Query(None),
    user_id: Optional[str] = Query(None),
    as_of_time: Optional[str] = Query(None),
    include_templates: bool = Query(False, description="When False, elements with the Template classification are excluded"),
):
    """List SurveyReport elements. SurveyReports are DataAsset subtypes but use an
    empty content_status_list because they are not given ACTIVE status by Egeria."""
    user_pwd = None  # never from the URL: a password in a query string lands in access logs
    try:
        mgr = _asset_maker(url, server, user_id, user_pwd, token=_token_from_request(request))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    try:
        raw, capped = _page_all(lambda start, size: mgr.find_data_assets(
            search_string=q or "*",
            metadata_element_type="SurveyReport",
            content_status_list=[],
            start_from=start,
            page_size=size,
            output_format="JSON",
            graph_query_depth=0,
            sequencing_order=_SEQ_ORDER,
            sequencing_property=_SEQ_PROP,
            as_of_time=as_of_time or None,
        ), page_size=page_size, start_from=start_from)
        if not include_templates:
            raw = [e for e in _safe_list(raw) if not _is_template(e)]
        items = [_serialize(e) for e in _safe_list(raw)]
        return JSONResponse({"items": items, "total": len(items), "capped": capped})
    except Exception as exc:
        if _is_auth_error(exc):
            raise auth_http_exception(exc, "Token expired or unauthorized")
        logger.exception("list_survey_reports failed")
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/api/tech-catalog/survey-reports/{guid}/annotations")
def get_survey_annotations(
    request: Request,
    guid: str,
    annotation_type: Optional[str] = Query(None, description="Filter by annotation subtype name"),
    page_size: int = Query(500, ge=1, le=1000),
    as_of_time: Optional[str] = Query(None),
    url: Optional[str] = Query(None), server: Optional[str] = Query(None),
    user_id: Optional[str] = Query(None),
):
    """Return all Annotation elements for a specific SurveyReport GUID.

    Fetches annotations with graph_query_depth=1 (to get the fromSurveyReports links)
    then filters to those belonging to the requested report.
    """
    user_pwd = None  # never from the URL: a password in a query string lands in access logs
    try:
        dd = _discovery_client(url, server, user_id, user_pwd, token=_token_from_request(request))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    try:
        kwargs = {}
        if annotation_type:
            kwargs["metadata_element_type"] = annotation_type
        if as_of_time:
            kwargs["as_of_time"] = as_of_time
        raw = dd.find_annotations(
            search_string="*",
            page_size=page_size,
            output_format="JSON",
            graph_query_depth=1,
            **kwargs,
        )
        items = []
        for ann in _safe_list(raw):
            if any(r["guid"] == guid for r in _survey_reports(ann)):
                items.append(_serialize_annotation(ann))
        return JSONResponse({"items": items, "total": len(items)})
    except Exception as exc:
        if _is_auth_error(exc):
            raise auth_http_exception(exc, "Token expired or unauthorized")
        logger.exception("get_survey_annotations failed for %s", guid)
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/api/tech-catalog/annotations")
def list_annotations(
    request: Request,
    q:               str = Query("*"),
    annotation_type: Optional[str] = Query(None, description="Filter by annotation subtype name"),
    start_from:      int = Query(0, ge=0),
    page_size:       int = Query(_SCROLL_PAGE, ge=1, le=500),
    as_of_time:      Optional[str] = Query(None),
    url: Optional[str] = Query(None), server: Optional[str] = Query(None),
    user_id: Optional[str] = Query(None),
):
    """List or search Annotation elements across all survey reports.

    graph_query_depth=0: the wildcard/broad-search case (search_string="*",
    which is the default the Catalog's Annotations tab loads on open) was
    timing out at 90s — depth=1 makes the view server walk the relationship
    graph for every matching Annotation just to attach fromSurveyReports, and
    against this repo's corpus that fan-out (hundreds of extra per-annotation
    graph queries) reliably blew past the client timeout. Depth=0 skips that
    walk, so list rows have no surveyReportGuid/surveyReportDisplayName —
    the frontend fetches those per-item, lazily, via
    GET /api/tech-catalog/annotations/{guid} when a row is selected.
    """
    user_pwd = None  # never from the URL: a password in a query string lands in access logs
    try:
        dd = _discovery_client(url, server, user_id, user_pwd, token=_token_from_request(request))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    try:
        kwargs = {}
        if annotation_type:
            kwargs["metadata_element_type"] = annotation_type
        if as_of_time:
            kwargs["as_of_time"] = as_of_time
        search = _search_regex(q)
        raw, more = _scroll_page(lambda start, size: dd.find_annotations(
            search_string=search,
            starts_with=search == "*",
            ignore_case=True,
            start_from=start,
            page_size=size,
            output_format="JSON",
            graph_query_depth=0,
            **kwargs,
        ), start_from, page_size)
        items = [_serialize_annotation(ann) for ann in _safe_list(raw)]
        return JSONResponse({"items": items, "startFrom": start_from, "nextStart": start_from + page_size, "hasMore": more})
    except Exception as exc:
        if _is_auth_error(exc):
            raise auth_http_exception(exc, "Token expired or unauthorized")
        logger.exception("list_annotations failed")
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/api/tech-catalog/annotations/{guid}", summary="Get one Annotation with its SurveyReport link")
def get_annotation_detail(
    request: Request,
    guid: str,
    url: Optional[str] = Query(None), server: Optional[str] = Query(None),
    user_id: Optional[str] = Query(None),
):
    """Fetch a single Annotation at graph_query_depth=1, to attach
    surveyReportGuid/surveyReportDisplayName on demand — the deeper half of
    the depth=0/select-to-enrich split described on list_annotations above.
    Called when a row in the Annotations tab is selected, not for the list."""
    user_pwd = None  # never from the URL: a password in a query string lands in access logs
    try:
        dd = _discovery_client(url, server, user_id, user_pwd, token=_token_from_request(request))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    try:
        raw = dd.get_annotation_by_guid(guid, graph_query_depth=1, output_format="JSON")
        ann = raw[0] if isinstance(raw, list) else raw
        if not isinstance(ann, dict):
            raise HTTPException(status_code=404, detail="Annotation not found")
        return JSONResponse(_serialize_annotation(ann))
    except HTTPException:
        raise
    except Exception as exc:
        if _is_auth_error(exc):
            raise auth_http_exception(exc, "Token expired or unauthorized")
        logger.exception("get_annotation_detail failed for %s", guid)
        raise HTTPException(status_code=500, detail=str(exc))


# ── Technology Types routes ───────────────────────────────────────────────────
# IMPORTANT: register hierarchy and elements routes BEFORE the parametric
# {qualified_name} route to avoid "hierarchy" or "{qn}/elements" being captured
# as a qualifiedName value.

@router.get("/api/tech-catalog/tech-types/hierarchy")
def get_tech_type_hierarchy(
    request: Request,
    root: str = Query("Root Technology Type"),
    url: Optional[str] = Query(None), server: Optional[str] = Query(None),
    user_id: Optional[str] = Query(None),
):
    """Return the technology type hierarchy tree starting from root."""
    user_pwd = None  # never from the URL: a password in a query string lands in access logs
    try:
        ac = _automated_curation(url, server, user_id, user_pwd, token=_token_from_request(request))
        raw = ac.get_tech_type_hierarchy(filter_string=root or "Root Technology Type",
                                         output_format="JSON")
        return JSONResponse({"hierarchy": raw})
    except Exception as exc:
        logger.exception("get_tech_type_hierarchy failed")
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/api/tech-catalog/tech-types")
def list_tech_types(
    request: Request,
    q: str = Query("*"),
    start_from: int = Query(0, ge=0),
    page_size:  int = Query(_LIST_PAGE, ge=1, le=500),
    url: Optional[str] = Query(None), server: Optional[str] = Query(None),
    user_id: Optional[str] = Query(None),
    include_templates: bool = Query(False, description="When False, elements with the Template classification are excluded"),
):
    """List or search technology types."""
    user_pwd = None  # never from the URL: a password in a query string lands in access logs
    try:
        ac = _automated_curation(url, server, user_id, user_pwd, token=_token_from_request(request))
        raw, capped = _page_all(lambda start, size: ac.find_technology_types(
            search_string=q or "*",
            graph_query_depth=0,  # PY-6/PY-14 perf lesson — _serialize_tech_type only reads flat fields
            start_from=start,
            page_size=size,
            output_format="JSON",
        ), page_size=page_size, start_from=start_from)
        # Deduplicate by qualifiedName (some content packs register the same type twice).
        # Keep the entry with more catalogTemplates when there's a conflict.
        if not include_templates:
            raw = [e for e in _safe_list(raw) if not _is_template(e)]
        seen: dict = {}
        for e in _safe_list(raw):
            item = _serialize_tech_type(e)
            qn = item.get("qualifiedName", "")
            if qn not in seen or item.get("templateCount", 0) > seen[qn].get("templateCount", 0):
                seen[qn] = item
        items = sorted(seen.values(), key=lambda x: x.get("displayName", "").lower())
        return JSONResponse({"items": items, "total": len(items), "capped": capped})
    except Exception as exc:
        logger.exception("list_tech_types failed")
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/api/tech-catalog/tech-types/{qualified_name:path}/elements")
def get_tech_type_elements(
    request: Request,
    qualified_name: str,
    display_name: str = Query(""),
    start_from: int = Query(0, ge=0),
    page_size:  int = Query(100, ge=1, le=500),
    url: Optional[str] = Query(None), server: Optional[str] = Query(None),
    user_id: Optional[str] = Query(None),
):
    """Return catalog instances of the given technology type.

    get_technology_type_elements requires the displayName (exact match, no wildcards).
    Pass it via the ?display_name= query param, populated from the already-loaded detail.
    Falls back to qualifiedName if display_name is absent.
    """
    user_pwd = None  # never from the URL: a password in a query string lands in access logs
    try:
        ac = _automated_curation(url, server, user_id, user_pwd, token=_token_from_request(request))
        filter_str = display_name or (qualified_name.split(":")[-1] if ":" in qualified_name else qualified_name)
        raw = ac.get_technology_type_elements(
            filter_string=filter_str,
            start_from=start_from,
            page_size=page_size,
            get_templates=True,
            output_format="JSON",
        )
        items = [_serialize(e) for e in _safe_list(raw)]
        return JSONResponse({"items": items, "total": len(items)})
    except Exception as exc:
        exc_str = str(exc)
        # Egeria returns 400/404 when no elements match — treat as empty list
        if any(code in exc_str for code in ("400", "404", "CLIENT_ERROR_400", "CLIENT_ERROR_404", "No elements")):
            return JSONResponse({"items": [], "total": 0})
        logger.exception("get_tech_type_elements failed")
        raise HTTPException(status_code=500, detail=exc_str)


@router.get("/api/tech-catalog/tech-types/{qualified_name:path}")
def get_tech_type_detail(
    request: Request,
    qualified_name: str,
    deployed_implementation_type: Optional[str] = Query(None),
    display_name: Optional[str] = Query(None),
    url: Optional[str] = Query(None), server: Optional[str] = Query(None),
    user_id: Optional[str] = Query(None),
):
    """Return full detail for a technology type.

    get_tech_type_detail matches by deployedImplementationType (the preferred lookup
    field).  Falls back to display_name or qualified_name if not supplied.
    """
    user_pwd = None  # never from the URL: a password in a query string lands in access logs
    filter_str = deployed_implementation_type or display_name or qualified_name
    try:
        ac = _automated_curation(url, server, user_id, user_pwd, token=_token_from_request(request))
        raw = ac.get_tech_type_detail(filter_string=filter_str, output_format="JSON")
        el = raw[0] if isinstance(raw, list) else raw
        if not isinstance(el, dict):
            raise HTTPException(status_code=404, detail=f"Technology type {filter_str!r} not found")
        return JSONResponse(_serialize_tech_type_detail(el))
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("get_tech_type_detail failed")
        raise HTTPException(status_code=500, detail=str(exc))


# ── Survey Types aggregation ──────────────────────────────────────────────────

_SURVEY_TYPES_CACHE: dict = {}   # key → {"ts": float, "data": list}
_SURVEY_TYPES_TTL = 300          # 5 minutes


def _process_survey_entry(by_guid: dict, entry: dict, tech_display: str, tech_qn: str, source: str):
    if not isinstance(entry, dict):
        return
    resource_use = entry.get("resourceUse") or ""
    if "survey" not in resource_use.lower():
        return
    rel_el    = (entry.get("relatedElement") or {})
    rel_props = rel_el.get("properties") or {}
    rel_hdr   = rel_el.get("elementHeader") or {}
    guid = rel_hdr.get("guid") or rel_el.get("guid") or ""
    if not guid:
        return
    spec = entry.get("specification") or {}
    survey_spec = _extract_survey_spec(spec)
    if guid not in by_guid:
        by_guid[guid] = {
            "guid":          guid,
            "displayName":   rel_props.get("displayName") or entry.get("displayName") or "",
            "qualifiedName": rel_props.get("qualifiedName") or "",
            "description":   entry.get("description") or rel_props.get("description") or "",
            "typeName":      (rel_hdr.get("type") or {}).get("typeName") or "",
            "resourceUse":   resource_use,
            "usedByTechTypes": [],
            **survey_spec,
        }
    ref = {"displayName": tech_display, "qualifiedName": tech_qn}
    if ref not in by_guid[guid]["usedByTechTypes"]:
        by_guid[guid]["usedByTechTypes"].append(ref)


async def _build_survey_types(ac) -> list:
    """Aggregate survey types across all TechnologyTypes (slow: one detail call each)."""
    raw_list = await ac._async_find_technology_types(
        search_string="*",
        graph_query_depth=0,  # PY-6/PY-14 perf lesson — _serialize_tech_type only reads flat fields
        page_size=500,
        output_format="JSON",
    )
    tech_bases = [_serialize_tech_type(tr) for tr in _safe_list(raw_list)]

    # One get_tech_type_detail per tech type is an N+1 fan-out -- serial, this took
    # ~56s cold against a few hundred tech types (masked the rest of the time by
    # _SURVEY_TYPES_TTL, but every cache-cold hit paid it). Fetch concurrently
    # (bounded), same pattern as audit_handler.py's user-account fan-out.
    sem = asyncio.Semaphore(16)

    async def _fetch_detail(tb: dict):
        filter_string = tb.get("deployedImplementationType") or tb.get("displayName") or tb.get("qualifiedName") or ""
        async with sem:
            try:
                detail_raw = await ac._async_get_tech_type_detail(
                    filter_string=filter_string,
                    output_format="JSON",
                )
                el = detail_raw[0] if isinstance(detail_raw, list) else detail_raw
                return el if isinstance(el, dict) else None
            except Exception:
                logger.warning("list_survey_types: could not fetch detail for %s", tb.get("qualifiedName"))
                return None

    details = await asyncio.gather(*[_fetch_detail(tb) for tb in tech_bases])

    # guid → survey type entry (aggregated across TechTypes)
    by_guid: dict = {}

    for tech_base, el in zip(tech_bases, details):
        if not el:
            continue
        tech_display = tech_base.get("displayName") or tech_base.get("qualifiedName") or ""
        tech_qn = tech_base.get("qualifiedName") or ""
        for gp in _safe_list(el.get("governanceActionProcesses")):
            _process_survey_entry(by_guid, gp, tech_display, tech_qn, "governanceActionProcesses")
        for r in _safe_list(el.get("resourceList")):
            _process_survey_entry(by_guid, r, tech_display, tech_qn, "resourceList")

    items = sorted(by_guid.values(), key=lambda x: x.get("displayName", "").lower())
    return items


_SURVEY_TYPES_TASKS: dict = {}   # key → in-flight asyncio.Task


async def _fetch_and_cache_survey_types(cache_key: str, ac):
    try:
        items = await _build_survey_types(ac)
        _SURVEY_TYPES_CACHE[cache_key] = {"ts": time.time(), "data": items}
    except Exception:
        logger.exception("list_survey_types: background build failed")
    finally:
        _SURVEY_TYPES_TASKS.pop(cache_key, None)


@router.get("/api/tech-catalog/survey-types")
async def list_survey_types(
    request: Request,
    url: Optional[str] = Query(None), server: Optional[str] = Query(None),
    user_id: Optional[str] = Query(None),
):
    """Return survey type definitions extracted from all TechnologyTypes.

    Each entry represents a GovernanceActionType or GovernanceActionProcess with
    resourceUse == 'Survey Resource', with the full survey specification and the
    list of TechnologyTypes that reference it.

    Non-blocking: building the list takes minutes when the metadata store is busy,
    so a cold/stale cache spawns one background Task per cache key and the request
    returns at once. Cold -> {"items": [], "loading": true}; stale -> the old items
    plus "stale": true and "loading": true. The UI polls until loading is false.

    Built as the Portal's service user on the configured platform, for every caller alike: survey types
    come from TechnologyType reference data, the same for everyone, so one shared entry (key `svc:<user>`)
    is correct by construction -- unlike a key on the caller's bare user_id, which every token user shared
    while the entry held whichever caller's view filled it first. The caller's url/server/user_id/user_pwd
    are deliberately ignored: the service password is never sent to a platform the request names.
    """
    # Reference data, shared by construction: built with an explicit service-credential client (below,
    # never the request token) and keyed on that service identity plus the platform/server it reads.
    user_pwd = None  # never from the URL: a password in a query string lands in access logs
    svc_url, svc_server, _, _ = _creds(None, None, None, None)
    svc_identity = credential_identity(None, None, None, os.environ.get("EGERIA_USER", "erinoverview"))  # "svc:<user>"
    cache_key = f"{svc_identity}|{svc_url}|{svc_server}{_lineage_key()}"
    cached = _SURVEY_TYPES_CACHE.get(cache_key)
    fresh = bool(cached) and (time.time() - cached["ts"]) < _SURVEY_TYPES_TTL
    if fresh:
        return JSONResponse({"items": cached["data"]})

    if cache_key not in _SURVEY_TYPES_TASKS:
        # No await between this check and the registration below, so only one
        # Task per key can ever be created.
        try:
            ac = await _automated_curation_async(None, None, None, None, token=None)   # env service user
        except Exception as exc:
            logger.exception("list_survey_types: client creation failed")
            raise HTTPException(status_code=500, detail=str(exc))
        if cache_key not in _SURVEY_TYPES_TASKS:
            _SURVEY_TYPES_TASKS[cache_key] = asyncio.create_task(
                _fetch_and_cache_survey_types(cache_key, ac))

    if cached:
        return JSONResponse({"items": cached["data"], "stale": True, "loading": True})
    return JSONResponse({"items": [], "loading": True})


def _get_software_capability(mgr, guid: str, as_of_time: Optional[str] = None):
    """Direct by-guid fetch of a SoftwareCapability (depth 5, full mermaid), or None."""
    body = {"class": "GetRequestBody", "graphQueryDepth": 5, "maxMermaidNodeCount": 250}
    if as_of_time:
        body["asOfTime"] = as_of_time
    try:
        raw = mgr.get_software_capability_by_guid(guid, output_format="JSON", body=body)
    except Exception as exc:
        if _is_auth_error(exc):
            raise
        return None
    el = raw[0] if isinstance(raw, list) and raw else raw
    return el if isinstance(el, dict) else None


def _fetch_detail(mgr, guid: str, section: Optional[str], as_of_time: Optional[str] = None):
    """
    Fetch a single element with full property/relationship/mermaid detail.
    Endpoints use ConnectionMaker.get_endpoint_by_guid (not an Asset subtype).
    All Asset subtypes use AssetCatalog.get_asset_graph_by_guid for richer mermaid graphs,
    with fallback to get_asset_by_guid for types the graph endpoint can't serve.

    as_of_time (ISO 8601) selects a point-in-time version (LE-3); injected as
    ``asOfTime`` in the request body. If the element did not yet exist at that
    time, Egeria reports "not found" and the caller surfaces a clean 404.
    """
    # Endpoints are Referenceable subtypes, not Assets — use ConnectionMaker directly.
    if section == "endpoints":
        try:
            cm = _connection_maker_from_asset_maker(mgr)
            # An explicit body when as_of_time is set (pyegeria ignores graph kwargs once a body is given).
            raw = cm.get_endpoint_by_guid(guid=guid, output_format="JSON", graph_query_depth=5,
                                          **({"body": {"class": "GetRequestBody", "graphQueryDepth": 5,
                                                       "asOfTime": as_of_time}} if as_of_time else {}))
            el = raw[0] if isinstance(raw, list) else raw
            if el:
                return el
        except Exception as exc:
            if _is_auth_error(exc):
                raise
            logger.exception("get_endpoint_by_guid failed for %s", guid)
        return None

    # All Asset types: use get_asset_graph_by_guid with graphQueryDepth=5.
    try:
        ac = _asset_catalog_from_asset_maker(mgr)
        graph_body = {"class": "ResultsRequestBody", "graphQueryDepth": 5}
        if as_of_time:
            graph_body["asOfTime"] = as_of_time
        raw = ac.get_asset_graph_by_guid(guid, output_format="JSON", body=graph_body)
        el = raw[0] if isinstance(raw, list) else raw
        if el and isinstance(el, dict):
            return el
    except Exception as exc:
        if _is_auth_error(exc):
            raise
        logger.debug("get_asset_graph_by_guid failed for %s, trying fallbacks: %s", guid, exc)

    # SoftwareCapability is not an Asset, so the asset-graph call above 400s for it.
    # Fetch it directly. (This used to list every capability at depth 5 and filter
    # by guid: ~11 s for 85 capabilities vs ~0.07 s here, same element shape.)
    if section in (None, "software-capabilities"):
        el = _get_software_capability(mgr, guid, as_of_time)
        if el:
            return el

    # Fallback: get_asset_by_guid
    try:
        raw = mgr.get_asset_by_guid(
            guid=guid,
            output_format="JSON",
            body={"class": "GetRequestBody", "graphQueryDepth": 5, "relationshipsPageSize": 50,
                  **({"asOfTime": as_of_time} if as_of_time else {})},
        )
        el = raw[0] if isinstance(raw, list) else raw
        if el:
            return el
    except Exception as exc:
        if _is_auth_error(exc):
            raise

    # Last resort for other sections: the direct SoftwareCapability getter.
    if section not in (None, "software-capabilities"):
        el = _get_software_capability(mgr, guid, as_of_time)
        if el:
            return el

    # Final fallback: ClassificationExplorer.get_element_by_guid works for any
    # metadata element type, including non-Assets (Referenceable subtypes, etc.)
    try:
        ce = _classification_explorer_from_asset_maker(mgr)
        # When `body` is an explicit dict, pyegeria's _async_get_guid_request validates
        # it AS-IS and ignores the graph_query_depth/max_mermaid_node_count kwargs below
        # entirely -- graphQueryDepth/maxMermaidNodeCount must live in the body dict
        # itself. Default max_mermaid_node_count=5 otherwise truncates any mermaid
        # diagram on this node -- see egeria-python PYEGERIA_ISSUES.md ISSUE-23.
        body = {"class": "GetRequestBody", "graphQueryDepth": 3, "maxMermaidNodeCount": 250}
        if as_of_time:
            body["asOfTime"] = as_of_time
        raw = ce.get_element_by_guid(guid=guid, output_format="JSON", body=body)
        el = raw[0] if isinstance(raw, list) and raw else (raw if isinstance(raw, dict) else None)
        if el and isinstance(el, dict):
            return el
    except Exception as exc:
        if _is_auth_error(exc):
            raise
        logger.debug("ClassificationExplorer.get_element_by_guid failed for %s: %s", guid, exc)

    return None


def _connection_maker_from_asset_maker(mgr):
    """Create a ConnectionMaker sharing credentials from an existing AssetMaker.

    NOTE: ConnectionMaker.__init__ calls check_connection() immediately, so we
    must call create_egeria_bearer_token() (not set the token directly) to avoid
    a 401 on that handshake.
    """
    from pyegeria import ConnectionMaker
    cm = ConnectionMaker(
        server_name=mgr.server_name,
        platform_url=mgr.platform_url,
        user_id=mgr.user_id,
        user_pwd=mgr.user_pwd,
    )
    check_client_platform(cm)
    cm.create_egeria_bearer_token()
    return cm


def _asset_catalog_from_asset_maker(mgr):
    """Create an AssetCatalog sharing credentials/token from an existing AssetMaker."""
    from pyegeria import AssetCatalog
    ac = AssetCatalog(
        view_server=mgr.server_name,
        platform_url=mgr.platform_url,
        user_id=mgr.user_id,
        user_pwd=mgr.user_pwd,
    )
    auth = (getattr(mgr, "headers", None) or {}).get("Authorization", "")
    token = auth[len("Bearer "):] if auth.startswith("Bearer ") else None
    _apply_token(ac, token)
    return ac


def _metadata_expert_from_asset_maker(mgr):
    """Create a MetadataExpert sharing credentials/token from an existing AssetMaker.

    Used by _serialize_schema()'s supplementary per-guid lookups: some schema
    tree nodes (RelationalDBSchemaType, some columns) only ever appear as a
    bare `startingElementGUID` in AssetCatalog.get_asset_graph_by_guid's
    response, never as a fully-described `relatedElement` anywhere in it —
    confirmed live, not a bug in our own parsing, a real gap in that response
    shape. get_metadata_element_by_guid(graph_query_depth=0) is cheap and
    works for any element type.
    """
    from pyegeria import MetadataExpert
    me = MetadataExpert(
        view_server=mgr.server_name,
        platform_url=mgr.platform_url,
        user_id=mgr.user_id,
        user_pwd=mgr.user_pwd,
    )
    auth = (getattr(mgr, "headers", None) or {}).get("Authorization", "")
    token = auth[len("Bearer "):] if auth.startswith("Bearer ") else None
    _apply_token(me, token)
    return me


def _classification_explorer_from_asset_maker(mgr):
    """Create a ClassificationExplorer sharing credentials/token from an existing AssetMaker.

    ClassificationExplorer.get_element_by_guid works for ANY metadata element type,
    not just Assets — used as the final fallback in _fetch_detail.
    """
    from pyegeria import ClassificationExplorer
    ce = ClassificationExplorer(
        view_server=mgr.server_name,
        platform_url=mgr.platform_url,
        user_id=mgr.user_id,
        user_pwd=mgr.user_pwd,
    )
    auth = (getattr(mgr, "headers", None) or {}).get("Authorization", "")
    token = auth[len("Bearer "):] if auth.startswith("Bearer ") else None
    _apply_token(ce, token)
    return ce


def _find_by_guid(raw, guid: str):
    """Filter a list result from find_* to return the single element matching guid."""
    for el in _safe_list(raw):
        if _header(el).get("guid") == guid:
            return el
    return None
