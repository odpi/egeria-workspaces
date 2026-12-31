<!-- SPDX-License-Identifier: CC-BY-4.0 -->
<!-- Copyright Contributors to the ODPi Egeria project. -->

# Using the Egeria Freshstart Environment

If you are viewing this file in a Jupyter server, the freshstart environment is ready to use.

By default this Jupyter environment mounts:

- `distribution-hub`
- `landing-area`
- `loading-bay`
- `work`
- `workbooks`
- `config`

## Tell Jupyter who you are

Notebooks call Egeria as a user of this Freshstart, and there is no default. Create an account for the purpose on the
Portal's Admin page, sign in to the Portal with it once so that its password is your own, and add it to
`compose-configs/egeria-freshstart/.env`, which git ignores:

```
JUPYTER_EGERIA_USER=<user id>
JUPYTER_EGERIA_USER_PASSWORD=<password>
```

Then run `./fresh-start-local` again. Everybody who uses this Jupyter uses this account. If the password contains a `$`,
put it in single quotes.

## Your folders

These folders are mounted from the `exchange-freshstart` and `work` folders in the `egeria-workspaces` repository.

Freshstart platform secrets are resolved in the container at `/deployments/secrets` and are mounted from `runtime-volumes/freshstart-platform-data/secrets`.

For deployment details and startup scripts, see `compose-configs/egeria-freshstart/README.md`.

