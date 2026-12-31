"""The start-up Dr.Egeria files run in both Portals without anyone being signed in: as the configured account, or as the
user a folder names. Only what a person does on a page needs that person's own sign-in (person_sign_in.py).

A stand-in `dr_egeria` on the PATH writes down who it was run as; everything before it is the Portal's own code."""
import asyncio
import json
import os
import sys
from pathlib import Path

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))

import bootstrap_batches as bb  # noqa: E402
import bootstrap_monitor_handler as mon  # noqa: E402
import egeria_auth  # noqa: E402
import person_sign_in as psi  # noqa: E402

FAKE = """#!/bin/sh
echo "$(basename "$2")|$EGERIA_USER|$EGERIA_USER_PASSWORD|$3 $4" >> "$RAN"
"""


@pytest.fixture
def start_up(tmp_path, monkeypatch):
    """An inbox with one plain folder and one that names its user, and a dr_egeria that notes who ran it."""
    bin_dir, inbox = tmp_path / "bin", tmp_path / "inbox"
    bin_dir.mkdir()
    (bin_dir / "dr_egeria").write_text(FAKE)
    (bin_dir / "dr_egeria").chmod(0o755)
    for folder, manifest in (("Plain", {}), ("Named", {"userid": "peterprofile"})):
        (inbox / folder).mkdir(parents=True)
        (inbox / folder / f"{folder}.md").write_text("## Create Glossary\n")
        (inbox / folder / "_batch.json").write_text(json.dumps(
            {"defaultEnabled": True, "canary": {"type": "Glossary", "name": folder}, "files": [f"{folder}.md"], **manifest}))
    ran = tmp_path / "ran"
    ran.write_text("")
    for name, value in (("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}"), ("RAN", str(ran)),
                        ("EGERIA_USER", "configured"), ("EGERIA_USER_PASSWORD", "configured-pwd"),
                        ("EGERIA_BOOTSTRAP_PASSWORD_PETERPROFILE", "peters-pwd"),
                        ("PYEGERIA_BOOTSTRAP_STORE", str(tmp_path / "store.json")),
                        ("PYEGERIA_BOOTSTRAP_LEDGER", str(tmp_path / "ledger.json"))):
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(bb, "_INBOX_ROOT", inbox)
    monkeypatch.setattr(bb, "_SCAN_ROOTS", [])
    monkeypatch.setattr(bb, "_EXTRA_BATCH_ROOTS", [])
    assert egeria_auth.get_request_token() is None       # nobody is signed in
    return lambda: dict(line.split("|", 1) for line in ran.read_text().splitlines())


WHO = {"Plain.md": "configured|configured-pwd| ",
       "Named.md": "peterprofile|peters-pwd|--userid peterprofile"}


def test_all_start_up_files_run_as_their_own_account(start_up):
    out = asyncio.run(bb.run_all_enabled())
    assert [r["status"] for b in out for r in b["results"]] == ["ok", "ok"], out
    assert start_up() == WHO


def test_the_start_up_check_runs_them_as_their_own_account(start_up):
    families = [f for f in mon._dynamic_families() if any(Path(d).name in WHO for d in f["docs"])]
    assert len(families) == 2
    for family in families:
        assert str(asyncio.run(mon._heal_family(family))).startswith("ok")
    assert start_up() == WHO


def test_starting_them_from_the_admin_page_asks_for_no_egeria_sign_in(start_up, monkeypatch):
    import bootstrap_admin_handler as admin
    started = []
    monkeypatch.setattr(admin, "_require_admin", lambda *a, **k: None, raising=False)
    monkeypatch.setattr(bb, "run_all_enabled", lambda *a, **k: started.append("all") or _nothing())
    app = FastAPI(dependencies=[Depends(psi.needs_own_sign_in)])
    app.include_router(admin.router)
    r = TestClient(app).post("/api/bootstrap/batches/run-all", json={})
    assert r.status_code != 401 or r.json()["detail"] != psi.NOT_SIGNED_IN


async def _nothing():
    return []
