"""
SPDX-License-Identifier: Apache-2.0
Copyright Contributors to the ODPi Egeria project.

A Dr.Egeria run's settings and results belong only to that run, whichever way it is started (the plugin's
/dr-egeria/process, or the Portal's Run button) and while another run is going. pyegeria's client and Dr.Egeria's
dispatcher are fakes, so no Egeria is needed.
"""
import os
import sys
import threading
from pathlib import Path

import pytest

_MODULE_DIR = Path(__file__).resolve().parent.parent
if str(_MODULE_DIR) not in sys.path:
    sys.path.insert(0, str(_MODULE_DIR))

import demo_config  # noqa: E402
import dr_egeria_commands_handler as button  # noqa: E402
import dr_egeria_md  # noqa: E402
import egeria_auth  # noqa: E402
import pyegeria_handler as plugin  # noqa: E402

OURS = "https://portal.test:9443"


class Runs:
    """The fake Dr.Egeria. A document's text is its run's name; `results`, `during` and `prints` say what it does."""

    def __init__(self):
        self.clients, self.results, self.during, self.prints = {}, {}, {}, True

    async def run(self, client, name):
        self.clients[name] = client
        if self.prints:
            print(f"start of {name}")
        self.during.get(name, lambda: None)()
        if self.prints:
            print(f"end of {name}")
        return self.results.get(name, [{"is_command": True, "status": "success", "verb": "Create",
                                        "object_type": "Glossary", "message": f"Created {name}"}])


@pytest.fixture
def runs(monkeypatch, tmp_path):
    r = Runs()

    class Client:
        def __init__(self, server, url, user_id=None, user_pwd=None):
            self.server, self.url, self.user_id = server, url, user_id

        def create_egeria_bearer_token(self, user_id=None, user_pwd=None):
            pass

    class Dispatcher:
        def __init__(self, client):
            self.client = client

        async def dispatch_batch(self, commands, context=None):
            return await r.run(self.client, commands[0])

    class Extractor:
        def __init__(self, content):
            self.content = content

        def extract_commands(self):
            return [self.content.strip()] if self.content.strip() else []

    monkeypatch.setattr(dr_egeria_md, "EgeriaTech", Client)
    monkeypatch.setattr(dr_egeria_md, "setup_dispatcher", Dispatcher)
    monkeypatch.setattr(dr_egeria_md, "UniversalExtractor", Extractor)
    for name in egeria_auth._PLATFORM_ENV_VARS:
        monkeypatch.setenv(name, OURS)
    monkeypatch.setenv("EGERIA_VIEW_SERVER", "portal-server")
    monkeypatch.setenv("EGERIA_ROOT_PATH", str(tmp_path))
    monkeypatch.setenv("EGERIA_INBOX_PATH", "inbox")
    monkeypatch.setenv("EGERIA_OUTBOX_PATH", "outbox")
    monkeypatch.setattr(button, "EGERIA_ROOT_PATH", str(tmp_path))
    monkeypatch.setattr(button, "EGERIA_INBOX_PATH", "inbox")
    monkeypatch.setattr(button, "EGERIA_OUTBOX_PATH", "outbox")
    monkeypatch.setattr(plugin, "DEMO_MODE", False)
    (tmp_path / "inbox").mkdir()
    r.root = tmp_path
    _sign_in(monkeypatch, True)
    return r


def _sign_in(monkeypatch, on):
    """Does this Portal have sign-in? Quickstart and Freshstart each read their own setting."""
    monkeypatch.setattr(plugin, "_LOGIN_REQUIRED", on)
    monkeypatch.setattr(demo_config, "SERVER_MANAGED_AUTH", on)


def _plugin_run(runs, name, text=None, **environment):
    folder = runs.root / f"{name}-inbox"
    folder.mkdir(exist_ok=True)
    (folder / "doc.md").write_text(name if text is None else text)
    settings = {"Dr.Egeria Inbox": f"{name}-inbox", "Egeria View Server": f"{name}-server", **environment}
    return plugin._invoke_processor(plugin.ProcessRequest(
        input_file="doc.md", environment_key="e", user_profile_key="p", user_id=name, user_pass="own",
        environment=settings, user_profile={"Egeria Local Qualifier": name}))


def _button_run(name):
    identity = button.DrEgeriaIdentity(platform_url=os.environ["EGERIA_PLATFORM_URL"],
                                       server=os.environ["EGERIA_VIEW_SERVER"], user_id=name, user_pwd="own")
    return button._build_execute_response(button._write_and_execute(name, "process", identity), "process")


