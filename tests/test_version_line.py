"""The version line in the footer of the Portal and the sign-in page (Quickstart and Freshstart).

One file holds the version: static/workspaces-version.json (Quickstart's copy is canonical, Freshstart's is mirrored by
compose-configs/sync_shared_portal_files.py). The Portal container sees only PyegeriaWebHandler, so the file lives there.
These tests fail when the version and CHANGELOG.md disagree, so a release can't go out with the wrong number on its page.

To release: set "status" to "released" in that file, and have CHANGELOG.md's [Unreleased] heading become [<version>] - <date>.
The version file must have EXACTLY the text of that heading ("6.4", not "6.4.0"), because the Release notes link is
releases/tag/v<that text> and the tag is "v" plus that text (v6.4, v6.4.1). pyproject.toml's version may be written with a
trailing ".0" (6.4 and 6.4.0 match there). After a release, start the next version as "development" with a new [Unreleased].
"""
import json
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TREES = ("egeria-quickstart", "egeria-freshstart")


def _handler(tree):
    return ROOT / "compose-configs" / tree / "PyegeriaWebHandler"


VERSION_FILE = _handler("egeria-quickstart") / "static" / "workspaces-version.json"


def _info():
    return json.loads(VERSION_FILE.read_text(encoding="utf-8"))


def _key(version):
    """6.4 and 6.4.0 are the same release."""
    parts = [int(p) for p in version.split(".")]
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts)


def changelog_versions(text):
    """(has_unreleased, [versions with a dated heading, newest first])"""
    has_unreleased = bool(re.search(r"^## \[Unreleased\]", text, re.M))
    return has_unreleased, re.findall(r"^## \[([0-9][0-9.]*)\] - \d{4}-\d{2}-\d{2}", text, re.M)


def problems(info, changelog, pyproject):
    """What is wrong between the version file, CHANGELOG.md and pyproject.toml. Empty when they agree."""
    out = []
    version, status = info.get("version", ""), info.get("status")
    if not re.fullmatch(r"[0-9]+(\.[0-9]+)*", version):
        return [f"version {version!r} is not numbers and dots"]
    if status not in ("released", "development"):
        return [f"status {status!r} must be 'released' or 'development'"]
    has_unreleased, dated = changelog_versions(changelog)
    py = re.search(r'^version = "([^"]+)"', pyproject, re.M)
    py_version = py.group(1) if py else ""
    if not dated:
        return ["CHANGELOG.md has no dated version heading"]
    newest = dated[0]
    if status == "released":
        if newest != version:
            out.append(f"released {version!r}, but CHANGELOG.md's newest dated heading is [{newest}]; the version file must have exactly that text, "
                       f"because the Release notes link is releases/tag/v<that text>")
        if py_version and _key(py_version) != _key(version):
            out.append(f"released {version}, but pyproject.toml says {py_version}")
    else:
        if any(_key(d) == _key(version) for d in dated):
            out.append(f"{version} is marked development, but CHANGELOG.md already has a dated {version} heading")
        if _key(version) <= _key(newest):
            out.append(f"development {version} must be newer than the last release, {newest}")
        if not has_unreleased:
            out.append("a development version needs an [Unreleased] heading in CHANGELOG.md")
        if py_version and _key(py_version) != _key(newest):
            out.append(f"pyproject.toml says {py_version}; until {version} is released it should say the last release, {newest}")
    return out


