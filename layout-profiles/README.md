# layout-profiles: layout profile model v0 and the repo recognizer (Phase 1, milestone M0)

Today the Resource Explorer treats every folder as an asset (2.6 million "assets" in egeria-v6). This folder holds, standalone and with no
RE, no Egeria and no platform involved:

1. a small versioned **profile document** (YAML, not an Egeria type) that says which paths are components, source, tests, docs, config, and
   which are generated, vendored, runtime output, copies, backups or VCS internals; every rule carries its basis, confidence and evidence;
2. a **recognizer** that applies a profile to a list of repo-relative paths (names and sizes only, never contents) and writes components,
   findings with stable ids, class counts with hidden-but-counted figures, and a short report.

Status: M0 (schema, loader, `generic-relevance`, the recognizer, synthetic tests, the egeria-v6 numbers check) plus M1 (findings per
(rule, directory), `components-all.txt`, the `worktree-copies`, `egeria-workspace` and `code-repo` profiles, the manifest-probe regression).
Everything here is `proposed`: only a person confirms a profile.

## Use

```
cd layout-profiles                     # PyYAML and the standard library only
python -m recognizer.recognize PATHLIST --out OUTDIR [--profile generic-relevance] [--profiles-dir profiles]
python recognizer/gitlist.py REPO COMMIT OUT.tsv      # the files of ONE commit (git ls-tree -r -l: names and sizes, no contents)
python recognizer/listpaths.py ROOT OUT.tsv           # a walk that does not follow symlinks (for a tree that is not git)
python -m pytest tests                                 # set LAYOUT_EGERIA_V6_PATHS=<egeria-v6 path list> and LAYOUT_TUNE_PATHS_DIR=<dir with
                                                       # trellis/datahub/superset .paths.tsv> to run the data-dependent tests (else they skip)
                                                       # and LAYOUT_CAE_TESTBED_DIR=<lists from samples/cae_testbed_lists.py> for the cae-sweep oracle
```
PATHLIST is one path per line, optionally `path<TAB>size`. It must be sorted to be streamed (otherwise it is sorted in memory); a duplicate,
absolute or `..` path is an error. `components.txt` is one directory per line, the input format of the Phase 0 scorer (kept outside this repository); answer keys are never copied or edited.

Outputs in OUTDIR, byte-identical for the same input and profile (checked on the 2.6M-path list too): `components.txt` (top-level components),
`components-all.txt` (top-level plus the parts of components), `findings.jsonl`, `classes.json`, `report.md`; with `--per-file` also
`findings-files.jsonl` (one finding per file, large, for debugging).

## The profile document

