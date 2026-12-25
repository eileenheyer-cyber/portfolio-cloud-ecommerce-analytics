"""Fill missing days of mart.fact_stock_daily from the daily product files in the Data Lake (D141).

Needed once for the days before the table existed, or after days were lost. Days that are already in the
table are not touched. A day without a product file stays empty. Simple products only: the older files have no
stock per variant (D142).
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
FOLDER = "woocommerce/products"                              # in container raw


def az(*args):
    command = ["az", "storage", "fs", *args, "--account-name", STORAGE_ACCOUNT, "-f", "raw", "--auth-mode", "login"]
    return subprocess.run(command, check=True, capture_output=True, text=True).stdout


def rows_of(products, date_key):
    # Same rules as staging.woocommerce_products and mart.usp_load_mart: simple products in the shop, cost 0 = not filled in
    rows = []
    for p in products:
        if p["type"] != "simple" or p["status"] != "publish":
            continue
        cost = float((p.get("cost_of_goods_sold") or {}).get("total_value") or 0) or None
        price = float(p["price"]) if p.get("price") else None
        rows.append((date_key, p["id"], p.get("stock_quantity"), cost, price))
    return rows


def main(dry_run):
    files = json.loads(az("file", "list", "--path", FOLDER, "-o", "json"))
    days = {}
    for f in files:
        if match := re.search(r"products_(\d{4})-(\d\d)-(\d\d)\.json$", f["name"]):
            days[int("".join(match.groups()))] = f["name"]

    connection = connect()
    cursor = connection.cursor()
    cursor.execute("SELECT DISTINCT date_key FROM mart.fact_stock_daily")
    known = {row[0] for row in cursor.fetchall()}
    missing = sorted(set(days) - known)
    print(f"{len(days)} files, {len(known)} days in the table, {len(missing)} days to load")

    with tempfile.TemporaryDirectory() as folder:
        for date_key in missing:
            target = f"{folder}/{date_key}.json"
            az("file", "download", "-p", days[date_key], "-d", target, "-o", "none")
            rows = rows_of(json.loads(pathlib.Path(target).read_text(encoding="utf-8")), date_key)
            print(date_key, len(rows), "products,", sum(r[2] or 0 for r in rows), "units")
            if not dry_run:
                cursor.executemany(
                    "INSERT INTO mart.fact_stock_daily (date_key, product_key, stock_quantity, unit_cost, price) "
                    "VALUES (?, ?, ?, ?, ?)",
                    rows,
                )
                connection.commit()                          # one day at a time: a stop leaves only full days
    connection.close()


if __name__ == "__main__":
    main("--dry-run" in sys.argv)
