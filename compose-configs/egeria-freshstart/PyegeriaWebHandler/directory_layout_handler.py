"""
SPDX-License-Identifier: Apache-2.0
Copyright Contributors to the ODPi Egeria project.

The Catalog > Data Assets > Directory Layouts (Egeria 6.4 DirectorySchemaType, PathSegmentAttribute,
LayoutStandardRule, DirectoryStructureAnnotation, PathViolationAnnotation).

Endpoints:
  GET /api/tech-catalog/directory-layouts          -> the layouts, shared and private, with their rule and folder count
  GET /api/tech-catalog/directory-layouts/{guid}   -> expected structure, rule and its details, folders following it
                                                      with their totals, mermaid graph
  GET /api/tech-catalog/resource-explorer-layout-checks -> the folders with a layout check by Resource Explorer, for the
                                                      Folders tab (Egeria can't survey them, so a rule may not list them)
  GET /api/tech-catalog/folders/{guid}/layout      -> the folder card: each layout the folder has, with its latest
                                                      findings and history

A folder's layouts (Egeria's LayoutStandardReader): one for each LayoutStandardRule governing it, by qualifiedName, with
the layout that rule is ImplementedBy, or the folder's own (Schema) when it has none; and the folder's own layout first,
with no rule, when no rule uses it. Egeria's folder survey checks all of them (since odpi/egeria#9507; before, only one).
It also checks the folders inside, following FolderHierarchy, so a folder's result may come from a survey of a folder
above it.

Every answer carries `state`: read | needs-6.4 | not-known | not-read, and `words` when it is not "read", so
an answer that could not be had is never shown as an empty list. When Egeria could not say whether the platform has
layouts or layout specifications, the answer is "couldn't tell", with why, and never "no layout": the whole answer
(`not-known`), or `couldntTell` beside what was read. A sign-in that has expired is HTTP 401, so the page can renew it and
ask again.

Findings and annotation reuse (odpi/egeria#9499): an unchanged finding is one annotation linked to many survey
reports, and duplicates are merged and deleted. So findings are dated and ordered by their SurveyReports
(ReportedAnnotation), never by an annotation's createTime, and no annotation GUID is sent to the browser.

The layout reads are pyegeria's (schema_maker, data_discovery, core.directory_layout). A pyegeria without
them answers "not-read" in words.

Rule details (slice 1b): a LayoutStandardRule's own property is only its enforcementMode. What else is shown comes
from Egeria's general reads, never guessed: the governance fields it inherits (as written), its additionalProperties,
the GovernancePolicy that links to it with GovernanceMechanism, and the Ownership and ZoneMembership classifications.
Nothing in Egeria records which engine checks a rule, so that is said; "when it last ran" is the latest check of a
folder following the layout, labelled so. Each detail is `recorded`, `not-recorded` or `not-read`, never blank or 0.

Folder layout specifications (Egeria's 0583 model): a LayoutStandardRule bound to a DataFolderLayoutSpecification
(DataFolderLayoutDefinition) is the layout Egeria's folder survey checks, and its survey results name
`layoutSpecification`, carry each broken rule's `ruleId`, and use eight violation types. A folder's layout under such a
rule is the specification ("model": "specification"); a DirectorySchemaType is then only what was found, or a layout of
the older model ("model": "template"). The specifications are listed and shown on their own routes, with their versions
side by side:
  GET /api/tech-catalog/layouts                       -> every layout once: those that come with pyegeria and those published in
                                                        Egeria, whether each checks folders, and its published versions
  GET /api/tech-catalog/layout-specifications         -> every specification, grouped by layout, each version a column
  GET /api/tech-catalog/layout-specifications/{guid}  -> one version: the tree, a mermaid graph, its version, the
                                                         layout-standard rules bound to it and their folders
  GET /api/tech-catalog/layout-specifications/{guid}/use -> one version's use, as /directory-layouts/{guid}/use gives a
                                                         layout's: the folders its rules govern, for the Folders tab
Resource Explorer's own layout checks: for a folder Egeria's survey can't reach, Resource Explorer publishes its check as a
DirectoryStructureAnnotation of its own annotationType (RE_CHECK). It is never one of Egeria's results: the folder card
gives it apart, as `resourceExplorerChecks`, and it is dated by its measurementTime, never by a report (all of Resource
Explorer's reports on a folder share the one annotation). A result without a `violations` list was published without its
paths: that is never "no problems".
A conformance result says "conforms" only when a layout was checked and nothing was found; a folder with no layout
is "no-layout", never a score.

Auth: token only (X-Egeria-Token header). No user_id/user_pwd query params; service credentials come from
env vars, and only when no token is sent.
"""
from __future__ import annotations

import asyncio
import functools
import hashlib
import json
import os
import re
import time
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Query, Request, Response
from loguru import logger

import egeria_6_4_support as e64
from egeria_auth import async_apply_token, lineage_key, service_password
from egeria_error_mapping import EGERIA_ERROR_RESPONSES, raise_egeria_http_error

router = APIRouter(tags=["tech-catalog"])

_PAGE_SIZE = 100
_MAX_PAGES = 10
_MAX_FOLDERS_WITH_FINDINGS = 50
_CONCURRENCY = 5
# How a layout is used (rules, folders) is the slow part of a request: several dependent reads per layout. It is kept
# for a short while per viewer, so the list, a layout's own page and a refresh a moment later do not read it all again.
# The viewer is part of the key because what Egeria returns depends on who is asking (zone security), and so is
# lineage_key(): with the Promise/Memento toggle on, Egeria also returns the elements it hides by default.
_USE_TTL_SECONDS = 60.0
_use_cache: dict = {}
_parent_cache: dict = {}   # the same memory for which folder each folder is inside (FolderHierarchy)

CONFORMANCE = "Directory Layout Conformance"
PROPOSED = "Proposed Directory Layout"
RE_CHECK = "Resource Explorer Layout Check"   # Resource Explorer's own check, of a folder Egeria can't survey
RE_PRIVATE_LAYOUT = "a private layout"
RE_WHOLE_FOLDER = "the whole folder"          # the one measurementScope that lets its result say "conforms"
SPECIFICATION = "DataFolderLayoutSpecification"
SPECIFICATION_QN_PREFIX = SPECIFICATION + "::"
DEFINITION = "DataFolderLayoutDefinition"   # LayoutStandardRule (end 1) -> DataFolderLayoutSpecification (end 2)
#: The eight kinds of violation a specification survey reports (Egeria's PathViolationType), in pyegeria's order.
VIOLATION_TYPES = ("MISSING_REQUIRED", "UNEXPECTED_FILE", "UNEXPECTED_DIRECTORY", "TOO_MANY", "MISNAMED",
                   "MISSING_CONTENT_FIELD", "INVALID_CONTENT_VALUE", "UNREADABLE_CONTENT")
NO_SPEC_PYEGERIA_WORDS = ("This Portal's pyegeria cannot read folder layout specifications (it needs 6.3.15 or "
                          "later), so none were read. This says nothing about what the platform holds.")
NO_LIST_PYEGERIA_WORDS = ("This Portal's pyegeria can't list the layouts that come with it (it needs 6.3.19 or later), so only "
                          "published layouts are shown.")
NO_SPEC_MODEL_WORDS = ("This platform has no folder layout specifications (Egeria's 0583 model): its layouts are the "
                       "older directory layouts listed below.")

SIGN_IN_WORDS = "Couldn't tell whether folders follow a layout: your sign-in has expired. Sign in again."
#: Why Egeria's types could not be looked up (pyegeria's TypesAnswer.why); an expired sign-in is SIGN_IN_WORDS.
_WHY_WORDS = {"permission": "you don't have permission to look up Egeria's types.",
              "failed": "Egeria couldn't be asked which types it has. Try again in a minute."}
NO_PYEGERIA_WORDS = ("This Portal's pyegeria has no directory layout reads (it needs a newer release), so "
                     "nothing was read. This says nothing about what the platform holds.")


# ── pyegeria (guarded: the layout reads may be newer than the installed release) ─────────────────────────

def could_not_tell(why: str) -> str:
    return f"Couldn't tell whether folders follow a layout: {_WHY_WORDS.get(why) or _WHY_WORDS['failed']}"


def _pyegeria() -> Optional[dict]:
    """The pyegeria pieces the layout reads need, or None when this pyegeria doesn't have them."""
    try:
        from pyegeria import ClassificationExplorer
        from pyegeria.core import directory_layout as dl
        from pyegeria.core.egeria_layout_gate import async_layout_types_status
        from pyegeria.omvs.data_discovery import DataDiscovery
        from pyegeria.omvs.schema_maker import SchemaMaker
    except ImportError:
        return None
    if not hasattr(SchemaMaker, "_async_get_folder_layout") or not hasattr(DataDiscovery, "_async_get_path_violations"):
        return None
    return {"ClassificationExplorer": ClassificationExplorer, "SchemaMaker": SchemaMaker,
            "DataDiscovery": DataDiscovery, "dl": dl, "types_status": async_layout_types_status,
            **_specification_parts(), **_reasons()}


def _reasons() -> dict:
    """pyegeria's type lookups that also say why an answer is unknown, or {} when this pyegeria has none."""
    from pyegeria.core import egeria_layout_gate as gate
    names = {"types_answer": "async_layout_types_answer", "spec_answer": "async_specification_types_answer"}
    return {key: getattr(gate, name) for key, name in names.items() if hasattr(gate, name)}


async def _has_types(parts: dict, which: str, client) -> tuple:
    """(True | False | None, why): whether the platform has the `types` or `spec` types. `why` is "" unless the answer
    is None. An expired sign-in is raised as HTTP 401."""
    if f"{which}_answer" in parts:
        answer, why = await parts[f"{which}_answer"](client)
    else:
        answer = await parts[f"{which}_status"](client)
        why = "" if answer is not None else "failed"
    if why == "sign-in":
        raise HTTPException(status_code=401, detail=SIGN_IN_WORDS)
    return answer, why


