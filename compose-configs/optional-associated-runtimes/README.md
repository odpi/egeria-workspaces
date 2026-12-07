<!-- SPDX-License-Identifier: CC-BY-4.0 -->
<!-- Copyright Contributors to the ODPi Egeria project. -->

# Overview
This directory contains sample Docker Compose scripts for companion runtimes that can be used with Egeria. They are provided for
convenient, supporting experimentation, development, and learning. 
Currently there are compose configurations for:

    * Airflow & Marquez - used for demonstrating Open Lineage and other metadata integrations.
    * Dagster - used for orchestrating pipelines and metadata harvesting with Egeria and OpenLineage.
    * Prefect - used for workflow automation and Egeria catalog integrations.
    * Apache Atlas - an Atlas/Hadoop/Hive stack for demonstrating Egeria's integration with Apache Atlas.
    * DataHub - the DataHub metadata catalog, to support a DataHub and Egeria integration. Uses the shared
        Kafka and Postgres; UI 8870 / API 8871 bound to 127.0.0.1 only. See datahub/README.md.
    * MLflow - a machine learning lifecycle tool, with a MinIO artifact store, for experimenting with Egeria integrations.
    * Milvus - a vector database used in AI workloads.
    * NATS with JetStream - a messaging server, for evaluating NATS against Kafka as Egeria's event bus.
        Ports 4222 (clients) and 8222 (monitoring) are bound to 127.0.0.1 only. See nats/README.md.
    * DuckDB - a federation server used for querying across multiple data sources like Postgres, S3, and Iceberg.
    * Superset—an analytics and reporting dashboard that we use to present Egeria survey results.
    * Unity Catalog—The Open Source version of Unity Catalog—we use for demonstrating Egeria's integration with other catalogs.
        * Two deployments - one using Postgres and one native.
    * Ollama - a local LLM runtime, for experimenting with local model inference alongside Egeria (no dedicated README yet).
    * Phoenix - Arize Phoenix, for tracing LLM and agent calls (OpenTelemetry/OpenInference), such as Resource
        Explorer's chat tool calls. Its ports (6006 UI and OTLP/HTTP, 4317 OTLP/gRPC) are bound to 127.0.0.1 only.
    * Deltalake-Spark - a data lake framework for storing and processing data - this is a small sandbox configuration but includes
        other components that may be useful for additional experiments such as:
        * Spark - a distributed computing framework for processing large datasets
        * Delta Lake - a storage layer for Apache Spark that provides ACID transactions, scalable metadata handling, and more
        * Minio - an S3 compatible object store
        * Hive metastore - a metadata store for managing tables and databases
    * Trellis - Resource Explorer and Egeria Advisor, containerized (demo profile); see
        trellis/DEPLOYING-TRELLIS.md for the demo, Mac-developer and Linux-developer
        configurations, and trellis/README.md for the compose detail and GPU overlays for
        Ollama (ROCm, NVIDIA).
    * TestGen - DataKitchen's DataOps TestGen, seeded with one project per coco database, for
        comparing its profiles and generated tests with Resource Explorer's quality checks;
        metadata in the shared Postgres; UI 8501 / API 8531 bound to 127.0.0.1 only. See
        testgen/README.md.
        

As always, your feedback and participation are welcome. 


License: CC BY 4.0, Copyright Contributors to the ODPi Egeria project.