"""PO-87 Tier 2: pyegeria-web serves portal-vendor/ at /vendor/ (pyegeria_handler.mount_vendor).

The pages load their browser libraries from /vendor/<package>@<version>/<file>. Behind Apache, Apache's /vendor/ Alias answers;
loaded directly from pyegeria-web, this mount does, from the directory the compose files mount read-only at PORTAL_VENDOR_DIR
(default /portal-vendor). These tests check that the mount:
- serves a vendored file byte for byte, with Cache-Control: no-cache (NoCacheStaticFiles, like /static);
- never serves a file outside its directory, however the path is written or encoded;
- is skipped cleanly when the directory is absent (a bare image, a test run);
- is registered before the "/" catch-all in pyegeria_handler.py, and only when the directory exists.
"""
import os
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

MODULE_DIR = Path(__file__).resolve().parents[1]
REPO = Path(__file__).resolve().parents[4]
PORTAL_VENDOR = REPO / "portal-vendor"
if str(MODULE_DIR) not in sys.path:
    sys.path.insert(0, str(MODULE_DIR))

import pyegeria_handler as handler  # type: ignore  # noqa: E402

SENTINEL = "PO87-SENTINEL-not-a-vendored-file"


def _client(directory):
    app = FastAPI()
    mounted = handler.mount_vendor(app, directory)
    return TestClient(app), app, mounted


def test_serves_a_vendored_file_with_no_cache():
    client, _, mounted = _client(PORTAL_VENDOR)
    assert mounted
    r = client.get("/vendor/mermaid@11/mermaid.min.js")
    assert r.status_code == 200
    assert r.headers["cache-control"] == "no-cache"
    assert r.content == (PORTAL_VENDOR / "mermaid@11" / "mermaid.min.js").read_bytes()


@pytest.mark.parametrize("path", [
    "/vendor/../pyegeria_handler.py",
    "/vendor/%2e%2e/pyegeria_handler.py",
    "/vendor/..%2fpyegeria_handler.py",
    "/vendor/%2e%2e%2fpyegeria_handler.py",
    "/vendor/%2E%2E%2Fpyegeria_handler.py",
    "/vendor/lib/../../pyegeria_handler.py",
    "/vendor/lib/%2e%2e/%2e%2e/pyegeria_handler.py",
    "/vendor/..\\pyegeria_handler.py",
    "/vendor//pyegeria_handler.py",
])
def test_a_traversal_path_does_not_return_the_file(tmp_path, path):
    vendor = tmp_path / "vendor"
    (vendor / "lib").mkdir(parents=True)
    (vendor / "lib" / "ok.js").write_text("ok")
    (tmp_path / "pyegeria_handler.py").write_text(SENTINEL)      # the file beside the vendor directory
    client, _, mounted = _client(vendor)
    assert mounted
    r = client.get(path)
    assert SENTINEL not in r.text
    assert r.status_code in (400, 404)


def test_the_directory_itself_is_not_listed(tmp_path):
    (tmp_path / "lib").mkdir()
    (tmp_path / "lib" / "ok.js").write_text("ok")
    client, _, _ = _client(tmp_path)
    assert client.get("/vendor/lib/ok.js").text == "ok"
    for path in ("/vendor/", "/vendor/lib/"):
        r = client.get(path)
        assert r.status_code == 404 and "ok.js" not in r.text


def test_an_absent_directory_is_skipped(tmp_path):
    client, app, mounted = _client(tmp_path / "absent")
    assert mounted is False
    assert "vendor" not in [getattr(r, "name", None) for r in app.routes]
    assert client.get("/vendor/mermaid@11/mermaid.min.js").status_code == 404


def test_a_file_in_place_of_the_directory_is_skipped(tmp_path):
    f = tmp_path / "portal-vendor"
    f.write_text("not a directory")
    _, app, mounted = _client(f)
    assert mounted is False and "vendor" not in [getattr(r, "name", None) for r in app.routes]


def test_the_handler_mounts_vendor_before_the_catch_all():
    src = (MODULE_DIR / "pyegeria_handler.py").read_text(encoding="utf-8")
    assert src.index('VENDOR_MOUNTED = mount_vendor(app, os.environ.get("PORTAL_VENDOR_DIR", "/portal-vendor"))') \
        < src.index('app.mount("/", mcp_app)')


def test_the_handler_mount_follows_the_directory():
    want = Path(os.environ.get("PORTAL_VENDOR_DIR", "/portal-vendor")).is_dir()
    routes = list(handler.app.routes)
    names = [getattr(r, "name", None) for r in routes]
    assert handler.VENDOR_MOUNTED is want
    assert ("vendor" in names) is want
    if want:
        catch_all = next(i for i, r in enumerate(routes) if getattr(r, "path", None) in ("", "/") and r.__class__.__name__ == "Mount")
        assert names.index("vendor") < catch_all
