"""Every link in the Portal's documentation leads somewhere: to a file in portal-docs (the viewer shows no other folder),
or to a full address. A link to a file elsewhere in this repository is its GitHub address, and that file is here."""
import re
from pathlib import Path
from urllib.parse import unquote

REPO = Path(__file__).resolve().parent.parent
DOCS = REPO / "portal-docs"
GITHUB = "https://github.com/odpi/egeria-workspaces/blob/main/"
_LINK = re.compile(r"\]\((?:<([^>]*)>|([^)\s]+(?: [^)\s\"]+)*))(?:\s+\"[^\"]*\")?\)")


def _links(page):
    text = re.sub(r"(?ms)^(```|~~~).*?^\1", "", page.read_text())
    text = re.sub(r"(`+)(?!`)(?:(?!\1).)*?\1(?!`)(?!\]\()", "", text)      # examples in backticks; `code` as a link's text stays
    for m in _LINK.finditer(text):
        yield (m[1] or m[2]).strip()


def _dead(page):
    for link in _links(page):
        path = unquote(link.partition("#")[0])
        if link.startswith(GITHUB):
            if not (REPO / unquote(link[len(GITHUB):].partition("#")[0])).exists():
                yield link
        elif path and not re.match(r"[a-z][a-z0-9+.-]*:|/", link):
            target = (page.parent / path).resolve()
            if not target.is_relative_to(DOCS) or not target.exists():
                yield link


def test_every_link_in_the_documentation_leads_somewhere():
    pages = list(DOCS.rglob("*.md"))
    assert len(pages) > 30
    assert sum(1 for p in pages for _ in _links(p)) > 100
    assert {str(p.relative_to(DOCS)): d for p in pages if (d := list(_dead(p)))} == {}


def test_a_dead_link_is_found(tmp_path):
    page = DOCS / "tools" / "imaginary.md"
    class Page:
        parent = page.parent
        def read_text(self):
            return "[a](../../README.md) [b](nowhere.md) [c](<no such.md>) `[d](x.md)` [`e`](y.md) [f](../index.html)"
    assert list(_dead(Page())) == ["../../README.md", "nowhere.md", "no such.md", "y.md"]
