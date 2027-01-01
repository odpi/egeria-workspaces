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
"""

import secrets
import time

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from demo_auth_gate import EDGE_HEADER
from resource_explorer_handler import _load_personas, _require_verified_or_local

router = APIRouter(prefix="/api/my-egeria", tags=["my-egeria"])

TICKET_SECONDS = 60
_MAX_TICKETS = 1000
_tickets: dict[str, tuple[float, str]] = {}  # ticket: (expires, persona id)


class HandoverRequest(BaseModel):
    persona: str


class RedeemRequest(BaseModel):
    ticket: str


@router.post("/handover", summary="Get the address that opens My Egeria as a persona")
def handover(request: Request, body: HandoverRequest):
    _require_verified_or_local(request)
    if body.persona not in _load_personas():
        raise HTTPException(status_code=404, detail="Persona not found")
    now = time.monotonic()
    for ticket in [t for t, (expires, _) in list(_tickets.items()) if expires < now]:
        _tickets.pop(ticket, None)
    if len(_tickets) >= _MAX_TICKETS:
        raise HTTPException(status_code=503, detail="Too many requests to open My Egeria. Try again in a minute.")
    ticket = secrets.token_urlsafe(32)
    _tickets[ticket] = (now + TICKET_SECONDS, body.persona)
    return {"url": f"/my-egeria/?handover={ticket}"}


@router.post("/redeem", include_in_schema=False)
def redeem(request: Request, body: RedeemRequest):
    if request.headers.get(EDGE_HEADER.decode()):
        raise HTTPException(status_code=404, detail="Not Found")
    expires, persona_id = _tickets.pop(body.ticket, (0.0, ""))
    persona = _load_personas().get(persona_id) if expires >= time.monotonic() else None
    if not persona:
        raise HTTPException(status_code=404, detail="Unknown or expired ticket")
    return {"user_id": persona_id, "password": persona["password"]}
