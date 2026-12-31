"""
SPDX-License-Identifier: Apache-2.0
Copyright Contributors to the ODPi Egeria project.

/dr-egeria/process and the Portal's platform addresses, in the three ways Quickstart can run:
  - with sign-in (the demo, or server-managed sign-in) they come from the Portal's configuration only;
  - a local Quickstart, which has no sign-in, takes them from the request's environment settings.
"""
import os
import sys
from pathlib import Path

import pytest

_MODULE_DIR = Path(__file__).resolve().parent.parent
if str(_MODULE_DIR) not in sys.path:
    sys.path.insert(0, str(_MODULE_DIR))

import pyegeria_handler as handler  # noqa: E402
from egeria_auth import _PLATFORM_ENV_VARS  # noqa: E402

OURS, ASKED = "https://portal.test:9443", "https://asked.test:9443"
SETTINGS = {"Egeria Platform URL": ASKED, "Egeria View Server URL": ASKED, "Egeria Integration Daemon URL": ASKED,
            "Egeria Engine Host URL": ASKED, "Egeria Home Glossary Name": "ignored here", "console_width": "77"}


@pytest.fixture
def run(monkeypatch):
    """The configuration of one request's run."""
    for name in _PLATFORM_ENV_VARS:
        monkeypatch.setenv(name, OURS)
    monkeypatch.setenv("EGERIA_WIDTH", "100")

    def configuration():
        before = dict(os.environ)
        config = handler._run_configuration(handler.ProcessRequest(
            input_file="none.md", environment_key="e", user_profile_key="p", user_id="u", user_pass="own",
            environment=SETTINGS))
        assert dict(os.environ) == before        # the Portal's own settings are never changed
        return config
    return configuration


@pytest.mark.parametrize("demo,login,run_uses,width", [(True, True, OURS, "100"), (False, True, ASKED, "77")],
                         ids=["demo", "server-managed sign-in"])
def test_with_sign_in_the_portals_addresses_are_its_own(run, monkeypatch, demo, login, run_uses, width):
    monkeypatch.setattr(handler, "DEMO_MODE", demo)
    monkeypatch.setattr(handler, "_LOGIN_REQUIRED", login)
    config = run()
    assert (config.platform_url, config.platforms, config.settings["EGERIA_WIDTH"]) == (run_uses, (), width)


def test_a_local_quickstart_takes_them_from_the_request(run, monkeypatch):
    monkeypatch.setattr(handler, "DEMO_MODE", False)
    monkeypatch.setattr(handler, "_LOGIN_REQUIRED", False)
    config = run()
    assert config.platform_url == ASKED and set(config.platforms) == {ASKED}
