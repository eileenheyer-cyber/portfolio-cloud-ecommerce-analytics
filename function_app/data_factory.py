# ============================================================
# START THE DATA FACTORY PIPELINE
# After the extract: starts pl_daily_load for the same load_date.
# ============================================================

import logging
import os

from azure.identity import DefaultAzureCredential
from azure.mgmt.datafactory import DataFactoryManagementClient

RESOURCE_GROUP = "rg-ecommerce-analytics"
FACTORY_NAME = "adf-luandla-analytics"
PIPELINE_NAME = "pl_daily_load"


def start_daily_load(load_date):
    # Start the pipeline and return the run ID (does not wait for the end)
    client = DataFactoryManagementClient(
        DefaultAzureCredential(),
        os.environ["AZURE_SUBSCRIPTION_ID"],
    )
    run = client.pipelines.create_run(
        RESOURCE_GROUP,
        FACTORY_NAME,
        PIPELINE_NAME,
        parameters={"load_date": load_date},
    )
    logging.info(f"Data Factory started: {PIPELINE_NAME}, run_id = {run.run_id}")
    return run.run_id
