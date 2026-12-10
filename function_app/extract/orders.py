# ============================================================
# ORDERS INGESTION
# Extract orders from WooCommerce REST API,
# and save them as JSON to the Data Lake (raw/woocommerce/orders).
# Data Factory (pl_copy_woocommerce_to_raw) loads them into
#   raw.woocommerce_orders       (including the billing data, customers are derived from it in staging)
#   raw.woocommerce_order_items  (from the line_items of each order)
#   raw.woocommerce_order_meta   (from the meta_data of each order, only the keys in META_KEYS:
#                                 order attribution and the payment provider's fee)
# ============================================================

import logging
from datetime import date

from extract.lake import save_json
from extract.woocommerce import as_text, get_all

# Only the billing fields the analysis needs (data minimization):
# no street, phone, company or VAT ID; payment_method_title is left out
# because it can contain the PayPal e-mail address
FIELDS = (
    "id,status,currency,date_created,date_modified,date_paid,date_completed,"
    "customer_id,payment_method,discount_total,shipping_total,total_tax,total,"
    "billing.first_name,billing.last_name,billing.email,"
    "billing.postcode,billing.city,billing.country,"
    "line_items,meta_data"
)

# meta_data keys to keep (order attribution: where the buyer came from;
# payment fee: what the payment provider charged for the order, BR-CST-13).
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
    "_paypal_fee",                  # PayPal Payments + old PayPal plugin
    "_stripe_fee",                  # Stripe (Apple Pay, card)
    "_wcpay_transaction_fee",       # WooPayments (card, Klarna)
]
FEE_KEYS = ["_paypal_fee", "_stripe_fee", "_wcpay_transaction_fee"]


def keep_attribution(meta_data):
    # Keep only the meta_data entries in META_KEYS (same structure as delivered:
    # a list of {"key": ..., "value": ...})
    kept = []

    for entry in meta_data:
        if entry["key"] in META_KEYS:

            # Landing page without the query string: it contains click IDs
            # (gclid, gbraid, srsltid) that are not needed for the analysis
            if entry["key"] == "_wc_order_attribution_session_entry":
                entry["value"] = entry["value"].split("?")[0]

            # Fees as text: ADF guesses the column type from the first values
            if entry["key"] in FEE_KEYS:
                entry["value"] = as_text(entry["value"])

            # Only the key and value (WooCommerce also sends an internal meta ID)
            kept.append({"key": entry["key"], "value": entry["value"]})

    return kept


def main(load_date):
    # Extract all orders, filter their meta_data and save them to the lake

    orders = get_all("orders", FIELDS)
    logging.info(f"Number of orders extracted: {len(orders)}")

    meta_rows = 0
    for order in orders:
        order["meta_data"] = keep_attribution(order["meta_data"])
        meta_rows += len(order["meta_data"])
        for item in order["line_items"]:
            item["cogs_value"] = as_text(item.get("cogs_value"))   # purchase price at order time, as text

    logging.info(f"Number of meta_data entries kept: {meta_rows}")

    return save_json(orders, "woocommerce/orders", "orders", load_date)


# Only when the script is started by hand (not by the Function App)
if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    logging.basicConfig(level=logging.INFO)     # show info messages locally
    main(date.today().isoformat())
