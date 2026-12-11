# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the Egeria project
"""Auto-heal reads dr_egeria's exit codes (pyegeria #676) and backs off a family that keeps failing.

0 carries on; 1 (some commands failed) and 3 (no commands) record that file and carry on; 2 (input
unreadable), 4 (the run failed) and anything unknown stop the family. A heal that ends without the
canary doubles the family's wait; the same failure N passes running stops healing ("needs attention").
This file is the same in the quickstart and freshstart trees.
"""
import asyncio
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import bootstrap_monitor_handler as mon  # noqa: E402


class _Proc:
    def __init__(self, code):
        self.returncode = code

    async def communicate(self):
        return b"tail of output", None


@pytest.fixture
def run_codes(tmp_path, monkeypatch):
    """Heal a family of docs whose dr_egeria runs exit with the given codes, in order."""
    ran = []

    def setup(codes, suffix=".md"):
        docs = []
        for i, _ in enumerate(codes):
            p = tmp_path / f"f{i}{suffix}"
            p.write_text("## Create Glossary\n")
            docs.append(str(p))
        it = iter(codes)

        async def fake_exec(*argv, **kw):
            ran.append(Path(argv[-1]).name)
            return _Proc(next(it))

        monkeypatch.setattr(mon, "_run_command", lambda d, u: (["dr_egeria", "--process", d], None, None))
        monkeypatch.setattr(mon.asyncio, "create_subprocess_exec", fake_exec)
        monkeypatch.setattr(mon, "_record_run", lambda d: None)
        return {"name": "T", "docs": docs}

    return setup, ran


def _heal(family):
    return asyncio.run(mon._heal_family(family))


def test_all_zero_is_ok(run_codes):
    setup, ran = run_codes
    result = _heal(setup([0, 0, 0]))
    assert result == "ok" and result.failed_files == [] and not result.stopped and len(ran) == 3


@pytest.mark.parametrize("code", [1, 3])
def test_1_and_3_record_the_file_and_carry_on(run_codes, code):
    setup, ran = run_codes
    result = _heal(setup([0, code, 0]))
    assert ran == ["f0.md", "f1.md", "f2.md"]
    assert result.failed_files == ["f1.md"] and not result.stopped
    assert result.startswith("healed, 1 file failed")


@pytest.mark.parametrize("code", [2, 4, 7, -9])
def test_2_4_and_unknown_codes_stop_the_family(run_codes, code):
    setup, ran = run_codes
    result = _heal(setup([0, code, 0]))
    assert ran == ["f0.md", "f1.md"]
    assert result.stopped and result.failed_files == ["f1.md"] and result.startswith("stopped on f1.md")


def test_a_failing_notebook_still_stops_the_family(run_codes):
    """Exit 1 means "some commands failed" only for dr_egeria; nbconvert's 1 is a failed notebook."""
    setup, ran = run_codes
    result = _heal(setup([0, 1, 0], suffix=".ipynb"))
    assert ran == ["f0.ipynb", "f1.ipynb"] and result.stopped


def test_exit_words_name_the_dr_egeria_codes():
    assert "no Dr.Egeria command" in mon._exit_words("a.md", 3)
    assert mon._exit_words("a.ipynb", 3) == "exit 3"


# ── back-off ────────────────────────────────────────────────────────────────

@pytest.fixture
def clock(monkeypatch):
    now = {"t": 1_000_000.0}
    monkeypatch.setattr(mon, "_clock", lambda: now["t"])
    return now


def _failed(files=("b.md",), stopped=False):
    return mon._HealResult("healed, 1 file failed: b.md" if not stopped else "stopped on b.md (exit 4)",
                           list(files), stopped=stopped)


def test_two_failing_passes_double_the_wait(clock):
    fam = {}
    mon._after_heal(fam, _failed(), canary_back=False)
    first = fam["nextHealAt"] - clock["t"]
    assert fam["healState"] == "backing off" and first == mon._CHECK_INTERVAL * 2
    assert mon._heal_blocked(fam).startswith("backing off until")
    clock["t"] = fam["nextHealAt"]
    assert mon._heal_blocked(fam) is None
    mon._after_heal(fam, _failed(), canary_back=False)
    assert fam["nextHealAt"] - clock["t"] == first * 2


