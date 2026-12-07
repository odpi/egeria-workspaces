"""F1 step 3: the profile suggester (recognizer/suggest.py) on tiny synthetic path lists. Names only: every tree here is a path list."""
import builtins
import os
from pathlib import Path

import pytest

from recognizer import suggest as sg

ROOT = Path(__file__).resolve().parent.parent
PROFILES = ROOT / "profiles"
FIXTURE = ROOT / "samples" / "cae_sweep_fixture.paths.tsv"


def write(tmp_path, paths, name="t.tsv"):
    p = tmp_path / name
    p.write_text("".join(f"{x}\t1\n" for x in sorted(paths)), encoding="utf-8")
    return p


def by_id(res):
    return {r["profile_id"]: r for r in res["suggestions"]}


CODE = ["pom.xml", "src/main/java/a/A.java", "src/main/java/a/B.java", "src/main/java/a/C.java", "README.md"]


def test_manifest_signal_counts_specific_names_more(tmp_path):
    r = by_id(sg.suggest(write(tmp_path, ["campaign=2026-11-a/_campaign_manifest.json", "package.json"]), PROFILES))
    assert r["cae-sweep"]["signals"]["manifest"] > r["code-repo"]["signals"]["manifest"]
    assert "_campaign_manifest.json" in r["cae-sweep"]["signals"]["manifests_found"]


def test_grammar_fit_full_for_a_conforming_tree(tmp_path):
    res = sg.suggest(FIXTURE, PROFILES)
    r = by_id(res)
    assert r["cae-sweep"]["signals"]["grammar"] > 0.8
    assert r["fea-sweep"]["signals"]["grammar"] == 0.0
    assert r["code-repo"]["signals"]["grammar"] is None          # no grammar: None, never 0
    assert res["top"][0] == "cae-sweep"


def test_composition_code_repo_with_nested_docs_site(tmp_path):
    res = sg.suggest(write(tmp_path, CODE + ["docs/mkdocs.yml", "docs/docs/index.md"]), PROFILES)
    assert res["composition"]["profile"] == "code-repo-conventions,docs-site"
    assert res["top"][0] == "code-repo-conventions,docs-site"


def test_docs_site_alone_at_root(tmp_path):
    res = sg.suggest(write(tmp_path, ["mkdocs.yml", "docs/index.md", "docs/guide.md"]), PROFILES)
    assert res["composition"] is None
    assert res["top"][0] == "docs-site"


def test_root_site_beside_code_is_composed(tmp_path):
    """V3: a site config at the root beside code composes (v0 required it below the root)."""
    res = sg.suggest(write(tmp_path, CODE + ["mkdocs.yml", "docs/index.md"]), PROFILES)
    assert res["composition"]["profile"] == "code-repo-conventions,docs-site"
    assert res["top"][0] == "code-repo-conventions,docs-site"


def test_building_block_is_not_ranked(tmp_path):
    """V1: workspace-runtime-data (extended by egeria-workspace, nothing of its own) is listed as a building block, not ranked."""
    res = sg.suggest(write(tmp_path, CODE), PROFILES)
    assert [b["profile_id"] for b in res["building_blocks"]] == ["workspace-runtime-data"]
    assert "workspace-runtime-data" not in by_id(res)
    assert "generic-relevance" in by_id(res) and "worktree-copies" in by_id(res)


def test_cue_alone_scores_at_most_epsilon(tmp_path):
    """V2: a workspace cue with no manifest or grammar evidence cannot lift a profile above EPSILON."""
    ws = ["deploy/a/docker-compose.yml", "deploy/b/docker-compose.yml", "notes/x.md", "templates/t.yaml"]
    r = by_id(sg.suggest(write(tmp_path, ws), PROFILES))
    assert r["egeria-workspace"]["signals"]["applies_to"] == 1.0
    assert r["egeria-workspace"]["score"] <= sg.EPSILON


def test_manifests_found_has_no_duplicates(tmp_path):
    """V4."""
    r = by_id(sg.suggest(write(tmp_path, CODE + ["sub/pom.xml"]), PROFILES))
    found = r["code-repo-conventions"]["signals"]["manifests_found"]
    assert found == sorted(set(found))


