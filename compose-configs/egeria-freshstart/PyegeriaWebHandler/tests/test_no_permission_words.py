"""When Egeria doesn't let someone see something, the Portal says so: 403 "You don't have permission to see this" for the
users, the integration connectors and the servers, and never an empty list, "Fetching", "Unknown" or a Start button."""
import asyncio
import json
import sys
import time
from pathlib import Path

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from loguru import logger
from pyegeria.core._exceptions import PyegeriaUnauthorizedException

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

import audit_handler as audit  # noqa: E402
import operations_handler as ops  # noqa: E402
from egeria_error_mapping import NO_PERMISSION_TO_SEE  # noqa: E402

WORDS = "You don't have permission to see this"


def Refused(_=""):
    """What pyegeria raises when Egeria knows who is asking and says no."""
    exc = PyegeriaUnauthorizedException(None, None, {"reason": "not permitted"})
    exc.related_http_code = 403
    return exc


def Expired(_=""):
    """What pyegeria raises when the sign-in is no longer good."""
    return PyegeriaUnauthorizedException(None, None, {"reason": "token"})


def _refuses(exc):
    async def call(*a, **k):
        raise exc
    return call


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(ops, "_report_cache", {})
    monkeypatch.setattr(ops, "_fetch_in_progress", {})
    monkeypatch.setattr(ops, "_report_refused", {})
    app = FastAPI()
    app.include_router(ops.router)
    app.include_router(audit.router)
    with TestClient(app) as c:         # one event loop for all requests, as in the Portal
        yield c


def _runtime(monkeypatch, **methods):
    rm = type("RM", (), {k: staticmethod(v) for k, v in methods.items()})()

    async def make(*a, **k):
        return rm
    monkeypatch.setattr(ops, "_runtime_manager_async", make)
    monkeypatch.setattr(ops, "_automated_curation_async", make)
    return rm


def test_the_words():
    assert NO_PERMISSION_TO_SEE == WORDS


# ── servers ─────────────────────────────────────────────────────────────────────

def _status_path(client):
    return next(r.path for r in ops.router.routes if r.endpoint is ops.server_status_overview)


def test_a_server_that_may_not_be_seen_says_so_and_the_others_show(client, monkeypatch):
    async def report(server_guid, output_format):
        if server_guid == "g1":
            raise Refused("no")
        if server_guid == "g2":
            raise RuntimeError("down")
        return {"serverName": "three", "serverActiveStatus": "RUNNING", "organizationName": "null"}
    _runtime(monkeypatch, _async_get_server_report=report)

    async def stubs(rm, guid):
        return [{"guid": g, "displayName": g} for g in ("g1", "g2", "g3")]
    monkeypatch.setattr(ops, "_platform_server_guids_async", stubs)
    r = client.get(_status_path(client), params={"platform_guid": "p"})
    assert r.status_code == 200
    assert {s["guid"]: s["serverActiveStatus"] for s in r.json()["servers"]} == {
        "g1": "NO_PERMISSION", "g2": "UNKNOWN", "g3": "RUNNING"}
    assert {s["organizationName"] for s in r.json()["servers"]} == {""}       # not the word "null"


def test_servers_that_may_not_be_listed_answer_403(client, monkeypatch):
    _runtime(monkeypatch)
    monkeypatch.setattr(ops, "_platform_server_guids_async", _refuses(Refused("no")))
    r = client.get(_status_path(client), params={"platform_guid": "p"})
    assert (r.status_code, r.json()["detail"]) == (403, WORDS)


# ── integration connectors ──────────────────────────────────────────────────────

def _connectors(client):
    return client.get("/api/operations/integration-connectors", params={"server_guid": "s"})


def _until_loaded(client):
    for _ in range(50):
        r = _connectors(client)
        if r.status_code != 200 or not r.json().get("loading"):
            return r
        time.sleep(0.02)
    raise AssertionError("still loading")


