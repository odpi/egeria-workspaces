"""
SPDX-License-Identifier: Apache-2.0
Copyright Contributors to the ODPi Egeria project.

Freshstart Auth — FastAPI router.

Authentication is backed entirely by Egeria — no SQLite, no registration flow.
The portal issues a JWT session cookie after successful Egeria authentication.

Routes:
  POST /api/auth/login            — authenticate against Egeria; set JWT cookie
  POST /api/auth/change-password  — forced first-login password change
  POST /api/auth/logout           — clear session cookie
  GET  /api/auth/me               — current user from JWT

  GET    /api/admin/roles                                   (admin)
  GET    /api/admin/groups                                  (admin)
  GET    /api/admin/egeria-users                            (admin — ActorManager find_user_identities)
  POST   /api/admin/egeria-users                            (admin — SecurityOfficer set_user_account)
  PUT    /api/admin/egeria-users/{user_id}                  (admin — SecurityOfficer set_user_account)
  POST   /api/admin/egeria-users/{user_id}/disable          (admin — SecurityOfficer set_user_account)
  POST   /api/admin/egeria-users/{user_id}/enable           (admin — SecurityOfficer set_user_account)
  POST   /api/admin/egeria-users/{user_id}/reset-password   (admin — SecurityOfficer set_user_account)
  DELETE /api/admin/egeria-users/{user_id}                  (admin — SecurityOfficer delete_user_account)

  GET  /api/platform/org-name     — organisation name from application.properties
  GET  /api/my-profile            — get logged-in user's Egeria profile
  POST /api/my-profile            — create/update logged-in user's Egeria profile
  GET  /api/demo/config           — runtime config key/value store (admin)
  POST /api/demo/config           — update runtime config (admin)
"""

import asyncio
import json
import os
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional
from urllib.parse import quote

import httpx
import yaml
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from rate_limiter import LOGIN_LIMIT, limiter  # PO-83: per real client IP
from fastapi.responses import JSONResponse
import jwt
from jwt import PyJWTError
from loguru import logger
from pydantic import BaseModel

from demo_config import (
    DEMO_MODE, SERVER_MANAGED_AUTH,
    EGERIA_ADMIN_CALLER_ID,
    EGERIA_ADMIN_CALLER_PASSWORD,
    EGERIA_ADMIN_USERS,
    EGERIA_PLATFORM_NAME,
    EGERIA_PLATFORM_URL,
    EGERIA_USER_SECRETS_PATH,
    EGERIA_VIEW_SERVER,
    JWT_ALGORITHM,
    JWT_EXPIRY_ADMIN_SEC,
    JWT_EXPIRY_USER_SEC,
    jwt_signing_key,
)

router = APIRouter(tags=["demo"])


def _signing_key() -> str:
    """RK-24b: the session key, refusing (503, in words) an unset one or the published default."""
    try:
        return jwt_signing_key()
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc))

_CONFIG_PATH = Path(os.environ.get("DEMO_DB_PATH", "/app/demo-data/demo.db")).with_name("config.json")

# ── Platform GUID cache ────────────────────────────────────────────────────────
# SecurityOfficer user-account paths require the GUID of the Egeria platform
# element, looked up once via classification-explorer and then cached.

_platform_guid_cache: Optional[str] = None
_platform_guid_lock = asyncio.Lock()

_HUMAN_TYPES = frozenset({"EMPLOYEE", "EXTERNAL", "CONTRACTOR"})

# ── YAML user-directory helpers ────────────────────────────────────────────────
# The omsecrets file is mounted read-write into the container.  We mirror every
# SecurityOfficer mutation here so the admin list is immediately accurate.
# (Egeria's OMRS sync from SecurityOfficer runs hourly; YAML is always current.)

_SECRETS_PATH = Path(EGERIA_USER_SECRETS_PATH)
_SECRETS_FILE_LOCK = asyncio.Lock()

# ── Admin Egeria token ─────────────────────────────────────────────────────────
# SecurityOfficer and ClassificationExplorer calls need a valid Egeria bearer
# token. Rather than reusing the portal JWT's stored token (which can expire
# before the 7-day admin portal JWT does), we maintain a separately refreshed
# token using the configured admin service account credentials.

_admin_token_cache: Optional[tuple[str, datetime]] = None
_admin_token_lock = asyncio.Lock()


# An Egeria platform signs its tokens with a key it makes at start-up, so a restart ends every token it issued.
_TOKEN_CHECK_URL = f"{EGERIA_PLATFORM_URL}/open-metadata/platform-services/server-platform/origin"


async def _platform_accepts_token(token: str) -> bool:
    """False only when the platform answers 401 to `token`. Any other answer, or none, says nothing about the token
    (the platform may be starting or busy), so it stays in use. The origin call needs no sign-in, but the platform
    answers 401 when it is sent a token it does not accept."""
    try:
        async with httpx.AsyncClient(verify=False) as client:
            r = await client.get(_TOKEN_CHECK_URL, headers={"Authorization": f"Bearer {token}"}, timeout=3)
    except httpx.HTTPError as exc:
        logger.info(f"Could not check the kept admin token: {type(exc).__name__}")
        return True
    return r.status_code != 401


