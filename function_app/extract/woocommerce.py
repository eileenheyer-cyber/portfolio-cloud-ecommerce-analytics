# ============================================================
# WOOCOMMERCE HELPER
# Reads all pages of a WooCommerce REST API endpoint.
# Used by the categories, products and orders scripts.
# ============================================================

import os

import requests

SHOP_URL = "https://luandla.de"

# Seconds to wait for an answer before giving up
TIMEOUT = 60


def as_text(value):
    # Number as text, e.g. 12.5 -> "12.5" (None stays None).
    # WooCommerce sends prices as text but COGS as numbers; Data Factory guesses
    # a JSON field's type from the first rows (0 -> Int64) and then fails on 12.5.
    return None if value is None else str(value)


def get_all(endpoint, fields):
    # Read all pages of an endpoint (e.g. "products/categories")
    # and return all items as one list.

    # API keys come from environment variables
    # (locally from the .env file, in Azure from Key Vault)
    auth = (os.environ["WC_CONSUMER_KEY"], os.environ["WC_CONSUMER_SECRET"])

    items = []
    page = 1

    while True:
        response = requests.get(
            f"{SHOP_URL}/wp-json/wc/v3/{endpoint}",
            auth=auth,
            params={"per_page": 100, "page": page, "_fields": fields},
            timeout=TIMEOUT
        )

        # Stop with an error if WooCommerce answers with an error (e.g. 401 wrong key)
        response.raise_for_status()

        page_items = response.json()

        # An empty page means: all items are read
        if not page_items:
            break

        items.extend(page_items)
        page += 1

    return items
