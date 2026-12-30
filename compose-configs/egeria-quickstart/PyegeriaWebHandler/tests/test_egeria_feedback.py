# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the ODPi Egeria project.
"""Likes, ratings and comments: what can't be read is said with the reason, never shown as none, and a change that Egeria
refuses is reported and changes nothing on the page. Changes are made as the person signed in, and nobody else's comment can
be edited; an administrator may delete one. The two widgets (static/egeria-shared-ui.js) run under node."""
import ast
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import egeria_auth
import egeria_feedback_handler as fb

HERE = Path(__file__).resolve().parent.parent
ONE = "/api/egeria-feedback/g1"
COMMENTS = f"{ONE}/comments"


class EgeriaError(Exception):
    def __init__(self, code, msg_id="", named=""):
        super().__init__("https://platform.example:9443 internal detail")
        self.related_http_code, self.egeria_message_id = code, msg_id
        self.additional_info = {"exceptionClassName": named} if named else {}


def comment(guid, by, text="hello", kind="STANDARD_COMMENT"):
    return {"elementHeader": {"guid": guid, "versions": {"createdBy": by, "createTime": "2026-12-24T10:00:00Z"}},
            "properties": {"qualifiedName": f"Comment::{guid}", "description": text, "commentType": kind}}


class Fake:
    """An Egeria with one element. `fail` maps a call's name to what it raises."""
    user_id = "service"

    def __init__(self):
        self.fail, self.calls = {}, []
        self.comments = [comment("c1", "erin"), comment("c2", "peter")]
        self.likes = [{"elementHeader": {"versions": {"createdBy": "erin"}}}]
        self.ratings = [{"elementHeader": {"versions": {"createdBy": "peter"}}, "properties": {"starRating": "FOUR_STARS"}}]

    def _do(self, name, result=None):
        self.calls.append(name)
        if name in self.fail:
            raise self.fail[name]
        return result

    def get_attached_likes(self, guid): return self._do("likes", self.likes or "No elements found")
    def get_attached_ratings(self, guid): return self._do("ratings", self.ratings or "No elements found")
    def get_attached_comments(self, guid, output_format="JSON"): return self._do("comments", self.comments or "No elements found")
    def add_like_to_element(self, guid): self._do("like")
    def remove_like_from_element(self, guid): self._do("unlike")
    def add_rating_to_element(self, guid, is_public, body): self._do("rate")
    def remove_rating_from_element(self, guid): self._do("unrate")
    def add_comment_to_element(self, element_guid, comment, comment_type):
        self._do("add")
        self.added = (element_guid, comment, comment_type)
    def update_comment(self, comment_guid, body): self._do("update")
    def remove_comment_from_element(self, comment_guid): self._do("remove")

    def get_comment_by_guid(self, guid, output_format="JSON"):
        return self._do("one", next((c for c in self.comments if c["elementHeader"]["guid"] == guid), "No elements found"))


@pytest.fixture
def egeria(monkeypatch):
    fake = Fake()
    def client(caller):
        fake.acting_as = caller.user or "service"
        return fake
    monkeypatch.setattr(fb, "_get_client", client)
    return fake


def token_for(user, **claims):
    import base64
    body = base64.urlsafe_b64encode(json.dumps({"sub": user, **claims}).encode()).decode().rstrip("=")
    return f"h.{body}.s"


@pytest.fixture
def api(egeria):
    app = FastAPI()
    app.add_middleware(egeria_auth.EgeriaTokenMiddleware)
    app.include_router(fb.router)
    client = TestClient(app)
    client.headers["X-Egeria-Token"] = token_for("erin")
    return client


# ── Reads ─────────────────────────────────────────────────────────────────────

REASONS = [("401", 401, "your sign-in has expired. Sign in again."), ("403", 403, "you don't have permission."),
           ("404", 404, "It may have been deleted."), ("500", 502, "Egeria reported an error.")]