async def _get_admin_egeria_token() -> str:
    """Return a cached Egeria bearer token for admin/SecurityOfficer operations.

    Refreshes automatically every 20 minutes so it stays valid regardless of
    the portal JWT lifetime, and at once when the platform no longer accepts it.
    """
    global _admin_token_cache
    now = datetime.utcnow()
    kept = _admin_token_cache
    if kept and now < kept[1]:
        # Outside the lock: a platform that is slow to answer must not make admin calls wait for each other.
        if await _platform_accepts_token(kept[0]):
            return kept[0]
        if _admin_token_cache is kept:      # not one that another call has just fetched
            _admin_token_cache = None
    async with _admin_token_lock:
        if _admin_token_cache:
            token, expires_at = _admin_token_cache
            if now < expires_at:
                return token
        if not EGERIA_ADMIN_CALLER_PASSWORD:   # PO-45: no built-in "secret"
            raise HTTPException(status_code=503, detail="The Portal's admin caller password isn't configured "
                                                        "(EGERIA_ADMIN_CALLER_PASSWORD), so it cannot act as an admin.")
        status, text = await _egeria_token_call(EGERIA_ADMIN_CALLER_ID, EGERIA_ADMIN_CALLER_PASSWORD)
        if status != 200 or not text.strip() or text.strip().startswith("{"):
            logger.error(
                f"Failed to obtain admin Egeria token for '{EGERIA_ADMIN_CALLER_ID}': "
                f"HTTP {status} — check EGERIA_ADMIN_CALLER_ID/PASSWORD in .env"
            )
            raise HTTPException(
                status_code=502,
                detail="Egeria admin token unavailable — check EGERIA_ADMIN_CALLER_ID/PASSWORD in .env",
            )
        token = text.strip()
        _admin_token_cache = (token, now + timedelta(minutes=20))
        logger.debug(f"Refreshed Egeria admin token for '{EGERIA_ADMIN_CALLER_ID}'")
        return token


def _read_omsecrets() -> dict:
    return yaml.safe_load(_SECRETS_PATH.read_text())


def _write_omsecrets(data: dict) -> None:
    _SECRETS_PATH.write_text(
        yaml.dump(data, default_flow_style=False, allow_unicode=True, sort_keys=False)
    )


def _secrets_users(data: dict) -> dict:
    """Return the mutable users dict from secretsCollections.userDirectory."""
    return data["secretsCollections"]["userDirectory"]["users"]


def _secrets_named_lists(data: dict) -> dict:
    """Return the namedLists dict from secretsCollections.userDirectory."""
    return data.get("secretsCollections", {}).get("userDirectory", {}).get("namedLists", {})


_PLATFORM_TYPE = "SoftwareServerPlatform"


def _is_platform(element: dict) -> bool:
    """False only when the element says it is some other type (a SoftwareServerPlatform subtype counts)."""
    t = (element.get("elementHeader") or {}).get("type") or {}
    if not t.get("typeName"):
        return True
    return t.get("typeName") == _PLATFORM_TYPE or _PLATFORM_TYPE in (t.get("superTypeNames") or [])


async def _get_platform_guid() -> str:
    """Return (and cache) the GUID of the Egeria platform element.

    "OMAG Server Platform" (EGERIA_PLATFORM_NAME) is the platform's deployed implementation type, not its name, so ask
    Runtime Manager for platforms of that type, as the Audit page does (audit_handler.list_platforms). A search by name
    found only a content pack's SolutionComponent with that name, and the user-account calls went to it."""
    global _platform_guid_cache
    if _platform_guid_cache:
        return _platform_guid_cache
    async with _platform_guid_lock:
        if _platform_guid_cache:
            return _platform_guid_cache
        egeria_token = await _get_admin_egeria_token()
        url = (
            f"{EGERIA_PLATFORM_URL}/servers/{EGERIA_VIEW_SERVER}"
            "/api/open-metadata/runtime-manager/platforms/by-deployed-implementation-type"
        )
        body = {"class": "FilterRequestBody", "filter": EGERIA_PLATFORM_NAME}
        async with httpx.AsyncClient(verify=False) as client:
            r = await client.post(url, json=body, headers=_egeria_headers(egeria_token), timeout=15)
        if r.status_code != 200:
            raise HTTPException(status_code=502, detail=f"Platform GUID lookup failed: HTTP {r.status_code}")
        elements = [e for e in (r.json().get("elements") or []) if _is_platform(e)]
        if not elements:
            raise HTTPException(
                status_code=502,
                detail=f"No platform of deployed implementation type '{EGERIA_PLATFORM_NAME}' found in metadata store",
            )
        guid = elements[0]["elementHeader"]["guid"]
        _platform_guid_cache = guid
        logger.info(f"Cached platform GUID for '{EGERIA_PLATFORM_NAME}': {guid}")
        return guid


# application.properties is mounted at this path if the yaml volume is added.
_APP_PROPS_PATH = Path(os.environ.get("APPLICATION_PROPERTIES_PATH", "/app/application.properties"))


# ── Config store (JSON file) ───────────────────────────────────────────────────

def _read_config() -> dict:
    try:
        if _CONFIG_PATH.exists():
            return json.loads(_CONFIG_PATH.read_text())
    except Exception:
        pass
    return {}


def _write_config(cfg: dict) -> None:
    _CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    _CONFIG_PATH.write_text(json.dumps(cfg, indent=2))


# ── JWT helpers ────────────────────────────────────────────────────────────────

