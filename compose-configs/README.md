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
2026. The Egeria platform's own connections follow the rule: `kafkaEndpoint` and `repositoryDatabaseURL` in
`runtime-volumes/quickstart-platform-data/quickstart.application.properties` (and the freshstart file, and the chart's
copies) name `egeria-shared-kafka:9192` and `egeria-shared-postgres:5442`. The "Egeria Kafka Endpoint" that
`gen-env.sh` writes into catalogued topic endpoints is not changed: it is part of those elements' identity.
An install where shared-infra is on another machine, and container names do not resolve, sets
`SHARED_POSTGRES_HOST`, `SHARED_KAFKA_INTERNAL` and `OPENLINEAGE_PROXY_URL` to the published-port route (see
`shared-infra/.env.example`) and changes those two platform properties the same way.

Run `docker compose` on `shared-infra/shared-infra.yaml` with `-p egeria-shared-infra`, for example
`docker compose -p egeria-shared-infra -f shared-infra.yaml up -d proxy`. Without it Compose names the project after the
directory, does not recognise the running containers as its own, and fails with a container-name conflict (the OpenLineage
proxy's `egeria-shared-openlineage-proxy-backend` is the usual one). See `shared-infra/README.md`.

As always, your feedback and participation are welcome. 


License: CC BY 4.0, Copyright Contributors to the ODPi Egeria project.