"""
SPDX-License-Identifier: Apache-2.0
Copyright Contributors to the ODPi Egeria project.

Server-managed sign-in (SERVER_MANAGED_AUTH): every request a signed-in person makes reaches Egeria as that person.

  - every route in the Portal's API description is called as two people, against a pretend Egeria that names the
    caller in its answers (session_egeria.py): each is served only what Egeria gave them, saved and background
    results included, and the Portal's own account is used only where PORTAL_ACCOUNT_ROUTES says so, and why;
  - a change that rests on the session cookie comes from a page of this Portal;
  - when the person's Egeria token has ended, or Egeria no longer accepts it, they are told to sign in again, on an open page too;
  - changing a zone's members takes an administrator;
  - without server-managed sign-in nothing changes.
"""
import json
import re
import shutil
import subprocess
import sys
import threading
import time
from datetime import timedelta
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


def _background_done():
    """Wait for the counts the Overview starts in the background, so each person's calls are looked at in their own turn."""
    for t in threading.enumerate():
        if t.name.startswith("overview-"):
            t.join(30)
            assert not t.is_alive(), t.name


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
            _background_done()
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
    before, other = dict(os.environ), "https://other.test:9443"
    req = handler.ProcessRequest(input_file="none.md", environment_key="e", user_profile_key="p", user_id="u",
                                 user_pass="own", environment={"Egeria Platform URL": other})
    config = handler._run_configuration(req)
    assert (config.platform_url, config.platforms) == (other, ())           # this run only
    monkeypatch.setattr(demo_config, "SERVER_MANAGED_AUTH", False)
    assert handler._run_configuration(req).platforms == (other,)
    assert dict(os.environ) == before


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


AGAIN = (401, {"detail": "Your sign-in has expired. Sign in again."}, "ended")


def _said(r):
    return r.status_code, r.json(), r.headers.get("X-Portal-Sign-In")


@pytest.mark.parametrize("role", ["user", "admin"])
def test_after_a_restart_an_open_page_is_told_to_sign_in_again(client, egeria, role):
    cookie = fake.session(PETER, role)
    assert _as(client, cookie, "GET", READ).status_code == 200
    egeria.refuse.add(PETER)              # a restarted platform refuses every token it issued before
    for _ in range(2):                    # and again when the person presses Refresh a second time
        for url in ("/api/data-values", READ, "/api/types/names"):      # these answer 401, 500 and 502 themselves
            assert _said(_as(client, cookie, "GET", url)) == AGAIN, url
    assert _as(client, cookie, "GET", "/api/auth/me").json()["authenticated"] is False
    page = _as(client, cookie, "GET", "/egeria-explorer")
    assert page.status_code == 302 and page.headers["location"] == "/login" and 'demo_token=""' in page.headers["set-cookie"]
    assert egeria.sign_ins == []


def test_no_route_that_fails_shows_egerias_refusal(client, egeria, monkeypatch):
    import egeria_auth
    import pyegeria_handler as handler
    from server_auth_gate import _is_public, is_api_path
    egeria.refuse.add(PETER)
    wrong, failed = [], 0
    for method, route, url, query, body in fake.requests_of(handler.app):
        if _is_public(url) or not is_api_path(url) or route in OWN_PASSWORD_ROUTES:
            continue
        if (method, route) == ("POST", "/api/demo/config"):            # writes a file in the container, never asks Egeria
            continue
        monkeypatch.setattr(egeria_auth, "_REFUSED_TOKENS", {})        # each route finds out for itself
        r = _as(client, fake.session(PETER, "admin"), method, url, OWN_PAGE, params=query,
                **({"json": body} if body is not None else {}))
        if r.status_code >= 400:
            failed += 1
            if r.status_code != 401 or _said(r) != AGAIN:
                wrong.append(f"{method} {route}: {r.status_code} {r.text[:80]}")
    assert failed > 100 and wrong == []


def test_a_failure_about_something_else_leaves_the_sign_in_alone(client, egeria):
    cookie = fake.session(PETER)
    r = _as(client, cookie, "GET", READ, params={"url": "https://elsewhere.test"})
    assert r.status_code == 401 and "different platform" in r.json()["detail"] and "X-Portal-Sign-In" not in r.headers
    r = _as(client, cookie, "GET", "/api/audit/relationships", params={"type": "NoSuchType"})
    assert r.status_code == 400 and "NoSuchType" in r.json()["detail"]
    assert _as(client, cookie, "GET", READ).status_code == 200


def test_one_persons_ended_sign_in_leaves_the_others_alone(client, egeria):
    egeria.refuse.add(PETER)
    assert _said(_as(client, fake.session(PETER), "GET", READ)) == AGAIN
    assert _as(client, fake.session(GARY), "GET", READ).status_code == 200


