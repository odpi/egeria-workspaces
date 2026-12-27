# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the ODPi Egeria project.
"""＋ Add to working set, on a resource's own page, says when Egeria refuses (resource-browser.html, under node).

A refusal of the one resource comes back as a 207, which the browser counts as a success. The page used to ignore it, so
the box stayed unticked and nothing was said. The real AddToList runs here, with stand-ins for the page's helpers.
Skipped without node."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

_PAGE = (Path(__file__).resolve().parent.parent / "resource-browser.html").read_text()
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")

_REFUSED = "Not added: You don't have permission to do this."
_HELPERS = r"""
var API = '/api/resource-browser', slots = [], at = 0, sent = [], refreshed = 0;
function useState(v) { var i = at++; if (!(i in slots)) slots[i] = v; return [slots[i], function(x) { slots[i] = x; }]; }
var lists = { canWrite: true, mine: [{ guid: 'L1', displayName: 'Mine' }], memberOf: {} };
function useLists() { return lists; }
function el(tag, props) { return { tag: tag, props: props || {}, kids: Array.prototype.slice.call(arguments, 2) }; }
function refreshLists() { refreshed += 1; return REFRESH(); }
function sendJson(url, creds, method, body) { sent.push([method, url, body]); return ANSWER(url); }
function draw() { at = 0; return AddToList({ guid: 'g1', creds: {} }); }
function find(n, test) {
  if (Array.isArray(n)) { for (var i = 0; i < n.length; i++) { var f = find(n[i], test); if (f) return f; } return null; }
  if (!n || !n.tag) return null;
  return test(n) ? n : find(n.kids, test);
}
function said() { var e = find(draw(), function(n) { return n.props.className === 'rb-err'; }); return e ? e.kids[0] : ''; }
function settle() { return new Promise(function(r) { setTimeout(r, 20); }); }
draw(); slots[0] = true;                                // the menu is open
"""
_TICK = "find(draw(), function(n) { return n.props.type === 'checkbox'; }).props.onChange();"


def _fn(name: str) -> str:
    start = _PAGE.index(f"function {name}(")
    return _PAGE[start:_PAGE.index("\n}\n", start) + 3]


def _run(answer: str, act: str = _TICK, refresh: str = "function() { return Promise.resolve(); }"):
    js = "\n".join([_fn("notAddedText"), _fn("AddToList"), f"var ANSWER = {answer}, REFRESH = {refresh};", _HELPERS, act,
                    "settle().then(function() { console.log(JSON.stringify({ said: said(), sent: sent, refreshed: refreshed, busy: slots[3] })); });"])
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout.strip().splitlines()[-1])


def _answers(failed: str) -> str:
    return "function(url) { return Promise.resolve(/members$/.test(url) ? { guid: 'L1', failed: " + failed + " } : { guid: 'L2' }); }"


_REFUSAL = _answers("""{ g1: "You don't have permission to do this." }""")


def test_a_refusal_is_said():
    got = _run(_REFUSAL)
    assert got["said"] == _REFUSED
    assert got["sent"] == [["POST", "/api/resource-browser/lists/L1/members", {"guids": ["g1"], "rationale": None}]]
    assert got["refreshed"] == 1 and got["busy"] == ""


def test_a_refusal_is_said_for_a_new_working_set_too():
    got = _run(_REFUSAL, "slots[2] = 'New one'; find(draw(), function(n) { return n.tag === 'form'; }).props.onSubmit({ preventDefault: function() {} });")
    assert [s[1] for s in got["sent"]] == ["/api/resource-browser/lists", "/api/resource-browser/lists/L2/members"]
    assert got["said"] == _REFUSED


def test_a_refusal_stays_when_the_lists_cannot_be_read_again():
    # refreshLists never rejects: a failed read gives a record with `error`, and the control isn't drawn.
    assert _run(_REFUSAL, refresh="function() { lists = { error: 'offline', mine: [], memberOf: {} }; return Promise.resolve(lists); }")["said"] == _REFUSED


@pytest.mark.parametrize("failed", ["undefined", "null", "{}", "{ other: 'no' }"])
def test_an_added_resource_says_nothing(failed):
    assert _run(_answers(failed))["said"] == ""


def test_a_request_that_fails_as_a_whole_still_says_why():
    assert _run("function() { return Promise.reject(new Error('Sign in again')); }")["said"] == "Sign in again"
