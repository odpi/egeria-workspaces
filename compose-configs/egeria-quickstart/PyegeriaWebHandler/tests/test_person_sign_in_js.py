"""A page sends a change with the person's own Egeria sign-in, or doesn't send it (static/egeria-shared-ui.js).

The behaviour tests run the shared code itself under node (skipped where node is not installed)."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
import person_sign_in as psi  # noqa: E402

SHARED = (HERE / "static" / "egeria-shared-ui.js").read_text()
WORDS = "You're not signed in to Egeria. Go to the Portal's home page to sign in or choose who you are, then try again."

HARNESS = r"""
var calls, stored, me, renewed;
var localStorage = { getItem: function() { return stored; } };
function egeriaForLineageOn() { return false; }
function fetch(url, opts) {
  if (url === '/api/auth/me') return Promise.resolve(new Response(JSON.stringify(me)));
  calls.push({ url: url, method: (opts && opts.method) || 'GET', token: ((opts || {}).headers || {})['X-Egeria-Token'] || null });
  return Promise.resolve(new Response('{}'));
}
function refreshPersonaToken(c) { return Promise.resolve(renewed ? Object.assign({}, c, { token: renewed }) : null); }
async function send(url, creds, opts, world) {
  calls = []; stored = null; me = {}; renewed = null; _tokenRefresher.refresh = null;
  world = world || {};
  if (world.persona) stored = JSON.stringify({ id: world.persona });
  if (world.renews) renewed = world.renews;
  if (world.me) me = world.me;
  if (world.pageRenews) _tokenRefresher.refresh = function(c) { return Promise.resolve(Object.assign({}, c, { token: world.pageRenews })); };
  var r = await egeriaFetch(url, creds, opts);
  return { status: r.status, body: await r.json(), calls: calls };
}
async function main() {
  var post = { method: 'POST', body: '{}' }, out = {};
  out.signedIn     = await send('/api/x', { userId: 'peter', token: 't' }, post);
  out.nobody       = await send('/api/x', {}, post);
  out.noCreds      = await send('/api/x', null, { method: 'DELETE' });
  out.namedOnly    = await send('/api/x', { userId: 'peter' }, post);
  out.pageRenews   = await send('/api/x', { userId: 'peter' }, post, { pageRenews: 'new' });
  out.persona      = await send('/api/x', {}, post, { persona: 'peter', renews: 'new' });
  out.personaFails = await send('/api/x', {}, post, { persona: 'peter' });
  out.portalAdds   = await send('/api/x', {}, post, { me: { server_managed_auth: true, authenticated: true } });
  out.portalNobody = await send('/api/x', {}, post, { me: { server_managed_auth: true, authenticated: false } });
  out.read         = await send('/api/x', {}, undefined);
  out.readAsPost   = await send('/api/report-specs/execute', {}, post);
  console.log(JSON.stringify(out));
}
main().catch(function(e) { console.log(JSON.stringify({ error: String(e && e.stack || e) })); });
"""


@pytest.fixture(scope="module")
def pages():
    node = shutil.which("node")
    if not node:
        pytest.skip("node not available")
    i = SHARED.index("var _tokenRefresher = { refresh: null };")
    j = SHARED.index("\n}\n", SHARED.index("function _egeriaSend(")) + 3
    r = subprocess.run([node, "-e", SHARED[i:j] + HARNESS], capture_output=True, text=True, timeout=60)
    out = json.loads(r.stdout or json.dumps({"error": r.stderr}))
    assert "error" not in out, out
    return out


def test_a_change_is_sent_with_the_persons_token(pages):
    assert pages["signedIn"]["calls"][0]["token"] == "t"
    assert pages["pageRenews"]["calls"][0]["token"] == "new"
    assert pages["persona"]["calls"][0]["token"] == "new"


@pytest.mark.parametrize("case", ["nobody", "noCreds", "namedOnly", "personaFails", "portalNobody"])
def test_a_change_without_a_sign_in_is_not_sent_and_says_so(pages, case):
    assert pages[case]["calls"] == []
    assert pages[case]["status"] == 401 and pages[case]["body"]["detail"] == WORDS


def test_where_people_sign_in_to_the_portal_it_adds_the_sign_in(pages):
    assert len(pages["portalAdds"]["calls"]) == 1


def test_a_read_is_sent_as_before(pages):
    assert len(pages["read"]["calls"]) == 1 and len(pages["readAsPost"]["calls"]) == 1


def test_the_page_and_the_portal_use_the_same_words():
    assert psi.NOT_SIGNED_IN == WORDS
    assert f'"{WORDS}"' in SHARED


def test_what_the_page_sends_without_a_sign_in_the_portal_accepts():
    reads = re.search(r"readsSentAsPost = \[([^\]]*)\]", SHARED).group(1)
    for path in re.findall(r"'([^']+)'", reads):
        assert ("POST", path) in psi.NO_EGERIA_CHANGE, path


# ── no page goes around the shared check ────────────────────────────────────────

#: A page's own fetch() that isn't a read, and isn't made with egeriaFetch or sendChange: only these paths.
_OWN = re.compile(r"(?<![\w.])fetch\(\s*(['\"])(/[^'\"]*)\1(?P<rest>\s*\+[^,]+)?,\s*\{(?P<opts>[^;]{0,400})")


@pytest.mark.parametrize("page", sorted(p.name for p in HERE.glob("*.html")) + ["static/egeria-shared-ui.js"])
def test_a_page_sends_no_change_in_egeria_with_plain_fetch(page):
    text = (HERE / page).read_text()
    bad = []
    for m in _OWN.finditer(text):
        method = re.search(r"method:\s*['\"](\w+)", m["opts"])
        # '/api/users/' + id + '/role' reads as /api/users/x/role
        path = m[2] + ("x" if m["rest"] else "") + "".join(re.findall(r"'(/[^']*)'", m["rest"] or ""))
        if method and psi.changes_egeria(method[1], path.split("?")[0]):
            bad.append((method[1], path))
    assert bad == []


def test_the_dashboards_send_their_changes_with_the_sign_in():
    page = HERE / "local-dashboards.html"
    if not page.exists():
        pytest.skip("this Portal has no Local Dashboards")
    text = page.read_text()
    assert f'"{WORDS}"' in text
    assert "sendChange('/api/dr-egeria/execute-document'" in text
    assert "sendChange('/api/local-dashboards/' + encodeURIComponent(name), { method: 'DELETE' })" in text
    i = text.index("function sendChange("); body = text[i:text.index("\n}\n", i)]
    assert body.index("throw new Error(NOT_SIGNED_IN)") < body.index("return fetch(")