def _specification_parts() -> dict:
    """pyegeria's folder layout specification reads (6.3.15 and later), or {} when this pyegeria has none: the
    specification routes then answer "not-read" in words, and folders are read the older way only."""
    try:
        from pyegeria.core.directory_layout import async_read_specification
        from pyegeria.core.egeria_layout_gate import async_specification_types_status
        from pyegeria.layout import survey_results
    except ImportError:
        return {}
    return {"spec_status": async_specification_types_status, "read_spec": async_read_specification,
            "survey": survey_results}


async def _client_async(cls, url: Optional[str], server: Optional[str]):
    client = cls(
        view_server=server or os.environ.get("EGERIA_VIEW_SERVER", "qs-view-server"),
        platform_url=url or os.environ.get("EGERIA_PLATFORM_URL", "https://egeria-main:9443"),
        user_id=os.environ.get("EGERIA_USER", "erinoverview"),
        user_pwd=service_password(),
    )
    await async_apply_token(client)
    return client


class _Reader:
    """The three clients one request needs, and the relationship reads."""

    def __init__(self, parts: dict, explorer, schema, discovery):
        self.dl = parts["dl"]
        self.parts = parts
        self.has_specifications: Optional[bool] = False   # set by _open from the platform's types; None: not known
        self.couldnt_tell = ""   # why "no layout" can't be said of a folder, in words; "" when it can
        self.explorer, self.schema, self.discovery = explorer, schema, discovery
        self.limit = asyncio.Semaphore(_CONCURRENCY)
        # Where a request's time goes (Server-Timing): calls made, and the time they took summed, so with
        # _CONCURRENCY reads in flight the sum can exceed the request's own duration.
        self.stats = {"related": [0, 0.0], "element": [0, 0.0], "find": [0, 0.0], "other": [0, 0.0]}
        self.marks: dict = {}  # where `open` went: clients (incl. token), version check, type check

    async def _timed(self, kind: str, call):
        async with self.limit:
            t0 = time.perf_counter()
            try:
                return await call()
            finally:
                st = self.stats[kind]
                st[0] += 1
                st[1] += time.perf_counter() - t0

    async def find(self, call):
        """A paged find or conformance read, counted as its own kind so it is not left out of the totals."""
        return await self._timed("find", call)

    async def related(self, guid: str, relationship: str, end: int = 0) -> list:
        return await self._timed("related", lambda: self.dl.async_related(self.explorer, guid, relationship, start_at_end=end))

    async def element(self, guid: str) -> Optional[dict]:
        return await self._timed("element", lambda: self.dl.async_retrieve(
            self.explorer, "classification-explorer/elements/{elementGUID}", elementGUID=guid))


def server_timing(response: Response, route: str, started: float, opened: float, reader: Optional["_Reader"],
                  marks: Optional[dict] = None) -> None:
    """Server-Timing: the request's total and `open` (clients, token, version and type checks), then each kind of
    Egeria read as `<kind>;dur=<summed ms>;desc="<n> calls"`. Also logged, so a run can be read without a browser."""
    now = time.perf_counter()
    parts = [f"open;dur={(opened - started) * 1000:.0f}", f"total;dur={(now - started) * 1000:.0f}"]
    for name, secs in (marks if marks is not None else (reader.marks if reader is not None else {})).items():
        parts.append(f"open-{name};dur={secs * 1000:.0f}")
    if reader is not None:
        for kind, (n, secs) in reader.stats.items():
            if n:
                parts.append(f'{kind};dur={secs * 1000:.0f};desc="{n} calls"')
    value = ", ".join(parts)
    response.headers["Server-Timing"] = value
    logger.info(f"Directory layouts timing {route}: {value}")


def _absent(state: str, words: str, **extra) -> dict:
    return {"state": state, "words": words, **extra}


async def _open(url: Optional[str], server: Optional[str]) -> tuple:
    """(reader, absence, known). `absence` is the whole answer when nothing should be read. `known` is False
    when neither the version nor the type lookup could say the platform has layouts: then an empty result
    means "not known", not "none"."""
    parts = _pyegeria()
    if parts is None:
        return None, _absent("not-read", NO_PYEGERIA_WORDS), False
    marks: dict = {}
    t0 = time.perf_counter()
    explorer = await _client_async(parts["ClassificationExplorer"], url, server)
    marks["clients"] = time.perf_counter() - t0
    t0 = time.perf_counter()
    try:
        carries, version, _ = await e64.async_egeria_6_4_status(explorer)
    except Exception:  # noqa: BLE001 -- the gate never fails a request
        carries, version = None, ""
    marks["version"] = time.perf_counter() - t0
    shown = version or "older than 6.4"
    if carries is False:
        return None, _absent("needs-6.4", f"Directory layouts need Egeria 6.4; this platform is {shown}."), False
    t0 = time.perf_counter()
    types, why = await _has_types(parts, "types", explorer)
    marks["types"] = time.perf_counter() - t0
    if types is False:
        where = f"this platform ({version})" if version else "this platform"
        return None, _absent("needs-6.4", "Directory layouts need Egeria 6.4 with the layout types; "
                                          f"{where} does not define them."), False
    t0 = time.perf_counter()
    schema = await _client_async(parts["SchemaMaker"], url, server)
    discovery = await _client_async(parts["DataDiscovery"], url, server)
    marks["clients"] += time.perf_counter() - t0
    reader = _Reader(parts, explorer, schema, discovery)
    if "spec_status" in parts:
        # Only a platform with the specification types is asked for DataFolderLayoutDefinition: before 0583 the
        # relationship type does not exist there.
        t0 = time.perf_counter()
        reader.has_specifications, spec_why = await _has_types(parts, "spec", explorer)
        why = why or spec_why
        marks["specification-types"] = time.perf_counter() - t0
    reader.couldnt_tell = could_not_tell(why) if why else ""
    reader.marks = marks
    return reader, None, types is True


# ── Small element helpers ────────────────────────────────────────────────────────────────────────────────

def _is_folder(el: dict) -> bool:
    t = e64.hdr(el).get("type") or {}
    return "FileFolder" in [t.get("typeName"), *(t.get("superTypeNames") or [])]


def _is_a(el: dict, type_name: str) -> bool:
    t = e64.hdr(el).get("type") or {}
    return type_name == t.get("typeName") or type_name in (t.get("superTypeNames") or [])


def _brief(el: dict) -> dict:
    """An element as the screen needs it: names, and its type with supertypes, which the screen's View ↗ resolves to
    the pane that shows it (tech-catalog.html `_resolveTypeToNav`)."""
    p, h = e64.props(el), e64.hdr(el)
    guid = h.get("guid", "")
    return {"guid": guid, "typeName": e64.type_name(el),
            "superTypeNames": list((h.get("type") or {}).get("superTypeNames") or []),
            "displayName": e64.display_name(p, guid),
            "qualifiedName": p.get("qualifiedName") or "", "description": p.get("description") or ""}


def _folder_brief(el: dict) -> dict:
    """A folder as the screen's lists need it: `_brief`, and its path where Egeria holds one ("" when it doesn't)."""
    p = e64.props(el)
    return {**_brief(el), "path": p.get("pathName") or p.get("resourceName") or ""}


def _by_qn(elements: list) -> list:
    return sorted(elements, key=lambda e: e64.props(e).get("qualifiedName") or "")


def rule_view(el: dict) -> dict:
    mode = str(e64.props(el).get("enforcementMode") or "").lower()
    words = {"advisory": "Advisory: the survey reports conformance only.",
             "enforced": "Enforced: each violation also becomes a request for action."}.get(
        mode, "Enforcement mode not recorded." if not mode else f"Enforcement mode {mode!r} is not one this page knows.")
    return {**_brief(el), "enforcementMode": mode, "modeWords": words}


# ── Rule details (pure: tested on the real shapes) ────────────────────────────────────────────────────────────

RECORDED, NOT_RECORDED, NOT_READ = "recorded", "not-recorded", "not-read"

#: The governance fields a LayoutStandardRule inherits (GovernanceDefinition, GovernanceControl, Referenceable), in the
#: order shown, with their labels. Shown as written; the screen lists the ones not recorded by name.
GOVERNANCE_FIELDS = (("summary", "Summary"), ("scope", "Scope"), ("usage", "Usage"),
                     ("domainIdentifier", "Domain"), ("importance", "Importance"),
                     ("implications", "Implications"), ("outcomes", "Outcomes"), ("results", "Results"),
                     ("implementationDescription", "Implementation"), ("versionIdentifier", "Version"),
                     ("category", "Category"), ("url", "URL"))
CHECKED_BY_WORDS = ("Not recorded in Egeria: nothing on a rule names the engine that checks it. The folder survey "
                    "checks a folder's layout when it runs on that folder.")
LAST_CHECK_LABEL = "latest check of a folder"


def _as_written(value) -> str:
    if isinstance(value, list):
        return ", ".join(str(v) for v in value if v not in (None, ""))
    if isinstance(value, dict):
        return ", ".join(f"{k}: {v}" for k, v in value.items())
    return "" if value is None else str(value).strip()


def _classification(el: dict, name: str):
    """The named classification's properties, wherever the 6.x header keeps it (its own key, a list, or the older
    top-level `classifications`); None when the element doesn't carry it."""
    found = []
    for val in e64.hdr(el).values():
        found.extend(c for c in (val if isinstance(val, list) else [val]) if isinstance(c, dict))
    found.extend(c for c in (el.get("classifications") or []) if isinstance(c, dict))
    for c in found:
        if (c.get("classificationName") or (c.get("type") or {}).get("typeName")) == name:
            return c.get("classificationProperties") or c.get("properties") or {}
    return None


def _detail(state: str, value=None, **extra) -> dict:
    return {"state": state, "value": value, **extra}


