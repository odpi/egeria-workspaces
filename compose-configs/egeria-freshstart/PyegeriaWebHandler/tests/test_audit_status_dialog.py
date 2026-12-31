# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the ODPi Egeria project.
"""The Audit page's Users tab: what its "Change account status?" dialog says, and which changes the server refuses.

The tab's own code runs under node with a small stand-in for React, so the test picks a status as a person would and
reads the dialog. No platform is needed."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import audit_handler

PAGE = Path(__file__).resolve().parents[1] / "egeria-audit.html"
USERS = [{"userName": "person", "userAccountType": "EMPLOYEE", "userAccountStatus": "AVAILABLE"},
         {"userName": "robot", "userAccountType": "DIGITAL", "userAccountStatus": "AVAILABLE"},
         {"userName": "untyped", "userAccountType": "", "userAccountStatus": "AVAILABLE"}]

_REACT = r"""
let state = [], at = 0, effects = [], ran = [];
const useState = v => { const i = at++; if (!(i in state)) state[i] = v;
  return [state[i], n => { state[i] = typeof n === 'function' ? n(state[i]) : n; }]; };
const useEffect = (f, deps) => { const i = at++, k = JSON.stringify(deps); if (ran[i] !== k) { ran[i] = k; effects.push(f); } };
const el = (tag, props, ...kids) => ({ tag, props: props || {}, kids: kids.flat(Infinity).filter(k => k && k !== true) });
const useColumnResize = () => ({ defaultW: 1 }), applySort = l => l, simplePillRow = () => null, pad = {};
const thSortable = () => el('th');
const sent = [];
const fetch = async () => ({ ok: ME !== null, json: async () => ME });      // /api/auth/me
const egeriaFetch = (url, creds, o) => {
  if (o && o.method === 'POST') { sent.push(JSON.parse(o.body)); return Promise.resolve({ ok: true, json: async () => ({}) }); }
  const d = url.includes('platforms') ? { platforms: [{ guid: 'g', displayName: 'P' }] } : { users: USERS };
  return Promise.resolve({ ok: true, json: async () => d });
};
"""
_DRIVE = r"""
const render = async () => { let t; for (let i = 0; i < 4; i++) { at = 0; t = UsersTab({ creds: {} });
  const e = effects; effects = []; e.forEach(f => f()); await new Promise(r => setImmediate(r)); } return t; };
const all = (n, ok, out = []) => { if (n && n.kids) { if (ok(n)) out.push(n); n.kids.forEach(k => all(k, ok, out)); } return out; };
const text = n => typeof n === 'object' ? n.kids.map(text).join('') : String(n);
(async () => {
  const seen = {};
  for (const [who, status] of CASES) {
    let page = await render();
    const row = all(page, n => n.tag === 'tr' && n.props.key === who)[0];
    all(row, n => n.tag === 'select')[0].props.onChange({ target: { value: status } });
    page = await render();
    seen[who + ' ' + status] = { alerts: all(page, n => n.props.role === 'alert').map(text), sent: sent.length };
    all(page, n => n.tag === 'button' && text(n) === 'Cancel')[0].props.onClick();
  }
  let page = await render();
  const cancelled = sent.length;
  all(all(page, n => n.props.key === 'robot')[0], n => n.tag === 'select')[0].props.onChange({ target: { value: 'CREDENTIALS_EXPIRED' } });
  page = await render();
  all(page, n => n.tag === 'button' && text(n) === 'Change status')[0].props.onClick();
  await render();
  console.log(JSON.stringify({ seen, cancelled, sent }));
})().catch(e => { console.error(e); process.exit(1); });
"""


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_expiring_a_digital_accounts_credentials_warns_first(tmp_path):
    page = PAGE.read_text(encoding="utf-8")
    code = page[page.index("var USER_STATUS_LABEL"):page.index("function App()", page.index("function UsersTab("))]
    cases = [[u["userName"], s] for u in USERS for s in ("CREDENTIALS_EXPIRED", "DISABLED")]
    file = tmp_path / "tab.js"
    file.write_text(f"const ME = {json.dumps({'server_managed_auth': True, 'role': 'admin'})};\n"
                    f"const USERS = {json.dumps(USERS)}, CASES = {json.dumps(cases)};\n{_REACT}{code}{_DRIVE}", encoding="utf-8")
    run = subprocess.run(["node", str(file)], capture_output=True, text=True, timeout=30)
    assert run.returncode == 0, run.stderr[-1500:]
    result = json.loads(run.stdout)
    warned = {case for case, r in result["seen"].items() if r["alerts"]}
    assert warned == {"robot CREDENTIALS_EXPIRED", "untyped CREDENTIALS_EXPIRED"}
    words = result["seen"]["robot CREDENTIALS_EXPIRED"]["alerts"]
    assert len(words) == 1 and "DIGITAL" in words[0] and "connector" in words[0]
    assert result["cancelled"] == 0 and all(r["sent"] == 0 for r in result["seen"].values())   # nothing until confirmed
    assert result["sent"] == [{"platform_guid": "g", "platform_name": "P", "user_id": "robot", "status": "CREDENTIALS_EXPIRED"}]


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
@pytest.mark.parametrize("me, offered", [
    ({"server_managed_auth": True, "role": "admin"}, 3), ({"server_managed_auth": True, "role": "user"}, 0),
    ({"server_managed_auth": True, "authenticated": False}, 0), (None, 0), ({"server_managed_auth": False}, 3)])
def test_only_an_administrator_is_offered_set_status(tmp_path, me, offered):
    page = PAGE.read_text(encoding="utf-8")
    code = page[page.index("var USER_STATUS_LABEL"):page.index("function App()", page.index("function UsersTab("))]
    drive = _DRIVE[:_DRIVE.index("(async () => {")] + """
