<!-- SPDX-License-Identifier: CC-BY-4.0 -->
<!-- Copyright Contributors to the Egeria project. -->

# Every field in a layout

This page lists what can go in a layout file: what each field means, whether you need it, and what may go in it. To learn how
to write a layout, start with [Describe and check your own folder layout](your-own-layouts.md). The examples here are from the
river layout on that page.

It describes `schema_version: 1`, as pyegeria 6.3.19 reads it.

## Three things to know first

- **A misspelled field is an error.** So is a field in the wrong place, or a value that isn't one of those listed. Resource
  Explorer shows the layout as **cannot be chosen** and gives the reason.
- **Order rarely matters.** You can put the fields, the folder patterns, the required items and the names in a list in any
  order, and the same problems are found. It matters in these places:
  - `rules` and `file_roles`, which are for recognition: the first rule that fits is used.
  - `extends`: the recognition rules of the first layout listed are tried first.
  - `entities`, in a file name pattern: a name must use them in that order.
  - `allowed_only`, a little: if two items cover the same folder, an unexpected file is reported under the first one.
- **Each `id` is used once in a file**, and an extension can't use the id of a check that its base has.

## At the top of the file

| Field | Needed? | What it means | What may go in it |
|---|---|---|---|
| `schema_version` | No, but keep it | Which form of the file format this is | `1`. If you leave it out, it is read as 1 |
| `profile_id` | **Yes** | The layout's name | Lower-case letters, digits, `.`, `_` and `-`, starting with a letter or digit. The file has the same name: `river-watch` is in `river-watch.yaml`. No other layout may have it |
| `version` | **Yes** | The version of this layout | Three numbers with dots, in quotes: `"0.1.0"`. Not `0.1`. Use a new one each time you publish a change |
| `status` | **Yes** | How settled the layout is. A note for readers: it doesn't change the check | `proposed`, `confirmed` or `retired` |
| `applies_to` | **Yes** | What sort of thing it describes. Used only to rank suggestions | `any`, `code-repo`, `docs-site` or `workspace-of-repos`. For your own folders, use `any` |
| `description` | No | One line that says what it is for | Any text. Empty if you leave it out |
| `extends` | No | The layouts this one builds on | A list of `profile_id`s: `[river-watch]` |
| `roles` | **Yes** | For recognition only | Copy `[component]` |
| `relevance` | **Yes** | For recognition only | Copy `{primary: [component], supporting: [], hidden: []}` |
| `rules` | **Yes** | For recognition only | Copy `[]`, an empty list |
| `path_grammar` | To check folders below the top | The kinds of folder, and how each is named | A list. See **Folder patterns** |
| `allowed_only` | To report what shouldn't be there | What each kind of folder may hold | A list. See **What is allowed** |
| `required` | To report what is missing | What must be there | A list. See **What is required** |
| `name_grammar` | No | How file names are made up, when a wildcard isn't enough | A list. See **File name patterns** |
| `states` | No | Folders to count, such as visits with no notes yet | A list. See **States** |

A layout with neither `allowed_only` nor `required` checks nothing: it is **recognised only**.

## In every item

Each item in `path_grammar`, `allowed_only`, `required`, `name_grammar` and `states` has these. Apart from `id`, they are
notes for
whoever reads the file later, and don't change the check.

| Field | Needed? | What it means | What may go in it |
|---|---|---|---|
| `id` | **Yes** | The item's own name | Letters, digits, `.`, `_` and `-`, starting with a letter or digit. `PG-`, `AO-` and `RQ-` are only a habit |
| `basis` | **Yes** | What the rule rests on | `convention`: a team's habit or a standard. `judgement`: somebody's opinion. `manifest` or `manifest-content`: a file that lists or describes the contents |
| `confidence` | **Yes** | How sure you are | `high`, `medium` or `low` |
| `evidence` | **Yes** | Why, in your own words | Any text, but not empty |
| `tuned_on` | No | The sets of folders you tried the rule on | A list of names |

## Folder patterns

`path_grammar` has one item for each kind of folder.