@pytest.mark.parametrize("code, status, words", REASONS)
def test_comments_that_cant_be_read_say_why(egeria, api, code, status, words):
    egeria.fail["comments"] = EgeriaError(code)
    r = api.get(COMMENTS)
    assert r.status_code == status
    assert r.json()["detail"].startswith("Couldn't read the comments: ") and words in r.json()["detail"]
    assert "platform.example" not in r.text


def test_no_comments_is_an_empty_list_with_no_error(egeria, api):
    egeria.comments = []
    assert api.get(COMMENTS).json() == {"comments": [], "error": "", "canWrite": True}


def test_a_403_that_is_not_about_permission_is_not_called_that(egeria, api):
    egeria.fail["comments"] = EgeriaError("403", named="org.example.PropertyServerException")
    assert api.get(COMMENTS).status_code == 502


def test_without_a_sign_in_a_401_is_the_portals_own(egeria, api):
    egeria.fail["comments"] = EgeriaError("401")
    del api.headers["X-Egeria-Token"]
    r = api.get(COMMENTS)
    assert r.status_code == 502 and "the Portal's sign-in" in r.json()["detail"]


def test_likes_and_ratings_that_cant_be_read_are_null_with_the_reason_and_the_other_is_kept(egeria, api):
    egeria.fail["likes"] = EgeriaError("500")
    d = api.get(ONE).json()
    assert d["likes_count"] is None and d["likes_error"].startswith("Couldn't read the likes: ")
    assert d["ratings_count"] == 1 and d["avg_rating"] == 4.0 and d["ratings_error"] == ""
    egeria.fail = {"ratings": EgeriaError("403")}
    d = api.get(ONE).json()
    assert d["likes_count"] == 1 and d["my_like"] is True
    assert d["ratings_count"] is None and "you don't have permission" in d["ratings_error"]


def test_an_expired_sign_in_is_a_401_for_likes_and_ratings_too(egeria, api):
    egeria.fail["ratings"] = EgeriaError("401")
    assert api.get(ONE).status_code == 401


# ── Changes ───────────────────────────────────────────────────────────────────

def test_a_refused_delete_says_it_has_replies(egeria, api):
    egeria.fail["remove"] = EgeriaError("403", msg_id="OMAG-GENERIC-HANDLERS-403-005", named="InvalidParameterException")
    r = api.delete(f"{COMMENTS}/c1")
    assert r.status_code == 409 and r.json()["detail"] == "Couldn't delete the comment: it has replies. Delete those first."


def test_a_change_that_worked_is_not_called_failed_when_the_list_cant_be_read(egeria, api):
    egeria.fail["comments"] = EgeriaError("500")
    r = api.post(COMMENTS, json={"text": "hi"})
    assert r.status_code == 200 and "add" in egeria.calls
    assert r.json()["comments"] is None and r.json()["error"].startswith("That worked, but")


def test_a_like_or_rating_is_not_guessed_when_the_present_one_is_unknown(egeria, api):
    egeria.fail = {"likes": EgeriaError("500"), "ratings": EgeriaError("500")}
    assert api.post(f"{ONE}/like").status_code == 502
    assert api.post(f"{ONE}/rating", json={"star_rating": 3}).status_code == 502
    assert not {"like", "unlike", "rate", "unrate"} & set(egeria.calls)


def test_a_comment_that_cant_be_read_is_not_changed(egeria, api):
    egeria.fail["one"] = EgeriaError("500")
    assert api.delete(f"{COMMENTS}/c1").status_code == 502
    assert api.put(f"{COMMENTS}/c1", json={"text": "x"}).status_code == 502
    egeria.fail = {}
    assert api.delete(f"{COMMENTS}/gone").status_code == 404
    assert not {"remove", "update"} & set(egeria.calls)


# ── Who is asking ─────────────────────────────────────────────────────────────

WRITES = [("post", f"{ONE}/like", None), ("post", f"{ONE}/rating", {"star_rating": 3}), ("delete", f"{ONE}/rating", None),
          ("post", COMMENTS, {"text": "hi"}), ("put", f"{COMMENTS}/c1", {"text": "hi"}), ("delete", f"{COMMENTS}/c1", None)]


def send(api, method, path, body):
    return api.request(method.upper(), path, **({"json": body} if body else {}))


