"""
SPDX-License-Identifier: Apache-2.0
Copyright Contributors to the ODPi Egeria project.

Bootstrap monitor — detects when the Egeria repository has been reset
(a redeploy, a manual DB drop, DEMO_MODE's own scheduled reset) and
automatically re-runs the Dr.Egeria documents that seed each portal
feature's reference data, since the Egeria repository itself has no
"was this reset" signal of its own.

Detection: `homeMetadataCollectionId` does NOT change across a reset
(confirmed live 2026-08-18 against a real reset) — the only reliable
signal is a "canary" element per bootstrap family going missing. Every
Dr.Egeria doc this module re-runs is upsert-safe, so healing is always
correct, never a duplication risk.

States
------
  reinitializing   True while a heal pass is actively re-running docs for
                   at least one family — the frontend banner shows during
                   this window.
  families         Per-family last-known presence + heal outcome, for the
                   status endpoint / a future admin view.

Mirrors obsidian_lock_handler.py / jupyter_lock_handler.py / demo_reset_handler.py's
own start_scheduler()/stop_scheduler() background-task shape (same
asyncio.Lock + module-level state pattern) so this fits the existing
lifespan wiring in pyegeria_handler.py without introducing a new convention.
"""

from egeria_auth import service_password  # PO-45: no built-in service password
import asyncio
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from loguru import logger

router = APIRouter(prefix="/api/bootstrap", tags=["bootstrap-monitor"])

# ── Bootstrap family registry ────────────────────────────────────────────────
# Empty now -- the two families this used to hardcode (local-dashboards,
# overview-governance-metrics) were migrated to _batch.json manifests
# (see bootstrap_batches.py's _EXTRA_BATCH_ROOTS for the latter, which lives
# alongside the handler code rather than under dr-egeria-inbox) with
# "defaultEnabled": true, so they keep auto-healing out of the box via
# _dynamic_families() below with no seed file needed, while also being
# visible/toggleable in the admin panel's Data Initialization tab.
#
# The dr-egeria help Glossary is deliberately not a batch: the owner (2026-11-12) does not want the
# large help glossary loaded in this dev environment.
BOOTSTRAP_FAMILIES = []

_CHECK_INTERVAL = int(os.environ.get("BOOTSTRAP_CHECK_INTERVAL_SECONDS", "600"))  # 10 min
# 900s (15 min), was 300s -- the Design Patterns batch's poim-pattern-links.md
# (~1,058 relationship-link commands per the design-patterns/README) reliably
# exceeded the old 300s cap (confirmed live, 2026-08-28), and every timeout
# used to leave the dr_egeria subprocess orphaned and running (see the
# _active_procs comment on _heal_family) -- that half of the bug is fixed
# now regardless of this value, but a heal that can never actually finish in
# time would still never successfully clear this family's canary and would
# just retry-and-give-up every _CHECK_INTERVAL forever. Generous headroom is
# safe here: every doc this module re-runs is upsert-safe, so a longer wait
# never risks anything, it only avoids giving up on genuinely slow (not
# stuck) large batches.
_DR_EGERIA_TIMEOUT = int(os.environ.get("BOOTSTRAP_HEAL_TIMEOUT_SECONDS", "900"))
# Per-family canary-presence check timeout (2026-09-03 incident fix -- see
# _canary_present's docstring). Deliberately much shorter than
# _DR_EGERIA_TIMEOUT: this guards a "cheap point lookup", not actual healing
# work, and start_scheduler() awaits check_and_heal_all() (which calls this
# once per family, serially) directly from the app's lifespan -- an
# unbounded or over-generous value here blocks the whole app's startup for
# as long as Egeria stays slow, times number of families.
_CANARY_CHECK_TIMEOUT = int(os.environ.get("BOOTSTRAP_CANARY_TIMEOUT_SECONDS", "15"))
# A canary lookup asks for a page of 25, not 1. Egeria 8840035f (2026-11-12) answers a find with
# pageSize 1 with "No elements found" even when a match exists (the page limit is applied before the
# displayName condition), so a one-result lookup read a present canary as missing and the monitor
# re-healed OpenLineage Events every pass. Presence only needs len(results) > 0.
_CANARY_PAGE_SIZE = 25
# Startup fast-retry window -- see start_scheduler()'s docstring comment.
_STARTUP_RETRY_INTERVAL = int(os.environ.get("BOOTSTRAP_STARTUP_RETRY_SECONDS", "20"))
_STARTUP_RETRY_WINDOW = int(os.environ.get("BOOTSTRAP_STARTUP_RETRY_WINDOW_SECONDS", "300"))  # 5 min