def rule_details(full: Optional[dict], policies) -> dict:
    """What Egeria holds about one rule beyond its name and mode. `full` is the rule element from the general read
    (None when it couldn't be read); `policies` the GovernanceMechanism ends (None when they couldn't be read)."""
    out: dict = {"checkedBy": _detail(NOT_RECORDED, words=CHECKED_BY_WORDS)}
    if full is None:
        for k in ("fields", "additionalProperties", "owner", "zones"):
            out[k] = _detail(NOT_READ)
    else:
        p = e64.props(full)
        fields = [{"key": k, "label": label, "value": _as_written(p.get(k))} for k, label in GOVERNANCE_FIELDS]
        out["fields"] = _detail(RECORDED, [f for f in fields if f["value"]],
                                notRecorded=[f["label"] for f in fields if not f["value"]])
        extra = p.get("additionalProperties")
        extra = extra if isinstance(extra, dict) else {}
        listed = [{"key": str(k), "value": _as_written(v)} for k, v in sorted(extra.items())]
        out["additionalProperties"] = _detail(RECORDED if extra else NOT_RECORDED, listed)
        own = _classification(full, "Ownership")
        owner = _as_written((own or {}).get("owner"))
        out["owner"] = _detail(RECORDED, {"owner": owner, "ownerType": (own or {}).get("ownerTypeName") or ""}) \
            if owner else _detail(NOT_RECORDED)
        zones = [z for z in ((_classification(full, "ZoneMembership") or {}).get("zoneMembership") or []) if z]
        out["zones"] = _detail(RECORDED, list(zones)) if zones else _detail(NOT_RECORDED)
    if policies is None:
        out["implements"] = _detail(NOT_READ)
    else:
        found = [_brief(e) for e in _by_qn(policies)]
        out["implements"] = _detail(RECORDED, found) if found else _detail(NOT_RECORDED)
    return out


def folder_totals(folders: list) -> dict:
    """Across the folders following a layout: how many follow it, were checked, conform (latest check found no
    violation), have violations, and the violations in all; and those not checked yet, not read, or whose results
    were read but couldn't be placed (no dated report, or a result that doesn't say its layout), so no folder is
    counted as conforming because nothing was known about it. `conformingPartly`: those of the conforming ones where the
    check found files or folders that the layout allows without checking. `lastCheck` is the latest check of any of them."""
    t = {"following": len(folders), "checked": 0, "conforming": 0, "conformingPartly": 0, "withViolations": 0, "violations": 0,
         "notChecked": 0, "notRead": 0, "notPlaced": 0, "violationsNotRecorded": 0, "lastCheck": None,
         "lastCheckLabel": LAST_CHECK_LABEL}
    latest = None
    for f in folders:
        fi = f.get("findings") or {}
        status = fi.get("status")
        if status == "checked":
            t["checked"] += 1
            n = fi.get("violationCount")
            if not isinstance(n, int):
                t["violationsNotRecorded"] += 1
            elif n == 0:
                t["conforming"] += 1
                if (fi.get("uncheckedCount") or 0) > 0:
                    t["conformingPartly"] += 1
            else:
                t["withViolations"] += 1
                t["violations"] += n
            when = e64_time(fi.get("lastConfirmed"))
            if when is not None and (latest is None or when > latest[0]):
                latest = (when, fi.get("lastConfirmed"))
        elif status in ("not-checked", "no-layout"):
            t["notChecked"] += 1
        elif status in ("order-not-known", "unreadable"):
            t["notPlaced"] += 1
        else:
            t["notRead"] += 1
    t["lastCheck"] = latest[1] if latest else None
    return t


# ── Findings (pure: tested on the real shapes) ───────────────────────────────────────────────────────────

def _json_props(annotation: dict) -> Optional[dict]:
    raw = (annotation.get("properties") or {}).get("jsonProperties")
    if isinstance(raw, dict):
        return raw
    try:
        value = json.loads(raw)
    except (TypeError, ValueError):
        return None
    return value if isinstance(value, dict) else None


_SERVICE = re.compile(r"\bby the (.+?) survey action service\b")


def report_view(el: dict) -> dict:
    """{key, date, producer, surveyed} of one SurveyReport; None where the report doesn't say. `surveyed` is the GUID of
    the element surveyed (the report's anchor): for the handler only, because the viewer may not be shown that element."""
    p = e64.props(el)
    m = _SERVICE.search(p.get("description") or "")
    authors = p.get("authors")
    producer = m.group(1) if m else (", ".join(a for a in authors if a) if isinstance(authors, list) else "")
    return {"key": e64.hdr(el).get("guid", ""),
            "date": p.get("completionTime") or p.get("startTime") or p.get("createdTime") or None,
            "producer": producer or None,
            "surveyed": ((e64.hdr(el).get("anchor") or {}).get("classificationProperties") or {}).get("anchorGUID")}


def _when(report: dict):
    t = e64_time(report.get("date"))
    return (t is not None, t or 0)


def e64_time(value) -> Optional[float]:
    from datetime import datetime
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def _span(reports: list) -> dict:
    """found / lastConfirmed / producer of one result, from the reports that reported it."""
    dated = sorted((r for r in reports if e64_time(r["date"]) is not None), key=_when)
    newest = dated[-1] if dated else (reports[0] if reports else None)
    return {"found": dated[0]["date"] if dated else None,
            "lastConfirmed": dated[-1]["date"] if dated else None,
            "producer": newest["producer"] if newest else None,
            "reportsRead": len(reports)}


def conformance_view(annotation: dict, data: dict) -> dict:
    """One conformance result. `violationCount` is the survey's true total. Egeria lists at most the survey's
    maxPathViolations of them (FolderSurveyService: DEFAULT_MAX_PATH_VIOLATIONS = 100, any value >= 0 may be asked), so
    `violationsListedCount` says how many the result lists, and `violationsComplete` whether that is all of them: True
    or False when the total is recorded, None when it is not (then the count is the list's own length, and nothing
    says whether the list was cut short)."""
    p = annotation.get("properties") or {}
    listed = data.get("violations")
    count = data.get("violationCount")
    listed_n = len(listed) if isinstance(listed, list) else None
    if isinstance(count, int):
        complete = (count == 0) if listed_n is None else count == listed_n
    else:
        complete = None
        count = listed_n
    checked = data.get("checkedCount") if isinstance(data.get("checkedCount"), int) else None
    unchecked = data.get("uncheckedCount") if isinstance(data.get("uncheckedCount"), int) else None
    return {"score": p.get("conformanceScore"), "expression": p.get("expression") or "",
            "layoutStandard": _layout_of(data), "layoutModel": _model_of(data), "uncheckedCount": unchecked,
            "rule": data.get("rule") or "",
            "enforcementMode": str(data.get("enforcementMode") or "").lower(),
            "checkedCount": checked, "violationCount": count,
            "conformingCount": checked - count if checked is not None and count is not None else None,
            "violationsListed": isinstance(listed, list), "violationsListedCount": listed_n,
            "violationsComplete": complete}


def _layout_of(data: dict) -> str:
    """The layout a conformance result or path violation was checked against: its `layoutSpecification` (0583), else
    its `layoutStandard` (the older model)."""
    return str(data.get("layoutSpecification") or data.get("layoutStandard") or "")


def _model_of(data: dict) -> str:
    return "specification" if data.get("layoutSpecification") else "template" if data.get("layoutStandard") else ""


def _violation_type(annotation: dict) -> str:
    """A path violation's kind: `violationType` in its actionProperties, else the kind its annotationType stands for
    (pyegeria.layout.survey_results, when this pyegeria has it)."""
    ap = (annotation.get("properties") or {}).get("actionProperties") or {}
    if ap.get("violationType"):
        return str(ap["violationType"])
    try:
        from pyegeria.layout.survey_results import violation_type
    except ImportError:
        return ""
    return violation_type(annotation) or ""


def violation_counts(rows: list, model: str) -> Optional[dict]:
    """{kind: count} of a specification survey's listed violations: all eight kinds, 0 included (such a survey checks
    each one), then any other kind as written. None for the older model, whose surveys report fewer kinds. Only the
    rows of the conformance list are counted (`listed`), never a path violation action the list does not name. When
    the list is not the whole total (`violationsComplete` False) these are counts of the listed rows, not totals, and
    the page says so."""
    if model != "specification":
        return None
    counts = {t: 0 for t in VIOLATION_TYPES}
    for r in rows:
        if not r.get("listed", True):
            continue
        kind = r.get("violationType") or "not readable"
        counts[kind] = counts.get(kind, 0) + 1
    return counts


def _violation_key(violation_type, relative_path) -> tuple:
    return (str(violation_type or ""), str(relative_path or ""))


def action_view(annotation: dict) -> dict:
    """One PathViolationAnnotation, without its GUID (a merge can delete it)."""
    p = annotation.get("properties") or {}
    ap = p.get("actionProperties") or {}
    return {"violationType": _violation_type(annotation), "relativePath": ap.get("relativePath") or "",
            "layoutStandard": _layout_of(ap), "ruleId": ap.get("ruleId") or "", "summary": p.get("summary") or "",
            "actionRequested": p.get("actionRequested") or "", "ruleViolated": p.get("ruleViolated") or "",
            "offendingPath": p.get("offendingPath") or "", "expectedPattern": p.get("expectedPattern") or "",
            "producer": p.get("actionSourceName") or ""}


def violation_rows(data: dict, actions: list) -> list:
    """One row per violation. A row with a matching action (same violationType and relativePath, never the
    absolute offendingPath) carries it. An action the conformance list doesn't name gets its own row."""
    left = list(actions)
    rows = []
    for v in data.get("violations") or []:
        if not isinstance(v, dict):
            continue
        key = _violation_key(v.get("violationType"), v.get("offendingPath"))
        match = next((a for a in left if _violation_key(a["violationType"], a["relativePath"]) == key), None)
        if match:
            left.remove(match)
        rows.append({"violationType": key[0], "path": key[1], "expectedPattern": v.get("expectedPattern") or "",
                     "ruleId": v.get("ruleId") or (match or {}).get("ruleId") or "", "action": match, "listed": True})
    for a in left:
        rows.append({"violationType": a["violationType"], "path": a["relativePath"],
                     "expectedPattern": a["expectedPattern"], "ruleId": a.get("ruleId") or "", "action": a,
                     "listed": False})
    return rows


