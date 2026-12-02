# ============================================================
# ORDERS INGESTION
# Extract orders from WooCommerce REST API,
# and save them as JSON to the Data Lake (raw/woocommerce/orders).
# Data Factory (pl_copy_woocommerce_to_raw) loads them into
#   raw.woocommerce_orders       (including the billing data, customers are derived from it in staging)
#   raw.woocommerce_order_items  (from the line_items of each order)
#   raw.woocommerce_order_meta   (from the meta_data of each order, only the keys in META_KEYS)
# ============================================================


# ------------------------------------------------------------
# 1. IMPORT LIBRARIES
# ------------------------------------------------------------
import json
import os
from datetime import date

from azure.identity import DefaultAzureCredential
from azure.storage.filedatalake import DataLakeServiceClient
import requests
from dotenv import load_dotenv


# ------------------------------------------------------------
# 2. WOOCOMMERCE API CONFIGURATION
# ------------------------------------------------------------


# API keys come from the .env file (not stored in the code)
load_dotenv()
consumer_key = os.getenv("WC_CONSUMER_KEY")
consumer_secret = os.getenv("WC_CONSUMER_SECRET")
shop_url = "https://luandla.de/"

# meta_data keys to keep (order attribution: where the buyer came from).
# meta_data also holds payment tokens, card digits and plugin secrets,
# so only these keys are saved to the lake (data minimization, like _fields).
# _wc_order_attribution_user_agent is left out on purpose (browser fingerprint).
META_KEYS = [
    "_wc_order_attribution_source_type",
    "_wc_order_attribution_utm_source",
    "_wc_order_attribution_utm_medium",
    "_wc_order_attribution_utm_campaign",
    "_wc_order_attribution_utm_source_platform",
    "_wc_order_attribution_referrer",
    "_wc_order_attribution_device_type",
    "_wc_order_attribution_session_entry",
    "_wc_order_attribution_session_count",
    "_wc_order_attribution_session_pages",
    "_wc_order_attribution_session_start_time",
]

#get all orders
all_orders = []

page = 1

while True:
    # get the orders
    response = requests.get(
        f"{shop_url}/wp-json/wc/v3/orders",
        auth=(consumer_key, consumer_secret),
        params={
            "per_page": 100,
            "page": page,
            # Only the billing fields the analysis needs (data minimization):
            # no street, phone, company or VAT ID; payment_method_title is left out
            # because it can contain the PayPal e-mail address
            "_fields": (
                "id,status,currency,date_created,date_modified,date_paid,date_completed,"
                "customer_id,payment_method,discount_total,shipping_total,total_tax,total,"
                "billing.first_name,billing.last_name,billing.email,"
                "billing.postcode,billing.city,billing.country,"
                "line_items,meta_data"
            )
        }
    )

    orders = response.json()

    if not orders:
         break

    all_orders.extend(orders)

    page += 1

print(f"Number of orders extracted: {len(all_orders)}")


# Keep only the meta_data entries in META_KEYS (same structure as delivered:
# a list of {"key": ..., "value": ...}); the other fields stay unchanged
meta_rows = 0

for order in all_orders:
    kept = []

    for entry in order["meta_data"]:
        if entry["key"] in META_KEYS:

            # Landing page without the query string: it contains click IDs
            # (gclid, gbraid, srsltid) that are not needed for the analysis
            if entry["key"] == "_wc_order_attribution_session_entry":
                entry["value"] = entry["value"].split("?")[0]

            # Only the key and value (WooCommerce also sends an internal meta ID)
            kept.append({"key": entry["key"], "value": entry["value"]})

    order["meta_data"] = kept
    meta_rows += len(kept)

print(f"Number of meta_data entries kept: {meta_rows}")


# ------------------------------------------------------------
# 3. SAVE RAW DATA TO THE DATA LAKE
# (the API response as a JSON file, unchanged except for the filtered meta_data)
# ------------------------------------------------------------

# Address of the Data Lake (dfs = Data Lake endpoint)
account_url = "https://stluandlalake.dfs.core.windows.net"

# Log in with the Azure CLI login (az login), no storage key
credential = DefaultAzureCredential()

# Connection to the storage account
service_client = DataLakeServiceClient(
    account_url=account_url,
    credential=credential
)

# Connection to the raw container
file_system_client = service_client.get_file_system_client("raw")

# Today's date as text, e.g. "2026-09-27" (one file per load)
load_date = date.today().isoformat()

# Path inside the raw container; folders are created automatically
file_path = f"woocommerce/orders/orders_{load_date}.json"

# Convert the API response to JSON text
# ensure_ascii=False keeps umlauts (ä, ö, ü) readable, indent=2 makes it readable in the portal
json_text = json.dumps(all_orders, ensure_ascii=False, indent=2)

# Upload the file (overwrite=True: a second run on the same day replaces that day's file)
file_client = file_system_client.get_file_client(file_path)
file_client.upload_data(json_text.encode("utf-8"), overwrite=True)

print(f"Saved to Data Lake: raw/{file_path}")