_mu = asyncio.Lock()
_state: dict = {
    "reinitializing": False,
    "lastCheckAt": None,
    "message": None,
    "families": {f["name"]: {"present": None, "lastHealedAt": None, "lastHealResult": None} for f in BOOTSTRAP_FAMILIES},
}
_scheduler_task: Optional[asyncio.Task] = None


def _now_iso() -> str:
    return datetime.utcnow().isoformat()


async def _canary_present(family: dict) -> tuple[bool, bool]:
    """Cheap bounded point lookup -- one Egeria find, pageSize=_CANARY_PAGE_SIZE (25, not 1: Egeria
    8840035f answers pageSize 1 with "No elements found" when a match exists; see the constant). Returns
    (present, reachable). `present` fails open to True on any error
    (connection failure isn't evidence of a reset -- don't trigger a heal
    pass just because Egeria was briefly unreachable); `reachable` tells
    the caller whether that True actually means "confirmed present" or
    "couldn't check" -- see start_scheduler()'s fast-retry-on-startup use
    of this distinction.

    Timeout added 2026-09-03 (incident: a degraded Egeria -- repeated 401s
    from the metadata-expert search endpoint -- left this call relying on
    pyegeria/httpx's own default timeouts, which were generous enough that
    check_and_heal_all()'s serial per-family loop took several minutes end
    to end. Since start_scheduler() awaits that loop directly from
    pyegeria_handler.py's lifespan, the whole app's ASGI startup was blocked
    for those several minutes -- not infinite, but indistinguishable from a
    hang from the outside, and it got worse every time a redeploy restarted
    the in-progress attempt from scratch. Bounding each individual family's
    check keeps the worst case at _CANARY_CHECK_TIMEOUT seconds no matter
    how degraded Egeria is or how many families exist, and does NOT touch
    _heal_family's own separate, deliberately generous _DR_EGERIA_TIMEOUT --
    that one guards actual healing work, which is allowed to take longer.
    """
    try:
        from pyegeria import MetadataExpert
        import pyegeria
        from egeria_auth import async_apply_token
        pyegeria.enable_ssl_check = False
        pyegeria.disable_ssl_warnings = True
        url    = os.environ.get("EGERIA_PLATFORM_URL",  "https://localhost:9443")
        server = os.environ.get("EGERIA_VIEW_SERVER",   "qs-view-server")
        user   = os.environ.get("EGERIA_USER",          "erinoverview")
        pwd    = service_password()
        mgr = MetadataExpert(view_server=server, platform_url=url, user_id=user, user_pwd=pwd)

        async def _do_check():
            await async_apply_token(mgr)
            body = {
                "class": "FindRequestBody", "metadataElementTypeName": family["canary_type"],
                "searchProperties": {
                    "class": "SearchProperties", "matchCriteria": "ALL",
                    "conditions": [{"property": family.get("canary_property") or "displayName", "operator": "EQ",
                                     "value": {"class": "PrimitiveTypePropertyValue", "typeName": "string",
                                               "primitiveValue": family["canary_name"]}}],
                },
                "limitResultsByStatus": ["ACTIVE"], "graphQueryDepth": 0, "startFrom": 0, "pageSize": _CANARY_PAGE_SIZE,
            }
            els = await mgr._async_find_metadata_elements(body)
            await mgr._async_close_session()
            return els

        els = await asyncio.wait_for(_do_check(), timeout=_CANARY_CHECK_TIMEOUT)
        return isinstance(els, list) and len(els) > 0, True
    except asyncio.TimeoutError:
        logger.warning(
            f"bootstrap monitor: canary check for {family['name']} timed out "
            f"after {_CANARY_CHECK_TIMEOUT}s -- Egeria is likely slow/degraded"
        )
        return True, False
    except Exception as exc:  # noqa: BLE001
        logger.debug(f"bootstrap monitor: canary check failed for {family['name']}: {exc}")
        return True, False


# Subprocesses currently in flight, so stop_scheduler() (app shutdown/reload)
# and the timeout/cancellation paths below can actually terminate them.
#
# BUG (found 2026-08-28, Design Patterns batch): a heal's `dr_egeria
# --process <file>` subprocess was never killed on either a timeout or a
# cancelled heal task -- asyncio.wait_for()'s TimeoutError just abandons the
# await, and cancelling _scheduler_task (stop_scheduler(), called on every
# app reload/restart) only unwinds the Python coroutine, neither of which
# sends any signal to the actual OS child process. The orphaned `dr_egeria`
# process keeps running to completion on its own, invisible to this module's
# state. Confirmed live: `poim-pattern-links.md` (22k lines) reliably
# exceeds the 300s default _DR_EGERIA_TIMEOUT, so every heal attempt against
# it timed out and orphaned a process; a `docker cp` reload during that
# window (this session ran several while investigating something unrelated)
# then restarted the scheduler, found the canary still missing (the orphan
# hadn't finished), and started a SECOND heal -- two concurrent
# `dr_egeria --process poim-pattern-links.md` runs against the same file,
# each creating its own duplicate DesignPattern elements instead of one run
# upserting cleanly. See cleanup notes in PYEGERIA... (this repo's) git log
# for the one-off dedup this caused.
_active_procs: set = set()