@pytest.mark.parametrize("method, path, body", WRITES)
def test_no_change_is_made_without_a_sign_in(egeria, api, method, path, body):
    del api.headers["X-Egeria-Token"]
    r = send(api, method, path, body)
    assert r.status_code == 401 and "you aren't signed in" in r.json()["detail"]
    assert egeria.calls == []


@pytest.mark.parametrize("method, path, body", WRITES)
def test_a_change_is_made_as_the_person_signed_in(egeria, api, method, path, body):
    assert send(api, method, path, body).status_code == 200
    assert egeria.acting_as == "erin"


def test_every_route_that_changes_something_is_in_that_list():
    changing = {(m, r.path) for r in fb.router.routes for m in r.methods if m not in ("GET", "HEAD")}
    assert len(changing) == len(WRITES), "add the new route to WRITES"


def test_without_a_sign_in_feedback_can_be_read_and_nothing_is_mine(egeria, api):
    del api.headers["X-Egeria-Token"]
    egeria.likes = [{"elementHeader": {"versions": {"createdBy": "service"}}}]
    d = api.get(ONE).json()
    assert d["likes_count"] == 1 and d["my_like"] is False and d["my_rating"] is None and d["canWrite"] is False
    d = api.get(COMMENTS).json()
    assert d["canWrite"] is False and len(d["comments"]) == 2
    assert not any(c["canEdit"] or c["canDelete"] for c in d["comments"])


def test_only_your_own_comments_can_be_edited_or_deleted(egeria, api):
    may = {c["guid"]: (c["canEdit"], c["canDelete"]) for c in api.get(COMMENTS).json()["comments"]}
    assert may == {"c1": (True, True), "c2": (False, False)}
    r = api.put(f"{COMMENTS}/c2", json={"text": "x"})
    assert r.status_code == 403 and r.json()["detail"] == "Couldn't save the comment: you can edit only your own comments."
    r = api.delete(f"{COMMENTS}/c2")
    assert r.status_code == 403 and r.json()["detail"] == "Couldn't delete the comment: you can delete only your own comments."
    assert not {"remove", "update"} & set(egeria.calls)


def test_an_administrator_can_delete_but_not_edit_someone_elses(egeria, api, monkeypatch):
    monkeypatch.setattr(fb, "_is_portal_admin", lambda request, caller: True)
    may = {c["guid"]: (c["canEdit"], c["canDelete"]) for c in api.get(COMMENTS).json()["comments"]}
    assert may == {"c1": (True, True), "c2": (False, True)}
    assert api.delete(f"{COMMENTS}/c2").status_code == 200 and egeria.acting_as == "erin"
    assert api.put(f"{COMMENTS}/c2", json={"text": "x"}).status_code == 403


def test_your_like_does_not_touch_someone_elses(egeria, api):
    api.headers["X-Egeria-Token"] = token_for("peter")
    assert api.post(f"{ONE}/like").status_code == 200
    assert "like" in egeria.calls and "unlike" not in egeria.calls


@pytest.mark.parametrize("demo, managed, role, listed, expected", [
    (True, False, "admin", (), True), (True, False, "user", (), False), (True, False, "curator", (), False),
    (False, True, "admin", (), True), (False, True, "user", (), False),
    (False, False, None, (), False), (False, False, None, ("erin",), True)])
def test_who_is_an_administrator(monkeypatch, demo, managed, role, listed, expected):
    import demo_config
    import demo_feedback_handler as dfh
    for module in (demo_config, dfh):
        monkeypatch.setattr(module, "DEMO_MODE", demo, raising=False)
        monkeypatch.setattr(module, "SERVER_MANAGED_AUTH", managed, raising=False)
    monkeypatch.setenv("EGERIA_ADMIN_USERS", ", ".join(sorted(listed or ())))      # as the stack sets it
    monkeypatch.setattr(dfh, "_jwt_payload", lambda request: {"sub": "someone", "role": role} if role else {})
    assert fb._is_portal_admin(None, fb.Caller("erin", "t")) is expected


