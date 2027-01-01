# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [6.4.1] - 2027-01-01

This release goes with Egeria 6.4. On a demo site, My Egeria needs pyegeria 6.4.1 or later. [RELEASE_NOTES.md](RELEASE_NOTES.md) summarizes the main changes.

### Added
- **The Portal shows its version**, quickstart and freshstart. The footer of the Portal and the sign-in page say "Egeria Workspaces 6.4.1 development" until 6.4.1 is released, then "Egeria Workspaces 6.4.1". "Release notes" opens that release's page on GitHub, or the list of releases for a version still in development. It needs no sign-in and makes no call to another site. A test fails when the version and this changelog disagree.

### Changed
- **My Egeria opens as the persona you picked in the Portal**, quickstart. Without `--demo` and without a persona, it opens as Peter Profile, as before. Needs pyegeria 6.4.1.
- **On a demo site, My Egeria opens after you sign in to the Portal**, and closes when you sign out. Needs pyegeria 6.4.1.
- **The "Reinitializing Portal" notice moved to the bottom of the page**, quickstart and freshstart. During the first start it no longer covers Choose Persona and the search, and it lets clicks through.
- **On a demo site, My Egeria needs pyegeria 6.4.1 or later.** With an older one in its image, `quick-start-local --demo` starts everything else, and says how to get the latest release.

### Fixed
- **Helm charts with the demo settings: the connectors for DCAT and Bitol data contracts start.** The platform now makes a demo certificate for its own names in the cluster. `helm test` fails, and says which connectors aren't running, when the certificate doesn't cover those names.
- **`NO_CACHE=1` rebuilds every image**, with `quick-start-local` and `fresh-start-local`. The Portal, Jupyter, My Egeria and Airflow images still used Docker's build cache.
- **The notebooks no longer show error output that was saved with them.**
- **`quick-start-local --demo` starts the gateway that Jupyter reaches Egeria through.** Notebooks in a demo could not connect until it was started by hand.
- **`--no-build` keeps the pyegeria that the Portal, Jupyter and My Egeria images have**, with `quick-start-local` and `fresh-start-local`. It builds only an image that is missing. `--pyegeria-version` and `--refresh-pyegeria` still build them.
- **`quick-start-local` and `quick-start-multi-host` keep the accounts in Quickstart's user directory, and add the new ones that a release brings.** A password you change is kept at the next start.
- **`quick-start-multi-host` keeps the same settings in `.env` as `quick-start-local`**: the links to Resource Explorer and Egeria Advisor, the first administrator, and the mail and alert settings.
- **`quick-start-multi-host` and `fresh-start-multi-host` create the folders that the containers use, and let them write there**, as the local scripts do.
- **`quick-start-local` leaves Unity Catalog's containers alone when another checkout on the same machine made them.** It says which checkout that is, and how to recreate them from this one.
- **The operational data store notebook says that you need a profile in Egeria**, and stops at the start if you don't have one.
- **Freshstart's Overview no longer links to My Egeria**, which Freshstart doesn't have.
- **Guides**: how to [move to a new checkout](portal-docs/Internals/moving-to-a-new-checkout.md), the commands for Linux with the ufw firewall, how long the first start takes, how to stop a stack, and a smaller download with `git clone --depth 1`.

## [6.4] - 2026-12-31

This release goes with Egeria 6.4 and needs pyegeria 6.4.0 or later. [RELEASE_NOTES.md](RELEASE_NOTES.md) summarizes the main changes.

