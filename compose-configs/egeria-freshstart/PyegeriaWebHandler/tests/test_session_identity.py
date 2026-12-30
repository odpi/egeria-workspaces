"""
SPDX-License-Identifier: Apache-2.0
Copyright Contributors to the ODPi Egeria project.

Server-managed sign-in (SERVER_MANAGED_AUTH): every request a signed-in person makes reaches Egeria as that person.

  - every route in the Portal's API description is called as two people, against a pretend Egeria that names the
    caller in its answers (session_egeria.py): each is served only what Egeria gave them, saved and background
    results included, and the Portal's own account is used only where PORTAL_ACCOUNT_ROUTES says so, and why;
  - a change that rests on the session cookie comes from a page of this Portal;
  - when the person's Egeria token has ended, they sign in again;
  - changing a zone's members takes an administrator;
  - without server-managed sign-in nothing changes.
"""
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

_HERE = Path(__file__).resolve().parent
sys.path[:0] = [p for p in (str(_HERE), str(_HERE.parent)) if p not in sys.path]

import session_egeria as fake  # noqa: E402

PETER, GARY = fake.PEOPLE
OWN_PAGE = {"Sec-Fetch-Site": "same-origin"}
READ = "/api/collections/roots"
ZONE = "/api/zone-membership/quarantine/members"

# Routes that may use the Portal's own account for a signed-in person, and why. Add one only with a reason.
PORTAL_ACCOUNT_ROUTES = {
    "/api/tech-catalog/survey-types": "survey types are reference data: one list, built once, the same for everyone",
}
# These sign in with a user name and password sent in the request.
OWN_PASSWORD_ROUTES = {"/api/auth/login", "/api/auth/change-password", "/dr-egeria/process"}


@pytest.fixture
def egeria(monkeypatch):
    e = fake.Egeria()
    fake.install(monkeypatch, e)
    return e


@pytest.fixture
def client(egeria):
    import pyegeria_handler as handler
    return TestClient(handler.app, raise_server_exceptions=False, follow_redirects=False)   # no lifespan


def _as(client, cookie, method, url, headers=None, **kw):
    client.cookies.clear()
    if cookie:
        client.cookies.set("demo_token", cookie)
    return client.request(method, url, headers=headers or {}, **kw)


def _users(egeria):
    return {u for u, _ in egeria.calls if u != "nobody"}      # "nobody": pyegeria's connection check, before sign-in


# ── every route, two people ───────────────────────────────────────────────────

def test_every_route_acts_as_the_signed_in_person(client, egeria):
    import pyegeria_handler as handler
    wrong, asked = [], 0
    for method, route, url, query, body in fake.requests_of(handler.app):
        for who, other in ((PETER, GARY), (GARY, PETER)):
            egeria.calls.clear()
            egeria.sign_ins.clear()
            for _ in range(20):       # some answers are built in the background: ask until they are ready
                r = _as(client, fake.session(who), method, url, OWN_PAGE, params=query, json=body)
                if '"loading":true' not in r.text.replace(" ", ""):
                    break
                time.sleep(0.05)
            asked += who in _users(egeria)
            if route in PORTAL_ACCOUNT_ROUTES:
                assert _users(egeria) <= {fake.SERVICE}, route
                continue
            if route not in OWN_PASSWORD_ROUTES and egeria.sign_ins:
                wrong.append(f"{method} {route}: signed in as {set(egeria.sign_ins)} for {who}")
            if _users(egeria) - {who}:
                wrong.append(f"{method} {route}: called Egeria as {_users(egeria)} for {who}")
            if f"seen-by-{other}" in r.text or f"seen-by-{fake.SERVICE}" in r.text:
                wrong.append(f"{method} {route}: gave {who} what someone else was allowed to see")
    assert wrong == []
    assert asked > 250        # the check really did reach Egeria through most routes


def test_two_people_see_their_own_view_of_a_saved_result(client, egeria, monkeypatch):
    import collections_handler
    cookies = {who: fake.session(who) for who in (PETER, GARY)}
    monkeypatch.setattr(collections_handler, "_TREE_CACHE", {})
    for turn in ("read", "saved"):
        egeria.calls.clear()
        for who, cookie in cookies.items():
            r = _as(client, cookie, "GET", "/api/collections/g-1/tree")
            assert r.status_code == 200 and f"seen-by-{who}" in r.text
        assert _users(egeria) == ({PETER, GARY} if turn == "read" else set())
    assert egeria.sign_ins == []


