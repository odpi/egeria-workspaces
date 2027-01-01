<!-- SPDX-License-Identifier: CC-BY-4.0 -->
<!-- Copyright Contributors to the ODPi Egeria project. -->

# Moving to a new checkout

You don't need a new checkout to update: `git pull` in the one you have, then run its start script again. This page is for
when you do want another one, for example on a bigger disk or to start from a clean copy.

A checkout holds more than what is in git. Your settings, passwords, certificates and files are in folders that git
ignores, so a new clone doesn't have them.

## What you don't need to copy

These are kept by Docker (or Podman) and not in the checkout. The new checkout finds them on the same machine:

- everything in Egeria, for Quickstart and for Freshstart
- the Portal's favorites, feedback and demo accounts
- the other databases in the shared PostgreSQL, such as `egeria_ods` and `coco_data_hub`
- Unity Catalog's catalogs.

Don't remove Docker volumes while you move (`docker compose down -v`, `docker volume rm`): that is where all this is.

## What to bring along

Copy what exists. You won't have all of these.

| What | Where | Without it |
|---|---|---|
| Shared services' settings and passwords | `compose-configs/shared-infra/.env` | New passwords are made, and programs that use the old ones, such as Trellis, can't connect |
| Quickstart's settings | `compose-configs/egeria-quickstart/.env`, `.env.ssl`, `.env.demo`, `.env.pyegeria` | Your settings are lost, and everybody has to sign in again |
| Freshstart's settings | `compose-configs/egeria-freshstart/.env`, `.env.ssl`, `.env.pyegeria` | The start stops, because the Portal's password for Egeria is missing |
| Freshstart's accounts | `runtime-volumes/freshstart-platform-data/secrets/` | Only the accounts that come with Freshstart can sign in, with their first passwords |
| Files you or other programs added to Quickstart's secrets | `runtime-volumes/quickstart-platform-data/secrets/`, such as `resource-explorer.omsecrets` | The programs that use them can't sign in |
| Certificates | `runtime-volumes/certs-quickstart/`, `certs-freshstart/`, `certs-letsencrypt/` and `letsencrypt/` | A new self-signed certificate is made, and browsers warn again |
| Kafka's data | `runtime-volumes/shared-infra-hardened-kafka/` | Messages that nobody has read yet are lost |
| The Portals' own settings | `runtime-volumes/quickstart-demo-data/`, `runtime-volumes/freshstart-demo-data/` | What was set on the Admin page is lost |
| Dashboard sheets | `runtime-volumes/quickstart-pyegeria-state/`, `runtime-volumes/freshstart-pyegeria-state/` | Your dashboard sheets are lost |
| Obsidian's settings | `runtime-volumes/obsidian-config/` | Obsidian starts as new |
| Files that Egeria and you exchange | `exchange-quickstart/` and `exchange-freshstart/`: `landing-area`, `distribution-hub`, your own files in `loading-bay`, and in Quickstart `coco-data-lake` and `treasury-dts-history` | Egeria still describes the files, but they aren't there |
| Your own files | `work/`, and the notebooks you added or changed in `workbooks/`, `coco-workbooks/` and `templates/` | They stay behind in the old checkout |
| Backups | `compose-configs/shared-infra/egeria-db-backups/`, `runtime-volumes/egeria-resets/`, `runtime-volumes/demo-sync/` | They stay behind in the old checkout |
| Optional programs you use | Their folder in `compose-configs/optional-associated-runtimes/`: `.env`, `.env.re-worker`, and Airflow's `runtime-data/` | They need to be set up again |

The start scripts make these again, so leave them: `runtime-volumes/*/data/servers`, `runtime-volumes/quickstart-apache-web`,
`runtime-volumes/freshstart-apache-web`, `runtime-volumes/quickstart-workbench-access`, and `config_workspaces.json` in
`exchange-quickstart/config` and `exchange-freshstart/config`. The logs in `runtime-volumes/*/logs` are yours to keep or not.

To see what git doesn't have in the old checkout, run this there. `!!` marks what git ignores, `??` what is new, and `M` what
you changed:

```bash
git status --short --ignored
```

## The move

In this example, both checkouts are on the same machine.

1. **Tell the people who use it**, and stop everything from the **old** checkout: the stacks, the shared services, Unity
   Catalog, and Airflow and Marquez if you use them. The [README](https://github.com/odpi/egeria-workspaces/blob/main/README.md)
   has the commands, under *Stop it*.
2. **Make the new checkout** with `git clone`, in a folder next to the old one.
3. **Copy** what the table lists. On Linux, some files belong to the containers' users, so keep the owners. For example:

   ```bash
   sudo cp -a old/runtime-volumes/shared-infra-hardened-kafka new/runtime-volumes/
   cp -p old/compose-configs/shared-infra/.env new/compose-configs/shared-infra/
   ```

   The `.env` files and the `secrets` and `certs` folders hold passwords and keys. Copy them only to where the same people can
   read them, and don't add them to git.
4. **Correct two settings that hold a full path.** They still name the old checkout:
   - `HARDENED_KAFKA_DATA_DIR` in `compose-configs/shared-infra/.env`
   - `CERT_DIR` in `.env.ssl` and `.env.demo` of each stack.

   This shows them, and no other setting:

   ```bash
   grep -HE "^(HARDENED_KAFKA_DATA_DIR|CERT_DIR)=" compose-configs/*/.env compose-configs/*/.env.ssl compose-configs/*/.env.demo
   ```

5. **Start from the new checkout**, with the same options as before. The containers are made again, because the folders they
   use have moved. Their data is kept.
6. **Unity Catalog stays with the old checkout** for as long as that exists. The start script says so, and gives the command
   that moves it to the new one.
7. **Check it**: sign in to the Portal, and open something that you made. Keep the old checkout until you are sure, and don't
   start anything from it. Starting it makes the containers use its folders again.

If you rename or move the folder itself, there is nothing to copy. Stop everything first, then do steps 4, 5 and 7.
