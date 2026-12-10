"""The Catalog's Back from View: the pure logic (tests/js/catalog_back.test.js) and its wiring in both trees."""
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CC = ROOT / "compose-configs"


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_catalog_back_node_tests_pass():
    r = subprocess.run(["node", "--test", str(ROOT / "tests/js/catalog_back.test.js")], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stdout[-3000:] + r.stderr[-1000:]


@pytest.mark.parametrize("tree", ["egeria-quickstart", "egeria-freshstart"])
def test_handle_navigate_records_the_origin_and_pushes_history_but_a_deep_link_does_not(tree):
    html = (CC / tree / "PyegeriaWebHandler" / "tech-catalog.html").read_text()
    assert "/static/catalog-back.js" in html
    nav = html[html.index("function handleNavigate(nav) {"):]
    nav = nav[:nav.index("// Resolve deep-link")]
    assert "CatalogBack.pushOrigin" in nav and "history.pushState({ egeriaCatalogDepth" in nav
    # the ?guid= deep link sets section and target itself: it must not push a history entry
    deep = html[html.index("// Resolve deep-link"):]
    deep = deep[:deep.index("if (!ready) return null;")]
    assert "pushState" not in deep and "CatalogBack" not in deep
    assert "window.addEventListener('popstate', onPop)" in html
    assert "function goBack()" in html and "backStack.length > 0" in html


def test_directory_layouts_view_publishes_its_selection_for_back():
    js = (CC / "egeria-quickstart" / "PyegeriaWebHandler" / "static" / "directory-layouts-ui.js").read_text()
    assert "window.__egeriaNavView = selected ? { guid: selected, label: openName } : {}" in js


@pytest.mark.parametrize("tree", ["egeria-quickstart", "egeria-freshstart"])
def test_choosing_a_section_drops_the_link_but_not_the_history_entries(tree):
    """Entries already pushed stay real places (Back restores them); dropping the stack left Back landing on nothing."""
    html = (CC / tree / "PyegeriaWebHandler" / "tech-catalog.html").read_text()
    fn = html[html.index("function chooseSection(id)"):]
    fn = fn[:fn.index("\n")]
    assert "setShowBack(false)" in fn and "setBackStack" not in fn and "pushState" not in fn
    assert "section && showBack && backStack.length > 0" in html


@pytest.mark.parametrize("tree", ["egeria-quickstart", "egeria-freshstart"])
def test_the_glossary_labels_back_with_the_term_or_folder_name(tree):
    html = (CC / tree / "PyegeriaWebHandler" / "tech-catalog.html").read_text()
    assert "usePublishSelectedGuid(selectedItem, selectedData && (selectedData.displayName" in html
    assert "usePublishSelectedGuid(selectedItem);" not in html
