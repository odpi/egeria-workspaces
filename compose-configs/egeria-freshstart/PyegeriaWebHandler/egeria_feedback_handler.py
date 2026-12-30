"""
SPDX-License-Identifier: Apache-2.0
Copyright Contributors to the ODPi Egeria project.

Egeria native feedback — likes, ratings and comments on any Egeria metadata element.

Every change is made as the person signed in, and is refused (401) without a sign-in: it never falls back to the
Portal's configured user. Reading needs no sign-in. A comment can be edited by the person who wrote it, and deleted by
them or by a Portal administrator. The answers say what this person may do: `canWrite`, and `canEdit` / `canDelete` on
each comment. The page uses those to show its buttons; the routes check again.

GET    /api/egeria-feedback/{guid}                        → summary (likes, ratings)
POST   /api/egeria-feedback/{guid}/like                   → toggle like
POST   /api/egeria-feedback/{guid}/rating                 → set/update rating
DELETE /api/egeria-feedback/{guid}/rating                 → remove rating
GET    /api/egeria-feedback/{guid}/comments               → list comments
POST   /api/egeria-feedback/{guid}/comments               → add comment
PUT    /api/egeria-feedback/{guid}/comments/{comment_guid}→ update comment
DELETE /api/egeria-feedback/{guid}/comments/{comment_guid}→ remove comment

What could not be read is never shown as nothing: likes and ratings then carry null counts with `likes_error` /
`ratings_error`, and the comment routes answer {"comments": [...], "error": ""} or, for a read, an HTTP error. After a
change that worked, a list that could not be read again is {"comments": null, "error": why}.
"""

from egeria_auth import service_password  # PO-45: no built-in service password
import os
from contextvars import ContextVar
from typing import NamedTuple, Optional

from fastapi import APIRouter, HTTPException, Request
from loguru import logger
from pydantic import BaseModel

from egeria_auth import _token_expired, _token_sub, apply_token, check_client_platform, get_request_token, use_token

router = APIRouter(tags=["egeria-feedback"])

# Integer value for each StarRating enum name
_STAR_MAP: dict[str, int] = {
    "ONE_STAR": 1, "TWO_STARS": 2, "THREE_STARS": 3,
    "FOUR_STARS": 4, "FIVE_STARS": 5, "NOT_RECOMMENDED": 0,
}


# ── pyegeria client ────────────────────────────────────────────────────────────

class Caller(NamedTuple):
    """Who is asking: their Egeria user id and token, both "" when nobody is signed in."""
    user: str = ""
    token: str = ""


# The caller of the request being answered, for the words of a failure (_failure).
_caller: ContextVar[Caller] = ContextVar("feedback_caller", default=Caller())


def _session_token(request: Request) -> str:
    """The Egeria token in the Portal sign-in's signed cookie: where the server manages the sign-in (freshstart) the page
    holds no token of its own. "" anywhere else."""
    try:
        from demo_config import SERVER_MANAGED_AUTH
        if not SERVER_MANAGED_AUTH:
            return ""
        from demo_feedback_handler import _jwt_payload
        return _jwt_payload(request).get("egeria_token") or ""
    except Exception as exc:  # noqa: BLE001 - no sign-in that can be read is no sign-in
        logger.warning(f"egeria feedback: the Portal sign-in can't be read ({type(exc).__name__})")
        return ""


def _who(request: Request) -> Caller:
    token = get_request_token() or _session_token(request)
    user = _token_sub(token) or ""
    return Caller(user, token) if user else Caller()


def _is_portal_admin(request: Request, caller: Caller) -> bool:
    """Whether the caller is a Portal administrator; any doubt is no. Where the Portal has no sign-in of its own (a local
    quickstart) its admin check says yes to everyone, so only a user named in EGERIA_ADMIN_USERS is one there."""
    try:
        import demo_config
        if demo_config.DEMO_MODE or demo_config.SERVER_MANAGED_AUTH:
            from demo_feedback_handler import _is_admin
            return bool(_is_admin(request))
        named = os.environ.get("EGERIA_ADMIN_USERS", "").split(",")     # quickstart's demo_config doesn't read it
        return bool(caller.user) and caller.user in {u.strip() for u in named}
    except Exception as exc:  # noqa: BLE001
        logger.warning(f"egeria feedback: the admin check failed, so not an admin ({type(exc).__name__})")
        return False