| Field | Needed? | What it means | What may go in it |
|---|---|---|---|
| `pattern` | **Yes** | The folder's path from the top folder down | Folder names with `/` between them, and tokens in braces: `site={site}/visit={date}`. No `/` at the start or end. Each token once |
| `tokens` | **Yes** | A rule for each token in the pattern | Each token in the pattern, with `regex` or `values`. If there are no tokens, `{}` |
| `yields` | No | What such a folder is, in a word | A name, such as `visit`. It is published to Egeria |
| `match_of` | No | Each of these folders needs a partner: a folder of another pattern with the same token values | The `id` of the other pattern, which must share a token. Resource Explorer checks this. Egeria doesn't, and the list of what Egeria will not check says so before you publish |

For each token, use one of these:

| Field | What it means | What may go in it |
|---|---|---|
| `regex` | What the value looks like | A regular expression that fits the whole value. The guide has a table of rules to copy |
| `values` | The only values allowed | A list of different words, without `/` |

```yaml
path_grammar:
  - id: PG-season
    pattern: "season={season}"
    tokens: {season: {values: [spring, summer, autumn, winter]}}
    basis: convention
    confidence: high
    evidence: "one folder for each season"
```

Put quotes around a value that YAML would read as something other than text: a number, a date, `yes`, `no`, `true` or `false`.

## What is allowed

`allowed_only` says what may be in a kind of folder. Anything else there is reported. A folder that no item covers isn't
checked.

| Field | Needed? | What it means | What may go in it |
|---|---|---|---|
| `under` | **Yes** | Which folders the item is about | `"."` for the top folder, the `id` of a folder pattern, or a list of these |
| `dirs` | One of these three | The folders allowed there | A list of folder pattern `id`s, not folder names |
| `files` | One of these three | The files allowed there | A list of names, or names with wildcards: `*` is any run of characters, `?` any one, `[ab]` either `a` or `b`. No `/` |
| `name_grammar` | One of these three | The file name patterns allowed there | A list of their `id`s |
| `not_checked` | No | Files and folders that may be there and aren't judged. Nothing inside such a folder is judged either | A list of names, with wildcards if you like: `["*.tmp", ".*"]` |

An item needs at least one of `dirs`, `files` and `name_grammar`. If two items cover the same folder, it may hold what either of
them allows.

```yaml
allowed_only:
  - id: AO-visit
    under: [PG-visit]
    dirs: [PG-photos]
    files: [readings.csv, notes.md, "photo?.jpg"]
    not_checked: ["*.tmp", ".*"]
    basis: convention
    confidence: high
    evidence: "a visit holds its readings, notes and photos"
```

`.*` stands for the hidden files, whose names start with a dot. Resource Explorer reports them unless you allow them or list
them
here. Egeria doesn't look at them.

## What is required

`required` says what must be there. Every item has one of these forms:

| To say | Write |
|---|---|
| This must be in the top folder | `path: sites.csv` |
| This must be in every folder of a kind | `of: PG-visit` and `path: readings.csv` |
| Every site must have the same visits as the others | `of: PG-visit` and `for_each: [site]` |

| Field | Needed? | What it means | What may go in it |
|---|---|---|---|
| `path` | Yes, unless you use `for_each` | The file or folder that must be there | Its exact name, or a path below that folder. No wildcards or tokens. Egeria can't check one with a `/` in it |
| `of` | For the last two forms | Which kind of folder | The `id` of a folder pattern |
| `for_each` | For the last form | The tokens to compare by | A list of tokens in that pattern. Use it instead of `path`. Egeria can't always check it: Resource Explorer says so before you publish |
| `when_present` | No | Require it only if this is also in the folder | An exact name or path. Only with `of` and `path` |
| `when_absent` | No | Require it only if nothing like this is in the folder | A name, with wildcards if you like, or a list of them. Only with `of` and `path` |
| `category` | No | Which count it goes in | `standard`, the default, or `study-consistency`: a folder that others like it have |

If a folder has a list of what is allowed, a required file or folder must be in that list too. Otherwise pyegeria reports it as
unexpected.

If `path` names a folder, add a folder pattern for it under `path_grammar`. Without one, and if no list says what the name is, the
published layout asks Egeria for a file with that name, and Egeria reports the folder as missing.

This one says that every visit needs its readings, unless it was cancelled:

