"""
SPDX-License-Identifier: Apache-2.0
Copyright Contributors to the ODPi Egeria project.

A change in Egeria needs the Egeria sign-in of the person who asks for it.

`needs_own_sign_in` is a dependency of the whole app, so it runs before each of the app's own routes. It doesn't run for an
app mounted beside them (the MCP tools, which have their own sign-in rules, and static files). A route that isn't a plain read
(any method but GET, HEAD or OPTIONS) is refused (401) unless the request carries the person's own sign-in: their Egeria
token, or their user name and password in the body. The routes in NO_EGERIA_CHANGE are the exceptions, each with its
reason. A new route is therefore refused until it is listed there.

Only requests are checked. Work the Portal does by itself (the start-up Dr.Egeria files, the report spec sync, the
warm-ups) runs as its configured account, or as the user a folder names.
"""
import hashlib
import json
import os
import re
import time
from pathlib import Path
from typing import Optional

from fastapi import HTTPException, Request
from loguru import logger

NOT_SIGNED_IN = "You're not signed in to Egeria. Go to the Portal's home page to sign in or choose who you are, then try again."      # as in static/egeria-shared-ui.js

_READING = ("GET", "HEAD", "OPTIONS")

_LOCK = "a notebook or Obsidian session, kept by the Portal"
_ACCOUNT = "a Portal account, with its own sign-in check"
_FAVORITES = "favorites, kept by the Portal"
_START_UP = "starts or selects the start-up files, which run as their configured user; administrators only"
_READS = "reads only"
_PORTAL = "the Portal's own files, settings or memory"

NO_EGERIA_CHANGE = {
    ("POST", "/api/egeria-token"): "the sign-in itself",
    ("POST", "/api/demo/select-persona"): "chooses who to sign in as",
    ("POST", "/api/auth/register"): _ACCOUNT,
    ("POST", "/api/auth/resend-verification"): _ACCOUNT,
    ("POST", "/api/auth/login"): _ACCOUNT,
    ("POST", "/api/auth/logout"): _ACCOUNT,
    ("POST", "/api/auth/forgot-password"): _ACCOUNT,
    ("POST", "/api/auth/reset-password"): _ACCOUNT,
    ("POST", "/api/auth/change-password"): _ACCOUNT,
    ("POST", "/api/demo/users/{user_id}/role"): _ACCOUNT,
    ("POST", "/api/demo/users/{user_id}/disable"): _ACCOUNT,
    ("POST", "/api/demo/users/{user_id}/enable"): _ACCOUNT,
    ("POST", "/api/demo/users/{user_id}/resend-verification"): _ACCOUNT,
    ("DELETE", "/api/demo/users/{user_id}"): _ACCOUNT,
    ("POST", "/api/admin/egeria-users"): _ACCOUNT,
    ("PUT", "/api/admin/egeria-users/{target_id}"): _ACCOUNT,
    ("POST", "/api/admin/egeria-users/{target_id}/disable"): _ACCOUNT,
    ("POST", "/api/admin/egeria-users/{target_id}/enable"): _ACCOUNT,
    ("POST", "/api/admin/egeria-users/{target_id}/reset-password"): _ACCOUNT,
    ("DELETE", "/api/admin/egeria-users/{target_id}"): _ACCOUNT,
    ("POST", "/api/my-profile"): _ACCOUNT,
    ("POST", "/api/demo/config"): _PORTAL,
    ("POST", "/api/demo/log-event"): _PORTAL,
    ("POST", "/api/demo/reset"): "the demo's scheduled reset, started by an administrator",
    ("POST", "/api/demo-feedback"): "feedback about the Portal, kept by the Portal",
    ("PATCH", "/api/demo-feedback/{record_id}"): "feedback about the Portal, kept by the Portal",
    ("POST", "/api/favorites"): _FAVORITES,
    ("DELETE", "/api/favorites/{fav_id}"): _FAVORITES,
    ("POST", "/api/favorites/reorder"): _FAVORITES,
    ("POST", "/api/favorites/reset"): _FAVORITES,
    ("POST", "/api/admin/favorites/sync-to-egeria"): "each person's favorites, saved as that person; administrators only",
    ("POST", "/api/diagrams/mermaid"): "draws a picture",
    ("POST", "/api/insights/search"): _READS,
    ("POST", "/api/report-specs/execute"): _READS,
    ("POST", "/api/report-specs/sync"): _READS,
    ("POST", "/api/rest-apis/refresh"): _PORTAL,
    ("POST", "/api/request-bodies/rebuild"): _PORTAL,
    ("POST", "/dr-egeria/refresh"): _PORTAL,
}