def _get_client(caller: Caller):
    from pyegeria import ServerClient
    url      = os.environ.get("EGERIA_PLATFORM_URL",  "https://localhost:9443")
    server   = os.environ.get("EGERIA_VIEW_SERVER",   "qs-view-server")
    user_id  = os.environ.get("EGERIA_USER",          "erinoverview")
    user_pwd = service_password()
    client = ServerClient(server_name=server, platform_url=url, user_id=user_id, user_pwd=user_pwd)
    if caller.token:
        check_client_platform(client, caller.token)
        use_token(client, caller.token)
    else:
        apply_token(client)      # reading only: every change goes through _open_to_change
    return client


def _open(what: str, request: Request) -> tuple:
    """(client, caller) for a read, or the HTTP error for `what` when signing in to Egeria fails."""
    caller = _who(request)
    _caller.set(caller)
    try:
        if caller.token and _token_expired(caller.token):
            raise HTTPException(status_code=401, detail=SIGN_IN_AGAIN)
        return _get_client(caller), caller
    except Exception as exc:
        raise _refuse(what, exc)


PAGE_HEADER = "X-Portal-Page"


def _open_to_change(what: str, request: Request) -> tuple:
    """(client, caller) for a change: as _open, and refused when nobody is signed in."""
    if not _who(request).user:
        raise HTTPException(status_code=401, detail=f"{what}: you aren't signed in.")
    # A change that rests on the sign-in cookie must come from the Portal's own page, which sends this header.
    if not get_request_token() and request.headers.get(PAGE_HEADER) != "1":
        raise HTTPException(status_code=403, detail=f"{what}: reload the page and try again.")
    return _open(what, request)


# ── why a call failed, in words ────────────────────────────────────────────────

# Egeria's message id for deleting an element that others depend on: for a comment, its replies.
_HAS_DEPENDENTS = "OMAG-GENERIC-HANDLERS-403-005"
SIGN_IN_AGAIN = "your sign-in has expired. Sign in again."


def _code(exc: Exception) -> str:
    return str(getattr(exc, "related_http_code", None) or getattr(exc, "http_status_code", None) or "")


def _failure(exc: Exception) -> tuple[int, str]:
    """(HTTP status, reason) of a failed Egeria call. A request with an expired sign-in is 401, so the page renews it."""
    if isinstance(exc, HTTPException):
        return exc.status_code, str(exc.detail)
    code = _code(exc)
    info = getattr(exc, "additional_info", None)
    named = str(info.get("exceptionClassName") or "") if isinstance(info, dict) else ""
    if code == "401":
        if _caller.get().token:
            return 401, SIGN_IN_AGAIN
        return 502, "Egeria refused the Portal's sign-in."
    if code == "403" and (not named or named.endswith("UserNotAuthorizedException")):   # Egeria's other 403s are not this
        return 403, "you don't have permission."
    if code == "404":
        return 404, "Egeria couldn't find it. It may have been deleted."
    if type(exc).__name__ in ("PyegeriaConnectionException", "PyegeriaTimeoutException"):
        return 504, "Egeria didn't answer. Try again in a minute."
    return 502, "Egeria reported an error. Try again in a minute."


def _refuse(what: str, exc: Exception) -> HTTPException:
    """The HTTP error for `what` ("Couldn't ...") that failed with `exc`. The full error goes to the log only."""
    if getattr(exc, "egeria_message_id", "") == _HAS_DEPENDENTS:
        return HTTPException(status_code=409, detail=f"{what}: it has replies. Delete those first.")
    status, why = _failure(exc)
    logger.warning(f"egeria feedback: {what} ({type(exc).__name__}, {_code(exc) or 'no code'})")
    logger.debug(f"egeria feedback: {exc}")
    return HTTPException(status_code=status, detail=f"{what}: {why}")