### Added
- **Decisions, Configuration Values, and Models and Runs in freshstart too**, as quickstart has them: Decisions in Egeria Explorer, the other two in The Catalog, and an element's Egeria 6.4 links on its existing card. On an Egeria 6.3 platform, whatever needs 6.4 says so. In both, an empty list now names the Dr.Egeria command that adds the first one and says where its template is. Tests compare the two Portals, so these tabs can't differ without a failure
- **Teams in My Egeria**, with pyegeria 6.3.20: find, create, join and leave teams. A team's leaders manage its members, roles and place in the hierarchy, and can delete it. Each team has a blog and comments.
- **The Catalog links to the Resource Locator**, quickstart and freshstart. The page of a folder, file, database or data set, and each table in a database schema, has a link to its page in the Resource Locator, with its meaning, tags and notes. The Resource Locator's links to The Catalog now look like links.
- **Edit reference data lists in Egeria Explorer**, quickstart and freshstart. Create a list; add, change and order its entries; set a status; and deprecate an entry with the reason. For administrators and the people named in the new `EGERIA_LIST_EDITORS` setting, which is empty by default. Lists from a content pack can only be viewed. The allowed values of a property are edited in the same way, under Valid Values
- **Menus show the status of a value**, quickstart and freshstart. The level menu for a classification no longer offers draft, proposed or deprecated levels, except one that is in use. Menus for searching keep every value and mark those
- **The report spec valid values add only what is missing**, quickstart. Loading them again no longer replaces values that people changed. This needs a pyegeria with the option Only Add Missing; with an older one the Portal doesn't load them and says why
- **Four Coco Pharmaceuticals documents add their governance domain only where it is missing**: human resources, diversity, health and safety, and dangerous goods. Running them again no longer replaces a changed domain
- **One list of all layouts in The Catalog's Directory Layouts**, quickstart and freshstart. The **Layouts** tab (before: **Specifications**) lists the layouts that come with pyegeria beside those published in Egeria. Each says what it is for, whether it checks folders or only recognises them, and which versions are published. `/tech-catalog?view=layouts#data-assets` opens it. The older tab with that name is now **Found by surveys**. Your own layout files aren't listed until you publish them. With a pyegeria older than 6.3.19, only published layouts are listed.
- **Coco workbook 7, notebook 09: a drug submission's folders.** Checks the top-level folder and file names of a made-up eCTD submission against a layout. Checks names only. It does not open files, compare checksums or validate a submission. Needs pyegeria 6.3.19 or later.
- **A guide to your own folder layouts** in the Portal's documentation: write one, extend one, check a folder in Resource Explorer and publish the layout to Egeria, with one small example throughout. It says where to find the layouts you already have, explains each word, and has name rules to copy. A second page lists every field: what it means, whether it is needed and what may go in it.
- **"Couldn't tell" in The Catalog's Directory Layouts**, quickstart and freshstart. When Egeria can't say whether folders follow a layout, the page now says so with the reason, instead of "no layout" or "not yet checked". After an expired sign-in it reads again by itself once you sign in. A layout specification's page also names the layout it extends, with a link.
- **"Layout checked" as a tree in The Catalog's Directory Layouts**, quickstart and freshstart. A folder's result now shows the layout it was checked against as a tree that starts closed, with what is required, allowed or not checked in plain words. It is read from the text recorded with the result, not from the specification as it is now, and **Show as text** still gives that text. When a line can't be read, the text is shown instead
- **Database schemas in The Catalog list their tables and columns when the whole database was catalogued at once**, quickstart and freshstart. Before, the schema of such a database showed no attributes. Up to 300 tables are shown, and the page says when there are more or when some couldn't be read. Large schemas also open faster.
- **Columns in The Catalog show their data classes**, beside their glossary terms, quickstart and freshstart. Filter by a data class; open a column to see each link's status, confidence and steward, and who last changed it.
- **A link to a glossary term or data class says its status**, on columns and on the term's and class's pages. One that is only discovered, proposed or imported is marked "not confirmed"; a deprecated or obsolete one is listed as withdrawn and no longer counted. Links with no status in Egeria are said once above the list.
- **A data class's page shows how it recognises values**, quickstart and freshstart: its specification, patterns, allowed values, range, sample values, the column names it matches and its threshold. The specification's details are now shown one by one instead of `[object Object]`, and "Match Criteria", which Egeria doesn't have, is gone.
- **Replies to comments**, quickstart and freshstart. Reply to a comment, or answer a question, and it is shown under the comment it answers. The number beside Comments includes replies.
- **Comments, likes and ratings are now written as the person signed in**, quickstart and freshstart. You can edit or delete your own comments, a Portal administrator can delete any comment, and anyone not signed in can read them. An expired sign-in asks you to sign in again and keeps what you typed.
- **Comments, likes and ratings say when they couldn't be read**, quickstart and freshstart. A failed read gives the reason instead of "No comments yet" or 0, and a change that Egeria refuses, such as deleting a comment that has replies, says so and leaves the list as it is.
- **Resource Explorer's own layout check on a folder's page in The Catalog's Directory Layouts**, quickstart and freshstart. Where Egeria's folder survey can't reach a folder, Resource Explorer checks it and can publish the result. The page shows its score, problems and date, always marked as Resource Explorer's check, and says when the paths aren't in the current result or only part of the folder was checked. These folders are also in the **Folders** list, with the same filters as the others; their problems are never added to Egeria's counts.
- **Folder layout specifications (Egeria's model 0583) in The Catalog's Directory Layouts**, quickstart and freshstart. A new **Specifications** tab lists each published layout with its versions side by side; each version shows its version identifier, the layout-standard rule bound to it (DataFolderLayoutDefinition) with the folders that rule governs, and the layout as a tree or a Mermaid graph (required, allowed and unchecked entries drawn differently). Two new GET routes: `/api/tech-catalog/layout-specifications` and `/api/tech-catalog/layout-specifications/{guid}`. A folder's result now says which model its layout is (a specification and its version, or the older directory layout), reads `layoutSpecification` as well as `layoutStandard`, counts problems for all eight kinds a specification reports (MISSING_REQUIRED, UNEXPECTED_FILE, UNEXPECTED_DIRECTORY, TOO_MANY, MISNAMED, MISSING_CONTENT_FIELD, INVALID_CONTENT_VALUE, UNREADABLE_CONTENT), names the profile rule each problem broke (`ruleId`), and shows how many entries were not checked. "Conforms" is said only of a check that ran and found nothing; a folder with no layout says "No layout", never a pass. The Layouts tab says that a DirectorySchemaType is now what a survey found, or a layout of the older model. On a platform without specifications the tab says so, and no DataFolderLayoutDefinition read is made. Needs pyegeria 6.3.15 (the Portal's floor is raised to it).
- **Coco workbooks publish layouts as folder layout specifications where the platform has them.** Workbook 7, notebook 05, publishes the bids-dataset profile with pyegeria's `profile_to_specification` and `publish_specification` (`layout_egeria.ensure_specification`) and binds its rule to it; Egeria's findings are then shown by kind and by profile rule, not compared row by row with the hand-written template. Notebook 08 keeps the older template path, which it needs for the store's own layout and the study template (neither has a profile); on a platform with specifications it says so and records nothing. Workbook 8 (manufacturing) publishes the cae-sweep profile on such a platform and reads every result with `pyegeria.layout.survey_results`, for either model. On a platform without specifications each notebook uses the template as before, and says which model it used. All the notebooks in workbook 7, and workbook 8, install `pyegeria>=6.3.15`, so they keep the release the Jupyter image has when it is that or newer.
- **Freshstart Admin: Show digital accounts, and Enable**: a **Show digital accounts** switch lists the system and service accounts Admin used to hide, including ones it had created, so they can be edited or deleted (deleting one asks for confirmation, since an Egeria server may sign in with it). Disabled accounts get an **Enable** button, which keeps the password. The account the Portal itself uses can't be disabled or deleted from Admin, and an admin can't disable their own account. The **Audit** page's Users tab, in quickstart and freshstart, keeps the Portal's own account available in the same way.
- **Folders inside folders, and every layout a folder has, in The Catalog's Directory Layouts**, quickstart and freshstart: the Folders list is a tree that follows Egeria's folder links, with a folder's own problems and those below it as separate numbers. A folder with several layouts has one result for each, as Egeria's folder survey now checks them all (odpi/egeria#9507), and a result says which folder's survey it came from.
- **Find a folder's layout result by folder in The Catalog's Directory Layouts**, quickstart and freshstart: a Folders list (filter by folder, path or layout, or only those with problems), links that open a folder's result, and allowed names written as a readable list with the stored pattern one click away. A count that is still being read, or could not be, is never shown as 0.
- **A read-only Solution Boundaries view on the Solution Architect page**, quickstart and freshstart: a Boundaries tab with the solution boundaries and their member hierarchy (nested boundaries, with the report spec's 8-level and 500-member caps), a separate list of design model boundaries, and a "Member of boundary" list on blueprint and component detail. Three new GET routes: `/api/solution/boundaries`, `/api/solution/boundaries/{guid}` and `/api/solution/design-model-boundaries`. Nothing in it changes a boundary.
- **Dr.Egeria templates for solution boundaries** ([#927](https://github.com/odpi/egeria-workspaces/pull/927)): *Create Solution Boundary* and *Create Design Model Boundary*, basic and advanced, under `templates/*/Solution Architect/`, copied unchanged from egeria-python v6.3.4. They need pyegeria 6.3.4 and an Egeria platform with odpi/egeria#9465. Members are added with the Collection Membership commands, and Egeria refuses to delete a boundary that still has members.
- **A Roles tab for solution roles on the Solution Architect page**, quickstart ([#923](https://github.com/odpi/egeria-workspaces/pull/923)) and freshstart ([#924](https://github.com/odpi/egeria-workspaces/pull/924)). A `SolutionActorRole` is an `ActorRole` by supertype, so links to one used to land on the Actors card. It now has its own card, with "Who holds it" and "Also a member of", served by `/api/solution/roles` and `/api/solution/roles/{guid}`.
- **Egeria 6.4 cards in the Explorer and The Catalog**, quickstart ([#911](https://github.com/odpi/egeria-workspaces/pull/911)): a Decisions section in Egeria Explorer, and Configuration Values (`DataValue` / `LiteralDataValue`) and Models and Runs (analytics models and model runs, with parameters, results and signature) in The Catalog. A run's results are the `DataFlow` out of it; other lineage from the run is listed under Other lineage, with its direction ([#914](https://github.com/odpi/egeria-workspaces/pull/914)). Existing cards show an element's Egeria 6.4 links and a Branch badge. On an Egeria 6.3 platform these say they need 6.4. The Type Coverage Registry is regenerated for Egeria 6.4.
- **Helm charts for Kubernetes and OpenShift** (`charts/`: [#908](https://github.com/odpi/egeria-workspaces/pull/908), [#909](https://github.com/odpi/egeria-workspaces/pull/909), [#915](https://github.com/odpi/egeria-workspaces/pull/915), [#916](https://github.com/odpi/egeria-workspaces/pull/916)): `egeria-platform`, `egeria-portal` (Portal and Apache front door, on new non-root images), the `egeria-stack` umbrella, `trellis-re` (Resource Explorer web, worker and schema Job, with optional Prefect worker and A2A role), demo PostgreSQL and Kafka, and a shared `egeria-common` library. A production posture refuses the public demo keystore password; `helm test` runs a canary; `charts/docs/` has deployment, configuration, operations, OpenShift and testing guides.
- **SMTP mail for the demo Portal** when Resend is not configured ([#911](https://github.com/odpi/egeria-workspaces/pull/911)): `SMTP_HOST`, `SMTP_PORT`, `SMTP_SSL`, `SMTP_USER`, `SMTP_PASSWORD` and `SMTP_FROM`. `gen-env.sh` keeps the mail settings when it rewrites `.env`.
- **A script to prune old Airflow run log directories** in `optional-associated-runtimes/airflow-marquez/` ([#905](https://github.com/odpi/egeria-workspaces/pull/905)). Airflow keeps no file-log retention of its own.
- **Directory Layouts in The Catalog**, quickstart and freshstart: each layout Egeria holds, the folders it is used for, the rule that enforces it and what the last folder survey found ([#973](https://github.com/odpi/egeria-workspaces/pull/973), [#983](https://github.com/odpi/egeria-workspaces/pull/983), [#998](https://github.com/odpi/egeria-workspaces/pull/998)). A **Back** link and the browser's Back button return you from a View to where you were.
- **What a file is for, on The Catalog's Data Assets**: a badge and a filter for content that Egeria has classified as scratch, archive, generated and so on, with how sure it is and why ([#999](https://github.com/odpi/egeria-workspaces/pull/999)).
- **The Resource Locator's Popular tile is ranked by real use**, from the usage readings that Egeria keeps, on quickstart ([#935](https://github.com/odpi/egeria-workspaces/pull/935)) and freshstart ([#944](https://github.com/odpi/egeria-workspaces/pull/944)). A resource with no readings says "not measured", never 0.
- **Two new Coco workbooks**: *7. layout-semantics*, on what the shape of a folder tree tells you, and *8. manufacturing*, where a compaction sweep follows its campaign's layout ([#975](https://github.com/odpi/egeria-workspaces/pull/975)).
- **Optional runtimes for DataHub** ([#978](https://github.com/odpi/egeria-workspaces/pull/978)) **and NATS with JetStream** ([#977](https://github.com/odpi/egeria-workspaces/pull/977)), for evaluating them beside Egeria. Neither is connected to Egeria.
- **Security groups for Resource Explorer** in the quickstart user directory: `ResourceExplorerAdmins` and `ResourceExplorerCurators` ([#1011](https://github.com/odpi/egeria-workspaces/pull/1011)). The freshstart directory has them too, with no members.

### Changed
- **Airflow 3.4.1** in `optional-associated-runtimes/airflow-marquez/`, and its image now gets a current pyegeria: the minimum versions in its Dockerfile were not being applied. Airflow updates its database at the next start.
- **The Portals, My Egeria, Jupyter, Airflow and the Dagster and Prefect examples need pyegeria 6.4.0**, quickstart and freshstart. Rebuild the images to get it.
- **The Dr.Egeria templates match pyegeria 6.4.0.** Governance Measurements has the attributes Egeria 6.4 accepts, Create Solution Role no longer offers three that Egeria doesn't have, and sixteen link templates now mark both ends as required.
- **Freshstart Admin's Reset Pw** asks for confirmation on a digital account, and isn't offered for the account the Portal itself uses, whose password is changed from the sign-in page's **Set new password** (the README has the steps). **Create user** refuses a user ID that already has an account. The **Audit** page's Users tab, in quickstart and freshstart, warns in the same way before it sets **Credentials expired** on a digital account.
- **`quick-start-local` and `fresh-start-local` build each image they start on every run**, a cached `docker compose build`, instead of starting any existing local image with the same name. A machine that already had the images kept running them after an update, so a new Egeria pin or pyegeria floor never reached it. An unchanged image is a quick cache hit. `--no-build` keeps the old behaviour (only a missing image is built). Airflow's image is built the same way when Airflow is turned on. The function is now one shared file, `compose-configs/shared-infra/service-image.sh`.
- **My Egeria runs on pyegeria 6.3.15**, so a project's leaders can run their projects from it: edit, record progress, manage members and project roles, delete. The My Egeria docs page lists what it offers and says it runs as the persona the portal was set up with, not the signed-in portal user (Change User switches).
- **Directory Layouts in The Catalog say how much of a folder was not checked**, quickstart and freshstart. A folder with no problems now reads, for example, "no problems, 32 not checked", in the Folders list, on its page and in the layout's own list of folders. These are the files and folders that the layout allows without checking.
- **A folder layout specification is easier to read in Directory Layouts**, quickstart and freshstart. Its description no longer runs together what the layout profile has and Egeria's layout leaves out: that is a list, grouped by reason, which opens on a click. The layout table shows repeated contents once: names that are allowed and not checked are one row per folder, and a folder with the same contents as one above says so. Every folder opens and closes.
- **Portal auto-heal reads Dr.Egeria's exit codes and backs off a failing family**, quickstart and freshstart. `dr_egeria` now exits non-zero when a command fails; before this change, any non-zero exit stopped a family and the monitor re-healed it every 10 minutes, re-running its earlier files (and adding their journal notes) each pass. Now:
  - exit 1 (some commands failed) and 3 (no commands) are recorded for that file and the family carries on;
  - exit 2, 4, any other code, and a failed notebook still stop the family;
  - a heal that ends without the canary doubles that family's wait, up to 6 hours (`BOOTSTRAP_HEAL_BACKOFF_CAP_SECONDS`), and the canary coming back resets it;
  - after 4 passes in a row that fail the same way (`BOOTSTRAP_HEAL_MAX_STALLED_PASSES`), auto-heal stops for that family until its canary is back.
  The Data Initialization page shows each batch's auto-heal state: healed, healed with files failed, backing off with the next try, or needs attention.
- **Quickstart containers reach Egeria directly, not through `host.docker.internal`.** The Portal (`pyegeria-web`), `my-profile` and Jupyter now use `https://egeria-main:9443`. Through `host.docker.internal`, every call crossed Docker Desktop's port forwarder twice, and on a Mac the forwarder kept the dead sockets: about 2,900 on 9443 after a week. The Portal still allows `https://host.docker.internal:9443` (`PORTAL_ALLOWED_PLATFORM_URLS`), so browsers that signed in before the change keep working. In demo mode Jupyter stays on its gateway (`host.docker.internal` there is the workbench gateway). Freshstart's Portal already went direct; its Jupyter now does too (`https://freshstart-egeria-main:8443`). **Fixed with it:** Jupyter had no Egeria URL set, so pyegeria's default `https://localhost:9443` pointed at nothing inside the container.
- **`call-dr-egeria` no longer tracks `node_modules`**: the 4,600 committed dependency files (including macOS-only esbuild binaries that broke `npm run build` on Linux) are untracked and `node_modules/` is in `.gitignore`. Run `npm ci` in `obsidian-plugins/call-dr-egeria` before building; the bundled `main.js` is still committed.
- **Both stacks and the Helm chart run Egeria 6.4**, by the image digest of the release. It has solution boundaries (odpi/egeria#9465), folder layout specifications and the folder survey's layout analysis, default zone membership and annotation measurement fields (odpi/egeria#9500), normalized file and folder templates (odpi/egeria#9502), events that survive a platform crash (odpi/egeria#9503), and the user-account changes that Admin and the Audit page need (odpi/egeria#9513). `--refresh-platform` and the multi-host scripts move to a newer build of the same release, never to another release ([#926](https://github.com/odpi/egeria-workspaces/pull/926)). The next start rebuilds the `egeria-main` image.
- **Published ports also answer on IPv6** ([#926](https://github.com/odpi/egeria-workspaces/pull/926)). With `--lan` or `--demo` on Docker, on a host with IPv6, the start scripts add `egeria-quickstart-ipv6.yaml` or `egeria-freshstart-ipv6.yaml`, so a host name that resolves to an IPv6 address no longer gives intermittent "network error"s. `EGERIA_BIND_IP6=none` turns this off.
- **The shared Kafka broker is 4.4.0** (was 4.1.1, [#918](https://github.com/odpi/egeria-workspaces/pull/918)). The image's Kafka home is `/opt/kafka` and the broker runs as uid 1000. On Linux, an existing installation's Kafka data must change owner before the first start; see *Kafka image versions* in `compose-configs/shared-infra/README.md`.
- **pyegeria 6.3.15 or later is required** in both Portals, the Apache web images, Jupyter, My Egeria, `pyproject.toml` (with `uv.lock`), and the Dagster and Prefect examples. It adds folder layout specifications, the Dr.Egeria directory layout, asset template and Location Arena commands, and Asset Maker Create commands that update the element they find when run again. The Airflow and Marquez runtime keeps its own, older floor, because Airflow holds `fastapi` below what newer pyegeria needs.
- **Freshstart's Portal shares four files with quickstart's** ([#906](https://github.com/odpi/egeria-workspaces/pull/906), [#913](https://github.com/odpi/egeria-workspaces/pull/913)): `perspectives_handler.py`, `type_system_handler.py`, `digital_products_handler.py` and `static/egeria-shared-ui.js`. Quickstart's copy is canonical; `compose-configs/sync_shared_portal_files.py` writes the mirror and a test fails on drift. Freshstart gains the quickstart features in those files, such as classification purposes and the digital products mesh.
- **The Resource Browser finds code repositories that Resource Explorer publishes as `SourceControlLibrary`** ([#904](https://github.com/odpi/egeria-workspaces/pull/904)).
- **The PyegeriaWebHandler images no longer bake in local leftovers** ([#927](https://github.com/odpi/egeria-workspaces/pull/927)): a `.dockerignore` in the quickstart and freshstart build contexts leaves out `logs/`, `debug_log.log`, `__pycache__/` and `.pytest_cache/`.
- **The Portal draws Mermaid diagrams with Pele**, in the browser, with Kroki as the backup; an administrator can choose Kroki for every diagram ([#996](https://github.com/odpi/egeria-workspaces/pull/996)).
- **The Portal serves its browser libraries itself** instead of fetching them from other sites, so its pages work when those sites are slow or out of reach ([#943](https://github.com/odpi/egeria-workspaces/pull/943), [#953](https://github.com/odpi/egeria-workspaces/pull/953)). Charts use Vega 6 and Vega-Lite 6 ([#970](https://github.com/odpi/egeria-workspaces/pull/970)).
- **Resource Explorer and Egeria Advisor can run from their published images.** `TRELLIS_RE_IMAGE` and `TRELLIS_EA_IMAGE` in the Trellis runtime's `.env` name them; without them, the runtime uses images you built, as before. Its README now has the start command for each kind of machine: NVIDIA, AMD, a Mac, or no graphics card. The full deployment guide is kept in the Trellis repository only.
- **The Portal looks for Resource Explorer on port 8810** for the Curation Coverage tile, the port Resource Explorer uses. `RESOURCE_EXPLORER_API_URL` can now be set for the quickstart Portal if yours is somewhere else.
- **Superset makes its own secret key at install** (`gen-secret-key.sh`), instead of using one from the repository. If you already run Superset, enter its stored database passwords again after you change the key; its README has the steps.
- **The developer environment uses uv**, not Poetry: run `uv sync` ([#1009](https://github.com/odpi/egeria-workspaces/pull/1009)).
- **Directory Layouts says which problems are a folder's own and which are inside it**: "none here, 3 in folders inside it". Changing tab no longer leaves the previous tab's page beside it ([#1026](https://github.com/odpi/egeria-workspaces/pull/1026)).
- **The READMEs describe what the start scripts do now**: which images are built, which are downloaded, how the Egeria build is chosen, and where the secrets come from.

### Fixed
- **`quick-start-local` and `fresh-start-local` keep the settings you put in `.env`**, such as `EGERIA_LIST_EDITORS`. They rewrite the file on every run, and used to drop some of the settings that the compose files read.
- **Folder surveys and the clinical trials deliveries work on a new Linux install.** The start scripts make every folder the containers mount, so Docker no longer creates them owned by root. An existing Linux install needs its ownership put right once: see the upgrade notes.
- **A password you change right after a first install on Linux is kept**, quickstart and freshstart. The start scripts now let Egeria write to its user directory from the first start. Before, a changed password could be lost at the next restart. In quickstart, the next run of `./quick-start-local` still sets the passwords back to the shipped ones.
- **The *Loading content packs* notebook works in Freshstart.** It now finds the metadata store itself, whatever your organisation is called.
- **A notebook that Data Initialization has run can be run again in Jupyter**, quickstart and freshstart. The files it left could not be replaced, and it left a `debug_log.log` in the workbook folder.
- **Quickstart's Jupyter shows the `workbooks` folder again.**
- **Freshstart's Jupyter uses Freshstart's Egeria**, not quickstart's. Name the account for notebooks with `JUPYTER_EGERIA_USER` and `JUPYTER_EGERIA_USER_PASSWORD` in `compose-configs/egeria-freshstart/.env`.
- **The notebooks in `workbooks/` run**: user names, paths, missing definitions, broken links and the time allowed for a PostgreSQL survey are corrected, and server names come from the environment. The content pack notebook loads the Coco sample company only in quickstart. The Unity Catalog viewer and the Marquez notebook say what doesn't work yet.
- **`fresh-start-local` checks for `EGERIA_ADMIN_CALLER_PASSWORD` before it builds anything**, and says what to set.
- **The guides say what the Coco workbooks need**: Airflow and Marquez, with their ports, and the Data Hub set before clinical trials. They also say where to load content, when Egeria is ready, and how the secrets files are installed.
- **The Portal shows a rating of "not recommended"**, quickstart and freshstart. Before, it said "Rate ★", as if there were no rating. The average is of the ratings with stars, and the others are counted beside it.
- **The Call Dr. Egeria plugin starts with Quickstart's address**, `http://localhost:8800/sse`, instead of port 8000. For Freshstart, set 7800. An address already saved in the plugin's settings stays as it is. The copy in the Coco workbooks folder is now the same build.
- **My Egeria shows text in square brackets as typed**, with pyegeria 6.3.20.
- **The Portal guides give the right ports and addresses**, quickstart and freshstart, and say which environment has each tool.
- **The READMEs and the other guides give the right ports, addresses and links**, quickstart and freshstart. The commands for starting with Docker Compose by hand now include HTTPS, which the Portal needs.
- **The Resource Locator says in plain words when Egeria refuses a change**, quickstart and freshstart: a description, or a proposed or withdrawn meaning. Egeria's own message is under **Details**.
- **The Overview counts a server survey that couldn't open every database as completed**, quickstart and freshstart, and says how many there were. It used to count it as "unknown outcome", so its results were left out.
- **Proposing a glossary term as a meaning works again in the Resource Locator**, quickstart and freshstart, for resources and for columns. The page sent a property that Egeria doesn't accept on that link, so Egeria refused every proposal.
- **Adding a resource to a working set says when Egeria refuses** (**＋ Add to working set** in quickstart, **＋ Add to list** in freshstart). On a resource's own page in the Resource Locator, a refused add left the box unticked and said nothing. It now says "Not added" and why. Freshstart gives the reason in plain words, for a copy too.
- **The start script keeps files it didn't put there**, quickstart. `quick-start-local` and `quick-start-multi-host` no longer remove other files from Egeria's secrets folder.
- **Freshstart shows glossary terms on columns, and where a term is used.** The read asked for more than Egeria allows in one page, so it was refused and both looked empty. A failed read is now said.
- **A new demo gets its first admin account.** The Portal didn't act on `ADMIN_BOOTSTRAP_EMAIL` and
  `ADMIN_BOOTSTRAP_PASSWORD`, so no admin was created and nothing was logged. It now creates the account when it starts in
  demo mode and there is no admin yet. The address is stored in lower case, as sign-in looks it up, and if it already
  belongs to a user who isn't an admin, the log says so. Stopping the Portal now also shuts down its Dr.Egeria worker threads.
- **Freshstart's Admin pages work straight after an Egeria restart.** They keep an Egeria token for 20 minutes, and a restarted Egeria refuses its earlier tokens, so they could fail for that long. The Portal now asks Egeria whether it still accepts the kept token before using it, and signs in again only when Egeria answers 401.
- **The Portal signs in again after an Egeria restart**, quickstart. `POST /api/egeria-token` hands back the token it already made for the same sign-in while it has 15 minutes left. A restarted Egeria refuses its earlier tokens, so pages without an automatic token renewal (such as Local Dashboards and Audit) got a 401 on every reload, for up to 1 hour 45 minutes. The Portal now asks Egeria whether it still accepts a kept token before handing it back, and makes a new one only when Egeria answers 401. If Egeria is slow or can't be reached, the kept token stays in use. This change is in quickstart only. Freshstart's Portal does not reuse sign-in tokens.
- **Directory Layouts says when Egeria lists only some of a folder's violations**, quickstart and freshstart. A folder survey records the true total (`violationCount`) but lists at most `maxPathViolations` of them (100 by default), and the per-kind counts and the table were built from that list. Above the cap, the page now says "Egeria lists the first N of M violations", labels the per-kind counts "Of the first N listed", and never says "None of the 8 kinds of problem was found" or "The finding lists no violations" of a result whose count is above 0 (a survey set to list none). A request for action the list does not name no longer counts toward the per-kind counts.
- **The deltalake-spark sandbox starts, and Spark can use its storage.** Its MinIO images were removed from Docker Hub and Quay; it now uses the Milvus project's copy of the same release (`milvusdb/minio`), pinned by digest, and so does the Milvus stack. The `datalake` bucket is now created (the setup command was split into words, so only `set` ran); it is private, where the old command would have let anyone who can reach the port read it. The Hive metastore waits for its database schema instead of stopping with "Version information not found". Spark and Hive get the MinIO user and password from `.env` (Spark was sending the text `${MINIO_ROOT_USER}`, a 403). Managed tables work: they are kept in MinIO (`s3a://datalake/warehouse`), because the Hive metastore could not see the local folder Spark used. If you ran this stack before, your metastore keeps its earlier location for the default database, and an existing bucket keeps its public-read setting, until you change them or start with empty volumes. The Delta extension class name is corrected, in the README and `delta-test.py` too. MinIO is reached as `dl-minio`, because MLflow's MinIO was also called `minio` on the shared network. `SPARK_MASTER_UI_HOST_PORT` and `SPARK_WORKER_UI_HOST_PORT` move the web UIs when 8080 or 8081 is taken.
- **A new freshstart user's first sign-in asks for a new password again**: new and reset accounts start with expired credentials, and the sign-in page shows the change-password form only when the Portal recognises that refusal. Egeria now words it "Credentials expired for user ...", which the Portal didn't recognise, so it said "Invalid user ID or password" and the person was stuck. Egeria sends that wording only after checking the password, so a wrong password is still a plain refusal.
- **The DuckDB and MLflow images build again**, and both servers start and work.
  - DuckDB (`optional-associated-runtimes/duckdb`): `duckdb` 1.4.4 and `buenavista` 0.5.0 replace versions that could not be installed, and the start command names a module that exists. The `jdbc` extension and its Java runtime are gone, because DuckDB does not publish that extension; the README's Oracle section went with them. `duckdb` stays on 1.x, because Buenavista 0.5.0 cannot answer queries with DuckDB 2.
  - MLflow (`optional-associated-runtimes/mlflow`): 3.19.0 replaces 2.11.3, which has no numpy build for Python 3.14. The server now keeps its runs in the shared Postgres (`mlflow_db`) and its artifacts in MinIO. Before, its database and artifact settings reached it empty, so both stayed inside the container; runs recorded there are not carried over. MLflow 3 refuses requests for host names it does not know: set `MLFLOW_SERVER_ALLOWED_HOSTS` to reach it by the machine's name. It uses a new volume, `mlflow_artifacts`; with the settings as shipped, the old `minio_data` volume held nothing from MLflow. **If you had set `BACKEND_STORE_URI` and `ARTIFACT_ROOT` yourself,** back up `mlflow_db` before you start the new server (`pg_dump`): MLflow 3.19 upgrades a 2.11.3 database when it starts, and 2.11.3 can't use it afterwards. Artifacts saved before stay in `minio_data`, which is left as it is, and the new server doesn't show them. MinIO's own image was removed from Docker Hub, so MinIO now runs from the Milvus project's copy (`milvusdb/minio`), pinned by digest; MLflow reaches it as `mlflow-minio`, because the deltalake-spark stack also has a `minio` on the shared network.
- **The freshstart Portal home page shows who is signed in, with a Log out button**: it offered quickstart's Coco personas and hid Log out, because it treated every non-demo Portal as quickstart-local. Freshstart signs people in with their own Egeria accounts (server-managed auth), so the header now shows the user and Log out, and the persona controls are hidden.
- **Freshstart Admin can change users on a new install**: the Portal now receives `EGERIA_ADMIN_CALLER_PASSWORD` under the name the Admin pages read (it reached them only as `EGERIA_USER_PASSWORD`, so every user change was refused as "not configured"), and it finds the platform by its deployed implementation type, "OMAG Server Platform", as the Audit page does (it searched for that as a name, found only a content pack's `SolutionComponent` with it, and sent the user-account calls there).
- **Changing a user's account status on the Audit page works**, quickstart and freshstart. The account was sent without its request body, so Egeria never received it. **Needs an Egeria with odpi/egeria #9513**.
- **Editing a user in freshstart's Admin page can no longer remove groups it didn't show.** The form read roles and groups from the user list, which doesn't have those held through a named list, and sent back what was ticked. Since odpi/egeria #9513, Egeria takes that as the complete list and removes the rest. The form now reads them from Egeria, marks inherited ones, and sends roles or groups only when they were changed. The Portal adds the ones a choice brings with it through lists inside other lists, because Egeria refuses a list that leaves them out. If the account can't be read, they can't be changed.
- **An Egeria refusal is no longer shown as a success in freshstart's Admin page.** Egeria reports most refusals inside an HTTP 200 answer, which the create, edit, disable, reset-password and delete actions took as done. They now show Egeria's reason and leave the user file alone.
- **Favourites and the other shared Portal pages work for a signed-in freshstart user.** The handlers freshstart shares with quickstart call `get_current_user(request, db)` and read the user's id, email and verified; freshstart's `get_current_user` took only the request, so Favourites answered 500. It now accepts the extra argument, and a freshstart user carries those fields: the Egeria user id stands in for the id and the email, and a signed-in user is verified.
- **An optional watchdog build failure no longer stops the start**, quickstart. Under `set -euo pipefail`, `quick-start-local` ended when the optional `egeria-watchdog` image could not be built and none was there. Now the stack starts without the watchdog and says so. Building any missing image no longer fails on the unset `COMPOSE_BUILD_FLAGS` list.
- **Freshstart's The Catalog no longer goes blank on "Back"** after a View.
- **WB2 clinical trials can be run in one go.** "Run all" on a new Egeria could start a trial's data lake set-up before the trial's own set-up had finished. The data lake step then ended as Invalid, most of the trial data never loaded, and the notebook showed no error. Each step in `receive-data-from-hospitals.ipynb` now waits until its own work has completed (up to `ACTION_WAIT_SECONDS`, 300 s). A step that ends any other way stops the notebook and says which step it was, for which trial, and Egeria's message. Old Market Hospital's first onboarding is still refused, as the story intends: the notebook prints it as expected and carries on. The notebook can be run again on Egeria 6.4. On an earlier Egeria it can be run only once: nominating a hospital again ends its certification there, and Egeria does not renew it. A refusal for that reason says it looks like a second run.
- **Four more notebooks wait for their processes and stop when one fails.** `survey-and-catalog-uc.ipynb`, `survey-and-catalog-postgres.ipynb`, `build-egeria-ods.ipynb` and `setting-up-the-data-hub.ipynb` started processes and carried on, so a refused or failed one went unnoticed. Each now waits for every process, and stops with the step's name and Egeria's message if it does not complete. In the data store notebook the other subscriptions still go ahead first. When the Portal runs the data hub notebook in a batch, the batch reports it as failed, with that message. Each notebook says what happens if it is run again.
- **The Unity Catalog and PostgreSQL survey notebooks can be run from top to bottom.** Both used names that were never defined. The Unity Catalog notebook also used the provisioning processes' and elements' old names, and left out two values Egeria needs to create a volume. The PostgreSQL notebook showed the progress of a fixed, earlier run instead of the reader's own, and gave Egeria `localhost` as the server's address, which is Egeria's own container.
- **The clinical trials workbook waits for the processes that setting up a trial creates.** `receive-data-from-hospitals.ipynb` looked up each new project's nominate-hospital, set-up-data-lake, certify-hospital and onboard-hospital processes before set-up-clinical-trial had created them in the background, and its helpers carried on with "No elements found" until a `TypeError` many cells later. A new `wait_for_element_guid` looks again with back-off for up to `PROCESS_WAIT_SECONDS` (120 s) and then stops with an error that names the process. The helpers raise instead of returning `None`. Set-up still runs for every project on every run: it finds each element before it creates it, so a re-run finishes the half-done projects without duplicating them.
- **Egeria's names draw as sent in the Portal's diagrams**, quickstart and freshstart. Pele, the default renderer, read a node label as YAML then markdown, so a directory layout pattern with a raw backslash (`run_{n:\d+}`) failed the whole diagram and went to the Kroki backup, and names such as `*.log` or `__init__.py` lost their `*` or `_` with no error. `static/egeria-diagrams.js` now writes those characters as Mermaid entity codes for Pele. For Kroki it turns Egeria's `#92;` (written since odpi/egeria#9500) back into an escaped backslash, which mermaid.js otherwise dropped (`\.` drew as `.`), and escapes property lines after the name too. Over the Kroki rate limit, the page gives the server's sentence instead of "HTTP 429".
- **`quick-start-local --demo` on a host with IPv6 no longer publishes JupyterHub on `[::]:8888`** ([#926](https://github.com/odpi/egeria-workspaces/pull/926)). The IPv6 overlay is now added before `egeria-quickstart-demo.yaml`, whose port resets then also remove the IPv6 entries.
- **Freshstart Portal fixes** ([#905](https://github.com/odpi/egeria-workspaces/pull/905)): the home page points at freshstart's ports, not quickstart's; `/api/collections/by-type` is served; the Perspectives list and detail routes work again.
- **Portal fixes** ([#911](https://github.com/odpi/egeria-workspaces/pull/911)):
  - The Catalog lists only an asset's own relationships, not every relationship in its subgraph.
  - Dr.Egeria execute runs as the sign-in token's user.
  - Egeria's 403 is told apart from a refused sign-in by exception class and code, not message text, so operations, glossary and The Catalog no longer answer every auth error with "session expired".
  - Insights' exhaustive searches page to an empty page, not a short one, and a complete count is not called "exact".
  - Statements of Applicability are linked from other screens; a collection's non-collection members open.
  - The Resource Locator page is served with `Cache-Control: no-store`.
- **The Overview's karma leaderboard says when it could not be read**, instead of "Loading…" for good ([#917](https://github.com/odpi/egeria-workspaces/pull/917)).
- **The Local Dashboards tutorial's Dr.Egeria commands run**: three of the six on the page failed. The Coco workbooks no longer put an older pyegeria into the Jupyter that other notebooks use ([#1025](https://github.com/odpi/egeria-workspaces/pull/1025)).
- **Airflow starts quickly when it has many old logs**, and removes logs older than 7 days (`AIRFLOW_LOG_RETENTION_DAYS`) ([#972](https://github.com/odpi/egeria-workspaces/pull/972)).
- **The Jupyter image builds again** on a machine that has never built it ([#974](https://github.com/odpi/egeria-workspaces/pull/974)).
- **Links from workbook 5 to other files work on any machine**, and a sample notebook no longer shows an old token in its output.
- **Freshstart's Admin user list shows each person's roles and groups.** The Roles column showed a dash for a role given in Admin, because Egeria keeps it in the role's own list rather than in the person's entry. The list now counts them as Egeria does, inherited ones included.
- **A platform address may end in a slash**, quickstart and freshstart. The Portal accepted one, but the calls it then made to Egeria were refused. The slash is now dropped.

### Security
- **The demo database login's password is generated.** It comes from `DEMO_DB_PASSWORD` in `shared-infra/.env`, one value for
  both stacks; the start scripts set the login to match just before they recreate the Portal, which connects by container
  name. Without it the Portal says which setting is missing, and sign-in says it isn't available right now.
- **The Portal's Kroki diagram route is rate-limited**, quickstart and freshstart: `POST /api/diagrams/mermaid` takes 60 draws a minute per client (`DIAGRAM_LIMIT`, keyed on the real client address as the sign-in limits are). Any signed-in user could send it source, and each draw is a headless-browser render on the host. Pele draws in the browser and is not affected; only the Kroki backup counts, or every diagram where the renderer is set to Kroki.
- **The freshstart Portal has a server-side sign-in gate** ([#912](https://github.com/odpi/egeria-workspaces/pull/912)). Before it, a read route answered a caller with no session as the Portal's service user.
- **`/api/egeria-token` needs a signed-in user when no password is sent** ([#907](https://github.com/odpi/egeria-workspaces/pull/907)). On freshstart, an empty request used to mint a token for the service user.
- **Neither stack publishes its MCP token** ([#914](https://github.com/odpi/egeria-workspaces/pull/914)). `MCP_ACCESS_TOKEN` is generated into `.env` and kept; the value that used to be published is refused; on freshstart, unset means MCP is off.
- **The auth routes are rate-limited again, per real client IP** ([#914](https://github.com/odpi/egeria-workspaces/pull/914)). In the Helm chart the Portal trusts `X-Forwarded-For` only from its Apache pods ([#915](https://github.com/odpi/egeria-workspaces/pull/915)).
- **Freshstart's caches key on the presented credential**, not a bare `?user_id=` ([#914](https://github.com/odpi/egeria-workspaces/pull/914)).
- **Report-spec reads run as the signed-in user**, and the report-spec sync status names no skipped spec or zone to non-admins ([#911](https://github.com/odpi/egeria-workspaces/pull/911)).
- **With no token and no sign-in required, Dr.Egeria uses the service password, never a built-in one** ([#911](https://github.com/odpi/egeria-workspaces/pull/911)).
- **`quick-start-local --demo` no longer echoes the Resend API key** as it is typed ([#911](https://github.com/odpi/egeria-workspaces/pull/911)).
- **Passwords stay out of command lines, logs and open log pages** in the Portal ([#1000](https://github.com/odpi/egeria-workspaces/pull/1000)).
- **Chart definitions are checked before the Portal draws them** ([#957](https://github.com/odpi/egeria-workspaces/pull/957)), and diagrams are drawn in Mermaid's strict mode ([#929](https://github.com/odpi/egeria-workspaces/pull/929), [#930](https://github.com/odpi/egeria-workspaces/pull/930)).

### Removed
- **Eight sustainability documents that belong to other publishers** (S&P Global, the GHG Protocol, the Pharmaceutical Supply Chain Initiative, NHS England and CCaLC). The README in `exchange-quickstart/loading-bay/Sustainability Files` links to each one and says who published the files that remain.
- **The Airflow 2 compose file** in `optional-associated-runtimes/airflow-marquez/`. The Airflow 3 runtime replaced it.

## [6.3] - 2026-11-19

This release goes with Egeria 6.3 and needs pyegeria 6.3.0 or later. [RELEASE_NOTES.md](RELEASE_NOTES.md) summarizes the main changes.

### Added
- **`egeria-upgrade-reset`, a host-only CLI for upgrading or resetting the quickstart Egeria** (`compose-configs/egeria-quickstart/bin/`). `plan` reads the state and changes nothing; `apply` runs the steps, resumably, with each step's evidence in a state file: disk check (15 GB), re-pin and build (with a rollback tag), stop RE and EA, stop the platform, a verified backup (gzip test, end marker, sha256), the clear (checkpoint: type the database name; SQL shared with `reset-egeria-db.sh` in `reset-egeria-db.sql`), a secrets sync that prints account names only (while the platform is stopped), `compose up --force-recreate` on the new image (never `docker start`) with the stale-mount check before the heal can start, the heal wait, restarting RE and EA through their launcher scripts (or marking the step for a person), read-only checks (PASS / FAIL / NOT MEASURED, and CHANGED for a classification count that moved with a new image) and a record. It refuses to run from another checkout than the deployment's unless told to. Run-once steps need `--redo` and the step's name typed. The Portal's **Admin → Data Initialization** shows the last reset, read only (`GET /api/admin/egeria-resets`, table `demo.egeria_resets`). See *Upgrading or resetting the quickstart Egeria*.
- **After an Egeria reset, the hand-run seeds now heal on their own.** Data Initialization gains two batches: `egeria-held-specs` (the report-spec consumer folders, then the Portal's held specs; safe to re-run) and **Security**. **Useful Dashboards** is on by default (owner: "Yes, ON (Recommended)"). `_folder_order.json` runs Dashboard Folders, then `egeria-held-specs`, then Useful Dashboards. Each of these batches' canary is the last element it creates, so a batch that stops part-way shows as not healed. A batch can declare **manual steps**; the saved query behind the Catalog Health "Assets with No Lineage" tile must be refreshed once by a signed-in user, and `/api/bootstrap/status` reports it as done, pending or not checked. The two 2026-11-11 fix-up documents moved to `dr-egeria-archive/2026-11-11/` (never run on a clean Egeria).
- **Tutorials: Report Specs and Analytic Functions**, and refreshed Local Dashboards and Saved Queries tutorials (`portal-docs/tutorials/`). *Report Specs: Local and Held in Egeria* covers user spec files, precedence (local > egeria > builtin), `Create Report Spec`, consumer folders and the sync. *Add and Use Analytic Functions* covers writing a function and registering it in Jupyter, the quickstart Portal, freshstart and Egeria Advisor. Local Dashboards now explains the "not visible to you" tile for a Report in a zone the viewer cannot see. Local Dashboards, the Query tool and the Egeria report-spec sync are marked quickstart only. *Worked Examples* gives several end-to-end examples of different kinds for each area, with input, steps and output.
- **Docs brought up to date for pyegeria 6.2.37/6.2.38 and the Portal changes of 2026-11-11.**
  - *Report Specs* tutorial, new Part C: which output type for which surface (Portal, Trellis and the terminal render; MCP and A2A take un-rendered DICT; JSON is raw Egeria output; at most two levels in a table; TREE-VIEW later); what 6.2.37 changed in rendered output (LIST cells drawn by what the value is, classifications "A, B", `False` and `0` shown, "Showing the first N…; more may exist"); the column settings `render`, `max_items`, `max_lines` and `label`; the opt-in `table_shape="structured"` and `dict_shape="native"`; DOCUMENT output and the DCAT catalog.
  - *Local Dashboards* tutorial and tool page: dashboard folders and "Used by"; how results look in a tile (scrolling tables with a sticky header, line breaks in cells, whole-row caps with "first N of M rows", named hidden columns, the real-scope note); a worked example on the CDO sheet's register tiles; troubleshooting rows for each.
  - *Worked Examples* R6 to R9 (a LIST register with lists in cells, column render settings, native values for a program, a DCAT catalog); *Egeria Explorer* notes on what a result looks like and the type API without `user_id`; *Saved Queries* tile column limit.
- **Report specs are organised by the tools that use them (consumer folders)**. The root collection `RootCollection::ReportSpecs` holds one folder per tool (`ReportSpecFolder::Consumer::<Portal|EgeriaAdvisor|ResourceExplorer|Pyegeria|MyEgeria|Jupyter>`); putting a spec in a tool's folder publishes it to that tool. `egeria-held-specs/REPORT_SPEC_CONSUMER_FOLDERS.dr-egeria.md` builds the tree. The Portal reads `ReportSpecFolder::Consumer::Portal` (the old `ReportSpecFolder::EgeriaPortal`, renamed in place).
  - **Egeria Explorer's Report Specs view** shows a **Used by** chip row on each spec and a consumer filter, including "Used by none". It says "not read" (with the reason) when the consumer folders could not be read, and "not tracked" for built-in and local specs; with pyegeria 6.2.32 or earlier every spec says "not read".
  - See *Upgrade notes* in RELEASE_NOTES.md for other deployments' Egeria.
- **Classifications are organised by Egeria's classification purpose.** Egeria now gives every classification type a purpose too. It has six: Governance, Governance Implementation, Category, Descriptive, Analytical and Management. Each is its own group, followed by any purpose the Portal doesn't recognise ("Not recognised: X") and then "No purpose reported".
  - **Egeria Explorer's Type Explorer:** classification type pages show the purpose and Egeria's description. An entity type's Classifications tab groups by purpose, with purpose filter chips and a Purpose column in the flat view. The sidebar's CLASSIFICATIONS list is grouped into folded purposes.
  - **Detail panels, Data Mesh and The Catalog:** the Classifications section groups an element's classifications by purpose.
  - **Servers that report no purposes** keep the flat lists, with a one-line note.
  - **API:** `/api/types` classifications carry `classificationPurpose` (and `classificationPurposeUnrecognised` for a value the Portal doesn't know), and the new `GET /api/types/classification-purposes` returns the type → purpose map.
  - **Security:** `/api/types`, `/api/types/names`, `/api/types/relationship-purposes` and `/api/types/classification-purposes` no longer take a `user_id` query parameter. With the service password it could sign in as any demo persona; they now use the caller's Egeria token, else the service account.
  - See *Classification purposes* in the Egeria Explorer docs.
- **Relationships are organised by Egeria's relationship purpose** ([#752](https://github.com/odpi/egeria-workspaces/pull/752) and a follow-up). Egeria gives every relationship type a purpose; the portal groups the eleven purposes into six families (Composition, Governance & Description, Organization, Associations, Design & Deployment, Operations) plus Unclassified.
  - **Egeria Explorer's Type Explorer:** relationship type pages show the purpose, Egeria's description and an anchored-graph chip. An entity type's Relationships tab groups by family, with purpose filter chips. The sidebar's RELATIONSHIPS list is grouped into folded families.
  - **Detail panels, Data Mesh and The Catalog:** relationships are grouped into families that start folded and remember being opened. Purpose badges appear where they add information.
  - **Servers that report no purposes** keep the flat lists, with a one-line note.
  - **API:** `/api/types` relationships carry `relationshipPurpose`, and the new `GET /api/types/relationship-purposes` returns the type → purpose map.
  - See *Relationship purposes* in the Egeria Explorer docs.
- **Every column and pane width in the portal can be changed by the user, and is remembered per page.**
  - **Panes:** the shared `useResizable` hook remembers each pane's width and lets it grow to the window width minus 200px; most panes were capped at a fixed 420–900px. All 47 resizable panes use it, including Data Mesh's detail pane (was a private hook capped at 640px).
  - **Tables, grids and drawers:** the new `static/egeria-resize.js`, loaded by every portal page, adds:
    - drag-to-resize table columns (double-click an edge to reset)
    - draggable splits for the dashboard pages' column grids (Overview, Resource Browser, Governance Metrics, Local Dashboards), which still collapse to one column at their responsive breakpoints
    - a draggable left edge on the Overview drawer
  - **New handle:** Egeria Explorer's Python API sidebar (was fixed at 270px).
- **The Catalog's Infrastructure section has a tab for each direct subtype of `Infrastructure`**, read from Egeria's type system, so a newly defined subtype (for example `Equipment`) gets its own tab. An "All Infrastructure" tab is added when Infrastructure has several subtypes or can have instances of its own. New endpoint `GET /api/tech-catalog/infrastructure/types`; `GET /api/tech-catalog/infrastructure` takes `?type_name=` (default `ITInfrastructure`).
- **Egeria Explorer's Type Explorer shows inheritance for relationships and classifications**: the Relationships tab has the same Show inherited toggle as Properties, with an own/total count and an "own" badge. A new Classifications tab lists every classification the type can carry and the type in its supertype chain that makes it valid.
- **`quick-start-local` starts Airflow and Marquez with the demo**: new `--with-airflow-marquez` and `--skip-airflow-marquez` flags (on by default with `--demo`, off otherwise). Their ports stay on `127.0.0.1` even when the demo binds `0.0.0.0`, because Airflow's admin login can run arbitrary code and Marquez has no login. `airflow-marquez.yaml` now maps `host.docker.internal` to the host gateway so Airflow and Marquez reach the shared Postgres on native Docker Engine (Linux).
- **Airflow's OpenLineage events reach Egeria as well as Marquez**: `openlineage.env` defaults to the composite transport (Marquez directly, and Egeria through the shared-infra OpenLineage proxy and the `openlineage.events` Kafka topic). A new "OpenLineage Events" bootstrap batch runs `HarvestOpenLineageEvents::CreateAsCatalogTargetGovernanceActionProcess` to catalog that topic, and the portal's bootstrap monitor redoes it after a demo reset. Airflow's events also carry information supply chain information.
- **Dr.Egeria templates for the Security Officer commands** (`Create Statement of Applicability`, `Link Control Applicability`) and for the Business Capability commands (`Business Capability`, `Business Capability Dependency`, `Digital Support`), with their sections in the portal's `templates-basic` page.
- **Coco Pharmaceuticals content**: security support, sustainability reference data, and more resilient batch loading for the Coco Data Hub, clinical trials and strategic digital products workbooks (0, 1 and 3).
- **Tutorials are part of the Portal Docs**: the Local Dashboards, Digital Product & Subscription and Saved Queries tutorials moved from `PyegeriaWebHandler/` to `portal-docs/tutorials/`, so they are served at `/docs/` with a Tutorials section and overview page on the docs hub. Their screenshots live in `portal-docs/images/`, and the docs viewer now resolves images relative to each page.
- **Saved Queries tutorial** (`portal-docs/tutorials/saved-queries.md`): builds, saves and refreshes a query in the Query tool, then shows its results set on a Local Dashboard through a `Collection Members` report. It has screenshots (`portal-docs/images/saved-query-*.png`), diagrams and links to and from the Local Dashboards tutorial.
- **Coco systems feed Egeria, and Egeria feeds an operational data store** ([#870](https://github.com/odpi/egeria-workspaces/pull/870)).
  Egeria subscribes to the Coco products for people, roles, user identities, departments and locations, and the new
  Airflow DAG `coco_subscriptions_egeria` loads them into Egeria. A new `egeria_ods` database in the shared PostgreSQL,
  with a `provisioner` role, is set up to receive Egeria's own digital products, one table per product; tables arrive
  once Egeria's daily refresh subscriptions run on a schedule. `ensure-shared-infra.sh` runs `init_egeria_ods.sql` on
  every start, creating only what is missing. The Open Lineage Cataloguer's account now defines `publishZones` (empty),
  because from Egeria 6.3 publishing fails for an account that doesn't define it.
- **Dashboards held in Egeria.** Dashboard sheets and their tiles can be held in Egeria as Egeria 6.3 Dashboard
  elements with an owner, behind a token-only dashboards API ([#818](https://github.com/odpi/egeria-workspaces/pull/818)).
  Local Dashboards shows a folder tree of Egeria-held sheets with a Used by row
  ([#829](https://github.com/odpi/egeria-workspaces/pull/829), [#830](https://github.com/odpi/egeria-workspaces/pull/830)).
  Report tiles pin a collection by qualifiedName ([#824](https://github.com/odpi/egeria-workspaces/pull/824)).
  Server-side result and sheet caches keep placements quick
  ([#814](https://github.com/odpi/egeria-workspaces/pull/814), [#815](https://github.com/odpi/egeria-workspaces/pull/815)).
- **Four ready-made dashboard sheets and repository trend tiles** in the demo ([#826](https://github.com/odpi/egeria-workspaces/pull/826)).
- **Report spec declarations, resolution and refusals in the Portal**: each spec shows what it declares, whether it
  can run and why not ([#809](https://github.com/odpi/egeria-workspaces/pull/809)); the Portal supplies a spec's
  inputs by role ([#806](https://github.com/odpi/egeria-workspaces/pull/806)).
- **Resource Browser** phases 1 to 3 and the contents view: a page per resource, search, home, browse, working sets and
  team sharing ([#620](https://github.com/odpi/egeria-workspaces/pull/620), [#621](https://github.com/odpi/egeria-workspaces/pull/621),
  [#622](https://github.com/odpi/egeria-workspaces/pull/622), [#625](https://github.com/odpi/egeria-workspaces/pull/625)).
  **Curation Coverage** tile ([#628](https://github.com/odpi/egeria-workspaces/pull/628)).
- **Overview**: Trellis perspectives, `asset_composition`, background measurement of slow sections
  ([#788](https://github.com/odpi/egeria-workspaces/pull/788), [#793](https://github.com/odpi/egeria-workspaces/pull/793),
  [#790](https://github.com/odpi/egeria-workspaces/pull/790)).
- **Lineage Explorer** hop limit and cut markers ([#749](https://github.com/odpi/egeria-workspaces/pull/749)).
- **Resource Locator**: search on columns, attributes and data fields; several kinds at once; hover help on terms;
  set, change and clear Data Scope; create and edit Data Lenses that govern working sets ([#889](https://github.com/odpi/egeria-workspaces/pull/889)).
- **The Overview marks unconfirmed figures**: "at least N" or "N found", with the reason, when paging can't confirm
  a count read to the end, in the counts, viewer totals and the Ownership and Semantic Grounding tiles
  ([#890](https://github.com/odpi/egeria-workspaces/pull/890)).
- **Resource Locator follow-ups**: Browse by folder, search keyword and category; glossary terms as a search kind;
  Browse lists filtered by a Data Lens; select several results and add them to a working set; a breadcrumb back to the
  list with its search, filters, scroll and Show-more rows; "Resource Locator Home"; a Data Scope year, month or day means the whole of it;
  emptying a scope or pressing Clear clears it, after asking ([#893](https://github.com/odpi/egeria-workspaces/pull/893), [#894](https://github.com/odpi/egeria-workspaces/pull/894)).
- **Working sets**: called "working set" throughout (PO-42); the owner can delete one after a plan and a confirm, members
  are never deleted, and Resource Explorer's own sets are refused (PO-43, [#895](https://github.com/odpi/egeria-workspaces/pull/895)).
- **Mermaid Expand viewer** ([#781](https://github.com/odpi/egeria-workspaces/pull/781)).
- **Filter and sort** on long relationship and property lists, and on schema, column and attribute-index tables
  ([#656](https://github.com/odpi/egeria-workspaces/pull/656), [#657](https://github.com/odpi/egeria-workspaces/pull/657));
  **View buttons** on schema rows and related elements ([#709](https://github.com/odpi/egeria-workspaces/pull/709)).
- **Collections grouped by type** ([#816](https://github.com/odpi/egeria-workspaces/pull/816), [#817](https://github.com/odpi/egeria-workspaces/pull/817)).
- **Data initialization runs notebooks** and scans roots for manifests ([#662](https://github.com/odpi/egeria-workspaces/pull/662)),
  with notebook docs and Data Hub notebooks ([#664](https://github.com/odpi/egeria-workspaces/pull/664),
  [#685](https://github.com/odpi/egeria-workspaces/pull/685)); usage workload batch ([#684](https://github.com/odpi/egeria-workspaces/pull/684)).
- **Workbenches isolated behind an egress allow-list** ([#733](https://github.com/odpi/egeria-workspaces/pull/733));
  evict a stuck workbench ([#739](https://github.com/odpi/egeria-workspaces/pull/739)).
- **Egeria Advisor service account** `egeriaadvisornpa` ([#828](https://github.com/odpi/egeria-workspaces/pull/828));
  Phoenix compose ([#645](https://github.com/odpi/egeria-workspaces/pull/645)); optional TestGen runtime
  ([#663](https://github.com/odpi/egeria-workspaces/pull/663)); Governance Engine view service
  ([#639](https://github.com/odpi/egeria-workspaces/pull/639)); Pepys (see PR [#636](https://github.com/odpi/egeria-workspaces/pull/636));
  Pasteur in the nanny daemons ([#822](https://github.com/odpi/egeria-workspaces/pull/822)).
- **Coco content**: Chief Data Officer dashboard for Jules Keeper ([#780](https://github.com/odpi/egeria-workspaces/pull/780)),
  Airflow DAGs ([#653](https://github.com/odpi/egeria-workspaces/pull/653)), system data layer
  ([#660](https://github.com/odpi/egeria-workspaces/pull/660)).
- **Dr.Egeria templates** for report specs and dashboards ([#803](https://github.com/odpi/egeria-workspaces/pull/803)).
- **Heap dump** when the platform runs out of memory ([#773](https://github.com/odpi/egeria-workspaces/pull/773));
  `pg_stat_statements` on the shared Postgres ([#804](https://github.com/odpi/egeria-workspaces/pull/804)).
- **DCAT support**: DCAT configuration for the quickstart and freshstart metadata stores and integration daemons,
  with loading-bay `dcat/` folders ([#849](https://github.com/odpi/egeria-workspaces/pull/849)); an OpenLineage log store notebook, and Pasteur in the nanny daemons
  ([#847](https://github.com/odpi/egeria-workspaces/pull/847)).
- **One renderer for pyegeria's structured TABLE** (`egeria-table.js`); Local Dashboards and Report Specs draw TABLE
  results from the structured shape ([#855](https://github.com/odpi/egeria-workspaces/pull/855), [#856](https://github.com/odpi/egeria-workspaces/pull/856)).
- **Data Initialization batch status**: each batch shows its status, one run per batch at a time; best-practice docs
  for the Data Initialization notebooks ([#883](https://github.com/odpi/egeria-workspaces/pull/883)).
- **Statements of Applicability view** in Egeria Explorer: an implementation summary and a sortable, filterable table
  of controls ([#882](https://github.com/odpi/egeria-workspaces/pull/882)).
- **Coco sample statement of applicability** for ISO/IEC 27001 ([#881](https://github.com/odpi/egeria-workspaces/pull/881)).
- **Dr.Egeria templates for Egeria 6.3**: Limit Result by Status lists the five element statuses, lifecycle filters
  are added, deployment status uses `REJECTED`, and activity status gains `FOR_INFO`. The templates match pyegeria
  6.3.0's ([#887](https://github.com/odpi/egeria-workspaces/pull/887)).
- **A Dr.Egeria best-practices doc** with the same status values ([#887](https://github.com/odpi/egeria-workspaces/pull/887)).
- **`init_trellis.sh`** creates the Trellis role and database from `PGVECTOR_PASSWORD`, and `gen-env.sh` generates
  that password for a brand-new install. The shared-infra README covers creating the role on an existing volume and
  setting or changing its password (TR-27, [#887](https://github.com/odpi/egeria-workspaces/pull/887)).
- **The 16 MetadataExpert Dr.Egeria templates** (type and enum definitions, instances, classify, link and publish,
  Update Relationship, Count Metadata Elements), the same as pyegeria 6.3.0's ([#888](https://github.com/odpi/egeria-workspaces/pull/888)).
- **Coco security operational data store**: `init_security_ods.sql` creates `security_ods`, which only `provisioner`
  (delivery) and `surveyor` (read) can connect to, and `ensure-shared-infra.sh` runs it on every start. The Security
  Observability subscription moves to a new workbook run as Ivor Padlock, because Peter Profile can't see the security
  zone; the OpenLineage notebook joins the Data Hub batch. `4. keeping-safe` gains Simon Burr's STRIDE threat models
  for the Batch Manufacturing and Release supply chain, with links from four Austin systems
  ([#896](https://github.com/odpi/egeria-workspaces/pull/896)).

### Changed
- **Data Mesh uses the shared relationship components** from `static/egeria-shared-ui.js` instead of private copies, so its rows also show each related element's description. Its detail pane uses the shared resize hook, so it can be dragged up to the window width minus 200px (it stopped at 640px) and remembers its width.
- **The `pyegeria` floor was raised to 6.2.11** in the pyegeria-web and Jupyter/my-egeria images (quickstart and freshstart), and has been raised since: on 2026-11-10 the quickstart Portal requires `pyegeria>=6.2.28` (it runs 6.2.32) and freshstart's is capped at `>=6.2.21,<6.2.27`. 6.2.11 adds the Business Capability commands, routes deprecated wrappers of removed Egeria endpoints to their replacements, and makes `get_platform_organization` read `/api/public/app/info`.
- **`call-dr-egeria` Obsidian plugin dependencies updated** (`npm audit` now reports 0 vulnerabilities, down from 8 advisories including 1 critical); the committed `node_modules` and bundled `main.js` were rebuilt. Supersedes Dependabot PRs #650, #665, #678, #689, #690, #696 and #697.
- **README**: the OpenSSF Scorecard badge now links to this repository's scorecard (it pointed at `odpi/egeria`), the license badge points at this repository, and the Airflow/Marquez and Unity Catalog startup flags are documented.
- **Breaking for Trellis deployments: `TRELLIS_DB_CREDENTIAL_KEY` is required** in the Trellis `.env` and the Prefect
  Resource Explorer worker's `.env.re-worker`. Stored database passwords no longer become unreadable when a container
  is recreated; re-enter each one once. An older `RE_DB_CREDENTIAL_KEY` takes precedence ([#894](https://github.com/odpi/egeria-workspaces/pull/894)).
- **The shared-infra README says to re-run the other stack's start script** after the `provisioner` password changes,
  on a host that runs both the quickstart and a freshstart (TR-28, [#894](https://github.com/odpi/egeria-workspaces/pull/894)).
- **Freshstart pins the released `egeria-platform:6.3`**, at the same digest as the quickstart. Both start scripts
  re-pin the image their Dockerfile uses, and `pin-latest-digest.sh` fails when it finds nothing to re-pin
  (TR-36, [#897](https://github.com/odpi/egeria-workspaces/pull/897)).
- **The start scripts say what "healthy" means**: the platform's web server is up, and Egeria's servers need about 4
  more minutes ([#897](https://github.com/odpi/egeria-workspaces/pull/897)).
- **Platform**: quickstart and freshstart on Egeria 6.3-SNAPSHOT; the quickstart pin tracks the Pasteur build
  ([#647](https://github.com/odpi/egeria-workspaces/pull/647), [#748](https://github.com/odpi/egeria-workspaces/pull/748),
  [#740](https://github.com/odpi/egeria-workspaces/pull/740), [#798](https://github.com/odpi/egeria-workspaces/pull/798),
  [#800](https://github.com/odpi/egeria-workspaces/pull/800), [#805](https://github.com/odpi/egeria-workspaces/pull/805),
  [#808](https://github.com/odpi/egeria-workspaces/pull/808), [#810](https://github.com/odpi/egeria-workspaces/pull/810),
  [#827](https://github.com/odpi/egeria-workspaces/pull/827)).
- **Bearer tokens last two hours** ([#651](https://github.com/odpi/egeria-workspaces/pull/651)).
- **Analytic functions and metric paths by registered name** ([#741](https://github.com/odpi/egeria-workspaces/pull/741),
  [#742](https://github.com/odpi/egeria-workspaces/pull/742), [#743](https://github.com/odpi/egeria-workspaces/pull/743),
  [#811](https://github.com/odpi/egeria-workspaces/pull/811)).
- **Dashboard placements**: `presentationStyle` replaces `emphasis`; MeasurementSpecification references become
  relationships (docs: [#796](https://github.com/odpi/egeria-workspaces/pull/796), [#795](https://github.com/odpi/egeria-workspaces/pull/795)).
- **Freshstart catches up with the quickstart**: shared helper modules and 11 handlers
  ([#891](https://github.com/odpi/egeria-workspaces/pull/891)), then the Overview, with pyegeria 6.3.0 or later
  replacing the earlier cap below 6.2.27 ([#892](https://github.com/odpi/egeria-workspaces/pull/892),
  [#807](https://github.com/odpi/egeria-workspaces/pull/807)).
- **pyegeria image floors** raised step by step to 6.2.24 ([#667](https://github.com/odpi/egeria-workspaces/pull/667),
  [#680](https://github.com/odpi/egeria-workspaces/pull/680), [#688](https://github.com/odpi/egeria-workspaces/pull/688),
  [#695](https://github.com/odpi/egeria-workspaces/pull/695), [#707](https://github.com/odpi/egeria-workspaces/pull/707),
  [#712](https://github.com/odpi/egeria-workspaces/pull/712), [#731](https://github.com/odpi/egeria-workspaces/pull/731),
  [#736](https://github.com/odpi/egeria-workspaces/pull/736), [#751](https://github.com/odpi/egeria-workspaces/pull/751),
  [#772](https://github.com/odpi/egeria-workspaces/pull/772), [#789](https://github.com/odpi/egeria-workspaces/pull/789),
  [#802](https://github.com/odpi/egeria-workspaces/pull/802)).
- **Shared infrastructure**: autoheal started and Postgres checkpointing tuned ([#686](https://github.com/odpi/egeria-workspaces/pull/686));
  Airflow lineage to Egeria only ([#784](https://github.com/odpi/egeria-workspaces/pull/784)); Kafka's own server logs
  capped by size ([#820](https://github.com/odpi/egeria-workspaces/pull/820)).
- **Dependencies**: Dependabot and consolidated bumps ([#652](https://github.com/odpi/egeria-workspaces/pull/652),
  [#708](https://github.com/odpi/egeria-workspaces/pull/708), [#718](https://github.com/odpi/egeria-workspaces/pull/718),
  [#737](https://github.com/odpi/egeria-workspaces/pull/737), [#757](https://github.com/odpi/egeria-workspaces/pull/757)
  to [#771](https://github.com/odpi/egeria-workspaces/pull/771)); Actions bumps ([#542](https://github.com/odpi/egeria-workspaces/pull/542),
  [#543](https://github.com/odpi/egeria-workspaces/pull/543), [#596](https://github.com/odpi/egeria-workspaces/pull/596),
  [#764](https://github.com/odpi/egeria-workspaces/pull/764), [#765](https://github.com/odpi/egeria-workspaces/pull/765)).
- **pyegeria 6.3.0 is the quickstart's minimum**, in the four Dockerfiles and `requirements.txt` ([#887](https://github.com/odpi/egeria-workspaces/pull/887)).
- **The Portal's report-spec consumer folder is found by its qualified name**, not a hard-coded GUID (RK-22, [#887](https://github.com/odpi/egeria-workspaces/pull/887)).
- **The shared Postgres service gains a `PGVECTOR_PASSWORD` setting**, so the first start after upgrading recreates
  the `egeria-shared-postgres` container once. Data and existing passwords are kept ([#887](https://github.com/odpi/egeria-workspaces/pull/887)).

### Fixed
- **The Portal shows pyegeria's notes beside a result.** pyegeria 6.2.37 returns words beside a result in `notes`, for example "Showing the first 100: the query stopped at its page size of 100; more may exist." for a query that filled its page. The Portal received them but never showed them, so a capped DICT or TABLE result read as the whole answer. They now show, escaped, one per line, under every Local Dashboards tile, in the drill-down drawer and in Egeria Explorer's Run Report panel; a result without notes looks as before.
- **Local Dashboards no longer cuts long tables mid-row, or says a scoped placement has no scope.** A long LIST or TABLE result was cut at 20,000 characters, so the CDO Governance Metric Register showed 12 of its 46 rows, followed by the note "this placement has no query scope", although it is scoped by `search_string`. Tables are now capped only at whole rows (1,000 rows or about 1 MB each; they scroll inside the tile) with "Showing the first N of M rows (this tile's render limit)". The 20,000-character cap applies only to text outside tables, and its note names the placement's real scope or says it has none.
- **`<br>` in markdown table cells shows as a line break, not as the text "&lt;br&gt;".** pyegeria 6.2.37 writes `<br>` in table cells for newlines in a value and between LIST bullets (for example the CDO register tiles). The renderers in Local Dashboards and the shared `renderMd` (The Catalog, the Explorer's Report Specs and other pages), in quickstart and freshstart, now turn back only the exact escaped forms of `<br>`, `<br/>` and `<br />` in table cells; everything else stays escaped. Needed before the Portal moves to pyegeria 6.2.37.
- **Local Dashboards: large tables scroll inside their tile.** Tables scroll vertically past 420px and sideways when wide, with always-visible scroll bars and a header row that stays in view; tables with five or more columns keep a 120px minimum column width instead of wrapping every few characters. Column widths stay draggable. The drill-down drawer's tables stop at 70% of the window height, so their header stays in view too. JSON/DICT results now show up to 200 rows and 20 columns (was 25 and 8, with extra columns dropped silently); anything beyond is counted, and hidden columns are named. Small tables are unchanged.
- **The Catalog no longer goes blank when Namespaces, Survey Types or Governance Processes is opened before a connection exists** (a fresh visitor with no persona chosen). Those views read the connection settings while they were still empty; they now load with the server's defaults, as the other sections do.
- **Related-element rows no longer clip their "View →" button in narrow panes.** Badges and actions wrap under the element name. In Data Mesh's default 380px detail pane, 58 of 60 buttons on a busy product were cut off.
- **The Catalog's Survey Annotations detail pane dragged the wrong way**: it sits to the right of its divider, so dragging left now widens it.
- **OpenSSF Scorecard workflow never ran, so the README badge showed "invalid repo path".** `.github/workflows/scorecard.yml` pinned an `ossf/scorecard-action` commit that does not exist; it is now pinned to the v2.4.3 commit, so results are published for `odpi/egeria-workspaces`. The README badge link also pointed at `odpi/egeria` and now points at this repository.
- **The shared OpenLineage proxy now has `restart: always`.** It had no restart policy, so once it stopped, lineage silently stopped reaching Egeria.
- **Relationship cards show each relationship once**, instead of repeating it from both ends.
- **`extendedProperties` are flattened in every shared portal property serializer**, and The Catalog's asset detail now shows `extendedProperties` and `additionalProperties`.
- **Egeria Operations' "Engine Action ↗" link** opened The Catalog, which sent engine actions straight back to Egeria Operations' main page. The Catalog now opens them in its own Processes › Actions tab. Links into Egeria Operations' Engine Actions tab now carry `?guid=` and select that action.
- **Actor profiles, roles and user identities show all their properties**, including `additionalProperties` and type-specific ones such as `pronouns` and `givenNames`. The detail serializer used to copy only a fixed list of keys.
- **Type Explorer lists both directions of a relationship whose two ends are both in the type's inheritance chain** (for example `Referenceable`↔`Referenceable`); only the first end was listed before.
- **Start-up summary URLs**: on a loopback bind, `quick-start-local` and `fresh-start-local` printed `https://<HOST_FQDN>:…` URLs that refuse connections. They now print `localhost` URLs, show the bind address, and point to `--lan`.
- **Token reuse** (PO-40, [#895](https://github.com/odpi/egeria-workspaces/pull/895)): the Portal returns a still-valid token for the same user instead of signing in
  again, so a reload no longer starts the per-user caches cold.
- **Dr.Egeria run block** (PY-30, [#895](https://github.com/odpi/egeria-workspaces/pull/895)): a block that runs no command isn't a success, with hints naming the
  line and the fix when pyegeria provides them (feature-detected).
- **Freshstart on a fresh clone**: it no longer crash-loops on a platform image older than `DCATContentPack`, and the
  start scripts stop and explain a missing `EGERIA_ADMIN_CALLER_PASSWORD` instead of failing after 3 s (TR-36,
  [#897](https://github.com/odpi/egeria-workspaces/pull/897)).
- **The Catalog opens a plain Asset**, and Asset subtypes it doesn't know, under Data Assets, instead of saying it
  isn't part of The Catalog ([#897](https://github.com/odpi/egeria-workspaces/pull/897)).
- **Three dead README links**, and freshstart's `demo-mode.md`, which described the quickstart
  ([#897](https://github.com/odpi/egeria-workspaces/pull/897)).
- **The Type Explorer shows each type's real Egeria area**, read first from the type's Egeria wiki link; the fallback
  list no longer puts data stores in an invented Area 6. Report is Area 2, SurveyReport Area 6
  ([#902](https://github.com/odpi/egeria-workspaces/pull/902)).
- **The Overview shows only what it measured** ([#783](https://github.com/odpi/egeria-workspaces/pull/783),
  [#785](https://github.com/odpi/egeria-workspaces/pull/785), [#791](https://github.com/odpi/egeria-workspaces/pull/791),
  [#807](https://github.com/odpi/egeria-workspaces/pull/807)); the Overview no longer stops running
  `egeria-shared-ui.js` halfway ([#755](https://github.com/odpi/egeria-workspaces/pull/755)).
- **The Catalog**: every list pages to the end, Data Assets tree, list caches ([#659](https://github.com/odpi/egeria-workspaces/pull/659),
  [#658](https://github.com/odpi/egeria-workspaces/pull/658), [#661](https://github.com/odpi/egeria-workspaces/pull/661),
  [#666](https://github.com/odpi/egeria-workspaces/pull/666)).
- **Blank Data Mesh and Resource Locator pages; text contrast** ([#654](https://github.com/odpi/egeria-workspaces/pull/654),
  [#655](https://github.com/odpi/egeria-workspaces/pull/655)).
- **Type Explorer** fixes ([#777](https://github.com/odpi/egeria-workspaces/pull/777), [#750](https://github.com/odpi/egeria-workspaces/pull/750),
  [#745](https://github.com/odpi/egeria-workspaces/pull/745), [#746](https://github.com/odpi/egeria-workspaces/pull/746));
  solution components ([#716](https://github.com/odpi/egeria-workspaces/pull/716), [#717](https://github.com/odpi/egeria-workspaces/pull/717)).
- **Information supply chain graphs on Egeria 6.3**, and a 404 for a missing supply chain
  ([#710](https://github.com/odpi/egeria-workspaces/pull/710), [#648](https://github.com/odpi/egeria-workspaces/pull/648)).
- **Demo reset** ([#646](https://github.com/odpi/egeria-workspaces/pull/646), [#729](https://github.com/odpi/egeria-workspaces/pull/729));
  shared infra ([#624](https://github.com/odpi/egeria-workspaces/pull/624)); loading bay Bitol folder
  ([#681](https://github.com/odpi/egeria-workspaces/pull/681)); secrets refresh ([#638](https://github.com/odpi/egeria-workspaces/pull/638));
  empty limits ([#641](https://github.com/odpi/egeria-workspaces/pull/641)); compose build ([#626](https://github.com/odpi/egeria-workspaces/pull/626));
  the self-heal step now loads valid metadata values first ([#801](https://github.com/odpi/egeria-workspaces/pull/801)).
- **MCP SSE headers** ([#738](https://github.com/odpi/egeria-workspaces/pull/738)).
- **Three Coco Data Initialization notebooks** fit their cell limits and are safe to run again; the Local Dashboards
  Dr.Egeria inbox models its subscription as a Digital Subscription ([#883](https://github.com/odpi/egeria-workspaces/pull/883)).
- **Marquez restarts after a reboot**, and the infra check covers `airflow-marquez` ([#857](https://github.com/odpi/egeria-workspaces/pull/857)); the scheduled infra
  check writes one bounded log line per run ([#854](https://github.com/odpi/egeria-workspaces/pull/854)).
- **`gen-env.sh` quotes the Kafka directory paths**, so shared infrastructure starts from a checkout whose path contains
  a space ([#888](https://github.com/odpi/egeria-workspaces/pull/888)).
- **`fresh-start-local` waits for a healthy platform** and handles Podman like `quick-start-local`; the shared-infra
  README says re-running a start script keeps the `provisioner` password ([#893](https://github.com/odpi/egeria-workspaces/pull/893)).

### Security
- **No well-known password for the `provisioner` database user.** It comes from `PROVISIONER_PASSWORD` in
  `shared-infra/.env`, generated when missing; the first start rotates it with the runtime secrets and Airflow, and
  it is kept out of `pg_stat_statements`' query-text file (TR-28, [#889](https://github.com/odpi/egeria-workspaces/pull/889)).
- **Credentials are sent only to allow-listed Egeria platforms** ([#819](https://github.com/odpi/egeria-workspaces/pull/819)).
- **A signed-in user's request is never run as the service user** ([#715](https://github.com/odpi/egeria-workspaces/pull/715)).
- **Continued hardening of the Portal environment** ([#640](https://github.com/odpi/egeria-workspaces/pull/640),
  [#642](https://github.com/odpi/egeria-workspaces/pull/642), [#643](https://github.com/odpi/egeria-workspaces/pull/643)).
- **Ports bind to `127.0.0.1` by default** ([#644](https://github.com/odpi/egeria-workspaces/pull/644)); `--lan` opens them
  ([#687](https://github.com/odpi/egeria-workspaces/pull/687)).
- **Jupyter no longer trusts the emSign ECC G3 root** ([#776](https://github.com/odpi/egeria-workspaces/pull/776)).
- **No built-in Portal service passwords** (PO-45, [#895](https://github.com/odpi/egeria-workspaces/pull/895)): the quickstart Portal and my-profile read
  `QUICKSTART_PERSONA_PASSWORD` from `egeria-quickstart/.env` (written by `quick-start-local` if missing); freshstart's
  `EGERIA_ADMIN_CALLER_PASSWORD` has no default and must be set (breaking). One getter refuses in words when the
  password isn't configured, replacing the built-in fallbacks in both handler copies; freshstart's `gen-env.sh` no
  longer drops a user's `EGERIA_ADMIN_CALLER_PASSWORD`.
- **A named user needs their own token or password** (PO-41, [#895](https://github.com/odpi/egeria-workspaces/pull/895)): a request naming a user other than the
  service user, without a token or password, is refused (HTTP 400, in words) instead of running as that user on the
  service password; this includes `?user_id=` in a URL (breaking). No route reads a password from a URL.
- **The MCP tools no longer publish the service password** (PO-44, [#895](https://github.com/odpi/egeria-workspaces/pull/895)): no credential defaults in the tool
  schema; credentials are resolved at call time, the platform must be allow-listed, and the named-user rule applies.
- **Optional firewall unit for the shared Postgres port 5442** (TR-28, [#895](https://github.com/odpi/egeria-workspaces/pull/895)).
- **Freshstart's session key is generated and kept** (RK-24b, [#897](https://github.com/odpi/egeria-workspaces/pull/897)): `gen-env.sh` no longer drops
  `JWT_SECRET`, so sessions are no longer signed with a value published in this repository; the compose file has no
  default. The next start generates a new key, so everyone signs in again once.
- **The quickstart's session key is kept or generated** (PO-46b, [#901](https://github.com/odpi/egeria-workspaces/pull/901)): `gen-env.sh` keeps `JWT_SECRET`
  or generates one; the compose file requires it; a published value is refused, and sign-in answers 503 in words.
- **No default `egeria_advisor` password**: `init_egeria.sql` no longer creates the role with a well-known password
  (TR-27, [#887](https://github.com/odpi/egeria-workspaces/pull/887)).

### Removed
- The tracked repo-root `.env` (a stale March 2026 file with `HOST_FQDN=hedwig`). Nothing reads it; each environment uses its own `compose-configs/*/.env`.

## [6.2] - 2026-10-08

Aligns with Egeria 6.2 and pyegeria 6.2.0. See [RELEASE_NOTES.md](RELEASE_NOTES.md) for the narrative summary.

### Added
- **Data Initialization loads subfolders, in a declared order, as the owning user**: folders under `dr-egeria-inbox` now include their subfolders; `_batch.json` `files` entries can name subfolders (`"sub/"`) or files in them, a new `exclude` field skips prose files, and a new `userid` (per folder, or per entry as `{"file", "userid"}`) loads each file as its owner, with passwords from `EGERIA_BOOTSTRAP_PASSWORD_<USERID>`. Each file runs once per pass, a subfolder that is its own batch is skipped by its parent, and the admin panel shows per-file run status, run-as user and ordering notes ([#618](https://github.com/odpi/egeria-workspaces/pull/618)).
- **User guide** `DR_EGERIA_AUTO_LOADING_GUIDE.md` for people who maintain folders of Dr.Egeria files ([#618](https://github.com/odpi/egeria-workspaces/pull/618)).
- **Pyegeria Cache Refresh Flag**: Added `--refresh-pyegeria` flag to `quick-start-local` and `fresh-start-local` to bust cached pyegeria pip-install layers in `pyegeria-web` and `jupyter` images on startup ([`86cb47d`](https://github.com/odpi/egeria-workspaces/commit/86cb47de), [#426](https://github.com/odpi/egeria-workspaces/pull/426)).

### Changed
- **Egeria platform images pinned to the 6.2 release**: quickstart and freshstart now build from `odpi/egeria-platform:6.2` (digest-pinned) instead of a `latest` digest. `--refresh-platform` still re-resolves to `latest`.
- **coco-workbooks load in their README order**: `_folder_order.json` and the `_batch.json` manifests now follow the order and per-file users the coco-workbooks READMEs give ([#618](https://github.com/odpi/egeria-workspaces/pull/618)).
- **pyegeria tracks the latest release by default**: `quick-start-local` and `fresh-start-local` now install the latest pyegeria from PyPI into `pyegeria-web` and `jupyter` on every run (the version is the layer's cache key, so an unchanged release is a no-op). New `--pyegeria-version X.Y.Z` pins a release (persisted in `compose-configs/<env>/.env.pyegeria`; `latest` clears it) and `--no-refresh-pyegeria` skips the check; `--refresh-pyegeria` now forces a rebuild of the same version. Previously an install or `--refresh-platform` upgrade recreated the containers from the old image, silently reverting pyegeria (e.g. to 6.1.18) and discarding any in-container upgrade.
- **pyegeria floor raised to 6.1.22** in both `PyegeriaWebHandler` images and `Dockerfile-jupyter` (needed for the new link attributes in the regenerated templates).
- **Dr.Egeria Command Templates**: Regenerated the complete Dr.Egeria markdown command template library under `templates/basic/` and `templates/advanced/` against the latest pyegeria release ([`0ed6091`](https://github.com/odpi/egeria-workspaces/commit/0ed6091f), [#427](https://github.com/odpi/egeria-workspaces/pull/427)).
- **Portal Documentation**: Updated documentation across Egeria Explorer, Egeria Overview, and Tech Catalog tools in `portal-docs/` to reflect recent UI and persona enhancements ([`f66f116`](https://github.com/odpi/egeria-workspaces/commit/f66f1166), [#425](https://github.com/odpi/egeria-workspaces/pull/425)).

### Fixed
- **Egeria Main Platform Healthcheck**: Updated `egeria-main` healthcheck to validate HTTP status codes (200 or 401), ensuring server error states (e.g., 500) properly mark the container unhealthy ([`890796b`](https://github.com/odpi/egeria-workspaces/commit/890796bc)).
- **Digest Pinning Script Path Resolution**: Resolved `pin-latest-digest.sh` from the repository root in startup scripts when running with `--refresh-platform` ([`c55b721`](https://github.com/odpi/egeria-workspaces/commit/c55b7212)).
- **Jupyter Pyegeria Installation Environment**: Documented and resolved the dual pyegeria install environment behavior in the Jupyter container ([`9bafc8b`](https://github.com/odpi/egeria-workspaces/commit/9bafc8b9)).

[Unreleased]: https://github.com/odpi/egeria-workspaces/compare/v6.4.1...HEAD
[6.4.1]: https://github.com/odpi/egeria-workspaces/compare/v6.4...v6.4.1
[6.4]: https://github.com/odpi/egeria-workspaces/compare/v6.3...v6.4
[6.3]: https://github.com/odpi/egeria-workspaces/compare/v6.2...v6.3
[6.2]: https://github.com/odpi/egeria-workspaces/compare/v6.1...v6.2