for _kept in ("/api/jupyter", "/api/obsidian"):
    for _what in ("/acquire", "/release", "/keepalive", "/extend", "/reservations", "/evict", "/unlock"):
        NO_EGERIA_CHANGE["POST", _kept + _what] = _LOCK
    NO_EGERIA_CHANGE["DELETE", _kept + "/reservations/{res_id}"] = _LOCK
for _what in ("/batches/selection", "/batches/run-all", "/batches/{batch_id:path}/run"):
    NO_EGERIA_CHANGE["POST", "/api/bootstrap" + _what] = _START_UP
for _what in ("/api/advisor/handoff", "/api/resource-explorer/handoff", "/api/my-egeria/handover",
              "/api/my-egeria/redeem"):
    NO_EGERIA_CHANGE["POST", _what] = "opens another application, which signs the person in itself"


def _pattern(path: str) -> re.Pattern:
    parts = re.split(r"\{\w+(:path)?\}", path)          # text, ":path" or None, text, ...
    return re.compile("".join(re.escape(p) if i % 2 == 0 else (".+" if p else "[^/]+") for i, p in enumerate(parts)))


_NO_CHANGE = [(method, _pattern(path)) for method, path in NO_EGERIA_CHANGE]


def changes_egeria(method: str, path: str) -> bool:
    """Whether a request may change something in Egeria: yes, unless it is a plain read or in NO_EGERIA_CHANGE."""
    return method not in _READING and not any(m == method and p.fullmatch(path) for m, p in _NO_CHANGE)


# The tokens POST /api/egeria-token gave for the Portal's own account (no password was sent): {hash: when it ends}. Kept
# in a file too, because a token lasts longer than a run of the Portal and a page may still hold one after a restart.
_PORTAL_TOKENS: dict = {}


def _store() -> Path:
    return Path(os.path.expanduser(os.getenv("PYEGERIA_PORTAL_TOKENS", "~/.pyegeria/portal_tokens.json")))


def _stored() -> dict:
    try:
        kept = json.loads(_store().read_text(encoding="utf-8"))
        return kept if isinstance(kept, dict) else {}
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as exc:
        logger.warning(f"the list of the Portal's own tokens can't be read ({type(exc).__name__})")
        return {}


def _key(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def note_portal_token(token: str) -> None:
    """Remember that this token is the Portal's own account, so it is nobody's sign-in. Only its hash is kept."""
    from egeria_auth import _token_exp
    now = time.time()
    kept = {**_stored(), **_PORTAL_TOKENS, _key(token): _token_exp(token) or now + 86400}
    _PORTAL_TOKENS.clear()
    _PORTAL_TOKENS.update({k: until for k, until in kept.items() if until >= now})
    store = _store()
    part = store.with_name(f"{store.name}.{os.getpid()}.part")
    try:
        store.parent.mkdir(parents=True, exist_ok=True)
        part.write_text(json.dumps(_PORTAL_TOKENS), encoding="utf-8")
        part.replace(store)
    except OSError as exc:
        logger.warning(f"the list of the Portal's own tokens can't be saved ({type(exc).__name__})")


def _is_portal_token(token: str) -> bool:
    return _key(token) in _PORTAL_TOKENS or _key(token) in _stored()


def _own_token(token: Optional[str]) -> bool:
    from egeria_auth import _token_expired, _token_sub
    return bool(token) and bool(_token_sub(token)) and not _token_expired(token) and not _is_portal_token(token)


async def _own_password(request: Request) -> bool:
    try:
        body = json.loads(await request.body() or b"null")
    except (ValueError, RuntimeError):         # not JSON, or a form the route has already read
        return False
    return isinstance(body, dict) and bool(body.get("user_id")) and bool(body.get("user_pwd") or body.get("user_pass"))


async def needs_own_sign_in(request: Request) -> None:
    """Refuse (401) a change that doesn't carry the person's own Egeria sign-in."""
    if not changes_egeria(request.method, request.scope["path"]):
        return
    from egeria_auth import get_request_token
    token = get_request_token()
    if _own_token(token) or (not token and await _own_password(request)):
        return
    raise HTTPException(status_code=401, detail=NOT_SIGNED_IN)