# ── response parsing helpers ───────────────────────────────────────────────────

def _elements(result) -> list[dict]:
    """Normalise various Egeria response shapes into a list of element dicts."""
    if not result or isinstance(result, str):
        return []
    if isinstance(result, list):
        return result
    if isinstance(result, dict):
        if "elements" in result:
            elems = result["elements"]
            return elems if isinstance(elems, list) else []
        if result.get("elementHeader"):
            return [result]
    return []


def _created_by(element: dict) -> str:
    hdr = element.get("elementHeader") or {}
    versions = hdr.get("versions") or {}
    return versions.get("createdBy", "") or hdr.get("createdBy", "")


def _star_int(element: dict) -> Optional[int]:
    props = element.get("properties") or {}
    star = props.get("starRating")
    if star is None:
        return None
    if isinstance(star, int):
        return star
    if isinstance(star, str):
        return _STAR_MAP.get(star)
    return None


# ── aggregate helpers ──────────────────────────────────────────────────────────

def _likes_info(client, guid: str, me: str) -> tuple[int, bool]:
    """(how many, whether one is mine). Raises when they can't be read."""
    elems = _elements(client.get_attached_likes(guid))
    return len(elems), bool(me) and any(_created_by(e) == me for e in elems)


def _ratings_info(client, guid: str, me: str) -> tuple[Optional[float], int, Optional[int], int]:
    """(avg_rating, count, my_rating_int, not_recommended). Raises when they can't be read. The average is of the ratings
    with stars; `not_recommended` counts the ones that say not recommended, which have none."""
    elems = _elements(client.get_attached_ratings(guid))
    if not elems:
        return None, 0, None, 0
    given = [_star_int(e) for e in elems]
    stars = [s for s in given if s]
    my_rating = next((_star_int(e) for e in elems if me and _created_by(e) == me), None)
    return (round(sum(stars) / len(stars), 1) if stars else None), len(elems), my_rating, given.count(0)


def _likes(client, guid: str, me: str) -> dict:
    """The likes for the page. Null with `likes_error` when they can't be read; an expired sign-in is raised."""
    try:
        count, mine = _likes_info(client, guid, me)
        return {"likes_count": count, "my_like": mine, "likes_error": ""}
    except Exception as exc:
        failed = _refuse("Couldn't read the likes", exc)
        if failed.status_code == 401:
            raise failed
        return {"likes_count": None, "my_like": None, "likes_error": failed.detail}


def _ratings(client, guid: str, me: str) -> dict:
    """The ratings for the page, as _likes."""
    try:
        avg, count, mine, not_recommended = _ratings_info(client, guid, me)
        return {"avg_rating": avg, "ratings_count": count, "my_rating": mine, "not_recommended": not_recommended,
                "ratings_error": ""}
    except Exception as exc:
        failed = _refuse("Couldn't read the ratings", exc)
        if failed.status_code == 401:
            raise failed
        return {"avg_rating": None, "ratings_count": None, "my_rating": None, "not_recommended": None,
                "ratings_error": failed.detail}


# ── routes ─────────────────────────────────────────────────────────────────────

@router.get("/api/egeria-feedback/{guid}", summary="Get likes and ratings for an element")
def get_element_feedback(guid: str, request: Request):
    client, caller = _open("Couldn't read the likes and ratings", request)
    return {**_likes(client, guid, caller.user), **_ratings(client, guid, caller.user), "canWrite": bool(caller.user)}


@router.post("/api/egeria-feedback/{guid}/like", summary="Toggle like on an element")
def toggle_like(guid: str, request: Request):
    client, caller = _open_to_change("Couldn't change your like", request)
    try:
        _, my_like = _likes_info(client, guid, caller.user)      # not known: change nothing, rather than guess
        if my_like:
            client.remove_like_from_element(guid)
        else:
            client.add_like_to_element(guid)
    except Exception as exc:
        raise _refuse("Couldn't change your like", exc)
    return _likes(client, guid, caller.user)