def _together(*starts):
    """Run each in its own thread and return their answers in order."""
    answers = [None] * len(starts)

    def go(i, start):
        answers[i] = start()

    threads = [threading.Thread(target=go, args=item, daemon=True) for item in enumerate(starts)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(30)
    assert None not in answers
    return answers


def _meet(runs, *names):
    """Hold every named run at its middle until all of them are there, so that they overlap."""
    barrier = threading.Barrier(len(names))
    for name in names:
        runs.during[name] = lambda: barrier.wait(20)


# ── Settings ──────────────────────────────────────────────────────────────────

def test_a_run_leaves_the_portals_settings_as_they_are(runs):
    before, during = dict(os.environ), {}
    runs.during["anna"] = lambda: during.update(os.environ)
    answer = _plugin_run(runs, "anna", console_width="77", **{"Dr.Egeria Outbox": "mine", "Pyegeria Root": str(runs.root),
                                                             "Egeria Mermaid Folder": "mine"})
    assert answer.status == "success" and runs.clients["anna"].server == "anna-server"
    assert during == before and dict(os.environ) == before


def test_two_runs_at_once_each_use_their_own_settings(runs):
    _meet(runs, "anna", "ben", "cara")
    anna, ben, cara = _together(lambda: _plugin_run(runs, "anna"), lambda: _plugin_run(runs, "ben"),
                                lambda: _button_run("cara"))
    assert (anna.status, ben.status, cara["success"]) == ("success", "success", True)
    assert {n: (c.server, c.user_id) for n, c in runs.clients.items()} == {
        "anna": ("anna-server", "anna"), "ben": ("ben-server", "ben"), "cara": ("portal-server", "cara")}
    assert anna.input_file.endswith("anna-inbox/doc.md") and ben.input_file.endswith("ben-inbox/doc.md")


def test_a_local_portal_accepts_the_platform_a_request_names_for_that_run_only(runs, monkeypatch):
    asked = "https://localhost:9555"
    seen = {}
    runs.during["anna"] = lambda: seen.update(own=egeria_auth.allowed_platform_urls())
    _sign_in(monkeypatch, False)
    assert _plugin_run(runs, "anna", **{"Egeria Platform URL": asked}).status == "success"
    assert runs.clients["anna"].url == asked and asked in seen["own"]
    assert egeria_auth.allowed_platform_urls() == {OURS}


def test_a_portal_with_sign_in_adds_no_platform(runs):
    seen = {}
    runs.during["anna"] = lambda: seen.update(own=egeria_auth.allowed_platform_urls())
    _plugin_run(runs, "anna", **{"Egeria Integration Daemon URL": "https://asked.test:9443"})
    assert seen["own"] == {OURS}


# ── Results ───────────────────────────────────────────────────────────────────

def test_each_run_gets_only_what_it_printed(runs):
    _meet(runs, "anna", "ben", "cara", "dora")
    anna, ben, cara, dora = _together(lambda: _plugin_run(runs, "anna"), lambda: _plugin_run(runs, "ben"),
                                      lambda: _button_run("cara"), lambda: _button_run("dora"))
    for name, text in (("anna", anna.console_output), ("ben", ben.console_output), ("cara", cara["output"]),
                       ("dora", dora["output"])):
        assert text.split() == f"start of {name} end of {name}".split()


def test_what_the_portal_prints_is_not_part_of_a_run(runs, capsys):
    runs.during["anna"] = lambda: _together(lambda: print("the Portal's own line") or True)
    answer = _plugin_run(runs, "anna")
    print("after the run")
    assert "own line" not in answer.console_output
    assert capsys.readouterr().out == "the Portal's own line\nafter the run\n"


def test_a_run_names_no_file_that_another_run_put_in_the_outbox(runs):
    runs.prints = False
    runs.results["anna"] = [{"is_command": True, "status": "success", "verb": "Create", "object_type": "Glossary"}]
    runs.during["anna"] = lambda: (runs.root / "outbox" / "somebody-elses.md").write_text("somebody else's text")
    answer = _button_run("anna")
    assert answer["success"] and "output_file" not in answer and "else" not in answer["output"]


def test_the_plugin_is_given_the_file_its_own_run_names(runs):
    runs.during["anna"] = lambda: print("Output file: anna.md")
    runs.during["ben"] = lambda: None
    anna, ben = _together(lambda: _plugin_run(runs, "anna"), lambda: _plugin_run(runs, "ben"))
    assert (anna.output_file, ben.output_file) == ("anna.md", None)


# ── The plugin's answer says when commands were skipped ───────────────────────

@pytest.mark.parametrize("status", ["failure", "warning"])
def test_the_plugin_is_told_which_commands_did_not_run(runs, status):
    words = "No specification found for command: Create Widget"
    runs.results["anna"] = [
        {"is_command": True, "status": "success", "verb": "Create", "object_type": "Glossary", "message": "Created"},
        {"is_command": True, "status": status, "verb": "Create", "object_type": "Widget", "message": words}]
    answer = _plugin_run(runs, "anna")
    assert answer.status == "error"
    assert "1 of 2 commands didn't complete" in answer.message and f"Create Widget: {words}" in answer.message


def test_the_plugin_is_told_when_nothing_ran(runs):
    answer = _plugin_run(runs, "anna", text="")
    assert answer.status == "error" and "No valid Egeria commands found" in answer.message
    assert plugin._invoke_processor(plugin.ProcessRequest(
        input_file="not-there.md", environment_key="e", user_profile_key="p", user_id="u",
        user_pass="own")).status == "error"


def test_words_in_an_answer_are_not_taken_for_a_failure(runs):
    runs.prints = False
    runs.results["anna"] = [{"is_command": True, "status": "success", "verb": "View", "object_type": "Report",
                             "output": "Glossary of failed exception handling\nOutput file: a term"}]
    answer = _plugin_run(runs, "anna")
    assert answer.status == "success" and answer.output_file is None
    assert "Glossary of failed exception handling" in answer.console_output