def _make_jwt(user_id: str, role: str, display_name: str, egeria_token: str) -> str:
    exp = JWT_EXPIRY_ADMIN_SEC if role == "admin" else JWT_EXPIRY_USER_SEC
    return jwt.encode(
        {
            "sub": user_id,
            "role": role,
            "display_name": display_name,
            "egeria_token": egeria_token,
            "exp": datetime.utcnow() + timedelta(seconds=exp),
        },
        _signing_key(),
        algorithm=JWT_ALGORITHM,
    )


def _set_session_cookie(response: Response, portal_token: str, role: str, egeria_token: str) -> None:
    """The browser keeps the cookie for a day after the sign-in ends (demo-privacy.html says so), so that a page left open
    can be told that the sign-in has expired, rather than that there is none. The sign-in ends with the Egeria token or
    the Portal's own session, whichever is first."""
    from egeria_auth import token_end
    lasts = JWT_EXPIRY_ADMIN_SEC if role == "admin" else JWT_EXPIRY_USER_SEC
    end = token_end(egeria_token)
    if end is not None:
        lasts = min(lasts, max(0, int(end - time.time())))
    response.set_cookie("demo_token", portal_token, httponly=True, samesite="lax", max_age=lasts + 24 * 3600)


def _decode_jwt(token: str) -> dict:
    return jwt.decode(token, _signing_key(), algorithms=[JWT_ALGORITHM])


def _portal_token_from_request(request: Request) -> Optional[str]:
    token = request.cookies.get("demo_token")
    if not token:
        auth = request.headers.get("Authorization", "")
        if auth.startswith("Bearer "):
            token = auth[7:]
    return token or None


class CurrentUser:
    """A signed-in freshstart user. The handlers shared with quickstart (favourites, the Obsidian lock, the admin and
    type-system pages) read quickstart's User fields too: `id`, `email` and `verified`. Here Egeria has already
    checked the password, so the user is verified, and the Egeria user id stands in for both id and email (it is the
    key favourites are kept under; freshstart accounts have no email)."""

    def __init__(self, user_id: str, role: str, display_name: str, egeria_token: str):
        self.user_id = user_id
        self.role = role
        self.display_name = display_name
        self.egeria_token = egeria_token
        self.id = user_id
        self.email = user_id
        self.verified = True


def get_current_user(request: Request, db=None) -> Optional[CurrentUser]:
    """The signed-in user, or None. `db` is accepted and not used: the shared handlers call
    get_current_user(request, db) as quickstart's takes it, and freshstart keeps no user table."""
    token = _portal_token_from_request(request)
    if not token:
        return None
    try:
        payload = _decode_jwt(token)
        return CurrentUser(
            user_id=payload["sub"],
            role=payload.get("role", "user"),
            display_name=payload.get("display_name", payload["sub"]),
            egeria_token=payload.get("egeria_token", ""),
        )
    except PyJWTError:
        return None


def sign_in_ended(user: CurrentUser) -> bool:
    """Whether the Egeria token this session was given has ended, was refused by the platform, or is missing. The Portal cannot renew it, and
    never acts for the person with another account, so they have to sign in again. A session may outlast its token:
    an administrator's lasts longer."""
    from egeria_auth import _token_expired, token_refused
    return not user.egeria_token or _token_expired(user.egeria_token) or token_refused(user.egeria_token)


def session_ran_out(request: Request) -> bool:
    """Whether the request carries a session of this Portal whose time is up (the browser keeps the cookie longer, see
    _set_session_cookie). It is never a sign-in; it only decides what to tell the person."""
    token = _portal_token_from_request(request)
    if not token:
        return False
    try:
        _decode_jwt(token)
    except jwt.ExpiredSignatureError:
        return True
    except (PyJWTError, HTTPException):
        return False
    return False


def require_user(request: Request) -> CurrentUser:
    user = get_current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required")
    return user


def require_admin(request: Request) -> CurrentUser:
    user = require_user(request)
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return user


# ── Egeria REST helpers ────────────────────────────────────────────────────────

async def _egeria_token_call(
    user_id: str,
    password: str,
    new_password: Optional[str] = None,
) -> tuple[int, str]:
    """POST {EGERIA_PLATFORM_URL}/api/token and return (status_code, body_text)."""
    body: dict = {"userId": user_id, "password": password}
    if new_password:
        body["newPassword"] = new_password
    async with httpx.AsyncClient(verify=False) as client:
        try:
            r = await client.post(f"{EGERIA_PLATFORM_URL}/api/token", json=body, timeout=15)
            return r.status_code, r.text
        except httpx.HTTPError as exc:
            logger.error(f"Egeria /api/token unreachable: {exc}")
            return 503, str(exc)


def _egeria_headers(egeria_token: str) -> dict:
    return {
        "Authorization": f"Bearer {egeria_token}",
        "Content-Type": "application/json",
    }


async def _egeria_post(path: str, body: dict, egeria_token: str) -> httpx.Response:
    url = f"{EGERIA_PLATFORM_URL}/servers/{EGERIA_VIEW_SERVER}{path}"
    async with httpx.AsyncClient(verify=False) as client:
        return await client.post(url, json=body, headers=_egeria_headers(egeria_token), timeout=30)


async def _egeria_get(path: str, egeria_token: str) -> httpx.Response:
    url = f"{EGERIA_PLATFORM_URL}/servers/{EGERIA_VIEW_SERVER}{path}"
    async with httpx.AsyncClient(verify=False) as client:
        return await client.get(url, headers=_egeria_headers(egeria_token), timeout=30)


# ── Pydantic models ────────────────────────────────────────────────────────────

class LoginRequest(BaseModel):
    user_id: str
    password: str


