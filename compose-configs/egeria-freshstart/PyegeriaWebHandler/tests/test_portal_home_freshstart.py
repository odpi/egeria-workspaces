"""PO-61: freshstart's Portal home page (demo-portal.html) was a copy of quickstart's. Its tiles opened
quickstart's ports (Jupyter :8888, Advisor :8880, container Obsidian :8860/:8861), it was titled
"Egeria Quickstart Demo Sandbox · Coco Pharmaceuticals", and it offered a My Egeria tile that 404s
(freshstart does not serve /my-egeria/). These checks read the page as shipped."""
import re
from pathlib import Path

PAGE = (Path(__file__).resolve().parent.parent / "demo-portal.html").read_text(encoding="utf-8")


def _tag_text(tag_id):
    m = re.search(r'id="%s"[^>]*>(.*?)</' % tag_id, PAGE, re.S)
    assert m, tag_id
    return m.group(1)


def test_no_quickstart_ports():
    for port in ("8888", "8880", "8860", "8861"):
        assert not re.search(r"[':]%s\b" % port, PAGE), f"quickstart port {port} still referenced"


def test_jupyter_uses_the_freshstart_port():
    assert PAGE.count(":7888/") == 2          # the Jupyter tile and the notebook deep-link


def test_advisor_falls_back_to_the_freshstart_default():
    assert ":7880/" in PAGE                   # matches EGERIA_ADVISOR_URL's default in demo_config.py


def test_title_and_hero_are_not_quickstart_or_coco():
    title = re.search(r"<title>(.*?)</title>", PAGE, re.S).group(1)
    for text in (title, _tag_text("hdr-title"), _tag_text("hero-title"), _tag_text("hero-sub")):
        assert "Quickstart" not in text and "Coco" not in text, text
    assert "'Egeria Quickstart'" not in PAGE  # the org-name fallback


def test_no_coco_intro_block():
    assert "Coco Pharmaceuticals intro" not in PAGE
    assert "practices/coco-pharmaceuticals\" target=\"_blank\" rel=\"noopener\">Coco Pharmaceuticals" not in PAGE


def test_no_my_egeria_tile():
    assert "/my-egeria/" not in PAGE


def test_no_page_links_to_my_egeria():
    folder = Path(__file__).resolve().parent.parent
    pages = sorted(folder.glob("*.html"))
    assert folder / "egeria-overview.html" in pages
    assert [p.name for p in pages if re.search(r"""["'(]/my-egeria""", p.read_text(encoding="utf-8"))] == []


def test_server_managed_sign_in_shows_the_user_and_log_out_not_personas():
    """Freshstart signs people in with their own Egeria accounts. The home page used to hide Log out and offer
    quickstart's personas whenever it wasn't in demo mode, which is always the case on freshstart."""
    boot = PAGE[PAGE.index("if (!me.demo_mode) {"):PAGE.index("if (!me.authenticated) { window.location.href")]
    assert "var serverManaged = !!me.server_managed_auth;" in boot
    assert "if (!serverManaged) document.getElementById('logout-btn').style.display = 'none';" in boot
    # the persona fetch comes after the server-managed return, so freshstart never offers personas
    assert boot.index("if (serverManaged) { showSignedInUser(me); return; }") < boot.index("fetch('/api/demo/personas')")
    fn = PAGE[PAGE.index("function showSignedInUser(me) {"):PAGE.index("// ── Persona UI")]
    for el in ("persona-btn", "persona-cta", "persona-bio"):
        assert f"getElementById('{el}').style.display = 'none'" in fn
    assert "me.display_name || me.id" in fn


def test_log_out_button_is_in_the_header():
    assert 'id="logout-btn" onclick="doLogout()"' in PAGE


ADMIN = (Path(__file__).resolve().parent.parent / "demo-admin.html").read_text(encoding="utf-8")


def test_the_admin_card_is_for_administrators_and_says_what_the_page_does():
    assert "!serverManaged || me.role === 'admin');" in PAGE
    card = PAGE[PAGE.index("name: 'Admin',"):]
    card = card[:card.index("},")]
    assert "hidden: !isAdmin" in card and "Obsidian" not in card
    assert "return !a.isDoc && !a.hidden;" in PAGE


def test_the_admin_page_tells_others_it_is_for_administrators():
    check = ADMIN[ADMIN.index("// Auth check on load"):ADMIN.index("function loadOrgName()")]
    assert check.index("d.role !== 'admin'") < check.index("The Admin page is for administrators.") < check.index("loadRolesAndGroups()")


def test_the_admin_pages_tab_has_the_sites_name():
    assert "document.title = document.getElementById('adminTitle').textContent = d.name + ' · Admin';" in ADMIN
    assert "Demo Sandbox" not in ADMIN


def test_the_documentation_card_does_not_name_coco():
    card = PAGE[PAGE.index("name: 'Egeria Workspaces Documentation',"):]
    assert "Coco" not in card[:card.index("},")]


def test_the_feedback_list_offers_no_quickstart_environments():
    assert "quickstart-" not in ADMIN and "fbFilterEnv" not in ADMIN
