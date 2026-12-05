# ============================================================
# CATEGORIES INGESTION
# Extract product categories from WooCommerce REST API
# and save them as JSON to the Data Lake (raw/woocommerce/categories).
# Data Factory (pl_copy_woocommerce_to_raw) loads them into raw.woocommerce_categories
# (main categories and subcategories in one table)
# ============================================================

import logging
from datetime import date

from extract.lake import save_json
from extract.woocommerce import get_all


def main(load_date):
    # Extract all categories and save them to the lake

    categories = get_all("products/categories", "id,name,slug,parent")
    logging.info(f"Number of categories extracted: {len(categories)}")

    return save_json(categories, "woocommerce/categories", "categories", load_date)


# Only when the script is started by hand (not by the Function App)
if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    logging.basicConfig(level=logging.INFO)     # show info messages locally
    main(date.today().isoformat())

    