def test_where_the_server_manages_the_sign_in_its_token_is_used(egeria, api, monkeypatch):
    import demo_config
    import demo_feedback_handler as dfh
    del api.headers["X-Egeria-Token"]
    monkeypatch.setattr(dfh, "_jwt_payload", lambda request: {"sub": "peter", "role": "user", "egeria_token": token_for("peter")})
    monkeypatch.setattr(demo_config, "SERVER_MANAGED_AUTH", False)
    assert api.post(f"{ONE}/like").status_code == 401, "only where the server manages the sign-in"
    monkeypatch.setattr(demo_config, "SERVER_MANAGED_AUTH", True)
    for method, path, body in WRITES:
        assert send(api, method, path, body).status_code == 403, "a change without the page's own header"
    assert egeria.calls == []
    api.headers[fb.PAGE_HEADER] = "1"
    assert api.post(f"{ONE}/like").status_code == 200 and egeria.acting_as == "peter"
    monkeypatch.setattr(dfh, "_jwt_payload", lambda request: {})
    assert api.post(f"{ONE}/like").status_code == 401


def test_an_expired_sign_in_is_refused_with_sign_in_again(egeria, api):
    api.headers["X-Egeria-Token"] = token_for("erin", exp=1)
    for method, path, body in WRITES + [("get", COMMENTS, None), ("get", ONE, None)]:
        r = send(api, method, path, body)
        assert r.status_code == 401 and r.json()["detail"].endswith(fb.SIGN_IN_AGAIN)
    assert egeria.calls == []


# ── The widgets ───────────────────────────────────────────────────────────────

HARNESS = r"""
var slots = [], deps = [], i, e, queue = [];
var React = {
  createContext: function(v) { return { value: v }; }, useContext: function(c) { return c.value; },
  useState: function(v) { var k = i++; if (!(k in slots)) slots[k] = typeof v === 'function' ? v() : v;
    return [slots[k], function(n) { slots[k] = typeof n === 'function' ? n(slots[k]) : n; }]; },
  useEffect: function(f, d) { var k = e++, was = deps[k];
    if (was && d && was.every(function(x, j) { return x === d[j]; })) return; deps[k] = d; queue.push(f); },
  useRef: function(v) { return React.useState({ current: v })[0]; }, useMemo: function(f) { return f(); }, useCallback: function(f) { return f; },
  Fragment: 'f', createElement: function(type, props) { return { type: type, props: props || {}, kids: [].slice.call(arguments, 2) }; } };
var window = { addEventListener: function() {}, removeEventListener: function() {}, location: { search: '', hash: '', pathname: '' } };
var document = { addEventListener: function() {}, documentElement: { style: {} }, getElementById: function() { return null; }, body: {},
  createElement: function() { return { style: {} }; }, head: { appendChild: function() {} }, querySelector: function() { return null; } };
var storage = { getItem: function() { return null; }, setItem: function() {}, removeItem: function() {} };
var localStorage = storage, sessionStorage = storage, location = window.location, history = { replaceState: function() {} };
"""

RUN = r"""
CurrentNotAsOfNote = function() { return null; };
var asked = [];
fetch = function(url, opts) { opts = opts || {}; asked.push([opts.method || 'GET', url.split('?')[0], opts.body || null, (opts.headers || {})['X-Egeria-Token'] || null]);
  var a = ANSWERS.shift(); return Promise.resolve({ ok: a[0] < 400, status: a[0], json: function() { return Promise.resolve(a[1]); } }); };
function draw(W, props) { i = 0; e = 0; var t = W(props); queue.splice(0).forEach(function(f) { f(); }); return t; }
function walk(n, f) { if (n == null || n === false) return; if (Array.isArray(n)) return n.forEach(function(x) { walk(x, f); });
  f(n); if (n.kids) walk(n.kids, f); }
function text(t) { var out = []; walk(t, function(n) { if (typeof n === 'string' || typeof n === 'number') out.push(String(n)); }); return out; }
function find(t, test) { var hit = []; walk(t, function(n) { if (n && n.props && test(n)) hit.push(n); }); return hit; }
function button(t, label) { return find(t, function(n) { return n.type === 'button' && n.kids[0] === label; }); }
function later() { return new Promise(function(r) { setTimeout(r, 5); }); }
"""


