<!-- SPDX-License-Identifier: CC-BY-4.0 -->
<!-- Copyright Contributors to the ODPi Egeria project. -->

# Overview
This directory contains sample Docker Compose scripts to support the deployment of Egeria for experimentation,
development, and learning. In most cases, we recommend starting with the **egeria-quickstart** configuration. Please see the 
[README.md](./egeria-quickstart/README.md) file.

We provide additional docker scripts for related runtimes, and to show some alternative egeria deployments.
More details can be found in each sub-folder.

>Note: The minimum level of Egeria (egeria-platform) required is 6.0. If you have older images you should either remove these old images or modify 
 the docker compose yaml scripts to use the image tag 'stable' (referring to 5.2 production release) or a specific post 5.2 release.


## How containers reach each other
Plain TCP between containers (Postgres on 5442, Kafka on 9192, the OpenLineage proxy on 6000) uses container names on
`egeria_network`, for example `egeria-shared-postgres:5442`. HTTPS to Egeria (9443) stays on `host.docker.internal`,
because the platform's certificate names only `localhost` and `host.docker.internal`. Routing plain TCP through the
host makes every connection cross Docker Desktop's Mac-to-VM network link, which is the failure seen on 9 December
2026. A multi-host install, where container names do not resolve, sets `SHARED_POSTGRES_HOST`, `SHARED_KAFKA_INTERNAL`
and `OPENLINEAGE_PROXY_URL` to the published-port route; see `shared-infra/.env.example`.

As always, your feedback and participation are welcome. 


License: CC BY 4.0, Copyright Contributors to the ODPi Egeria project.