def test_connectors_that_may_not_be_seen_answer_403_and_do_not_keep_loading(client, monkeypatch):
    _runtime(monkeypatch, _async_get_server_report=_refuses(Refused("no")))
    r = _until_loaded(client)
    assert (r.status_code, r.json()["detail"]) == (403, WORDS)


def test_the_next_request_asks_egeria_again(client, monkeypatch):
    _runtime(monkeypatch, _async_get_server_report=_refuses(Refused("no")))
    assert _until_loaded(client).status_code == 403

    async def report(server_guid, output_format):
        return {"integrationConnectorReports": []}
    _runtime(monkeypatch, _async_get_server_report=report)
    r = _until_loaded(client)
    assert (r.status_code, r.json()["connectors"]) == (200, [])


def test_an_ended_sign_in_is_still_a_401(client, monkeypatch):
    _runtime(monkeypatch, _async_get_server_report=_refuses(Expired("ended")))
    assert _until_loaded(client).status_code == 401


def test_a_failure_that_is_no_refusal_is_not_called_one(client, monkeypatch):
    _runtime(monkeypatch, _async_get_server_report=_refuses(RuntimeError("down")))
    r = _connectors(client)
    assert r.status_code == 200 and r.json()["loading"] is True


def test_catalog_targets_that_may_not_be_seen_say_so(client, monkeypatch):
    async def report(server_guid, output_format):
        return {"integrationConnectorReports": [{"connectorName": "c", "connectorGUID": "g"}]}
    _runtime(monkeypatch, _async_get_server_report=report, _async_get_catalog_targets=_refuses(Refused("no")))
    r = _until_loaded(client)
    [c] = r.json()["connectors"]
    assert not c["catalogTargets"] and c["catalogTargetsError"] == WORDS


def test_a_change_that_egeria_refuses_does_not_speak_of_seeing():
    with pytest.raises(HTTPException) as refused:
        ops._raise_http(Refused("no"), "x")
    assert refused.value.status_code == 403 and WORDS not in str(refused.value.detail)


# ── users ───────────────────────────────────────────────────────────────────────

def _officer(monkeypatch, listing=None, account=None):
    class SO:
        security_officer_base_url = "https://egeria.test"

        def get_user_list(self, *a):
            if isinstance(listing, Exception):
                raise listing
            return listing

        async def _async_make_request(self, *a, **k):
            raise listing if isinstance(listing, Exception) else AssertionError("not needed")

        async def _async_get_user_account(self, platform, name, guid):
            if isinstance(account.get(name), Exception):
                raise account[name]
            return account[name]

    async def make(*a, **k):
        return SO()
    monkeypatch.setattr(audit, "_security_officer_async", make)


def _users(client):
    return client.get("/api/audit/users", params={"platform_guid": "p", "platform_name": "P"})


def test_users_that_may_not_be_seen_answer_403_not_an_empty_list(client, monkeypatch):
    _officer(monkeypatch, listing=Refused("no"))
    r = _users(client)
    assert (r.status_code, r.json()["detail"]) == (403, WORDS)


def test_an_ended_sign_in_on_users_is_a_401(client, monkeypatch):
    _officer(monkeypatch, listing=Expired("ended"))
    assert _users(client).status_code == 401


def test_one_account_that_may_not_be_seen_says_so_and_the_others_show(client, monkeypatch):
    _officer(monkeypatch, listing=["a", "b"], account={
        "a": Refused("no"), "b": {"userId": "b", "userAccountStatus": "AVAILABLE"}})
    r = _users(client)
    assert r.status_code == 200
    rows = next(v for v in r.json().values() if isinstance(v, list))
    assert {u["userName"]: u["userAccountStatus"] for u in rows} == {"a": "NO_PERMISSION", "b": "AVAILABLE"}


# ── the log ─────────────────────────────────────────────────────────────────────