def widget(answers, steps, base=HERE):
    """Run `steps` (JavaScript, an async body that pushes to `out`) against the shared script. `answers`: [status, body] in turn."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    src = (base / "static" / "egeria-shared-ui.js").read_text()
    js = HARNESS + src + f"\nvar ANSWERS = {json.dumps(answers)};\n" + RUN + \
        "(async function() { var out = [];\n" + steps + "\nconsole.log('RESULT' + JSON.stringify(out)); })();"
    done = subprocess.run([node, "-"], input=js, capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr[-2000:]
    return json.loads(done.stdout.split("RESULT")[1])


def shown(guid, by, text="hello", **more):
    return {"guid": guid, "commentType": "STANDARD_COMMENT", "text": text, "createdBy": by, "createTime": "", **more}


DRAW = "var P = PROPS, W = EgeriaCommentsSection; draw(W, P); await later(); var t = draw(W, P);\n"
SIGNED = "{ guid: 'g1', creds: { userId: 'erin', token: 'tok' } }"


def test_the_section_says_why_and_never_no_comments_yet():
    words = widget([[502, {"detail": "Couldn't read the comments: why."}]], DRAW.replace("PROPS", SIGNED) + "out = text(t);")
    assert "Couldn't read the comments: why." in words and "No comments yet." not in words and "0" not in words
    assert "No comments yet." in widget([[200, {"comments": [], "error": "", "canWrite": True}]], DRAW.replace("PROPS", SIGNED) + "out = text(t);")


def test_a_refused_delete_leaves_the_list_and_says_so():
    mine = shown("c1", "erin", canEdit=True, canDelete=True)
    words = widget([[200, {"comments": [mine], "error": "", "canWrite": True}], [409, {"detail": "Couldn't delete the comment: it has replies."}]],
                   DRAW.replace("PROPS", SIGNED) + "button(t, 'Delete')[0].props.onClick(); await later(); out = text(draw(W, P));")
    assert "hello" in words and "Couldn't delete the comment: it has replies." in words and "No comments yet." not in words


def test_a_refused_comment_keeps_what_was_typed():
    steps = DRAW.replace("PROPS", SIGNED) + """
find(t, function(n) { return n.type === 'textarea'; })[0].props.onChange({ target: { value: 'my words' } });
t = draw(W, P); button(t, 'Post')[0].props.onClick(); await later(); t = draw(W, P);
out = [find(t, function(n) { return n.type === 'textarea'; })[0].props.value, text(t).join(' ')];"""
    typed, words = widget([[200, {"comments": [], "error": "", "canWrite": True}], [403, {"detail": "Couldn't add the comment: no."}]], steps)
    assert typed == "my words" and "Couldn't add the comment: no." in words


def test_likes_that_cant_be_read_are_not_shown_as_none():
    answer = {"likes_count": None, "my_like": None, "likes_error": "Couldn't read the likes: why.",
              "avg_rating": None, "ratings_count": 0, "my_rating": None, "ratings_error": "", "canWrite": True}
    words = widget([[200, answer]], DRAW.replace("PROPS", SIGNED).replace("EgeriaCommentsSection", "EgeriaFeedbackWidget") + "out = text(t);")
    assert "♥ ?" in words and "Couldn't read the likes: why." in words


IN_CONTEXT = "{ guid: 'g1' }"
PROVIDE = "CredContext.value = { userId: 'erin', token: 'tok' };\n"
TWO = [shown("c1", "erin", canEdit=True, canDelete=True), shown("c2", "peter", canEdit=False, canDelete=False)]


def test_a_screen_that_passes_nothing_uses_the_pages_sign_in():
    out = widget([[200, {"comments": TWO, "error": "", "canWrite": True}]], PROVIDE + DRAW.replace("PROPS", IN_CONTEXT) +
                 "out = [asked[0][3], button(t, 'Edit').length, button(t, 'Delete').length, button(t, 'Post').length];")
    assert out == ["tok", 1, 1, 1]
    likes = {"likes_count": 1, "my_like": False, "likes_error": "", "avg_rating": None, "ratings_count": 0, "my_rating": None,
             "ratings_error": "", "canWrite": True}
    steps = PROVIDE + DRAW.replace("PROPS", IN_CONTEXT).replace("EgeriaCommentsSection", "EgeriaFeedbackWidget")
    assert widget([[200, likes]], steps + "out = [asked[0][3]];") == ["tok"]


def test_someone_not_signed_in_can_only_read():
    steps = DRAW.replace("PROPS", IN_CONTEXT) + "out = [asked[0][3], button(t, 'Post').length, button(t, 'Edit').length, text(t).join(' ')];"
    token, posts, edits, words = widget([[200, {"comments": TWO, "error": "", "canWrite": False}]], steps)
    assert token is None and posts == 0 and edits == 0 and "hello" in words and "Sign in to comment." in words


def test_an_administrator_sees_delete_on_someone_elses_comment_and_no_edit():
    other = shown("c2", "peter", canEdit=False, canDelete=True)
    steps = PROVIDE + DRAW.replace("PROPS", IN_CONTEXT) + "out = [button(t, 'Edit').length, button(t, 'Delete').length];"
    assert widget([[200, {"comments": [other], "error": "", "canWrite": True}]], steps) == [0, 1]


def test_an_expired_sign_in_keeps_what_was_typed_and_says_sign_in_again():
    steps = PROVIDE + DRAW.replace("PROPS", IN_CONTEXT) + """