class ChangePasswordRequest(BaseModel):
    user_id: str
    password: str
    new_password: str


class CreateUserRequest(BaseModel):
    userId: str
    userName: Optional[str] = None
    userAccountType: str = "EMPLOYEE"
    givenName: Optional[str] = None
    surname: Optional[str] = None
    securityRoles: list[str] = []
    securityGroups: list[str] = []
    defaultZones: list[str] = []
    publishZones: list[str] = []
    clearPassword: str


class UpdateUserRequest(BaseModel):
    userName: Optional[str] = None
    givenName: Optional[str] = None
    surname: Optional[str] = None
    securityRoles: Optional[list[str]] = None
    securityGroups: Optional[list[str]] = None
    defaultZones: Optional[list[str]] = None
    publishZones: Optional[list[str]] = None


class ResetPasswordRequest(BaseModel):
    clearPassword: str


class ConfigUpdateRequest(BaseModel):
    key: str
    value: str


# ── Login / logout ─────────────────────────────────────────────────────────────

def _credentials_expired(text: str) -> bool:
    """True when Egeria refused the sign-in because the account's credentials have expired (a new account, or one whose
    password an admin reset), so the person must choose a new password.

    Egeria's LoginController says "Credentials expired for user: <id>." only after the password has been checked, so a
    wrong password still reads as a plain refusal ("Bad credentials"). Since its March 2026 change the reply no longer
    holds the status name CREDENTIALS_EXPIRED, which is all this used to look for; both are accepted. Only Egeria's
    message is read, not the whole reply, so a user id that happens to contain either phrase changes nothing."""
    try:
        data = json.loads(text)
    except ValueError:
        return False
    message = data.get("exceptionErrorMessage") if isinstance(data, dict) else None
    if not isinstance(message, str):
        return False
    return message.startswith("Credentials expired for user") or "CREDENTIALS_EXPIRED" in message


@router.post("/api/auth/login")
@limiter.limit(LOGIN_LIMIT)
async def login(request: Request, req: LoginRequest, response: Response):
    status, text = await _egeria_token_call(req.user_id, req.password)

    if _credentials_expired(text):
        return JSONResponse(
            status_code=403,
            content={"credentials_expired": True, "user_id": req.user_id},
        )

    if status != 200 or not text.strip() or text.strip().startswith("{"):
        logger.warning(f"Login failed for {req.user_id!r}: HTTP {status}")
        raise HTTPException(status_code=401, detail="Invalid user ID or password")

    egeria_token = text.strip()
    role = "admin" if req.user_id in EGERIA_ADMIN_USERS else "user"
    portal_token = _make_jwt(req.user_id, role, req.user_id, egeria_token)
    _set_session_cookie(response, portal_token, role, egeria_token)
    return {"message": "Login successful", "role": role, "display_name": req.user_id}


@router.post("/api/auth/change-password")
@limiter.limit(LOGIN_LIMIT)   # checks the old password with Egeria: a guessing route like login
async def change_password(request: Request, req: ChangePasswordRequest, response: Response):
    """First-login forced password change — validates old creds and sets new password."""
    status, text = await _egeria_token_call(req.user_id, req.password, req.new_password)

    if status != 200 or not text.strip() or text.strip().startswith("{"):
        logger.warning(f"Password change failed for {req.user_id!r}: HTTP {status}: {text[:200]}")
        raise HTTPException(status_code=401, detail="Invalid credentials or password change failed")

    egeria_token = text.strip()
    role = "admin" if req.user_id in EGERIA_ADMIN_USERS else "user"
    portal_token = _make_jwt(req.user_id, role, req.user_id, egeria_token)
    _set_session_cookie(response, portal_token, role, egeria_token)
    return {"message": "Password changed successfully", "role": role}


@router.post("/api/auth/logout")
def logout(response: Response):
    response.delete_cookie("demo_token")
    return {"message": "Logged out"}


@router.get("/api/auth/me")
def get_me(request: Request):
    user = get_current_user(request)
    if not user or sign_in_ended(user):
        return JSONResponse({"authenticated": False, "demo_mode": DEMO_MODE, "server_managed_auth": SERVER_MANAGED_AUTH})
    return {
        "authenticated": True,
        "demo_mode": DEMO_MODE,
        "server_managed_auth": SERVER_MANAGED_AUTH,
        # "id" is what the SPAs read (matches quickstart's get_me); keep user_id too.
        "id": user.user_id,
        "user_id": user.user_id,
        "display_name": user.display_name,
        "role": user.role,
    }


# ── Platform info ──────────────────────────────────────────────────────────────

@router.get("/api/platform/org-name")
def get_org_name():
    """Return the organisation name from application.properties or EGERIA_ORG_NAME env var."""
    try:
        if _APP_PROPS_PATH.exists():
            for line in _APP_PROPS_PATH.read_text().splitlines():
                line = line.strip()
                if line.startswith("platform.organization.name"):
                    _, _, value = line.partition("=")
                    name = value.strip()
                    if name:
                        return {"name": name}
    except Exception as exc:
        logger.warning(f"Could not read application.properties: {exc}")
    return {"name": os.environ.get("EGERIA_ORG_NAME", "Egeria")}


# ── Admin — Egeria roles and groups ────────────────────────────────────────────

