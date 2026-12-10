"""A changed static file must come with a new ?v= stamp in the page that loads it.

The browser keeps a script for as long as its URL stays the same, so a page that still says `?v=old` keeps running the old file.
`tests/static_stamps.json` keeps, for each listed file, an append-only `history` of (stamp, sha256) pairs, oldest first; the last
pair is the current one. To change a listed file: append a pair with a NEW stamp and the new hash, and put that stamp in the page.
Re-recording only the hash under the same stamp fails, because one stamp may never stand for two contents. An earlier pair's hash
may be null when it was not recorded.
"""
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RECORD = json.loads((Path(__file__).parent / "static_stamps.json").read_text())


def _stamps(page: Path, script: str) -> list[str]:
    return re.findall(rf'src="/static/{re.escape(script)}\?v=([^"]+)"', page.read_text(encoding="utf-8"))


def history_problems(script: str, history: list) -> list[str]:
    """What is wrong with one file's history: a stamp used twice (so one stamp for two contents, or no change), or a hash twice."""
    problems, seen_stamps, seen_hashes = [], {}, {}
    for pair in history:
        stamp, sha = pair["stamp"], pair["sha256"]
        if stamp in seen_stamps:
            problems.append(f"{script}: stamp {stamp} appears twice in the history; every change needs a NEW stamp")
        seen_stamps[stamp] = sha
        if sha is not None and sha in seen_hashes:
            problems.append(f"{script}: the same content is recorded under stamps {seen_hashes[sha]} and {stamp}")
        if sha is not None:
            seen_hashes[sha] = stamp
    return problems


def test_every_listed_file_matches_the_current_pair_in_its_history():
    problems = []
    for entry in RECORD["files"]:
        script, history = entry["script"], entry["history"]
        problems += history_problems(script, history)
        current = history[-1]
        for tree in entry["trees"]:
            base = ROOT / "compose-configs" / tree / "PyegeriaWebHandler"
            got = hashlib.sha256((base / "static" / script).read_bytes()).hexdigest()
            if got != current["sha256"]:
                problems.append(f"{tree}/{script}: content changed (hash {got[:12]}); append a pair with a NEW stamp to static_stamps.json")
            for page in entry["pages"]:
                found = _stamps(base / page, script)
                if found != [current["stamp"]]:
                    problems.append(f"{tree}/{page}: {script} carries {found}, the current stamp is {current['stamp']}")
    assert not problems, "\n".join(problems)


def test_re_recording_only_the_hash_under_the_same_stamp_fails():
    # last time: stamp s2 for content A. Someone edits the file (content B) and re-records only the hash, keeping s2.
    stale = [{"stamp": "s1", "sha256": None}, {"stamp": "s2", "sha256": "A"}, {"stamp": "s2", "sha256": "B"}]
    assert history_problems("x.js", stale), "a stamp that stands for two contents must fail"


def test_a_new_stamp_with_new_content_passes():
    assert not history_problems("x.js", [{"stamp": "s1", "sha256": None}, {"stamp": "s2", "sha256": "A"}, {"stamp": "s3", "sha256": "B"}])


def test_the_same_content_under_a_new_stamp_fails():
    assert history_problems("x.js", [{"stamp": "s1", "sha256": "A"}, {"stamp": "s2", "sha256": "A"}])
