"""A sign-in lasts 2 hours in both environments, with compose and with Helm: Egeria's bearerTokenTimeout, in hours."""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FILES = [f for e in ("quickstart", "freshstart") for f in (f"runtime-volumes/{e}-platform-data/{e}.application.properties",
                                                          f"charts/egeria-platform/files/{e}/application.properties")]


@pytest.mark.parametrize("path", FILES)
def test_the_platform_keeps_a_sign_in_for_2_hours(path):
    assert re.findall(r"^bearerTokenTimeout=(.*)$", (ROOT / path).read_text(encoding="utf-8"), re.M) == ["2"]


def test_the_freshstart_readme_says_so():
    text = (ROOT / "compose-configs/egeria-freshstart/README.md").read_text(encoding="utf-8")
    assert "**A sign-in lasts 2 hours**" in text and "`bearerTokenTimeout`" in text