def _extract_collection_elements(data: dict) -> list[dict]:
    elements = data.get("elements", data.get("elementList", []))
    result = []
    for e in (elements or []):
        result.append({
            "guid": e.get("elementHeader", {}).get("guid", ""),
            "qualifiedName": e.get("properties", {}).get("qualifiedName", ""),
            "displayName": e.get("properties", {}).get("displayName", ""),
        })
    return result


async def _list_elements_by_type(type_name: str) -> list[dict]:
    """Search for all metadata elements of the given type via classification-explorer."""
    egeria_token = await _get_admin_egeria_token()
    body = {
        "class": "FindPropertyNamesProperties",
        "metadataElementTypeName": type_name,
        "propertyValue": "",
        "propertyNames": ["qualifiedName", "displayName"],
    }
    r = await _egeria_post(
        "/api/open-metadata/classification-explorer/elements/by-property-value-search"
        "?startsWith=false&endsWith=false&ignoreCase=true",
        body,
        egeria_token,
    )
    if r.status_code != 200:
        logger.warning(f"list {type_name}: HTTP {r.status_code}: {r.text[:200]}")
        return []
    return _extract_collection_elements(r.json())


@router.get("/api/admin/roles")
async def list_roles(admin: CurrentUser = Depends(require_admin)):
    """List SecurityRole entries from the omsecrets namedLists."""
    if not _SECRETS_PATH.exists():
        return []
    named = _secrets_named_lists(_read_omsecrets())
    return [
        {"qualifiedName": key, "displayName": (entry or {}).get("displayName", key)}
        for key, entry in named.items()
        if (entry or {}).get("listTypeName") == "SecurityRole"
    ]


@router.get("/api/admin/groups")
async def list_groups(admin: CurrentUser = Depends(require_admin)):
    """List SecurityGroup entries from the omsecrets namedLists."""
    if not _SECRETS_PATH.exists():
        return []
    named = _secrets_named_lists(_read_omsecrets())
    return [
        {"qualifiedName": key, "displayName": (entry or {}).get("displayName", key)}
        for key, entry in named.items()
        if (entry or {}).get("listTypeName") == "SecurityGroup"
    ]


# ── Admin — Egeria user accounts ───────────────────────────────────────────────
#
# Listing reads egeria-user-directory.omsecrets directly (always current).
# Mutations go through SecurityOfficer REST (immediate in-memory auth effect)
# AND mirror the change to the omsecrets YAML so the list is instantly accurate.
#
# Background: Egeria's OMRS sync of SecurityOfficer accounts runs hourly, so
# ActorManager find_user_identities won't reflect new users until then.
# TODO: switch listing to the new SecurityOfficer list API once available.

_SECURITY_OFFICER_BASE = (
    f"{EGERIA_PLATFORM_URL}/servers/{EGERIA_VIEW_SERVER}"
    "/api/open-metadata/security-officer"
)


def _check_egeria_answer(r: httpx.Response, what: str) -> dict:
    """The JSON of an Egeria answer, or an HTTPException that says why Egeria refused.

    Egeria reports most refusals inside an HTTP 200 answer (relatedHTTPCode), so the HTTP status alone can't tell a
    refusal from a success."""
    try:
        data = r.json()
    except ValueError:
        data = None
    data = data if isinstance(data, dict) else {}
    code = r.status_code if r.status_code >= 400 else data.get("relatedHTTPCode") or r.status_code
    if code in (200, 201, 204):
        return data
    reason = data.get("exceptionErrorMessage") or r.text[:300]
    if _LISTS_REFUSED in r.text:
        reason = ("Some roles and groups contain others, and these choices don't fit together. One that a person gets "
                  "through another can't be taken away on its own. Egeria says: " + reason)
    raise HTTPException(status_code=code if 400 <= code <= 599 else 502, detail=f"Egeria {what}. {reason}")


# YAMLErrorCode.UNACHIEVABLE_LIST_MEMBERSHIP: the roles or groups sent aren't the ones the person would end up with.
_LISTS_REFUSED = "YAML-SECRETS-STORE-CONNECTOR-400-001"


async def _find_account(target_id: str) -> Optional[dict]:
    """The account as Egeria has it: roles and groups include the inherited ones, and secrets are left out. None when
    there is no such user (Egeria answers 200 with no account); an HTTPException when it can't say."""
    guid = await _get_platform_guid()
    admin_token = await _get_admin_egeria_token()
    async with httpx.AsyncClient(verify=False) as client:
        r = await client.get(
            f"{_SECURITY_OFFICER_BASE}/platforms/{guid}/user-accounts/{quote(target_id, safe='')}",
            headers=_egeria_headers(admin_token),
            timeout=30,
        )
    return _check_egeria_answer(r, "could not return this account").get("userAccount") or None


async def _fetch_account(target_id: str) -> dict:
    """_find_account, or a 404 when there is no such user."""
    account = await _find_account(target_id)
    if not account:
        raise HTTPException(status_code=404, detail=f"User {target_id!r} not found in Egeria")
    return account


async def _save_account(body: dict) -> None:
    """Send a UserAccountRequestBody to Egeria. Since odpi/egeria #9513 the roles and groups in it are the complete
    list the person should have: any direct membership missing from it is removed."""
    guid = await _get_platform_guid()
    admin_token = await _get_admin_egeria_token()
    async with httpx.AsyncClient(verify=False) as client:
        r = await client.post(
            f"{_SECURITY_OFFICER_BASE}/platforms/{guid}/user-accounts",
            json=body,
            headers=_egeria_headers(admin_token),
            timeout=30,
        )
    _check_egeria_answer(r, "refused the change")