def build_findings(layout_qn: Optional[str], conformance: list, violations: list, reports: dict) -> dict:
    """The folder's findings. `reports` maps annotation GUID -> the SurveyReports that reported it.

    "Latest" is the most recent survey report that holds a Directory Layout Conformance annotation for the
    folder's current layout. status: checked | not-checked | order-not-known | unreadable | no-layout."""
    views = lambda a: [report_view(r) for r in reports.get(a.get("guid"), [])]  # noqa: E731
    current, other, unreadable = [], [], 0
    for a in conformance:
        if (a.get("properties") or {}).get("annotationType") != CONFORMANCE:
            continue
        data = _json_props(a)
        if data is None or not _layout_of(data):
            unreadable += 1
            continue
        item = (a, data, views(a))
        (current if layout_qn and _layout_of(data) == layout_qn else other).append(item)

    out: dict = {"status": "not-checked", "latest": None, "violations": [], "violationsKnown": False,
                 "history": [], "earlierLayouts": [], "resolved": [], "proposed": None, "notes": []}
    if unreadable:
        out["notes"].append(f"{unreadable} conformance result(s) don't say which layout they checked, "
                            "so they are not counted.")

    # The checks of the current layout: one per survey report.
    checks: dict = {}
    for a, data, reps in current:
        for r in reps:
            checks.setdefault(r["key"], (r, a, data))
    ordered = sorted((c for c in checks.values() if e64_time(c[0]["date"]) is not None),
                     key=lambda c: _when(c[0]), reverse=True)

    latest_item, latest_key = None, None
    if ordered:
        r, a, data = ordered[0]
        latest_key = r["key"]
        latest_item = (a, data, views(a))
        out["status"] = "checked"
        unplaced = sum(1 for _, _, reps in current if not any(e64_time(r["date"]) is not None for r in reps))
        if unplaced:
            out["notes"].append(f"{unplaced} other result(s) have no readable, dated survey report, "
                                "so they can't be placed in time.")
    elif len(current) == 1:
        latest_item = current[0]
        out["status"] = "checked"
    elif current:
        out["status"] = "order-not-known"
    elif not layout_qn:
        out["status"] = "no-layout"
    elif unreadable:
        out["status"] = "unreadable"

    path_items = [(action_view(a), {r["key"] for r in views(a)}, views(a)) for a in violations]
    same_layout = [i for i in path_items if i[0]["layoutStandard"] == layout_qn]

    if latest_item:
        a, data, reps = latest_item
        dated = max(reps, key=_when) if reps else None
        out["latest"] = {**conformance_view(a, data), **_span(reps), "surveyed": (dated or {}).get("surveyed")}
        open_actions = [v for v, keys, _ in same_layout if latest_key and latest_key in keys]
        out["violationsKnown"] = latest_key is not None
        out["violations"] = violation_rows(data, open_actions)
        latest = out["latest"]
        latest["byType"] = violation_counts(out["violations"], latest["layoutModel"])
        # "conforms" only of a check that ran and found nothing; an unknown count is never a pass.
        count = latest["violationCount"]
        latest["verdict"] = None if count is None else "conforms" if count == 0 else "violations"
        if latest_key:
            out["resolved"] = [{**v, **_span(reps_)} for v, keys, reps_ in same_layout if latest_key not in keys]
        elif same_layout:
            out["notes"].append("Which requests for action are current isn't known: no dated survey report "
                                "could be read.")

    # An earlier check's count is not recorded: Egeria keeps one conformance annotation per folder and layout and
    # updates it on every survey (AnnotationStore.addAnnotation reuses it), so a count read now is today's, not the
    # count at that report. Until the annotation is read as it was at the report's date, the count is None.
    for r, a, _data in ordered[1:]:
        out["history"].append({"date": r["date"], "producer": r["producer"],
                               "same": a.get("guid") == latest_item[0].get("guid"), "violationCount": None})
    for a, data, reps in other:
        out["earlierLayouts"].append({**conformance_view(a, data), **_span(reps)})

    proposals = []
    for a in conformance:
        p = a.get("properties") or {}
        if p.get("annotationType") == RE_CHECK or (p.get("annotationType") != PROPOSED and not p.get("proposedTemplate")):
            continue
        reps = views(a)
        if layout_qn and latest_key not in {r["key"] for r in reps}:
            continue  # a folder with a layout shows only the latest check's proposal
        data = _json_props(a) or {}
        siblings = data.get("siblingDirectoryCount")
        proposals.append({"template": p.get("proposedTemplate") or "",
                          # 0 of 0 siblings is not a measured 0%
                          "homogeneity": None if siblings == 0 else p.get("homogeneity"),
                          "siblingDirectoryCount": siblings, **_span(reps)})
    if proposals:
        proposals.sort(key=lambda x: (e64_time(x["lastConfirmed"]) or 0), reverse=True)
        out["proposed"] = proposals[0]
    return out


def _result_key(annotation: dict) -> Optional[tuple]:
    """(layout, rule) qualified names a conformance or path violation annotation was made for; None when it doesn't say."""
    p = annotation.get("properties") or {}
    ap = p.get("actionProperties")
    if ap is not None:
        return (_layout_of(ap), p.get("ruleViolated") or "")
    data = _json_props(annotation) or {}
    return (_layout_of(data), data.get("rule") or "") if _layout_of(data) else None


def build_folder_findings(standards: list, conformance: list, violations: list, reports: dict) -> dict:
    """{sections, earlierLayouts, proposed, notes}: one section per layout standard of the folder, each with its own
    findings. A result belongs to the standard with its layout; where several rules share that layout, to the one with
    its rule as well. A result its layout was given under another rule (renamed, or since removed) is used only when there
    is none under the standard's own rule. Results of no current standard are `earlierLayouts`."""
    def owner(key):
        same = [i for i, st in enumerate(standards) if st["qualifiedName"] == key[0]]
        if len(same) > 1:
            same = [i for i in same if ((standards[i]["rule"] or {}).get("qualifiedName") or "") == key[1]]
        return same[0] if same else None

    parts: list = [([], []) for _ in standards]
    left, left_violations, unreadable = [], [], 0
    for a in conformance:
        p = a.get("properties") or {}
        if p.get("annotationType") != CONFORMANCE:
            left.append(a)                                     # a proposal: the folder's, not one layout's
            continue
        key = _result_key(a)
        if key is None:
            unreadable += 1
            left.append(a)
            continue
        i = owner(key)
        (left if i is None else parts[i][0]).append(a)
    for a in violations:
        i = owner(_result_key(a) or ("", ""))
        (left_violations if i is None else parts[i][1]).append(a)
    for i, st in enumerate(standards):
        rule = (st["rule"] or {}).get("qualifiedName") or ""
        own = [a for a in parts[i][0] if _result_key(a)[1] == rule]
        if own:
            parts[i] = (own, [a for a in parts[i][1] if _result_key(a)[1] == rule])

    sections = []
    for st, (mine, actions) in zip(standards, parts):
        f = build_findings(st["qualifiedName"], mine, actions, reports)
        if unreadable and f["status"] == "not-checked":
            f["status"] = "unreadable"
        sections.append({**st, "findings": f})

    # A survey that checked one layout and not another: an Egeria that checks only one, or a layout given since.
    checked = [x for x in sections if x["findings"]["status"] == "checked" and x["findings"]["latest"]["lastConfirmed"]]
    newest = max(checked, key=lambda x: e64_time(x["findings"]["latest"]["lastConfirmed"])) if checked else None
    newest_reports = {r["key"] for a in (parts[sections.index(newest)][0] if newest else [])
                      for r in map(report_view, reports.get(a.get("guid"), []))
                      if r["date"] == newest["findings"]["latest"]["lastConfirmed"]}
    for x, (mine, _) in zip(sections, parts):
        seen = {report_view(r)["key"] for a in mine for r in reports.get(a.get("guid"), [])}
        x["notCheckedBy"] = {"date": newest["findings"]["latest"]["lastConfirmed"], "layout": newest["displayName"]} \
            if newest_reports and not newest_reports & seen else None

    rest = build_findings(None, left, left_violations, reports)
    proposed = rest["proposed"]
    if proposed and newest and (e64_time(proposed["lastConfirmed"]) or 0) < e64_time(
            newest["findings"]["latest"]["lastConfirmed"]):
        proposed = None                                        # older than the latest check of a layout the folder has
    return {"sections": sections, "earlierLayouts": rest["earlierLayouts"], "proposed": proposed, "notes": rest["notes"]}


# ── Resource Explorer's own checks (pure) ─────────────────────────────────────────────────────────────────────

def _whole(value) -> Optional[int]:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def re_check_view(annotation: dict) -> Optional[dict]:
    """One Resource Explorer layout check; None when it can't be read. `violationsListed` False: published without its
    paths. `byType` are the check's own totals by kind, whatever is listed. A private layout is never named, whatever else
    the record holds (its annotationSubject carries an id, so that is never passed on). Anything but RE_WHOLE_FOLDER in
    measurementScope, or nothing there, is not the whole folder. `uncheckedCount` None: not known, never 0."""
    p = annotation.get("properties") or {}
    data = _json_props(annotation)
    if p.get("annotationType") != RE_CHECK or data is None:
        return None
    private = data.get("layoutPrivate") is True
    scope = str(p.get("measurementScope") or "")
    whole = scope == RE_WHOLE_FOLDER
    listed = data.get("violations")
    listed = [v for v in listed if isinstance(v, dict)] if isinstance(listed, list) else None
    count, checked = _whole(data.get("violationCount")), _whole(data.get("checkedCount"))
    rows = violation_rows({"violations": listed or []}, [])
    if private:
        rows = [{**r, "ruleId": "", "expectedPattern": ""} for r in rows]
    by_kind = data.get("violationsByKind")
    try:
        score = float(p.get("conformanceScore"))
        score = int(score) if score.is_integer() else score
    except (TypeError, ValueError):
        score = None
    name = " ".join(str(x) for x in (data.get("layoutId"), data.get("layoutVersion")) if x)
    return {"displayName": RE_PRIVATE_LAYOUT if private else name or str(data.get("layoutQualifiedName") or "") or "a layout not named",
            "private": private, "cannotSurveyWords": str(data.get("cannotSurveyWords") or ""),
            "score": score, "checkedCount": checked, "conformingCount": _whole(data.get("conformingCount")),
            "violationCount": count, "uncheckedCount": _whole(data.get("uncheckedCount")),
            "verdict": None if count is None else "violations" if count else "conforms" if whole else None,
            "byType": {str(k): n for k, n in by_kind.items() if _whole(n)} if isinstance(by_kind, dict) else {},
            "violationsListed": listed is not None, "violationsListedCount": None if listed is None else len(listed),
            "notListedWords": str(data.get("violationsNotListed") or ""), "violations": rows,
            "wholeFolder": whole, "scope": scope, "measured": p.get("measurementTime") or None}