@pytest.fixture
def log():
    """What the Portal writes to its log, with its own rule for refusals (pyegeria_handler sets it at start-up)."""
    import pyegeria_handler  # noqa: F401
    lines = []
    sink = logger.add(lines.append, level="DEBUG", format="{level}|{message}\n{exception}")
    yield lines
    logger.remove(sink)


def _about(log, words):
    return ["".join(m).strip() for m in log if words in m]


def test_someone_not_allowed_is_one_line_in_the_log(client, monkeypatch, log):
    _officer(monkeypatch, listing=Refused("no"))
    assert _users(client).status_code == 403
    assert _about(log, "get_user_list failed") == ["WARNING|audit: get_user_list failed: not permitted (403)"]
    _runtime(monkeypatch, _async_get_server_report=_refuses(Refused("no")))
    assert _until_loaded(client).status_code == 403
    assert [m for m in log if "Traceback" in m] == [] and [m for m in log if m.startswith("ERROR")] == []


@pytest.mark.parametrize("exc", [RuntimeError("down"), Expired("ended")])
def test_any_other_failure_keeps_its_trace(client, monkeypatch, log, exc):
    _officer(monkeypatch, listing=exc)
    assert _users(client).status_code in (200, 401, 500)
    [said] = _about(log, "get_user_list failed") or _about(log, "raw user-accounts fetch failed")
    assert said.startswith("ERROR|") and "Traceback" in said and "not permitted (403)" not in said.splitlines()[0]


def _log_it(raise_it):
    try:
        raise_it()
    except Exception:
        logger.exception("it failed")


def _while_handling():
    try:
        raise HTTPException(403, "x")
    except HTTPException:
        {}["a real fault"]


def _from_none():
    try:
        raise HTTPException(403, "x")
    except HTTPException:
        raise KeyError("a real fault") from None


@pytest.mark.parametrize("fault", [_while_handling, _from_none])
def test_another_error_while_handling_a_refusal_keeps_its_trace(log, fault):
    _log_it(fault)
    [said] = _about(log, "it failed")
    assert said.startswith("ERROR|it failed\n") and "Traceback" in said and "KeyError" in said


def test_a_refusal_passed_on_is_still_one_line(log):
    def passed_on():
        try:
            raise Refused()
        except Exception as exc:
            raise RuntimeError("wrapped") from exc
    _log_it(passed_on)
    assert _about(log, "it failed") == ["WARNING|it failed: not permitted (403)"]


# ── the pages ───────────────────────────────────────────────────────────────────

def test_the_pages_show_the_words():
    said = "var NO_PERMISSION_TO_SEE = 'You don\\'t have permission to see this';"
    operations, users = (HERE / "egeria-operations.html").read_text(), (HERE / "egeria-audit.html").read_text()
    assert said in operations and said in users
    assert operations.count("if (status === 403) throw new Error(NO_PERMISSION_TO_SEE);") == 2   # servers; connectors/engines
    assert users.count("if (status === 403) throw new Error(NO_PERMISSION_TO_SEE);") == 2        # platforms; users
    assert "NO_PERMISSION:[NO_PERMISSION_TO_SEE,'grey']" in operations
    assert "setPlatErr(r.status === 403 ? NO_PERMISSION_TO_SEE : '')" in operations


def test_no_start_button_for_a_server_that_may_not_be_seen():
    page = (HERE / "egeria-operations.html").read_text()
    i = page.index("running ? 'Stop' : 'Start'")
    assert "r.serverActiveStatus !== 'NO_PERMISSION' && el('button'" in page[i - 700:i]


def test_a_refused_start_shows_its_own_words():
    """errMsg(r) gives the answer's reason; the tab's own state must not hide it behind the same name."""
    page = (HERE / "egeria-operations.html").read_text()
    i = page.index("function ServersTab("); tab = page[i:page.index("\nfunction ", i + 10)]
    assert "errMsg(r)" in tab and "errMsg = _em" not in tab