def _memberships(target_id: str) -> tuple[dict, set, dict]:
    """(named lists, the ones that name the person, the roles and groups in the person's own entry), from the user
    directory. Egeria's answer for an account doesn't say which memberships are direct."""
    data = _read_omsecrets()
    named = {name: entry or {} for name, entry in (_secrets_named_lists(data) or {}).items()}
    entry = (_secrets_users(data) or {}).get(target_id) or {}
    return (named, {name for name, lst in named.items() if target_id in (lst.get("userMembers") or [])},
            {field: set(entry.get(field) or []) for field in _LIST_TYPES})


_LIST_TYPES = {"securityRoles": "SecurityRole", "securityGroups": "SecurityGroup"}


def _with_outer_lists(named: dict, members: set) -> set:
    """The lists in members and every list that contains one of them, at any depth. A role can contain a group."""
    found, waiting = set(members), list(members)
    while waiting:
        inner = waiting.pop()
        for name, lst in named.items():
            if name not in found and inner in (lst.get("listMembers") or []):
                found.add(name)
                waiting.append(name)
    return found


def _inherited(target_id: str, account: dict) -> dict:
    """Which of the account's roles and groups the person only has because a list they are in is inside another list.
    None means it couldn't be worked out."""
    try:
        _, direct, own = _memberships(target_id)
    except Exception as exc:
        logger.warning(f"Could not tell direct from inherited roles and groups: {type(exc).__name__}")
        return {"inheritedRoles": None, "inheritedGroups": None}
    return {
        key: [n for n in account.get(field) or [] if n not in direct and n not in own[field]]
        for key, field in (("inheritedRoles", "securityRoles"), ("inheritedGroups", "securityGroups"))
    }


def _complete_lists(target_id: str, roles: Optional[list], groups: Optional[list]) -> dict:
    """The roles and groups to send for the ones the admin chose (None: leave those as they are).

    Egeria refuses a save unless it is sent exactly what the person will end up with, inherited ones included, and a
    change to a group can change the inherited roles. So this follows YAMLSecretsStoreConnector.saveUser: a chosen name
    the person doesn't have yet makes them a member of that list, and only lists they are a member of bring in outer
    ones; a name that is only in the person's own entry doesn't. Egeria makes the person a direct member of every name
    sent that they don't have yet, so outer lists added this way become direct too."""
    asked = {"securityRoles": roles, "securityGroups": groups}
    try:
        named, direct, own = _memberships(target_id)
    except Exception as exc:
        logger.warning(f"Could not work out inherited roles and groups: {type(exc).__name__}")
        return {field: names for field, names in asked.items() if names is not None}   # Egeria may refuse, and say why

    def of_type(names, field):
        return {n for n in names if named.get(n, {}).get("listTypeName") == _LIST_TYPES[field]}

    before = _with_outer_lists(named, direct)
    chosen, members = {}, set()
    for field, names in asked.items():
        held = of_type(direct, field)
        chosen[field] = held | own[field] if names is None else set(names)
        members |= (held & chosen[field]) | (chosen[field] - of_type(before, field) - own[field])
    after = _with_outer_lists(named, members)
    result = {}
    for field in asked:
        result[field] = sorted(chosen[field] | of_type(after, field))
        kept = sorted(((of_type(direct, field) | own[field]) - chosen[field]) & set(result[field]))
        if kept:
            raise HTTPException(status_code=400, detail=f"Nothing was changed. {', '.join(kept)} can't be removed here: "
                                                        "this person also gets it through another role or group they are in.")
    return result


def _build_user_account_body(req: CreateUserRequest) -> dict:
    other: dict = {}
    if req.defaultZones:
        other["defaultZones"] = ",".join(req.defaultZones)
    if req.publishZones:
        other["publishZones"] = ",".join(req.publishZones)
    return {
        "class": "UserAccountRequestBody",
        "userAccount": {
            "class": "OpenMetadataUserAccount",
            "userId": req.userId,
            "userName": req.userName or req.userId,
            "userAccountType": req.userAccountType,
            "givenName": req.givenName or "",
            "surname": req.surname or "",
            "securityRoles": req.securityRoles,
            "securityGroups": req.securityGroups,
            "otherProperties": other,
            "userAccountStatus": "CREDENTIALS_EXPIRED",
            "secrets": {"clearPassword": req.clearPassword},
        },
    }


def _protected_accounts() -> set[str]:
    """Accounts the Portal itself signs in as. Disabling or deleting one, or resetting its password, would stop the
    Portal working with Egeria (the admin caller is the one these pages use), so Admin refuses all three."""
    return {a for a in (EGERIA_ADMIN_CALLER_ID, os.environ.get("EGERIA_USER")) if a}


def _refuse_if_protected(target_id: str, action: str) -> None:
    if target_id in _protected_accounts():
        raise HTTPException(status_code=409, detail=f"{target_id!r} is the account the Portal uses to work with "
                                                    f"Egeria, so it can't be {action} here.")


