# Egeria Workspaces 6.4.1

A small release with fixes to the start scripts, and a better way into My Egeria:

* **My Egeria opens as the persona you picked in the Portal**, on Quickstart. On a demo site, it opens after you sign in to
  the Portal, and closes when you sign out.
* **Your accounts are kept.** Quickstart's start scripts keep the accounts in its user directory and add the new ones that
  a release brings. A password you change is kept at the next start.
* **Notebooks work on a demo site again.** `./quick-start-local --demo` starts the gateway that Jupyter uses to reach Egeria.
* **The Portal shows its version** at the bottom of the page, with a link to the release notes.

This release goes with **Egeria 6.4**. On a demo site, My Egeria needs **pyegeria 6.4.1 or later**; the start scripts install
it. The [changelog](CHANGELOG.md) lists every change.

## Updating to 6.4.1

Run your usual start script. To take this release, check out the tag `v6.4.1` first.

## Fixed since 6.4

- **Helm charts with the demo settings**: the connectors for DCAT and Bitol data contracts now start.

## Known issue in 6.4.1

- **The demo can stay on port 8843.** This is also in 6.4. If Quickstart has already run without `--demo`, the demo stays on
  port 8843. To use 443, set `HTTPS_PORT=443` in `compose-configs/egeria-quickstart/.env.demo`, check `SITE_URL` there, and
  run it again.

The other known issues and the upgrade notes of 6.4, below, still apply.

---

# Egeria Workspaces 6.4

This release helps you see how your data is laid out, and makes the Portal steadier and safer to run:

* **Directory Layouts** in The Catalog shows how folders should be laid out, and what Egeria found when it checked them.
* **Egeria 6.4's new content** has pages of its own: solution boundaries and roles, decisions, configuration values, and
  analytics models with their runs.
* **You can run it on Kubernetes or OpenShift**, with Helm charts.
* **Updates reach you.** The start scripts now rebuild what changed on every run, so a new checkout is what you get.

