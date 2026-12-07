"""PO-28: The Catalog dropped a ?guid= deep link when no persona/connection was set yet (seen 2026-11-16 on
rl-preview: the Resource Locator's "set in The Catalog" link landed on the Catalog home). With no persona the page
shows "Choose one at the Portal", and the trip to /portal comes back without ?guid=.

The pending guid is now kept until credentials are ready, opened once, and cleared once used. The helpers are taken
from tech-catalog.html and run under node with a fake localStorage; the App wiring is checked in the source.
Standalone; the node tests are skipped when node is not installed (the Portal container has none)."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PAGE = (ROOT / "tech-catalog.html").read_text()


def _block():
    grab = lambda pat: re.search(pat, PAGE, re.S).group(0)
    return "\n".join([
        grab(r"var CATALOG_PENDING_GUID_KEY = [^\n]*;"),
        grab(r"var CATALOG_PENDING_GUID_TTL_MS = [^\n]*;"),
        grab(r"function catalogPendingGuid\(search, store, now\) \{.*?\n\}"),
        grab(r"function catalogHoldPendingGuid\(guid, store, now\) \{.*?\n\}"),
        grab(r"function catalogClearPendingGuid\(store\) \{.*?\n\}"),
        grab(r"function catalogInitPendingGuid\(search, store, now\) \{.*?\n\}"),
        grab(r"function catalogTakePendingGuid\(ref, creds, store\) \{.*?\n\}"),
    ])


PRELUDE = """
function FakeStore() { this.d = {}; }
FakeStore.prototype.getItem = function (k) { return Object.prototype.hasOwnProperty.call(this.d, k) ? this.d[k] : null; };
FakeStore.prototype.setItem = function (k, v) { this.d[k] = String(v); };
FakeStore.prototype.removeItem = function (k) { delete this.d[k]; };
// One page load, as App does it: the pending guid into a ref (catalogInitPendingGuid), then the effect for each creds value.
function load(search, store, now, credsSeq) {
  var ref = { current: catalogInitPendingGuid(search, store, now) };
  var opened = [];
  (credsSeq || [null]).forEach(function (creds) {
    var g = catalogTakePendingGuid(ref, creds, store);
    if (g) opened.push(g);
  });
  return opened;
}
var CREDS = { server: 'qs-view-server', userId: 'peterprofile', token: 't' };
"""


def _node(body):
    node = shutil.which("node")
    if not node:
        pytest.skip("node not available")
    out = subprocess.run([node, "-e", _block() + PRELUDE + body], capture_output=True, text=True, timeout=20)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


def test_the_guid_survives_a_start_with_no_credentials_and_opens_when_they_arrive():
    got = _node("""
      var s = new FakeStore();
      var r = load('?guid=abc-123', s, 1000, [null, null, CREDS]);   // creds arrive later in the same load
      console.log(JSON.stringify({opened: r, held: s.getItem(CATALOG_PENDING_GUID_KEY)}));
    """)
    assert got == {"opened": ["abc-123"], "held": None}


def test_the_guid_survives_the_round_trip_to_the_portal():
    """Load 1: ?guid= with no persona (nothing opens). Load 2: back from /portal, no ?guid=, now with credentials."""
    got = _node("""
      var s = new FakeStore();
      var first = load('?guid=abc-123', s, 1000, [null]);
      var second = load('', s, 1000 + 60 * 1000, [CREDS]);
      console.log(JSON.stringify({first: first, second: second, held: s.getItem(CATALOG_PENDING_GUID_KEY)}));
    """)
    assert got == {"first": [], "second": ["abc-123"], "held": None}


def test_it_is_not_reopened_afterwards():
    """After it is used: a later credentials change (a token refresh, a persona switch) and a later load open nothing."""
    got = _node("""
      var s = new FakeStore();
      var a = load('?guid=abc-123', s, 1000, [CREDS, Object.assign({}, CREDS, {token: 'refreshed'})]);
      var b = load('', s, 2000, [CREDS]);
      console.log(JSON.stringify({a: a, b: b}));
    """)
    assert got == {"a": ["abc-123"], "b": []}


def test_a_held_guid_expires():
    got = _node("""
      var s = new FakeStore();
      load('?guid=abc-123', s, 1000, [null]);
      var late = load('', s, 1000 + CATALOG_PENDING_GUID_TTL_MS + 1, [CREDS]);
      console.log(JSON.stringify({late: late, held: s.getItem(CATALOG_PENDING_GUID_KEY)}));
    """)
    assert got == {"late": [], "held": None}


def test_a_stored_guid_is_not_renewed_by_credential_less_reloads():
    """N1: reloads without credentials keep the held guid's original `at`; it still expires at that at + TTL."""
    got = _node("""
      var s = new FakeStore(), T = CATALOG_PENDING_GUID_TTL_MS;
      load('?guid=abc-123', s, 1000, [null]);                         // followed the link at t=1000, no persona
      var mids = [load('', s, 1000 + T / 3, [null]), load('', s, 1000 + 2 * T / 3, [null])];   // reloads, still none
      var atAfter = JSON.parse(s.getItem(CATALOG_PENDING_GUID_KEY)).at;
      var beforeExpiry = catalogPendingGuid('', s, 1000 + T - 1);
      var late = load('', s, 1000 + T, [CREDS]);                       // credentials, but at the original at + TTL
      console.log(JSON.stringify({mids: mids, atAfter: atAfter, beforeExpiry: beforeExpiry, late: late,
                                  held: s.getItem(CATALOG_PENDING_GUID_KEY)}));
    """)
    assert got == {"mids": [[], []], "atAfter": 1000, "beforeExpiry": "abc-123", "late": [], "held": None}