@router.get("/api/admin/egeria-users")
async def list_egeria_users(include_digital: bool = False, admin: CurrentUser = Depends(require_admin)):
    """List user accounts from omsecrets YAML (always current). Digital accounts (systems, services, connectors, and
    any entry without a type) are left out unless include_digital is set."""
    if not _SECRETS_PATH.exists():
        logger.warning(f"omsecrets not found at {_SECRETS_PATH}")
        return []
    data = _read_omsecrets()
    users = _secrets_users(data)
    protected = _protected_accounts()
    named = {name: entry or {} for name, entry in (_secrets_named_lists(data) or {}).items()}

    def lists(uid: str, entry: dict, field: str) -> list[str]:
        """The roles or groups the person has, as Egeria counts them: those in their own entry, and those of the lists
        that name them, outer lists included. Egeria keeps a role given in Admin in its list, not in the entry."""
        held = _with_outer_lists(named, {n for n, lst in named.items() if uid in (lst.get("userMembers") or [])})
        return sorted(set(entry.get(field) or [])
                      | {n for n in held if named[n].get("listTypeName") == _LIST_TYPES[field]})

    return [
        {
            "userId": uid,
            "userName": (entry or {}).get("userName", uid) or uid,
            "givenName": (entry or {}).get("givenName", ""),
            "surname": (entry or {}).get("surname", ""),
            "userAccountStatus": (entry or {}).get("userAccountStatus", "AVAILABLE"),
            "userAccountType": (entry or {}).get("userAccountType", "DIGITAL"),
            "securityRoles":  lists(uid, entry or {}, "securityRoles"),
            "securityGroups": lists(uid, entry or {}, "securityGroups"),
            "protected": uid in protected,
        }
        for uid, entry in users.items()
        if include_digital or (entry or {}).get("userAccountType", "DIGITAL") in _HUMAN_TYPES
    ]


@router.post("/api/admin/egeria-users")
async def create_egeria_user(req: CreateUserRequest, admin: CurrentUser = Depends(require_admin)):
    # Egeria's save replaces an account that has this user ID, password included, so only a new ID gets that far.
    if req.userId in _protected_accounts() or await _find_account(req.userId):
        raise HTTPException(status_code=409, detail=f"There is already an account with the user ID {req.userId!r}. "
                                                    "Choose another ID, or edit the existing account.")
    # SecurityOfficer: immediate in-memory effect (user can log in right away)
    body = _build_user_account_body(req)
    body["userAccount"].update(_complete_lists(req.userId, req.securityRoles, req.securityGroups))
    await _save_account(body)
    # Mirror to YAML so the admin list shows the user immediately
    if _SECRETS_PATH.exists():
        async with _SECRETS_FILE_LOCK:
            data = _read_omsecrets()
            users = _secrets_users(data)
            users[req.userId] = {
                "userAccountStatus": "CREDENTIALS_EXPIRED",
                "userAccountType": req.userAccountType,
                "userName": req.userName or req.userId,
                "givenName": req.givenName or "",
                "surname": req.surname or "",
                "securityRoles":  req.securityRoles  or [],
                "securityGroups": req.securityGroups or [],
                "secrets": {"clearPassword": req.clearPassword},
            }
            _write_omsecrets(data)
    return {"userId": req.userId, "status": "created"}


@router.get("/api/admin/egeria-users/{target_id}")
async def get_egeria_user(target_id: str, admin: CurrentUser = Depends(require_admin)):
    """Return full account details for a single user (for populating the admin edit modal)."""
    user_account = await _fetch_account(target_id)
    other = user_account.get("otherProperties") or {}
    return {
        "userId":            target_id,
        "userName":          user_account.get("userName", target_id),
        "givenName":         user_account.get("givenName", ""),
        "surname":           user_account.get("surname", ""),
        "userAccountStatus": user_account.get("userAccountStatus", ""),
        "userAccountType":   user_account.get("userAccountType", "EMPLOYEE"),
        "securityRoles":     user_account.get("securityRoles") or [],
        "securityGroups":    user_account.get("securityGroups") or [],
        **_inherited(target_id, user_account),
        "otherProperties": {
            "defaultZones": other.get("defaultZones", ""),
            "publishZones":  other.get("publishZones",  ""),
        },
    }


@router.put("/api/admin/egeria-users/{target_id}")
async def update_egeria_user(
    target_id: str,
    req: UpdateUserRequest,
    admin: CurrentUser = Depends(require_admin),
):
    current = await _fetch_account(target_id)
    if req.userName is not None:
        current["userName"] = req.userName
    if req.givenName is not None:
        current["givenName"] = req.givenName
    if req.surname is not None:
        current["surname"] = req.surname
    if req.securityRoles is not None or req.securityGroups is not None:
        current.update(_complete_lists(target_id, req.securityRoles, req.securityGroups))
    other = current.get("otherProperties") or {}
    if req.defaultZones is not None:
        other["defaultZones"] = ",".join(req.defaultZones)
    if req.publishZones is not None:
        other["publishZones"] = ",".join(req.publishZones)
    current["otherProperties"] = other
    await _save_account({"class": "UserAccountRequestBody", "userAccount": current})
    # Mirror the names to YAML so the list reflects them immediately. Not the roles and groups: Egeria saves those in
    # this file itself, and the list here includes inherited ones, which must not end up in the person's own entry.
    if _SECRETS_PATH.exists():
        async with _SECRETS_FILE_LOCK:
            data = _read_omsecrets()
            users = _secrets_users(data)
            if target_id in users:
                entry = users[target_id] or {}
                if req.userName is not None:
                    entry["userName"] = req.userName
                if req.givenName is not None:
                    entry["givenName"] = req.givenName
                if req.surname is not None:
                    entry["surname"] = req.surname
                users[target_id] = entry
                _write_omsecrets(data)
    return {"userId": target_id, "status": "updated"}


