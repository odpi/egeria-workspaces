# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the Egeria project.
"""Notebook 07 (copies and versions, D-LP-3): it runs top to bottom from a checkout, with the network blocked, in well under 2 minutes; its
outputs are cleared; it holds no absolute or local path; it imports only the standard library, the generator beside it and pyegeria's layout
recognizer, plus the display helper; NON-DEFAULT CONFIGURATION is printed before the result; the counts are one original, ten copies and one
look-alike; the not-wired-up cells are marked and do nothing; it reads no environment variable."""
import json
import re
import subprocess
import sys
import time
from pathlib import Path

import pytest

layout = pytest.importorskip("pyegeria.layout")   # the notebook installs the pinned pyegeria release; without it these tests skip

HERE = Path(__file__).resolve().parents[1]
NB = HERE / "07 copies-and-versions.ipynb"
NB04A = HERE / "04a simulation-case-layout.ipynb"
PACKAGE_PARENT = str(Path(layout.__file__).resolve().parents[2])   # where pyegeria is installed: handed to the isolated runner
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


def package_banner():
    """The recognizer's own NON-DEFAULT CONFIGURATION line, taken from the package (never copied here)."""
    from pyegeria.layout import configuration
    from pyegeria.layout.profiles import SHIPPED_DIR, load_profile
    conf = dict(configuration.provenance(load_profile("generic-relevance", SHIPPED_DIR)), default_configuration=False)
    return next(line for line in configuration.report_section(conf) if "NON-DEFAULT CONFIGURATION" in line).replace("**", "")


def cells(nb=NB):
    return json.loads(nb.read_text(encoding="utf-8"))["cells"]


def run():
    t = time.time()
    r = subprocess.run([sys.executable, "-I", "-c", RUNNER, str(NB), PACKAGE_PARENT], capture_output=True, text=True, timeout=120,
                       env={})                                       # nothing from the environment reaches the run
    assert r.returncode == 0, r.stderr[-2000:]
    assert time.time() - t < 120
    return r.stdout


def picture(out, answer):
    """The folders listed under one branch of the grouping picture."""
    lines = out[out.index("the drive\n"):].splitlines()[1:]
    start = next(i for i, line in enumerate(lines) if line[4:].startswith(answer + " ("))
    members = []
    for line in lines[start + 1:]:
        if not line.endswith("/"):
            break
        members.append(line[8:-1])
    return members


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
    assert mods <= {"json", "sys", "tempfile", "pathlib", "collections", "shutil", "copies_gen", "layout_show", "pyegeria"}, mods


def test_no_environment_variable_and_no_optional_cell():
    src = "\n".join("".join(c["source"]) for c in cells() if c["cell_type"] == "code")
    assert "environ" not in src and "getenv" not in src and "LAYOUT_STORE_PATHLIST" not in src


def test_the_install_cell_is_the_same_pin_as_04a():
    pin = [c for c in cells() if c["cell_type"] == "code" and "".join(c["source"]).startswith("%pip")]
    pin04a = [c for c in cells(NB04A) if c["cell_type"] == "code" and "".join(c["source"]).startswith("%pip")]
    assert len(pin) == 1 and pin[0]["source"] == pin04a[0]["source"]
    assert "pyegeria==6.3.11" in "".join(pin[0]["source"])


def test_the_counts_are_ten_copies_and_one_look_alike():
    intro = "".join(cells()[0]["source"])
    assert "# 07 Copies and versions" in intro and "**ten\ncopies of it** and **one look-alike**" in intro


def test_not_wired_up_cells_are_marked_and_do_nothing():
    code = ["".join(c["source"]) for c in cells() if c["cell_type"] == "code"]
    later = [c for c in code if c.startswith("# Not wired up yet")]
    assert len(later) == 2
    for c in later:
        assert "WIRED_UP = False" in c and "requests" not in c and "pyegeria" not in c
    assert any("## What comes next" in "".join(c["source"]) for c in cells() if c["cell_type"] == "markdown")


def test_it_runs_top_to_bottom_without_network_in_under_two_minutes():
    out = run()
    assert "113 files; 1 original, 10 copies, 1 look-alike" in out
    banner = out.index(package_banner() + "\noverlay: copies-and-versions on generic-relevance\n")
    assert banner < out.index("11 datasets recognized; 1 backup folder hidden (10 files): field-survey.bak\n")
    assert "a group of 7 datasets with the same 10 file names\n" in out
    for dataset in ("backup/field-survey", "desktop/field-survey", "field-survey", "field-survey (copy)", "field-survey_final",
                    "field-survey_final_v2", "shared/field-survey"):
        assert re.search("^" + re.escape(dataset) + " +group 1$", out, re.M), dataset
    for dataset in ("field-survey-2", "versions/v1", "versions/v2", "versions/v3"):
        assert re.search("^" + re.escape(dataset) + " +not in any group$", out, re.M), dataset
    assert picture(out, "equivalent") == ["backup/field-survey", "field-survey", "field-survey (copy)", "shared/field-survey"]
    assert picture(out, "divergent") == ["desktop/field-survey", "field-survey_final", "field-survey_final_v2"]
    assert picture(out, "hidden backup") == ["field-survey.bak"]
    assert "9 of 12 folders identified; misses: versions/v1, versions/v2, versions/v3\n" in out
    assert "work folder removed" in out
