"""Fill missing days of mart.fact_stock_daily from the daily product files in the Data Lake (D141).

The database is loaded once a week (D145), the files are saved every day: this script adds the days in between.
Days that are already in the table are not touched. A day without a product file stays empty. Variants are included
since their stock is in the files (2026-12-25, D142); older days have simple products only.
Usage:  app/.venv/bin/python scripts/stock_history.py [--dry-run]
"""

import json
import pathlib
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "app"))
from data import connect  # noqa: E402  (same login as the app)

STORAGE_ACCOUNT = "stluandlalake"
FOLDER = "woocommerce"                                       # in container raw


def az(*args):
    command = ["az", "storage", "fs", *args, "--account-name", STORAGE_ACCOUNT, "-f", "raw", "--auth-mode", "login"]
    return subprocess.run(command, check=True, capture_output=True, text=True).stdout


def cost_of(item):
    return float((item.get("cost_of_goods_sold") or {}).get("total_value") or 0) or None    # 0 = not filled in


def price_of(item):
    return float(item["price"]) if item.get("price") else None


def rows_of(products, variations, date_key):
    # Same three parts as FACT_STOCK_DAILY in mart.usp_load_mart, only products and variants in the shop
    rows = []
    has_variant_stock = any("stock_quantity" in v for v in variations)      # not in the files before 2026-12-25
    for p in products:
        if p["status"] != "publish":
            continue
        stock = p.get("stock_quantity")
        if p["type"] == "simple":
            rows.append((date_key, p["id"], 0, None, stock, cost_of(p), price_of(p)))
        if p["type"] != "variable" or not has_variant_stock:
            continue
        own = [v for v in variations if v["parent_id"] == p["id"] and v["status"] == "publish"]
        if stock is not None:                                               # all variants share one stock number
            costs = [cost_of(v) for v in own if cost_of(v)]
            rows.append((date_key, p["id"], 0, None, stock, sum(costs) / len(costs) if costs else None, price_of(p)))
        for v in own:
            if v.get("stock_quantity") is not None:
                name = v["attributes"][0]["option"] if v["attributes"] else None
                rows.append((date_key, p["id"], v["id"], name, v["stock_quantity"], cost_of(v), price_of(v)))
    return rows


def files_per_day(name):
    days = {}
    for f in json.loads(az("file", "list", "--path", f"{FOLDER}/{name}", "-o", "json")):
        if match := re.search(rf"{name}_(\d{{4}})-(\d\d)-(\d\d)\.json$", f["name"]):
            days[int("".join(match.groups()))] = f["name"]
    return days


def read(path, folder):
    target = pathlib.Path(folder) / pathlib.Path(path).name
    az("file", "download", "-p", path, "-d", str(target), "-o", "none")
    return json.loads(target.read_text(encoding="utf-8"))


def main(dry_run):
    days, variations = files_per_day("products"), files_per_day("variations")

    connection = connect()
    cursor = connection.cursor()
    cursor.execute("SELECT DISTINCT date_key FROM mart.fact_stock_daily")
    known = {row[0] for row in cursor.fetchall()}
    missing = sorted(set(days) - known)
    print(f"{len(days)} files, {len(known)} days in the table, {len(missing)} days to load")

    with tempfile.TemporaryDirectory() as folder:
        for date_key in missing:
            variants = read(variations[date_key], folder) if date_key in variations else []
            rows = rows_of(read(days[date_key], folder), variants, date_key)
            print(date_key, len(rows), "products and variants,", sum(r[4] or 0 for r in rows), "units")
            if not dry_run:
                cursor.executemany(
                    "INSERT INTO mart.fact_stock_daily "
                    "(date_key, product_key, variation_key, variant, stock_quantity, unit_cost, price) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    rows,
                )
                connection.commit()                          # one day at a time: a stop leaves only full days
    connection.close()


if __name__ == "__main__":
    main("--dry-run" in sys.argv)