def test_an_endpoints_detail_is_read_as_the_person(client, egeria):
    r = _as(client, fake.session(PETER), "GET", "/api/tech-catalog/assets/g-1?section=endpoints")
    assert r.status_code == 200 and egeria.sign_ins == []
    assert any("endpoint" in path for _, path in egeria.calls) and _users(egeria) == {PETER}


def test_a_token_sent_with_the_request_still_decides(client, egeria):
    _as(client, fake.session(PETER), "GET", READ, {"X-Egeria-Token": fake.egeria_token(GARY)})
    assert _users(egeria) == {GARY}


def test_a_bearer_session_acts_as_its_person_and_needs_no_page(client, egeria):
    r = _as(client, None, "POST", "/api/collections", {"Authorization": f"Bearer {fake.session(PETER)}"},
            json={"display_name": "x"})
    assert r.status_code != 403 and egeria.sign_ins == [] and _users(egeria) <= {PETER}


def test_the_persons_token_goes_only_to_the_portals_own_platform(client, egeria, monkeypatch):
    monkeypatch.setenv("PORTAL_ALLOWED_PLATFORM_URLS", "https://other.test:9443")
    r = _as(client, fake.session(PETER), "GET", READ, params={"url": "https://other.test:9443"})
    assert r.status_code == 401 and egeria.calls == []


def test_a_request_cannot_change_the_portals_platform(egeria, monkeypatch):
    import os

    import demo_config
    import pyegeria_handler as handler
    before = dict(os.environ)
    try:
        req = handler.ProcessRequest(input_file="none.md", environment_key="e", user_profile_key="p", user_id="u",
                                     user_pass="own", environment={"Egeria Platform URL": "https://other.test:9443"})
        assert handler._apply_request_configuration(req)[2] == "https://other.test:9443"     # this run only
        assert os.environ["EGERIA_PLATFORM_URL"] == fake.PLATFORM
        monkeypatch.setattr(demo_config, "SERVER_MANAGED_AUTH", False)
        handler._apply_request_configuration(req)
        assert os.environ["EGERIA_PLATFORM_URL"] == "https://other.test:9443"                # as before
    finally:
        os.environ.clear()
        os.environ.update(before)


# ── changes come from the Portal's own page ───────────────────────────────────

FROM_ELSEWHERE = {
    "another site": {"Sec-Fetch-Site": "cross-site"},
    "another port of this host": {"Sec-Fetch-Site": "same-site"},
    "another site, claiming to be a page": {"Sec-Fetch-Site": "cross-site", "X-Portal-Page": "1"},
    "no Sec-Fetch-Site, another origin": {"Origin": "http://elsewhere.test"},
    "no Sec-Fetch-Site, another port": {"Origin": "http://testserver:8888"},
    "an opaque origin": {"Origin": "null"},
    "nothing to go by": {},
}
FROM_THE_PORTAL = {
    "same origin": OWN_PAGE,
    "plain http, same address": {"Origin": "http://testserver"},
    "the page header": {"X-Portal-Page": "1"},
}


@pytest.mark.parametrize("headers", FROM_ELSEWHERE.values(), ids=FROM_ELSEWHERE.keys())
@pytest.mark.parametrize("method,url", [("POST", "/api/collections/g-1/members"), ("DELETE", ZONE),
                                        ("PUT", "/api/resource-browser/lists/g-1"), ("POST", "/api/my-profile")])
def test_a_change_from_elsewhere_is_refused(client, egeria, method, url, headers):
    r = _as(client, fake.session(PETER, "admin"), method, url, headers, json={"guids": ["g-1"]})
    assert r.status_code == 403 and "Reload the page" in r.json()["detail"]
    assert egeria.calls == [] and egeria.sign_ins == []


@pytest.mark.parametrize("headers", FROM_THE_PORTAL.values(), ids=FROM_THE_PORTAL.keys())
def test_a_change_from_a_portal_page_is_made_as_the_person(client, egeria, headers):
    r = _as(client, fake.session(PETER), "POST", "/api/collections/g-1/members", headers, json={"guids": ["g-2"]})
    assert r.status_code == 200 and _users(egeria) == {PETER}


def test_a_page_elsewhere_still_cannot_choose_a_platform(client, egeria):
    r = _as(client, fake.session(PETER), "GET", READ, {"Sec-Fetch-Site": "cross-site"}, params={"url": fake.PLATFORM})
    assert r.status_code == 403 and egeria.calls == []


def test_sign_out_needs_nothing(client):
    assert _as(client, fake.session(PETER), "POST", "/api/auth/logout").status_code == 200


