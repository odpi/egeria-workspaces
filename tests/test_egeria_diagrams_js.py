"""Runs the node tests of static/egeria-diagrams.js (tests/js/egeria_diagrams.test.js): the Pele-first, Kroki-backup
render function every Portal page draws Mermaid with. They cover fallback on a throw / an empty or placeholder SVG / no
labels, the Kroki setting, the sanitiser on both paths, a hostile label through the vendored Pele, real Egeria diagrams,
a source over 50,000 characters, and long names."""
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_egeria_diagrams_node_tests_pass():
    r = subprocess.run(["node", "--test", str(ROOT / "tests/js/egeria_diagrams.test.js")],
                       capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-1000:]
