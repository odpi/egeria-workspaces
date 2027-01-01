"""
SPDX-License-Identifier: Apache-2.0
Copyright Contributors to the ODPi Egeria project.

Opens My Egeria as the persona picked in the Portal.

static/open-my-egeria.html asks /handover for a ticket and sends the browser to
/my-egeria/?handover=<ticket>. My Egeria's server redeems the ticket here, directly over
egeria_network (MY_EGERIA_HANDOVER_URL in egeria-quickstart.yaml), and runs its app as that
persona. The password is never in a URL, a cookie or a log.

A ticket works once and for a minute. Tickets are kept in memory: the Portal runs as one
process, and one lost in a restart only means opening My Egeria again.

In DEMO_MODE /handover needs a verified Portal account; outside it, it is open, like the
Resource Explorer handoff. /redeem isn't for browsers: it refuses what comes through Apache.

In DEMO_MODE My Egeria also depends on the Portal sign-in it was opened from. The answer to
a ticket names a session, and My Egeria's server asks /redeem about it every few seconds.
It ends when the person signs out or signs in again, when the sign-in expires and when the account is disabled.
Sessions are in memory too: after a Portal restart, My Egeria is opened from the Portal again.
"""

import hashlib
import secrets
import time
from typing import NamedTuple

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, model_validator

from demo_auth_gate import EDGE_HEADER
from resource_explorer_handler import _load_personas, _require_verified_or_local

router = APIRouter(prefix="/api/my-egeria", tags=["my-egeria"])

TICKET_SECONDS = 60
_MAX_TICKETS = 1000


class _SignIn(NamedTuple):
    """The Portal sign-in that My Egeria was opened from."""
    account: str
    expires: float     # seconds since the epoch, as in its token
    token_hash: str    # which token it is, without keeping the token


_tickets: dict[str, tuple[float, str, _SignIn | None]] = {}  # ticket: (expires, persona id, sign-in)
_sessions: dict[str, _SignIn] = {}                           # session: the sign-in it depends on


class HandoverRequest(BaseModel):
    persona: str


class RedeemRequest(BaseModel):
    """A ticket to redeem, or a session to ask about."""
    ticket: str | None = None
    session: str | None = None

    @model_validator(mode="after")
    def _one_of_the_two(self):
        if (self.ticket is None) == (self.session is None):
            raise ValueError("Give a ticket or a session")
        return self


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _sign_in(request: Request) -> _SignIn:
    """The sign-in of a request whose account has just been checked."""
    from demo_auth_handler import _decode_jwt, _token_from_request
    token = _token_from_request(request)
    claims = _decode_jwt(token)
    return _SignIn(claims["sub"], claims["exp"], _hash(token))


def _lasts(sign_in: _SignIn) -> bool:
    from demo_auth_gate import _user_is_valid
    return sign_in.expires > time.time() and _user_is_valid(sign_in.account)


def end_sessions(token: str | None) -> None:
    """A Portal sign-in ended, or another replaced it: what was opened with it ends too."""
    token_hash = _hash(token or "")
    for kept, sign_in_of in ((_tickets, lambda value: value[2]), (_sessions, lambda value: value)):
        for key, value in list(kept.items()):
            sign_in = sign_in_of(value)
            if sign_in and sign_in.token_hash == token_hash:
                kept.pop(key, None)


@router.post("/handover", summary="Get the address that opens My Egeria as a persona")
def handover(request: Request, body: HandoverRequest):
    signed_in = _require_verified_or_local(request)
    if body.persona not in _load_personas():
        raise HTTPException(status_code=404, detail="Persona not found")
    now = time.monotonic()
    for ticket in [t for t, (expires, *_) in list(_tickets.items()) if expires < now]:
        _tickets.pop(ticket, None)
    if len(_tickets) >= _MAX_TICKETS:
        raise HTTPException(status_code=503, detail="Too many requests to open My Egeria. Try again in a minute.")
    ticket = secrets.token_urlsafe(32)
    _tickets[ticket] = (now + TICKET_SECONDS, body.persona, _sign_in(request) if signed_in else None)
    return {"url": f"/my-egeria/?handover={ticket}"}


@router.post("/redeem", include_in_schema=False)
def redeem(request: Request, body: RedeemRequest):
    if request.headers.get(EDGE_HEADER.decode()):
        raise HTTPException(status_code=404, detail="Not Found")
    if body.session is not None:
        sign_in = _sessions.get(body.session)
        if not sign_in or not _lasts(sign_in):
            _sessions.pop(body.session, None)
            raise HTTPException(status_code=404, detail="This sign-in has ended")
        return {}
    expires, persona_id, sign_in = _tickets.pop(body.ticket, (0.0, "", None))
    persona = _load_personas().get(persona_id) if expires >= time.monotonic() else None
    if not persona or (sign_in and not _lasts(sign_in)):
        raise HTTPException(status_code=404, detail="Unknown or expired ticket")
    person = {"user_id": persona_id, "password": persona["password"]}
    if sign_in:
        for old in [s for s, kept in list(_sessions.items()) if kept.expires <= time.time()]:
            _sessions.pop(old, None)
        person["session"] = secrets.token_urlsafe(32)
        _sessions[person["session"]] = sign_in
    return person
