"""PO-56: the Trellis tiles (Egeria Advisor, Resource Explorer) on demo-portal.html alerted `data.reason`, but the
handoff routes' refusals are FastAPI HTTPExceptions, whose body is `{"detail": ...}`: the tile said "unavailable"
whatever the server said. The tiles now read `detail` first and keep `reason` (the no-persona answer) as the fallback.

launchAdvisor / launchResourceExplorer and their helper are taken from the page and run under node with a stubbed
window.open, fetch and alert. Standalone; skipped when node is not installed (the Portal container has none)."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PAGE = (ROOT / "demo-portal.html").read_text()


def _fn(name):
    return re.search(r"function " + name + r"\(.*?\n\}", PAGE, re.S).group(0)


def _run(launcher, body):
    node = shutil.which("node")
    if not node:
        pytest.skip("node not available")
    js = "\n".join([
        "var alerts = [], closed = 0, _currentPersonaId = 'peterprofile', _personas = {peterprofile: {display_name: 'Peter'}};",
        "var window = {open: function () { return {close: function () { closed++; }, location: null}; }};",
        "function alert(m) { alerts.push(m); }",
        "var BODY = " + json.dumps(body) + ";",
        "function fetch() { return Promise.resolve({json: function () { return Promise.resolve(BODY); }}); }",
        _fn("_trellisHandoffMessage"), _fn("launchAdvisor"), _fn("launchResourceExplorer"),
        launcher + "();",
        "setTimeout(function () { console.log(JSON.stringify({alerts: alerts, closed: closed})); }, 50);",
    ])
    out = subprocess.run([node, "-e", js], capture_output=True, text=True, timeout=20)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


SENTENCE = "Could not prepare the Advisor session. Try again; if it keeps failing, ask an administrator to check the Portal log."
TILES = [("launchAdvisor", "Could not open Egeria Advisor: "), ("launchResourceExplorer", "Could not open Resource Explorer: ")]


@pytest.mark.parametrize("launcher, prefix", TILES)
def test_the_tile_shows_the_detail_sentence(launcher, prefix):
    got = _run(launcher, {"detail": SENTENCE})
    assert got == {"alerts": [prefix + SENTENCE], "closed": 1}


@pytest.mark.parametrize("launcher, prefix", TILES)
def test_reason_is_still_the_fallback(launcher, prefix):
    assert _run(launcher, {"ok": False, "reason": "Select a Coco persona first"})["alerts"] == \
        [prefix + "Select a Coco persona first"]


@pytest.mark.parametrize("launcher, prefix", TILES)
def test_neither_says_unavailable_and_a_non_string_detail_is_not_shown(launcher, prefix):
    assert _run(launcher, {})["alerts"] == [prefix + "unavailable"]
    assert _run(launcher, {"detail": [{"loc": ["body"], "msg": "x"}]})["alerts"] == [prefix + "unavailable"]


def test_only_the_trellis_tiles_changed():
    """Obsidian and Jupyter keep their own reason-based messages (their routes answer {ok:false, reason})."""
    assert "alert('Could not acquire Obsidian: ' + (data.reason || 'unavailable'));" in PAGE
    assert "alert('Could not acquire Jupyter: ' + (data.reason || 'unavailable'));" in PAGE
    assert PAGE.count("+ _trellisHandoffMessage(data))") == 2