# ── dr_egeria exit codes and per-family back-off (2026-12-10) ────────────────
# pyegeria #676 makes `dr_egeria` exit non-zero when a command fails; before it, every run exited 0.
# Its codes: 0 all succeeded; 1 some commands failed or never ran; 2 input not found/unreadable;
# 3 no Dr.Egeria command in the file; 4 the run could not complete (sign-in, connection, batch).
# 1 and 3 are about that one file, so the heal records it and carries on with the family; 2 and 4
# (and any code it does not know, and every non-zero notebook exit) are about the environment, so
# going on would only repeat them, and the family stops. Before this, any non-zero exit stopped the
# family, and the monitor re-healed every _CHECK_INTERVAL with no back-off -- with #676 a single
# failing command would have re-run the family's earlier files (and added their journal notes)
# every 10 minutes forever.
_DR_EGERIA_EXIT_WORDS = {
    1: "some commands failed or never ran",
    2: "the input was not found or could not be read",
    3: "the file holds no Dr.Egeria command",
    4: "the run could not complete (sign-in, connection or batch failure)",
}
# A family whose heal ends without its canary waits twice as long each time, up to this cap; a
# pass that brings the canary back resets it. After _HEAL_MAX_STALLED_PASSES passes in a row that
# fail the same way, healing stops and the family shows "needs attention" until its canary is
# back (a manual run from the Data Initialization page, say).
_HEAL_BACKOFF_CAP = int(os.environ.get("BOOTSTRAP_HEAL_BACKOFF_CAP_SECONDS", str(6 * 3600)))
_HEAL_MAX_STALLED_PASSES = int(os.environ.get("BOOTSTRAP_HEAL_MAX_STALLED_PASSES", "4"))


def _is_dr_egeria_doc(doc) -> bool:
    return Path(doc).suffix.lower() == ".md"


def _exit_action(doc, code) -> str:
    """"ok", "continue" (dr_egeria 1 or 3: this file only) or "stop" (anything else non-zero)."""
    if code == 0:
        return "ok"
    if _is_dr_egeria_doc(doc) and code in (1, 3):
        return "continue"
    return "stop"


def _exit_words(doc, code) -> str:
    if _is_dr_egeria_doc(doc) and code in _DR_EGERIA_EXIT_WORDS:
        return f"exit {code}: {_DR_EGERIA_EXIT_WORDS[code]}"
    return f"exit {code}"


class _HealResult(str):
    """A heal pass's outcome. Still a string -- lastHealResult is read as one by the status endpoint
    and bin/egeria_upgrade_reset.py -- carrying the files that failed and whether the family stopped."""

    def __new__(cls, text, failed_files=(), stopped=False):
        obj = super().__new__(cls, text)
        obj.failed_files = list(failed_files)
        obj.stopped = stopped
        return obj


def _clock() -> float:
    """Wall-clock seconds; patched in tests."""
    return time.time()


def _iso_at(seconds: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(seconds))


def _heal_blocked(fam: dict) -> Optional[str]:
    """Why a family with a missing canary is not healed this pass, or None when it is due."""
    if fam.get("healState") == "needs attention":
        return "needs attention"
    nxt = fam.get("nextHealAt")
    if nxt is not None and _clock() < nxt:
        return f"backing off until {_iso_at(nxt)}Z"
    return None


def _canary_back(fam: dict) -> None:
    """The canary is present (confirmed, not fail-open): clear any back-off."""
    for key in ("failedPasses", "stalledPasses", "lastFailKey", "nextHealAt", "nextHealAtIso"):
        fam.pop(key, None)
    if fam.get("healState") in ("backing off", "needs attention", "canary not re-checked"):
        fam["healState"] = "healed"
        fam["healDetail"] = "the canary is back"


