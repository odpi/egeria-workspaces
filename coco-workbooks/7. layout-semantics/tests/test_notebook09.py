# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the Egeria project.
"""Notebook 09 (a drug submission's folders): it runs top to bottom with the network blocked, finds exactly the four faults, says each time that
it checks names only, and its outputs are cleared."""
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

layout = pytest.importorskip("pyegeria.layout")

from test_notebook06 import PACKAGE_PARENT, RUNNER  # noqa: E402

HERE = Path(__file__).resolve().parents[1]
NB = HERE / "09 drug-submission-folders.ipynb"
NAMES_ONLY = "Checks names only. It does not open files, compare checksums or validate a submission."
CELLS = json.loads(NB.read_text(encoding="utf-8"))["cells"]
TEXT = "\n".join("".join(c["source"]) for c in CELLS)


def test_outputs_are_cleared_and_no_local_path():
    assert all(c["outputs"] == [] and c["execution_count"] is None for c in CELLS if c["cell_type"] == "code")
    assert not re.search(r"/Users/|/home/|/tmp/|~/|localGit", TEXT)


def test_it_says_what_it_does_not_do_and_claims_nothing_more():
    assert TEXT.count(NAMES_ONLY) == 2 and NAMES_ONLY in (HERE / "README.md").read_text(encoding="utf-8")
    assert not re.search(r"compliant|ready to submit|valid submission", TEXT, re.I)
    assert "copyright ICH" in TEXT and "ICH doesn't endorse it" in TEXT


@pytest.mark.skipif(not (Path(layout.__file__).parent / "profiles" / "ectd-submission.yaml").is_file(),
                    reason="this pyegeria is older than 6.3.19: it has no ectd-submission layout")
def test_it_runs_and_finds_exactly_the_four_faults():
    r = subprocess.run([sys.executable, "-I", "-c", RUNNER, str(NB), PACKAGE_PARENT], capture_output=True, text=True, timeout=60, env={})
    assert r.returncode == 0, r.stderr[-2000:]
    assert NAMES_ONLY in r.stdout
    assert r.stdout.count("No problems with the top-level names. This doesn't validate the submission.") == 2
    assert "4 problems with names" in r.stdout
    for where, problem in (("0000/M2", "misnamed"), ("0000/drafts", "unexpected"), ("0001/index-md5.txt", "missing"), ("notes.txt", "unexpected")):
        assert re.search(rf"^{re.escape(where)} +{problem}$", r.stdout, re.M), where
