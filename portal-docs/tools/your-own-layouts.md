<!-- SPDX-License-Identifier: CC-BY-4.0 -->
<!-- Copyright Contributors to the Egeria project. -->

# Describe and check your own folder layout

If your team keeps its folders in a set way, you can write that down as a **layout**. Resource Explorer can then check folders
against it, and Egeria's folder survey can check them too.

**Who this page is for.** Anyone who looks after a team's folders. You need to be able to edit a text file. You don't need to
have written YAML (the plain text format that layouts use) or a regular expression before: copy the example, change it a
little, and check it. An administrator helps once, to tell Resource Explorer where your layouts are.

**What does the work.** *Resource Explorer* looks at the names in your folders and shows what doesn't fit a layout. *Egeria* is
your organisation's catalog. If you send it a layout (that is, *publish* the layout), it can check your folders itself, with
its *folder survey*. Both use layouts through *pyegeria*, a library that comes with some layouts of its own.

You need pyegeria 6.3.19 or later, and Egeria 6.4 to publish a layout. It works for folders on a file system, a mount or a
copy, and in an S3 object store. Databases have no folder layout, and code repositories, archives and open data portals can't
yet be checked from their listings.

**The short way through:** copy [your first layout](#your-first-layout), change the names, [put the file in
place](#put-the-file-where-resource-explorer-finds-it), and [check a folder](#check-a-folder). Read the rest when you need it.

## First, see which layouts you already have

One may already fit. There are three places to look:

| Where | What it lists |
|---|---|
| **Resource Explorer**: open a folder you have added as a file system, then **Assessment**, **Survey & Results**, **Layout conformance** and **Choose layouts…** | Every layout you can check a folder against: those that come with pyegeria, and your own, marked **yours** |
| **The Catalog**: **Data Assets**, **Directory Layouts**, **Layouts** | The layouts that come with pyegeria, and those that somebody has published to your Egeria. Each says whether it checks folders and which versions are published. Your own are listed once they are published |
| **[Layout standards and formats](https://github.com/odpi/egeria-python/blob/main/docs/layout-standards-and-formats.md)**, on the web | The layouts that come with pyegeria, with a description of each. It doesn't list your own |

Most of the layouts that come with pyegeria only *recognise* a folder: they say what it is. Five of them also *check* it: they
say what is missing, misnamed or shouldn't be there.

| Layout | For |
|---|---|
| `bids-dataset` | Brain imaging data kept in the BIDS standard: a folder for each subject and session |
| `cae-sweep` | Many runs of one engineering simulation (OpenFOAM or CalculiX), with a folder for each design tried |
| `ectd-submission` | The top-level folders and files of an eCTD drug submission. Checks names only |
| `fea-sweep` | Many runs of one finite-element study (CalculiX and Gmsh), with a folder for each case |
| `lakehouse-partitions` | Data tables split into folders such as `year=2026`, and Delta Lake or Apache Iceberg tables |

If one of these is close to what you need, start from it: [add to it](#extend-a-layout), or copy
[its file](https://github.com/odpi/egeria-python/tree/main/pyegeria/layout/profiles) and give the copy a name of its own. The
BIDS layout can't be copied, only added to: it reads inside one of its files, and no other layout may do that. If none is
close, write your own, as below.

## The example

A group measures river water. Each site has a folder, and each visit to it has a folder named by its date.

```mermaid
flowchart LR
  top["river-watch/"] --> readme["README.md"]
  top --> sites["sites.csv<br/>(required)"]
  top --> site["site=heron-bend/"]
  site --> visit["visit=2026-05-14/"]
  visit --> readings["readings.csv<br/>(required)"]
  visit --> notes["notes.md"]
  visit --> photos["photos/"]
  photos --> jpg["bank-01.jpg"]
```

## Your first layout

This is a complete layout. It checks only the top folder, `river-watch/`. Save it as `river-watch.yaml`:

```yaml
schema_version: 1
profile_id: river-watch
version: "0.1.0"
status: proposed
applies_to: any
description: "River water readings, with a folder for each site."
roles: [component]
relevance: {primary: [component], supporting: [], hidden: []}
rules: []

path_grammar:
  - id: PG-site
    pattern: "site={site}"
    tokens: {site: {regex: "[a-z][a-z0-9-]*"}}
    basis: convention
    confidence: high
    evidence: "one folder for each site, in lower case"

allowed_only:
  - id: AO-top
    under: "."
    dirs: [PG-site]
    files: [README.md, sites.csv]
    basis: convention
    confidence: high
    evidence: "only sites and two files at the top"
```

It says: *the top folder may hold folders called `site=` and a lower-case name, and the files `README.md` and `sites.csv`.
Report anything else.*

### If you haven't written YAML before

- Each line is a name, a colon, a space and a value: `status: proposed`.
- When the value is on the lines below, they are indented under the name. Indent with spaces, never tabs. Lines that belong
  together start in the same column.
- A dash starts each item of a list. In the layout above, `path_grammar` is a list with one item, and that item has six lines.
- Short lists and groups can go on one line. `[README.md, sites.csv]` is a list. `{regex: "[0-9]+"}` is a group of names and
  values.
- Put quotes around text that holds `{`, `*`, `[` or a colon followed by a space, and around the version number.
- Capitals matter: `sites.csv` and `Sites.csv` are different names.

The order of the lines rarely matters: [every field](layout-fields.md) says where it does. There is more in
[Learn YAML in Y minutes](https://learnxinyminutes.com/yaml/).

### Make it yours

1. Change `profile_id`, and give the file the same name: `profile_id: my-project` goes in `my-project.yaml`.
2. Change the `description`, and the names in `files`.
3. Change the folder pattern, on the line `pattern:`. A word in braces is a blank to fill in, and the line `tokens:` below it
   says what may fill the blank. If you change the word in the braces, change it in `tokens:` too.
4. If you change an `id`, such as `PG-site`, change it everywhere it is used. Here that is also in `dirs`.
5. Leave `roles`, `relevance` and `rules` as they are. They must be there, but this kind of layout doesn't use them.

`basis`, `confidence` and `evidence` say where a rule comes from, for whoever reads the file later. They must be there, but
don't change the check. For a team's own habit, use `convention`, `high` and a few words of your own.

**Your folders don't need an `=` in their names.** That is only this group's habit. Here are some other ways to name folders:

| Folders such as | `pattern:` | `tokens:` |
|---|---|---|
| `heron-bend` | `"{project}"` | `{project: {regex: "[a-z][a-z0-9-]*"}}` |
| `2026-05-14` | `"{date}"` | `{date: {regex: "[0-9]{4}-[0-9]{2}-[0-9]{2}"}}` |
| `2026-05-14_heron-bend` | `"{date}_{project}"` | `{date: {regex: "[0-9]{4}-[0-9]{2}-[0-9]{2}"}, project: {regex: "[a-z][a-z0-9-]*"}}` |
| `sample-007` | `"sample-{number}"` | `{number: {regex: "[0-9]{3}"}}` |
| `raw-data`, always the same | `"raw-data"` | `{}` |

When the whole name is one blank, any other folder there is reported as misnamed.

You can check a folder against this small layout now: [put the file in
place](#put-the-file-where-resource-explorer-finds-it), then [check a folder](#check-a-folder).

## Words used here

| Word | Meaning, with the river example |
|---|---|
| **Layout** | How a set of folders should be arranged, written so that it can be checked: `river-watch` |
| **Layout profile** | The same thing. It is the name used in Resource Explorer and pyegeria for the YAML file |
| **Specification** | A layout after it is published to Egeria. In full, a *folder layout specification* |
| **Base** | A layout that another one builds on. `river-watch` is the base of `river-watch-lab` |
| **Extension** | A layout that keeps all the rules of its base and adds more: `river-watch-lab` adds a `lab` folder |
| **Folder pattern** | How the name of one kind of folder is made: `site={site}` |
| **Token** | A blank to fill in, written in braces. In `visit={date}`, `{date}` is the blank |
| **Rule** | One thing the layout says, such as "every visit has its readings". Each has a short name of its own, its `id`. A token also has a rule, for what may fill it |
| **Required** | It must be there. A visit without `readings.csv` is reported: **missing** |
| **Allowed** | It may be there. A visit may have `notes.md`, and is fine without it |
| **Not checked** | It may be there and isn't judged: neither a problem nor a pass. `log.tmp` is an example |
| **Unexpected** | It is there, but nothing allows it: `budget.xlsx` in a visit |
| **Misnamed** | It looks like something the layout knows, but the name isn't quite right: `visit=2026-5-15` |
| **Recognised only** | The layout can say what a folder is, but has nothing to check, so there is no score |
| **Advisory** | A published layout that only reports problems |
| **Enforced** | A published layout that also makes each problem a *request for action*: an item in Egeria for somebody to deal with |

## Tokens: the blanks in a name

In `visit={date}`, `visit=` must be there as written, and `{date}` is a blank. Its rule says what may fill the blank. You choose
the name in the braces: `{date}` does not mean a date until you give it a rule that says so.

A rule is written in one of two ways. Use `values` when you can list every word:

```yaml
tokens: {season: {values: [spring, summer, autumn, winter]}}
```

Otherwise use `regex`, a *regular expression*: a short way to say what a piece of text looks like. You can copy most of the ones
you'll need:

| The blank holds | Copy this rule | Fits | Doesn't fit |
|---|---|---|---|
| A date | `{regex: "[0-9]{4}-[0-9]{2}-[0-9]{2}"}` | `2026-05-14` | `2026-5-14` |
| A year and month | `{regex: "[0-9]{4}-[0-9]{2}"}` | `2026-05` | `2026-5` |
| A whole number | `{regex: "[0-9]+"}` | `12` | `12a` |
| A number of exactly three digits | `{regex: "[0-9]{3}"}` | `007` | `7` |
| A number, with or without decimals | `{regex: "[0-9]+([.][0-9]+)?"}` | `2.5` | `2,5` |
| A lower-case name | `{regex: "[a-z][a-z0-9-]*"}` | `heron-bend` | `Heron Bend` |
| Letters and digits | `{regex: "[A-Za-z0-9]+"}` | `A12` | `A-12` |
| One of a few words | `{values: [spring, summer]}` | `spring` | `Spring` |
| Anything at all | `{regex: ".+"}` | `Heron Bend (north)` | an empty name |

How to read them: `[0-9]` is one digit and `[a-z]` one lower-case letter. `{4}` after it means exactly four, `+` means one or
more, and `*` means none or more. The rule has to fit the whole blank, and capitals matter. It looks at the shape only, so the
date rule also accepts `2026-99-99`.

To learn more, try the lessons at [RegexOne](https://regexone.com/). To try a rule on some names, use
[regex101](https://regex101.com/), and don't paste in names that are private. If you will publish the layout, don't use `^`,
`$`, `\w` or `(?i)`: Egeria can't take a rule with those.

**Files use something simpler.** In `files` and `not_checked` you write a name, or a name with wildcards: `*` is any run of
characters and `?` is any one. So `*.jpg` is every name that ends in `.jpg`. Those are not regular expressions.

## The full layout

Your first layout checks the top folder only. This one adds the visits, the photos and what is required:

```yaml
schema_version: 1
profile_id: river-watch
version: "0.2.0"
status: proposed
applies_to: any
description: "River water readings: a folder for each site, and in it one for each visit."
roles: [component]
relevance: {primary: [component], supporting: [], hidden: []}
rules: []

path_grammar:
  - id: PG-site
    pattern: "site={site}"
    tokens: {site: {regex: "[a-z][a-z0-9-]*"}}
    basis: convention
    confidence: high
    evidence: "one folder for each site, in lower case"
  - id: PG-visit
    pattern: "site={site}/visit={date}"
    tokens:
      site: {regex: "[a-z][a-z0-9-]*"}
      date: {regex: "[0-9]{4}-[0-9]{2}-[0-9]{2}"}
    basis: convention
    confidence: high
    evidence: "one folder for each visit, named by its date"
  - id: PG-photos
    pattern: "site={site}/visit={date}/photos"
    tokens:
      site: {regex: "[a-z][a-z0-9-]*"}
      date: {regex: "[0-9]{4}-[0-9]{2}-[0-9]{2}"}
    basis: convention
    confidence: high
    evidence: "photos go in a folder of their own"

required:
  - id: RQ-sites
    path: sites.csv
    basis: convention
    confidence: high
    evidence: "the list of sites is always there"
  - id: RQ-readings
    of: PG-visit
    path: readings.csv
    basis: convention
    confidence: high
    evidence: "every visit has its readings"

allowed_only:
  - id: AO-top
    under: "."
    dirs: [PG-site]
    files: [README.md, sites.csv]
    basis: convention
    confidence: high
    evidence: "only sites and two files at the top"
  - id: AO-site
    under: [PG-site]
    dirs: [PG-visit]
    basis: convention
    confidence: high
    evidence: "a site holds its visits"
  - id: AO-visit
    under: [PG-visit]
    dirs: [PG-photos]
    files: [readings.csv, notes.md]
    not_checked: ["*.tmp"]
    basis: convention
    confidence: high
    evidence: "a visit holds its readings, notes and photos"
  - id: AO-photos
    under: [PG-photos]
    files: ["*.jpg"]
    basis: convention
    confidence: high
    evidence: "photos are JPEG files"
```

- **`path_grammar`** names each kind of folder. A pattern is always written from the top folder down, and a token used again
  gets its rule again.
- **`required`** says what must be there. With `path` alone, it is about the top folder. With `of`, it is about every folder of
  that pattern.
- **`allowed_only`** says what a kind of folder may hold. `under: "."` is the top folder. A file that is required must be
  listed here too, or it is reported as unexpected.
- **`not_checked`** lists names that may be there and aren't judged. Resource Explorer also looks at hidden files, such as
  `.DS_Store`. Add `".*"` here if you don't want them reported.
- **List every folder pattern in the `dirs` of the folder above it.** If no `dirs` names a pattern, the rules about that
  kind of folder can't be checked. Resource Explorer then names the rule and the pattern, and you can't choose the layout
  until you fix it.

For each field, [Every field in a layout](layout-fields.md) says what it means, whether you need it, what may go in it and
whether order matters.

## Put the file where Resource Explorer finds it

1. Put your layout files together in one folder that Resource Explorer can read.
2. Set `LAYOUT_PROFILES_DIR` to that folder in Resource Explorer's settings, and restart it. An administrator does this
   once. There is one such folder for each Resource Explorer.
3. In Resource Explorer, press **FS**, then **＋ Add a file system**, and give the folder you want to check. That stores it in
   Resource Explorer only.
4. Open it, go to **Assessment**, then **Survey & Results**, and open **Layout conformance**. This is where you choose, check
   and publish layouts. The list is under **Choose layouts…**.

Your layouts are in the list, marked **yours**. One that can't be used is marked **cannot be chosen**, with the reason:
often a misspelled key, a file name that differs from the `profile_id`, an id that a shipped layout already has, or a rule
that can't be checked.

## Check a folder

1. List the files first. Where Egeria can read the folder, go to **Discovery** and run **Detail every file**. It also reads the
   start of README files. Where it can't, run the folder survey on **Scouting**.
2. Go back to **Assessment** and open **Layout conformance**. Tick your layout in the list and press **Save choice**. You can
   choose up to five. If you'd like suggestions, press **Suggest from names**. They are ranked from the names alone, and
   nothing is chosen until you press **Choose**.
3. Press **Check layout**.

Suppose the example has two sites and three visits. In the first visit someone has added `budget.xlsx` and `log.tmp`. The
second has lost its `readings.csv`. The third is called `visit=2026-5-15`. Checked against `river-watch`, it scores 83%, with
three problems:

| What is found | Outcome | Meaning |
|---|---|---|
| `budget.xlsx` in a visit | unexpected | nothing allows it there |
| `readings.csv` not in a visit | missing | it is required there |
| `visit=2026-5-15` | misnamed | it looks like a visit, but the date doesn't fit |
| `log.tmp`, and the three files inside `visit=2026-5-15` | not checked | not a problem, and not a pass |

Nothing inside a misnamed or unexpected folder is checked. Put its name right, then check again.

You may also see:

- **Not checked: this layout doesn't start at this folder.** The layout may fit a folder further down. If so, Resource
  Explorer says which.
- **recognised only.** The layout has no checks, so there is no score. Of the layouts that ship with pyegeria, five have
  checks and can be published: BIDS datasets, CAE sweeps, eCTD drug submissions, FEA sweeps and lakehouse partitions.

## Extend a layout

A layout can build on another one with `extends`, yours or a shipped one. The layout it builds on is its **base**. The
extension keeps all the rules of its base and adds its own. This one, `river-watch-lab.yaml`, adds a folder of
laboratory results at the top:

```yaml
schema_version: 1
profile_id: river-watch-lab
version: "0.1.0"
status: proposed
applies_to: any
description: "River watch, with a folder of laboratory results."
extends: [river-watch]
roles: [component]
relevance: {primary: [component], supporting: [], hidden: []}
rules: []

path_grammar:
  - id: PG-lab
    pattern: "lab"
    tokens: {}
    basis: convention
    confidence: high
    evidence: "laboratory results go in one folder at the top"

required:
  - id: RQ-lab-methods
    of: PG-lab
    path: methods.md
    basis: convention
    confidence: high
    evidence: "results need the method they were made with"

allowed_only:
  - id: AO-lab-top
    under: "."
    dirs: [PG-lab]
    basis: convention
    confidence: high
    evidence: "this layout adds the lab folder"
  - id: AO-lab
    under: [PG-lab]
    files: [methods.md, "*.csv"]
    basis: convention
    confidence: high
    evidence: "the lab folder holds the methods and the results"
```

`RQ-lab-methods` applies only where there is a `lab` folder. A river-watch folder without one still passes.

Choose `river-watch-lab` alone if you want both layouts: it includes the rules of `river-watch`.

What an extension can't do:

- **Add rules inside a folder that the other layout describes, and have Egeria check them.** Resource Explorer checks such
  rules, but Egeria can't. Publishing a layout with a `required` or `allowed_only` rule there is refused, and the message
  names the rule and the folder. If you want to publish, write one layout instead.
- **Repeat a folder pattern the other layout has.** Unless your copy is also listed in a `dirs`, its rules can't be checked
  and you can't choose the layout. If you do list it, the layout can't be published. For a check in Resource
  Explorer only, use the other layout's own pattern id in your rule. To publish, write one layout.
- **Name a file or folder that the other layout already names in the same place.** Publishing is refused, and the message
  names both rules. A wildcard isn't caught: if the other layout requires `sites.csv`, don't allow `*.csv` beside it.
- **Reuse a rule's `id`, or switch off an inherited check.** `disable` works only on recognition rules (`rules` and
  `file_roles`), not on `required` or `allowed_only`.

## Publish it to Egeria

What you publish depends on whether Egeria can read the folder. Resource Explorer says so on **Scouting**.

### Egeria can read the folder

Publish the layout, and Egeria's own folder survey does the checking.

1. The folder must be in Egeria. If it isn't, go to **Scouting** and press **Attach root folder to Egeria**.
2. Go to **Assessment** and open **Layout conformance**. Under **Publish to Egeria**, choose a mode. **Advisory** reports
   problems. **Enforced** also makes each problem a request for action.
3. Read what will be written and what Egeria will not check. For the two layouts on this page, nothing is left out.
4. Press **Publish to Egeria**. If your layout extends another one that has checks, that one is published too.
5. Press **Compare with Egeria**. The first time, Resource Explorer offers to run Egeria's folder survey first. Press
   **Survey, then compare**.

The comparison lists the problems both found and those only one found, with the reason where it is known. A problem that comes
from the layout yours extends says **a rule of** that layout.

**The two scores can differ when the problems are the same.** Both count every file and folder checked, and every required
item that is missing. Resource Explorer also counts each required item that is there. In the example that is 15 of 18 (83%)
in Resource Explorer and 13 of 16 (81%) in Egeria, with the same three problems. The comparison goes by the
problems, not by the scores.

**If you change a layout, give it a new `version` number before you publish it.** Publishing a changed layout under the same
version changes it for every folder that already uses it. Publishing an extension also publishes its base, so the same goes
for the base. You can safely publish an unchanged layout again, for example when release notes ask you to.

### Egeria can't read the folder

Resource Explorer's own check can go to Egeria instead. Go to **Curate**. The layout check has three choices under
**What gets published**:

- **Summary** (the default): the layout, the score and the number of problems of each kind. No file names.
- **Findings with paths**: also lists up to 100 problems with their paths, and says how many there are in all. A path with a
  secret-looking name is withheld.
- **Keep in RE**: nothing about this check is sent from now on. A result published earlier stays in Egeria.

A changed choice takes effect at the next Publish.

> **Think before you publish paths.** Anyone in Egeria who can see the result can read them. Publishing a summary later takes
> them out of the current result, but not out of Egeria's history, where the same people can still read them.

If Resource Explorer doesn't know whether Egeria can read the folder, nothing is sent and the row says why. An administrator
may need to set the folder mapping. Then press **Check again**.

### See it in the Portal

Open **The Catalog → Data Assets → Directory Layouts**. **Layouts** shows every layout and which versions are published, and **Folders**
shows
each folder's latest result. A check that Resource Explorer made is marked **Resource Explorer's check**.

## Good to know

- **Egeria keeps one result for each folder and rule, and updates it.** An older survey report therefore shows the newest
  result. To see earlier checks, open the folder in the Portal and then **History**, which is there once
  the folder has been checked more than once.
- **Publish some layouts again after upgrading to pyegeria 6.3.17.** This applies to the BIDS and lakehouse layouts, to a layout
  of yours that extends one of them, and to one that uses the same token name at more than one folder level. See
  [what to do](https://github.com/odpi/egeria-python/blob/main/docs/release-notes/6.3.17.md#do-this-after-you-upgrade).
- **Publish again after upgrading to pyegeria 6.3.19** if your layout requires a folder that has a pattern under
  `path_grammar` but isn't in any `allowed_only` list. Earlier versions published that folder as a file, so Egeria reported
  it as missing.
- **S3 folders.** An S3 folder that was added to Egeria before 6.4 keeps its old entry, so lineage from another tool may add a
  second entry for the same folder.
- **The file format may still change.** Keep `schema_version: 1` in your files, so that a later version can tell which form
  they use.
- **Who can read your layout in Egeria.** Every Egeria user, unless an administrator sets `LAYOUT_PROFILES_ZONES`.

## See also

- [Every field in a layout](layout-fields.md)
- [Layout standards and formats](layout-standards.md): the layouts that ship with pyegeria.
- [Layout recognition](https://github.com/odpi/egeria-python/blob/main/docs/layout-recognition.md): the same checks from
  Python.
- [Resource Explorer](resource-explorer.md)