def _after_heal(fam: dict, result: str, canary_back: Optional[bool]) -> None:
    """Record a heal pass's outcome and set the family's back-off.

    canary_back: the canary re-checked straight after the heal -- True/False, or None when Egeria
    could not be reached for the re-check (then nothing is concluded and the next pass heals again)."""
    failed = list(getattr(result, "failed_files", []))
    fam["failedFiles"] = failed
    if str(result).startswith("skipped"):
        return  # a manual run had the batch; that run's own outcome is on the page
    if canary_back is True:
        _canary_back(fam)
        fam["healState"] = "healed with failures" if failed else "healed"
        fam["healDetail"] = (f"{len(failed)} file{'s' if len(failed) != 1 else ''} failed: {', '.join(failed)}"
                             if failed else "the canary is back")
        return
    if canary_back is None:
        fam["healState"] = "canary not re-checked"
        fam["healDetail"] = f"{result}; Egeria did not answer the re-check, so the next pass decides"
        return
    passes = fam.get("failedPasses", 0) + 1
    key = "|".join(sorted(failed)) + ("|stopped:" + str(result) if getattr(result, "stopped", False) else "")
    stalled = fam.get("stalledPasses", 0) + 1 if fam.get("lastFailKey") == key else 1
    wait = min(_CHECK_INTERVAL * 2 ** passes, _HEAL_BACKOFF_CAP)
    fam.update({"failedPasses": passes, "stalledPasses": stalled, "lastFailKey": key})
    if stalled >= _HEAL_MAX_STALLED_PASSES:
        fam.pop("nextHealAt", None)
        fam.pop("nextHealAtIso", None)
        fam["healState"] = "needs attention"
        fam["healDetail"] = (f"{stalled} heal passes in a row ended the same way, without the canary "
                             f"({result}); auto-heal has stopped for this family until its canary is back")
        return
    fam["nextHealAt"] = _clock() + wait
    fam["nextHealAtIso"] = _iso_at(fam["nextHealAt"]) + "Z"
    fam["healState"] = "backing off"
    fam["healDetail"] = f"the heal ended without the canary ({result}); next try in {wait // 60} min"


def heal_status(family_name: str) -> Optional[dict]:
    """A family's auto-heal state for the admin page (sync: a plain read, no awaits)."""
    fam = _state["families"].get(family_name)
    if not fam or not fam.get("healState"):
        return None
    return {k: fam.get(k) for k in ("healState", "healDetail", "failedFiles", "nextHealAtIso",
                                    "lastHealedAt", "lastHealResult", "present")}


async def _manual_step_state(step: dict) -> dict:
    """One manual step's state, read-only: look the step's element up by qualifiedName and read
    one of its additionalProperties. `done` when the property is set, `pending` when the element
    is there without it, `not checked` (with the reason) when the lookup could not answer -- an
    unanswered lookup is never reported as pending or done."""
    base = {"id": step.get("id"), "description": step.get("description"), "how": step.get("how")}
    etype, qn, prop = step.get("type"), step.get("qualifiedName"), step.get("doneProperty")
    if not (etype and qn and prop):
        return {**base, "state": "not checked", "detail": "the step's manifest entry has no type, qualifiedName or doneProperty"}
    try:
        from pyegeria import MetadataExpert
        import pyegeria
        from egeria_auth import async_apply_token
        pyegeria.enable_ssl_check = False
        pyegeria.disable_ssl_warnings = True
        mgr = MetadataExpert(view_server=os.environ.get("EGERIA_VIEW_SERVER", "qs-view-server"),
                             platform_url=os.environ.get("EGERIA_PLATFORM_URL", "https://localhost:9443"),
                             user_id=os.environ.get("EGERIA_USER", "erinoverview"),
                             user_pwd=service_password())

        async def _do():
            await async_apply_token(mgr)
            body = {
                "class": "FindRequestBody", "metadataElementTypeName": etype,
                "searchProperties": {
                    "class": "SearchProperties", "matchCriteria": "ALL",
                    "conditions": [{"property": "qualifiedName", "operator": "EQ",
                                     "value": {"class": "PrimitiveTypePropertyValue", "typeName": "string",
                                               "primitiveValue": qn}}],
                },
                "limitResultsByStatus": ["ACTIVE"], "graphQueryDepth": 0, "startFrom": 0, "pageSize": _CANARY_PAGE_SIZE,
            }
            els = await mgr._async_find_metadata_elements(body)
            await mgr._async_close_session()
            return els

        els = await asyncio.wait_for(_do(), timeout=_CANARY_CHECK_TIMEOUT)
    except Exception as exc:  # noqa: BLE001
        return {**base, "state": "not checked", "detail": f"lookup of {qn} failed: {type(exc).__name__}"}
    return _manual_step_from_elements(step, base, els)