def test_the_wait_is_capped(clock, monkeypatch):
    monkeypatch.setattr(mon, "_HEAL_MAX_STALLED_PASSES", 100)
    fam = {}
    for _ in range(20):
        mon._after_heal(fam, _failed(files=(f"x{_}.md",)), canary_back=False)
    assert fam["nextHealAt"] - clock["t"] == mon._HEAL_BACKOFF_CAP


def test_a_pass_that_brings_the_canary_back_resets_the_back_off(clock):
    fam = {}
    mon._after_heal(fam, _failed(), canary_back=False)
    mon._after_heal(fam, _failed(), canary_back=True)
    assert fam["healState"] == "healed with failures" and "nextHealAt" not in fam and "failedPasses" not in fam
    assert mon._heal_blocked(fam) is None
    mon._after_heal(fam, mon._HealResult("ok"), canary_back=True)
    assert fam["healState"] == "healed" and fam["failedFiles"] == []


def test_the_same_failure_n_times_needs_attention_and_stops_healing(clock):
    fam = {}
    for _ in range(mon._HEAL_MAX_STALLED_PASSES):
        clock["t"] = fam.get("nextHealAt", clock["t"])
        mon._after_heal(fam, _failed(), canary_back=False)
    assert fam["healState"] == "needs attention"
    clock["t"] += 10 * mon._HEAL_BACKOFF_CAP
    assert mon._heal_blocked(fam) == "needs attention"
    mon._canary_back(fam)                     # a manual run brought the canary back
    assert fam["healState"] == "healed" and mon._heal_blocked(fam) is None


def test_different_failures_are_progress_not_a_stall(clock):
    fam = {}
    for i in range(mon._HEAL_MAX_STALLED_PASSES + 2):
        mon._after_heal(fam, _failed(files=(f"f{i}.md",)), canary_back=False)
    assert fam["healState"] == "backing off"


def test_an_unanswered_re_check_concludes_nothing(clock):
    fam = {}
    mon._after_heal(fam, _failed(), canary_back=None)
    assert fam["healState"] == "canary not re-checked" and "nextHealAt" not in fam
    assert mon._heal_blocked(fam) is None


def test_a_skipped_pass_changes_nothing(clock):
    fam = {}
    mon._after_heal(fam, "skipped: manual run in progress", canary_back=False)
    assert "healState" not in fam and "nextHealAt" not in fam


def test_no_re_heal_storm_over_an_hour(tmp_path, monkeypatch, clock):
    """A file that fails forever, the monitor ticking every _CHECK_INTERVAL for an hour: the family is
    healed a bounded number of times (today: every tick, 7 times)."""
    doc = tmp_path / "always-fails.md"
    doc.write_text("## Create Glossary\n")
    family = {"name": "storm", "docs": [str(doc)], "canary_type": "Glossary", "canary_name": "X"}
    heals = []

    async def fake_heal(fam, seen=None):
        heals.append(clock["t"])
        return mon._HealResult("healed, 1 file failed: always-fails.md", ["always-fails.md"])

    async def canary(fam):
        return False, True

    monkeypatch.setattr(mon, "BOOTSTRAP_FAMILIES", [family])
    monkeypatch.setattr(mon, "_dynamic_families", lambda: [])
    monkeypatch.setattr(mon, "_heal_family", fake_heal)
    monkeypatch.setattr(mon, "_canary_present", canary)
    monkeypatch.setattr(mon, "_bb_call", lambda *a, **k: None, raising=False)
    mon._state["families"].pop("storm", None)
    start = clock["t"]
    while clock["t"] - start <= 3600:
        asyncio.run(mon.check_and_heal_all())
        clock["t"] += mon._CHECK_INTERVAL
    assert len(heals) == 3                     # t=0, +20 min, +60 min (waits of 1,200 s then 2,400 s)
    status = mon.heal_status("storm")
    assert status["healState"] == "backing off" and status["failedFiles"] == ["always-fails.md"]
    mon._state["families"].pop("storm", None)


def test_heal_status_is_none_before_auto_heal_acts():
    assert mon.heal_status("never-seen") is None
