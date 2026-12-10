# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the Egeria project.
"""Notebook 06 (regenerate or keep, D-LP-3): it runs top to bottom from a checkout, with the network blocked, in well under 2 minutes; its
outputs are cleared; it holds no absolute or local path; it imports only the standard library, the generator beside it and pyegeria's layout
recognizer, plus the display helper; NON-DEFAULT CONFIGURATION is printed before the result; the not-wired-up cells are marked; the optional cell does nothing
when LAYOUT_STORE_PATHLIST is unset or empty, and runs on a path list when it is set."""
import json
import re
import subprocess
import sys
import time
from pathlib import Path

import pytest

layout = pytest.importorskip("pyegeria.layout")   # the notebook installs the pinned pyegeria release; without it these tests skip

HERE = Path(__file__).resolve().parents[1]
NB = HERE / "06 regenerate-or-keep.ipynb"
NB04A = HERE / "04a simulation-case-layout.ipynb"
PACKAGE_PARENT = str(Path(layout.__file__).resolve().parents[2])   # where pyegeria is installed: handed to the isolated runner


def package_banner():
    """The recognizer's own NON-DEFAULT CONFIGURATION line, taken from the package (never copied here)."""
    from pyegeria.layout import configuration
    from pyegeria.layout.profiles import SHIPPED_DIR, load_profile
    conf = dict(configuration.provenance(load_profile("generic-relevance", SHIPPED_DIR)), default_configuration=False)
    return next(line for line in configuration.report_section(conf) if "NON-DEFAULT CONFIGURATION" in line).replace("**", "")
RUNNER = r'''
import json, os, socket, sys
nb, pkg = sys.argv[1], sys.argv[2]
sys.path.insert(0, pkg)
import pyegeria.layout   # imported before the network is blocked: pyegeria imports ssl, whose socket subclass needs the real socket
os.chdir(os.path.dirname(nb))
def no_net(*a, **k):
    raise OSError("network blocked")
socket.socket = no_net
socket.create_connection = no_net
g = {"__name__": "__main__"}
for c in json.load(open(nb, encoding="utf-8"))["cells"]:
    if c["cell_type"] == "code" and not "".join(c["source"]).startswith("%"):   # a magic line, the install cell, is not run here
        exec(compile("".join(c["source"]), "<cell>", "exec"), g)
'''


def cells(nb=NB):
    return json.loads(nb.read_text(encoding="utf-8"))["cells"]


def run(pathlist=None):
    env = {} if pathlist is None else {"LAYOUT_STORE_PATHLIST": pathlist}   # nothing else from the environment reaches the run
    t = time.time()
    r = subprocess.run([sys.executable, "-I", "-c", RUNNER, str(NB), PACKAGE_PARENT], capture_output=True, text=True, timeout=120, env=env)
    assert r.returncode == 0, r.stderr[-2000:]
    assert time.time() - t < 120
    return r.stdout


def row(out, *values):
    """A table row, as the display helper prints it outside a notebook."""
    return re.search("^" + " +".join(re.escape(v) for v in values) + "$", out, re.M)


def test_outputs_are_cleared():
    for c in cells():
        if c["cell_type"] == "code":
            assert c["outputs"] == [] and c["execution_count"] is None


def test_no_absolute_or_local_path():
    text = NB.read_text(encoding="utf-8")
    for pat in (r"/Users/", r"/home/", r"/private/", r"/tmp/", r"[A-Za-z]:\\\\", r"~/", r"\.re-gate", r"localGit"):
        assert not re.search(pat, text), pat


def test_imports_only_the_standard_library_the_generator_and_pyegeria():
    src = "\n".join("".join(c["source"]) for c in cells() if c["cell_type"] == "code")
    mods = set(re.findall(r"^\s*(?:from|import)\s+([A-Za-z_][\w]*)", src, re.M))
    assert mods <= {"json", "os", "sys", "tempfile", "pathlib", "collections", "shutil", "regen_keep_gen", "layout_show", "pyegeria"}, mods


def test_the_install_cell_is_the_same_pin_as_04a():
    pin = [c for c in cells() if c["cell_type"] == "code" and "".join(c["source"]).startswith("%pip")]
    pin04a = [c for c in cells(NB04A) if c["cell_type"] == "code" and "".join(c["source"]).startswith("%pip")]
    assert len(pin) == 1 and pin[0]["source"] == pin04a[0]["source"]
    assert "pyegeria==6.3.11" in "".join(pin[0]["source"])


def test_not_wired_up_cells_are_marked_and_do_nothing():
    code = ["".join(c["source"]) for c in cells() if c["cell_type"] == "code"]
    later = [c for c in code if c.startswith("# Not wired up yet")]
    assert len(later) == 2
    for c in later:
        assert "WIRED_UP = False" in c and "requests" not in c and "pyegeria" not in c
    assert any("lineage" in c for c in later)
    assert any("## What comes next" in "".join(c["source"]) for c in cells() if c["cell_type"] == "markdown")


def test_it_runs_top_to_bottom_without_network_in_under_two_minutes():
    out = run()
    assert "analysis-blend-uniformity: 65 files, 31890 bytes" in out
    assert "generic-relevance: 13 files hidden as rebuildable output (10.7% of bytes); 52 files unclassified" in out
    banner = out.index(package_banner() + "\noverlay: regenerate-or-keep on generic-relevance 0.5.0\n")
    assert banner < out.index("52% of bytes can be regenerated, by names")
    assert row(out, "keep", "25", "13095", "41.1%")
    assert row(out, "regenerable", "35", "16517", "51.8%")
    assert row(out, "cannot-tell", "5", "2278", "7.1%")
    assert "61 of 65 files agree; 4 misses:" in out
    assert row(out, "processed/manual-corrections.csv", "keep", "regenerable", "R-rk-derived")
    assert len(re.findall(r"^raw/converted/\S+ +regenerable +keep +R-rk-raw$", out, re.M)) == 3
    assert "drift (conformance findings), clean -> raw-edited: 0 new since last survey; 0 resolved; 0 unchanged" in out
    assert "rerun: 41 files changed size; raw files changed: 3\n" in out
    assert "raw-edited: raw files changed: 1\n" in out
    assert re.search(r"^raw/converted/run-020\.parquet +the pipeline ran again +\d+ +\d+$", out, re.M)
    assert re.search(r"^raw/instrument/batch-05/run-020\.csv +someone edited it +\d+ +\d+$", out, re.M)
    assert "optional cell skipped: LAYOUT_STORE_PATHLIST is not set" in out
    assert "work folder removed" in out


def test_the_optional_cell_does_nothing_when_the_variable_is_empty():
    out = run(pathlist="")
    assert "optional cell skipped: LAYOUT_STORE_PATHLIST is not set" in out and "your path list" not in out


def test_the_optional_cell_runs_on_a_path_list_when_the_variable_is_set(tmp_path):
    sys.path.insert(0, str(HERE))
    try:
        import regen_keep_gen
    finally:
        sys.path.remove(str(HERE))
    files, truth = regen_keep_gen.generate(2)
    paths = regen_keep_gen.write_outputs(files, truth, tmp_path / "mine")
    out = run(pathlist=str(paths))
    assert "optional cell skipped" not in out
    assert f"your path list: {len(files)} files; NON-DEFAULT CONFIGURATION (overlay regenerate-or-keep)" in out
