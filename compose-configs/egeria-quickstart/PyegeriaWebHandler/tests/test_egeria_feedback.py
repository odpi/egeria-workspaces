# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the ODPi Egeria project.
"""Likes, ratings and comments: what can't be read is said with the reason, never shown as none, and a change that Egeria
refuses is reported and changes nothing on the page. The two widgets (static/egeria-shared-ui.js) run under node."""
import json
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
    def add_comment_to_element(self, element_guid, comment, comment_type): self._do("add")
    def update_comment(self, comment_guid, body): self._do("update")
    def remove_comment_from_element(self, comment_guid): self._do("remove")

    def get_comment_by_guid(self, guid, output_format="JSON"):
        return self._do("one", next((c for c in self.comments if c["elementHeader"]["guid"] == guid), "No elements found"))


@pytest.fixture
def egeria(monkeypatch):
    fake = Fake()
    monkeypatch.setattr(fb, "_get_client", lambda: fake)
    return fake


def token_for(user):
    import base64
    body = base64.urlsafe_b64encode(json.dumps({"sub": user}).encode()).decode().rstrip("=")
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
    assert api.get(COMMENTS).json() == {"comments": [], "error": ""}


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


def widget(answers, steps):
    """Run `steps` (JavaScript, an async body that pushes to `out`) against the shared script. `answers`: [status, body] in turn."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    src = (HERE / "static" / "egeria-shared-ui.js").read_text()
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
    assert "No comments yet." in widget([[200, {"comments": [], "error": ""}]], DRAW.replace("PROPS", SIGNED) + "out = text(t);")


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
