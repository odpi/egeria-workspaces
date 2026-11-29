"""PO-56: the Advisor and Resource Explorer handoff routes put the exception text into the 502 detail
(`detail=f"Could not prepare ... session: {exc}"`), and that text reached the browser. The exception now goes to the
log only; the detail is a fixed sentence. (The tiles reading `detail` is tests/test_po56_trellis_tiles_js.py.)

Offline: the SSO token minting is a fake that raises; nothing is contacted."""
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from loguru import logger

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import advisor_handler  # noqa: E402
import resource_explorer_handler  # noqa: E402

SECRET = "token-service at internal-host.example:8443 refused client_secret=abc123"
MODULES = {"advisor": (advisor_handler, "/api/advisor/handoff"),
           "resource-explorer": (resource_explorer_handler, "/api/resource-explorer/handoff")}


@pytest.fixture(params=sorted(MODULES))
def failing(request, monkeypatch):
    mod, path = MODULES[request.param]

    async def _boom(*_a, **_kw):
        raise RuntimeError(SECRET)

    monkeypatch.setattr(mod, "EGERIA_ADVISOR_SSO_SECRET", "configured-for-test")
    monkeypatch.setattr(mod, "_load_personas", lambda: {"peterprofile": {"display_name": "Peter"}})
    monkeypatch.setattr(mod, "_require_verified_or_local", lambda _req: "peterprofile")
    monkeypatch.setattr(mod, "make_portal_sso_token", _boom)
    app = FastAPI()
    app.include_router(mod.router)
    return mod, path, TestClient(app)


@pytest.fixture
def log():
    lines: list = []
    sink = logger.add(lambda m: lines.append(str(m)), level="TRACE", format="{message}\n{exception}")
    yield lines
    logger.remove(sink)


def test_the_502_body_has_no_exception_text(failing):
    mod, path, client = failing
    r = client.post(path, json={"persona": "peterprofile", "display_name": "Peter"})
    assert r.status_code == 502
    assert r.json() == {"detail": mod.SSO_FAILED_DETAIL}
    assert SECRET not in r.text and "RuntimeError" not in r.text and "abc123" not in r.text


def test_the_detail_is_a_fixed_sentence_naming_the_app(failing):
    mod, _path, _client = failing
    assert "{" not in mod.SSO_FAILED_DETAIL and mod.SSO_FAILED_DETAIL.startswith("Could not prepare the ")
    assert ("Advisor" if mod is advisor_handler else "Resource Explorer") in mod.SSO_FAILED_DETAIL


def test_the_full_exception_is_kept_in_the_log(failing, log):
    _mod, path, client = failing
    client.post(path, json={"persona": "peterprofile", "display_name": "Peter"})
    text = "\n".join(log)
    assert "SSO token minting failed: " + SECRET in text
    assert "Traceback" in text and "RuntimeError" in text


def test_no_exception_text_in_any_502_detail_in_the_source():
    for mod, _ in MODULES.values():
        src = Path(mod.__file__).read_text()
        assert 'session: {exc}' not in src and "detail=SSO_FAILED_DETAIL" in src
