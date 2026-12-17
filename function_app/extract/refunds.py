# ============================================================
# REFUNDS INGESTION
# Extract all refunds (full and partial) from the WooCommerce REST API,
# and save them as JSON to the Data Lake (raw/woocommerce/refunds).
# Data Factory (pl_copy_woocommerce_to_raw) loads them into
#   raw.woocommerce_refunds       (one row per refund)
#   raw.woocommerce_refund_items  (from the line_items of each refund)
# Rules: a refund is deducted in the month of the refund (BR-ORD-05);
# a refund on a shipped order is a return (BR-ORD-09).
# ============================================================

import logging
from datetime import date

from extract.lake import save_json
from extract.woocommerce import as_text, get_all

# Only the needed fields (data minimization, like _fields for orders):
# no "reason" (free text, can contain personal details), no "refunded_by"
# (the user who made the refund), no PayPal refund data in meta_data
FIELDS = (
    "id,parent_id,date_created,amount,refunded_payment,"
    "meta_data,line_items,shipping_lines,fee_lines,cost_of_goods_sold"
)


def meta_value(meta_data, key):
    # Value of one meta_data entry (None if the key is missing)
    for entry in meta_data:
        if entry["key"] == key:
            return entry["value"]
    return None


def cogs_value(record):
    # Purchase price of a refund or refund line, as text (None if missing)
    cogs = record.get("cost_of_goods_sold") or {}
    return as_text(cogs.get("value"))


def line_sum(lines, field):
    # Sum of one amount over shipping or fee lines, as text (None if there are no lines)
    if not lines:
        return None
    return as_text(round(sum(float(line[field]) for line in lines), 2))


def to_record(refund):
    # One refund in the shape of the raw tables: plain fields instead of nested
    # meta_data, only the line fields the analysis needs.
    # Amounts stay as WooCommerce delivers them (text, line amounts negative).
    if refund["fee_lines"]:
        logging.warning(f"Refund {refund['id']} refunds a fee; fee refunds are not loaded yet")

    return {
        "id": refund["id"],
        "parent_id": refund["parent_id"],                     # order ID
        "date_created": refund["date_created"],               # refund date (shop time)
        "amount": refund["amount"],                           # refunded amount, gross
        "refunded_payment": refund["refunded_payment"],       # True = paid back through the payment provider
        "refund_type": meta_value(refund["meta_data"], "_refund_type"),   # full / partial
        "shipping_total": line_sum(refund["shipping_lines"], "total"),    # refunded shipping, net
        "shipping_tax": line_sum(refund["shipping_lines"], "total_tax"),
        "cogs_value": cogs_value(refund),
        "line_items": [
            {
                "id": line["id"],                             # refund line ID
                "order_item_id": as_text(meta_value(line["meta_data"], "_refunded_item_id")),  # line of the order
                "product_id": line["product_id"],
                "variation_id": line["variation_id"],
                "quantity": line["quantity"],                 # negative
                "total": line["total"],                       # net, negative
                "total_tax": line["total_tax"],
                "cogs_value": cogs_value(line),
            }
            for line in refund["line_items"]
        ],
    }


def extract():
    # All refunds as records (without saving them)
    refunds = get_all("refunds", FIELDS)
    records = [to_record(refund) for refund in refunds]
    lines = sum(len(record["line_items"]) for record in records)
    logging.info(f"Number of refunds extracted: {len(records)} ({lines} refunded lines)")
    return records


def main(load_date):
    # Extract all refunds and save them to the lake
    return save_json(extract(), "woocommerce/refunds", "refunds", load_date)


# Only when the script is started by hand (not by the Function App)
if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    logging.basicConfig(level=logging.INFO)     # show info messages locally
    main(date.today().isoformat())
