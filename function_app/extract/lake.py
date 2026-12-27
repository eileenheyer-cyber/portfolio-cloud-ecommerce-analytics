# ============================================================
# DATA LAKE HELPER
# Saves a list of records as a JSON file (or a ready text, e.g. CSV)
# to the raw container.
# Used by all extract scripts.
# ============================================================

import functools
import json
import logging

from azure.core.exceptions import ResourceNotFoundError
from azure.identity import DefaultAzureCredential
from azure.storage.filedatalake import DataLakeServiceClient

# Address of the Data Lake (dfs = Data Lake endpoint)
ACCOUNT_URL = "https://stluandlalake.dfs.core.windows.net"


@functools.cache
def get_container():
    # Client for the raw container, created once per run.

    # Log in without a key: locally with az login,
    # in Azure with the managed identity of the Function App
    service_client = DataLakeServiceClient(account_url=ACCOUNT_URL, credential=DefaultAzureCredential())
    return service_client.get_file_system_client("raw")


def read_json(file_path):
    # Read a JSON file of an earlier run; None if there is no such file.
    try:
        return json.loads(get_container().get_file_client(file_path).download_file().readall())
    except ResourceNotFoundError:
        return None


def save_text(text, file_path):
    # Save a text as raw/<file_path> and return the path.

    # overwrite=True: a second run replaces the existing file
    get_container().get_file_client(file_path).upload_data(text.encode("utf-8"), overwrite=True)

    logging.info(f"Saved to Data Lake: raw/{file_path}")
    return file_path


def save_json(records, folder, name, load_date):
    # Save records as raw/<folder>/<name>_<load_date>.json
    # and return the path.

    # ensure_ascii=False keeps umlauts readable, indent=2 makes it readable in the portal
    json_text = json.dumps(records, ensure_ascii=False, indent=2)
    return save_text(json_text, f"{folder}/{name}_{load_date}.json")