function box() { return find(t, function(n) { return n.type === 'textarea'; })[0]; }
box().props.onChange({ target: { value: 'my words' } });
t = draw(W, P); button(t, 'Post')[0].props.onClick(); await later(); t = draw(W, P);
out = [box().props.value, text(t).join(' ')];"""
    typed, words = widget([[200, {"comments": [], "error": "", "canWrite": True}],
                           [401, {"detail": "Couldn't add the comment: " + fb.SIGN_IN_AGAIN}]], steps)
    assert typed == "my words" and "Sign in again." in words


# ── Every screen that shows a widget has the sign-in ──────────────────────────

FRESH = HERE.parents[1] / "egeria-freshstart" / "PyegeriaWebHandler"
WIDGET = re.compile(r"\((?:EgeriaFeedbackWidget|EgeriaCommentsSection|GlossaryTermDetail),\s*\{([^}]*)\}")


@pytest.mark.parametrize("base", [HERE, FRESH], ids=["quickstart", "freshstart"])
def test_the_star_names_are_egerias(base):
    """Egeria's StarRating, lowest first. An unknown name reads as no rating at all, as NOT_RECOMMENDED did."""
    tree = ast.parse((base / "egeria_feedback_handler.py").read_text(encoding="utf-8"))
    stars = next(ast.literal_eval(n.value) for n in tree.body
                 if isinstance(n, ast.AnnAssign) and getattr(n.target, "id", "") == "_STAR_MAP")
    assert stars == {"NOT_RECOMMENDED": 0, "ONE_STAR": 1, "TWO_STARS": 2, "THREE_STARS": 3, "FOUR_STARS": 4,
                     "FIVE_STARS": 5}


def test_the_lowest_rating_is_read_back(egeria):
    egeria.ratings[0]["properties"]["starRating"] = "NOT_RECOMMENDED"
    assert fb._star_int(egeria.ratings[0]) == 0
    assert fb._ratings_info(egeria, "g1", "peter") == (None, 1, 0, 1)


def test_not_recommended_is_counted_beside_the_average(egeria):
    egeria.ratings.append({"elementHeader": {"versions": {"createdBy": "erin"}}, "properties": {"starRating": "NOT_RECOMMENDED"}})
    assert fb._ratings_info(egeria, "g1", "erin") == (4.0, 2, 0, 1)      # the average is of the stars given


RATED = {"likes_count": 0, "my_like": False, "likes_error": "", "my_rating": None, "ratings_error": "", "canWrite": True}


