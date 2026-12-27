# ============================================================
# START THE DATA FACTORY PIPELINE
# After the extract: starts pl_daily_load for the same load_date,
# once a week (D145): Data Factory is billed per run.
# ============================================================

import logging
import os
from datetime import UTC, date, datetime, time, timedelta

from azure.identity import DefaultAzureCredential
from azure.mgmt.datafactory import DataFactoryManagementClient
from azure.mgmt.datafactory.models import RunFilterParameters, RunQueryFilter

RESOURCE_GROUP = "rg-ecommerce-analytics"
FACTORY_NAME = "adf-luandla-analytics"
PIPELINE_NAME = "pl_daily_load"


def get_client():
    return DataFactoryManagementClient(
        DefaultAzureCredential(),
        os.environ["AZURE_SUBSCRIPTION_ID"],
    )


def start_weekly_load(load_date):
    # Load on Monday. If that run failed or did not start, the next days try again
    # until one run of the week (Monday to Sunday, UTC) has succeeded.
    day = date.fromisoformat(load_date)
    monday = datetime.combine(day - timedelta(days=day.weekday()), time(), UTC)
    client = get_client()
    runs = client.pipeline_runs.query_by_factory(
        RESOURCE_GROUP,
        FACTORY_NAME,
        RunFilterParameters(
            last_updated_after=monday,
            last_updated_before=datetime.now(UTC) + timedelta(hours=1),
            filters=[
                RunQueryFilter(operand="PipelineName", operator="Equals", values_property=[PIPELINE_NAME])
            ],
        ),
    )
    # A run from Sunday night can end on Monday: only runs that started this week count
    if any(
        r.status in ("Succeeded", "InProgress", "Queued") and (r.run_start is None or r.run_start >= monday)
        for r in runs.value
    ):
        logging.info("Data Factory not started: this week is already loaded")
        return None
    return start_daily_load(load_date, client)


def start_daily_load(load_date, client=None):
    # Start the pipeline and return the run ID (does not wait for the end)
    client = client or get_client()
    run = client.pipelines.create_run(
        RESOURCE_GROUP,
        FACTORY_NAME,
        PIPELINE_NAME,
        parameters={"load_date": load_date},
    )
    logging.info(f"Data Factory started: {PIPELINE_NAME}, run_id = {run.run_id}")
    return run.run_id