class RatingRequest(BaseModel):
    star_rating: int
    review: Optional[str] = None


@router.post("/api/egeria-feedback/{guid}/rating", summary="Set or update a star rating")
def set_rating(guid: str, req: RatingRequest, request: Request):
    if not 1 <= req.star_rating <= 5:
        raise HTTPException(status_code=400, detail="star_rating must be 1-5")
    client, caller = _open_to_change("Couldn't save your rating", request)
    # Egeria: one rating per user — remove then add to update
    try:
        _, _, my_rating, _ = _ratings_info(client, guid, caller.user)
        if my_rating is not None:
            client.remove_rating_from_element(guid)
    except Exception as exc:
        raise _refuse("Couldn't save your rating", exc)
    body = {
        "class": "NewAttachmentRequestBody",
        "properties": {"class": "RatingProperties", "starRating": req.star_rating},
    }
    if req.review:
        body["properties"]["review"] = req.review
    try:
        client.add_rating_to_element(guid, is_public=True, body=body)
    except Exception as exc:
        raise _refuse("Couldn't save your rating", exc)
    return _ratings(client, guid, caller.user)


@router.delete("/api/egeria-feedback/{guid}/rating", summary="Remove a star rating")
def remove_rating(guid: str, request: Request):
    client, caller = _open_to_change("Couldn't remove your rating", request)
    try:
        client.remove_rating_from_element(guid)
    except Exception as exc:
        raise _refuse("Couldn't remove your rating", exc)
    return _ratings(client, guid, caller.user)


# ── Comments ───────────────────────────────────────────────────────────────────

_COMMENT_TYPES = {
    "STANDARD_COMMENT", "QUESTION", "ANSWER",
    "SUGGESTION", "USAGE_EXPERIENCE", "REQUIREMENT", "OTHER",
}


def _wrote(comment: dict, caller: Caller) -> bool:
    return bool(caller.user) and _created_by(comment) == caller.user


def _the_comment(client, comment_guid: str) -> dict:
    """The comment as Egeria has it now. Raises when it can't be read, so nobody changes it on a guess."""
    found = _elements(client.get_comment_by_guid(comment_guid, output_format="JSON"))
    if not found:
        raise HTTPException(status_code=404, detail="Egeria couldn't find it. It may have been deleted.")
    return found[0]


class CommentRequest(BaseModel):
    comment_type: str = "STANDARD_COMMENT"
    text: str
    reply_to: Optional[str] = None       # the comment this one answers


def _comments_list(client, guid: str, caller: Caller, admin: bool) -> list[dict]:
    """The comments on an element, newest first, each with what this caller may do and, under it, its replies, oldest first.
    Raises when they can't be read."""
    out = [_comment(elem, caller, admin) for elem in _elements(client.get_attached_comments(guid, output_format="JSON"))]
    return sorted(out, key=lambda c: c["createTime"], reverse=True)


def _comment(elem: dict, caller: Caller, admin: bool) -> dict:
    versions = (elem.get("elementHeader") or {}).get("versions") or {}
    props = elem.get("properties") or {}
    return {
        "guid":        (elem.get("elementHeader") or {}).get("guid", ""),
        "commentType": props.get("commentType", "STANDARD_COMMENT"),
        # Egeria stores comment text as "description" in CommentProperties
        "text":        props.get("description") or props.get("text") or "",
        "createdBy":   _created_by(elem),
        "canEdit":     _wrote(elem, caller),
        "canDelete":   _wrote(elem, caller) or admin,
        "createTime":  versions.get("createTime", ""),
        "replies":     _replies(elem, caller, admin),
    }


def _replies(elem: dict, caller: Caller, admin: bool) -> list[dict]:
    """The comments on a comment, from the same read: Egeria nests them as related elements, a comment's under `comments`
    and a reply's own under `nestedElements`."""
    out = []
    for related in (elem.get("comments") or []) + (elem.get("nestedElements") or []):
        kind = ((related.get("relationshipHeader") or {}).get("type") or {}).get("typeName")
        if kind == "AttachedComment" and related.get("relatedElement"):
            out.append(_comment({**related["relatedElement"], "nestedElements": related.get("nestedElements")}, caller, admin))
    return sorted(out, key=lambda c: c["createTime"])