@pytest.mark.parametrize("base", [HERE, FRESH], ids=["quickstart", "freshstart"])
@pytest.mark.parametrize("answer, seen, title", [
    ({"avg_rating": None, "ratings_count": 1, "my_rating": 0, "not_recommended": 1}, ["Not recommended"], "Change your rating"),
    ({"avg_rating": None, "ratings_count": 2, "not_recommended": 2}, ["Not recommended (2)"], "Rate this"),
    ({"avg_rating": 4.0, "ratings_count": 3, "not_recommended": 1}, ["★★★★☆", "(2)", "Not recommended (1)"], "Rate this"),
    ({"avg_rating": 4.0, "ratings_count": 1, "not_recommended": 0}, ["★★★★☆"], "Rate this"),
    ({"avg_rating": None, "ratings_count": 0, "not_recommended": 0}, ["Rate ★"], "Rate this"),
])
def test_not_recommended_is_said_in_words(base, answer, seen, title):
    steps = DRAW.replace("PROPS", SIGNED).replace("EgeriaCommentsSection", "EgeriaFeedbackWidget") + \
        "out = [text(t), find(t, function(n) { return n.props.title; }).map(function(n) { return n.props.title; })];"
    words, titles = widget([[200, {**RATED, **answer}]], steps, base)
    assert words[words.index("|") + 1:] == seen and title in titles


@pytest.mark.parametrize("base", [HERE, FRESH], ids=["quickstart", "freshstart"])
def test_every_page_that_shows_likes_or_comments_provides_its_sign_in(base):
    seen = 0
    for page in sorted(base.glob("*.html")):
        src = page.read_text(encoding="utf-8")
        uses = WIDGET.findall(src)
        if not uses:
            continue
        seen += 1
        app = src[src.rindex("\nfunction App("):]
        assert "(CredContext.Provider, { value: creds }" in app, f"{page.name} shows likes or comments without its sign-in"
        assert len(re.findall(r"ReactDOM\.(?:createRoot|render)\((?:document|React)", src)) == 1, f"{page.name} has a second root"
        for props in uses:                                           # an override may only be the page's own sign-in
            assert "creds" not in props or "creds: creds" in props, f"{page.name}: {props}"
    assert seen == (4 if base == HERE else 3)


@pytest.mark.parametrize("base", [HERE, FRESH], ids=["quickstart", "freshstart"])
def test_the_portals_sign_in_cookie_is_not_sent_with_another_sites_changes(base):
    """Where the server manages the sign-in, a change rests on this cookie alone."""
    set_by = {p.name: ast.parse(p.read_text(encoding="utf-8")) for p in base.glob("*.py")}
    calls = [(name, n) for name, tree in set_by.items() for n in ast.walk(tree)
             if isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "set_cookie"
             and n.args and getattr(n.args[0], "value", None) in ("demo_token", "fs_token")]
    assert calls
    for name, call in calls:
        given = {k.arg: getattr(k.value, "value", None) for k in call.keywords}
        assert str(given.get("samesite")).lower() in ("lax", "strict") and given.get("httponly") is True, f"{name}:{call.lineno}"


def test_a_change_without_a_token_of_its_own_says_it_comes_from_the_page():
    """Freshstart's pages hold no token: the header lets the server use the sign-in cookie for a change."""
    steps = """
_portalAddsSignIn = function() { return Promise.resolve(true); };
var sent = [], was = fetch; fetch = function(url, opts) { sent.push([(opts || {}).method || 'GET', ((opts || {}).headers || {})]); return was(url, opts); };
await _feedbackJson('/api/x', {}, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' }, 'no');
await _feedbackJson('/api/x', {}, undefined, 'no'); out = sent;"""
    assert widget([[200, {}], [200, {}]], steps) == [
        ["POST", {"X-Portal-Page": "1", "Content-Type": "application/json"}], ["GET", {}]]


# ── Replies ───────────────────────────────────────────────────────────────────

def related(element, kind="AttachedComment", nested=None):
    return {"relationshipHeader": {"type": {"typeName": kind}}, "relatedElement": element, **({"nestedElements": nested} if nested else {})}


def at(element, when):
    element["elementHeader"]["versions"]["createTime"] = when
    return element