```yaml
required:
  - id: RQ-readings
    of: PG-visit
    path: readings.csv
    when_absent: cancelled.txt
    basis: convention
    confidence: high
    evidence: "every visit has its readings, unless it was cancelled"
```

To use it, add `cancelled.txt` to the `files` of a visit too.

## File name patterns

Most layouts don't need this. Use `name_grammar` when file names are built from parts, such as
`site-heron-bend_run-1_level.csv`.
That name has two **entities** (`site-heron-bend` and `run-1`), an ending (`level`) and an extension (`.csv`). Between the parts
there is always a `_`, and between an entity's key and its value a `-`. A name has at least one entity.

| Field | Needed? | What it means | What may go in it |
|---|---|---|---|
| `entities` | **Yes** | The parts, **in the order they must come** | A list. Each has a `key`, and may have the fields below |
| `label` | **Yes** | The rule for an entity's value | A regular expression |
| `suffixes` | **Yes** | The endings allowed | A list of words of letters and digits. If they depend on a folder's token, `{by_token: site, values: {heron-bend: [level]}}` |
| `extensions` | **Yes** | The extensions allowed | `{default: [".csv"], by_suffix: {}}`. Each starts with a dot and has no `_` or `/`. In `by_suffix` you can give an ending extensions of its own: `{flow: [".txt"]}` |

A short list, `extensions: [".csv"]`, means the same as `{default: [".csv"], by_suffix: {}}`.

For each entity:

| Field | Needed? | What it means | What may go in it |
|---|---|---|---|
| `key` | **Yes** | The word before the `-` | Letters and digits |
| `label` | No | A rule for this entity only | A regular expression. The default is the `label` of the whole pattern |
| `token` | No | The value must be the same as this token of the folder the file is in. The entity is then needed in every name | The name of a token |
| `required_for` | No | The endings that need this entity | A list of endings |

An entity with neither `token` nor `required_for` can be left out of a name.

```yaml
name_grammar:
  - id: NG-reading
    label: "[a-z0-9-]+"
    entities:
      - {key: site, token: site}
      - {key: run, label: "[0-9]+", required_for: [flow]}
    suffixes: [level, flow]
    extensions: {default: [".csv"], by_suffix: {}}
    basis: convention
    confidence: high
    evidence: "readings are named by site, run and what was measured"
```

List `NG-reading` in the `name_grammar` of an `allowed_only` item to use it. In a visit to the site `heron-bend`:

| File name | Result |
|---|---|
| `site-heron-bend_level.csv` | Fits. `run` isn't needed for `level` |
| `site-heron-bend_run-1_flow.csv` | Fits |
| `site-heron-bend_flow.csv` | Misnamed: `flow` needs a `run` |
| `run-1_site-heron-bend_flow.csv` | Misnamed: wrong order |
| `site-otter-pool_level.csv` | Misnamed: another site |

## States

`states` counts folders that don't have a file yet. It is never a problem, and it doesn't change the score. Egeria doesn't get
it.

| Field | Needed? | What it means | What may go in it |
|---|---|---|---|
| `of` | **Yes** | Which kind of folder to count | The `id` of a folder pattern |
| `name` | **Yes** | What to call the count | Any text, such as `no notes yet` |
| `absent` | **Yes** | Count the folders where this isn't there | An exact name, or a path below that folder |

## Fields for recognition

The layouts that come with pyegeria also use these, to say what a folder is and what to hide. A layout that only checks folders
doesn't need them, and they aren't published as checks:

- `rules` and `file_roles`: what a folder or file is, from its name. The first rule that fits is used.
- `roles` and `relevance`: the kinds of thing those rules can name, and which to show first or hide.
- `manifest_reading` and `structural_rules`: what to learn from files such as `package.json`.
- `lists` and `settings`: names and switches that those rules share.
- `disable`: recognition rules of a base to switch off. It can't switch off a check.

One field, `content_checks`, looks inside a file. Only the BIDS layout can use it.

To see how recognition works, read
[Layout recognition](https://github.com/odpi/egeria-python/blob/main/docs/layout-recognition.md).

## See also

- [Describe and check your own folder layout](your-own-layouts.md)
- [Layout standards and formats](layout-standards.md)