def re_checks(annotations: list) -> tuple:
    """(views, how many could not be read) of the Resource Explorer checks among one folder's annotations, by layout."""
    mine = [a for a in annotations if (a.get("properties") or {}).get("annotationType") == RE_CHECK]
    views = [v for v in map(re_check_view, mine) if v]
    return sorted(views, key=lambda v: (v["displayName"].lower(), -(e64_time(v["measured"]) or 0))), len(mine) - len(views)


# ── Reads ────────────────────────────────────────────────────────────────────────────────────────────────

async def _all_pages(read) -> tuple:
    """(rows, capped) from a pyegeria paged read, until it returns nothing."""
    rows, seen = [], set()
    for page in range(_MAX_PAGES):
        batch = await read(page * _PAGE_SIZE, _PAGE_SIZE)
        fresh = [x for x in batch or [] if x.get("guid") not in seen]
        if not fresh:
            return rows, False
        seen.update(x.get("guid") for x in fresh)
        rows.extend(fresh)
    return rows, True


async def _folder_annotations(reader: _Reader, folder_guid: str) -> tuple:
    """(conformance, violations, {annotation GUID: its SurveyReports}, capped) of one folder."""
    async def conformance_page(start, size):
        return await reader.find(lambda: reader.discovery._async_get_layout_conformance(folder_guid, start_from=start, page_size=size))

    async def violation_page(start, size):
        return await reader.find(lambda: reader.discovery._async_get_path_violations(folder_guid, start_from=start, page_size=size))

    (conformance, c_capped), (violations, v_capped) = await asyncio.gather(
        _all_pages(conformance_page), _all_pages(violation_page))

    async def reports_of(annotation):
        found = await reader.related(annotation["guid"], "ReportedAnnotation")
        return annotation["guid"], [e for e in found if _is_a(e, "SurveyReport")]

    reports = dict(await asyncio.gather(*(reports_of(a) for a in conformance + violations)))
    if any(not r for r in reports.values()):
        # An annotation with no report may have been merged away while we read: drop any that has gone.
        still = {a["guid"] for page in (await _all_pages(conformance_page), await _all_pages(violation_page))
                 for a in page[0]}
        conformance = [a for a in conformance if a["guid"] in still or reports[a["guid"]]]
        violations = [a for a in violations if a["guid"] in still or reports[a["guid"]]]
    return conformance, violations, reports, c_capped or v_capped


async def _standards(reader: _Reader, folder_guid: str) -> tuple:
    """(the folder's layout standards, its rules with no layout), in the order Egeria's survey checks them
    (LayoutStandardReader.getLayoutStandards): the folder's own layout first when no rule uses it, then one for each
    rule by qualifiedName, with the rule's layout or else the folder's own. A rule with neither checks nothing."""
    own, rules = await asyncio.gather(reader.related(folder_guid, "Schema", 1), reader.related(folder_guid, "GovernedBy"))
    own = next((e for e in own if _is_a(e, "DirectorySchemaType")), None)
    rules = _by_qn(list({e64.hdr(e).get("guid"): e for e in rules if _is_a(e, "LayoutStandardRule")}.values()))
    out, no_layout, own_used = [], [], False

    def standard(layout, via, rule):
        model = "specification" if _is_a(layout, SPECIFICATION) else "template"
        return {**_brief(layout), "via": via, "rule": rule_view(rule) if rule else None, "model": model,
                "version": e64.props(layout).get("versionIdentifier") or None}

    async def layout_of(rule):
        # A rule bound to a specification is checked against it (0583); otherwise against its DirectorySchemaType.
        guid = e64.hdr(rule).get("guid")
        return await _rule_specification(reader, guid) or await _rule_layout(reader, guid)

    for rule, layout in zip(rules, await asyncio.gather(*(layout_of(r) for r in rules))):
        via = "GovernedBy" if layout else "Schema"
        layout = layout or own
        if layout is None:
            no_layout.append(_brief(rule))
            continue
        own_used = own_used or (own is not None and e64.hdr(own).get("guid") == e64.hdr(layout).get("guid"))
        out.append(standard(layout, via, rule))
    return ([standard(own, "Schema", None)] if own is not None and not own_used else []) + out, no_layout


async def _rule_specification(reader: _Reader, rule_guid: str) -> Optional[dict]:
    """The folder layout specification a LayoutStandardRule is bound to (DataFolderLayoutDefinition), or None. None
    without reading on a platform that has no specification types, or where that is not known (`couldnt_tell`)."""
    if not reader.has_specifications:
        return None
    return next((e for e in await reader.related(rule_guid, DEFINITION, 1) if _is_a(e, SPECIFICATION)), None)


async def _rule_layout(reader: _Reader, rule_guid: str) -> Optional[dict]:
    return next((e for e in await reader.related(rule_guid, "ImplementedBy", 1) if _is_a(e, "DirectorySchemaType")), None)


async def _parents(reader: _Reader, guids: list, scope: tuple, fresh: bool = False) -> dict:
    """{folder GUID: {"parents": the folders it is inside, nearest first, "read": whether all of them were read}}, by
    Egeria's FolderHierarchy links (a folder has at most one parent), one level of every folder at a time, so a folder
    above several is read once. Remembered as the layouts' use is. A loop ends. A folder the viewer can't see isn't
    returned by Egeria, so the chain ends there, as it does at the top."""
    now, known = time.monotonic(), {}
    for k in [k for k, v in _parent_cache.items() if now - v[0] >= _USE_TTL_SECONDS]:
        del _parent_cache[k]

    async def parent_of(guid):
        hit = _parent_cache.get((*scope, guid))
        if hit and not fresh:
            return guid, hit[1], True
        try:
            found = _by_qn([e for e in await reader.related(guid, "FolderHierarchy", 2) if _is_folder(e)])
        except Exception as e:  # noqa: BLE001 -- "not read", never "inside no folder"
            logger.warning(f"Directory layouts: the folder above {guid} not read: {e}")
            return guid, None, False
        parent = {k: v for k, v in _folder_brief(found[0]).items() if k in ("guid", "displayName", "path")} if found else None
        _parent_cache[(*scope, guid)] = (now, parent)
        return guid, parent, True

    frontier = set(guids)
    while frontier:
        for guid, parent, read in await asyncio.gather(*(parent_of(g) for g in frontier)):
            known[guid] = (parent, read)
        frontier = {parent["guid"] for parent, _ in known.values() if parent} - known.keys()

    out = {}
    for guid in guids:
        chain, seen, (parent, read) = [], {guid}, known[guid]
        while parent and parent["guid"] not in seen:
            chain.append(parent)
            seen.add(parent["guid"])
            parent, read = known[parent["guid"]]
        out[guid] = {"parents": chain, "read": read}
    return out


async def _layout_use(reader: _Reader, schema_guid: str, scope: tuple = (), fresh: bool = False) -> dict:
    """{rules, folders: [{... , via, parents, parentsRead}], private, shared} for one DirectorySchemaType. `folders` are
    those Egeria checks against this layout: the folders it is linked to, and the folders governed by its rules."""
    rules = _by_qn([e for e in await reader.related(schema_guid, "ImplementedBy", 2) if _is_a(e, "LayoutStandardRule")])
    owners = [e for e in await reader.related(schema_guid, "Schema", 2) if _is_folder(e)]
    folders = {e64.hdr(e).get("guid"): {**_folder_brief(e), "via": "Schema"} for e in owners}

    async def governed_by(rule):
        guid = e64.hdr(rule).get("guid")
        layout, found = await asyncio.gather(_rule_layout(reader, guid), reader.related(guid, "GovernedBy"))
        return found if layout and e64.hdr(layout).get("guid") == schema_guid else []   # Egeria uses a rule's first layout

    for governed in await asyncio.gather(*(governed_by(r) for r in rules)):
        for e in governed:
            if _is_folder(e):
                folders.setdefault(e64.hdr(e).get("guid"), {**_folder_brief(e), "via": "GovernedBy"})
    inside = await _parents(reader, list(folders), scope, fresh)
    for guid, f in folders.items():
        f["parents"], f["parentsRead"] = inside[guid]["parents"], inside[guid]["read"]
    return {"rules": [rule_view(r) for r in rules], "private": bool(owners), "shared": bool(rules),
            "folders": sorted(folders.values(), key=lambda f: (f["displayName"] or "").lower())}