def test_replies_are_under_the_comment_they_answer_oldest_first(egeria, api):
    note = related(comment("n1", "erin", "a note"))
    question = {**at(comment("q", "peter", "why?", "QUESTION"), "2026-12-24T09:00:00Z"), "comments": [
        related(at(comment("a2", "peter", "second", "ANSWER"), "2026-12-24T12:00:00Z")),
        related(at(comment("a1", "erin", "first", "ANSWER"), "2026-12-24T11:00:00Z"), nested=[note]),
        related(comment("t", "erin"), kind="AttachedTag")]}
    egeria.comments = [question, at(comment("c9", "erin"), "2026-12-24T13:00:00Z")]
    got = api.get(COMMENTS).json()["comments"]
    assert [c["guid"] for c in got] == ["c9", "q"], "the newest comment first"
    assert [(r["guid"], r["canEdit"], [n["guid"] for n in r["replies"]]) for r in got[1]["replies"]] == [("a1", True, ["n1"]), ("a2", False, [])]
    assert egeria.calls == ["comments"], "one read"


@pytest.mark.parametrize("asked, kind", [("QUESTION", "ANSWER"), ("STANDARD_COMMENT", "STANDARD_COMMENT"), ("SUGGESTION", "STANDARD_COMMENT")])
def test_a_reply_goes_on_the_comment_and_a_reply_to_a_question_is_an_answer(egeria, api, asked, kind):
    egeria.comments = [comment("c2", "peter", kind=asked)]
    r = api.post(COMMENTS, json={"text": " because ", "reply_to": "c2"})
    assert r.status_code == 200 and egeria.added == ("c2", "because", kind) and egeria.acting_as == "erin"


def test_a_reply_to_a_comment_that_is_gone_says_so_and_adds_nothing(egeria, api):
    r = api.post(COMMENTS, json={"text": "x", "reply_to": "gone"})
    assert r.status_code == 404 and r.json()["detail"].startswith("Couldn't add the comment: ") and "add" not in egeria.calls


THREAD = [shown("q", "peter", "why?", commentType="QUESTION", canEdit=False, canDelete=False,
                replies=[shown("a1", "erin", "because", commentType="ANSWER", canEdit=True, canDelete=True, replies=[])])]


def test_the_page_shows_replies_and_offers_answer_on_a_question_only():
    out = widget([[200, {"comments": THREAD, "error": "", "canWrite": True}]], DRAW.replace("PROPS", SIGNED) +
                 "out = [text(t), button(t, 'Answer').length, button(t, 'Reply').length, button(t, 'Edit').length];")
    words, *counts = out
    assert words.index("why?") < words.index("because") and "2" in words and counts == [1, 0, 1]


def test_a_reply_is_sent_and_one_that_fails_keeps_what_was_typed():
    steps = DRAW.replace("PROPS", SIGNED) + """
button(t, 'Answer')[0].props.onClick(); t = draw(W, P);
find(t, function(n) { return n.type === 'textarea'; })[0].props.onChange({ target: { value: 'my answer' } }); t = draw(W, P);
button(t, 'Post answer')[0].props.onClick(); await later(); t = draw(W, P);
out = [asked[1], text(t), find(t, function(n) { return n.type === 'textarea'; })[0].props.value];
button(t, 'Post answer')[0].props.onClick(); await later(); out.push(button(draw(W, P), 'Post answer').length);"""
    ok = [200, {"comments": THREAD, "error": "", "canWrite": True}]
    sent, words, typed, open_after = widget([ok, [401, {"detail": "Couldn't add the comment: sign in again."}], ok], steps)
    assert sent[0] == "POST" and json.loads(sent[2]) == {"text": "my answer", "reply_to": "q"}
    assert "Couldn't add the comment: sign in again." in words and typed == "my answer" and open_after == 0


def test_signed_out_there_is_no_reply_button():
    out = widget([[200, {"comments": THREAD, "error": "", "canWrite": False}]], DRAW.replace("PROPS", SIGNED) + "out = [button(t, 'Answer').length];")
    assert out == [0]