def test_the_version_file_and_changelog_agree():
    found = problems(_info(), (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), (ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert not found, "\n".join(found)


CHANGELOG = "## [Unreleased]\n\n## [6.4] - 2027-01-01\n\n## [6.3] - 2026-11-19\n"


def test_a_release_whose_changelog_still_says_unreleased_fails():
    assert problems({"version": "6.4.1", "status": "released"}, CHANGELOG, 'version = "6.4.0"')


def test_a_release_with_its_heading_and_pyproject_passes():
    log = "## [Unreleased]\n\n## [6.4.1] - 2027-02-01\n\n## [6.4] - 2027-01-01\n"
    assert not problems({"version": "6.4.1", "status": "released"}, log, 'version = "6.4.1"')


def test_a_release_written_differently_from_the_changelog_heading_fails():
    """6.4.0 against [6.4] would link to v6.4.0, which is not a tag."""
    assert problems({"version": "6.4.0", "status": "released"}, "## [6.4] - 2027-01-01\n", 'version = "6.4.0"')


def test_a_release_written_exactly_as_the_heading_passes_and_pyproject_may_add_a_zero():
    assert not problems({"version": "6.4", "status": "released"}, "## [6.4] - 2027-01-01\n", 'version = "6.4.0"')


def test_a_release_with_an_old_pyproject_version_fails():
    log = "## [6.4.1] - 2027-02-01\n\n## [6.4] - 2027-01-01\n"
    assert problems({"version": "6.4.1", "status": "released"}, log, 'version = "6.4.0"')


def test_development_of_a_version_the_changelog_has_already_released_fails():
    assert problems({"version": "6.4", "status": "development"}, CHANGELOG, 'version = "6.4.0"')


def test_development_of_the_next_version_passes():
    assert not problems({"version": "6.4.1", "status": "development"}, CHANGELOG, 'version = "6.4.0"')


def test_a_development_version_without_unreleased_fails():
    assert problems({"version": "6.4.1", "status": "development"}, "## [6.4] - 2027-01-01\n", 'version = "6.4.0"')


def test_a_bad_status_or_version_fails():
    assert problems({"version": "6.4.1", "status": "final"}, CHANGELOG, "")
    assert problems({"version": "six", "status": "released"}, CHANGELOG, "")


@pytest.mark.parametrize("tree", TREES)
def test_the_version_file_is_in_both_trees_and_identical(tree):
    assert (_handler(tree) / "static" / "workspaces-version.json").read_bytes() == VERSION_FILE.read_bytes()


@pytest.mark.parametrize("tree", TREES)
@pytest.mark.parametrize("page", ["demo-portal.html", "demo-login.html"])
def test_the_page_has_the_line_and_a_link_that_is_never_dead(tree, page):
    html = (_handler(tree) / page).read_text(encoding="utf-8")
    assert 'id="ws-version"' in html
    link = re.search(r'<a id="ws-release-notes" href="([^"]+)"', html)
    assert link, f"{tree}/{page}: no Release notes link"
    assert link.group(1) == "https://github.com/odpi/egeria-workspaces/releases", "until the script runs, the link is the releases page"
    assert len(re.findall(r'src="/static/version-line\.js\?v=[^"]+"', html)) == 1


@pytest.mark.parametrize("tree", TREES)
def test_the_portal_footer_has_the_line_next_to_privacy_policy(tree):
    html = (_handler(tree) / "demo-portal.html").read_text(encoding="utf-8")
    footer = html[html.index('<footer class="ftr">'):html.index("</footer>")]
    assert footer.index('id="ws-version"') < footer.index('href="/privacy"')
    assert "Release notes" in footer


@pytest.mark.parametrize("tree", TREES)
def test_the_script_only_asks_this_server(tree):
    js = (_handler(tree) / "static" / "version-line.js").read_text(encoding="utf-8")
    assert re.findall(r"fetchFn\('([^']+)'", js) == ["/static/workspaces-version.json"]
    assert "XMLHttpRequest" not in js and "sendBeacon" not in js
    # The only other address is the GitHub releases page the link points at; nothing is requested from it.
    assert set(re.findall(r"https?://[^'\" )]+", js)) == {"https://github.com/odpi/egeria-workspaces/releases"}


def test_it_is_visible_without_signing_in_and_reaches_the_image():
    gate = (_handler("egeria-quickstart") / "demo_auth_gate.py").read_text(encoding="utf-8")
    assert '"/static/"' in gate, "/static/ must stay public, or the sign-in page can't read the version"
    for tree in TREES:
        ignore = _handler(tree) / "Dockerfile-portal-image.dockerignore"
        if ignore.exists():
            for line in ignore.read_text().splitlines():
                assert not re.search(r"static|\.json$|version", line) or line.startswith("#"), f"{tree}: the image would drop the version file: {line}"


@pytest.mark.parametrize("tree", TREES)
@pytest.mark.parametrize("page", ["demo-portal.html", "demo-login.html"])
def test_release_notes_never_breaks_in_the_middle(tree, page):
    html = (_handler(tree) / page).read_text(encoding="utf-8")
    assert re.search(r'<a id="ws-release-notes"[^>]*style="[^"]*white-space:\s*nowrap', html)


def test_the_line_fits_a_phone():
    css = (_handler("egeria-quickstart") / "demo-portal.html").read_text(encoding="utf-8")
    assert re.search(r"\.ftr-links \{[^}]*flex-wrap: wrap", css), "the footer links must wrap on a narrow screen"


def test_pure_logic_in_node():
    r = subprocess.run(["node", "--test", str(ROOT / "tests/js/version_line.test.js")], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-1000:]
