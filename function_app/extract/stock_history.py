# ============================================================
# STOCK HISTORY
# The database is loaded once a week (D145), but the product files are
# saved every day. This script collects stock, purchase price and price
# of the last days from those files and saves them as one file
# (raw/woocommerce/stock_history/stock_history.json).
# Data Factory (pl_copy_woocommerce_to_raw) loads it into
#   raw.woocommerce_stock_history   (one row per day and product or variant)
# mart.usp_load_mart then adds the days that are missing in
# mart.fact_stock_daily. Days that are already there are not changed.
# ============================================================

import json
import logging
from datetime import date, timedelta

from extract.lake import read_json, save_text

DAYS_BACK = 14      # two weeks: also covers one failed weekly load


def cost_of(item):
    # Purchase price, net (0 = not filled in → None)
    return float((item.get("cost_of_goods_sold") or {}).get("total_value") or 0) or None


def price_of(item):
    return float(item["price"]) if item.get("price") else None


def rows_of(products, variations, day):
    # Same three parts as FACT_STOCK_DAILY in mart.usp_load_mart:
    # only products and variants that are published in the shop
    rows = []

    def add(product_id, variation_id, variant, stock, cost, price):
        rows.append({
            "stock_date": day,
            "product_id": product_id,
            "variation_id": variation_id,       # 0 = no variant
            "variant": variant,
            "stock_quantity": stock,
            "unit_cost": cost,
            "price": price,
        })

    for p in products:
        if p["status"] != "publish":
            continue
        stock = p.get("stock_quantity")

        # Simple products
        if p["type"] == "simple":
            add(p["id"], 0, None, stock, cost_of(p), price_of(p))

        if p["type"] == "variable":
            own = [v for v in variations if v["parent_id"] == p["id"] and v["status"] == "publish"]

            # All variants share one stock number: one row, average cost of the variants
            if stock is not None:
                costs = [cost_of(v) for v in own if cost_of(v)]
                add(p["id"], 0, None, stock, sum(costs) / len(costs) if costs else None, price_of(p))

            # Variants with their own stock
            for v in own:
                if v.get("stock_quantity") is not None:
                    name = v["attributes"][0]["option"] if v["attributes"] else None
                    add(p["id"], v["id"], name, v["stock_quantity"], cost_of(v), price_of(v))

    return rows


def main(load_date, days_back=DAYS_BACK):
    # Collect the days before load_date (load_date itself is loaded from its own files)

    rows = []
    for back in range(days_back, 0, -1):
        day = (date.fromisoformat(load_date) - timedelta(days=back)).isoformat()
        products = read_json(f"woocommerce/products/products_{day}.json")
        variations = read_json(f"woocommerce/variations/variations_{day}.json")
        if products is None or variations is None:
            logging.warning(f"Stock history: no files for {day}, the day stays empty")
            continue
        rows += rows_of(products, variations, day)

    logging.info(f"Number of stock history rows: {len(rows)}")

    # Always the same file name: if this step fails, the last good file is loaded again
    return save_text(json.dumps(rows, ensure_ascii=False), "woocommerce/stock_history/stock_history.json")


# Only when the script is started by hand, e.g. after a longer gap:
#   python -m extract.stock_history 60      (from function_app/, then start pl_daily_load)
if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.INFO)     # show info messages locally
    main(date.today().isoformat(), int(sys.argv[1]) if len(sys.argv) > 1 else DAYS_BACK)