async def _specification_use(reader: _Reader, spec_guid: str, scope: tuple = (), fresh: bool = False) -> dict:
    """`_layout_use` for one DataFolderLayoutSpecification: the folders Egeria checks against it are those governed
    (GovernedBy) by a layout-standard rule bound to it (DataFolderLayoutDefinition). A specification has no Schema
    owner, so `private` is False."""
    rules = _by_qn([e for e in await reader.related(spec_guid, DEFINITION, 2) if _is_a(e, "LayoutStandardRule")])
    folders: dict = {}
    for governed in await asyncio.gather(*(reader.related(e64.hdr(r).get("guid"), "GovernedBy") for r in rules)):
        for e in governed:
            if _is_folder(e):
                folders.setdefault(e64.hdr(e).get("guid"), {**_folder_brief(e), "via": "GovernedBy"})
    inside = await _parents(reader, list(folders), scope, fresh)
    for guid, f in folders.items():
        f["parents"], f["parentsRead"] = inside[guid]["parents"], inside[guid]["read"]
    return {"rules": [rule_view(r) for r in rules], "private": False, "shared": bool(rules),
            "folders": sorted(folders.values(), key=lambda f: (f["displayName"] or "").lower())}


async def _re_check_folders(reader: _Reader, _guid: str, scope: tuple = (), fresh: bool = False) -> dict:
    """{folders: [{..., checks, parents, parentsRead}], unplaced, capped}: every folder with a Resource Explorer check the
    viewer is shown, found from the annotations by name: one read gives each with its folder (`annotationSubjects`), so
    no folder without one is read. `unplaced`: results that came with no folder."""
    async def page(start, size):
        found = await reader.find(lambda: reader.explorer._async_get_elements_by_property_value(
            RE_CHECK, ["annotationType"], "DirectoryStructureAnnotation", graph_query_depth=1, output_format="JSON",
            start_from=start, page_size=size))
        # pyegeria says "nothing found" in words; every other failure is raised
        return [{"guid": e64.hdr(e).get("guid"), "element": e} for e in found] if isinstance(found, list) else []

    rows, capped = await _all_pages(page)
    folders, unplaced = {}, 0
    for a in (r["element"] for r in rows):
        if (a.get("properties") or {}).get("annotationType") != RE_CHECK:
            continue
        on = [s.get("relatedElement") or {} for s in a.get("annotationSubjects") or [] if isinstance(s, dict)]
        on = [f for f in on if _is_folder(f)]
        unplaced += not on
        view = re_check_view(a)
        for f in on:
            row = folders.setdefault(e64.hdr(f).get("guid"), {**_folder_brief(f), "checks": []})
            row["checks"].append({k: view[k] for k in ("displayName", "cannotSurveyWords")} if view else
                                 {"displayName": "a result that could not be read", "cannotSurveyWords": ""})
    inside = await _parents(reader, list(folders), scope, fresh)
    for guid, f in folders.items():
        f["parents"], f["parentsRead"] = inside[guid]["parents"], inside[guid]["read"]
    return {"folders": sorted(folders.values(), key=lambda f: (f["displayName"] or "").lower()), "unplaced": unplaced,
            "capped": capped}


def _viewer(request: Request) -> str:
    token = request.headers.get("X-Egeria-Token") or ""
    return (hashlib.sha256(token.encode()).hexdigest()[:16] if token else "service") + lineage_key()


async def _cached_use(reader: _Reader, key: tuple, guid: str, fresh: bool = False, read=None) -> tuple:
    """(use, read_at, remembered): _layout_use, kept for _USE_TTL_SECONDS per (viewer incl. lineage_key(), platform,
    layout). `read_at` is when Egeria was read (epoch seconds); `remembered` is True when that was an earlier request.
    `fresh` reads again. `read` is `_layout_use`, or `_specification_use` (its key then says so)."""
    now = time.monotonic()
    hit = _use_cache.get(key)
    if hit and not fresh and now - hit[0] < _USE_TTL_SECONDS:
        return hit[1], hit[2], True
    use = await (read or _layout_use)(reader, guid, key[:3], fresh)
    for k in [k for k, v in _use_cache.items() if now - v[0] >= _USE_TTL_SECONDS]:   # keep the cache small
        del _use_cache[k]
    read_at = time.time()
    _use_cache[key] = (now, use, read_at)
    return use, read_at, False


def _use_fields(use: Optional[dict], read_at: Optional[float] = None, remembered: bool = False) -> dict:
    """The list row's use fields. None (the links could not be read) is `useRead: False` and unknown counts, never 0.
    `useReadAt` (epoch seconds) and `useRemembered` say when the counts were read and whether an earlier request did.
    `folders` (name, GUID, path) are what this viewer was shown: the memory is per viewer. None when not read."""
    if use is None:
        return {"useRead": False, "private": None, "shared": None, "ruleCount": None, "enforcementMode": None,
                "folderCount": None, "folders": None}
    named = [{k: f[k] for k in ("guid", "displayName", "path", "parents", "parentsRead")} for f in use["folders"]]
    return {"useRead": True, "private": use["private"], "shared": use["shared"], "ruleCount": len(use["rules"]),
            "enforcementMode": use["rules"][0]["enforcementMode"] if use["rules"] else None,
            "folderCount": len(use["folders"]), "folders": named, "useReadAt": read_at, "useRemembered": remembered}


# A row whose use is still being read: `useRead` is null, so the page says "counting", not "0 folders".
_USE_LOADING = {"useRead": None, "private": None, "shared": None, "ruleCount": None, "enforcementMode": None,
                "folderCount": None, "folders": None}


async def _surveyed(reader: _Reader, folder_guid: str, guid: Optional[str]) -> Optional[dict]:
    """Whose survey a result came from: {"own": True}, or the folder surveyed, or None when the report doesn't say or
    the viewer isn't shown that folder (the page then says nothing about it)."""
    if not guid:
        return None
    if guid == folder_guid:
        return {"own": True}
    try:
        el = await reader.element(guid)
    except Exception as e:  # noqa: BLE001 -- left out of the words, not an error
        logger.warning(f"Directory layouts: a surveyed folder was not read: {type(e).__name__}")
        return None
    return {"own": False, **{k: v for k, v in _folder_brief(el).items() if k in ("guid", "displayName")}} if el else None


# ── Folder layout specifications (pure: tested on pyegeria's read shape) ─────────────────────────────────────

def profile_and_version(qualified_name: str) -> tuple:
    """(layout, version) from a specification's qualifiedName, `DataFolderLayoutSpecification::<layout>::<version>`;
    the whole name and "" for any other."""
    qn = str(qualified_name or "")
    if qn.startswith(SPECIFICATION_QN_PREFIX):
        rest = qn[len(SPECIFICATION_QN_PREFIX):]
        layout, sep, version = rest.rpartition("::")
        if sep and layout:
            return layout, version
    return qn, ""


def _version_key(version: str) -> tuple:
    return tuple((0, int(x), "") if x.isdigit() else (1, 0, x) for x in re.split(r"[.\-]", str(version or "")))


def group_specifications(rows: list) -> list:
    """[{layout, versions: [row, ...]}]: each layout once, its versions oldest first, so they read side by side."""
    by: dict = {}
    for r in rows:
        layout, version = profile_and_version(r["qualifiedName"])
        by.setdefault(layout, []).append({**r, "version": r.get("version") or version})
    return [{"layout": k, "versions": sorted(v, key=lambda r: _version_key(r["version"]))}
            for k, v in sorted(by.items(), key=lambda kv: kv[0].lower())]


_KIND_ORDER = {"required": 0, "allowed": 1, "unchecked": 2}
#: How deep a specification's tree is drawn: a folder rule that places a folder inside itself would never end.
_TREE_DEPTH = 12


def specification_tree(graph: dict) -> dict:
    """The specification as a tree from the top folder (`.`): each node a segment placed in a folder by a folder rule,
    with the rule's kinds (required, allowed, unchecked), its name pattern, type, tokens and content fields. A
    directory's own folder rules give its children. A segment placed again inside itself is shown once and not
    followed (`repeat`)."""
    segments = {s.get("key"): s for s in graph.get("segments") or []}
    tokens: dict = {}
    for t in graph.get("tokens") or []:
        tokens.setdefault(t.get("segment"), []).append(t)
    content: dict = {}
    for c in graph.get("content") or []:
        content.setdefault(c.get("segment"), []).extend(c.get("fields") or [])
    placed: dict = {}
    for r in graph.get("rules") or []:
        kids = placed.setdefault(r.get("folder"), {})
        kid = kids.setdefault(r.get("segment"), {"kinds": [], "labels": []})
        if r.get("kind") and r["kind"] not in kid["kinds"]:
            kid["kinds"].append(r["kind"])
        if r.get("label") and r["label"] not in kid["labels"]:
            kid["labels"].append(r["label"])

    def node(key, rule, above, depth):
        seg = segments.get(key) or {}
        kinds = sorted(rule["kinds"], key=lambda k: _KIND_ORDER.get(k, 9))
        out = {"key": key, "namePattern": seg.get("namePattern") or key, "segmentType": seg.get("segmentType") or "",
               "kinds": kinds, "rules": rule["labels"], "artifactRole": seg.get("artifactRole") or "",
               "tokens": [{"name": t.get("tokenName"), "position": t.get("position"), "field": t.get("field")}
                          for t in sorted(tokens.get(key, []), key=lambda t: t.get("position") or 0)],
               "contentFields": content.get(key, []), "children": [], "repeat": key in above}
        if not out["repeat"] and depth < _TREE_DEPTH:
            out["children"] = children(key, above | {key}, depth + 1)
        return out

    def children(folder, above, depth):
        kids = placed.get(folder, {})
        order = sorted(kids, key=lambda k: (min((_KIND_ORDER.get(x, 9) for x in kids[k]["kinds"]), default=9), str(k)))
        return [node(k, kids[k], above, depth) for k in order]

    return {"key": ".", "namePattern": "(the top folder)", "children": children(".", {"."}, 0)}


def _mermaid_text(text: str) -> str:
    return (str(text).replace("&", "#amp;").replace('"', "#quot;").replace("<", "#lt;").replace(">", "#gt;"))


_EDGE = {"required": "==>", "allowed": "-->", "unchecked": "-.->"}


