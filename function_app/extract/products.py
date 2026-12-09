# ============================================================
# PRODUCTS INGESTION
# Extract products from WooCommerce REST API
# and save them as JSON to the Data Lake (raw/woocommerce/products).
# Data Factory (pl_copy_woocommerce_to_raw) loads them into
#   raw.woocommerce_products            (one row per product)
#   raw.woocommerce_product_categories  (one row per product and category)
# ============================================================

import logging
from datetime import date

from extract.lake import save_json
from extract.woocommerce import as_text, get_all

# Fields to read from the API (only what the raw tables need)
FIELDS = (
    "id,name,slug,type,status,sku,brands,price,regular_price,sale_price,"
    "stock_quantity,date_created,date_modified,categories,cost_of_goods_sold"
)


def main(load_date):
    # Extract all products and save them to the lake

    products = get_all("products", FIELDS)
    logging.info(f"Number of products extracted: {len(products)}")

    for product in products:
        cogs = product.get("cost_of_goods_sold")
        if cogs:
            cogs["total_value"] = as_text(cogs["total_value"])     # purchase price as text, like price

    return save_json(products, "woocommerce/products", "products", load_date)


# Only when the script is started by hand (not by the Function App)
if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    logging.basicConfig(level=logging.INFO)     # show info messages locally
    main(date.today().isoformat())
