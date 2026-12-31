"""A notebook that Data Initialization ran can be run again in Jupyter, by another user: anybody may replace what it wrote,
and pyegeria's debug_log.log is not left in the workbook folder. Runs the real notebook runner."""
import subprocess
import sys

import pytest

nbformat = pytest.importorskip("nbformat")
pytest.importorskip("nbclient")
pytest.importorskip("ipykernel")

import bootstrap_batches as bb
import workbook_files


@pytest.fixture
def run(tmp_path):
    folder, executed = tmp_path / "workbook", tmp_path / "runs"
    folder.mkdir()
    executed.mkdir()

    def run(source):
        nbformat.write(nbformat.v4.new_notebook(cells=[nbformat.v4.new_code_cell(source)]), folder / "nb.ipynb")
        (folder / "nb.ipynb").chmod(0o644)
        done = subprocess.run([sys.executable, "-c", bb._NOTEBOOK_RUNNER, "nb.ipynb", str(executed / "nb.ipynb"), "60", "60"],
                              cwd=folder, capture_output=True, text=True, timeout=120, umask=0o022)
        return done.returncode, folder, executed
    return run


def _mode(path):
    return path.stat().st_mode & 0o777


WRITES = """
import os, pathlib, subprocess
pathlib.Path("report.md").write_text("report")
pathlib.Path("old.md").write_text("again")
pathlib.Path("made/inside").mkdir(parents=True)
pathlib.Path("made/inside/data.csv").write_text("1")
os.close(os.open("private.txt", os.O_CREAT | os.O_WRONLY, 0o600))
pathlib.Path("debug_log.log").write_text("log")
"""


@pytest.mark.parametrize("ending, code", [("", 0), ("raise ValueError('no')", 1)])
def test_anybody_can_replace_what_a_notebook_wrote(run, tmp_path, ending, code):
    (tmp_path / "workbook/old.md").write_text("before")
    (tmp_path / "workbook/old.md").chmod(0o644)
    (tmp_path / "workbook/untouched.md").write_text("x")
    (tmp_path / "workbook/untouched.md").chmod(0o644)
    import os
    os.utime(tmp_path / "workbook/untouched.md", (1, 1))
    returned, folder, executed = run(WRITES + ending)
    assert returned == code
    assert {name: _mode(folder / name) for name in ("report.md", "old.md", "private.txt", "made/inside/data.csv")} == dict.fromkeys(
        ("report.md", "old.md", "private.txt", "made/inside/data.csv"), 0o666)
    assert _mode(folder / "made") == _mode(folder / "made/inside") == 0o777
    assert _mode(folder / "untouched.md") == 0o644
    assert not (folder / "debug_log.log").exists()
    assert (executed / "debug_log.log").read_text() == "log"
    assert _mode(executed / "nb.ipynb") == 0o644                    # the executed copy is not opened up


def test_a_log_that_jupyter_wrote_stays(run, tmp_path):
    (tmp_path / "workbook/debug_log.log").write_text("from Jupyter")
    _, folder, executed = run("open('debug_log.log', 'a').write('+')")
    assert (folder / "debug_log.log").read_text() == "from Jupyter+"
    assert not (executed / "debug_log.log").exists()


def test_a_log_an_earlier_portal_left_is_taken_away(tmp_path, monkeypatch):
    folder, executed = tmp_path / "workbook", tmp_path / "runs"
    folder.mkdir()
    executed.mkdir()
    (folder / "debug_log.log").write_text("old")
    monkeypatch.setattr(workbook_files, "_left_by_an_earlier_run", lambda log, folder: True)
    with workbook_files.usable_by_jupyter(folder, executed):
        pass
    assert not (folder / "debug_log.log").exists() and (executed / "debug_log.log").exists()


def test_a_link_out_of_the_folder_is_left_alone(tmp_path):
    folder, outside = tmp_path / "workbook", tmp_path / "outside.txt"
    folder.mkdir()
    with workbook_files.usable_by_jupyter(folder, tmp_path):
        outside.write_text("x")
        outside.chmod(0o600)
        (folder / "link").symlink_to(outside)
    assert _mode(outside) == 0o600