def _additional_properties(el) -> Optional[dict]:
    """An element's additionalProperties as a flat {key: value} dict, or None when the element's
    shape is not one this reader recognises.

    find_metadata_elements returns raw OpenMetadataElements: the map sits at
    elementProperties.propertyValueMap.additionalProperties as a
    MapTypePropertyValue, each value at mapValues.propertyValueMap.<key>.primitiveValue.
    A flat {"properties": {"additionalProperties": {...}}} element (pyegeria's
    reshaped output) is read as a fallback. A recognised element without the map
    is an empty dict (nothing set yet); anything else is None, so the caller can
    say "not checked" instead of guessing "pending"."""
    if not isinstance(el, dict):
        return None
    pvm = (el.get("elementProperties") or {}).get("propertyValueMap") if isinstance(el.get("elementProperties"), dict) else None
    if isinstance(pvm, dict):
        raw = pvm.get("additionalProperties")
        if raw is None:
            return {}
        entries = (raw.get("mapValues") or {}).get("propertyValueMap") if isinstance(raw, dict) and isinstance(raw.get("mapValues"), dict) else None
        if not isinstance(entries, dict):
            return None
        return {k: (v.get("primitiveValue") if isinstance(v, dict) else v) for k, v in entries.items()}
    props = el.get("properties")
    if isinstance(props, dict):
        flat = props.get("additionalProperties")
        if flat is None:
            return {}
        return flat if isinstance(flat, dict) else None
    return None


def _manual_step_from_elements(step: dict, base: dict, els) -> dict:
    """The state from a find result (split out so it is testable without Egeria)."""
    qn, prop = step.get("qualifiedName"), step.get("doneProperty")
    if not isinstance(els, list) or not els:
        return {**base, "state": "not checked", "detail": f"{qn} was not found, so the step cannot apply yet"}
    additional = _additional_properties(els[0])
    if additional is None:
        return {**base, "state": "not checked",
                "detail": f"{qn} was found, but in an unrecognised element shape, so {prop} could not be read"}
    if additional.get(prop):
        detail = f"{prop} = {additional.get(prop)}"
        for extra in step.get("reportProperties") or []:
            if additional.get(extra) not in (None, ""):
                detail += f"; {extra} = {additional.get(extra)}"
        return {**base, "state": "done", "detail": detail}
    return {**base, "state": "pending", "detail": step.get("pendingText") or f"{qn} has no {prop} yet"}


async def _kill_proc(proc) -> None:
    try:
        proc.kill()
        await proc.wait()
    except ProcessLookupError:
        pass  # already exited
    except Exception as exc:  # noqa: BLE001
        logger.debug(f"bootstrap monitor: error killing orphaned dr_egeria process: {exc}")


async def _heal_family(family: dict, seen: Optional[set] = None) -> str:
    """Re-run every doc in this family's list, in order, via `dr_egeria
    --process`. A Dr.Egeria doc that exits 1 or 3 (some commands failed;
    no commands) is recorded and the family carries on; any other failure
    stops it (later docs typically depend on earlier ones' output, and an
    environment problem would only repeat) -- see _exit_action. Every doc
    is upsert-safe, so re-running is always the correct fix.

    `seen` (resolved paths) is shared across the families healed in one
    check_and_heal_all pass, so a doc two families both reach runs once."""
    if seen is None:
        seen = set()
    batch_id = family.get("batch_id")
    if batch_id:
        holder = _bb_claim(batch_id)
        if holder is not None:
            # A manual run already has it; the next check will see whether
            # that run brought the canary back.
            logger.info(f"bootstrap monitor: {family['name']} -- {holder} run in progress, not healing this pass")
            return f"skipped: {holder} run in progress"
    try:
        return await _heal_family_docs(family, seen, batch_id)
    finally:
        if batch_id:
            _bb_call("release_batch", batch_id)


def _bb_claim(batch_id: str) -> Optional[str]:
    """Claim a batch for auto-heal. Returns the holder's source if a run
    already owns it, else None. If the bookkeeping isn't available, heal
    anyway, as before this guard existed."""
    try:
        import bootstrap_batches as bb
        return bb.claim_batch(batch_id, "auto-heal")
    except Exception as exc:  # noqa: BLE001
        logger.debug(f"bootstrap monitor: claim_batch failed: {exc}")
        return None


def _bb_call(name: str, *args, **kwargs) -> None:
    """Call a bootstrap_batches progress/ledger helper; never let a
    bookkeeping problem fail a heal."""
    try:
        import bootstrap_batches as bb
        getattr(bb, name)(*args, **kwargs)
    except Exception as exc:  # noqa: BLE001
        logger.debug(f"bootstrap monitor: {name} failed: {exc}")