def _comments_answer(client, guid: str, caller: Caller, request: Request) -> dict:
    admin = bool(caller.user) and _is_portal_admin(request, caller)
    return {"comments": _comments_list(client, guid, caller, admin), "error": "", "canWrite": bool(caller.user)}


def _comments_after(client, guid: str, caller: Caller, request: Request) -> dict:
    """The comments after a change that worked. If they can't be read again the change still stands, so say that."""
    try:
        return _comments_answer(client, guid, caller, request)
    except Exception as exc:
        return {"comments": None, "canWrite": True,
                "error": _refuse("That worked, but the comments couldn't be read again", exc).detail}


@router.get("/api/egeria-feedback/{guid}/comments", summary="List comments on an element")
def get_comments(guid: str, request: Request):
    client, caller = _open("Couldn't read the comments", request)
    try:
        return _comments_answer(client, guid, caller, request)
    except Exception as exc:
        raise _refuse("Couldn't read the comments", exc)


@router.post("/api/egeria-feedback/{guid}/comments", summary="Add a comment to an element")
def add_comment(guid: str, req: CommentRequest, request: Request):
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="Comment text is required")
    if req.comment_type not in _COMMENT_TYPES:
        raise HTTPException(status_code=400, detail=f"Invalid comment_type: {req.comment_type!r}")
    client, caller = _open_to_change("Couldn't add the comment", request)
    try:
        on, kind = guid, req.comment_type
        if req.reply_to:                 # a reply to a question is an answer; any other reply is a comment
            on = req.reply_to
            asked = (_the_comment(client, on).get("properties") or {}).get("commentType")
            kind = "ANSWER" if asked == "QUESTION" else "STANDARD_COMMENT"
        client.add_comment_to_element(element_guid=on, comment=req.text.strip(), comment_type=kind)
    except Exception as exc:
        raise _refuse("Couldn't add the comment", exc)
    return _comments_after(client, guid, caller, request)


@router.put(
    "/api/egeria-feedback/{guid}/comments/{comment_guid}",
    summary="Update a comment",
)
def update_comment_endpoint(guid: str, comment_guid: str, req: CommentRequest, request: Request):
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="Comment text is required")
    if req.comment_type not in _COMMENT_TYPES:
        raise HTTPException(status_code=400, detail=f"Invalid comment_type: {req.comment_type!r}")
    client, caller = _open_to_change("Couldn't save the comment", request)
    try:
        existing = _the_comment(client, comment_guid)
        if not _wrote(existing, caller):
            raise HTTPException(status_code=403, detail="you can edit only your own comments.")
        # Egeria requires qualifiedName in the update body even for merge updates.
        qualified_name = (existing.get("properties") or {}).get("qualifiedName") or f"Comment::{comment_guid}"
        body = {
            "class": "UpdateElementRequestBody",
            "mergeUpdate": True,
            "properties": {
                "class": "CommentProperties",
                "qualifiedName": qualified_name,
                "description": req.text.strip(),
                "commentType": req.comment_type,
            },
        }
        client.update_comment(comment_guid=comment_guid, body=body)
    except Exception as exc:
        raise _refuse("Couldn't save the comment", exc)
    return _comments_after(client, guid, caller, request)


@router.delete(
    "/api/egeria-feedback/{guid}/comments/{comment_guid}",
    summary="Remove a comment",
)
def delete_comment(guid: str, comment_guid: str, request: Request):
    client, caller = _open_to_change("Couldn't delete the comment", request)
    try:
        if not _wrote(_the_comment(client, comment_guid), caller) and not _is_portal_admin(request, caller):
            raise HTTPException(status_code=403, detail="you can delete only your own comments.")
        client.remove_comment_from_element(comment_guid)
    except Exception as exc:
        raise _refuse("Couldn't delete the comment", exc)
    return _comments_after(client, guid, caller, request)
