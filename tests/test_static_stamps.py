"""A changed static file must come with a new ?v= stamp in the page that loads it.

The browser keeps a script for as long as its URL stays the same, so a page that still says `?v=old` keeps running the old file.
`tests/static_stamps.json` records, for each listed file, the hash of its content and the stamp its pages carry. Change the file
and this test fails until you record the new hash and a NEW stamp (and put that stamp in the page).
"""
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RECORD = json.loads((Path(__file__).parent / "static_stamps.json").read_text())


def _stamps(page: Path, script: str) -> list[str]:
    return re.findall(rf'src="/static/{re.escape(script)}\?v=([^"]+)"', page.read_text(encoding="utf-8"))


def test_every_listed_file_matches_its_recorded_hash_and_stamp():
    problems = []
    for entry in RECORD["files"]:
        script, want_hash, want_stamp = entry["script"], entry["sha256"], entry["stamp"]
        for tree in entry["trees"]:
            base = ROOT / "compose-configs" / tree / "PyegeriaWebHandler"
            got = hashlib.sha256((base / "static" / script).read_bytes()).hexdigest()
            if got != want_hash:
                problems.append(f"{tree}/{script}: content changed (hash {got[:12]}); record it in static_stamps.json with a NEW stamp")
            for page in entry["pages"]:
                found = _stamps(base / page, script)
                if found != [want_stamp]:
                    problems.append(f"{tree}/{page}: {script} carries {found}, recorded stamp is {want_stamp}")
    assert not problems, "\n".join(problems)


def test_a_new_stamp_differs_from_the_one_before():
    for entry in RECORD["files"]:
        assert entry["stamp"] != entry.get("previous_stamp"), f"{entry['script']}: the stamp was not changed"