See `profiles/generic-relevance.yaml` and `recognizer/layout_profile.py`. In short: `profile_id`, `version` (semver; a rule change bumps it),
`status` (proposed | confirmed | retired), `applies_to`, optional `extends: [a, b]` (the child's rules first, then a's, then b's), `roles`,
`relevance` (role -> primary | supporting | hidden), ordered `rules`, and the conformance lists `path_grammar`, `name_grammar`, `required` and
`allowed_only` (schema-only until Phase 2; see B1 below).

A rule: `id`, `match`, `assign {role, kind?, relevance?}`, `grain`, `basis`, `confidence`, `evidence`. The loader rejects: an unknown key at any
level, an unknown role or relevance, a role with no relevance, a duplicate rule id, a rule without evidence, a subtree rule that cannot say
where the subtree starts, a bad regex, and an `extends` cycle.

**Matching.** Rules are tried in order and the FIRST match wins. `path_segment` matches a *directory* segment anywhere in the path (never the
file name). `name`, `extension` (a suffix, so `.sql.gz` works) and `name_regex` (a search) test the file name. `path_glob` tests the whole path
(`*` within a segment, `**` across segments). `has_file` / `parent_has_file` test a directory (does it, or its parent, hold a file of that
name); they cannot be combined with `extension` or `path_glob` in v0. Several keys in one rule must all match.

**Grain.** `subtree`: everything below the matched directory gets the role, and ONE finding is written for the subtree root (the shallowest
matching directory). `dir`: only the matched node, a file for a file-name rule and a directory for a directory rule. `component`: the directory
is a component (it must come from `has_file` / `parent_has_file`); the files inside are not re-labelled, they go on through the other rules.
A component nested inside another component is a **part** of it: its finding carries `part_of`, and only top-level components are listed in
`components.txt`. A more specific earlier rule can say otherwise (see `test_a_more_specific_rule_can_make_a_nested_manifest_an_example`).

**Findings.** One finding per (rule, directory) that a rule claimed: the subtree root for a subtree rule, the directory holding the file for a
file-name rule, the directory itself for a component. `finding_id = sha256(profile_id + "@" + version-major + "|" + rule_id + "|" + path)[:16]`
where path is that directory: no time, run id, tree sha or count, so the same node keeps its id across surveys, and a minor or patch bump of
the profile keeps ids (a major bump changes them). Fields: finding_id, path, role, kind, relevance, rule_id, basis, confidence, evidence,
grain, profile_id, profile_version, files and bytes (what the rule claimed there; absent on a pure component claim) and `part_of` for a part.
Sorted by path then rule id.

**Hidden subtrees win.** A directory inside a subtree that a hidden-relevance path rule claims (node_modules, build, a worktree copy, ...)
can never be a component: a `pyproject.toml` inside `node_modules` is vendored, not a component.

## The numbers check (egeria-v6, listing only)

`recognizer/listpaths.py` walked an egeria-v6 working tree without following symlinks, reading names and sizes only (75 s), and the
recognizer classified that list in about 10 s with the `egeria-workspace` profile (generic-relevance, then worktree-copies last). Against the Phase 0 census of the same tree (kept outside this repository), counts are EXACTLY equal:

| class | rules | recognizer | census |
|---|---|---:|---:|
| all files | | 2,612,019 | 2,612,019 |
| vendored / build output | R-vend-installed + R-gen-build-output + R-gen-tool-cache | 1,113,920 | 1,113,920 |
| runtime events (.openlineageevent) | R-run-openlineage-event | 634,944 | 634,944 |
| logs | R-run-log | 623,778 | 623,778 |
| .git internals | R-vcs-git | 37,636 | 37,636 |
| backups | R-backup-dir + R-backup-file | 16 | 16 |
| heap dumps (.hprof) | R-run-heap-dump | 3 | 3 |
| worktree copies of residual files | R-copy-worktree-name (profile `egeria-workspace`) | 52,946 | 52,946 |
| residual (unclassified) | | 148,776 | 148,776 |

`tests/test_numbers_egeria_v6.py` asserts this (expected values in `tests/census_egeria_v6.json`) and that every file is in exactly one class.
Three things to know: (a) the census splits "vendored or build" as one class; here it is three rules and two roles (`vendored`: installed
packages; `generated`: build output and tool caches), so the test sums them. (b) The census decides `.git` versus a vendored directory by
position (the first segment wins), this profile by rule order; no path in egeria-v6 has both, so the counts cannot differ here, but they
could on another tree. (c) Since M1 the worktree-copy name rule lives in `worktree-copies` and is composed last by `egeria-workspace`;
`generic-relevance` 0.2.0 no longer has it, so on a plain code repository it does not apply.

## Tune-set class shares (committed trees, `generic-relevance` only)

File lists are `git ls-tree -r -l` of the keyed commit (never a working tree); symlinks and submodules skipped. superset's 5,511 equals the
Phase 0 `git archive d2cce51dd` count.

| repo @ commit | files | bytes | primary | supporting | hidden | unclassified |
|---|---:|---:|---:|---:|---:|---:|
| trellis @ 142bd786 | 4,470 | 105,293,226 | 0 | 0 | 0 | 4,470 (100%) |
| datahub @ bc0c3ef7ef2 | 7,273 | 84,342,076 | 0 | 0 | 0 | 7,273 (100%) |
| superset @ d2cce51dd | 5,511 | 230,285,594 | 0 | 0 | 0 | 5,511 (100%) |

That is the expected reading, not a failure: a committed tree holds no installed packages, build output, logs or VCS internals, so the
generic profile has nothing to hide, and it names no component (that is `code-repo`, M1). Its value shows on trees that were built and run
(egeria-v6: 94.3% hidden).

## M1: the code-repo profile and the manifest-probe regression

`profiles/code-repo.yaml` (extends `generic-relevance`): one component rule per manifest, first match per directory in this order:
pyproject.toml, setup.py, package.json, pom.xml, build.gradle, Cargo.toml, go.mod, Chart.yaml, Dockerfile, then metadata.yaml last (weaker:
a directory that carries only metadata.yaml). All are `basis: manifest`; every claim carries its evidence. A manifest nested inside a component
is a **part** of it (`part_of`), listed in `components-all.txt` only; the repository root is not a parent (see below).

Regression against the Phase 0 manifest probe: apply `code-repo`, take `components-all.txt`, drop the repository root and the directories
claimed only by metadata.yaml (the probe did not count that file), and score with the Phase 0 scorer (tune-set keys, provisional):

| repo @ commit | candidates | TP | Phase 0 baseline | note |
|---|---:|---:|---|---|
| trellis @ 142bd786 | 25 | 14 | 25 / 14 | reproduced |
| datahub @ bc0c3ef7ef2 | 82 | 65 | 82 / 65 | reproduced |
| superset @ d2cce51dd (5,511 files) | 37 | 30 | 37 / 30 (corrected; the earlier 33 / 27 was the pre-fix probe) | see below |

The superset figure of the first re-measure (34 manifest dirs, 33 candidates, TP 27) is what the Phase 0 probe produced BEFORE its own documented
bug fix (a manifest one directory down was collapsed to the root). Reproducing that bug on the same list gives exactly 34 dirs / 33 / 27
(and datahub 63 dirs, as the correction note says); the corrected probe, and this recognizer, give 38 dirs / 37 / 30, the corrected superset
figure of Phase 0. The in-repo test pins the candidate counts (25, 82, 37) when `LAYOUT_TUNE_PATHS_DIR` is set; scoring needs the keys, which are
not in this repository. No improvement is claimed: M1 reproduces the probe, M2 is where it has to be beaten.

**Root manifest.** A manifest at the repository root makes the root a component flagged `root: true` with `kind: root-project` (the manifest's
own kind is kept as `manifest_kind`); it does NOT make the other manifest directories its parts. Nested manifest directories are top-level
components, and a **part** exists only below a non-root component (for example an `examples/` manifest inside a package). So `components.txt`
(top-level components, including `.` for the root) stands on its own, and `components-all.txt` keeps every manifest directory. The Phase 0
scorer ignores `.`, so scoring is unaffected. Gate 1 reports both lists.

## M2: components by convention (`profiles/code-repo-conventions.yaml`, extends `code-repo`)

A manifest cannot find the documentation, configuration, scripts, deployment files, tests or requirements of a repository, nor a Python backend or
a frontend `src` that has no manifest of its own. M2 adds, each with its own evidence string, basis and confidence: top-level `docs`/`doc`/
`documentation`, `config`/`configs`/`conf`, `scripts`, `docker`/`deploy`/`deployment`/`k8s`, `tests`/`test`, `requirements` (kind documentation,
configuration, scripts, deployment, test-suite, dependency-pins); a top-level directory with an `__init__.py` (an importable Python package where
the manifest sits at the root); the `src` directly under a top-level folder that holds a `package.json` (judgement, low); and manifests under
`examples/` become role `example` (kind sample-project) and are not candidates. The rules come first, so a conventional name wins over a manifest
in the same directory. To express them the engine now lets a component rule test the directory itself with `path_glob`, `path_segment`, `name`
or `name_regex` (no file needed). Parts: only a component that a *manifest* declares can have parts; a convention folder such as `docker/` groups
its images, so they stay top-level components.

Scores against the DRAFT keys (provisional until the key review; tune set only). "All" = components-all.txt, "top" = components.txt; candidates
exclude the root and metadata.yaml-only directories; recall = TP / key size; precision is true precision TP / candidates (labelled false
positives are those the key excludes explicitly):

| repo | list | candidates | TP | labelled FP | unlabelled | recall | true precision | M1 manifest probe (recall / true precision) |
|---|---|---:|---:|---:|---:|---:|---:|---|
| trellis | all | 19 | 18 | 1 | 0 | 1.00 | 0.95 | 0.78 / 0.56 |
| trellis | top | 18 | 18 | 0 | 0 | 1.00 | 1.00 | |
| superset | all | 46 | 36 | 6 | 4 | 1.00 | 0.78 | 0.83 / 0.81 |
| superset | top | 39 | 35 | 2 | 2 | 0.97 | 0.90 | |
| datahub | all | 84 | 66 | 11 | 7 | 1.00 | 0.79 | 0.98 / 0.79 |
| datahub | top | 75 | 63 | 9 | 3 | 0.95 | 0.84 | |

(M1 probe figures are from the regression above; trellis' ten example manifests are the main precision gain: 25 candidates to 19.)

**Held out on keys and on tuning, not blind on facts.** The held-out repositories (airbyte, egeria-docs) were not tuned on and their answer keys were not opened, but the brief and the Phase 0 notes carry facts about them (egeria-docs' site and docs layout; airbyte's connectors that carry a `metadata.yaml`), and some rules exist because of such facts: the `metadata.yaml` rule in `code-repo` is there because the brief's manifest list named it for airbyte. Results on those repositories are therefore *key-blind, not fact-blind*: that weakens the claim and does not invalidate the test. Every held-out result must say so.

**Recall 1.00 on the tune set is a fit, not a result.** The rules were written while looking at these three trees and scored against labels
made for them, so the numbers above say the rules can describe these repositories, not that they will on another. The only real test is the
held-out repositories at M4, run once by the reviewer; they were not touched. Precision on superset (0.78) is slightly BELOW the manifest probe's
(0.81): four unlabelled `src` directories of manifest components.

**Structural rule (not a name list).** `structural_rules: S-workspace-siblings` (judgement, low; evidence "workspace-style layout: many sibling
manifests under one parent"): five or more nested manifest directories of the SAME kind that are direct siblings under one parent directory,
inside a manifest component, are top-level components instead of parts (an npm or cargo workspace, a multi-module build: the parent only
aggregates them). Four siblings stay parts; kinds are counted separately; siblings under different parents are not pooled; no folder name is
involved. Such a finding carries `structure_rule_id`, `structure_basis`, `structure_confidence` and `structure_evidence`. On superset it lifts
the top-level list from recall 0.25 to 0.97 (the `superset-frontend` plugins and packages); it changes nothing on trellis or datahub.

**Overfit controls.** Every M2 rule has a `tuned_on` note naming the tune-set repositories that motivated it, so a reviewer can ablate it; a
rule motivated by one repository is suspect: R-conv-config (trellis), R-conv-tests, R-conv-requirements, R-conv-root-import-package,
R-conv-node-src and S-workspace-siblings (superset). Two or more: R-ex-example-manifest and R-conv-docs (trellis, datahub), R-conv-scripts
and R-conv-deployment (trellis, superset). No rule was added for the 11 labelled false positives of datahub (examples, fixtures and docker
sub-images): the same pattern did not appear in two of the three repositories. **M2 is frozen at `code-repo-conventions` 0.1.0**; the figures
above are its final provisional scores.

## M3: documentation sites (`profiles/docs-site.yaml`, names only)

`docs-site` 0.1.0 (extends `generic-relevance`): a directory holding `mkdocs.yml` or `mkdocs.yaml` is a docs-site component (manifest, high);
beside it the default content folder `docs` (role docs, subtree) and the default build output `site` (generated, hidden, counted) are claimed.
A top-level docs folder with **no** `mkdocs.yml` is the repository's documentation (kind `documentation`), never a site; a `docs/archive`
folder under it is archive (hidden; the only name, because it is the only one that occurs in a tuning tree). The mkdocs rule comes first, so a directory is claimed once; composed with
`code-repo-conventions` in either order, the first-listed profile wins (tested both ways) and the loader now accepts a shared base reached twice
(a diamond) while a real id clash between two profiles is still an error. No rule finds *sections*: in the tuning sample they are files
(`tutorials.md` ...), and the key says a section is not a component. The navigation, a non-default `docs_dir` or `site_dir`: not recognized,
because that needs the contents of `mkdocs.yml`, which is not read.

**Candidate copies (a report, not a rule).** `--copies-of KIND` writes `candidate-copies.json`: components of that kind whose sorted sets of
relative file names are identical (the files compared are those the profile does not hide, so a built `site/` or a `venv` does not make two copies
differ). Nothing is hidden or merged because of it; it is evidence for a later duplicate-tree test.

Scores against the two tuning keys (provisional; a names-only fit on two tiny trees, not a result; the keys were written before this profile):

| tree | candidates | TP | labelled FP | unlabelled | recall | precision | hidden and counted |
|---|---:|---:|---:|---:|---:|---:|---|
| mkdocs tutorial sample (17,522 files) | 5 | 5 | 0 | 0 | 1.00 | 1.00 | `site/` 2 x 45 files, `venv` 17,345 files |
| trellis docs folder (scored on the whole trellis list) | 1 | 1 | 0 | 0 | 1.00 | 1.00 | `docs/archive` 2 files |

On the sample the copies report finds one group: `source_code_step_4`, `source_code_step_5` and `source_code_step_6` have identical sets of 9 file
names; `source_code_final` and `src` differ. `tuned_on` is `mkdocs-sample` for the three mkdocs rules and `trellis` for the archive and the
plain-docs-folder rules (one-tree rules: suspect).

## M5: a file-role layer, and four more hidden rules (Phase 1b)

**The file-role layer** (`code-repo-conventions` 0.2.0, top-level key `file_roles`). Path rules, no file content. A file that no rule above claimed
(nothing hidden, no component) gets exactly one role, FIRST match wins, in the brief's order: `ci`, `test`, `docs`, `config`, `build`, `source`,
then the catch-all `other`. It cannot change a component (components come from directory rules only; `components.txt` and `components-all.txt`
are byte-identical to M2 on all three tune repositories) and it cannot un-hide a file (it is consulted last). `other` is a classified result,
reported beside the unclassified target (`shares.other_files`); the target is "unclassified at most 5%", and `other` above 20% is flagged.
New schema pieces: the `file_roles` list (same keys as a rule; grain `dir`; file tests only), the match key `component_scope` (`within` = under
some component, `root` = directly in a component's directory), and the roles `build`, `data-fixture`, `other`.

Order, as in the brief: a manifest such as `pyproject.toml` or `Chart.yaml` is `config` (it matches `*.toml` / `*.yaml` first); `build` keeps the manifests
no config pattern claims, `Makefile`, `Dockerfile*`, `*.gradle*`. `data-fixture`, `example` and `generated`/`vendored` have no pattern in this layer.

| repository (committed tree) | files | unclassified | other | docs | source | test | config | build | ci |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| trellis | 4,470 | 0.0% | 5.2% | 35.3% | 28.5% | 27.2% | 3.5% | 0.1% | 0.1% |
| datahub | 7,273 | 0.0% | 16.2% | 4.9% | 48.8% | 25.3% | 2.9% | 1.5% | 0.4% |
| superset | 5,511 | 0.0% | 15.8% | 6.4% | 54.1% | 19.3% | 2.6% | 0.9% | 0.9% |

`other` is under 20% everywhere. `tuned_on` is honest: the patterns that come straight from the brief say so and are not fitted to a repository.
Only `F-docs-markup-anywhere` (a `.md`, `.mdx` or `.rst` file anywhere, the generalisation of the brief's top-level `*.md`) was added after a look at
the tune set: trellis `other` was 39.6% before it, almost all nested Markdown files; its `tuned_on` is trellis, datahub and superset (the three have
Markdown outside the top level). The component scores are unchanged (trellis 19/18, superset 46/36, datahub 84/66; recall 1.00 on each list).

**Four hidden rules** (`generic-relevance` 0.3.0), added AFTER every older rule and ordered specific-first among themselves, so no older rule's
count moves. Each carries `tuned_on: ["egeria-v6 stratified sample (6994dff1)"]`. They are written from that sample, which is now spent.

| rule | what | files on the egeria-v6 list |
|---|---|---:|
| `R-wt-claude-worktree` | a folder under `.claude/worktrees/` is a working copy, whatever it is named (worktree-copy, hidden) | 57,668 |
| `R-tool-idea` | `.idea` is IDE tooling (hidden) | 1,612 |
| `R-run-volume-logs` | a `logs` folder under `runtime-volumes` is runtime output, with or without a `.log` suffix | 1,725 |
| `R-vend-nested-repo` | a repository inside another repository is vendored (hidden) | 60,798 |

Globs match whole path segments. Unanchored (`**/`) forms are needed because both `.claude/worktrees` and `runtime-volumes` sit one level down in
the workspace (`<repo>/.claude/worktrees/*`, `<repo>/runtime-volumes/...`).

**The nested-repository reading** (settled in review). A directory is hidden when it holds a `.git` (a folder or a worktree file) AND some ancestor
directory, the scanned root included, also holds a `.git`. For a lone repository scanned from its root this is "any `.git` below the root". For a workspace of
repositories the repositories directly under the workspace root are not nested: read literally ("any directory below the root that holds a `.git`"), the
rule would hide the 27 real repositories of the workspace, 148,753 of the 148,776 previously unclassified files. A nested repository wins over a manifest
inside it ("vendored wins"), also for the manifest of the repository itself. Overlap: all 57,668 worktree-rule files also match the nested rule; the
specific rule is ordered first, so the nested rule keeps the other 60,798.

Totals on the M0 egeria-v6 list (`egeria-workspace` 0.2.0): 2,612,019 files, unchanged; hidden 2,463,243 -> 2,585,046 (+121,803, exactly the four
rules' files); unclassified 148,776 -> 26,973; files the old rules hid that are now not hidden: 0. The old rules' counts match the Phase 0 census as before.

## M6: manifest reading (`recognizer/manifests.py`; `code-repo` 0.2.0, `code-repo-conventions` 0.3.0)

Until M5 the recognizer read names and sizes only. M6 lets it read a SHORT, CLOSED list of manifests, when it is given a blob source
(`--blobs-git REPO REV` reads the blobs of one commit from the git object database; `--blobs-dir DIR` reads a non-git tree without following symlinks).
Without a source the run is exactly the names-and-sizes run of M5 (`classes.json` says `manifest_reading.enabled: false`).

**What may be read, and what is extracted** (nothing else is copied into a finding): `package.json` (`name`, `workspaces`, and since Phase 1i the top-level `private` as a boolean only: exactly `true`, anything else false), `pnpm-workspace.yaml` (`packages`),
`lerna.json` (`packages`), `Cargo.toml` (`[package].name`, `[workspace].members/exclude`), `pyproject.toml` (`[project].name`, `[tool.poetry].name`,
`[tool.uv.workspace].members/exclude`), `go.work` (`use`), `pom.xml` (`artifactId`, `packaging`, `modules`), `settings.gradle(.kts)` (the string literals of `include`
calls, by regex, never evaluated). **Never opened:** lock files, `.env` files, data files, notebooks, `setup.py`, `build.gradle`, `Dockerfile`, `metadata.yaml`,
CODEOWNERS, and anything inside a hidden subtree (hidden wins before any read; the paths actually opened are written to `manifest-reads.txt`).
`go.mod`, `Chart.yaml`, `catalog-info.yaml` and `mkdocs.yml` are also on the Phase 2 list; M6 does not need them and does not read them (mkdocs is M7).

**Caps** (a profile may tighten, never raise): 256 KiB per file, 5,000 manifests and 64 MiB per survey, shallowest manifests first. A manifest over the file cap
or past a survey cap is not read: its finding stays presence-only and carries `skipped: size` or `skipped: cap`; a cap reached is named in `report.md` and in
`classes.json`. **Safe parsing:** `json.loads` (depth <= 50), `tomllib`, a YAML SafeLoader subclass that turns every unknown tag (`!ENV`, `!!python/name:`) into
null and refuses aliases, XML refused when it has a DOCTYPE or ENTITY, 1 s per file. A parse error never aborts a survey: the finding keeps its presence-only claim,
with `parse_error` and one step lower confidence. Member paths are resolved against the path list only: absolute, `..` or no match = `unresolved` (listed on the
declaring directory's finding, never created or fetched).

**What it changes.** A directory a manifest declares as a workspace or module member is a component of its own (top-level, not a part of the aggregator), claimed by
the member rule `M-workspace-member` (basis `manifest-content`) where no manifest rule claimed it, and carrying `member_of`, `evidence_file`, `evidence_field`
and `evidence_blob`. A non-root directory that only AGGREGATES (a `package.json` / `pnpm-workspace.yaml` / `lerna.json` with workspaces, a pom with `pom` packaging,
a virtual Cargo or uv workspace) is no longer a component: it gets `M-aggregator` (role `other`) and keeps `manifest_kind`. The repository root stays a component
(`root-project`). The `S-workspace-siblings` name-and-shape rule stays as the fallback where nothing declares the members.

**Fix from the M5 review.** In the file-role layer the exact manifest names (`pyproject.toml`, `Cargo.toml`, `Chart.yaml`, `setup.cfg`, `package.json`, ...) now come
BEFORE the config extensions, so a manifest is `build`, not `config`. Tune-set shares after the fix: trellis config 3.0% / build 0.7%, datahub 2.8% / 1.6%, superset
2.5% / 1.0%; `other` unchanged (5.2%, 16.2%, 15.9%).

**Regression (provisional against the draft keys; ALL = components-all.txt, TOP = components.txt; candidates / TP / labelled-FP / unlabelled):**

| repo | list | before (names only) | with manifest reading | change |
|---|---|---|---|---|
| trellis | ALL | 19 / 18 / 1 / 0, recall 1.00, precision 0.95 | same | none (26 manifests read, 24 members, no aggregator) |
| trellis | TOP | 18 / 18 / 0 / 0, 1.00, 1.00 | same | none |
| superset | ALL | 46 / 36 / 6 / 4, 1.00, 0.86 | 45 / 36 / 6 / 3, 1.00, 0.86 | the aggregator `superset-frontend` (a lerna workspace of 56 packages) is no longer a candidate; it was an unlabelled one |
| superset | TOP | 39 / 35 / 2 / 2, 0.97, 0.95 | 42 / 36 / 5 / 1, 1.00, 0.88 | `superset-frontend/src` is found (was the one miss); three workspace members become top-level: `superset-frontend/cypress-base` and the two `tools/eslint-plugin-*` packages, which the draft key labels non-components (`cypress-base` is a labelled test fixture), so labelled precision falls |
| datahub | ALL | 84 / 66 / 11 / 7, 1.00, 0.86 | same | none |
| datahub | TOP | 75 / 63 / 9 / 3, 0.95, 0.88 | 80 / 66 / 11 / 3, 1.00, 0.86 | the three misses (`metadata-io/metadata-io-api`, `openapi-entity-servlet/generators`, `openapi-servlet/models`) are found, because Gradle members are no longer parts of their parent; two more members are labelled test fixtures in the draft key (`entity-registry/custom-test-model`, `metadata-service/plugin/src/test/sample-test-plugins`), so labelled precision falls |

So recall never drops and on the TOP lists it rises to 1.00; labelled precision on the superset and datahub TOP lists falls by the declared members the draft key
calls test fixtures. That is the rule doing what it says (a declared member is a component), against a key that applies a further judgement (a test fixture is
not one); it is reported, not tuned away, and the key labels are for review. The M1 manifest-probe baselines reproduce unchanged (trellis 25/14, superset 37/30,
datahub 82/65, names only). Two runs of each repository are byte-identical.

## M7: documentation sections from the nav (`docs-site` 0.2.0; the `mkdocs` reader)

Given a blob source, `docs-site` reads `mkdocs.yml` / `mkdocs.yaml` (fields: `nav` titles and paths, `docs_dir`, `site_dir`; nothing else) and turns each
TOP-LEVEL nav entry into a `doc-section` component (`M-docs-section`, basis `manifest-content`), a PART of its site (it is in `components-all.txt`, not in
`components.txt`). The site itself stays a `docs-site` component.

**Section identity.** Collect the entry's page paths in nav order, recursing into sub-groups. Skip URLs and anchors (an entry that starts with `#`; a
`page.md#frag` names `page.md`) and entries outside `docs_dir` (absolute or with `..`); keep only paths that resolve to a FILE of the path list. If every kept page
sits under ONE top-level folder of `docs_dir` (at any depth below it; a page directly in `docs_dir` does not) the identity is that folder; otherwise it is the first
kept page's file path (so a section can be a FILE path). A single-page section in a folder is that folder; one directly in `docs_dir` is that page. No kept page:
not a component, listed as `unresolved_nav` on the site. Two entries with the same identity make one component. The bare `index.md` entry is the site's landing page
(`landing_page` on the site), not a section.

**docs_dir and site_dir.** Where `mkdocs.yml` names another `docs_dir` the folder is claimed as the default `docs` is; another `site_dir` is hidden (generated) as the default
`site` is. An absolute or `..` docs_dir gives no sections (`unresolved_docs_dir`).

**No nav.** A site whose `mkdocs.yml` has no nav gets, as a fallback, one `doc-section` of LOW confidence (`M-docs-section-folder`, basis `convention`) per top-level folder of
`docs_dir` that holds Markdown or reStructuredText pages, except `assets`, `js`, `css`, `img`, `images`, `overrides`, `snippets`, `includes` and names starting with `.` or `_`.
A site built by another generator is recognized by its config FILE NAME only: a directory that holds `docusaurus.config.{js,ts,mjs,cjs}` (never read; the sidebars are JavaScript
and are not read either) is a `docs-site` component (`R-docs-site-docusaurus`, `basis: convention`), its content folder is the generator default `docs/` beside the config, and
the same low-confidence fallback applies there (it needs no blob source). A plain documentation folder with NO site generator (no `mkdocs.yml`, no generator config) is NOT a
site and gets no sections: it stays one `documentation` component (version 0.2.1 of the profile adds the Docusaurus rule). A malformed, oversize or past-cap `mkdocs.yml` leaves the presence-only site (`parse_error` or `skipped`, lower confidence).
Translations (language folders beside the main site) are not recognized in this milestone.

**Scores against the tuning keys** (provisional; the mkdocs sample is a tutorial tree, not a held-out one):

| key | list | candidates / TP / labelled-FP / unlabelled | recall | precision |
|---|---|---|---|---|
| mkdocs sample v1 (21 components: 5 sites + 16 sections) | components-all.txt | 21 / 21 / 0 / 0 | 1.00 | 1.00 |
| mkdocs sample v1 | components.txt (top level only) | 5 / 5 / 0 / 0 | 0.24 | 1.00 |
| trellis docs | components-all.txt, names only or with reading | 1 / 1 / 0 / 0 | 1.00 | 1.00 |

The top-level list scores 0.24 BY DESIGN: sections are parts of their sites, and the 16 sections are in the all-components list. In the sample the four sites with a
nav each yield four one-page sections (the page file is the identity), the four landing pages are not sections, and `source_code_final`'s nav names `platform.md`, which
is not in its docs folder: unresolved, so no section. `trellis-docs` is unchanged: no `mkdocs.yml`, so no reading and no sections. The code-repo outputs of M6 are
byte-identical. The `.idea`, `venv` and `site` folders stay hidden and counted. The recall of 1.00 on the sample is a fit, not a result: the key was written from the same
nav the rule reads.

## M5b: tighter hiding, four more rules (`generic-relevance` 0.4.0, `worktree-copies` 0.2.0)

Dan's review rulings of 2026-11-26 (`tuned_on: "Dan's review 2026-11-26"`) and three rules from the egeria-v6 re-check sample (`tuned_on: "egeria-v6 re-check sample (be675143)"`).
M5's "nothing hidden becomes unhidden" check does NOT apply here: this milestone un-hides on purpose, and reports what it un-hides.

**Tightened**
1. `R-run-log`, `R-backup-file`: hide only the matching FILES; a folder is never hidden because of one stray `.log` or `.bak`. The rules were file-level already, so no count moves. Where a
   majority of a folder's files match, the other files are already hidden by other rules (checked on the M0 list: 0 further files), so no folder-promotion rule was added.
2. `R-gen-build-output` (`build`, `target`, `dist`, `.next`): hidden only with corroboration, as three directory rules in order: a build manifest beside the folder (`R-gen-build-output`);
   else no source-like file anywhere below it (`R-gen-build-output-no-source`); else the folder is SHOWN as `generated`, low confidence (`R-gen-build-output-unconfirmed`, relevance supporting).
   A manifest corroborates whatever is inside; "source-like" is the file-role layer's list of programming-language extensions. New directory tests: `no_source_files`.
3. `R-copy-worktree-name` (worktree-copies): a worktree name AND a `.git` FILE (the link of a `git worktree`; a clone has a `.git` folder) hides the folder. The name alone is
   `R-copy-worktree-name-only`: shown, low confidence.
4. `R-vend-nested-repo`: a directory that the outer repository's `.gitmodules` declares as a submodule is part of the outer repository, so it is not claimed. Only the `path` entries of the
   `[submodule "..."]` sections are extracted (never the url); the file is read through the same capped, safe reader (reader `gitmodules`, only where a blob source is given, never inside a
   hidden subtree, at most once per directory). Without a blob source every nested repository is vendored, as in M5.

**Added**, ahead of the M5 rules, in this order: `R-gen-ipynb-checkpoints` (`.ipynb_checkpoints`, any depth, generated, hidden), `R-gen-distribution-hub` (`exchange-*/distribution-hub/**`, hidden;
written with the unanchored `**/` form too, because in the workspace the folder sits one level down: `<repo>/exchange-quickstart/distribution-hub`), `R-secret-private-in-cert-dir` (a folder named
`private` whose PARENT's name has the whole word `cert`, `certificate`, `ca` or `pki`, any case: role `secret`, hidden, by name only; the words are split at punctuation and at case changes, so
`EgeriaRootCA` is egeria, root, ca; `certs` and `capital` are not matches). Archive stays hidden in the default view (the role map; no rule change).

**Per-rule files on the M0 egeria-v6 list** (2,612,019 files; names and sizes only; `egeria-workspace` 0.3.0). M5 -> M5b:

| rule | M5 | M5b |
|---|---:|---:|
| R-gen-build-output (hidden: manifest beside) | 27,267 | 24,871 |
| R-gen-build-output-no-source (hidden) | - | 0 |
| R-gen-build-output-unconfirmed (SHOWN, low) | - | 2,323 |
| R-copy-worktree-name (hidden: name + `.git` file) | 52,946 | 52,928 |
| R-copy-worktree-name-only (SHOWN, low) | - | 0 |
| R-gen-ipynb-checkpoints | - | 65 |
| R-gen-distribution-hub | - | 1,692 |
| R-secret-private-in-cert-dir | - | 2 |
| R-vend-nested-repo | 60,798 | 60,861 |
| R-wt-claude-worktree | 57,668 | 57,654 |
| R-run-log / R-backup-file / R-vend-installed / R-vcs-git / events / dumps / caches | unchanged | unchanged |
| unclassified | 26,973 | 25,256 |

Un-hidden: 2,323 files, in 34 `build` folders (all under one repository of the workspace) that have no manifest beside them and source-like files inside; 0 files from the
other tightened rules (all worktree-named folders of the list hold a `.git` file; the list has no `.gitmodules`, so rule 4 un-hides nothing here; the file was not read). Newly hidden: 1,717
files (1,658 distribution-hub, 57 checkpoints, 2 private). 115 hidden files only change rule (73 build -> nested repository, 34 worktree or nested-repository -> distribution-hub, 8 nested repository -> checkpoints). The total is unchanged.
Hidden 2,585,046 -> 2,584,440. Tune set (trellis, datahub, superset, with manifest reading) and the mkdocs sample and trellis docs: components, file roles and scores are byte-identical to M7.

## M5c: build-layout corroboration, orphaned output and runtime-volumes data (`generic-relevance` 0.5.0, `workspace-runtime-data` 0.1.0, `egeria-workspace` 0.4.0)

From the third egeria-v6 draw (`tuned_on: "egeria-v6 third draw (c67c74a8)"`, a sample that is now spent): all 30 build folders that M5b un-hid were orphaned Gradle output.

1. `build`, `target`, `dist` and `.next` are ALSO hidden when either holds, alongside the M5b corroborations (a manifest beside the folder; no source-like file below it):
   (a) **build-tool layout**: the folder directly contains a child folder from a fixed list. Gradle `build/`: `classes`, `libs`, `tmp`, `reports`, `generated`, `docs/javadoc` (`R-gen-build-output-gradle-layout`);
   Maven `target/`: `classes`, `test-classes`, `maven-status` (`R-gen-build-output-maven-layout`). The lists are Dan's, exactly; a name is added only with his word (`dist` has no list).
   (b) **orphaned**: the folder's parent holds nothing but that folder, no files and no other folders (`R-gen-build-output-orphaned`; the root of the scanned tree counts as a parent).
   With none of the four the folder stays `R-gen-build-output-unconfirmed`: shown, low confidence. New directory tests: `has_child_dir` (relative folder paths, two levels allowed) and `orphaned`.
2. **egeria-workspace only:** everything under a `runtime-volumes` folder (any depth) is hidden runtime data (`R-run-volume-data`, role `runtime-output`), in a small profile (`workspace-runtime-data`) composed
   LAST, so every earlier rule keeps its files and only files nobody claimed move. It is not in generic-relevance, which keeps the narrower `R-run-volume-logs` for other profiles.
3. **No name-only `logs` rule:** a folder called `logs` elsewhere stays shown.

**Against M5b, on the M0 egeria-v6 list** (2,612,019 files, unchanged; names and sizes only):

| rule | M5b | M5c |
|---|---:|---:|
| R-gen-build-output-gradle-layout (hidden) | - | 2,322 |
| R-gen-build-output-maven-layout (hidden) | - | 0 |
| R-gen-build-output-orphaned (hidden) | - | 0 (the 33 orphans are claimed by the layout rule first) |
| R-gen-build-output-unconfirmed (shown, low) | 2,323 | 1 |
| R-run-volume-data (hidden) | - | 865 |
| unclassified | 25,256 | 24,391 |
| hidden | 2,584,440 | 2,587,627 |

Un-hidden: 0 files. Newly hidden: 3,187 files (2,322 build-output files in 33 Gradle module folders, previously shown; 865 runtime-volumes files, previously unclassified). No file changes rule. The one build-like folder still shown
is a one-file `dist` folder with a sibling folder and no layout child. All 33 hidden folders satisfy both (a) and (b). The tune set (trellis, datahub, superset), the mkdocs sample and the trellis docs are byte-identical (findings differ only in the profile version).

## N1 (Phase 1c): composing profiles (`--profile a,b`)

`--profile code-repo-conventions,docs-site` composes profiles at run time (`compose_profiles`; a profile may also `extends` several). The FIRST-listed profile's rules are checked first, so it wins a
conflict; a directory is claimed once; a profile that two of them extend (generic-relevance) is loaded once; hidden subtrees still win (nothing inside node_modules, a build folder or a nested repository is
read or claimed). The composite is named `a+b` and its parts and versions are in `classes.json` (`composed_of`). The manifest-reading blocks of the parts combine (readers unioned, caps the tighter).

What it enables: the docs-site rules inside a code repository: `mkdocs.yml` sites with their nav sections (the D1 identity), the no-nav fallback, and Docusaurus sites. A site's sections are parts of the
site's directory even when a code manifest claimed it (the repository root stays the `root-project`). A Docusaurus site is recognized by its config file NAME wherever it is, also when a convention
(`docs`) claimed the directory first.

**Tune set with docs-site added** (provisional, vs the draft keys; before = `code-repo-conventions` alone): trellis and datahub: components and scores identical (trellis: the 2 files of `docs/archive` become hidden archive).
superset: recall unchanged (1.00); six new `doc-section` parts appear, from the Docusaurus site in `docs/` (`docs/docs/contributing`, `creating-charts-dashboards`, `databases`, `installation`, `miscellaneous`,
`security`; low-confidence fallback), which the draft key does not label: ALL 45/36/6/3 -> 51/36/6/9 (candidates / TP / labelled-FP / unlabelled), labelled precision 0.86 unchanged, precision against all candidates 0.80 -> 0.71.
The key predates the docs-section principle; whether these are labelled is the key audit's question.

## N2 (Phase 1c): Gradle `projectDir` mappings and aggregators (`code-repo` 0.3.0)

`settings.gradle(.kts)`: besides `include`, the recognizer reads `project(':x').projectDir = file('dir')` and the `new File('dir')` / `new File(settingsDir, 'dir')` / `File(rootDir, "dir")` forms (also
`findProject(...)`), as string literals by regex; nothing is evaluated (a variable, a computed path or a `rootProject.children.each` loop is not read). Each included project's directory is the mapped one
where there is a mapping, otherwise its path (`:a:b` is `a/b`); a mapping for a project that is not included is ignored. An include with no directory in the path list (a BOM, a mapped folder that does not
exist, a path with `..` or an absolute one) is not a component and is listed in `unresolved_members`. An included project whose only children are other included projects (no file of its own, every sub-folder an
included project) is not a component: it gets `M-aggregator` and is listed in `gradle_aggregators`; its children are the components. `tuned_on` for the member and aggregator rules now also names "iceberg (M8, spent)".

Tune set (trellis, datahub, superset, with manifest reading): components and scores identical to before N2 (none of the three uses `projectDir`; the aggregator test removes nothing there).

## N3 (Phase 1c): fixtures, samples, templates and tooling are not components (`code-repo-conventions` 0.4.0)

Dan's key principle, as GENERAL rules with general segment lists (whole segments, case-insensitive; no name from a held-out or spent repository in them, which a test asserts):

- **(a) A manifest project whose path has a test, sample, template or demo segment is not a component.** Test-like segments (`R-fx-test-project`, role `fixture`, kind `sample-project`): `test`, `tests`, `testing`, `__tests__`,
  `testFixtures`, `fixture`, `fixtures`, `testdata`, `test-data`, and any segment ending in the PLURAL `_tests` or `-tests`. Sample-like segments (`R-fx-sample-project`, role `example`, kind `sample-project`): `sample`, `samples`,
  `example`, `examples`, `template`, `templates`, `demo`, `demos`. The project's own directory name counts. A directory with no manifest is not a project and is untouched.
  **Exception:** a TOP-LEVEL test folder (`tests`, `test`, `testing`, `__tests__`, `integration_tests`, `smoke-tests`, ...) keeps or gets its convention component, kind `test-suite` (`R-conv-tests`, checked first); only the manifest projects INSIDE it are excluded.
  A top-level `examples/` or `templates/` stays role `example` and is not a component.
- **(b) A package under a tooling segment is tooling and not a component** (`R-tool-package`, role `tooling`): `tools`, `tooling`, `devtools`, `dev-tools`, `build-tools`, `buildSrc`, `_ext`, `ci`, `.ci`, `.github`, `.buildkite`, `.circleci`, `scripts` (Phase 1g G1 adds `.teamcity`, `.gitlab`, `.azure-pipelines`, `.azuredevops`, `.woodpecker`, `.tekton`, `.semaphore`, `.jenkins`).
  The top-level `scripts` folder keeps its convention component (`R-conv-scripts` comes first).
- A manifest-declared member (a Gradle include, a workspace member) with no manifest of its own is excluded by the same segments (it is claimed by the exclusion rule, not the member rule).
- New directory test `segment_regex` (a whole path segment matches); new role `fixture`. `R-ex-example-manifest` (examples/example only, M2) is replaced by `R-fx-sample-project`.

**Plural suffixes only.** The singular `-test` and `_test` suffixes were dropped after the first tune-set run: superset's `legacy-plugin-chart-paired-t-test` is a real component (it is named for a statistical test), and `smoke-test`-style names are not reliably fixtures. Only `_tests` and `-tests` count.

**Tune set against the draft keys, row by row** (candidates / TP / labelled-FP / unlabelled; N2 baseline -> N3; superset against the key that now labels its Docusaurus sections, so its rows use the composition `code-repo-conventions,docs-site`):

| repo | list | before | after | what changed |
|---|---|---|---|---|
| trellis | ALL, TOP | 19/18/1/0, 18/18/0/0 | same | nothing |
| superset (composite, 42 truth) | ALL | 51/42/6/3 | 49/42/4/3 | removed: the two `tools/eslint-plugin-*` packages (tooling; labelled non-components); recall 1.00 |
| superset (composite) | TOP | 48/42/5/1 | 46/42/3/1 | the same two |
| datahub | ALL | 84/66/11/7 | 81/66/9/6 | removed: `buildSrc` (tooling), `metadata-service/plugin/src/test/sample-test-plugins` and `smoke-test/tests/cypress` (labelled test fixtures); recall 1.00 |
| datahub | TOP | 80/66/11/3 | 78/66/9/3 | `buildSrc` is not in the list; the two labelled fixtures removed |

Net: labelled false positives fall (superset 6 -> 4, datahub 11 -> 9) and no true package is lost.

## N4 (Phase 1c): a docs-site file-role layer (`docs-site` 0.3.0)

The docs counterpart of M5: a `file_roles` layer, consulted last (it cannot change a component or un-hide a file) and only for files INSIDE a component (a site or a documentation folder). First match wins:
`F-docs-fragments` (`snippets`, `includes` folders -> role `include-fragments`), `F-docs-theme` (`overrides`, `theme` -> `theme`), `F-docs-static` (`assets`, `img`, `images`, `css`, `js`, `static` -> `static-assets`),
`F-docs-page` (`.md`, `.mdx`, `.rst`, `.ipynb` -> `docs`), `F-docs-config` (`.yml`, `.yaml`, `.toml`, `.ini`, `.cfg` -> `config`), `F-docs-other` (everything else -> `other`, classified and reported). All are supporting; the built
`site/` stays generated and hidden (`R-docs-site-output`). New roles `static-assets`, `theme`, `include-fragments`. The patterns come from the plan's role list, not from a repository (`tuned_on` says so).
One structural change: the content-folder rule `R-docs-site-content` still CLAIMS the folder (it is a component for the layer's scope and for `docs_dir`) but no longer classifies every file below it as `docs`; its files are classified one by one, so an
image under `docs/` is a static asset, not a page. In a composition (`code-repo-conventions,docs-site`) the code roles come first.

| tree | files | unclassified | other | notes |
|---|---:|---:|---:|---|
| mkdocs tutorial sample | 17,522 | 0.0% | 37 (0.21%; 57% of the 65 files that are not hidden: the sample's Python code and requirements, outside any docs folder) | 99.6% hidden (venv, build output); docs 22, config 6 |
| trellis docs folder (34 files of the trellis tree) | 34 | 0 | 2 (`docs/experiments/*.json`) | docs 30, archive 2 (hidden) |

Components and scores are identical to M7 (mkdocs sample 21/21, trellis docs 1/1; superset's composite unchanged).

## N5 (Phase 1c): INHERIT translations (`docs-site` 0.4.0)

`INHERIT` joins the mkdocs fields that are read (path string only; manifest note d2bf881b). A directory whose `mkdocs.yml` has `INHERIT: <path>` that resolves to ANOTHER site's `mkdocs.yml` (or `.yaml`) is a `doc-translation`
component (`M-docs-translation`), a PART of that site (`part_of`, `translation_of`), NOT a `docs-site`; its nav entries are not sections, and it is in `components-all.txt`, not `components.txt`. The path is resolved against the path
list only: relative to the config's directory, never above the repository root, never absolute; the inherited file is never read through it (it is read only if it is itself a site, as always). Where the target is missing, is not a
`mkdocs.yml`, is outside the repository or is the same directory, the directory stays a site and the finding carries `inherit_warning` (counted in `classes.json`). An INHERIT cycle makes no translation (both stay sites, with a warning);
a chain resolves one step at a time (`c` -> `b` -> `a`: `c` is a translation of `b`, `b` of `a`). A non-string or empty `INHERIT` is ignored. Without a blob source nothing is known and every config stays a site.
`tuned_on` is "fastapi (M8, spent)". Tune set and the mkdocs sample: unchanged (none of them has an INHERIT).

## N6 (Phase 1c): the workspace-repo profile (`workspace-repo` 0.1.0; structural rules)

For repositories whose parts are deployments, notebooks, templates and documents rather than packages. `workspace-repo` extends `code-repo-conventions` then `docs-site` (the code profile wins a conflict) and adds four STRUCTURAL rules
(`structural_rules`, new ops), by file kinds and names, never by a repository's folder names (a test asserts none is named in them). They run after every other claim, so a manifest or convention claim always wins, and none
claims a directory that is hidden, inside a claimed component (the repository root does not count) or, for (a) and (b), a fixture, sample or tooling path. A deployment found this way also has parts: the images and projects built inside it.

- **(a) `S-compose-deployment`** (kind `deployment`): a directory holding a compose file by name (`compose.y?ml`, `docker-compose*.y?ml`, `*-compose.y?ml`) or a YAML file whose top-level `services` key is a mapping (new reader `compose-services`, the same
  caps and safe loader as every manifest, shallowest first, after the manifests; Helm `templates/` folders and hidden subtrees are never opened; a file that does not parse is skipped quietly). The unit is the child of the nearest GROUPING folder (a non-root
  folder with two or more children that hold deployments), otherwise the outermost compose directory on the way.
- **(b) `S-notebooks`** (kind `notebooks`): the shallowest directory with three or more `.ipynb` files below it (hidden checkpoints do not count), or holding an Obsidian vault (`.obsidian/`).
- **(c) `S-mostly-docs`** (kind `documentation`): a top-level directory of at least 3 files, at least 80% of them `.md` by count. **(d) `S-mostly-data`** (kind `sample-data`): the same with at least 80% `.csv`, `.json`, `.jsonl`, `.parquet` or `.yaml` and no code.
  The minimum of three files is mine (a one-file folder would trivially qualify). New structural-rule keys: `kind`, `share`, `extensions`, `no_code`, `name_regex`, `yaml_key`.

**Scored on the dogfood key of the workspaces repository itself (b0da1ad8; commit 6b040618, names and the compose YAML read from the git object database). These rules were tuned on it and the builder knows the repository: the score is a FIT, not a result.**

| key | list | before (`code-repo-conventions,docs-site`) | `workspace-repo` |
|---|---|---|---|
| egeria-workspaces (24) | all components | 17/11/6/0, recall 0.46, precision 0.65 | 27/19/8/0, recall 0.79, precision 0.70 |
| egeria-workspaces | top level | 17/11/6/0 | 23/19/4/0, precision 0.83 |
| egeria-python (9), a regression check | all and top | 8/8/0/0, recall 0.89 | 9/9/0/0, recall 1.00 |

(candidates / TP / labelled-FP / unlabelled.) Found by the new rules: the three compose-configs deployments (two directly, `optional-associated-runtimes` as the unit of its 13 deployments), `coco-workbooks` (an Obsidian vault), `workbooks` (notebooks),
`exchange-quickstart` (3 notebooks; the key calls it an exchange area), `templates` and `design-docs` (mostly Markdown); in egeria-python `sample-data` (mostly Markdown, kind documentation where the key says sample data; the path matches). Still missed:
`charts/tests` (a judgement test-suite), `coco-data` (it holds code, so it is not data), `design-patterns` (55% Markdown), `portal-docs` (70%), `exchange-freshstart` (two notebooks). The eight false positives: four Dockerfile images inside deployments (parts in the
top-level list), three under `runtime-volumes` (hidden by the egeria-workspace profile's data rule, which this profile does not include: composed with it the all-components list is 24/19/5 and the top-level list 20/19/1) and `work`, three notebooks in a folder the key calls scratch.

## Phase 1d (D1 to D4): the four general gaps behind kafka's recorded exception (`code-repo-conventions` 0.5.0, `code-repo` 0.4.0)

- **D1: a test word with a version or number tail.** The test segments (`test`, `tests`, `testing`; no new words) also match when one is followed by `[-_.]` and a number, optionally a short tag: `foo-tests-44`, `tests_2`, `integration-tests-3.7`, `test-3-rc1`. The word must start the segment or follow `-`, `_` or `.`.
  Not matched: `latest-3`, `contest-2`, `attest_1`, `paired-t-test`, `my-testing` (no number).
- **D2: `test-`, `test_`, `tests-` and `tests_` prefixes** count as test segments (for a manifest project and for a declared member). **Known limit (kept by Dan):** a PUBLISHED test library named this way (a `test-utils` artifact) is excluded; it is the same kind of limit as `tools`, which stays an internal-tooling segment, so a shipped module named `tools` is missed. A top-level test folder
  (`tests`, `integration_tests`, ...) still keeps its convention component.
- **D3: `includeBuild('<dir>')`** (and `includeBuild '<dir>'`, the Kotlin form) in `settings.gradle(.kts)`, a string literal read by regex and never evaluated, marks `<dir>` and every manifest project below it as role `tooling` (`M-included-build`), not components. A path that leaves the repository, is
  absolute, is not a directory of the list or is not a literal is ignored. `buildSrc` stays tooling as before. **Known limit:** a composite build that includes a real product build is mis-classed.
- **D4: benchmark harnesses are test support.** A manifest project with a `benchmark`, `benchmarks`, `bench` or `jmh` segment, or one starting or ending with them joined by `-` or `_`, is role `test-support` (new), kind `benchmark-project`, and not a component. `workbench` and `benchmarker` are not matched.

No name from a held-out or spent repository is in any rule (a test checks the earlier list and `upgrade-system`, `api-checker`, `generator`, `test-common`, `kafka`, `streams`, `connect`, `tools-api`). `tuned_on` for D3 and D4 names "kafka (N7, spent)".

**D5, re-score (a FIT for kafka, which is spent; candidates / TP / labelled-FP / unlabelled; before = the Phase 1c code at 283fb3f0):**

| repo (key) | list | before | after | changed candidates |
|---|---|---|---|---|
| kafka (b1bdaf54), spent | all | 73/31/37/5, recall 0.91, precision 0.46 | 36/30/1/5, recall 0.88, precision 0.97 | 37 removed (below) |
| kafka | top | 72/31/37/4 | 35/30/1/4, precision 0.97 | the same |
| trellis | all, top | 19/18/1/0, 18/18/0/0 | same | none |
| superset (42, composite) | all, top | 49/42/4/3, 46/42/3/1 | same | none |
| datahub | all | 81/66/9/6 | 79/66/8/5, precision 0.89 | `test-models` (a labelled false positive), `metadata-integration/java/spark-lineage/spark-smoke-test/test-spark-lineage` |
| datahub | top | 78/66/9/3 | 77/66/8/3 | `test-models` |
| egeria-workspaces dogfood | all, top | 27/19/8/0, 23/19/4/0 | same | none |
| egeria-python dogfood | all, top | 9/9/0/0 | same | none |

Tune-set recall does not drop (1.00 on trellis, superset and datahub). The kafka figures reproduce the recorded exception before the change (73 candidates, precision 0.46). The 37 removed kafka candidates: the 34 `streams/upgrade-system-tests-*` projects (D1), the three `test-common/*` projects and `connect/test-plugins` (D2), `api-checker` and its
three sub-projects (D3), `jmh-benchmarks` (D4) and `streams/test-utils`. That last one is the key's published test library: the known limit of D2 costs one true component (recall 0.91 -> 0.88), and leaves one labelled false positive.

## Phase 1e (E1, E2): a singular test-grouping folder (`code-repo-conventions` 0.6.0)

Cause (the D6 gate-1 recorded exception, spring-boot, now spent): 109 of 114 labelled false positives sat below ONE top-level test folder with a SINGULAR name (`<word>-test`) whose many projects do not end in `-tests`; the same folders were the 3 recall misses (the top-level test-suite components).

- **E1, one structural rule.** A directory whose own name ends, case-insensitively, in `-test` or `_test` is a test segment when BOTH: (i) it is not itself a project (no manifest file of its own, not a declared Gradle/npm/Cargo/... member that is more than an aggregator), and (ii) MORE THAN ONE project (at least 2) lies below it. Two new match keys: `groups_projects: {min, files}` (the directory itself) and `group_segment_regex: {min, files, regex}` (some proper ancestor with a matching name groups projects). Two rules use them: `R-conv-test-group` (a TOP-LEVEL such folder keeps or gets its convention component, kind test-suite, like the plural `-tests` folder) and `R-fx-test-group-project` (a manifest project below such a folder, or a declared member with no manifest, is a fixture, not a component). A project is a directory holding one of the manifest names, or a member that a manifest read declares; hidden (vendored) directories do not count; a names-only run counts manifest files.
- **Unchanged:** a leaf project named `...-test` (it is itself the project, so condition (i) fails: a statistical-test package stays a component); a `-test` folder with one project; a `-test` folder that has its own manifest and sub-projects; words ending in `test` without the separator (`latest`, `contest`, `attest`). The plural-only ruling stays for leaf projects. N1 to N6 and D1 to D4 are untouched.
- **Known limit (stated, as for D2):** a real product folder named `<word>-test` that groups two or more published modules (for example several published test libraries under one folder) is excluded. Test source-set folders with camelCase names (`intTest`, `dockerTest`) are still not test segments; that is a separate rule and Dan's call, not in this phase.
- No name from a held-out or spent repository and no word list is in any rule: a test asserts that the rules' match values and the recognizer sources contain none of `smoke`, `spring`, `integration-test`, `system-test`. `tuned_on` names `spring-boot (D6, spent)` on the two new rules.

**E2, re-score (a FIT, not a result; candidates / TP / labelled-FP / unlabelled; before = 196ca988):**

| repo (key) | list | before | after | changed candidates |
|---|---|---|---|---|
| spring-boot (a1aaf8a9), spent | all | 587/326/114/147, recall 0.99, precision 0.74 | 481/329/5/147, recall 1.00, precision 0.99 | 109 removed (all `smoke-test/spring-boot-smoke-test-*`), 3 added: `integration-test`, `smoke-test`, `system-test` (test-suite, R-conv-test-group) |
| spring-boot | top | 586/326/114/146 | 480/329/5/146 | the same 109 removed, the same 3 added |
| kafka (b1bdaf54), spent | all, top | 36/30/1/5, 35/30/1/4 | same | none |
| trellis | all, top | 19/18/1/0, 18/18/0/0 | same | none |
| superset (42, composite) | all, top | 49/42/4/3, 46/42/3/1 | same (the paired-t-test package stays a component) | none |
| datahub | all, top | 79/66/8/5, 77/66/8/3 | same | none |
| egeria-workspaces dogfood | all, top | 27/19/8/0, 23/19/4/0 | same | none |
| egeria-python dogfood | all, top | 9/9/0/0 | same | none |

Tune-set recall does not drop (1.00 on trellis, superset and datahub). The 146 unlabelled Maven fixtures under `src/intTest` and `src/dockerTest` are unchanged (out of scope), and so is the unlabelled count (147). The 5 labelled false positives left on spring-boot are not caused by this rule. The after figures are a fit: E1 was tuned after seeing D6, so it counts as fixed only after E3 (a fresh held-out code repository, Architect only).

## Phase 1f (F1): a camelCase test source set (`code-repo-conventions` 0.7.0)

Cause (the gap Phase 1e left open as a known limit): test source-set folders with camelCase names (`intTest`, `dockerTest`, `functionalTest`, ...) were not test segments, so manifest fixture projects nested under them stayed component candidates (on spring-boot, D6, spent: 146 Maven fixture projects under `src/intTest/projects` and `src/dockerTest/projects`).

- **F1, one structural rule.** A directory segment is a test segment for N3(a), so a manifest project with it in its path (or a declared member with no manifest) is a `fixture` by `R-fx-test-project`, only when BOTH: (i) its PARENT segment is exactly `src`; and (ii) its name is camelCase ending in a capitalized `Test` or `Tests` after a lower-case start, or starts with a lower-case `test` or `tests` followed by capitalized words. Case-sensitive: `^[a-z][a-z0-9]*(?:[A-Z][a-z0-9]*)*Tests?$` or `^tests?(?:[A-Z][a-z0-9]*)+$`. The match is on the segment and its parent only; there is no word list of prefixes.
- **New match key** `child_segment_regex: {parent: [names], regex: [regexes]}`: a segment whose parent segment is exactly one of `parent` matches one of `regex`. With `segment_regex` it forms ONE segment test (either may match), so the rule id stays `R-fx-test-project` and the N3 member exclusion and the N6 structural block see it too. The directory's own name counts as a segment, as for `segment_regex`: a project whose OWN directory is `.../src/intTest` (a manifest in the source-set folder itself) is a fixture. The source-set folder without a manifest is not a project and is untouched, as before.
- **Unchanged:** `testFixtures` (already listed, matched as before); `mod/intTest/...` (parent not `src`); `src/main`, `src/latest`, `src/contest`, `src/attest`, `src/protest` (no capital `T`); `src/IntTest` (does not start lower-case); `src/testing` (already a test segment). N1 to N6, D1 to D4 and E1 are untouched. Finding ids of unaffected components do not change (the profile's major version is unchanged).
- **Known limits (stated):** Maven's `src/it` (the invoker plugin's integration-test projects) is not matched: `it` is not camelCase, and a two-letter rule is a separate call for Dan. A source set named without a test word (`src/e2e/...`, `src/benchmarks/...`) is not matched. A project nested under a Kotlin Multiplatform test source set (`commonTest`, `jvmTest`) is treated as a fixture; this is intended.
- No name from a held-out or spent repository is in any rule: the Phase 1e assertion is extended, and the rules' match values and the recognizer sources contain none of `smoke`, `spring`, `integration-test`, `system-test`, `intTest` or `dockerTest` (those appear only in synthetic test paths). `tuned_on` on `R-fx-test-project` adds `spring-boot (D6, spent)`.

**F2, re-score (a FIT, not a result; candidates / TP / labelled-FP / unlabelled; before = ef5e2b14, the Phase 1e code; the same path lists, profiles and blob sources as E2):**

| repo (key) | list | before | after | changed candidates |
|---|---|---|---|---|
| spring-boot (v1 db483c08), spent | all | 481/329/151/1, recall 1.00, precision 0.69 | 335/329/5/1, recall 1.00, precision 0.99 | 146 removed: 114 under `build-plugin/spring-boot-maven-plugin/src/intTest/projects`, 32 under `.../src/dockerTest/projects`; none added |
| spring-boot | top | 480/329/151/0 | 334/329/5/0, precision 0.99 | the same 146 removed |
| kafka (b1bdaf54), spent | all, top | 36/30/1/5, 35/30/1/4 | same | none |
| trellis | all, top | 19/18/1/0, 18/18/0/0 | same | none |
| superset (42, composite) | all, top | 49/42/4/3, 46/42/3/1 | same | none |
| datahub | all, top | 79/66/8/5, 77/66/8/3 | same | none |
| egeria-workspaces dogfood | all, top | 27/19/8/0, 23/19/4/0 | same | none |
| egeria-python dogfood | all, top | 9/9/0/0 | same | none |

Tune-set recall does not drop (1.00 on trellis, superset and datahub). The spring-boot "before" row is scored against key v1 (db483c08), which labels the 146 fixture projects `excluded`: that is why it reads 151 labelled false positives where E2 (against a1aaf8a9) read 5 labelled and 147 unlabelled. The before outputs are byte-identical to the E2 after outputs. After F1 the 146 leave the candidate list and the labelled false positives return to the 5 that F1 does not touch. One further change on spring-boot, outside the candidate lists: 14 Maven aggregator projects inside the same two source sets (`.../src/dockerTest/projects/build-image-multi-module` and 13 under `.../src/intTest/projects`, a pom with modules) were `M-aggregator` (role other, never candidates) and are now `R-fx-test-project` fixtures. No other finding changes in any repository except the copied `evidence` text of `R-fx-test-project` and the profile version (0.7.0) in findings, `classes.json` and the report header; finding ids are unchanged.

## Phase 1g (G1, G2): CI-configuration folders and a minimum-content test for a top-level docs folder (`code-repo-conventions` 0.8.0, `docs-site` 0.5.0)

Cause (a confirming run found two false components, both outside what Phase 1f changed): TeamCity's Kotlin DSL keeps a `pom.xml` in `.teamcity/`, so `R-comp-pom` made `.teamcity` a Maven module (it was in neither the tooling segment list nor the CI file-role globs); and a top-level `docs/` holding a single notes file became a component by `R-conv-docs` / `R-docs-folder-top-level`, which took any top-level `docs`, `doc` or `documentation` folder whatever it held.

- **G1, one closed list of CI-configuration folders**, used in both places: `.github`, `.circleci`, `.buildkite`, `ci`, `.ci`, `.teamcity`, `.gitlab`, `.azure-pipelines`, `.azuredevops`, `.woodpecker`, `.tekton`, `.semaphore`, `.jenkins`. (i) In `R-tool-package`'s segment regex (now two alternations: the tooling words, then the CI folders), so a manifest project under one of them is role `tooling`, kind `tooling-package`, never a component. (ii) In the `F-ci` file-role globs (`X/**` and `**/X/**` for each, plus `.gitlab-ci.yml` and `Jenkinsfile` as before), so every file below one of them gets role `ci`. Each name is a whole path SEGMENT at any depth, as `R-tool-package` already did, with one exception: in `F-ci` the bare `ci` (no dot) is matched at the TOP LEVEL only (`ci/**`), because a non-dot `ci` deeper down is often a source package (`.../java/org/x/ci/`) whose files must not become role `ci`; `R-tool-package` still matches `ci` at any depth, as before G1, since it needs a manifest there. A test checks that the two places name exactly the same folders. Before G1, `F-ci` lacked `.buildkite` (and the other new names, `ci` and `.ci`), and matched `.circleci` only at the top; it now matches `.circleci` at any depth (accepted). Case rules are unchanged (pre-existing, accepted): `R-tool-package` stays case-insensitive, `F-ci` case-sensitive.
- **Unchanged by G1:** `teamcity/` without the dot (a pom there is still a Maven module); a file whose name merely contains a CI folder name (`.teamcity-notes.txt`, `x.teamcity/`, `my-ci/`); files of a nested `ci` source package (`src/main/java/org/x/ci/Foo.java`). Finding ids of unaffected components do not change (the major version is unchanged).
- **Known limit:** a CI folder outside the closed list is not recognized.
- No repository name is in any rule: the Phase 1e/1f assertion is extended with the tune-set and spent repository names that the profiles already name as provenance.
- **G2, minimum content for a top-level docs folder**, in BOTH `R-conv-docs` (code-repo-conventions) and `R-docs-folder-top-level` (docs-site). A top-level `docs`, `doc` or `documentation` directory is a component ONLY when either (i) it holds a site or build configuration file, directly or in a direct child folder (`docs/source/conf.py`): `mkdocs.yml`, `mkdocs.yaml`, `docusaurus.config.{js,ts,mjs,cjs}`, `conf.py`, `antora.yml`, `book.toml`, `_config.yml`, `package.json`, `pom.xml`, `build.gradle`, `build.gradle.kts`, `Makefile`; or (ii) at least **2** documentation files lie anywhere below it, counted by extension `.md`, `.mdx`, `.rst`, `.adoc`, `.asciidoc`, `.txt`, `.ipynb` (images and other assets do not count; the extension test is case-sensitive, like the `extension` key). Otherwise it is not a component and appears in no candidate list, but its files still get file roles (`docs`, or `other`) and are counted as before. Names only: no file is opened (a test runs it with and without a blob source). The threshold of 2 is a judgement, stated in the rule evidence: a single notes file is not a documentation component.
- **New match key** `min_content: {files: [names], min_files: n, extensions: [.ext]}` (a directory rule): the directory holds one of `files` directly or in a direct child folder, or has at least `min_files` files with one of `extensions` anywhere below it. The recognizer notes the names and counts the files while it reads the path list. The two rules carry the same lists (a test checks).
- **Unchanged by G2:** a docs folder with a site config or 2 or more doc files (as before); a nested `x/docs/` (the rules are top-level only, as before); `docs/` beside or holding `mkdocs.yml` in docs-site (the site rules come first, as before). Finding ids of unaffected components do not change (the major versions are unchanged). The banned-name assertion also covers the G2 lists.
- **Known limits:** a site config deeper than one level below the docs folder is not seen; the folder is then judged by (ii) only. (ii) counts files, not sections: a docs folder of 2 notes is a component. This is a judgement, open to review. A `docs` folder failing G2 is not a component, but it is not hidden either: its files are classified and counted as before. The doc-file count includes files under hidden subtrees inside the docs folder (for example `docs/node_modules/**/*.md`), and the extensions are case-sensitive (`.MD` is not counted).

**G3, re-score (a FIT, not a result; candidates / TP / labelled-FP / unlabelled; before = 19946822, the signed Phase 1f F2; after = a1fa4f5b, the signed G2):** path lists made with `recognizer/gitlist.py` (names and sizes only) and manifests read through the git object database (`--blobs-git`); mkdocs-sample from its saved list, with no blob source. Profile `code-repo-conventions,docs-site` unless noted. The intellij-platform-gradle-plugin repository is the Phase 1f confirming repository, now spent: the two Phase 1g cases come from it, so its row is a fit, not a confirmation.

| repo (key) | list | before | after | changed candidates |
|---|---|---|---|---|
| spring-boot (v1 db483c08), spent | all, top | 335/329/5/1, 334/329/5/0, recall 1.00 | same | none |
| kafka (b1bdaf54), spent | all, top | 36/30/1/5, 35/30/1/4, recall 0.88 | same | none |
| dagster, spent | all | 117/97/10/10, recall 0.99, precision 0.91 | same | none (file roles below) |
| dagster | top | 111/96/6/9, recall 0.98, precision 0.94 | same | none |
| iceberg, spent | all, top | 66/55/11/0 (recall 0.86), 53/49/4/0 (recall 0.77) | same | none |
| fastapi, spent | all, top | 12/8/0/4 (recall 0.42), 5/1/0/4 (recall 0.05) | same | none |
| airbyte, spent | all, top | 270/261/3/6 (recall 0.56), 262/257/1/4 (recall 0.55) | same | none |
| mkdocs-material, spent | all, top | 9/7/1/1 (recall 1.00), 3/1/1/1 (recall 0.14) | same | none |
| motif, spent | all, top | 15/14/1/0, recall 1.00 | same | none |
| btorch, spent | all, top | 21/20/1/0 (recall 1.00), 5/4/1/0 (recall 0.20) | same | none |
| koject, spent | all, top | 18/17/1/0 (recall 1.00), 14/13/1/0 (recall 0.76) | same | none |
| intellij-platform-gradle-plugin, spent (a fit) | all, top | 2/0/2/0 (the key has no components; 2 labelled false positives) | 0/0/0/0 | 2 removed: `.teamcity` (G1: now `R-tool-package` tooling, its 4 files role `ci`), `docs` (G2: one Markdown file, `docs/agents/audit.md`, no config; the file keeps role `docs`) |
| egeria-docs-v6, spent | all, top | 10/5/0/5 (recall 0.19), 1/1/0/0 (recall 0.04) | same | none |
| mkdocs-sample (`docs-site`) | all, top | 5/5/0/0, recall 0.24 | same | none |
| trellis (`code-repo-conventions`) | all, top | 19/18/1/0, 18/18/0/0 | same | none |
| superset (42, composite) | all, top | 49/42/4/3, 46/42/3/1 | same | none |
| datahub (`code-repo-conventions`) | all, top | 79/66/8/5, 77/66/8/3 | same | none |
| egeria-workspaces dogfood (`workspace-repo`) | all, top | 27/19/8/0, 23/19/4/0 | same | none |
| egeria-python dogfood (`workspace-repo`) | all, top | 9/9/0/0 | same | none |

fastapi was scored at M8 with `docs-site` alone, before the composite existed; the composite is the right fit profile now, so its figures here are not comparable with M8's. Tune-set recall does not drop (1.00 on trellis, superset and datahub), and no recall changes anywhere. Every top-level `docs`, `doc` or `documentation` folder of these repositories stays a candidate except the intellij one: the smallest kept is the egeria-workspaces `docs` (3 documentation files among its 16 files, no config); the others hold a config (mkdocs.yml, docusaurus.config, `_config.yml`, `build.gradle`) or 32 or more documentation files. Outside the candidate lists, the only finding changes are G1 file roles: on dagster, 57 files under `.buildkite/` (its two tooling packages, their tests and `hooks/`) move to role `ci` (from source 39, test 8, other 6, build 2, config 2), and on intellij the 4 `.teamcity` files move to `ci`. Every other output is identical except the profile versions (0.8.0, 0.5.0) and the copied evidence text of the changed rules, in findings, `classes.json` and the report header; finding ids are unchanged. Two runs of the new code give byte-identical outputs (107 of 107 files). The NB05 `bids-dataset` outputs (seeds 1 to 3 clean, drift-a and drift-b, and ds000117) are byte-identical with and without the Phase 1g profile and recognizer hunks applied to the NB05 head.

## Phase 1h (H1, H2): scripts/ and a linter-only config/ are tooling (`code-repo-conventions` 0.9.0)

Cause (Dan's ruling): `R-conv-scripts` made every top-level `scripts` folder a component, though it holds the repository's own maintenance scripts.

- **H1 (i), `R-conv-scripts`:** a TOP-LEVEL directory named `scripts` or `script`, or starting `scripts-`, `scripts_`, `script-` or `script_` (case-insensitive, whole segment), is role `tooling`, kind `maintenance-scripts` (grain dir), not a component.
- **H1 (ii), `R-tool-package`:** its segment list gains `script` and the `scripts-`/`scripts_`/`script-`/`script_` prefix forms (it already had `scripts`), so a manifest project under such a folder at any depth (`scripts-ts/package.json`, `scripts/build.gradle.kts` included in the build) is tooling, never a component.
- **A tooling folder stays a file-role scope:** new rule key `file_scope: true` (a boolean; true only on a grain-dir directory rule whose role is not component; inert when absent). The files of a `scripts` folder keep the roles they had when it was a component (`F-source-ext` and the other `component_scope` rules apply there as before), also in a repository without a root component.
- **The src of a tooling package is not a component** (Architect ruling): new match key `parent_not_role: [roles]` (the parent directory is not claimed by a rule whose assigned role is one of these). `R-conv-node-src` uses `parent_not_role: [tooling]`, so `<top>/src` beside a `package.json` is not a component when `<top>` is claimed as tooling (by `R-conv-scripts`, `R-tool-package` or any other tooling rule). This also applies to `tools/` (intended: a tooling package and its parts are not components). `app/src` beside `app/package.json` stays a component.
- **Unchanged:** `myscripts/`, `postscript/`, `scriptsfoo/` (not the forms); a nested `src/scripts/` folder (not top level: no rule claims it, and a package under it was already tooling). Finding ids of unaffected components do not change (the major version is unchanged).
- **Known limit:** a scripts folder that is really a shipped package (for example a published CLI under `scripts/`) becomes tooling; names cannot tell the difference. Folders named `tools/`, `tooling/` and similar are otherwise unchanged; they already have `R-tool-package`.

- **H2, a linter/style-only config/ is tooling:** a new rule `R-conv-config-lint`, BEFORE `R-conv-config`. A TOP-LEVEL `config`, `configs` or `conf` directory, ALL of whose files (anywhere below it, names only) are linter or style configuration, is role `tooling`, kind `lint-configuration` (grain dir, `file_scope: true`, so its files keep their roles), and not a component; otherwise `R-conv-config` applies unchanged. Linter or style configuration, closed lists, case-insensitive: (a) any file below a DIRECT child folder named `checkstyle`, `codenarc`, `pmd`, `spotbugs`, `findbugs`, `detekt`, `ktlint`, `spotless`, `eslint`, `stylelint`, `prettier`, `ruff`, `flake8`, `pylint`, `mypy`, `scalastyle`, `scalafmt`, `rubocop`, `clang-format`, `editorconfig` or `codestyle`; (b) a file named `checkstyle*.xml`, `*suppressions*.xml`, `codenarc*.xml`, `pmd*.xml`, `spotbugs*.xml`, `findbugs*.xml`, `detekt*.yml`, `detekt*.yaml`, `ruff.toml`, `.ruff.toml`, `.flake8`, `.pylintrc`, `pylintrc`, `mypy.ini`, `.eslintrc*`, `eslint.config.*`, `.prettierrc*`, `prettier.config.*`, `.stylelintrc*`, `stylelint.config.*`, `.rubocop.yml`, `.scalafmt.conf`, `scalastyle*.xml`, `.clang-format`, `.clang-tidy`, `.editorconfig`, `.golangci.yml`, `.golangci.yaml`, `tslint.json` or `biome.json`; (c) a license or file header template those tools use: `HEADER`, `HEADER.txt`, `*license-header*`, `*license.header*`, `*.license.*` (such as `spotless.license.java`) or `required-header.txt`.
- **New match key** `only_files: {child_dirs: [names], names: [globs]}` (a directory rule; validated by the loader; inert when absent): the directory holds at least one file and every file below it is under a direct child folder named in `child_dirs` or has a name matching one of `names` (both case-insensitive). The recognizer counts, while it reads the path list, the files below each directory the rule's `path_glob` allows and those that do not qualify; no file is opened. A linter-only config/ is claimed as tooling, so the src rule of H1 does not make a component below it either.
- **Unchanged by H2:** a config/ of application configuration or templates (`broker.properties`, `log4j2.yaml`, `config.json` with `__init__.py`, `templates/`) and a MIX of linter files and any other file stay `R-conv-config` components; a nested `x/config/` is unaffected; a linter folder name deeper than a direct child does not qualify.
- **Known limits (H2):** the lint lists are closed: a linter outside them makes its config/ a component. A config/ mixing linter files with even one other file stays a component.

**H3, re-score (a FIT, not a result; candidates / TP / labelled-FP / unlabelled; before = be1f71eb, the signed G3; after = the H2 tree 868c2e05; the G3 harness, path lists and profiles; the CURRENT keys, five of which now label a top-level `scripts` excluded, class tooling: btorch, dagster, egeria-python, superset, trellis):** two spent repositories are added, ideavim and test-retry-gradle-plugin; both show the cases this phase addresses, so their rows are a fit.

| repo (key) | list | before | after | changed candidates |
|---|---|---|---|---|
| dagster, spent | all | 117/96/11/10, recall 0.99, precision 0.90 | 115/96/9/10, precision 0.91 | `scripts` (H1), `config` (H2: linter-only) removed |
| dagster | top | 111/95/7/9 | 109/95/5/9, precision 0.95 | the same |
| fastapi, spent | all, top | 12/8/0/4, 5/1/0/4 | 11/8/0/3, 4/1/0/3 | `scripts` (H1, unlabelled) removed |
| motif, spent | all, top | 15/14/1/0, precision 0.93 | 14/14/0/0, precision 1.00 | `config` (H2) removed |
| btorch, spent | all | 21/19/2/0, precision 0.90 | 20/19/1/0, precision 0.95 | `scripts` (H1) removed |
| btorch | top | 5/3/2/0 | 4/3/1/0 | the same |
| ideavim, spent (a fit) | all | 23/20/3/0, precision 0.87 | 20/20/0/0, precision 1.00 | `scripts`, `scripts-ts` (H1) and `scripts-ts/src` (H1, the src of a tooling package) removed |
| ideavim | top | 22/20/2/0 | 20/20/0/0 | `scripts`, `scripts-ts` |
| test-retry-gradle-plugin, spent (a fit) | all, top | 3/2/1/0, precision 0.67 | 2/2/0/0, precision 1.00 | `config` (H2) removed |
| trellis (`code-repo-conventions`) | all | 19/17/2/0, precision 0.89 | 18/17/1/0, precision 0.94 | `scripts` (H1) removed |
| trellis | top | 18/17/1/0 | 17/17/0/0, precision 1.00 | the same |
| superset (41, composite) | all | 49/41/5/3, precision 0.89 | 48/41/4/3, precision 0.91 | `scripts` (H1) removed |
| superset | top | 46/41/4/1 | 45/41/3/1 | the same |
| egeria-python dogfood (`workspace-repo`) | all, top | 9/8/1/0, precision 0.89 | 8/8/0/0, precision 1.00 | `scripts` (H1) removed |
| spring-boot, kafka, iceberg, airbyte, mkdocs-material, koject, intellij-platform-gradle-plugin, egeria-docs-v6, mkdocs-sample, datahub, egeria-workspaces dogfood | all, top | as in G3 | same | none |

Recall changes nowhere; tune-set recall stays 1.00 (trellis, superset, datahub) against the current keys. `scripts` leaves the candidate list in every repository where it was one (dagster, fastapi, btorch, ideavim, trellis, superset, egeria-python), and so do ideavim's `scripts-ts` and its `src`. The keyed `config` components (kafka, egeria-python, trellis) stay candidates; the three `config` folders that leave (dagster, motif, test-retry-gradle-plugin) hold only linter configuration. No `tools/src` (or other src below a tooling folder) was a candidate in these repositories, so the `parent_not_role` effect shows only on ideavim. File roles do not change anywhere (`file_scope`): no file-role finding and no per-role or per-rule count in `classes.json` moves; the only other changes are the component counts, the profile version (0.9.0) and the copied evidence text of the changed rules. Two runs of the new code give byte-identical outputs (119 of 119 files). The NB05 `bids-dataset` outputs (seeds 1 to 3 clean, drift-a and drift-b, and ds000117) are byte-identical with and without the Phase 1g and 1h profile and recognizer hunks applied to the NB05 head.

## Phase 2, notebook 05, B0: a seeded BIDS-shaped generator (`samples/bids_gen.py`)

Command: `python samples/bids_gen.py --seed 1 --subjects 3 --sessions 2 --out OUT [--mutations SPEC.yaml]`. `OUT` must be absent or empty.

It writes `OUT/dataset/` (the tree), `OUT/paths.tsv` (`path<TAB>size`, sorted, the same as `recognizer/listpaths.py` gives) and `OUT/truth.jsonl`
(one line per injected deviation: path, kind, status, rule, class; empty for a clean tree).

The tree holds, per subject (and per session when `--sessions` > 0), the modality folders `anat`, `func`, `dwi` and `fmap`, and the top-level files
`dataset_description.json`, `README`, `participants.tsv` and `CHANGES`. Data files are empty and sidecars are `{}`. `dataset_description.json` has exactly
three fields: `BIDSVersion` (1.11.2), `Name` and `License` (`CC0`). Labels are synthetic (`sub-01`, `sub-02`, ...). No real data.

The seed picks the tasks, runs, echoes, an acquisition label, the field-map layout, the session labels and the mutation targets. The same seed, counts
and spec give a byte-identical tree and truth (tested).

A spec is `mutations:`, a list of `{class, variant?, count?, file?}`. Mutations are applied in a fixed class order, whatever the spec order. The
closed list of 17 classes:

| class | kind/status | expected rule |
|---|---|---|
| missing-top-level-file | structure/missing | RQ-dataset-description, RQ-readme, RQ-participants or RQ-changes |
| missing-modality-folder | structure/missing | RQ-datatype-ses (RQ-datatype without sessions) |
| unexpected-top-level-folder | structure/unexpected | AO-root |
| unexpected-file-in-modality-folder | structure/unexpected | AO-datatype |
| entity-order (`task-x_sub-01_...`) | naming/misnamed | NG-bids |
| unknown-entity-key | naming/misnamed | NG-bids |
| illegal-label-character (`sub-0_1`, `sub-01!`) | naming/misnamed | PG-subject |
| wrong-case, variant dir (`Sub-01`) or file (`T1W`) | naming/misnamed | PG-subject or NG-bids |
| wrong-extension (`.nii.zip` for `.nii.gz`; BIDS allows `.nii.gz` and `.nii`) | naming/misnamed | NG-bids |
| session-inconsistency | structure/missing | RQ-session |
| stray-name (a `final_v2`-style copy) | naming/misnamed | NG-bids |
| bidsversion-missing, license-missing | content-type/missing-field | CT-bidsversion, CT-license |
| bidsversion-invalid, license-empty, name-empty | content-type/invalid-value | CT-bidsversion, CT-license, CT-name |
| malformed-json | content-type/unreadable | CT-unreadable |

A `missing` deviation's path is the EXPECTED path. A subject-level mutation (illegal-label-character, wrong-case dir, session-inconsistency,
missing-modality-folder) uses a whole subject, and one subject always stays untouched as a witness, so every folder required per subject is still seen
somewhere. Conflicts (two content mutations of one field, malformed-json with another content mutation, too few subjects or sessions) are refused.
Rule ids are those of `profiles/bids-dataset.yaml` (B2).

## Phase 2, notebook 05, B1: grammars, required paths and closed sets are evaluated (`recognizer/grammar.py`)

`path_grammar` and `name_grammar` are no longer schema-only, and two new top-level keys join them: `required` and `allowed_only`. Every
Phase 1 profile has none of them, so its outputs are byte-identical to ef5e2b14 (checked on the tune set and the dogfood trees, every profile,
with and without manifest reading). A profile that declares `allowed_only` or `required` makes the recognizer judge the tree (every file the
profile does not hide) and add CONFORMANCE findings to `findings.jsonl` and a `conformance` block to `classes.json`. Names only: no file is opened.

Every item carries `id`, `basis`, `confidence` and `evidence` (and may carry `tuned_on`); the loader rejects an unknown key at any level, a reference
to an id that does not exist, and an id used twice or equal to a rule id (the id goes into the finding id). Items compose through `extends` as rules do.

- **`path_grammar`**: `{id, pattern, tokens, yields?}`. `pattern` is a relative directory path with named tokens, `sub-{sub}/ses-{ses}/{datatype}`;
  `tokens` maps each token to `{regex: R}` (a full match) or `{values: [..]}` (one of them, exactly). Every token is defined and used once.
- **`name_grammar`**: `{id, entities, label, suffixes, extensions}` for FILE names `<key>-<label>[_<key>-<label>...]_<suffix><extension>`.
  `entities` is the ORDERED list of keys, each `{key, label?, token?, required_for?}`: `label` overrides the grammar's `label` regex; `token` ties the
  entity to a token of the folder's pattern (present, and equal, exactly when the folder has that token: `sub-01_...` inside `sub-01/`); `required_for`
  lists the suffixes that need the entity. `suffixes` is a list, or `{by_token: datatype, values: {anat: [T1w], ...}}` (`by_token` names the folder token the list depends on).
  `extensions` is a list, or `{default: [...], by_suffix: {events: [.tsv]}}` (`by_suffix` overrides the default for a suffix); the longest listed extension is taken (`.nii.gz` before `.gz`).
- **`required`**: a literal `{path}` that must exist, or `{of: <path_grammar id>, for_each: [tokens]}`: for each value of the `for_each` tokens seen in
  the tree, every combination of the pattern's other tokens seen in it must exist (every subject has every session, and every datatype folder of it).
- **`allowed_only`**: `{under, dirs?, files?, name_grammar?, not_checked?}`: a CLOSED set below the directories `under` names (`.` for the root, or
  path_grammar ids): the sub-directories it allows (path_grammar ids), the files (exact names, and name_grammar ids), and `not_checked` globs of names
  that are counted but never judged (with everything below them).

**Judging an entry** of a directory an `allowed_only` item covers, in this order: it matches an allowed pattern or name exactly (conformant; a
directory takes the pattern's tokens and is looked into); it matches a `not_checked` glob (not checked); it has the SHAPE of an allowed item (a
pattern with its literals compared ignoring case and any text for a regex token, a value token ignoring case; for a file, a key of the grammar
followed by `-`, or one of its suffixes ignoring case, among its `_` parts; an allowed exact name ignoring case): `naming`/`misnamed`, rule = that
item, with a short `reason` (`entity-order`, `unknown-entity`, `label`, `case`, `suffix`, `extension`, `missing-entity` ...); otherwise
`structure`/`unexpected`, rule = the first `allowed_only` item that covers the directory. Nothing below a misnamed or unexpected directory is judged.
A `required` path that is absent is `structure`/`missing`, and the finding's path is the EXPECTED path. It is not reported when its parent folder is
absent too (only the shallowest absence is reported), nor when a sibling that differs from it only in case was reported misnamed (one deviation).
A folder that no `allowed_only` item covers is not checked.

**Findings.** A conformance finding has `kind` (`structure`, `naming` or `content-type`) and `status` (`missing` or `unexpected`; `misnamed`;
`missing-field`, `invalid-value` or `unreadable`), `grain: conformance`, the item's id as `rule_id`, its basis, confidence and evidence, and
`reason` for a misnamed one. It has no role or relevance (the `kind` of a component finding is unchanged). `finding_id` keeps its formula,
`sha256(profile_id@major | rule_id | path)[:16]`, so a missing file keeps its id across surveys. `content-type` (B2) is in the enum from the start.
**`classes.json` `conformance`**: checked items (entries judged plus required paths expected), conformant items, findings by kind and status, the
score (conformant / checked) and the not-checked files with their roots and reasons (`not-checked`, `below-finding`, `no-closed-set`).

## Phase 2, notebook 05, B2 and B6: the `bids-dataset` profile 0.1.1 and the `dataset_description.json` content checks

`profiles/bids-dataset.yaml` (extends `generic-relevance`, so `.git` and the like stay hidden and are not judged) declares a SUBSET of BIDS v1.11.2
(SOURCES.md): the datatypes `anat`, `func`, `dwi` and `fmap`; the entities `sub`, `ses`, `task`, `acq`, `dir`, `run` and `echo` in the specification's
order; the suffixes per datatype in the profile; NIfTI data as `.nii.gz` or `.nii`; the top-level files; and three content checks. `sub-emptyroom`, the
specification's subject for MEG empty-room recordings, is outside the subset and not checked. Its rule ids are the ones `samples/bids_gen.py` puts
in `truth.jsonl`: `PG-subject`, `PG-session`, `PG-datatype(-ses)`, `NG-bids`, `RQ-*`, `AO-root`, `AO-subject`, `AO-session`, `AO-datatype` and `CT-*`.
`tuned_on: "generated (bids_gen seeds 1-3)"`; no rule names a real dataset. Two facts were corrected after the Architect's read-back, from the
specification's own text (`.nii` is BIDS; `sub-emptyroom` is MEG's), and carry `tuned_on: "BIDS spec; noticed on ds000117 (reported-only sample)"`.
The scanned root is the dataset root.

**Study consistency apart from the standard.** A `required` item may carry `category: study-consistency` (default `standard`). `RQ-session`,
`RQ-datatype` and `RQ-datatype-ses` (every subject has every session, and every datatype folder, seen in the dataset) are study-consistency
checks: a regular study's protocol, which BIDS itself does not require. So are (0.1.1) `RQ-readme`, `RQ-participants` and `RQ-changes`, files this
profile requires that BIDS only recommends or allows. When a profile has such items, the `conformance` block of `classes.json`
has `by_category` (checked items, findings and score per category; entries and content fields count as `standard`) and each conformance finding
carries its `category`, so a report can say "BIDS 69%, study consistency 94%".

**`kind` takes its vocabulary from the grain.** For grain `conformance` it is one of `structure`, `naming` or `content-type` (with a `status`). For
component and role findings it stays the component or role kind, as before. The loader refuses a rule, manifest rule or structural rule whose
kind is `structure`, `naming` or `content-type`, so the two vocabularies cannot be confused.

**Content checks** (top-level key `content_checks`; NOTE-PHASE2 §2 row and §10). Only `dataset_description.json`, only its fields `BIDSVersion`,
`Name` and `License`, only at the scanned root, only under `bids-dataset` (the loader refuses any other file, field or profile), and only when a
blob source is given (`--blobs-dir DIR` or `--blobs-git REPO REV`); without one, `classes.json` says `content_reading.enabled: false`. One item per
field (`{id, file, field, check: {regex: R} | {non_empty: true}}`) and one `unreadable: true` item. The file is read under the 256 KiB cap by the
safe JSON parser (time limit, depth limit). Statuses: `missing-field` (absent or not a string), `invalid-value` (fails the check, or is longer than
256 characters; the value is stored only up to 256 characters), `unreadable` (parse error, not a JSON object, over the cap; no field is checked
then). The checks: `BIDSVersion` matches `\d+\.\d+\.\d+`, `Name` and `License` are not empty. Findings carry `basis: manifest-content`,
`evidence_file`, `evidence_field` and `evidence_blob` (the git blob sha, or the file's sha256 for a non-git tree). No other field is copied
anywhere (tested). A missing `dataset_description.json` is a `structure`/`missing` finding only. Each checked field counts as one checked item;
an unreadable file counts as one. `content-reads.txt` lists the files opened.

Results: clean trees (seeds 1-3 and more, with and without sessions) have 0 findings and score 1.0. Each of the 17 classes injected alone, and
all of them together, is found exactly: the conformance findings equal `truth.jsonl` by path, kind, status and rule, with nothing else.

**ds000117** (bids-examples @ 5e00d47b, names and sizes only plus its `dataset_description.json`; reported, NOT scored). On `samples/ds000117/paths.tsv`
with `--blobs-dir samples/ds000117`, under 0.1.1: 2,448 files; 1,792 not checked (derivatives, stimuli, sub-emptyroom, meg, beh, top-level,
subject-level and session-level sidecars and tables, scans files); 866 checked items, 5 findings, score 0.994 (standard 1.0 on 767 items, 0 findings;
study consistency 0.949 on 99, 5 findings). The content checks pass (BIDSVersion 1.8.0, License CC0). The 5 `missing` are `dwi` folders absent for
some subjects: honest study-consistency findings. **B6 (0.1.1)** closed three gaps the Architect found on 0.1.0, which had 882 checked items, 245
findings, score 0.722 (standard 0.695 on 786 items, 240 findings; study consistency 0.948 on 96, 5 findings): `RQ-participants` and `RQ-changes`
(BIDS RECOMMENDS participants.tsv and makes CHANGES OPTIONAL) are now `study-consistency`; `FLASH` (deprecated in BIDS 1.11.2 but still valid) is an
`anat` suffix (was 224 `suffix` findings); and `*.tsv` is not checked at subject and session level, as `*.json` was (inheritance; was 16 `unexpected` MEG
`channels.tsv` files at session level). B6.1 made `RQ-readme` study consistency too (BIDS RECOMMENDS README), which moves one checked
item from standard to study consistency and changes no finding. Before the read-back fixes the figures were 423 findings, score 0.589 (47 `.nii` field
maps, and 130 + 1 + its file from `sub-emptyroom`). The Architect's offline bids-validator run compares them after B4.

**Known limits** (what the subset leaves out or judges more strictly than BIDS):
- `derivatives/`, `sourcedata/`, `code/`, `stimuli/` and `phenotype/` are not checked (only counted).
- Inheritance is not modelled: top-level, subject-level and session-level sidecars and tables (`*.json`, `*.tsv`) are not checked. Inheritance applies at subject level too (a dataset without sessions keeps its inherited sidecars and tables in the subject folder), so AO-subject leaves `*.tsv` not checked as AO-session does.
- Sidecar content, `participants.tsv` and every data file are never read; only `BIDSVersion`, `Name` and `License` of the root `dataset_description.json` are read.
- Other datatypes (meg, eeg, ieeg, beh, pet, perf, micr, motion, mrs, nirs) are not checked; physio and stim recordings are not checked.
- Only the entities sub, ses, task, acq, dir, run and echo; any other BIDS entity (ce, rec, mod, part, ...) is reported as `unknown-entity`.
- Only the suffixes listed per datatype; others, such as T2starw, are reported as `suffix`.
- Any listed entity may appear with any suffix; per-suffix entity rules beyond `task` for bold, sbref and events are not checked.
- README, participants.tsv and CHANGES are required here; BIDS 1.11.2 recommends the first two and makes CHANGES optional. All three are scored as study consistency (0.1.1). README.md, README.rst and README.txt are allowed but do not satisfy the README requirement.
- RQ-session, RQ-datatype and RQ-datatype-ses expect a regular study (every subject has every session and datatype folder seen); they are study-consistency checks, scored apart, and a study whose subjects legitimately differ will have findings there.
- Session-level files of datatypes outside the subset other than sidecars and tables (`*.json`, `*.tsv`), such as `*_physio.tsv.gz`, are reported `unexpected`.
- The License value is not checked against a list in v0.
- `.bidsignore` is not read.

## Phase 2, notebook 05, B3: the conformance report and drift (`recognizer/conformance.py`, `recognizer/drift.py`)

```
python -m recognizer.conformance OUTDIR              # writes OUTDIR/conformance.json and a "Conformance" section of OUTDIR/report.md
python -m recognizer.drift OLD_OUTDIR NEW_OUTDIR     # writes NEW_OUTDIR/drift.json (or --out) and a "Drift" section of NEW_OUTDIR/report.md
```
Both read only the outputs of a survey (`findings.jsonl`, `classes.json`), never the tree. Each replaces its own marked section of `report.md`, so
running them again changes no byte.

**`conformance.json`**: the profile, the score (conformant checked items / checked items), the checked items (entries, required paths, content
fields), the findings by kind and by kind and status, the not-checked files and roots, what content was read, and the conformance findings
(id, path, kind, status, rule, reason). The headline is `97% conformant; 12 findings` (the percentage is floored, so a tree with a finding never
shows 100%). It refuses a survey whose profile declares no conformance.

**`drift.json`**: the CONFORMANCE findings of the two surveys compared by `finding_id`: `new` (in NEW only), `resolved` (in OLD only) and `unchanged`
(in both; an unchanged id whose status or reason changed, such as a field that went from `invalid-value` to `missing-field`, is marked `changed` with
the old status), with counts. A missing file keeps its id, so it stays `unchanged` until it is put back. The two surveys must use the same profile id
and major version (otherwise the ids are not comparable and drift refuses). Headline: `3 new since last survey; 0 resolved; 0 unchanged`.

Results (tests, seeds 1-3, the builder-written specs `samples/specs/drift-a.yaml` (13 deviations) and `drift-b.yaml` (3)): two surveys of the same
tree have 0 new and 0 resolved and byte-identical outputs; clean to mutated gives `new` = exactly the truth set; mutated to fixed back gives
`resolved` = the same set, with the same ids. Where the survey has `by_category`, `conformance.json` carries it and the report section gives the
score per category.

## Phase 2, notebook 05, B4: the notebook (`coco-workbooks/7. layout-semantics/05 conformance-and-drift.ipynb`)

The Coco pattern, local only (decision 4(a)): generate a clean tree (seed 1, 6 subjects, 2 sessions), survey it (100% conformant; 0 findings),
inject `samples/specs/drift-a.yaml`, survey again (95% conformant; 13 findings; BIDS and study consistency scored apart), report drift (13 new since
last survey), answer the UC6 questions from the stored `conformance.json` and `drift.json`, check the answer against `truth.jsonl` (equal), fix the tree
back (13 resolved, same ids), and survey the ds000117 file list (reported, not scored). The Resource Explorer, Portal and Egeria cells are marked
"Phase 3 — not run" and do nothing. "Over the allowed count" is answered "not checked in v0": the profile has no count rules.

`tests/test_notebook05.py` runs the notebook's code cells top to bottom in a fresh interpreter with the network blocked (well under 2 minutes), and
checks that the outputs are cleared, that no absolute or local path is in it, that it imports only the standard library, PyYAML and this folder's
code, and that the Phase 3 cells are marked. It works from the notebook's own folder in a checkout; the work folder is a temporary folder, removed
at the end.

## Phase 2, notebook 04a, A0: a seeded CalculiX-shaped parametric-sweep generator (`samples/fea_sweep_gen.py`)

Command: `python samples/fea_sweep_gen.py --seed 1 --out OUT [--grid 4x5x3 | --large] [--ran-fraction 0.8] [--mutations SPEC.yaml]`. `OUT` must be
absent or empty.

It writes `OUT/study-<name>/` (the tree), `OUT/paths.tsv` (`path<TAB>size` of the study's files, sorted, paths starting with `study-<name>/`) and
`OUT/truth.jsonl` (one line per injected deviation: path, kind, status, class, the variant for a class that has variants, and the expected rule for
off-grammar-case-name; empty for a clean tree).
**The scanned root is `OUT`, the parent of the study folder**: the recognizer makes parts only below a component that is not the scanned root, and the
study is that component (approved by the Architect, 2026-11-27).

The tree models file NAME conventions only: CalculiX (`.inp` input deck, `.frd` results, `.dat` printed output, `.sta` step status, `.cvg`
convergence, `.msg` messages, `.12d` eigen data, `.rout` restart) and Gmsh (`.msh` meshes). Every file is a one-line placeholder; no deck, mesh,
result or example is copied and no tool is run (SOURCES.md). Per study: `README.md`, `sweep.yaml` (presence only, never read), `templates/base.inp`,
`materials/<material>.inp`, `mesh/<part>_<level>.msh`, one folder `cases/case_E<E>_t<t>_mesh-<level>/` per grid point (`job.inp` and `run.log`;
a case that ran also has `job.frd`, `job.dat`, `job.sta`, `job.cvg`, `job.msg`, and some `job.12d` and `job.rout`), `post/<case-id>/` for each case
that ran and `post/sweep-summary.csv`, `validation/rig-<id>/`, and junk to hide (`scratch/`, `job.inp.bak`, `README.md~`, `templates/base.inp~`).

The grid is `--grid ExTxM`: E moduli (integers, GPa), t thicknesses (`p` is the decimal point: `t2p0` = 2.0) and M mesh levels (the first M of
coarse, medium, fine). The default is 4x5x3 = 60 cases; `--large` is 10x20x3 = 600. `--ran-fraction` (default 0.8, rounded) of the cases ran. The
seed picks the grid values, the study name, parts and materials, which cases ran, and the mutation targets. The same seed, grid, fraction and spec
give a byte-identical tree and truth (tested).

A spec is `mutations:`, a list of `{class, variant?, count?}`, applied in a fixed class order. The closed list of 9 classes (kind/status as ruled
by the Architect, 2026-11-27):

| class | example | kind/status |
|---|---|---|
| missing-input-deck | a case that did not run has no `job.inp` | structure/missing (path `<case>/job.inp`) |
| results-without-deck | a case that ran has no `job.inp` | structure/missing (path `<case>/job.inp`; never the same case as the class above) |
| off-grammar-case-name, variants no-decimal, wrong-case, stray-suffix | `case_E210_t2_mesh-fine`, `Case_E210_t2p0_mesh-fine`, `case_E210_t2p0_final_v2` | naming/misnamed (a folder under `cases/` is a case); rule PG-case or PG-case-any, below |
| off-grid-value, variants E, t | `case_E999_...`, `case_E210_t9p9_...` | naming/off-grid |
| duplicate-combination, variants E, t | `case_E0210_...` beside `case_E210_...`, `t2p00` beside `t2p0` | structure/duplicate (path: the SECOND folder in sorted path order) |
| stray-deck | `cases/job_old.inp` at the level of the case folders | structure/unexpected |
| bad-mesh-level | `case_E210_t2p0_mesh-ultra`, in case names only (mesh is a grid axis) | naming/off-grid |
| unexpected-top-level-folder | `study-<name>/misc/` | structure/unexpected |
| orphan-post | `post/<case-id>/` whose case is gone | structure/unexpected ("no matching case") |

A mutation that renames or removes a case removes that case's `post/` folder too (except orphan-post), so each mutation is one deviation. Each
mutation uses its own case. off-grid and duplicate are found only against a declared grid (the profile instance, A2). A bad mesh level is never
injected into `mesh/` file names: those are not judged against the levels in 0.1.0.

**The expected rule of a misnamed case folder** is decided by one stated criterion, the same in the generator (`expected_case_rule`) and the engine:
the name has the case SHAPE (the last segment of the PG-case pattern with its literals compared ignoring case and each regex token relaxed to
one character or more: `case_E.+_t.+_mesh-.+`, any case) gives PG-case; any other folder name directly under `cases/` gives the catch-all
PG-case-any. So `case_E210_t2_mesh-fine` and `Case_E210_...` are PG-case, `case_E210_t2p0_final_v2` and `case_E210_t2p0_mesh-` are PG-case-any.

## Phase 2, notebook 04a, A1: the `fea-sweep` profile 0.1.0 and the parameter tokens on part findings (F1)

`profiles/fea-sweep.yaml` (extends `generic-relevance`) recognizes a CalculiX-shaped parametric sweep by file NAMES only (`sweep.yaml`, decks
and logs are never opened). The scanned root is the PARENT of `study-<name>/`. `tuned_on: "generated (fea_sweep_gen seeds 1-3)"`; no rule
names a real study.

- **One component, N parts.** The folder that holds `sweep.yaml` is ONE component, kind `simulation-sweep` (basis manifest: the file's presence,
  as for `pyproject.toml`). Every folder directly under its `cases/` is a part (`part_of` the sweep), kind `simulation-case`.
- **Supporting:** `templates/` and `materials/` (role source, kind `input`), `mesh/` (source, `mesh`), each case's `job.inp` (source,
  `input-deck`), `post/` (role generated with relevance supporting, kind `derived`), `validation/` (test, `validation-reference`), and the
  study's `README.md` and `sweep.yaml`.
- **Hidden (counted per rule in `classes.json`, not shown):** `.frd`, `.dat` and `.12d` in a case (generated, `solver-results`); `.rout` and
  `.rin` (generated, `solver-restart`); `.sta`, `.cvg` and `.msg` (runtime-output, `solver-status`); a case's `run.log` (runtime-output,
  `run-log`); `scratch/` (scratch); and `*.bak` and `*~` below the study (backup, files only).
- **Closed sets (conformance, names only):** the scanned root holds the study folder (AO-root); the study holds `README.md`, `sweep.yaml`,
  `cases/` and the supporting folders (AO-study); `cases/` holds case folders only (AO-cases; a FILE there, such as `job_old.inp`, is
  `structure`/`unexpected`); a case folder holds `job.inp` (AO-case; its hidden files are not judged). `templates/`, `materials/`, `mesh/`,
  `post/` and `validation/` are not closed sets in 0.1.0.
- **The case grammar** PG-case is `study-{study}/cases/case_E{E}_t{t}_mesh-{mesh}`: E `[0-9]+`, t `[0-9]+p[0-9]+` (`p` is the decimal point),
  mesh `[a-z]+`. The values allowed are the grid's, declared in the profile instance (A2), not in the profile.
- **The catch-all PG-case-any** is `study-{study}/cases/{case}` with the token regex `(?!)`. That regex never matches, so no folder ever conforms
  to PG-case-any; but the engine reports a folder that has the SHAPE of an allowed pattern as misnamed, and a regex token's shape is any text, so
  every folder under `cases/` that fails PG-case is `naming`/`misnamed`: cases/ holds only cases, so such a folder is a misnamed case. The rule
  is PG-case when the name has PG-case's shape (`case_E.+_t.+_mesh-.+`, any case) and PG-case-any otherwise; the generator's
  `expected_case_rule` states the same criterion (tested on both sides and on the boundary). It is a declared rule of this profile only.

**F1, tokens on part findings** (approved by the Architect, 2026-11-27). A COMPONENT finding whose folder a path_grammar pattern with `yields`
typed gets `yields` (the pattern's word, here `case`) and `tokens` (the raw name strings: `{"E": "210", "mesh": "fine", "study": "bracket",
"t": "2p0"}`; `t2p00` stays `2p00`). A folder that fails the grammar is still a part, without tokens. Nothing changes for a profile whose
`yields` patterns type no component folder (bids-dataset types subject folders, which are not components) or that has no `yields` (tested both
ways); the Phase 1 and NB05 outputs are byte-identical.

**Collapse (UC1), generic-relevance alone versus fea-sweep** (default grid 4x5x3; `--large` 10x20x3):

| tree | files | folders | generic-relevance: components, hidden files, unclassified | fea-sweep: components + parts, hidden files (bytes) |
|---|---:|---:|---|---|
| seed 1 | 559 | 116 | 0, 62 (11.1%), 88.9% | 1 + 60, 342 = 61.2% (61.4% of bytes) |
| seed 2 | 562 | 115 | 0, 62 (11.0%), 89.0% | 1 + 60, 348 = 61.9% (62.1%) |
| seed 3 | 560 | 115 | 0, 62 (11.1%), 88.9% | 1 + 60, 345 = 61.6% (61.8%) |
| seed 1 `--large` | 5,439 | 1,088 | 0, 602 (11.1%), 88.9% | 1 + 600, 3,386 = 62.3% (62.5%) |

generic-relevance hides only the `.log` and `.bak` files and names no component, so a reader sees 497 files in 116 folders; fea-sweep shows one
sweep of 60 cases and hides the solver output. Byte shares follow file shares because every generated file is a one-line placeholder. Token
extraction is 100% on clean names (every case of seeds 1-3 and the large grid; tested). Clean trees: 0 conformance findings, score 1.0.

**Known limits (0.1.0):**
- Mesh file names under `mesh/` are not checked against the declared levels (0.1.0); a bad mesh level is found in case names only.
- One solver's naming: other FEA tools (Code_Aster `.comm`/`.export`/`.med`, Abaqus `.odb`) need their own profile variants; they are not in 0.1.0.
- `templates/`, `materials/`, `mesh/`, `post/` and `validation/` are not closed sets; their file names are not judged.

## Phase 2, notebook 04a, A2: conformance and drift on the sweep (F2 to F6), and the profile instance

```
python -m recognizer.recognize OUT/paths.tsv --out SURVEY --profile fea-sweep --instance fea-sweep.instance.yaml
python -m recognizer.conformance SURVEY
python -m recognizer.drift OLD_SURVEY NEW_SURVEY
```

`fea-sweep` 0.1.0 adds, by names only:
- **RQ-case-deck**: every case folder holds `job.inp` (structure/missing at `<case>/job.inp`).
- **RQ-case-status**: a case that holds `job.frd` (it RAN) also holds `job.sta`.
- **ST-not-run**: a case without `job.frd` is counted as `not-run` in `classes.json` (`conformance.states`), with its path. It is a state, not a
  finding, and it is not in the score.
- **PG-post-case** with `match_of: PG-case`: a `post/<case-id>/` with no case of the same parameters is structure/unexpected, evidence "no matching
  case". `post/` holds the case folders and `sweep-summary.csv` (AO-post); a case's post folder holds `summary.csv` and `plot-*.png` (not checked).

**The profile instance** (`--instance FILE`): the grid comes from a small YAML that the notebook writes beside the profile, never from `sweep.yaml`
(never opened). Its keys are `instance_of` (the profile id), `id`, `grid` and an optional `evidence`; `grid` maps a path_grammar id to the values
each of its tokens may take, for example `{PG-case: {E: [70, 210], t: [2p0, 3p5], mesh: [coarse, medium, fine]}}`. It is read whole (at most
64 KiB) by PyYAML's safe loader, it is the ONLY content read, and it is listed in `content-reads.txt` (`instance: <file name>`) and in
`classes.json` (`conformance.instance`: id, file name, sha256, the grid). With no instance there is no grid check at all. Each typed folder of a
grid pattern is two checked items:
- **off-grid** (naming/off-grid, rule `<id>.off-grid`): a token value outside the declared grid. One finding per folder; its evidence names each
  such token and the grid, and `reason` lists the tokens. The mesh level is a grid axis like E and t.
- **duplicate** (structure/duplicate, rule `<id>.duplicate`): the second and later folders, in sorted path order, whose tokens equal an earlier
  folder's. Its evidence names the first folder.

Numbers are compared normalised: a value of digits with `p` as the decimal point, or a number in the instance, is a decimal, so `t2p00` == `t2p0`
== 2.0 and `E0210` == `E210`. Anything else is compared as a string.

**Engine features** (approved by the Architect, 2026-11-27; each is inert for a profile that does not use it, tested, and the Phase 1 and NB05
outputs are byte-identical):
- **F2**: a `required` item with `of` and `path` (and optionally `when_present`) asks that every folder typed by that pattern hold the file. Presence
  is tested on ALL listed names, hidden ones included (names only, nothing opened). When a profile declares such an item, folders that hold only
  hidden files (outside hidden subtrees such as `scratch/`) are typed too, so the missing deck of a case that holds only its (hidden) `run.log`
  is found. Hidden files are still never judged against a closed set, and part formation, relevance counts and shares do not change. A case
  folder whose files are all hidden is still a part; F2 types it, so its missing deck is reported (and its part finding carries its tokens).
- **F3**: `states: [{id, of, name, absent}]`, counted per typed folder.
- **F4**: `--instance` (above); the statuses `off-grid` (kind naming) and `duplicate` (kind structure) join the closed lists.
- **F5**: a path_grammar item may name `match_of: <path_grammar id>`; tokens the two patterns share are compared normalised.
- **F6**: when either survey has PART findings, `drift.json` has `parts: {new, resolved, unchanged}` by finding id, and the Drift section of
  `report.md` says so; otherwise the key is absent. Conformance drift is unchanged.

**Results** (tests; seeds 1-3; the builder-written specs `samples/specs/fea-a.yaml`, every class once, and `fea-b.yaml`, the other variants with
counts above one): clean trees have 0 conformance findings and score 1.0; clean to mutated gives `new` = exactly `truth.jsonl` by path, kind and
status (and rule for the misnamed cases), with nothing resolved. Drift (`samples/fea_sweep_gen.py`'s `evolve`: add 6 cases at a new modulus,
declared in the instance, remove 2, rename 1): 0 new and 0 resolved conformance findings; parts 7 new, 3 resolved, 57 unchanged. The rename is
one resolved and one new, because **finding ids are path-based** (`sha256(profile@major | rule | path)`): move detection is backlog. Two runs
give byte-identical outputs.

**Known limits (0.1.0):**
- Case state from names only: "ran" means `job.frd` exists. A run attempt that failed but wrote partial results is not told apart from a good
  one; that needs `.sta` content, a later decision (D2).
- A renamed case is one resolved part and one new part, not a move.
- The grid is checked per token; a grid that is not a full product (some combinations never planned) cannot be declared, and a grid point with no
  case is not reported.

## Phase 2, notebook 04a, A3: the notebook

`coco-workbooks/7. layout-semantics/04a simulation-case-layout.ipynb` generates a clean sweep (seed 1, 4x5x3), recognizes it with
`generic-relevance` alone (497 assets shown in 116 folders, no component) and with `fea-sweep` (1 sweep, 60 cases, 61% hidden output), prints a
parameter table from the case tokens, writes the profile instance in its work folder and checks conformance (100% conformant; 0 findings; 12
not-run), injects `samples/specs/fea-a.yaml` (10 new findings, equal to `truth.jsonl`), answers the E1 layout questions (which cases exist, which
ran, which are off-grid, where the results are) from the stored outputs, and reports drift after `evolve` (parts 7 new, 3 resolved). The Resource
Explorer, Portal, Egeria and lineage cells are marked "Phase 3/4 — not run". Outputs are cleared. `tests/test_notebook04a.py` runs the code cells
top to bottom with the network blocked and checks for cleared outputs, no absolute or local path, standard-library and PyYAML imports only, and
the marked Phase 3/4 cells.

**Terms** follow the Architect's glossary of simulation studies (2026-11-27): the **sweep** is the set of cases from one template over one declared
grid, ONE component (the folder `study-<name>/`); a **case** is ONE grid point, a part of the sweep and never the sweep; a **run** is one attempt
to execute a case; a **survey** is one snapshot, written once.

**Known limits of 0.1.0 (cases, run attempts and versions; brief Amendment 2):**
- One folder per case; "ran" means `job.frd` exists. A failed attempt is indistinguishable from a good one (names only).
- CalculiX writes `job.*` in place, so a re-run overwrites the previous attempt and is invisible. A copied attempt folder (`case_..._v2`,
  `_old`) is reported as a misnamed case, or as a duplicate when its parameters match.
- Survey outputs are immutable snapshots; drift compares two snapshots. Attempts are not sealed, and nothing checks that a finished result was
  left unchanged (UC14, not built).
- A renamed case is one resolved finding plus one new finding.
- Attempt folders, a current-attempt pointer, sealing and any read of `job.sta` are not built; they wait for Dan's decisions D1 and D2.

## Phase 1i (I1, I1-G, I1b, I2, I3, I4): internal test packages are not components; more test-folder names; a docs folder under src/ (`code-repo-conventions` 0.10.0, `code-repo` 0.5.0)

Cause (Dan's ruling 1): internal test projects outside a top-level test folder (private npm workspace packages, test-harness projects, unpublished Gradle test projects) were components.

- **I1 (i), manifest scope:** the `package.json` reader also records the top-level `private` field, as a boolean only (`true` exactly; the string `"true"`, `1`, `false` or no field are false). No other new field, and no new file is opened: the `package.json` files were already read, and `manifest-reads.txt` (the paths opened) is unchanged. `code-repo` 0.5.0 for the reader change.
- **I1 (ii), `R-ts-private-package`** (before `R-conv-node-src`, so before `R-comp-package-json` and `M-workspace-member`; the earlier convention rules keep precedence): a directory other than the repository root whose `package.json` has `"private": true` AND whose own name has a word, split at `-` and `_`, that is `test`, `tests` or `testing` (case-insensitive; I1b) is role `test-support`, kind `private-package`, basis `manifest-content`, and not a component, UNLESS a whole segment of its path (its own name included, case-insensitive) is `apps`, `app`, `applications`, `services`, `sites`, `website` or `web` (a private application in a monorepo stays a component). New match keys `manifest_private: true` (the directory's package.json was read and says private; never the root; without manifest reading it never matches), `not_path_segment: [names]` and (I1b) `name_word: [words]` (a word of the directory's own name, split at `-` and `_`, case-insensitive).
- **I1 (iii):** the rule is `file_scope: true`, so everything below such a directory keeps its file roles and is counted as before, also without a root component.
- **A private workspace root below the repository root** (a `package.json` that declares `workspaces`) stays `M-aggregator`, as before: it was not a component already, and its members are judged on their own.
- **I1-G, `R-fx-gradle-test-project`** (Dan's pick B, a structural test; after the test-folder and fixture rules, which keep precedence, and before `M-workspace-member` and `R-comp-*`): a Gradle project (a directory holding `build.gradle` or `build.gradle.kts`, not the repository root) is role `fixture`, kind `test-project`, not a component, when ALL of: (a) a word of its directory name split at `-` and `_` is `test`, `tests` or `testing` (case-insensitive: `x-codegen-test`, `x-protocol-test-codegen`, `test-x`); (b) it has NO `src/main` folder and no `src/<x>Main` folder (I1b: a child of `src` whose name ends in a capitalised `Main`, such as the Kotlin Multiplatform `commonMain` or `jvmMain`); (c) it holds at least one file or folder other than `build.gradle`, `build.gradle.kts`, `settings.gradle`, `settings.gradle.kts` and `gradle.properties`. A Gradle project nested anywhere below such a project is one too, whatever its name. Names and folder presence only; no build file is opened. New match key `test_project: {name_words, not_child_dir: {parent, regex}, other_than}` (I1b: `not_child_dir` is `{parent: src, regex: ['^main$', 'Main$']}`, a FOLDER below `src` whose name matches). `file_scope: true` (its files keep their roles).
- **Changed expectation:** the Phase 1e test of a declared Gradle project `x-test` with two sub-projects and no `src/main` now expects all three to be `R-fx-gradle-test-project` fixtures (they were components).
- **Unchanged:** a project that is only its build file(s) (a starter or a BOM); `x-test` with `src/main` (a published test library); `contest`, `attestation`, `latest-x`, `x-testkit`; a folder without its own Gradle build file; a top-level grouping test folder (the existing rules). `R-conv-node-src` is not changed: a `<top>/src` beside a private top-level `package.json` is still a source-root component (its `parent_not_role` names tooling only). Finding ids of unaffected components do not change (the major version is unchanged).
- **I1b (the Architect's ruling on the I4 fit):** the first I1 rule excluded every private package; on the spent and tune-set keys it removed private applications, documentation sites and UI packages that are real components. `R-ts-private-package` now also needs a test word in the directory's own name (the words of I1-G), and I1-G's clause (b) also counts a Kotlin Multiplatform main source set as shipped code.
- **Known limits:** a private internal package WITHOUT a test word in its name (a private example, model or fixture package under `private/`) stays a component; a private test-named package that is a real product outside the exempt folder names becomes test-support; an internal Gradle test-support library WITH `src/main` (for example `x-test-utils`) stays a component; a Gradle test project that holds only its build file stays a component (it cannot be told from a starter).

- **I2, more test-folder names (Dan's ruling 2):** the closed name list of `R-conv-tests` (a top-level test suite folder, one test-suite component) and, identically, the first segment list of `R-fx-test-project` (a manifest project below such a folder is a fixture) gain `testbed`, `testbeds`, `test-bed`, `test_bed`, `e2e`, `end-to-end`, `end2end`, `itest` and `itests` (case-insensitive, whole name or segment). No other names. A top-level `e2e/` with its own `package.json` is now the test-suite component (it was a `node-package` component).
- **Unchanged by I2:** `testbedding/`, `e2etools/`, `my-e2e/`, `e2e-utils/` (not whole names); `src/e2e` is not a top-level test suite (R-conv-tests is top level only), though a manifest project at or below `src/e2e` is a fixture by the segment rule. The two Phase 1d tests that pinned `testbed` and `e2e` as unmatched now leave them out. File roles are not changed by I2 (`F-test-dir` keeps test, tests and `__tests__`).
- **Known limit (I2):** the test-folder list is closed; other names (`qa/`, `compat/`) are not test suites.
- **I3, a documentation folder under the root project's `src/` (Dan's ruling 3), `R-conv-src-docs`** (after `R-conv-docs`): a directory whose path is exactly `src/docs` or `src/main/docs` (repository root only, not inside a sub-project) is role `component`, kind `documentation`, basis convention, with the SAME minimum-content test as `R-conv-docs` (a site or build configuration file directly in it or in a direct child folder, or at least 2 documentation files anywhere below it; names only). The component is that `docs` folder, not a child such as `guide/`. Its files keep their file roles (an `.adoc` under `src/` stays `F-source-folder`; I3 does not change the file-role layer).
- **Unchanged by I3:** `module/src/main/docs` and `module/src/docs` (inside a sub-project), `src/test/docs`, `src/main/other/docs`; a `src/main/docs` with a single documentation file and no configuration (minimum content).
- **Known limit (I3):** `src/docs` and `src/main/docs` are recognised at the repository root only.
**I4, re-score (a FIT, not a result; candidates / TP / labelled-FP / unlabelled; before = 60778014, the signed H3; after = TREE 9b0aff72, I1b on the I3 tree; the H3 harness, path lists and profiles; the CURRENT keys, the datahub key at its update that labels `smoke-test` a test project, Dan's ruling):** two spent repositories are added, smithy-typescript and micronaut-starter; both show the cases this phase addresses, so their rows are a fit. A first run with the I1 rules as first written (tree f98db290) lost 9 keyed components (private applications, documentation sites and UI packages on dagster, airbyte and datahub; a Kotlin Multiplatform test library on koject; datahub `smoke-test`, then keyed a component); I1b answers the first two, and Dan ruled on the third.

| repo (key) | list | before | after | changed candidates |
|---|---|---|---|---|
| smithy-typescript, spent (a fit) | all, top | 84/62/22/0, recall 0.98, precision 0.74 | 74/63/11/0, recall 1.00, precision 0.85 | `private/util-test` (I1, private and test-named), the Gradle codegen test projects `smithy-typescript-codegen-test` (and its two nested projects), `smithy-typescript-protocol-test-codegen` and `smithy-typescript-schema-ssdk-codegen-test` (I1-G), and the five `testbed/*` packages (I2: fixtures) removed; `testbed` (I2, a test suite) added |
| micronaut-starter, spent (a fit) | all, top | 10/9/1/0, recall 0.90; 9/9/0/0 | 11/10/1/0, recall 1.00; 10/10/0/0 | `src/main/docs` (I3) added |
| datahub (`code-repo-conventions`) | all | 79/65/9/5, precision 0.88 | 78/65/8/5, precision 0.89 | `smoke-test` (I1-G: a Gradle test project with no main source set) removed |
| datahub | top | 77/65/9/3 | 76/65/8/3 | the same |
| spring-boot, kafka, dagster, iceberg, fastapi, airbyte, mkdocs-material, motif, btorch, koject, intellij-platform-gradle-plugin, ideavim, test-retry-gradle-plugin, egeria-docs-v6, mkdocs-sample, trellis, superset, egeria-workspaces and egeria-python dogfoods | all, top | as in H3 | same | none |

No keyed component is lost on any repository, and recall drops nowhere; tune-set recall stays 1.00 (trellis, superset, datahub). The ten other private packages under smithy-typescript's `private/` (example, model and schema packages without a test word in their names) stay candidates, labelled FP: the I1b known limit. File roles change only on smithy-typescript: the 5 dotfiles of the `testbed/*` packages move from `config` (`F-config-component-dotfile`) to `other`, since those packages are now fixtures, which are not file-role scopes. Every other output is identical except the profile versions (0.10.0, `code-repo` 0.5.0) and the copied evidence text of the changed rules; finding ids are unchanged. Two runs of the new code give byte-identical outputs on all 22 repositories. The NB05 `bids-dataset` outputs (seeds 1 to 3 clean, drift-a and drift-b, and ds000117) are byte-identical with and without the Phase 1g, 1h and 1i profile and recognizer hunks applied to the NB05 head.
## Phase 1j (J0, J1, J2, J3): named lists; disabling and replacing inherited rules; overriding inherited lists; named settings (`code-repo-conventions` 0.11.0); per-setting key deltas; configuration provenance; finding ids from the defining profile

Basis: Dan's decisions D-J1 to D-J4 on user-configurable layout choices. J0 is the groundwork and changes no behaviour.

- **New top-level profile key `lists:`** (name -> a non-empty list of distinct non-empty strings; names are lowercase slugs). A rule's `match` refers to a list as `$name`, either as a whole value (`has_file: $manifest-files`) or as an element of a list (spliced in place), or as `{$name}` inside a regex, which becomes the list's items, regex-escaped, joined by `|` (`'(?i)^(?:{$test-folder-names})$|(?:_|-)tests$'`). File-role rules may refer to lists too.
- **Inheritance:** a profile sees the lists of the profiles it extends (they are loaded first); a list met twice through a diamond is one list. The loader rejects an unknown `$name`, an empty or malformed list, a list name defined twice in one profile (checked on the YAML before the mapping collapses it), a child that redefines an inherited list name (J2 adds explicit overrides), and two extended profiles that bring different items under one name.
- **`code-repo-conventions` names its closed lists:** `manifest-files` (every `has_file`, `groups_projects` and `group_segment_regex` manifest list), `test-folder-names` (R-conv-tests AND the first segment list of R-fx-test-project, so the two cannot drift; R-fx-test-project adds `fixture-folder-names`), `lint-config-dirs` and `lint-config-names` (R-conv-config-lint), `app-folders` (R-ts-private-package), `test-words` (R-ts-private-package and R-fx-gradle-test-project), `gradle-build-files` (R-fx-gradle-test-project clause (c)), and `docs-site-files` and `docs-extensions` (R-conv-docs and R-conv-src-docs). The items and their meaning are unchanged; in the two test-folder regexes the hyphens are now escaped and the fixture names follow the test names inside the anchored alternation, which matches the same names. No profile version changes (no effective rule changes); the recognizer gains the loader feature.
- **Proof:** every output of every repository of the Phase 1i I4r harness is byte-identical between the Phase 1i tree 51c9af3a and the J0 tree, in both runs; the NB05 `bids-dataset` outputs are byte-identical too.
- **J1, `disable:` and in-place replace (a loader feature; the recognizer is unchanged):** a profile may declare `disable: [rule-id, ...]`, which removes those INHERITED rules (dir rules or file-role rules), and may define a rule with an inherited rule's id, which REPLACES that rule at the inherited position, so the first-match order is kept; the child's other rules still come first. Each id must name a rule of an extended profile (else a ProfileError), an id may not be both disabled and redefined, and a replacement must stay in its layer (a rule replaces a rule, a file-role rule a file-role rule). The same id from two DIFFERENT extended profiles is still an error (a diamond still contributes one rule). The profile records `disabled`, `replaced` (carried through further `extends`) and `effective_order` (the ids of the effective rules, then the file-role rules); J5 writes them into the outputs.
- **Behaviour when a dependency is disabled:** `parent_not_role` names a ROLE, not a rule, so disabling a rule changes it only where that rule was the claim: disabling `R-conv-scripts` alone leaves `scripts-ts/package.json` a tooling package (`R-tool-package`) whose `src` is not a component; disabling both makes `scripts-ts` and its `src` components. A disabled rule that `manifest_reading` names (`docs_content_rule`, `site_output_rule`, `fallback_site_rule`, `submodule_rule`) switches that feature off (the reference is cleared) instead of failing to load.
- **Changed expectations:** the two loader tests that pinned "a child rule with a base rule's id is an error" now expect the replacement, and keep the error for the same id from two different extended profiles.
- **J2, list overrides (a loader feature):** a profile may change an INHERITED list with `lists: {name: {replace: [...]}}`, `{add: [...]}` or `{remove: [...]}` (exactly one operation per list). `add` appends new items (an item already in the list is an error), `remove` drops items (an item not in the list is an error); the result must be non-empty, strings, no `/`. Overriding a list no extended profile defines, or one this profile defines itself, is an error; a plain list under an inherited name is still rejected (J0), with a hint to use an override. **Every inherited rule that refers to an overridden list is recompiled with the new list**, so one override changes every rule that shares the list (adding `qa` to `test-folder-names` makes `qa/` a test suite AND the projects under it fixtures); the rule keeps its defining profile. Rules that do not refer to the list are untouched. The profile records `overridden` (carried through further `extends`); J5 writes it into the outputs. The shipped profiles override nothing.
- **J3, named settings (D-J1; `code-repo-conventions` 0.11.0, the only profile that declares settings):** `settings:` declares `name: {type: bool | int | list, default, doc}`; a profile that extends it may SET an inherited setting with `settings: {name: value}` (an undeclared name, a wrong type, or redeclaring an inherited setting is an error; a setting may not share a name with a list). A rule may carry `when: {setting: value}` and is active only when every one holds (inactive rules are kept, so a further profile can turn them back on). In a match, `$name` that is not a list is an int or list setting (`min_files: $docs-min-files`), and an element `{when: {setting: value}, item: x}` of a list is kept only while the settings hold. A rule that refers to a changed setting is recompiled, as for a list override. The profile records the declarations, the effective values and the names a profile SET (J5 writes them into the outputs).
- **The settings, defaults = Dan's rulings:** `scripts-are-tooling: true` (R-conv-scripts, and the scripts segments of R-tool-package, now their own regex in its segment list); `lint-config-is-tooling: true` (R-conv-config-lint); `docs-min-files: 2` (R-conv-docs and R-conv-src-docs); `private-test-packages-internal: true` (R-ts-private-package; package.json's `private` field is read unless BOTH settings that read it, this one and `private-config-packages-are-components` (Phase 1k K1), are off); `gradle-test-projects-internal: true` (R-fx-gradle-test-project); `src-docs-is-documentation: true` (R-conv-src-docs); `private-config-packages-are-components: true` (R-conv-private-config-package, Phase 1k K1; off is the behaviour before K1). `test-folder-names` is a list (J2), not a switch. **Fixed, never settings:** R-tool-package's tooling principle (tools, CI folders), the test-project principle rules, the names-only promise and the manifest-reading scope.
- **Narrow only (D-J4):** a setting may declare `reads: [reader.field]`, naming only fields a setting is allowed to switch off (today `package-json.private`), only on a bool whose default is true; turning it off removes the field from what is extracted (the same files are opened; the value is never taken). `manifest_reading` may not refer to a list or a setting, so no list, override or setting can add a reader, a field or a content read; the loader rejects every attempt (tests). **J3b, overlays may not widen reading (the Architect's ruling):** a profile loaded from the package's own `profiles/` folder is SHIPPED; a profile loaded from any other file (a `--profiles-dir`, a path, a byte-identical copy of a shipped profile placed elsewhere, or a profile built in code) is an OVERLAY. For any profile with an overlay in its chain, the effective readers must be a subset of those the shipped profiles of the chain declare (so the manifest names, fields and content reads too), no field the shipped chain skips may be read again, and the caps may only get tighter; otherwise a ProfileError naming D-J4. Shipped profiles that add readers to their bases (docs-site, code-repo, workspace-repo) load as before. An overlay folder may extend a shipped profile without a copy (`extends` falls back to the shipped folder). Every profile records `shipped` and `chain_shipped` ((profile id, shipped) for the whole chain); J5 writes them into the outputs. Tests that used to copy the shipped profiles into a temporary folder to compose them now extend them in place.
- **Defaults:** every output is identical to J2 apart from the `code-repo-conventions` version (0.11.0) where it is copied (findings, `classes.json`, the report header).
- **J4, per-setting key deltas, scorer side (D-J2): `scoring/effective_key.py`.** One key per repository. A key may say `assumes: {setting: value}` (the settings its labels rely on; any setting not named is assumed at its shipped default) and carry `when:` blocks, each `{when: {setting: value, ...}, components_add, components_remove, excluded_add, excluded_remove}` (entries as in `components` and `excluded`: a path, or a mapping with `path`; removes name paths). `effective_key(key, run_settings, defaults=..., governed=..., findings=...)` returns the effective key for a run: at the assumed settings the key is unchanged; otherwise every block whose settings all hold in the run is applied in key order. A setting where the run differs from the assumption and that no applied block names is UNSCOREABLE: the result lists it with the paths of the run's findings whose rule it governs (`governed_rules(profile)`: rules with a `when:` on it, or whose match refers to it), so the scorer reports them instead of scoring silently. The library validates the key (unknown settings, wrong types, a block that would apply at the assumed settings, a remove of a path that is not there, an add of one that is) and opens only a run's findings; it reads no real key (tests use synthetic keys). The Architect adopts it into the corpus scorer separately.
- **J5, provenance of the configuration:** `classes.json` gains a `configuration` block and `report.md` a "Configuration" section (`recognizer/configuration.py`): the profile chain with each profile's id, version and whether it is shipped, an overlay or a composition made in code; every setting with its value, its default and whether it is the default; the settings a profile SET; the disabled and replaced rule ids and the overridden lists (every one listed, so an accidental same-id rule is visible); the overlay profiles; `default_configuration`; and `config_sha256`, the sha256 of the canonical effective configuration (the chain with versions, the settings, the lists, every effective rule as compiled, the structural rules, the grammars and what is read; documentation text such as evidence and tuned_on is not part of it). A run that is not the default configuration says in its report that only the default configuration is held-out-confirmed. Nothing else in any output changes.
- **Configuration drift (`recognizer/config_drift.py`):** `compare(old, new)` reports **CONFIGURATION CHANGED** (with the differing settings, rules, lists, overlays or chain) when the two surveys' `config_sha256` differ, instead of comparing findings; with the same configuration it compares findings by finding id; a survey from before J5 is **CONFIGURATION UNRECORDED**. `config_change(old, new)` is the check any drift report runs first (the Phase 2 drift report, when the branches meet). CLI: `python -m recognizer.config_drift OLD NEW`.
- **Sample:** `profiles/samples/user-preferences-example.yaml`, an overlay of `code-repo-conventions` with `scripts-are-tooling: false`, `lint-config-is-tooling: false` and `docs-min-files: 1`.

- **J6, finding ids from the defining profile (D-J3):** `finding_id = sha256(<defining profile id>@<its major> | rule | path)`, where the defining profile is the one whose file defines the rule (an in-place replacement defines it anew in the overlay; a structural rule records the profile that declares it). Composed profile ids no longer enter the hash, so a rule keeps its id whichever profile or composition runs it: an overlay that changes nothing keeps every id, and one that replaces a rule changes only that rule's ids. **This changes ids in existing outputs** (every finding of a rule defined outside the run's own profile; every finding of a composed run); nothing else changes. See `RE-BASELINE-J6.md`: Phase 2 drift baselines (NB05, 04a) need a new survey after J6, and drift across the J6 boundary is not meaningful.

### Making different choices

The shipped profiles' choices are **Dan's rulings**, and **only the default configuration is held-out-confirmed**: the confirming runs (Phase 1 I5 and its successors) use the defaults, so a survey with any other configuration is a survey of a different, unconfirmed classifier, and its report says so (NON-DEFAULT CONFIGURATION).

To make different choices, write an OVERLAY: a profile in your own folder (or anywhere outside the package's `profiles/` folder) that `extends` a shipped profile and changes only what it must, and pass it with `--profile path/to/mine.yaml` (an overlay extends shipped profiles in place; it needs no copies). An overlay may:
- **set a setting** (`settings: {scripts-are-tooling: false}`; the settings and their documentation are declared in `code-repo-conventions.yaml`);
- **override a named list** (`lists: {test-folder-names: {add: [qa]}}`, or `replace` / `remove`); every rule that shares the list follows;
- **disable a rule** (`disable: [R-conv-requirements]`) or **replace one** by defining a rule with its id (it keeps the inherited rule's place in the first-match order);
- add rules of its own (checked before the inherited ones).

An overlay can NARROW what is read, never widen it (D-J4): it cannot add a reader, a manifest field or a content read, or loosen a cap, and the loader rejects a profile that tries; package.json's `private` field stops being read only when BOTH settings that read it, `private-test-packages-internal` and `private-config-packages-are-components`, are off; turning off just one leaves the field read for the other's rule. The `_shipped` argument of `parse_profile` is a private in-process hook: trusted code in the same process may assert that an in-memory profile is shipped; the command line never sets it, so D-J4 applies to everything a user passes on the command line.

Every survey records its configuration; compare surveys with `recognizer.config_drift`, which reports a configuration change rather than drift. The configuration hash (`config_sha256`) takes the grammar lists (`path_grammar`, `name_grammar`, and `required`, `allowed_only`, `content_checks` and 04a's `states` when a profile has them) by their semantic fields only (G-FIX): an evidence, `tuned_on` or defining-profile change does not move it, and a change to a pattern, a token, an entry, a check or a state does. A profile without those lists keeps its hash. Keys follow the same scheme: a key states the settings its labels assume and carries `when:` deltas for other settings (`scoring/effective_key.py`); a run whose settings no delta covers is UNSCOREABLE for the paths those settings govern.

**Known limits:** only the default configuration is held-out-confirmed; a run with non-default settings says so in its report. A user overlay that replaces rules will make its own findings' ids differ from the defaults (by design, after J6).
## Phase 1k (K1, K2): a private config-only package is a shared-configuration component (`code-repo-conventions` 0.12.0)

Basis: Dan's decision 1 (STRUCTURAL TEST): a private package whose files are only configuration (eslint, tsconfig, prettier and the like) is a shared-configuration component. In the Phase 1i I5 run, two private configuration packages became candidates after the I1b narrowing while that run's key labelled them tooling; decision 1 settles that such packages are components.

- **K1, `R-conv-private-config-package`** (directly before `R-ts-private-package`; every earlier rule keeps precedence): a directory other than the repository root whose `package.json` has `"private": true` is role `component`, kind `shared-configuration`, basis `manifest-content`, when (b) EVERY file anywhere below it is, by file NAME only (case-insensitive), configuration or package housekeeping, and (c) at least one file is configuration. Its files keep their file roles.
  - **Configuration** is a name on the new closed list `shared-config-files` (`tsconfig*.json`, `jsconfig*.json`, `.eslintrc*`, `eslint.config.*`, `.eslintignore`, `.prettierrc*`, `prettier.config.*`, `.prettierignore`, `.stylelintrc*`, `stylelint.config.*`, `babel.config.*`, `.babelrc*`, `jest.config.*`, `jest.preset.*`, `vitest.config.*`, `biome.json`, `biome.jsonc`, `tslint.json`, `.editorconfig`, `commitlint.config.*`, `.commitlintrc*`, `lint-staged.config.*`, `.lintstagedrc*`, `.markdownlint*`, `postcss.config.*`, `tailwind.config.*`) or on the existing `lint-config-names`.
  - **`index.js`, `index.cjs`, `index.mjs` and `index.json`** directly in the package folder are configuration only (i) beside another configuration file, or (ii) when the folder name has a config word (below).
  - **Housekeeping:** `package.json`, `README*`, `LICENSE*`, `CHANGELOG*`, `.npmignore`, `.gitignore` and `.npmrc`. These are allowed, but are not configuration.
  - **(b2), config-word packages (the Architect's ruling W-K1):** a config word is a WORD of the package folder's own name, split at `-` and `_`, case-insensitive, and never a substring. The words are `config`, `configs`, `eslint`, `prettier`, `tsconfig`, `stylelint`, `babel`, `jest`, `vitest`, `lint`, `tailwind`, `postcss` and `commitlint`. When the name has one, its files ending `.json`, `.jsonc`, `.js`, `.cjs`, `.mjs`, `.ts`, `.cts`, `.mts` (so `.d.ts` too), `.yaml` or `.yml` also count as configuration, and any one of them meets (c). The package is NOT claimed if a file lies below a `src`, `test`, `tests` or `__tests__` folder of it.
  - **Examples:** `eslint-config-acme/` holding `package.json` and `index.js` is claimed; `utils/` with the same files is not. `config-typescript/` with preset JSON files and a README is claimed. `splinter-presets/` is not, since a word must match whole.
- **The match key `config_package`** (`names`, `housekeeping`, `index`, `words`, `word_extensions`, `word_exclude_segments`) is new; the rule names `$shared-config-files` and `$lint-config-names` in it. No new manifest field, file or content is read: the rule uses the `private` field that Phase 1i already reads (D-J4), and `manifest-reads.txt` is unchanged.
- **The setting `private-config-packages-are-components: true`** (J3 style; off is the behaviour before K1) declares `reads: [package-json.private]`, as `private-test-packages-internal` does. The loader now skips a field only when EVERY setting that reads it is off, so turning off one of the two leaves the other's rule working. `shared-config-files` can be overridden like any other named list (J2).
- **K2, re-score (a FIT, not a result):** the Phase 1i I4r harness on the same 22 repositories, comparing odpi/main 973030de with the signed K1 71575ab8, with the CURRENT keys.
  - **Keyed components:** none lost and none gained on any repository; every score line is unchanged, and K1 claims nothing on the tune set.
  - **What changed:** `findings.jsonl` changes only by the `code-repo-conventions` version, where a run copies it (trellis and datahub). `classes.json` and `report.md` change only by the version, `config_sha256` and the Configuration section (the new setting); a per-line check confirmed it.
  - **Repeat runs:** two runs of the new code are byte-identical on every repository.
  - **NB05 and 04a:** the `bids-dataset` and `fea-sweep` outputs are unchanged, `config_sha256` included (they extend `generic-relevance`, not `code-repo-conventions`).
- **Known limits (K1):**
  - A private config package that also ships code (a `src` folder, a plugin implementation, any file that is neither configuration nor housekeeping) is not claimed; the earlier rules apply to it as before.
  - Detection is by file NAME only; no configuration file's content is ever read.
  - (b2) works from the folder name and the file extension only. A config-word package's `.json`, `.js`, `.ts` and `.yaml` files count as configuration without being read, and a `src`, `test`, `tests` or `__tests__` folder below the package excludes it.
  - The `src`/`test`/`tests`/`__tests__` exclusion applies ONLY under (b2). A package without a config word in its folder name is judged by the names of its files alone, so a configuration-named file in a subfolder still counts.
  - `index.*` counts only directly in the package folder. Without a config word, an `index.js` deeper down is neither configuration nor housekeeping, and it disqualifies the package.
  - K1 never overrides an earlier rule. A private config package under `tooling/` stays tooling (by `R-tool-package`'s fixed principle), and a top-level `config/` or `configs/` folder stays `R-conv-config`'s.
  - package.json's `private` field stops being read only when BOTH `private-test-packages-internal` and `private-config-packages-are-components` are off.
  - The lists and words are closed; a config tool outside them is not recognized.
## Decisions made so far (for review)

1. `vendored` (installed packages) and `generated` (build output, tool caches) are separate roles; both are hidden. `.cache` is `generated`.
2. The worktree-copy name rule is `basis: judgement`, `confidence: low`, in its own profile, composed last. `*-vocab[0-9]*` is the glob form of
   the census regex `.*-vocab\d+$` (it also matches `x-vocab1a`; no such folder exists in egeria-v6). A duplicate-tree test is backlog.
3. Findings are per (rule, directory) with files and bytes; `--per-file` restores the per-file view. For egeria-v6 that is 619,607 findings
   (331 MB) instead of 1,259,309 per-file ones: only about half, because egeria-v6 holds roughly one event or log file per directory, so a
   (rule, directory) finding is not much smaller than a per-file one there. Subtree rules (node_modules, .git) are already one finding each.
4. `components.txt` lists the top-level components (the root as `.`, nested manifest directories); `components-all.txt` adds the parts.
5. Sizes are optional in the list; without them bytes are 0.
6. One `unclassified` class (148,776 files in egeria-v6); a residual-primary class only if a rule says so.
7. Parts belong to manifest components only (M2).

## Open points

1. Findings volume on a runtime-output-heavy tree (decision 3): accepted as is; counts per rule, role and relevance are in `classes.json`.
2. The duplicate-tree test for worktree copies (backlog, M2+).
3. NB05's grammar lists (`required`, `allowed_only`, the path and name grammars, and 04a's `states`) and Phase 1j's `$name` lists, settings and `disable`: whether the grammar lists also take part in that machinery is not decided. The merge of main into the NB05 branch keeps NB05's behaviour as it was; conformance finding ids use the grammar rule's defining profile (J6; a 04a grid finding, whose rule comes from the profile instance, keeps the run profile), and drift reports a configuration change first (J5).

No Egeria type or API is used or invented; no key was opened for M0, and in M1 only the three tune-set keys were used (via the scorer);
the two held-out keys and repositories were not touched.

M5 (Phase 1b): no held-out key or repository was opened or run (the tune set is trellis, datahub, superset, the mkdocs sample and the egeria-v6 list); the tune-set answer keys were used only through the scorer, to check that the component scores did not move.

M6: manifests were read only from the three tune-set repositories (by commit, through the git object database) and from synthetic files in tests; no held-out repository, tree or key was listed, opened or run.

M7: `mkdocs.yml` was read only in the mkdocs tutorial sample and in synthetic tests; the trellis docs run read nothing. No held-out repository, tree or key was listed, opened or run.

M5b: no repository was read; the egeria-v6 list is names and sizes only (its `.gitmodules` question is therefore a names check); nothing under the held-out trees or keys was listed, opened or run.

M5c: names and sizes only; nothing under the held-out trees or keys was listed, opened or run.

N1: composition tested on the three tune-set repositories and synthetic trees only; no held-out tree or key was listed, opened or run.

N2: synthetic settings files and the three tune-set repositories only; no held-out tree or key was opened.

N3: the tune-set repositories and synthetic trees only; no held-out tree or key was listed, opened or run.

N4: the mkdocs tutorial sample and the trellis tree only; no held-out tree or key was opened.

N5: synthetic trees and the mkdocs tutorial sample; no held-out tree or key was opened.

N6: the workspaces and egeria-python dogfood trees by git object database only (not held out); synthetic tests; no held-out tree or key was opened.

Phase 1d: the kafka tree (spent) was listed by names and read for settings.gradle through the git object database as a fit; no unspent held-out tree or key was opened.

Phase 1f: synthetic trees for F1; for F2 the spent spring-boot and kafka trees, the tune set and the two dogfood trees were read by names and through the git object database (the E2 path lists and commits) and scored only through the scorer; no unspent held-out tree or key was listed, opened or run.

Phase 1g: synthetic trees for G1 and G2; for G3 the spent repositories named in the Architect's scope, the tune set and the two dogfood trees were listed by names with `gitlist.py` and read through the git object database, and scored only through the scorer; no unspent held-out tree or key was listed, opened or run.

Phase 1h: synthetic trees for H1 and H2; for H3 the repositories of G3 plus the spent ideavim and test-retry-gradle-plugin trees, listed by names with `gitlist.py` and read through the git object database, and scored only through the scorer against the current keys; no unspent held-out tree or key was listed, opened or run.
Phase 1i: synthetic trees for I1, I1-G, I1b, I2 and I3; for I4 the repositories of H3 plus the spent smithy-typescript and micronaut-starter trees, listed by names with `gitlist.py` and read through the git object database, and scored only through the scorer against the current keys; no unspent held-out tree or key was listed, opened or run.
Phase 1j: synthetic profiles, trees and keys for J0 to J6; the byte-identity runs use the Phase 1i I4r repositories, lists and keys, read through the git object database; no unspent held-out tree or key was listed, opened or run.
