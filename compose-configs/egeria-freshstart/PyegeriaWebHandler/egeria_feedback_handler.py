"""
SPDX-License-Identifier: Apache-2.0
Copyright Contributors to the ODPi Egeria project.

Egeria native feedback — proxies likes, ratings, and comments on any Egeria
metadata element using the configured demo user identity (EGERIA_USER env var).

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
from typing import Optional

from fastapi import APIRouter, HTTPException
from loguru import logger
from pydantic import BaseModel

from egeria_auth import apply_token, get_request_token, token_user

router = APIRouter(tags=["egeria-feedback"])

# Integer value for each StarRating enum name
_STAR_MAP: dict[str, int] = {
    "ONE_STAR": 1, "TWO_STARS": 2, "THREE_STARS": 3,
    "FOUR_STARS": 4, "FIVE_STARS": 5, "NO_RECOMMENDATION": 0,
}


# ── pyegeria client ────────────────────────────────────────────────────────────

def _get_client():
    from pyegeria import ServerClient
    url      = os.environ.get("EGERIA_PLATFORM_URL",  "https://localhost:9443")
    server   = os.environ.get("EGERIA_VIEW_SERVER",   "qs-view-server")
    user_id  = os.environ.get("EGERIA_USER",          "erinoverview")
    user_pwd = service_password()
    client = ServerClient(server_name=server, platform_url=url, user_id=user_id, user_pwd=user_pwd)
    # With an X-Egeria-Token the signed-in user is the author of every like,
    # rating and comment; without one this falls back to the configured user.
    apply_token(client)
    return client


def _open(what: str):
    """The client, or the HTTP error for `what` when signing in fails."""
    try:
        return _get_client()
    except Exception as exc:
        raise _refuse(what, exc)


def _me(client) -> str:
    """Whose feedback counts as "mine": the token's user, else the configured user."""
    return token_user() or client.user_id


# ── why a call failed, in words ────────────────────────────────────────────────

# Egeria's message id for deleting an element that others depend on: for a comment, its replies.
_HAS_DEPENDENTS = "OMAG-GENERIC-HANDLERS-403-005"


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
        if get_request_token():
            return 401, "your sign-in has expired. Sign in again."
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

def _likes_info(client, guid: str) -> tuple[int, bool]:
    """(how many, whether one is mine). Raises when they can't be read."""
    elems = _elements(client.get_attached_likes(guid))
    return len(elems), any(_created_by(e) == _me(client) for e in elems)


def _ratings_info(client, guid: str) -> tuple[Optional[float], int, Optional[int]]:
    """(avg_rating, count, my_rating_int). Raises when they can't be read."""
    elems = _elements(client.get_attached_ratings(guid))
    if not elems:
        return None, 0, None
    stars = [s for e in elems if (s := _star_int(e)) is not None and s > 0]
    my_rating = next((_star_int(e) for e in elems if _created_by(e) == _me(client)), None)
    return (round(sum(stars) / len(stars), 1) if stars else None), len(elems), my_rating


def _likes(client, guid: str) -> dict:
    """The likes for the page. Null with `likes_error` when they can't be read; an expired sign-in is raised."""
    try:
        count, mine = _likes_info(client, guid)
        return {"likes_count": count, "my_like": mine, "likes_error": ""}
    except Exception as exc:
        failed = _refuse("Couldn't read the likes", exc)
        if failed.status_code == 401:
            raise failed
        return {"likes_count": None, "my_like": None, "likes_error": failed.detail}


def _ratings(client, guid: str) -> dict:
    """The ratings for the page, as _likes."""
    try:
        avg, count, mine = _ratings_info(client, guid)
        return {"avg_rating": avg, "ratings_count": count, "my_rating": mine, "ratings_error": ""}
    except Exception as exc:
        failed = _refuse("Couldn't read the ratings", exc)
        if failed.status_code == 401:
            raise failed
        return {"avg_rating": None, "ratings_count": None, "my_rating": None, "ratings_error": failed.detail}


# ── routes ─────────────────────────────────────────────────────────────────────

@router.get("/api/egeria-feedback/{guid}", summary="Get likes and ratings for an element")
def get_element_feedback(guid: str):
    client = _open("Couldn't read the likes and ratings")
    return {**_likes(client, guid), **_ratings(client, guid)}


@router.post("/api/egeria-feedback/{guid}/like", summary="Toggle like on an element")
def toggle_like(guid: str):
    client = _open("Couldn't change your like")
    try:
        _, my_like = _likes_info(client, guid)      # not known: change nothing, rather than guess
        if my_like:
            client.remove_like_from_element(guid)
        else:
            client.add_like_to_element(guid)
    except Exception as exc:
        raise _refuse("Couldn't change your like", exc)
    return _likes(client, guid)