async def _heal_family_docs(family: dict, seen: set, batch_id: Optional[str]) -> str:
    total = len(family["docs"])
    failed: list = []
    for index, doc in enumerate(family["docs"], start=1):
        if batch_id:
            _bb_call("set_progress", batch_id, Path(doc).name, index, total, source="auto-heal")
        if not Path(doc).exists():
            logger.warning(f"bootstrap monitor: {family['name']} doc missing, skipping: {doc}")
            continue
        real = Path(doc).resolve()
        if real in seen:
            logger.info(f"bootstrap monitor: {family['name']} -- {Path(doc).name} already ran this pass, skipping")
            continue
        seen.add(real)
        proc = None
        try:
            argv, cwd, env = _run_command(doc, family.get("userids", {}).get(doc))
            proc = await asyncio.create_subprocess_exec(
                *argv, cwd=cwd, env=env,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
            )
            _active_procs.add(proc)
            stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=_DR_EGERIA_TIMEOUT)
            action = _exit_action(doc, proc.returncode)
            if action != "ok":
                tail = stdout.decode(errors="replace")[-800:] if stdout else ""
                why = _exit_words(doc, proc.returncode)
                failed.append(Path(doc).name)
                _bb_call("record_result", Path(doc), "failed", f"auto-heal {why}: {tail}", source="auto-heal")
                if action == "stop":
                    logger.error(f"bootstrap monitor: heal of {family['name']} stopped on {doc} ({why}): {tail}")
                    return _HealResult(f"stopped on {Path(doc).name} ({why})", failed, stopped=True)
                logger.warning(f"bootstrap monitor: {family['name']} -- {Path(doc).name}: {why}; "
                               f"carrying on with the family: {tail}")
                continue
            _record_run(doc)
            logger.info(f"bootstrap monitor: healed {family['name']} via {Path(doc).name}")
        except asyncio.TimeoutError:
            logger.error(f"bootstrap monitor: heal timed out for {family['name']} on {doc} -- killing it "
                         f"(was previously left running orphaned; see _active_procs comment above)")
            if proc is not None:
                await _kill_proc(proc)
            _bb_call("record_result", Path(doc), "failed", f"auto-heal timed out after {_DR_EGERIA_TIMEOUT}s",
                     source="auto-heal")
            return _HealResult(f"timed out on {Path(doc).name}", failed + [Path(doc).name], stopped=True)
        except asyncio.CancelledError:
            # App shutdown/reload mid-heal (stop_scheduler()) -- kill the
            # child before letting the cancellation propagate, same reason
            # as the timeout branch above.
            if proc is not None:
                await _kill_proc(proc)
            raise
        except Exception as exc:  # noqa: BLE001
            logger.error(f"bootstrap monitor: heal error for {family['name']} on {doc}: {exc}")
            _bb_call("record_result", Path(doc), "failed", f"auto-heal error: {exc}", source="auto-heal")
            return _HealResult(f"error on {Path(doc).name}: {exc}", failed + [Path(doc).name], stopped=True)
        finally:
            if proc is not None:
                _active_procs.discard(proc)
    if failed:
        return _HealResult(f"healed, {len(failed)} file{'s' if len(failed) != 1 else ''} failed: {', '.join(failed)}",
                           failed)
    return _HealResult("ok")


def _run_command(doc: str, userid: Optional[str]) -> tuple[list[str], Optional[str], Optional[dict]]:
    """bootstrap_batches.run_command -- (argv, cwd, env): dr_egeria for a
    Dr.Egeria document, `jupyter nbconvert --execute` for a notebook, with
    the run-as identity from the batch's manifest -- or the plain
    default-identity dr_egeria command if that module isn't importable (the
    hardcoded BOOTSTRAP_FAMILIES path must keep working)."""
    try:
        import bootstrap_batches as bb
        return bb.run_command(Path(doc), userid)
    except Exception:  # noqa: BLE001
        return ["dr_egeria", "--process", doc], None, None


def _record_run(doc: str) -> None:
    """Note a successful heal of `doc` in bootstrap_batches' run ledger
    (advisory -- see that module). Never lets a ledger problem fail a heal."""
    try:
        import bootstrap_batches as bb
        bb.record_run(Path(doc), source="auto-heal")
    except Exception as exc:  # noqa: BLE001
        logger.debug(f"bootstrap monitor: could not record run of {doc}: {exc}")