This release goes with **Egeria 6.4** and needs **pyegeria 6.4.0 or later**. For the changes to the Egeria platform
itself, see the [Egeria release notes](https://egeria-project.org/release-notes/latest/). Please read the
[upgrade notes](#upgrade-notes) before you upgrade.

## Try it

- **Live demo**: try everything at [egeria.pdr-associates.com](https://egeria.pdr-associates.com) without installing
  anything. Register for free, pick a Coco Pharmaceuticals persona, and explore.
- **Run it yourself**: follow [Getting started](https://github.com/odpi/egeria-workspaces#getting-started) to run
  Quickstart or Freshstart on your own machine with Docker or Podman.
- **Learn by doing**: start with the [Portal tutorials](portal-docs/tutorials/overview.md) or the
  [Coco Pharmaceuticals workbooks](coco-workbooks).

---

## The Catalog: what your folders look like

- **Directory Layouts** lists each layout Egeria holds, with its versions, the folders it applies to and the rule that
  enforces it ([#973](https://github.com/odpi/egeria-workspaces/pull/973), [#1023](https://github.com/odpi/egeria-workspaces/pull/1023)).
- **Folders are a tree.** Each folder shows its own problems and those inside it as separate numbers. You can filter by
  folder, path or layout, or see only the folders with problems ([#1012](https://github.com/odpi/egeria-workspaces/pull/1012), [#1018](https://github.com/odpi/egeria-workspaces/pull/1018)).
- **It never guesses.** A count that is still being read, or could not be read, is not shown as 0, and a folder with no
  layout says so instead of passing.
- **What a file is for**: Data Assets shows when Egeria has classified content as scratch, archive or generated, and how
  sure it is ([#999](https://github.com/odpi/egeria-workspaces/pull/999)).
- **Back** returns you from a View to where you were ([#998](https://github.com/odpi/egeria-workspaces/pull/998)).

## New in Egeria 6.4, and in the Portal

- **Solution boundaries and roles** have their own tabs on the Solution Architect page, with who holds each role
  ([#923](https://github.com/odpi/egeria-workspaces/pull/923), [#928](https://github.com/odpi/egeria-workspaces/pull/928)). New Dr.Egeria templates create boundaries ([#927](https://github.com/odpi/egeria-workspaces/pull/927)).
- **Decisions** appear in Egeria Explorer, and **Configuration Values** and **Models and Runs** in The Catalog, in both
  Quickstart and Freshstart ([#911](https://github.com/odpi/egeria-workspaces/pull/911)). An empty list names the Dr.Egeria
  command that adds the first one. On an Egeria 6.3 platform, whatever needs 6.4 says so.
- **The Resource Locator's Popular tile** is ranked by how much each resource is really used ([#935](https://github.com/odpi/egeria-workspaces/pull/935), [#944](https://github.com/odpi/egeria-workspaces/pull/944)).
- **My Egeria** lets a project's leaders run their projects from it ([#1021](https://github.com/odpi/egeria-workspaces/pull/1021)).
- **My Egeria has teams**: find, create, join and leave them, set who does what, and share a blog and comments.

## The Portal is steadier and safer

- **Diagrams draw in your browser**, with the names exactly as Egeria sends them. A server-side backup draws any that
  the browser can't ([#996](https://github.com/odpi/egeria-workspaces/pull/996), [#1003](https://github.com/odpi/egeria-workspaces/pull/1003)).
- **No outside sites are needed to draw a page**: the Portal serves its own browser libraries ([#943](https://github.com/odpi/egeria-workspaces/pull/943), [#953](https://github.com/odpi/egeria-workspaces/pull/953)).
- **Set-up recovers more sensibly.** When a set-up batch fails, the Portal records which files failed, waits longer
  between tries, and says on the Data Initialization page what needs attention ([#1007](https://github.com/odpi/egeria-workspaces/pull/1007)).
- **Sign-in is stricter.** Freshstart checks who is asking on the server for every page of data, sign-in attempts are
  limited, and passwords stay out of command lines and logs ([#912](https://github.com/odpi/egeria-workspaces/pull/912), [#914](https://github.com/odpi/egeria-workspaces/pull/914), [#1000](https://github.com/odpi/egeria-workspaces/pull/1000)).
- **Freshstart's Admin page** can show system accounts, enable a disabled account, and gives Egeria's own reason when it
  refuses a change ([#1021](https://github.com/odpi/egeria-workspaces/pull/1021), [#1028](https://github.com/odpi/egeria-workspaces/pull/1028)).

## Workbooks

- **Layout semantics** (new) explains what the shape of a folder tree tells you, and publishes a layout to Egeria.
- **Manufacturing** (new) follows a tablet-compaction study and checks each campaign's folders ([#975](https://github.com/odpi/egeria-workspaces/pull/975)).
- **Quickstart's Jupyter shows the `workbooks` folder again**, with the notebooks on pyegeria, content packs, surveys and digital
  products. They take the server names from the environment, so most of them work in Freshstart too.
- **Clinical trials** now waits for each step it depends on, and says what is missing if one doesn't arrive ([#1004](https://github.com/odpi/egeria-workspaces/pull/1004)).

## For administrators

- **Helm charts** for the platform, the Portal and Resource Explorer, with guides for deployment, configuration,
  operations and OpenShift: see [charts/docs](charts/docs) ([#908](https://github.com/odpi/egeria-workspaces/pull/908)).
- **Resource Explorer and Egeria Advisor from published images**, with one start command for each kind of machine: see
  [the Trellis runtime](compose-configs/optional-associated-runtimes/trellis/README.md).
- **Optional runtimes for DataHub and NATS**, for evaluating them beside Egeria ([#977](https://github.com/odpi/egeria-workspaces/pull/977), [#978](https://github.com/odpi/egeria-workspaces/pull/978)).
- **Freshstart's Jupyter uses Freshstart's own Egeria.** You choose the account that notebooks sign in with: see
  [Start-Here.md](compose-configs/egeria-freshstart/Start-Here.md).
- **Freshstart asks for its password first.** `./fresh-start-local` checks for `EGERIA_ADMIN_CALLER_PASSWORD` before it builds
  anything.
- **Mail for the demo Portal** can go through your own SMTP server ([#911](https://github.com/odpi/egeria-workspaces/pull/911)).
- **Containers reach Egeria directly**, which ends a build-up of unused connections on Macs ([#1006](https://github.com/odpi/egeria-workspaces/pull/1006)).

---

## Known issues

- **Freshstart's Admin can't open or change accounts for the first few minutes** after its first start. Egeria reports
  that it is healthy while it is still loading its starter content, and until that is done Admin says that no platform
  was found. Wait about three minutes and try again.
- **On Linux with an active firewall such as ufw, notebooks can stop with `ConnectTimeout`**: the firewall blocks the
  containers from reaching this machine's own address. The Portal isn't affected. Some of Egeria's own connectors can't start
  either, such as those for DCAT and Bitol data contracts. Allow the containers' network
  (`egeria_network`) to reach this machine on ports 9443 (Quickstart), 8443 (Freshstart), 5442 (Postgres), 9192 and
  9194 (Kafka), and 8087 and 8187 (Unity Catalog). Do this before the first start. If the stack is already running, start
  it again afterwards. The [README](README.md#linux-with-the-ufw-firewall) has the commands for ufw.
- **Helm charts with the demo settings: the DCAT and Bitol connectors don't start**, because the demo certificate doesn't
  cover the platform's name in the cluster. The rest of the platform works. With your own certificate, as the production
  settings require, they start. Fixed in 6.4.1.
- **Two notebooks don't work to the end yet**: the Unity Catalog viewer, and *Publishing Open Lineage events to Marquez*. Each
  says why at its top.
- **The notebook *Building the Egeria operational data store* stops at its first subscription for most users**, on Quickstart
  and on Freshstart. It runs to its end as `peterprofile` on Quickstart, and as `bootstrap` on Freshstart. Subscribing in
  My Egeria's *Shop for Data* is not affected.
- **Two notebooks in the product catalogue folder work only in Quickstart**: `reviewing-my-products` and
  `reviewing-my-subscriptions` sign in as a Coco person.
- **Directory Layouts lists at most 100 violations for a folder** by default. The count is the true total, and the page
  says when the list is shorter.

---

## Upgrade notes

- **Start the usual way.** After you update your checkout, `./quick-start-local` and `./fresh-start-local` rebuild
  whatever changed, including the Egeria platform, so the first start takes longer. Use `--no-build` to keep the images
  you have.
- **If git refuses to update because of local changes**, `git status` lists the files. A notebook that you ran and saved in
  Jupyter is one example. Copy the ones you want to keep to another folder, run `git restore <file>` for each, and update
  again. If git names an untracked file, move it to another folder instead.
- **Run the start script straight after you update your checkout.** The first start generates a password for the demo
  database login (`DEMO_DB_PASSWORD` in `compose-configs/shared-infra/.env`) and sets the login to match; until then the
  Portal can't use its own database. If one machine runs both Quickstart and Freshstart, run both start scripts. To go
  back to an earlier version, see *The Portal's database login* in the
  [shared infrastructure README](compose-configs/shared-infra/README.md).
- **On Linux, give the Kafka data a new owner before the first start.** The shared Kafka is now 4.4.0 and runs as a
  different user. See *Kafka image versions* in the
  [shared infrastructure README](compose-configs/shared-infra/README.md) ([#918](https://github.com/odpi/egeria-workspaces/pull/918)).
- **On Linux with Docker, put the ownership of some folders right once.** Docker used to create folders that were missing, owned by root,
  and then Egeria and Jupyter could not write to them: folder surveys and the clinical trials deliveries failed. New
  installs are not affected. On an existing one, stop the stacks, then run this in the repository root:

  ```bash
  sudo chown -R "$(id -u):$(id -g)" exchange-quickstart exchange-freshstart coco-workbooks workbooks
  ```

  Then run the start script, which sets the permissions.
- **Freshstart's notebooks need an Egeria account.** Name one in `compose-configs/egeria-freshstart/.env`:
  [Start-Here.md](compose-configs/egeria-freshstart/Start-Here.md) says how.
- **Each run of `./quick-start-local` replaces Quickstart's accounts and passwords with the shipped ones.** Accounts that
  you added and passwords that you changed are lost.
- **Reload the Portal's home page once** after you update. Your browser may still have the old one; after that, updates show
  at once.
- **In Freshstart, only administrators change who belongs to a zone.** A sign-in there now lasts 2 hours, as in Quickstart.
- **If you loaded version 1 of the Coco threat models**, follow *Replacing the earlier threat models* in
  [their README](coco-workbooks/4.%20keeping-safe/threat-models/README.md) before you load version 2.
- **A demo with no admin gets one at its next start.** The Portal now creates the account named by
  `ADMIN_BOOTSTRAP_EMAIL` and `ADMIN_BOOTSTRAP_PASSWORD`, which it didn't do before. If you set these, check that the
  password is a strong one before you start.
- **MCP clients need the new token.** The token that used to be published is refused. Each stack makes its own on the
  first start; read `MCP_ACCESS_TOKEN` from the stack's `.env` ([#914](https://github.com/odpi/egeria-workspaces/pull/914)).
- **Airflow**: if you already run it, back up its database before you upgrade. Airflow 3.4.1 updates the database at its
  first start.
- **Superset**: if you already run it, replacing its old secret key means entering its stored database passwords again.
  See the [Superset README](compose-configs/optional-associated-runtimes/superset-compose/README.md).
- **Resource Explorer's roles come from Egeria**, from the groups `ResourceExplorerAdmins` and
  `ResourceExplorerCurators`. The quickstart has both ([#1011](https://github.com/odpi/egeria-workspaces/pull/1011)). A new
  freshstart has them with no members, so add your people. A freshstart you already have keeps its own user directory:
  add the groups there yourself.
- **The Curation Coverage tile looks for Resource Explorer on port 8810.** If yours runs somewhere else, set
  `RESOURCE_EXPLORER_API_URL` in `compose-configs/egeria-quickstart/.env`.
- **If you run `dr_egeria` in your own scripts**, it now ends with an error code when a command fails.
- **Sixteen more of Dr.Egeria's link commands need both ends**, such as Link Team Membership, Attach Tag and Add Member to
  Collection. If one is missing, the command says which, and sends nothing.
- **Governance Measurements in Dr.Egeria has new attributes**, the ones Egeria 6.4 accepts: counts, values, flags, dates, and the
  start and end of the data collection. In older documents, Governance Measurements is read as the values.
- **If you build the Call Dr. Egeria plugin**, run `npm ci` first; its dependencies are no longer in the repository
  ([#969](https://github.com/odpi/egeria-workspaces/pull/969)).
- **Developers use uv, not Poetry**: run `uv sync` in the repository root ([#1009](https://github.com/odpi/egeria-workspaces/pull/1009)).
- **Some sustainability documents are now links.** They belong to other publishers; the README beside them says where to
  get each one.

## Where the detail lives

The full list of changes, with links to each pull request, is in [CHANGELOG.md](CHANGELOG.md).

---

# Egeria Workspaces 6.3

Since the 6.2 release on October 9, our work on `egeria-workspaces` has focused on:

* Keeping up with the new features in Egeria, and making them easy to reach and to observe.
* Extending reports and dashboards into Egeria, while still letting users and teams create and manage
  their own local ones.
* Improving the accuracy and transparency of the measurements, metrics and KPIs we display.

This release goes with **Egeria 6.3** and needs **pyegeria 6.3.0 or later**, the release that matches Egeria 6.3. For the changes to the Egeria
platform itself, see the [Egeria 6.3 release notes](https://egeria-project.org/release-notes/latest/) and the
[November 2026 newsletter](https://egeria-project.org/release-notes/november-2026/).

In numbers: 532 commits and 260 merged pull requests between October 9 and November 19.

## Try it

- **Live demo**: you can try everything at [egeria.pdr-associates.com](https://egeria.pdr-associates.com)
  without installing anything. Register for free, pick a Coco Pharmaceuticals persona, and explore. Open
  **Local Dashboards** to see the dashboard sheets held in Egeria, organized by folder.
- **Run it yourself**: follow [Getting started](https://github.com/odpi/egeria-workspaces#getting-started) to
  run Quickstart or Freshstart locally with Docker or Podman. Add `--lan` if you want to reach it from other
  machines.
- **Learn by doing**: new [Portal tutorials](portal-docs/tutorials/overview.md) cover saved queries, analytic
  functions, report specs and local dashboards, with [worked examples](portal-docs/tutorials/worked-examples.md).

---

## Mid October: the Resource Browser and a more secure demo

- **Resource Browser** ([#620](https://github.com/odpi/egeria-workspaces/pull/620),
  [#621](https://github.com/odpi/egeria-workspaces/pull/621), [#622](https://github.com/odpi/egeria-workspaces/pull/622),
  [#625](https://github.com/odpi/egeria-workspaces/pull/625)): a page per resource with what it contains, its
  meaning and notes on its parts; search, home and browse; working sets and team sharing. Resource Explorer's
  **Curation Coverage** appears as a Dashboard Sheet tile ([#628](https://github.com/odpi/egeria-workspaces/pull/628)).
- **We continue to harden the Portal environment** ([#640](https://github.com/odpi/egeria-workspaces/pull/640),
  [#642](https://github.com/odpi/egeria-workspaces/pull/642), [#643](https://github.com/odpi/egeria-workspaces/pull/643)).
- **Ports bind to `127.0.0.1` by default** ([#644](https://github.com/odpi/egeria-workspaces/pull/644)); bearer
  tokens last two hours ([#651](https://github.com/odpi/egeria-workspaces/pull/651)).
- The Governance Engine view service ([#639](https://github.com/odpi/egeria-workspaces/pull/639)), the Phoenix
  compose ([#645](https://github.com/odpi/egeria-workspaces/pull/645)) and the first Egeria 6.3-SNAPSHOT platform
  pin ([#647](https://github.com/odpi/egeria-workspaces/pull/647)).
- **The Catalog** gains filter and sort on long lists and tables ([#656](https://github.com/odpi/egeria-workspaces/pull/656),
  [#657](https://github.com/odpi/egeria-workspaces/pull/657)); every list pages to the end and Data Assets show
  every type as a tree ([#658](https://github.com/odpi/egeria-workspaces/pull/658),
  [#659](https://github.com/odpi/egeria-workspaces/pull/659), [#661](https://github.com/odpi/egeria-workspaces/pull/661),
  [#666](https://github.com/odpi/egeria-workspaces/pull/666)); blank Data Mesh and Locator pages fixed
  ([#654](https://github.com/odpi/egeria-workspaces/pull/654), [#655](https://github.com/odpi/egeria-workspaces/pull/655)).
- **Data initialization can run notebooks** ([#662](https://github.com/odpi/egeria-workspaces/pull/662)).

## Late October: lineage from Airflow, more Coco content, and credential fixes

- **Airflow and Marquez start with the demo**, and Airflow's OpenLineage events reach Egeria as well as Marquez
  ([#706](https://github.com/odpi/egeria-workspaces/pull/706)); `--lan` opens the ports for one run
  ([#687](https://github.com/odpi/egeria-workspaces/pull/687)).
- **Coco Pharmaceuticals content**: security support, sustainability reference data and more resilient batch
  loading ([#691](https://github.com/odpi/egeria-workspaces/pull/691), [#692](https://github.com/odpi/egeria-workspaces/pull/692),
  [#698](https://github.com/odpi/egeria-workspaces/pull/698), [#702](https://github.com/odpi/egeria-workspaces/pull/702));
  Airflow DAGs and a system data layer ([#653](https://github.com/odpi/egeria-workspaces/pull/653),
  [#660](https://github.com/odpi/egeria-workspaces/pull/660)); a usage workload batch
  ([#684](https://github.com/odpi/egeria-workspaces/pull/684)).
- **Dr.Egeria templates** for the Security Officer and Business Capability commands, and Postgres templates
  that take a secrets store ([#703](https://github.com/odpi/egeria-workspaces/pull/703),
  [#694](https://github.com/odpi/egeria-workspaces/pull/694), [#679](https://github.com/odpi/egeria-workspaces/pull/679)).
- **The Catalog's Infrastructure section** has a tab per subtype ([#693](https://github.com/odpi/egeria-workspaces/pull/693)),
  and schema rows get View buttons ([#709](https://github.com/odpi/egeria-workspaces/pull/709)); extended properties, map-valued properties and
  duplicate relationship cards fixed ([#699](https://github.com/odpi/egeria-workspaces/pull/699),
  [#700](https://github.com/odpi/egeria-workspaces/pull/700), [#701](https://github.com/odpi/egeria-workspaces/pull/701),
  [#682](https://github.com/odpi/egeria-workspaces/pull/682)).
- **Security**: a signed-in user's request is no longer run as the service user
  ([#715](https://github.com/odpi/egeria-workspaces/pull/715)); workbenches sit behind an egress allow-list
  ([#733](https://github.com/odpi/egeria-workspaces/pull/733)); MCP SSE headers fixed
  ([#738](https://github.com/odpi/egeria-workspaces/pull/738)).
- **Analytic functions are found by registered name** ([#741](https://github.com/odpi/egeria-workspaces/pull/741),
  [#742](https://github.com/odpi/egeria-workspaces/pull/742), [#743](https://github.com/odpi/egeria-workspaces/pull/743)).

## Early November: relationship purposes, resizable panes, and a more accurate Overview

- **Relationships grouped by Egeria's relationship purpose** into six families in the Type Explorer, detail
  panels, Data Mesh and The Catalog; the Type Explorer shows inherited relationships and classifications
  ([#752](https://github.com/odpi/egeria-workspaces/pull/752), [#753](https://github.com/odpi/egeria-workspaces/pull/753),
  [#756](https://github.com/odpi/egeria-workspaces/pull/756), [#774](https://github.com/odpi/egeria-workspaces/pull/774),
  [#775](https://github.com/odpi/egeria-workspaces/pull/775)).
- **Every column, pane and split can be resized**, remembered per page ([#754](https://github.com/odpi/egeria-workspaces/pull/754)).
- **Lineage Explorer** hop limit and cut markers ([#749](https://github.com/odpi/egeria-workspaces/pull/749));
  Mermaid diagrams get an Expand viewer ([#781](https://github.com/odpi/egeria-workspaces/pull/781)).
- **The Overview only shows numbers it has actually measured.** Counts cover the whole repository, slow sections
  are measured in the background, and a card says "not measured" rather than showing a guess ([#783](https://github.com/odpi/egeria-workspaces/pull/783),
  [#785](https://github.com/odpi/egeria-workspaces/pull/785), [#788](https://github.com/odpi/egeria-workspaces/pull/788),
  [#790](https://github.com/odpi/egeria-workspaces/pull/790), [#793](https://github.com/odpi/egeria-workspaces/pull/793),
  [#807](https://github.com/odpi/egeria-workspaces/pull/807)).
- A **Chief Data Officer dashboard** for Jules Keeper ([#780](https://github.com/odpi/egeria-workspaces/pull/780)).
- **Jupyter no longer trusts the emSign ECC G3 root** ([#776](https://github.com/odpi/egeria-workspaces/pull/776)).

## November 8 to 19: dashboards and report specs held in Egeria

- **The Resource Locator searches more and explains itself.** Search finds columns, attributes and data fields, and
  can search several kinds at once. Hover over a term on the page to see what it means. You can set, change and clear
  a resource's Data Scope, and create and edit Data Lenses that govern working sets ([#889](https://github.com/odpi/egeria-workspaces/pull/889)).
- **Browse the Resource Locator by folder, search keyword or category**, and search glossary terms too. Filter Browse
  lists by a Data Lens, tick several results and add them to a working set at once, and follow a breadcrumb back to
  your list with its search, filters, scroll and the rows you opened with Show more kept. A Data Scope of a year,
  month or day covers the whole of it ([#893](https://github.com/odpi/egeria-workspaces/pull/893), [#894](https://github.com/odpi/egeria-workspaces/pull/894)).
- **Delete a working set you own.** The Resource Locator shows what will change (members, shares, lenses) and asks
  first. Members are never deleted, and anything that would block the delete is named before anything is written
  ([#895](https://github.com/odpi/egeria-workspaces/pull/895)).
- **The Overview marks figures it could not confirm.** When paging can't confirm that a count read to the end, the
  figure says "at least N" or "N found", with the reason, instead of a bare number that might be wrong
  ([#890](https://github.com/odpi/egeria-workspaces/pull/890)).
- **Report specs show what they declare**, whether they can run, and if not, why not
  ([#809](https://github.com/odpi/egeria-workspaces/pull/809)); the Portal supplies a spec's inputs by role
  ([#806](https://github.com/odpi/egeria-workspaces/pull/806)).
- **Credentials are sent only to allow-listed platforms** ([#819](https://github.com/odpi/egeria-workspaces/pull/819)).
- **Dashboards are held in Egeria** behind a token-only API ([#818](https://github.com/odpi/egeria-workspaces/pull/818)),
  with result and sheet caches ([#814](https://github.com/odpi/egeria-workspaces/pull/814),
  [#815](https://github.com/odpi/egeria-workspaces/pull/815)); Report tiles pin collections by qualifiedName
  ([#824](https://github.com/odpi/egeria-workspaces/pull/824)); four ready-made sheets and repository trend tiles
  ([#826](https://github.com/odpi/egeria-workspaces/pull/826)).
- **Report specs are filed by the tool that uses them**, and Egeria Explorer shows a **Used by** row
  ([#821](https://github.com/odpi/egeria-workspaces/pull/821)).
- **Local Dashboards by folder**: a folder tree of Egeria-held sheets with Used by
  ([#829](https://github.com/odpi/egeria-workspaces/pull/829), [#830](https://github.com/odpi/egeria-workspaces/pull/830)).
- Collections grouped by type ([#816](https://github.com/odpi/egeria-workspaces/pull/816),
  [#817](https://github.com/odpi/egeria-workspaces/pull/817)); Insights saved queries refresh
  ([#823](https://github.com/odpi/egeria-workspaces/pull/823)).
- **Tutorials and worked examples** for saved queries, analytic functions, report specs and local dashboards
  ([#825](https://github.com/odpi/egeria-workspaces/pull/825)).
- **Classifications grouped by Egeria's classification purpose** (six purposes) in the Type Explorer, detail panels,
  Data Mesh and The Catalog; the `/api/types` routes no longer take a `user_id` parameter ([#831](https://github.com/odpi/egeria-workspaces/pull/831)).
- **Results tell you when something was left out**: pyegeria's notes, such as "more may exist", now appear under every result
  ([#852](https://github.com/odpi/egeria-workspaces/pull/852)); long tables are capped at whole rows and say the placement's real scope ([#848](https://github.com/odpi/egeria-workspaces/pull/848)); large tables
  scroll inside their tile with a sticky header ([#833](https://github.com/odpi/egeria-workspaces/pull/833)); `<br>` in a table cell is a line break ([#846](https://github.com/odpi/egeria-workspaces/pull/846)).
- **One renderer for pyegeria's structured TABLE** (`egeria-table.js`), used by Local Dashboards and Report Specs
  ([#855](https://github.com/odpi/egeria-workspaces/pull/855), [#856](https://github.com/odpi/egeria-workspaces/pull/856)).
- **DCAT support** in the quickstart and freshstart configurations, and an OpenLineage log store notebook
  ([#849](https://github.com/odpi/egeria-workspaces/pull/849), [#847](https://github.com/odpi/egeria-workspaces/pull/847)).
- **`egeria-upgrade-reset`**, a host CLI that plans and runs an Egeria upgrade or reset step by step, with a
  shared-infrastructure health check and a read-only "last reset" panel in Portal Admin ([#851](https://github.com/odpi/egeria-workspaces/pull/851), [#854](https://github.com/odpi/egeria-workspaces/pull/854),
  [#857](https://github.com/odpi/egeria-workspaces/pull/857)); after a reset, the sample content that used to be loaded by hand is now restored automatically ([#850](https://github.com/odpi/egeria-workspaces/pull/850)).
- **Egeria Advisor** (6.3 Tech Preview) gets its own service account, `egeriaadvisornpa` ([#828](https://github.com/odpi/egeria-workspaces/pull/828)).
- **Data Initialization shows each batch's status**, and only one run of a batch can be in progress at a time. Three
  Coco notebooks can now be run again safely, and new portal docs cover techniques and best practices for them
  ([#883](https://github.com/odpi/egeria-workspaces/pull/883)).
- **Coco's own systems feed Egeria, and Egeria feeds a SQL store** ([#870](https://github.com/odpi/egeria-workspaces/pull/870)).
  Egeria subscribes to the Coco products that describe people, roles, user identities, departments and locations,
  and a new Airflow DAG, `coco_subscriptions_egeria`, loads the deliveries into Egeria. A new `egeria_ods` database in
  the shared PostgreSQL is set up to receive Egeria's own digital products, one table per product, so open metadata
  can be queried with SQL. Its tables arrive once Egeria's daily refresh subscriptions run on a schedule, which needs
  a companion Egeria change (see the PR).
- **Statements of applicability**: Egeria Explorer has a new Statements of Applicability view, with an implementation
  summary and a table of controls you can sort and filter ([#882](https://github.com/odpi/egeria-workspaces/pull/882)), and Coco has a sample for ISO/IEC 27001
  ([#881](https://github.com/odpi/egeria-workspaces/pull/881)).
- **Coco's security products have their own data store**, `security_ods`, which only the delivery and survey roles
  can connect to; Ivor Padlock subscribes to the Security Observability products there. Coco also gains Simon Burr's
  STRIDE threat models for the Batch Manufacturing and Release supply chain
  ([#896](https://github.com/odpi/egeria-workspaces/pull/896)).
- **The Portal has no built-in service password.** It refuses in words when one isn't configured; the MCP tools no
  longer publish the service password in their tool schemas; a request that names another user needs that user's
  token or password. A reload or direct link reuses your still-valid sign-in, so pages no longer start cold
  ([#895](https://github.com/odpi/egeria-workspaces/pull/895)).
- **Freshstart works on a fresh clone**: it runs the released Egeria 6.3 platform, its start scripts explain the
  admin password they need, and its session key is generated and kept rather than taken from a value published in
  this repository. The Catalog opens plain Assets, such as the GitHub repositories Resource Explorer catalogs, under
  Data Assets ([#897](https://github.com/odpi/egeria-workspaces/pull/897)).
- **The quickstart's session key is generated and kept too**, never a value published in this repository
  ([#901](https://github.com/odpi/egeria-workspaces/pull/901)).
- **The Type Explorer shows each type's real Egeria area**, read from the type's own Egeria documentation link. Report
  is in Area 2 (Assets), and Area 6 is Discovery, Surveys and Analysis
  ([#902](https://github.com/odpi/egeria-workspaces/pull/902)).

## Platform, infrastructure and dependencies

- **Platform**: quickstart and freshstart are pinned to the released Egeria 6.3 image, `egeria-platform:6.3`
  ([#885](https://github.com/odpi/egeria-workspaces/pull/885), [#897](https://github.com/odpi/egeria-workspaces/pull/897)).
  During the release cycle, quickstart and freshstart followed the Egeria 6.3-SNAPSHOT builds
  ([#647](https://github.com/odpi/egeria-workspaces/pull/647), [#748](https://github.com/odpi/egeria-workspaces/pull/748),
  [#798](https://github.com/odpi/egeria-workspaces/pull/798), [#800](https://github.com/odpi/egeria-workspaces/pull/800),
  [#805](https://github.com/odpi/egeria-workspaces/pull/805), [#808](https://github.com/odpi/egeria-workspaces/pull/808),
  [#810](https://github.com/odpi/egeria-workspaces/pull/810), [#827](https://github.com/odpi/egeria-workspaces/pull/827)).
- **pyegeria**: the image floors rose step by step from 6.2.7 to 6.2.24, and the images run newer releases
  (see PRs [#667](https://github.com/odpi/egeria-workspaces/pull/667) to [#802](https://github.com/odpi/egeria-workspaces/pull/802)).
  Freshstart, briefly capped below 6.2.27 ([#807](https://github.com/odpi/egeria-workspaces/pull/807)), now needs
  pyegeria 6.3.0 or later too. Its Portal catches up with the quickstart's: shared helper modules and 11 handlers
  ([#891](https://github.com/odpi/egeria-workspaces/pull/891)), then the Overview, with "not measured" and the
  unconfirmed marks ([#892](https://github.com/odpi/egeria-workspaces/pull/892)).
- **Shared infrastructure**: autoheal started, Postgres tuning and `pg_stat_statements` ([#686](https://github.com/odpi/egeria-workspaces/pull/686),
  [#804](https://github.com/odpi/egeria-workspaces/pull/804)); Kafka log size cap
  ([#820](https://github.com/odpi/egeria-workspaces/pull/820)); Marquez restarts after a reboot ([#857](https://github.com/odpi/egeria-workspaces/pull/857)); heap dump on out-of-memory
  ([#773](https://github.com/odpi/egeria-workspaces/pull/773)); Pasteur added to the nanny daemons
  ([#822](https://github.com/odpi/egeria-workspaces/pull/822)).
- **Dependencies**: Dependabot and consolidated bumps (dagster, playwright, Airflow, openlineage, confluent-kafka,
  mcp, schemathesis, pytest, Python base images, Prefect, certbot, docker) and the OpenSSF Scorecard workflow, which
  now runs.

Thank you to everyone who contributed: Dan Wolfson (454 commits), Mandy Chessell (28) and dependabot (50).

---

## Upgrade notes

### Upgrading an existing install, in order

1. **Stop everything that uses the shared PostgreSQL**: the quickstart or freshstart stack, Airflow and Marquez, and
   the AI applications.
2. **Update your checkout** to this release.
3. **Set `PGVECTOR_PASSWORD`** in `compose-configs/shared-infra/.env`. The database used by the AI applications no
   longer has a default password. `gen-env.sh` generates one only when the data volume is new; on an existing
   install whose `egeria_advisor` role still has the old well-known password, change it first (see the shared-infra
   README, "Setting or changing the egeria_advisor password"), then put the new value in `.env`
   ([#887](https://github.com/odpi/egeria-workspaces/pull/887)).
4. **Set the Portal's service passwords; there are no built-in defaults now** ([#895](https://github.com/odpi/egeria-workspaces/pull/895)).
   - *Quickstart:* the Portal and my-profile take their Egeria password from `QUICKSTART_PERSONA_PASSWORD` in
     `compose-configs/egeria-quickstart/.env`. `./quick-start-local` writes the Coco demo password there if it is
     missing (an exported value wins). If you start with plain `docker compose`, run `./quick-start-local` once or add
     the variable first. After upgrading, recreate `pyegeria-web` and `my-profile`; a restart doesn't change their
     environment.
   - *Freshstart (breaking):* `freshstart-pyegeria-web` no longer has a built-in `EGERIA_ADMIN_CALLER_PASSWORD`. Set it
     in `compose-configs/egeria-freshstart/.env`, or export it, before the next start. `fresh-start-local` keeps it
     across runs and never makes one up; the start scripts stop and explain if it's missing
     ([#897](https://github.com/odpi/egeria-workspaces/pull/897)).
   - *Freshstart's session key:* the next `./fresh-start-local` generates a new `JWT_SECRET` and keeps it, so everyone
     signs in again once ([#897](https://github.com/odpi/egeria-workspaces/pull/897)).
   - *Quickstart's session key:* `./quick-start-local` keeps a `JWT_SECRET` you have set, or generates one on its first
     run. The compose file now requires it, and a published value is refused, so sessions signed with one end and
     everyone signs in again once ([#901](https://github.com/odpi/egeria-workspaces/pull/901)).
   - *A URL can no longer act as another user:* `?user_id=` naming anyone but the Portal's own user needs a sign-in
     token, and a request that names a user needs that user's token or password; otherwise the Portal refuses in words
     (HTTP 400). No route reads a password from a URL.
5. **Start the shared infrastructure.** The first time, Docker recreates the `egeria-shared-postgres` container once,
   because its configuration gained the `PGVECTOR_PASSWORD` setting; your data is kept
   ([#887](https://github.com/odpi/egeria-workspaces/pull/887)). Other shared containers are recreated too if their
   images changed. Every start now also creates the `egeria_ods` database and the `provisioner` role if they are
   missing ([#870](https://github.com/odpi/egeria-workspaces/pull/870)), and the `security_ods` database
   ([#896](https://github.com/odpi/egeria-workspaces/pull/896)).
6. **Start with `--with-airflow-marquez`**, so the Airflow containers are recreated and get the new `egeria`
   connection. Until they are, the new DAG `coco_subscriptions_egeria`, which starts unpaused, fails on every run
   because that connection is missing. If you don't want it yet, pause it in Airflow
   ([#870](https://github.com/odpi/egeria-workspaces/pull/870)).
   The same start gives the `provisioner` database user its own password, kept in `PROVISIONER_PASSWORD` in
   `compose-configs/shared-infra/.env` (generated if missing, on existing installs too), and updates the runtime
   secrets and Airflow's connection to match, which is why Airflow must be restarted in the same run
   ([#889](https://github.com/odpi/egeria-workspaces/pull/889)).
   The `provisioner` role is shared, and the new password reaches only the stack you start. If one host runs both
   the quickstart and a freshstart, run the other stack's start script too, or its provisioning connectors can't
   sign in ([#894](https://github.com/odpi/egeria-workspaces/pull/894)).
7. **Rebuild the images.** The quickstart needs pyegeria 6.3.0 or later
   ([#887](https://github.com/odpi/egeria-workspaces/pull/887)) and runs the released Egeria 6.3 image
   ([#885](https://github.com/odpi/egeria-workspaces/pull/885)). Freshstart now needs pyegeria 6.3.0 or later too
   ([#892](https://github.com/odpi/egeria-workspaces/pull/892)).
8. **If you run Resource Explorer and Egeria Advisor (Trellis), set `TRELLIS_DB_CREDENTIAL_KEY`.** It is now
   required in `compose-configs/optional-associated-runtimes/trellis/.env`, and the Prefect Resource Explorer worker
   needs the same value in `.env.re-worker`; without it, compose won't start the Resource Explorer containers (a
   Resource Explorer you run on the host falls back to a host-name key and warns). Generate it once (for example
   `openssl rand -hex 32`) and keep it stable. Before this, the key that encrypts stored database passwords came from
   the container's host name, so each recreate made them unreadable: re-enter each stored database password once.
   If an older `.env` sets `RE_DB_CREDENTIAL_KEY`, that one takes precedence, so leave it unset or give it the same
   value ([#894](https://github.com/odpi/egeria-workspaces/pull/894)).
9. **To upgrade or reset the quickstart's Egeria itself**, use `compose-configs/egeria-quickstart/bin/egeria-upgrade-reset`
   (`plan` first, then `apply`); see *Upgrading or resetting the quickstart Egeria*
   ([#851](https://github.com/odpi/egeria-workspaces/pull/851)). `plan --stable` picks the newest released Egeria;
   `--latest` is now another name for it ([#886](https://github.com/odpi/egeria-workspaces/pull/886)).

### Other changes to know about

- **Ports bind to `127.0.0.1`.** Add `--lan` to `quick-start-local` / `fresh-start-local` to reach the stack by
  machine name or from other machines.
- **Bearer tokens last two hours** ([#651](https://github.com/odpi/egeria-workspaces/pull/651)).
- **Report specs held in Egeria are read from the Portal's consumer folder.** The quickstart's default
  `PYEGERIA_REPORT_SPEC_FOLDERS` is now `ReportSpecFolder::Consumer::Portal`, under the root collection
  `RootCollection::ReportSpecs`; the old folder `ReportSpecFolder::EgeriaPortal` is no longer read. On each
  Egeria that a quickstart Portal reads, run
  `compose-configs/egeria-quickstart/PyegeriaWebHandler/egeria-held-specs/REPORT_SPEC_CONSUMER_FOLDERS.dr-egeria.md`
  once with Dr.Egeria (run `--validate` first). Until it has run, the Portal uses its local copies of its two
  specs, and the "Used by" row says "not read". To keep the old folder, set
  `PYEGERIA_REPORT_SPEC_FOLDERS=ReportSpecFolder::EgeriaPortal`.
- **Dashboard sheets held in Egeria are listed from the dashboard folders.** On an existing Egeria, run the
  **Dashboard Folders** batch and then **Useful Dashboards** from Data Initialization in Portal Admin; on a new
  install they run by default ([#829](https://github.com/odpi/egeria-workspaces/pull/829)).
- **Dashboard placements**: `emphasis` is renamed `presentationStyle`, and MeasurementSpecification references
  become relationships ([#796](https://github.com/odpi/egeria-workspaces/pull/796),
  [#795](https://github.com/odpi/egeria-workspaces/pull/795)).
- **Rendered report text changed with pyegeria 6.2.37** (LIST cells, "more may exist" notes). Anything that parses
  the Portal's rendered tables should be re-checked; see the *Report Specs* tutorial, Part C ([#853](https://github.com/odpi/egeria-workspaces/pull/853)).
- **Postgres templates take a secrets store** ([#679](https://github.com/odpi/egeria-workspaces/pull/679)).
- **Egeria Advisor runs as `egeriaadvisornpa`** in quickstart ([#828](https://github.com/odpi/egeria-workspaces/pull/828)).
- **Counts show what the signed-in user can see.** Elements anchored to Promise or Memento elements appear only with
  the Promise / Memento toggle on, and content in a governance zone appears only to users with access to that zone.
- **If you call pyegeria's `find_data_assets` yourself** (in notebooks or scripts), it returns only ACTIVE assets by
  default; pass `content_status_list=[]` to include assets with no content status. The Portal's lists already do.
- **A Dr.Egeria block that runs nothing is no longer reported as a success.** Through the Portal's MCP tool
  `dr_egeria_run_block`, a block whose headings are a level off says so, with hints that name the line and the fix
  once pyegeria provides them ([#895](https://github.com/odpi/egeria-workspaces/pull/895)).
- **Optional firewall for the shared Postgres port.** `compose-configs/shared-infra/systemd/egeria-pg-firewall.service`
  drops connections to 5442 unless they come from a Docker network; the README there has the check and its limits
  (IPv4 only) ([#895](https://github.com/odpi/egeria-workspaces/pull/895)).
- **`fresh-start-local` waits for the platform to report healthy**, and handles Podman the way `quick-start-local`
  does. Re-running a start script keeps the `provisioner` password; the shared-infra README says when a new one is
  made ([#893](https://github.com/odpi/egeria-workspaces/pull/893)).
- **"Healthy" means the platform's web server is up.** Egeria's servers take about 4 more minutes, and The Catalog
  keeps filling in after that; the start scripts now say so ([#897](https://github.com/odpi/egeria-workspaces/pull/897)).

## Where the detail lives

The full list of changes, with links to each pull request, is in the `[6.3]` section of
[CHANGELOG.md](CHANGELOG.md). Work that is still open is in `BACKLOG.md`, and finished work is in
`BACKLOG-ARCHIVE.md`.

---

# Egeria Workspaces 6.2

Seven weeks, 686 commits, and an Overview dashboard that now shows only what it has actually measured.

Since the `v6.1` tag on August 20, `egeria-workspaces` has been about trust and operability: dashboards that
stop inventing numbers, a portal with one consistent frame and a global Promise/Memento toggle, a
bootstrap process that loads Dr.Egeria content as the right people, and a quickstart that heals itself
and survives a reboot. It aligns with **Egeria 6.2** and **pyegeria 6.2.0**. **This is the 6.2 release.**

**6.2** &middot; **686** commits &middot; **45** features &middot; **93** fixes &middot; **1.6** months

## Try it

- **Live demo, no install** — **[egeria.pdr-associates.com](https://egeria.pdr-associates.com)**. Register
  free, pick a Coco Pharmaceuticals persona, explore in your browser.
- **Run it yourself** — [Getting started](https://github.com/odpi/egeria-workspaces#getting-started)
  (Quickstart or Freshstart, local via Docker/Podman).
- **Watch** (Egeria Project on YouTube):
  [Quickstart — Egeria up and running in under 2 mins](https://www.youtube.com/watch?v=1Sfu5mHA1u8) &middot;
  [Accessing Egeria's Demo Environment](https://www.youtube.com/watch?v=JV2UdEo1k8A) &middot;
  [Egeria Workspaces](https://www.youtube.com/watch?v=igIVACD4b_g)

---

## Late Aug: a platform that heals, and bootstrap you can watch

After 6.1 the first job was making the stack harder to knock over and easier to see into.

- **Auto-heal for unhealthy containers** in the shared infrastructure, with alerting, plus restart policies
  on every Freshstart service (it had none) and a `egeria-main` healthcheck that can now actually fail.
- **Let's Encrypt issuance and renewal fixed**, with a cert-watch notifier and SANs preserved across renewals.
- **Bootstrap runs batches in the background and polls for completion**, logs per-file outcomes, and adds an
  **Activity Log** tab and a **Recent Activity** panel for `bootstrap.log` in the admin area. Orphaned
  `dr_egeria` subprocesses are killed on timeout or cancel.
- **Design patterns** gained a load-order manifest and a viewer in Solution Architect; the Coco workbook
  scenario folders are linked into the Dr.Egeria inbox with their source numbering.
- A **capability hierarchy** screen and governance-process drill-down for QuickStart; the superseded
  GovernanceStrategy group is hidden from the governance tree.
- Slow list endpoints got caches or cheaper queries: Operations engine actions, collection roots, and
  governance definitions (graph depth 0).
- Every list pane that lacked one now has a **Refresh** button, mirrored into Freshstart.

## Early Sep: security hardening and the Egeria Advisor / Resource Explorer tiles

- **Security fixes** in the REST API and dashboards: path-traversal guards, an SSRF guard on OpenAPI spec
  fetch, lexical validation of `http_collections_path`, and no more raw exception text returned to clients.
  The repository was also hardened against OpenSSF Scorecard checks.
- **Omni-search** now includes REST API endpoints and pyegeria classes and methods.
- **Egeria Advisor and Resource Explorer** (both marked Alpha) work from the portal: SSO handoff fixed,
  optional HTTPS vhosts, wildcard certificates via DNS-01, tile URLs derived from the request, and the
  Advisor's exclusive-access lock removed.
- **Trellis** can reach Egeria from all three services, and there is a guide to deploying it with the QuickStart.
- Performance and tuning: the platform JVM and shared Postgres were retuned off stock defaults, Kafka
  retention and heap settings now take effect, the parentless-collections list dropped from 46.6 s to 12.5 s,
  and the Catalog's Annotations tab no longer times out at 90 s.
- **`jdbcMaximumPoolSize`** is set in the server-config template, addressing HikariPool connection-pool timeouts.
- The nightly demo reset is visible instead of looking like an outage; the Portal restarts after a reboot and
  keeps the alert address; a cached persona no longer carries across Portal accounts.

## Mid Sep: Explorer, Data Mesh, and docs

- **Data Mesh** app for the Digital Products graph, with wrapped labels and a roughly 17x faster load.
- **Egeria Explorer**: a new **Namespaces** tab, Collections fixes, Governance Process properties, the ISC
  Mermaid mismatch fixed, lists alphabetised, and detail views now default to graph depth 5.
  Relationship lists show the real relationship type instead of a misleading "Appointments" suffix.
- **Project classifications** (including ProjectKind) were always empty and now display.
- **Local Dashboards** gained a Digital Product and Subscription tutorial and generic analytic report specs.
- Dr.Egeria templates were regenerated several times to follow pyegeria attribute changes, with new
  Curation, Investigation, NamingStandardsVocabulary, subscription, data contract, and data product templates.

## Late Sep–Oct: one portal frame, Promise/Memento, and honest Overview data

- **One shared app bar on every portal app**, and a **My Profile** app served from the portal.
- **Global Promise/Memento (`forLineage`) toggle**, on by default, to show or hide Promise and Memento
  elements, also available on the Data Mesh view. It is per tab and page, restores the selected item in
  Explorer and the Tech Catalog, and is hidden on the Explorer home.
- **Time sliders reach back to the oldest element in view.**
- **Detail panes paint faster**: solution blueprint and component detail show a quick depth-1 view first,
  the component tree comes from a single relationships call, and list-everything-and-filter fallbacks
  were replaced.
- **Egeria Overview now shows real data only.** KPI tiles show a dash rather than a sample number, static
  markup no longer ships invented content, and section badges follow what loaded. New live KPIs cover
  quality, schema, confidentiality, **survey coverage** (failed surveys are distinguished from successful
  ones; coverage counts completed surveys only), survey freshness, data stores by kind, engine-action
  health, **assets by technology**, and **recent activity** from curated content types (people's changes only).
  Queries run as the persona picked in the Portal, and the header chip says whom the data is for.
- **Coco Pharmaceuticals Video Blog** box on the portal home.
- **Data Initialization recurses into subfolders** ([#618](https://github.com/odpi/egeria-workspaces/pull/618)):
  `_batch.json` can order subfolders and use an `exclude` field; a per-file or per-folder `userid` loads
  content as the owning persona; each file runs once per pass; the admin panel shows a run ledger and
  validation notes; the Coco workbooks are ordered from their READMEs. See `DR_EGERIA_AUTO_LOADING_GUIDE.md`.

## Underneath all of it

- **93 fixes** alongside 45 features. Among them: a proxy header bug (invalid `X-Forwarded-Host`) that broke
  tile URLs, Promise/Memento toggling that lost the Tech Catalog section, Lineage Explorer search that could
  not tell "searching" from "no results", and the Supply Chains list that was slow to load.
- **pyegeria tracking**: `quick-start-local` and `fresh-start-local` install the latest pyegeria on every run
  unless pinned; a new `--refresh-pyegeria` flag busts cached layers; the Jupyter dual-install gotcha is
  documented and fixed. pyegeria 6.2.0 is released alongside this release, so images pick it up on
  their next build.
- **Egeria 6.2**: platform images are pinned to `odpi/egeria-platform:6.2` rather than a moving digest, and
  Overview reads survey findings correctly given 6.2's annotation reuse.
- Prefect (optional) upgraded to 3.8.6; the Airflow scheduler health server is enabled; a
  `reset-egeria-db.sh` helper was added.

**Commits by author:** 470 — Dan Wolfson &middot; 164 — Mandy Chessell &middot; 52 — dependabot[bot]

---

## Upgrade notes

- **Data Initialization now loads files as persona users.** Files and folders can name a `userid`. Each
  user's password comes from `EGERIA_BOOTSTRAP_PASSWORD_<USERID>`, then `EGERIA_USER_PASSWORD`, then `secret`.
  Subfolders are now processed, so review your `_batch.json` files; `DR_EGERIA_AUTO_LOADING_GUIDE.md` explains how.
- **Overview no longer shows placeholder numbers.** A dash means "not measured yet", not zero.
- **Promise/Memento elements are shown by default.** Use the toggle in the app bar to hide them.
- **pyegeria is no longer pinned by default** in `quick-start-local` / `fresh-start-local`; pin it explicitly
  if you need a fixed version.
- **Platform images are pinned to `odpi/egeria-platform:6.2`.** Rebuild the `egeria-main` image to move to it.
  `--refresh-platform` re-pins to the newest `latest` image instead, which takes you off 6.2.
- **Docker Desktop publishes ports on `127.0.0.1` only.** Add `--lan` to `quick-start-local` / `fresh-start-local`
  to reach the stack by machine name or from other machines.

## Where the detail lives

This is the shape of it, not the whole thing — 686 commits don't fit in a release note. The blow-by-blow,
including root causes and what was tried and rejected along the way, lives in `BACKLOG.md` for anything
still open and `BACKLOG-ARCHIVE.md` for everything closed.

*egeria-workspaces 6.2 &middot; v6.1 → 6.2 &middot; compiled from git history*