def test_a_session_whose_own_time_is_up_says_so_too(client, egeria):
    """An ordinary user's session and their Egeria token both last 2 hours; the cookie stays a day longer so the page can say why."""
    assert _said(_as(client, fake.session(PETER, life=timedelta(seconds=-5)), "GET", READ)) == AGAIN
    for cookie in (None, "not-a-session", fake.session(PETER, life=timedelta(seconds=-5))[:-3] + "abc"):
        assert _said(_as(client, cookie, "GET", READ)) == (401, {"detail": "Authentication required"}, None)
    assert egeria.calls == []


@pytest.mark.parametrize("person", ["peterprofile", "bootstrap"])
@pytest.mark.parametrize("hours,kept", [(2, 26), (1, 25)])
def test_the_browser_keeps_the_cookie_for_a_day_after_the_sign_in_ends(client, egeria, monkeypatch, person, hours, kept):
    """An administrator's too, as the privacy page says."""
    import demo_auth_handler as auth
    monkeypatch.setattr(auth, "EGERIA_ADMIN_USERS", {"bootstrap"})
    made = fake.egeria_token
    monkeypatch.setattr(fake, "egeria_token", lambda user, life=hours * 3600: made(user, life))
    r = client.post("/api/auth/login", json={"user_id": person, "password": "pw"})
    assert r.status_code == 200 and r.json()["role"] == ("admin" if person == "bootstrap" else "user")
    age = int(re.search(r"Max-Age=(\d+)", r.headers["set-cookie"]).group(1))
    assert kept * 3600 - 60 <= age <= kept * 3600
    page = (_HERE.parent / "demo-privacy.html").read_text(encoding="utf-8")
    assert "up to 2 hours after you sign in" in page and "about a day after your sign-in ends" in page


def test_the_privacy_page_is_about_freshstart_not_the_public_demo():
    page = (_HERE.parent / "demo-privacy.html").read_text(encoding="utf-8").lower()
    assert "an administrator creates your account" in page
    assert [w for w in ("public demo", "coco", "bcrypt", "verification link", "password-reset link", "register for") if w in page] == []


# ── what the open page shows ──────────────────────────────────────────────────

_NOTICE = """
var added = [], handlers = {};
function El(t) { this.t = t; this.c = []; this.style = {}; this.setAttribute = function(k, v) { this[k] = v; }; this.appendChild = function(x) { this.c.push(x); }; }
var document = { body: null, createElement: function(t) { return new El(t); }, createTextNode: function(s) { return { textContent: s }; },
                 addEventListener: function(n, f) { handlers[n] = f; } };
var body = { appendChild: function(x) { added.push(x); } };
var answers = [[200, null], [401, null], [500, null], [401, 'ended'], [401, 'ended']], seen = [];
var window = { fetch: function() { var a = answers.shift(); return Promise.resolve({ status: a[0], headers: { get: function(n) { return n === 'X-Portal-Sign-In' ? a[1] : null; } } }); } };
"""


def test_the_open_page_shows_the_words_once_with_a_link(tmp_path):
    node = shutil.which("node")
    if not node:
        pytest.skip("node not available")
    js = (_HERE.parent / "static" / "sign-in-ended.js").read_text(encoding="utf-8")
    run = _NOTICE + js + js + """
(async function() {
  for (var i = 0; i < 3; i++) { seen.push((await window.fetch('/x')).status); }
  var before = added.length;
  await window.fetch('/x');                       // the page has no body yet: shown once it has
  var early = added.length; document.body = body; handlers.DOMContentLoaded();
  await window.fetch('/x');
  console.log(JSON.stringify({ seen: seen, before: before, early: early, n: added.length, role: added[0].role,
    text: added[0].c.map(function(x) { return x.textContent; }).join(''), href: added[0].c[1].href }));
})();"""
    r = subprocess.run([node, "-e", run], capture_output=True, text=True, timeout=20)
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == {"seen": [200, 401, 500], "before": 0, "early": 0, "n": 1, "role": "alert",
                                    "text": "Your sign-in has expired. Sign in again.", "href": "/login"}


def test_every_signed_in_page_loads_the_notice_first():
    pages = [p for p in sorted(_HERE.parent.glob("*.html")) if "/static/app-bar.js" in p.read_text(encoding="utf-8")]
    assert len(pages) >= 10
    for p in pages:
        scripts = re.findall(r'<script src="/static/([\w-]+\.js)\?v=', p.read_text(encoding="utf-8"))
        assert scripts[:2] == ["app-bar.js", "sign-in-ended.js"] and scripts.count("sign-in-ended.js") == 1, p.name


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
    assert _users(egeria) == {fake.SERVICE}
    # A change still needs the person's own Egeria sign-in (person_sign_in.py).
    assert _as(client, None, "POST", ZONE, json={"guids": ["g-1"]}).status_code == 401
