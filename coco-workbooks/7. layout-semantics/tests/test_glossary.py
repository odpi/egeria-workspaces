# SPDX-License-Identifier: Apache-2.0
# Copyright Contributors to the Egeria project.
"""The layout-semantics glossary is a Dr.Egeria document that is consistent on its own: every qualified name is unique, every
folder a term names and every term a relationship names is created in the file, every term has a relationship, everything is DRAFT, and
the file holds no absolute or local path.  Offline: nothing is loaded into Egeria here."""
import re
from collections import Counter
from pathlib import Path

GLOSSARY = Path(__file__).resolve().parents[1] / "layout-semantics-glossary.md"
G = "Glossary::LayoutSemanticsGlossary"
EM_DASH = "—"


def text():
    return GLOSSARY.read_text(encoding="utf-8")


def blocks(kind):
    """The Dr.Egeria blocks of one kind, each as {field: value}."""
    out = []
    for chunk in re.split(r"^## ", text(), flags=re.M)[1:]:
        head, _, body = chunk.partition("\n")
        if head.strip() != kind:
            continue
        fields = {}
        for part in re.split(r"^### ", body, flags=re.M)[1:]:
            name, _, value = part.partition("\n")
            fields[name.strip()] = value.split("\n___")[0].strip()
        out.append(fields)
    return out


def test_counts_and_version():
    assert len(blocks("Create Glossary")) == 1
    assert len(blocks("Create Collection Folder")) == 9
    assert len(blocks("Create Glossary Term")) == 110
    assert len(blocks("Link Term-Term Relationship")) == 120
    assert "> **Version:** 1.1  \n" in text()


def test_qualified_names_are_unique():
    qns = [b["Qualified Name"] for kind in ("Create Glossary", "Create Collection Folder", "Create Glossary Term") for b in blocks(kind)]
    assert [q for q, n in Counter(qns).items() if n > 1] == []


def test_every_folder_and_term_is_created_in_this_file():
    folders = {b["Qualified Name"] for b in blocks("Create Collection Folder")}
    terms = {b["Qualified Name"] for b in blocks("Create Glossary Term")}
    for b in blocks("Create Collection Folder"):
        assert b["Parent ID"] == G and b["Parent Relationship Type Name"] == "CollectionMembership"
    for b in blocks("Create Glossary Term"):
        assert b["Glossary Name"] == G and b["Qualified Name"].startswith(G + "::")
        for f in b["Folders"].splitlines():
            assert f.removeprefix("- ") in folders, (b["Qualified Name"], f)
    for b in blocks("Link Term-Term Relationship"):
        assert b["Term 1"] in terms and b["Term 2"] in terms and b["Term 1"] != b["Term 2"], b
        assert b["Relationship Type"] in {"RelatedTerm", "ISARelationship", "Antonym"}


def test_terms_are_created_before_they_are_linked():
    """Dr.Egeria processes the file in order, so a relationship must come after both of its terms."""
    t = text()
    defined = {m.group(1): m.start() for m in re.finditer(r"^## Create Glossary Term\n(?:.*\n)*?### Qualified Name\n(.+)$", t, re.M)}
    for m in re.finditer(r"^## Link Term-Term Relationship\n(?:.*\n)*?### Term 1\n(.+)\n\n### Term 2\n(.+)$", t, re.M):
        for end in (m.group(1), m.group(2)):
            assert defined[end] < m.start(), end


def test_every_term_has_a_relationship():
    linked = {b[e] for b in blocks("Link Term-Term Relationship") for e in ("Term 1", "Term 2")}
    assert [b["Qualified Name"] for b in blocks("Create Glossary Term") if b["Qualified Name"] not in linked] == []


def test_everything_is_draft():
    for kind, field in (("Create Collection Folder", "Content Status"), ("Create Glossary Term", "Content Status"),
                        ("Link Term-Term Relationship", "Term Relationship Status")):  # fmt: skip
        assert {b[field] for b in blocks(kind)} == {"DRAFT"}, kind


def test_the_scenario_folders_match_their_parts():
    t = text()
    assert "## Part 11: Scenario " + EM_DASH + " Raw and Derived Data\n" in t
    assert "## Part 12: Scenario " + EM_DASH + " Copies and Versions\n" in t
    assert t.index("## Part 10: Term Relationships") < t.index("## Part 11:") < t.index("## Part 12:") < t.index("## What the glossary is for")
    names = {b["Display Name"] for b in blocks("Create Collection Folder")}
    assert {"Scenario: Raw and Derived Data", "Scenario: Copies and Versions"} <= names


def test_no_absolute_or_local_path():
    t = text()
    for pat in (r"/Users/", r"/home/", r"/private/", r"/tmp/", r"[A-Za-z]:\\\\", r"~/", r"\.re-gate", r"localGit"):
        assert not re.search(pat, t), pat