def specification_mermaid(tree: dict) -> str:
    """A flowchart of the tree: a thick arrow for a required segment, a plain one for an allowed one, a dotted one for
    one not checked; each arrow labelled with its kinds."""
    lines, ids = ["flowchart TD", '  n0["(the top folder)"]'], [0]

    def walk(node, parent_id):
        for kid in node["children"]:
            ids[0] += 1
            me = f"n{ids[0]}"
            label = kid["namePattern"] + (" (shown above)" if kid["repeat"] else "")
            lines.append(f'  {me}["{_mermaid_text(label)}"]')
            main = kid["kinds"][0] if kid["kinds"] else "allowed"
            lines.append(f'  {parent_id} {_EDGE.get(main, "-->")}|{_mermaid_text(" + ".join(kid["kinds"]) or "placed")}| {me}')
            walk(kid, me)

    walk(tree, "n0")
    return "\n".join(lines)


def specification_view(graph: dict) -> dict:
    spec = graph.get("specification") or {}
    layout, version = profile_and_version(spec.get("qualifiedName"))
    tree = specification_tree(graph)
    return {"guid": spec.get("guid"), "qualifiedName": spec.get("qualifiedName") or "",
            "displayName": spec.get("displayName") or spec.get("qualifiedName") or "",
            "description": spec.get("description") or "", "layout": layout,
            "version": spec.get("versionIdentifier") or version, "appliesTo": spec.get("appliesTo"),
            "extends": [dict(zip(("layout", "version"), profile_and_version(qn))) for qn in graph.get("extends") or []],
            "tree": tree, "mermaidGraph": specification_mermaid(tree),
            "counts": {k: len(graph.get(k) or []) for k in ("segments", "rules", "tokens", "fields", "content")}}


async def _specifications(reader: _Reader) -> tuple:
    """(rows, capped): every DataFolderLayoutSpecification this viewer may see, as {guid, qualifiedName, displayName,
    description, version}."""
    rows, seen = [], set()
    for page in range(_MAX_PAGES):
        batch = await reader.find(lambda: reader.explorer._async_get_elements(
            SPECIFICATION, start_from=page * _PAGE_SIZE, page_size=_PAGE_SIZE))
        fresh = [e for e in (batch if isinstance(batch, list) else []) if isinstance(e, dict)
                 and _is_a(e, SPECIFICATION) and e64.hdr(e).get("guid") not in seen]
        if not fresh:
            return rows, False
        for e in fresh:
            seen.add(e64.hdr(e).get("guid"))
            rows.append({**_brief(e), "version": e64.props(e).get("versionIdentifier") or ""})
    return rows, True


async def _open_specifications(url: Optional[str], server: Optional[str]) -> tuple:
    """(reader, absence): `_open`, and then whether this pyegeria and this platform have specifications."""
    reader, absence, _ = await _open(url, server)
    if absence:
        return None, absence
    if "read_spec" not in reader.parts:
        return None, _absent("not-read", NO_SPEC_PYEGERIA_WORDS)
    if reader.has_specifications is False:
        return None, _absent("no-specifications", NO_SPEC_MODEL_WORDS)
    return reader, None


def _layout_lister():
    """pyegeria's one list of layouts (6.3.19 and later), or None when this pyegeria doesn't have it."""
    try:
        from pyegeria.layout.listing import list_layouts
    except ImportError:
        list_layouts = None
    return list_layouts


@functools.lru_cache(maxsize=8)
def _listed(lister, rows: str) -> tuple:
    """The list for these published rows (as JSON). Remembered, because it reads every layout file, and those only change
    with pyegeria itself."""
    return tuple(lister(json.loads(rows)))


def layout_view(entry) -> dict:
    """One pyegeria LayoutEntry as the page reads it. `versions` are the published ones, oldest first."""
    return {"layout": entry.layout, "source": entry.source, "description": entry.description, "version": entry.version,
            "status": entry.status, "appliesTo": entry.applies_to, "checks": entry.checks, "extends": list(entry.extends),
            "error": entry.error, "versions": [dict(p) for p in entry.published]}


async def _published_layouts(url: Optional[str], server: Optional[str]) -> dict:
    """{state, words, capped, rows}: the published layouts this viewer may see. A failure is a state of its own, so that the
    layouts in files are still listed; an expired sign-in is raised, so that the page can renew it."""
    try:
        reader, absence = await _open_specifications(url, server)
        if absence:
            return {**absence, "capped": False, "rows": []}
        rows, capped = await _specifications(reader)
        if not rows and reader.couldnt_tell:
            return {**_absent("not-known", reader.couldnt_tell), "capped": False, "rows": []}
        return {"state": "read", "words": "", "capped": capped, "rows": rows}
    except HTTPException:                                  # the expired sign-in
        raise
    except Exception as exc:  # noqa: BLE001
        try:
            raise_egeria_http_error(exc, "list_layouts")
        except HTTPException as shown:
            if shown.status_code == 401:
                raise
            return {"state": "failed", "words": str(shown.detail), "capped": False, "rows": []}


# ── Routes ───────────────────────────────────────────────────────────────────────────────────────────────

@router.get("/api/tech-catalog/directory-layouts", responses=EGERIA_ERROR_RESPONSES)
async def list_directory_layouts(request: Request, response: Response, url: Optional[str] = Query(None),
                                 server: Optional[str] = Query(None), counts: bool = Query(True),
                                 fresh: bool = Query(False)):
    """With counts=false the rows come back at once with `useRead: null` (use not read yet); each layout's counts
    then come from /directory-layouts/{guid}/use. fresh=true skips the short-lived memory of how layouts are used."""
    try:
        started = time.perf_counter()
        reader, absence, known = await _open(url, server)
        opened = time.perf_counter()
        if absence:
            return {**absence, "items": None}

        async def page(start, size):
            return await reader.find(lambda: reader.schema._async_find_directory_layouts("*", start_from=start, page_size=size))

        found, capped = await _all_pages(page)
        if not found and not known:
            return _absent("not-known", reader.couldnt_tell or could_not_tell("failed"), items=None)

        async def row(st):
            item = {"guid": st.get("guid"), "qualifiedName": st.get("qualifiedName") or "",
                    "displayName": st.get("displayName") or st.get("qualifiedName") or st.get("guid"),
                    "description": st.get("description") or ""}
            if not counts:
                return {**item, **_USE_LOADING}
            try:
                use, read_at, remembered = await _cached_use(
                    reader, (_viewer(request), url, server, st["guid"]), st["guid"], fresh)
            except Exception as e:  # noqa: BLE001 -- one layout's links failing is "not read", never "0 folders"
                logger.warning(f"Directory layouts: links of {st.get('guid')} not read: {e}")
                return {**item, **_use_fields(None)}
            return {**item, **_use_fields(use, read_at, remembered)}

        items = await asyncio.gather(*(row(st) for st in found))
        server_timing(response, "list", started, opened, reader)
        return {"state": "read", "capped": capped,
                "items": sorted(items, key=lambda i: (i["displayName"] or "").lower())}
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise_egeria_http_error(exc, "list_directory_layouts")


@router.get("/api/tech-catalog/directory-layouts/{guid}/use", responses=EGERIA_ERROR_RESPONSES)
async def get_directory_layout_use(guid: str, request: Request, response: Response, url: Optional[str] = Query(None),
                                   server: Optional[str] = Query(None), fresh: bool = Query(False)):
    """One layout's use fields (what the list row shows), for filling in a list read with counts=false."""
    try:
        started = time.perf_counter()
        reader, absence, _ = await _open(url, server)
        opened = time.perf_counter()
        if absence:   # the row still ends in "not read" (useRead false), never stays "counting"
            return {"guid": guid, **absence, **_use_fields(None)}
        try:
            use, read_at, remembered = await _cached_use(reader, (_viewer(request), url, server, guid), guid, fresh)
        except Exception as e:  # noqa: BLE001 -- "not read", never "0 folders"
            logger.warning(f"Directory layouts: links of {guid} not read: {e}")
            use, read_at, remembered = None, None, False
        server_timing(response, "use", started, opened, reader)
        return {"guid": guid, "state": "read", **_use_fields(use, read_at, remembered)}
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise_egeria_http_error(exc, "get_directory_layout_use")


@router.get("/api/tech-catalog/directory-layouts/{guid}", responses=EGERIA_ERROR_RESPONSES)
async def get_directory_layout(guid: str, request: Request, response: Response, url: Optional[str] = Query(None),
                               server: Optional[str] = Query(None), fresh: bool = Query(False)):
    """fresh=true skips the short-lived memory of which rules and folders a layout has (the folders' findings are
    always read)."""
    try:
        started = time.perf_counter()
        reader, absence, _ = await _open(url, server)
        opened = time.perf_counter()
        if absence:
            return absence
        element = await reader.element(guid)
        if element is None or not _is_a(element, "DirectorySchemaType"):
            raise HTTPException(status_code=404, detail=f"No directory layout {guid!r} is visible to you. It may "
                                                        "not exist, or zone security may hide it.")
        layout = await reader.schema._async_get_directory_layout(guid)
        use, read_at, remembered = await _cached_use(reader, (_viewer(request), url, server, guid), guid, fresh)
        layout_qn = (layout.get("schemaType") or {}).get("qualifiedName")

        async def with_findings(index, folder):
            shown = {k: v for k, v in folder.items() if k not in ("parents", "parentsRead")}
            if index >= _MAX_FOLDERS_WITH_FINDINGS:
                return {**shown, "findings": {"status": "not-read"}}
            try:
                conformance, violations, reports, _ = await _folder_annotations(reader, folder["guid"])
                f = build_findings(layout_qn, conformance, violations, reports)
            except Exception as e:  # noqa: BLE001 -- shown as "not read" on the row, never as no violations
                logger.warning(f"Directory layouts: findings of folder {folder['guid']} not read: {e}")
                return {**shown, "findings": {"status": "not-read"}}
            latest = f["latest"] or {}
            # Violations over time: the checks before the latest, newest first (their counts are not recorded).
            earlier = [{"date": h["date"], "violationCount": h.get("violationCount")} for h in f.get("history") or []]
            return {**shown, "findings": {"status": f["status"], "score": latest.get("score"),
                                           "violationCount": latest.get("violationCount"),
                                           "uncheckedCount": latest.get("uncheckedCount"),
                                           "lastConfirmed": latest.get("lastConfirmed"), "earlier": earlier}}

        async def details(rule):
            async def full():
                try:
                    return await reader.element(rule["guid"])
                except Exception as e:  # noqa: BLE001 -- "couldn't read", never "not recorded"
                    logger.warning(f"Directory layouts: rule {rule['guid']} not read: {e}")
                    return None

            async def policies():
                try:   # GovernanceMechanism: end1 the policy, end2 the mechanism (this rule)
                    return [e for e in await reader.related(rule["guid"], "GovernanceMechanism", 2)]
                except Exception as e:  # noqa: BLE001
                    logger.warning(f"Directory layouts: policies of rule {rule['guid']} not read: {e}")
                    return None

            got_full, got_policies = await asyncio.gather(full(), policies())
            return {**rule, "details": rule_details(got_full, got_policies)}

        folders, rules = await asyncio.gather(
            asyncio.gather(*(with_findings(i, f) for i, f in enumerate(use["folders"]))),
            asyncio.gather(*(details(r) for r in use["rules"])))
        schema_el = await reader.dl.async_retrieve(
            reader.explorer, "schema-maker/schema-types/{schemaTypeGUID}/retrieve", schemaTypeGUID=guid) \
            if not element.get("mermaidGraph") else element
        server_timing(response, "detail", started, opened, reader)
        return {"state": "read", "guid": guid, "schemaType": layout.get("schemaType") or {},
                "segments": layout.get("segments") or [], "rules": list(rules), "private": use["private"],
                "shared": use["shared"], "folders": list(folders), "folderTotals": folder_totals(list(folders)),
                "useReadAt": read_at, "useRemembered": remembered,
                "mermaidGraph": (schema_el or {}).get("mermaidGraph") or ""}
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise_egeria_http_error(exc, "get_directory_layout")