def _dynamic_families() -> list[dict]:
    """Admin-selected bootstrap batches (see bootstrap_batches.py / the
    admin panel's Data Initialization tab) that also declare a `canary` in
    their folder's _batch.json manifest -- those get the same auto-heal
    treatment as the hardcoded BOOTSTRAP_FAMILIES above, just discovered at
    runtime instead of hand-registered. A batch with no canary is
    manual/run-on-demand only (see bootstrap_admin_handler.py) -- it's
    never auto-healed, since there's no signal to detect it went missing."""
    try:
        import bootstrap_batches as bb
    except Exception as exc:  # noqa: BLE001
        logger.debug(f"bootstrap monitor: bootstrap_batches unavailable: {exc}")
        return []
    families = []
    for batch in bb.enabled_batches():
        canary = batch.get("canary")
        if not canary or not canary.get("type") or not canary.get("name"):
            continue
        families.append({
            "name":        f"batch:{batch['id']}",
            "batch_id":    batch["id"],
            "canary_type": canary["type"],
            "canary_name": canary["name"],
            # A name people can change needs another property, or the batch would run again after a rename.
            "canary_property": canary.get("property") or "displayName",
            "blocked":     batch.get("blocked"),
            "manual_steps": batch.get("manualSteps") or [],
            "docs":        [str(Path(batch["path"]) / f) for f in batch["files"]],
            "userids":     {str(Path(batch["path"]) / f): u for f, u in batch.get("userids", {}).items()},
        })
    return families


async def check_and_heal_all() -> bool:
    """Check every family's canary; heal (re-run its docs) any that's
    missing. Safe to call repeatedly -- a present canary is a fast no-op.
    Returns True if ANY canary check couldn't actually reach Egeria this
    pass (as opposed to reaching it and confirming presence) -- used by
    start_scheduler()'s startup fast-retry window."""
    all_families = BOOTSTRAP_FAMILIES + _dynamic_families()

    async with _mu:
        for family in all_families:
            _state["families"].setdefault(
                family["name"], {"present": None, "lastHealedAt": None, "lastHealResult": None}
            )

    # Concurrent, not serial (2026-09-03 incident fix) -- each check is
    # already individually bounded by _CANARY_CHECK_TIMEOUT, but a serial
    # loop's *total* worst case still scales with family count (13 families
    # * 15s = ~3 min even bounded). start_scheduler() awaits this whole
    # function directly from the app's lifespan, so this phase's wall-clock
    # is what actually gates app startup -- running the checks concurrently
    # caps the whole phase at ~_CANARY_CHECK_TIMEOUT regardless of how many
    # families exist. Safe to parallelize: each check is read-only against
    # Egeria (a single bounded find), independent per family, and its own
    # state write below is serialized through _mu like everywhere else.
    results = await asyncio.gather(*(_canary_present(family) for family in all_families))

    any_unreachable = False
    to_heal = []
    for family, (present, reachable) in zip(all_families, results):
        if not reachable:
            any_unreachable = True
        async with _mu:
            fam = _state["families"][family["name"]]
            fam["present"] = present
            if present and reachable:
                _canary_back(fam)
            blocked = None if present else family.get("blocked") or _heal_blocked(fam)
            if not present and family.get("blocked"):
                fam["healState"], fam["healDetail"] = "needs attention", family["blocked"]
        if not present:
            if blocked:
                logger.info(f"bootstrap monitor: {family['name']} canary missing, not healing this pass: {blocked}")
                continue
            to_heal.append(family)

    async with _mu:
        _state["lastCheckAt"] = _now_iso()

    if not to_heal:
        await _record_manual_steps(all_families)
        return any_unreachable

    async with _mu:
        _state["reinitializing"] = True
        _state["message"] = "Reinitializing Portal — re-seeding " + ", ".join(f["name"] for f in to_heal)
    logger.info(f"bootstrap monitor: healing {[f['name'] for f in to_heal]} (canary not found in the first {_CANARY_PAGE_SIZE})")

    seen: set = set()
    queued = [f["batch_id"] for f in to_heal if f.get("batch_id")]
    _bb_call("set_queued", queued, source="auto-heal")
    try:
        for family in to_heal:
            result = await _heal_family(family, seen)
            async with _mu:
                _state["families"][family["name"]]["lastHealedAt"] = _now_iso()
                _state["families"][family["name"]]["lastHealResult"] = result
            # Re-check straight away: a heal that ends without the canary backs the family off.
            back, reachable = await _canary_present(family)
            async with _mu:
                _after_heal(_state["families"][family["name"]], result, back if reachable else None)
    finally:
        _bb_call("clear_queued", queued)  # a crash/cancel mustn't leave batches showing "queued"
        async with _mu:
            _state["reinitializing"] = False
            _state["message"] = None

    await _record_manual_steps(all_families)
    return any_unreachable


