# ============================================================
# VARIATIONS INGESTION
# Extract the variations of all variable products (e.g. socks in sizes)
# from WooCommerce REST API and save them as JSON to the Data Lake
# (raw/woocommerce/variations).
# Data Factory (pl_copy_woocommerce_to_raw) loads them into
#   raw.woocommerce_variations   (one row per variation)
# Needed for the purchase price: variations have their own COGS (BR-CST-01),
# and for the stock per variant (D142).
# ============================================================

import logging
from datetime import date

from extract.lake import save_json
from extract.woocommerce import as_text, get_all

# Fields to read from the API (only what the raw table needs)
FIELDS = (
    "id,sku,status,price,regular_price,sale_price,"
    "date_created,date_modified,attributes,cost_of_goods_sold,manage_stock,stock_quantity"
)


def main(load_date):
    # Extract the variations of every variable product and save them to the lake

    products = get_all("products", "id,type")
    parent_ids = [p["id"] for p in products if p["type"] == "variable"]
    logging.info(f"Number of variable products: {len(parent_ids)}")

    variations = []
    for parent_id in parent_ids:
        for variation in get_all(f"products/{parent_id}/variations", FIELDS):
            variation["parent_id"] = parent_id      # link to the product (not in the API answer)
            cogs = variation.get("cost_of_goods_sold")
            if cogs:
                cogs["total_value"] = as_text(cogs["total_value"])     # purchase price as text, like price
            # manage_stock = "parent": the number belongs to the product (shared by all variations),
            # so it must not be counted once per variation
            if variation.pop("manage_stock", None) is not True:
                variation["stock_quantity"] = None
            variations.append(variation)

    logging.info(f"Number of variations extracted: {len(variations)}")

    return save_json(variations, "woocommerce/variations", "variations", load_date)


# Only when the script is started by hand (not by the Function App)
if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    logging.basicConfig(level=logging.INFO)     # show info messages locally
    main(date.today().isoformat())
