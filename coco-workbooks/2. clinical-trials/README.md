<!-- SPDX-License-Identifier: CC-BY-4.0 -->
<!-- Copyright Contributors to the Egeria project. -->

# Clinical Trials

Coco Pharmaceuticals decide to invest in the pipelines and processes that receive data from a hospital as part of a clinical trial.  This process must be carefully monitored to be sure that the data used to measure the effectiveness of new drugs is accurate.

The [receive-data-from-hospitals.ipynb](receive-data-from-hospitals.ipynb) walks through the process of setting up new clinical trials and receiving data.  Its aim is to demonstrate fine-grained lineage and data mappings along with the use of certifications to control the flow of data.

## Before you start

* Start Airflow and Marquez with the quickstart: `./quick-start-local --with-airflow-marquez`.
* Load the Data Hub set first: in the Portal, **Admin > Data Initialization > Coco - 1. Data Hub**.  It registers the
  `clinical_trials` catalog that the notebook uses.




----
License: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/),
Copyright Contributors to the ODPi Egeria project.