<!-- SPDX-License-Identifier: CC-BY-4.0 -->
<!-- Copyright Contributors to the ODPi Egeria project. -->

# NATS with JetStream — optional runtime

**This runtime is for evaluating [NATS](https://docs.nats.io/) against Kafka as Egeria's event
bus.** It is not a supported replacement. Starting it changes nothing in Egeria or in
shared-infra: Egeria keeps using the shared Kafka, and this repository contains no NATS
connector for Egeria. NATS does not speak the Kafka protocol, so a Kafka client cannot simply
be pointed at it.

[JetStream](https://docs.nats.io/nats-concepts/jetstream) is NATS's persistence layer
(streams, consumers, replay). Without it NATS only delivers to subscribers that are connected
at the time, so it is enabled here.

## Start and stop

Needs `egeria_network`, which `compose-configs/shared-infra/ensure-shared-infra.sh` creates.
The shared Kafka and Postgres are not used. From this directory:

```bash
docker compose up -d
```

```bash
docker compose down
```

`down` keeps the JetStream data in the `nats-jetstream-data` volume. `docker compose down -v`
deletes it.

## Ports

| Host | Container | |
|---|---|---|
| `127.0.0.1:4222` | 4222 | Client connections |
| `127.0.0.1:8222` | 8222 | HTTP monitoring |

There is **no authentication and no TLS**, so both ports are bound to `127.0.0.1` only,
whatever `EGERIA_BIND_IP` says. Any container on `egeria_network` can connect.

## Pointing a client at it

| Where the client runs | URL |
|---|---|
| On the host | `nats://localhost:4222` |
| In a container on `egeria_network` | `nats://egeria-optional-nats:4222` |

## Checking JetStream

The monitoring endpoint shows whether JetStream is enabled, its limits, and what is stored:

```bash
curl -s http://localhost:8222/jsz
```

A response with a `config` block and no `"disabled": true` means JetStream is on.

The [`nats` CLI](https://github.com/nats-io/natscli) is not part of the server image. It is in
`natsio/nats-box`, which can be run on the same network:

```bash
docker run --rm -it --network egeria_network natsio/nats-box:latest
```

Then, inside that shell:

```bash
export NATS_URL=nats://egeria-optional-nats:4222
nats stream add EVAL --subjects 'eval.>' --storage file --defaults
nats pub eval.hello 'first message'
nats stream view EVAL
nats stream rm EVAL --force
```

## Limits

Set in [nats-server.conf](nats-server.conf): 256 MB of memory storage, 4 GB of file storage,
and a 1 GB container memory limit. The server is a single node, so streams can have only one
replica; it says nothing about clustering or failover.

## Comparing with Kafka

Points an evaluation would have to settle. None of them has been tested here.

| Kafka, as Egeria uses it here | NATS JetStream counterpart |
|---|---|
| Topic | Stream capturing one or more subjects |
| Consumer group with committed offsets | Durable consumer |
| Partition and its ordering | No partitions; ordering is per stream |
| Time and size retention per topic | Stream limits (`max_age`, `max_bytes`, `max_msgs`) |
| Egeria's Kafka open metadata topic connector | A NATS topic connector would have to be written |

The shared Kafka in shared-infra is a single broker with a 3 GB heap and 24-hour retention,
which is the baseline for any resource comparison on the same host.

As always, your feedback and participation are welcome.

License: CC BY 4.0, Copyright Contributors to the ODPi Egeria project.
