# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the ODPi Egeria project.
"""A batch that relies on an option of a Dr.Egeria command isn't run, by hand or automatically, when the installed pyegeria
doesn't have it. pyegeria ignores an unknown option, so without "Only Add Missing" the valid values would be replaced."""
import asyncio
from pathlib import Path
from types import SimpleNamespace

import pytest

import bootstrap_batches as bb
import bootstrap_monitor_handler as bm

HANDLER = Path(__file__).resolve().parent.parent
NEEDS = {"needsOption": {"command": "Setup Valid Metadata Value", "option": "Only Add Missing"}}


def installed(monkeypatch, *options):
    spec = {"Attributes": [{"name": name} for name in options]}
    monkeypatch.setattr(bb, "_commands_module", lambda: SimpleNamespace(get_command_spec=lambda command: spec, command_list=[]))


def the_batch(monkeypatch):
    monkeypatch.setattr(bb, "_INBOX_ROOT", HANDLER / "no-such-folder")
    return next(b for b in bb.discover_batches() if b["id"] == "portal-report-spec-valid-values")


def test_the_option_decides(monkeypatch):
    installed(monkeypatch, "Preferred Value")
    assert "doesn't have the option Only Add Missing" in bb._blocked(NEEDS)
    installed(monkeypatch, "Preferred Value", "Only Add Missing")
    assert bb._blocked(NEEDS) is None and bb._blocked({}) is None


@pytest.mark.parametrize("needs", [{"command": "Setup Valid Metadata Value"}, "Only Add Missing"])
def test_what_cant_be_checked_isnt_run(needs):
    assert "couldn't check" in bb._blocked({"needsOption": needs})


def test_an_unknown_command_is_refused():
    assert "doesn't have the option" in bb._blocked({"needsOption": {"command": "Setup Nothing At All", "option": "X"}})


def test_an_option_of_the_installed_pyegeria_is_found():
    assert bb._blocked({"needsOption": {"command": "Setup Valid Metadata Value", "option": "Metadata Value Table"}}) is None


def test_the_command_list_is_loaded(monkeypatch):
    monkeypatch.setattr(bb, "_command_names", None)
    assert "setup valid metadata value" in bb._known_commands()


def test_by_hand_it_says_why_and_runs_nothing(monkeypatch):
    installed(monkeypatch)
    monkeypatch.setattr(bb, "run_command", lambda *a: pytest.fail("it ran"))
    batch = the_batch(monkeypatch)
    assert any(w["level"] == "error" and "Only Add Missing" in w["message"] for w in batch["warnings"])
    [result] = asyncio.run(bb.run_batch(batch))
    assert result["status"] == "failed" and "Update pyegeria first." in result["message"]


@pytest.mark.parametrize("options, heals", [([], 0), (["Only Add Missing"], 1)])
def test_the_automatic_run_is_held_back_too(monkeypatch, options, heals):
    installed(monkeypatch, *options)
    monkeypatch.setattr(bb, "enabled_batches", lambda b=the_batch(monkeypatch): [b])
    monkeypatch.setattr(bm, "BOOTSTRAP_FAMILIES", [])
    monkeypatch.setitem(bm._state, "families", {})
    healed = []

    async def missing(family):
        assert family["canary_property"] == "qualifiedName"
        return False, True

    async def heal(family, seen):
        healed.append(family["name"])
        return "ok"

    monkeypatch.setattr(bm, "_canary_present", missing)
    monkeypatch.setattr(bm, "_heal_family", heal)
    asyncio.run(bm.check_and_heal_all())
    state = bm._state["families"]["batch:portal-report-spec-valid-values"]
    assert len(healed) == heals
    if not heals:
        assert state["healState"] == "needs attention" and "Update pyegeria first." in state["healDetail"]
