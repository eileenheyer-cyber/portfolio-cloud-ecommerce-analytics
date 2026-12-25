# ============================================================
# DATA LAKE HELPER
# Saves a list of records as a JSON file (or a ready text, e.g. CSV)
# to the raw container.
# Used by all extract scripts.
# ============================================================

import json
import logging

from azure.identity import DefaultAzureCredential
from azure.storage.filedatalake import DataLakeServiceClient

# Address of the Data Lake (dfs = Data Lake endpoint)
ACCOUNT_URL = "https://stluandlalake.dfs.core.windows.net"


def save_text(text, file_path):
    # Save a text as raw/<file_path> and return the path.

    # Log in without a key: locally with az login,
    # in Azure with the managed identity of the Function App
    credential = DefaultAzureCredential()

    service_client = DataLakeServiceClient(account_url=ACCOUNT_URL, credential=credential)
    file_system_client = service_client.get_file_system_client("raw")

    # overwrite=True: a second run replaces the existing file
    file_client = file_system_client.get_file_client(file_path)
    file_client.upload_data(text.encode("utf-8"), overwrite=True)

    logging.info(f"Saved to Data Lake: raw/{file_path}")
    return file_path


def save_json(records, folder, name, load_date):
    # Save records as raw/<folder>/<name>_<load_date>.json
    # and return the path.

    # ensure_ascii=False keeps umlauts readable, indent=2 makes it readable in the portal
    json_text = json.dumps(records, ensure_ascii=False, indent=2)
    return save_text(json_text, f"{folder}/{name}_{load_date}.json")