(async () => { const page = await render();
  const rows = all(page, n => n.tag === 'tr' && n.props.key);
  console.log(JSON.stringify([rows.length, rows.filter(r => all(r, n => n.tag === 'select').length).length]));
})().catch(e => { console.error(e); process.exit(1); });"""
    file = tmp_path / "tab.js"
    file.write_text(f"const ME = {json.dumps(me)}, USERS = {json.dumps(USERS)};\n{_REACT}{code}{drive}", encoding="utf-8")
    run = subprocess.run(["node", str(file)], capture_output=True, text=True, timeout=30)
    assert run.returncode == 0, run.stderr[-1500:]
    assert json.loads(run.stdout) == [3, offered]           # every account is listed for everyone


@pytest.mark.parametrize("user, status, answer", [
    ("portalcaller", "CREDENTIALS_EXPIRED", 409), ("portalcaller", "DISABLED", 409), ("portalcaller", "AVAILABLE", 200),
    ("robot", "CREDENTIALS_EXPIRED", 200)])
def test_the_server_keeps_the_portals_own_account_available(monkeypatch, user, status, answer):
    import demo_feedback_handler
    saved = []

    class Officer:
        def get_user_account(self, name, user_id, guid):
            return {"userId": user_id, "userAccountStatus": "AVAILABLE"}

        def set_user_account(self, name, body, guid):
            saved.append(body["userAccount"])
    monkeypatch.setattr(demo_feedback_handler, "_is_admin", lambda request: True)
    monkeypatch.setattr(audit_handler, "_security_officer", Officer)
    monkeypatch.setenv("EGERIA_USER", "portalcaller")
    app = FastAPI()
    app.include_router(audit_handler.router)
    r = TestClient(app).post("/api/audit/users/status", json={"platform_guid": "g", "user_id": user, "status": status})
    assert r.status_code == answer, r.text
    assert saved == ([{"userId": user, "userAccountStatus": status}] if answer == 200 else [])


@pytest.mark.parametrize("asked", ["portalcaller?x", "portalcaller#x", "robot?x", "./portalcaller", "portalcaller%3Fx"])
@pytest.mark.parametrize("status", ["DISABLED", "CREDENTIALS_EXPIRED", "AVAILABLE"])
def test_only_the_account_asked_for_is_changed(monkeypatch, asked, status):
    """pyegeria's own client builds the request; only the sending is faked. It must not end up at another account."""
    import httpx
    import demo_feedback_handler
    from pyegeria.omvs.security_officer import SecurityOfficer
    sent = []

    class Officer(SecurityOfficer):
        def __init__(self):
            self.security_officer_base_url = "https://egeria.test/security-officer"

        async def _async_get_guid(self, *a, **k):
            return "g"

        async def _async_make_request(self, method, url, payload=None, *a, **k):
            sent.append((method, httpx.URL(url), payload))
            user = httpx.URL(url).path.rsplit("/", 1)[-1]
            return httpx.Response(200, json={"userAccount": {"userId": user, "userAccountStatus": "AVAILABLE"}})
    monkeypatch.setattr(demo_feedback_handler, "_is_admin", lambda request: True)
    monkeypatch.setattr(audit_handler, "_security_officer", Officer)
    monkeypatch.setenv("EGERIA_USER", "portalcaller")
    app = FastAPI()
    app.include_router(audit_handler.router)
    r = TestClient(app).post("/api/audit/users/status", json={"platform_guid": "g", "user_id": asked, "status": status})
    assert [m for m, _, _ in sent] == ["GET"], sent       # it was looked up, and nothing was saved
    assert r.status_code == 404