class RatingRequest(BaseModel):
    star_rating: int
    review: Optional[str] = None


@router.post("/api/egeria-feedback/{guid}/rating", summary="Set or update a star rating")
def set_rating(guid: str, req: RatingRequest):
    if not 1 <= req.star_rating <= 5:
        raise HTTPException(status_code=400, detail="star_rating must be 1-5")
    client = _open("Couldn't save your rating")
    # Egeria: one rating per user — remove then add to update
    try:
        _, _, my_rating = _ratings_info(client, guid)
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
    return _ratings(client, guid)


@router.delete("/api/egeria-feedback/{guid}/rating", summary="Remove a star rating")
def remove_rating(guid: str):
    client = _open("Couldn't remove your rating")
    try:
        client.remove_rating_from_element(guid)
    except Exception as exc:
        raise _refuse("Couldn't remove your rating", exc)
    return _ratings(client, guid)


# ── Comments ───────────────────────────────────────────────────────────────────

_COMMENT_TYPES = {
    "STANDARD_COMMENT", "QUESTION", "ANSWER",
    "SUGGESTION", "USAGE_EXPERIENCE", "REQUIREMENT", "OTHER",
}


class CommentRequest(BaseModel):
    comment_type: str = "STANDARD_COMMENT"
    text: str


def _comments_list(client, guid: str) -> list[dict]:
    """The comments on an element. Raises when they can't be read."""
    out = []
    for elem in _elements(client.get_attached_comments(guid, output_format="JSON")):
        hdr = elem.get("elementHeader") or {}
        versions = hdr.get("versions") or {}
        props = elem.get("properties") or {}
        # Egeria stores comment text as "description" in CommentProperties
        text = props.get("description") or props.get("text") or ""
        out.append({
            "guid":        hdr.get("guid", ""),
            "commentType": props.get("commentType", "STANDARD_COMMENT"),
            "text":        text,
            "createdBy":   versions.get("createdBy", ""),
            "createTime":  versions.get("createTime", ""),
        })
    return out


def _comments_after(client, guid: str) -> dict:
    """The comments after a change that worked. If they can't be read again the change still stands, so say that."""
    try:
        return {"comments": _comments_list(client, guid), "error": ""}
    except Exception as exc:
        return {"comments": None, "error": _refuse("That worked, but the comments couldn't be read again", exc).detail}


@router.get("/api/egeria-feedback/{guid}/comments", summary="List comments on an element")
def get_comments(guid: str):
    try:
        return {"comments": _comments_list(_get_client(), guid), "error": ""}
    except Exception as exc:
        raise _refuse("Couldn't read the comments", exc)


@router.post("/api/egeria-feedback/{guid}/comments", summary="Add a comment to an element")
def add_comment(guid: str, req: CommentRequest):
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="Comment text is required")
    if req.comment_type not in _COMMENT_TYPES:
        raise HTTPException(status_code=400, detail=f"Invalid comment_type: {req.comment_type!r}")
    client = _open("Couldn't add the comment")
    try:
        client.add_comment_to_element(
            element_guid=guid,
            comment=req.text.strip(),
            comment_type=req.comment_type,
        )
    except Exception as exc:
        raise _refuse("Couldn't add the comment", exc)
    return _comments_after(client, guid)


@router.put(
    "/api/egeria-feedback/{guid}/comments/{comment_guid}",
    summary="Update a comment",
)
def update_comment_endpoint(guid: str, comment_guid: str, req: CommentRequest):
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="Comment text is required")
    if req.comment_type not in _COMMENT_TYPES:
        raise HTTPException(status_code=400, detail=f"Invalid comment_type: {req.comment_type!r}")
    client = _open("Couldn't save the comment")
    try:
        # Egeria requires qualifiedName in the update body even for merge updates.
        # Fetch it from the existing comment so we can include it.
        existing = client.get_comment_by_guid(comment_guid, output_format="JSON")
        if isinstance(existing, dict):
            existing_props = existing.get("properties") or {}
        else:
            existing_props = {}
        qualified_name = existing_props.get("qualifiedName") or f"Comment::{comment_guid}"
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
    return _comments_after(client, guid)


@router.delete(
    "/api/egeria-feedback/{guid}/comments/{comment_guid}",
    summary="Remove a comment",
)
def delete_comment(guid: str, comment_guid: str):
    client = _open("Couldn't delete the comment")
    try:
        client.remove_comment_from_element(comment_guid)
    except Exception as exc:
        raise _refuse("Couldn't delete the comment", exc)
    return _comments_after(client, guid)