def test_generic_is_fallback_only(tmp_path):
    res = sg.suggest(write(tmp_path, CODE), PROFILES)
    assert res["top"][0] != "generic-relevance"
    r = by_id(res)
    assert r["generic-relevance"]["score"] == sg.EPSILON


def test_tie_breaks_by_profile_id(tmp_path):
    """bids-dataset, cae-sweep and fea-sweep score the same on a tree with one text file and none extends another: they keep id order."""
    res = sg.suggest(write(tmp_path, ["notes.txt"]), PROFILES)
    r = by_id(res)
    trio = ["bids-dataset", "cae-sweep", "fea-sweep"]
    assert len({r[p]["score"] for p in trio}) == 1
    order = [x["profile_id"] for x in res["suggestions"] if x["profile_id"] in trio]
    assert order == trio


def test_specific_ranks_above_its_parent(tmp_path):
    order = [r["profile_id"] for r in sg.suggest(write(tmp_path, CODE), PROFILES)["suggestions"]]
    assert order.index("code-repo-conventions") < order.index("code-repo")


def test_workspace_cue_needs_parts_not_packages(tmp_path):
    modules = [f"mod{i}/build.gradle" for i in range(4)] + ["build.gradle", "settings.gradle"] + [f"nb/n{i}.ipynb" for i in range(5)]
    r = by_id(sg.suggest(write(tmp_path, modules), PROFILES))
    assert r["workspace-repo"]["signals"]["applies_to"] == 0.0     # most first-level folders are packages (A1)
    ws = ["deploy/a/docker-compose.yml", "deploy/b/docker-compose.yml", "notes/x.md", "templates/t.yaml", "pyproject.toml"]
    r = by_id(sg.suggest(write(tmp_path, ws, "w.tsv"), PROFILES))
    assert r["workspace-repo"]["signals"]["applies_to"] == 1.0


def test_large_list_is_stride_sampled_deterministically(tmp_path, monkeypatch):
    monkeypatch.setattr(sg, "MAX_FULL", 10)
    paths = [f"d{i:03d}/f.txt" for i in range(200)]
    a = sg.suggest(write(tmp_path, paths), PROFILES)
    b = sg.suggest(write(tmp_path, paths, "u.tsv"), PROFILES)
    assert a["tree"]["sampled"] and a["tree"]["sampled"]["stride"] > 1
    assert sg.dumps(a) == sg.dumps(b)


def test_output_is_byte_identical(tmp_path):
    p = write(tmp_path, CODE + ["docs/mkdocs.yml"])
    assert sg.dumps(sg.suggest(p, PROFILES)) == sg.dumps(sg.suggest(p, PROFILES))


def test_names_only_opens_no_file_but_the_list_and_profiles(tmp_path, monkeypatch):
    lst = write(tmp_path, CODE + ["docs/mkdocs.yml"])
    allowed = {str(lst.resolve())}
    real_open, real_os_open = builtins.open, os.open

    def guard(path, *a, **k):
        rp = str(Path(path).resolve())
        if rp not in allowed and not rp.startswith(str(PROFILES.resolve())) and not rp.endswith(".py"):
            raise AssertionError(f"suggest opened {path}")
        return real_open(path, *a, **k)

    def guard_os(path, *a, **k):
        rp = str(Path(path).resolve())
        if rp not in allowed and not rp.startswith(str(PROFILES.resolve())) and not rp.endswith((".py", ".pyc")):
            raise AssertionError(f"suggest os.opened {path}")
        return real_os_open(path, *a, **k)

    monkeypatch.setattr(builtins, "open", guard)
    monkeypatch.setattr(os, "open", guard_os)
    res = sg.suggest(lst, PROFILES)
    assert res["top"]


def test_cli_writes_json(tmp_path):
    p = write(tmp_path, CODE)
    out = tmp_path / "s.json"
    assert sg.main([str(p), "--profiles-dir", str(PROFILES), "--json", str(out)]) == 0
    assert out.read_text(encoding="utf-8") == sg.dumps(sg.suggest(p, PROFILES))
