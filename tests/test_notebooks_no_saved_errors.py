"""The notebooks we ship hold no saved error output.

Someone who opens a notebook sees its saved output before running anything, so an error saved by whoever ran it last looks
like a fault in their own installation. Clear such output before committing (Jupyter: Clear Cell Output).
"""
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Text that an ordinary (not "error") output holds when the cell failed.
FAILED = ("Traceback (most recent call last)", "ERROR: Could not install")


def saved_errors(notebook: dict) -> list[str]:
    found = []
    for number, cell in enumerate(notebook.get("cells", []), start=1):
        for output in cell.get("outputs", []):
            text = output.get("text") or output.get("data", {}).get("text/plain") or ""
            text = "".join(text)
            if output["output_type"] == "error":
                found.append(f"cell {number}: {output.get('ename')}")
            elif any(words in text for words in FAILED):
                found.append(f"cell {number}: the output of a failed command")
    return found


def _notebooks() -> list[str]:
    done = subprocess.run(["git", "ls-files", "-z", "*.ipynb"], cwd=ROOT, capture_output=True, text=True, check=True)
    return [name for name in done.stdout.split("\0") if name]


def test_no_notebook_has_a_saved_error():
    names = _notebooks()
    assert len(names) > 40
    found = [f"{name}: {error}" for name in names for error in saved_errors(json.loads((ROOT / name).read_text(encoding="utf-8")))]
    assert found == []


def test_a_saved_error_is_found():
    failed = {"cells": [{"outputs": [{"output_type": "error", "ename": "KeyError"}]},
                        {"outputs": [{"output_type": "stream", "text": ["Traceback (most recent call last)", ":"]}]},
                        {"outputs": [{"output_type": "stream", "text": ["Error handling\n"]}]}]}
    assert saved_errors(failed) == ["cell 1: KeyError", "cell 2: the output of a failed command"]