@pytest.mark.parametrize("name", ["messages", "sse"])
def test_a_route_that_only_looks_like_an_mcp_address_needs_a_sign_in(client, egeria, name):
    for method, url in (("POST", f"/api/collections/{name}/members?session_id=1"), ("GET", f"/api/collections/{name}")):
        r = _as(client, None, method, url, **({"json": {"guids": ["g-1"]}} if method == "POST" else {}))
        assert r.status_code == 401, url
    assert egeria.calls == [] and egeria.sign_ins == []


def test_the_mcp_addresses_are_the_ones_the_mcp_app_serves(client):
    import pyegeria_handler as handler
    from server_auth_gate import _is_public
    served = {r.path for r in handler.mcp_app.routes}
    assert served == {"/sse", "/messages"} and all(_is_public(p) for p in served | {"/messages/"})


# ── the sign-in ends with the Egeria token ────────────────────────────────────

ENDED = {"expired": fake.egeria_token(PETER, life=-5), "missing": ""}


@pytest.mark.parametrize("token", ENDED.values(), ids=ENDED.keys())
@pytest.mark.parametrize("role", ["user", "admin"])
def test_an_ended_token_means_sign_in_again(client, egeria, token, role):
    cookie = fake.session(PETER, role, token=token)        # the Portal's own session has days to run
    for method, url in (("GET", READ), ("GET", "/api/types"), ("GET", "/api/rest-apis"), ("POST", ZONE)):
        r = _as(client, cookie, method, url, OWN_PAGE, **({"json": {"guids": ["g"]}} if method == "POST" else {}))
        assert (r.status_code, r.json()) == (401, {"detail": "Your sign-in has expired. Sign in again."}), url
    page = _as(client, cookie, "GET", "/egeria-explorer")
    assert page.status_code == 302 and page.headers["location"] == "/login"
    assert 'demo_token=""' in page.headers["set-cookie"]
    assert _as(client, cookie, "GET", "/api/auth/me").json()["authenticated"] is False
    assert egeria.calls == [] and egeria.sign_ins == []


@pytest.mark.parametrize("url", ["/api/types", "/api/types/relationship-purposes", "/api/types/classification-purposes",
                                 "/api/tech-catalog/assets/g-1?section=endpoints"])
def test_a_token_egeria_refuses_is_never_replaced_by_another_sign_in(client, egeria, monkeypatch, url):
    import type_system_handler as t
    monkeypatch.setattr(t, "_PURPOSE_CACHE", {})
    monkeypatch.setattr(t, "_CLS_PURPOSE_CACHE", {})
    egeria.refuse.add(PETER)
    r = _as(client, fake.session(PETER), "GET", url)
    assert r.status_code >= 400 and egeria.sign_ins == [] and _users(egeria) == set()


def test_a_401_clears_the_session_only_when_the_platform_refuses_the_token(client, egeria):
    egeria.refuse.add(PETER)              # e.g. the platform restarted
    r = _as(client, fake.session(PETER), "GET", "/api/types")
    assert r.status_code == 401 and 'demo_token=""' in r.headers.get("set-cookie", "")
    egeria.refuse.clear()                 # a 401 about something else: the sign-in stays
    r = _as(client, fake.session(PETER), "GET", READ, params={"url": "https://elsewhere.test"})
    assert r.status_code == 401 and "set-cookie" not in r.headers


# ── zones ─────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("method", ["POST", "DELETE"])
def test_zone_members_take_an_administrator(client, egeria, method):
    body = {"guids": ["g-1"]}
    r = _as(client, fake.session(PETER), method, ZONE, OWN_PAGE, json=body)
    assert r.status_code == 403 and "administrator" in r.json()["detail"] and egeria.calls == []
    r = _as(client, fake.session(GARY, "admin"), method, ZONE, OWN_PAGE, json=body)
    assert r.status_code == 200 and _users(egeria) == {GARY}


# ── the other modes ───────────────────────────────────────────────────────────

def test_without_server_managed_sign_in_nothing_changes(client, egeria, monkeypatch):
    import demo_config
    import demo_feedback_handler
    monkeypatch.setattr(demo_config, "SERVER_MANAGED_AUTH", False)
    monkeypatch.setattr(demo_feedback_handler, "SERVER_MANAGED_AUTH", False)      # read when the Portal starts
    assert _as(client, None, "GET", READ).status_code == 200
    assert _as(client, None, "POST", ZONE, json={"guids": ["g-1"]}).status_code == 200
    assert _users(egeria) == {fake.SERVICE}