async def _set_status(target_id: str, status: str) -> None:
    """Change only the account's status. The account read from Egeria has no secrets, so Egeria keeps the password."""
    current = await _fetch_account(target_id)
    current["userAccountStatus"] = status
    await _save_account({"class": "UserAccountRequestBody", "userAccount": current})
    if _SECRETS_PATH.exists():
        async with _SECRETS_FILE_LOCK:
            data = _read_omsecrets()
            users = _secrets_users(data)
            if target_id in users and users[target_id]:
                users[target_id]["userAccountStatus"] = status
                _write_omsecrets(data)


@router.post("/api/admin/egeria-users/{target_id}/disable")
async def disable_egeria_user(target_id: str, admin: CurrentUser = Depends(require_admin)):
    if target_id == admin.user_id:
        raise HTTPException(status_code=400, detail="Cannot disable your own account")
    _refuse_if_protected(target_id, "disabled")
    await _set_status(target_id, "DISABLED")
    return {"userId": target_id, "status": "disabled"}


@router.post("/api/admin/egeria-users/{target_id}/enable")
async def enable_egeria_user(target_id: str, admin: CurrentUser = Depends(require_admin)):
    """Make a disabled (or locked) account usable again, with the password it had."""
    await _set_status(target_id, "AVAILABLE")
    return {"userId": target_id, "status": "enabled"}


@router.post("/api/admin/egeria-users/{target_id}/reset-password")
async def reset_egeria_password(
    target_id: str,
    req: ResetPasswordRequest,
    admin: CurrentUser = Depends(require_admin),
):
    if target_id in _protected_accounts():
        raise HTTPException(status_code=409, detail=(
            f"{target_id!r} is the account the Portal uses to work with Egeria, so its password can't be reset here. "
            "To change it, use \"Set new password\" on the sign-in page, then update EGERIA_ADMIN_CALLER_PASSWORD in "
            ".env and run ./fresh-start-local again."))
    current = await _fetch_account(target_id)
    current["userAccountStatus"] = "CREDENTIALS_EXPIRED"
    current["secrets"] = {"clearPassword": req.clearPassword}
    await _save_account({"class": "UserAccountRequestBody", "userAccount": current})
    if _SECRETS_PATH.exists():
        async with _SECRETS_FILE_LOCK:
            data = _read_omsecrets()
            users = _secrets_users(data)
            if target_id in users and users[target_id]:
                users[target_id]["userAccountStatus"] = "CREDENTIALS_EXPIRED"
                users[target_id].setdefault("secrets", {})["clearPassword"] = req.clearPassword
                _write_omsecrets(data)
    return {"userId": target_id, "status": "password_reset"}


@router.delete("/api/admin/egeria-users/{target_id}")
async def delete_egeria_user(target_id: str, admin: CurrentUser = Depends(require_admin)):
    if target_id == admin.user_id:
        raise HTTPException(status_code=400, detail="Cannot delete your own account")
    _refuse_if_protected(target_id, "deleted")
    guid = await _get_platform_guid()
    admin_token = await _get_admin_egeria_token()
    async with httpx.AsyncClient(verify=False) as client:
        r = await client.delete(
            f"{_SECURITY_OFFICER_BASE}/platforms/{guid}/user-accounts/{quote(target_id, safe='')}",
            headers=_egeria_headers(admin_token),
            timeout=30,
        )
    _check_egeria_answer(r, "refused to delete this user")
    if _SECRETS_PATH.exists():
        async with _SECRETS_FILE_LOCK:
            data = _read_omsecrets()
            users = _secrets_users(data)
            users.pop(target_id, None)
            _write_omsecrets(data)
    return {"userId": target_id, "status": "deleted"}


# ── My Profile ────────────────────────────────────────────────────────────────

@router.get("/api/my-profile")
async def get_my_profile(user: CurrentUser = Depends(require_user)):
    """Get the logged-in user's Egeria profile via the my-profile OMVS."""
    r = await _egeria_get(
        "/api/open-metadata/my-profile",
        user.egeria_token,
    )
    if r.status_code == 200:
        data = r.json()
        return data.get("personalProfile", data)
    return {}


@router.post("/api/my-profile")
async def set_my_profile(body: dict, user: CurrentUser = Depends(require_user)):
    """Create or update the logged-in user's Egeria profile."""
    r = await _egeria_post(
        "/api/open-metadata/my-profile",
        body,
        user.egeria_token,
    )
    if r.status_code not in (200, 201):
        raise HTTPException(status_code=r.status_code, detail=f"Egeria error: {r.text[:300]}")
    return {"status": "saved"}


# ── Admin — runtime config ─────────────────────────────────────────────────────

@router.get("/api/demo/config")
def admin_get_config(admin: CurrentUser = Depends(require_admin)):
    return _read_config()


@router.post("/api/demo/config")
def admin_set_config(req: ConfigUpdateRequest, admin: CurrentUser = Depends(require_admin)):
    if req.key == "diagram_renderer" and req.value.strip().lower() not in ("pele", "kroki"):
        raise HTTPException(status_code=400, detail="diagram_renderer must be 'pele' or 'kroki'.")
    cfg = _read_config()
    cfg[req.key] = req.value
    _write_config(cfg)
    return {"key": req.key, "value": req.value}


def admin_config_value(key: str) -> str:
    """One value of the admin config store, "" when unset (read by diagrams_handler for the diagram renderer)."""
    return str(_read_config().get(key, "") or "")