@router.get("/api/tech-catalog/resource-explorer-layout-checks", responses=EGERIA_ERROR_RESPONSES)
async def list_resource_explorer_checks(request: Request, response: Response, url: Optional[str] = Query(None),
                                        server: Optional[str] = Query(None), fresh: bool = Query(False)):
    """The folders with a Resource Explorer layout check. A read that fails is an error, never an empty list."""
    try:
        started = time.perf_counter()
        reader, absence, _ = await _open(url, server)
        opened = time.perf_counter()
        if absence:
            return {**absence, "folders": None}
        found, _, _ = await _cached_use(reader, (_viewer(request), url, server, "resource-explorer"), "", fresh,
                                        _re_check_folders)
        server_timing(response, "resource-explorer-checks", started, opened, reader)
        return {"state": "read", **found}
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise_egeria_http_error(exc, "list_resource_explorer_checks")


@router.get("/api/tech-catalog/folders/{guid}/layout", responses=EGERIA_ERROR_RESPONSES)
async def get_folder_layout(guid: str, url: Optional[str] = Query(None), server: Optional[str] = Query(None)):
    try:
        reader, absence, known = await _open(url, server)
        if absence:
            return absence
        folder = await reader.element(guid)
        if folder is None:
            raise HTTPException(status_code=404, detail=f"No folder {guid!r} is visible to you. It may not exist, "
                                                        "or zone security may hide it.")
        (standards, no_layout), (conformance, violations, reports, capped) = await asyncio.gather(
            _standards(reader, guid), _folder_annotations(reader, guid))
        found = build_folder_findings(standards, conformance, violations, reports)
        if not (standards or conformance) and (reader.couldnt_tell or not known):
            return _absent("not-known", reader.couldnt_tell or could_not_tell("failed"))
        surveyed: dict = {}
        for section in found["sections"]:
            latest = section["findings"]["latest"]
            if latest is not None:
                key = latest.pop("surveyed")
                if key not in surveyed:
                    surveyed[key] = await _surveyed(reader, guid, key)
                latest["surveyOf"] = surveyed[key]
        checks, unread = re_checks(conformance)
        if unread:
            found["notes"].append(f"{unread} of Resource Explorer's own layout results here could not be read.")
        if capped:
            found["notes"].append("This folder has more findings than were read, so the history may be incomplete.")
        return {"state": "read", "folder": _folder_brief(folder), "layouts": found["sections"],
                # A rule whose layout could not be looked up is not a rule without one.
                "rulesWithoutLayout": [] if reader.couldnt_tell else no_layout, "couldntTell": reader.couldnt_tell,
                "earlierLayouts": found["earlierLayouts"], "resourceExplorerChecks": checks,
                "proposed": found["proposed"], "notes": found["notes"]}
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise_egeria_http_error(exc, "get_folder_layout")


@router.get("/api/tech-catalog/layouts", responses=EGERIA_ERROR_RESPONSES)
async def list_all_layouts(url: Optional[str] = Query(None), server: Optional[str] = Query(None)):
    """Every layout once, by name: those that come with pyegeria, and those published in Egeria that this viewer may see.
    `published` says how reading Egeria went, `files` whether this pyegeria can list its own layouts. An install's own layout
    files aren't read here: such a layout is listed once it is published."""
    published = await _published_layouts(url, server)
    rows = published.pop("rows")
    lister = _layout_lister()
    if lister is None:
        layouts = [{"layout": g["layout"], "source": None, "description": g["versions"][-1].get("description") or "",
                    "version": None, "status": None, "appliesTo": None, "extends": [], "error": None, "versions": g["versions"],
                    # pyegeria doesn't publish a layout that checks nothing; one it didn't name isn't known
                    "checks": True if g["versions"][0]["qualifiedName"].startswith(SPECIFICATION_QN_PREFIX) else None} for g in group_specifications(rows)]
        return {"files": {"state": "not-read", "words": NO_LIST_PYEGERIA_WORDS}, "published": published, "layouts": layouts}
    found = await asyncio.to_thread(_listed, lister, json.dumps(rows, sort_keys=True))
    return {"files": {"state": "read", "words": ""}, "published": published,
            "layouts": sorted((layout_view(e) for e in found), key=lambda x: x["layout"].lower())}


@router.get("/api/tech-catalog/layout-specifications", responses=EGERIA_ERROR_RESPONSES)
async def list_layout_specifications(response: Response, url: Optional[str] = Query(None),
                                     server: Optional[str] = Query(None)):
    """Every folder layout specification, grouped by layout, each layout's versions oldest first."""
    try:
        started = time.perf_counter()
        reader, absence = await _open_specifications(url, server)
        opened = time.perf_counter()
        if absence:
            return {**absence, "layouts": None}
        rows, capped = await _specifications(reader)
        if not rows and reader.couldnt_tell:
            return _absent("not-known", reader.couldnt_tell, layouts=None)
        server_timing(response, "specifications", started, opened, reader)
        return {"state": "read", "capped": capped, "layouts": group_specifications(rows)}
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise_egeria_http_error(exc, "list_layout_specifications")


@router.get("/api/tech-catalog/layout-specifications/{guid}/use", responses=EGERIA_ERROR_RESPONSES)
async def get_layout_specification_use(guid: str, request: Request, response: Response, url: Optional[str] = Query(None),
                                       server: Optional[str] = Query(None), fresh: bool = Query(False)):
    """One specification version's use fields, as /directory-layouts/{guid}/use gives a layout's: what the Folders tab
    lists. Its links not read is `useRead: false`, never "0 folders"."""
    try:
        started = time.perf_counter()
        reader, absence = await _open_specifications(url, server)
        opened = time.perf_counter()
        if absence:
            return {"guid": guid, **absence, **_use_fields(None)}
        try:
            use, read_at, remembered = await _cached_use(
                reader, (_viewer(request), url, server, "specification", guid), guid, fresh, _specification_use)
        except Exception as e:  # noqa: BLE001 -- "not read", never "0 folders"
            logger.warning(f"Directory layouts: links of specification {guid} not read: {e}")
            use, read_at, remembered = None, None, False
        server_timing(response, "specification-use", started, opened, reader)
        return {"guid": guid, "state": "read", **_use_fields(use, read_at, remembered)}
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise_egeria_http_error(exc, "get_layout_specification_use")


@router.get("/api/tech-catalog/layout-specifications/{guid}", responses=EGERIA_ERROR_RESPONSES)
async def get_layout_specification(guid: str, response: Response, url: Optional[str] = Query(None),
                                   server: Optional[str] = Query(None)):
    """One version of a layout: its tree and graph, and the layout-standard rules bound to it with their folders."""
    try:
        started = time.perf_counter()
        reader, absence = await _open_specifications(url, server)
        opened = time.perf_counter()
        if absence:
            return absence
        element = await reader.element(guid)
        if element is None or not _is_a(element, SPECIFICATION):
            raise HTTPException(status_code=404, detail=f"No folder layout specification {guid!r} is visible to you. "
                                                        "It may not exist, or zone security may hide it.")
        graph = await reader.parts["read_spec"](reader.explorer, guid)
        if graph is None:
            raise HTTPException(status_code=404, detail=f"No folder layout specification {guid!r} could be read.")

        async def with_folders(rule):
            try:
                found = await reader.related(e64.hdr(rule).get("guid"), "GovernedBy")
                folders = [_folder_brief(e) for e in _by_qn([e for e in found if _is_folder(e)])]
            except Exception as e:  # noqa: BLE001 -- "not read", never "no folders"
                logger.warning(f"Directory layouts: folders of rule {e64.hdr(rule).get('guid')} not read: {e}")
                folders = None
            return {**rule_view(rule), "folders": folders}

        rules = _by_qn([e for e in await reader.related(guid, DEFINITION, 2) if _is_a(e, "LayoutStandardRule")])
        bound = await asyncio.gather(*(with_folders(r) for r in rules))
        server_timing(response, "specification", started, opened, reader)
        return {"state": "read", **specification_view(graph), "rules": list(bound)}
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        raise_egeria_http_error(exc, "get_layout_specification")