def test_a_new_url_guid_is_held_with_a_fresh_at():
    got = _node("""
      var s = new FakeStore();
      load('?guid=old', s, 1000, [null]);
      load('?guid=new', s, 5000, [null]);
      console.log(JSON.stringify(JSON.parse(s.getItem(CATALOG_PENDING_GUID_KEY))));
    """)
    assert got == {"guid": "new", "at": 5000}


def test_the_url_guid_wins_over_a_held_one_and_no_guid_means_nothing():
    got = _node("""
      var s = new FakeStore();
      load('?guid=old', s, 1000, [null]);
      var fresh = load('?guid=new', s, 2000, [CREDS]);
      var none = load('', new FakeStore(), 3000, [CREDS]);
      console.log(JSON.stringify({fresh: fresh, none: none}));
    """)
    assert got == {"fresh": ["new"], "none": []}


def test_a_broken_store_does_not_break_the_page():
    got = _node("""
      var bad = { getItem: function () { throw new Error('denied'); }, setItem: function () { throw new Error('denied'); },
                  removeItem: function () { throw new Error('denied'); } };
      var r = load('?guid=abc-123', bad, 1000, [null, CREDS]);
      var junk = new FakeStore(); junk.setItem(CATALOG_PENDING_GUID_KEY, '{not json');
      console.log(JSON.stringify({r: r, junk: load('', junk, 1000, [CREDS]), none: load('', null, 1000, [CREDS])}));
    """)
    assert got == {"r": ["abc-123"], "junk": [], "none": []}


def test_the_app_uses_the_helpers():
    assert "return catalogInitPendingGuid(window.location.search, _catalogStore(), Date.now());" in PAGE
    assert "if (fromUrl) catalogHoldPendingGuid(guid, store, now);" in PAGE           # N1: only a URL guid is re-held
    assert "var guid = catalogTakePendingGuid(_deepLinkGuid, creds, _catalogStore());" in PAGE
    assert "_deepLinkGuid.current = null;  // only fire once" not in PAGE        # the old in-memory-only path