async def _record_manual_steps(families: list[dict]) -> None:
    """Record each present family's manual steps (done / pending / not checked) in the status.
    A family whose canary is missing reports its steps as not checked: the batch has not run."""
    for family in families:
        steps = family.get("manual_steps") or []
        if not steps:
            continue
        async with _mu:
            present = _state["families"].get(family["name"], {}).get("present")
        if present is False and not _state["families"][family["name"]].get("lastHealResult"):
            states = [{"id": st.get("id"), "description": st.get("description"), "how": st.get("how"),
                       "state": "not checked", "detail": "the batch has not run yet"} for st in steps]
        else:
            states = list(await asyncio.gather(*(_manual_step_state(st) for st in steps)))
        async with _mu:
            _state["families"][family["name"]]["manualSteps"] = states


_startup_deadline: Optional[float] = None  # time.monotonic() cutoff; None once settled


async def start_scheduler() -> None:
    global _scheduler_task, _startup_deadline
    # Run one check immediately at startup (covers the redeploy case, where
    # the process restarts right alongside the reset) rather than waiting
    # a full interval before the first check.
    #
    # egeria-quickstart.yaml's pyegeria-web `depends_on: egeria-main` has no
    # `condition:` (defaults to service_started, not service_healthy), so on
    # a full stack cold-start this container routinely starts running before
    # Egeria is actually reachable -- this first check fails open (see
    # _canary_present) and effectively no-ops. Rather than then waiting the
    # full _CHECK_INTERVAL (10 min default) for the next real attempt, open
    # a short fast-retry window: if this first check couldn't reach Egeria
    # at all, _monitor_loop below retries every BOOTSTRAP_STARTUP_RETRY_SECONDS
    # until either it succeeds or BOOTSTRAP_STARTUP_RETRY_WINDOW_SECONDS
    # elapses, then settles into the normal cadence for good -- a LATER,
    # separate outage does not reopen this window and gets the same gentle
    # periodic cadence as any other transient unreachability. Fast-retrying
    # forever on a genuine extended outage would just hammer Egeria for no
    # benefit.
    #
    # The first check runs inside the background task, NOT awaited here
    # (2026-10-19 incident): when Egeria is reachable but its store was just
    # reset, check_and_heal_all() goes on to re-seed every missing family
    # serially -- ~30 min -- and awaiting that from the lifespan kept the
    # whole Portal answering 503 until it finished. Bounding the canary
    # checks (2026-09-03) never covered the healing that follows them.
    _startup_deadline = time.monotonic() + _STARTUP_RETRY_WINDOW
    _scheduler_task = asyncio.create_task(_startup_then_monitor())
    logger.info(f"bootstrap monitor scheduler started (interval={_CHECK_INTERVAL}s)")


async def _startup_then_monitor() -> None:
    global _startup_deadline
    try:
        unreachable = await check_and_heal_all()
    except Exception as exc:  # noqa: BLE001
        logger.error(f"bootstrap monitor: startup check failed: {exc}")
        unreachable = True
    if not unreachable:
        _startup_deadline = None  # already reachable on the very first try -- no fast-retry needed
    else:
        logger.info(
            f"bootstrap monitor: Egeria not reachable yet -- fast-retrying every "
            f"{_STARTUP_RETRY_INTERVAL}s for up to {_STARTUP_RETRY_WINDOW}s"
        )
    await _monitor_loop()


async def stop_scheduler() -> None:
    global _scheduler_task
    if _scheduler_task and not _scheduler_task.done():
        _scheduler_task.cancel()
        try:
            await _scheduler_task
        except asyncio.CancelledError:
            pass
    _scheduler_task = None
    # Belt-and-braces: _heal_family's own CancelledError handler should have
    # already killed whatever it was awaiting, but if the task's cancellation
    # landed somewhere else in the coroutine (e.g. between subprocess creation
    # and the try block, or a future code path that adds another await point),
    # don't leave anything in _active_procs still running across this restart.
    for proc in list(_active_procs):
        await _kill_proc(proc)
    _active_procs.clear()


async def _monitor_loop() -> None:
    # Covers a reset that happens without the web app process restarting
    # (e.g. only the Egeria database container is reset) -- the startup
    # check alone would miss that case.
    global _startup_deadline
    while True:
        fast_phase = _startup_deadline is not None and time.monotonic() < _startup_deadline
        await asyncio.sleep(_STARTUP_RETRY_INTERVAL if fast_phase else _CHECK_INTERVAL)
        try:
            unreachable = await check_and_heal_all()
        except Exception as exc:  # noqa: BLE001
            logger.error(f"bootstrap monitor: periodic check failed: {exc}")
            unreachable = True
        if _startup_deadline is not None and (not unreachable or time.monotonic() >= _startup_deadline):
            _startup_deadline = None  # reachable now, or waited long enough -- stop fast-retrying for good


@router.get("/status")
async def bootstrap_status():
    """Public — current reinitializing state, for the frontend banner."""
    async with _mu:
        return JSONResponse(dict(_state))
