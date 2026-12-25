# ============================================================
# MAILPOET NEWSLETTER TOTALS
# Reads sent, tracked, opened and clicked per newsletter from our own read-only
# WordPress endpoint (wordpress/email_stats_endpoint.php, D134) and saves
# them as one CSV to the Data Lake (raw/email/email_campaigns.csv).
# Data Factory (pl_copy_email_to_raw) loads it into raw.email_campaigns.
# Totals only, no subscriber data (BR-PRV-01).
#
# The file is only replaced if every number is plausible. On any error
# the last good file stays in the lake.
# (Not named email.py: that would hide Python's own email module.)
# ============================================================

import csv
import io
import logging
import os
from datetime import date

import requests

from extract.lake import save_text
from extract.woocommerce import SHOP_URL, TIMEOUT

ENDPOINT = f"{SHOP_URL}/wp-json/wc-luandla/v1/email-stats"

# Always the same file: the endpoint returns all newsletters every time
LAKE_PATH = "email/email_campaigns.csv"

COLUMNS = ["campaign", "send_date", "sent", "tracked", "opened", "clicked"]


def get_stats():
    # All sent newsletters as delivered by the endpoint (same API key as WooCommerce)
    response = requests.get(
        ENDPOINT,
        auth=(os.environ["WC_CONSUMER_KEY"], os.environ["WC_CONSUMER_SECRET"]),
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    return response.json()


def to_rows(stats):
    # Check the newsletters and return one row per campaign slug (= key of the raw table)
    if not isinstance(stats, list) or not stats:
        raise ValueError("the MailPoet endpoint returned no newsletters")

    campaigns = {}
    for item in stats:
        campaign = (item["campaign"] or "").strip().lower()
        if not campaign:
            # Older newsletters: load the totals under their MailPoet ID.
            # Visits and orders cannot be matched without a slug.
            campaign = f"mailpoet-{item['id']}"
            logging.info(f"Newsletter {item['id']} has no utm_campaign, loaded as '{campaign}'")

        send_date = date.fromisoformat(item["send_date"])
        sent, tracked, opened, clicked = (
            int(item[name]) for name in ("sent", "tracked", "opened", "clicked")
        )
        if sent == 0:
            logging.warning(f"Newsletter {item['id']} ({campaign}) was sent to nobody, left out")
            continue
        if min(tracked, opened, clicked) < 0 or max(tracked, opened, clicked) > sent:
            raise ValueError(
                f"newsletter {item['id']}: sent {sent}, tracked {tracked}, "
                f"opened {opened}, clicked {clicked}"
            )

        if campaign in campaigns:
            # Same slug sent twice: GA4 and orders cannot tell them apart, so add them up
            logging.warning(f"Campaign '{campaign}' was sent more than once, totals added up")
            row = campaigns[campaign]
            row["send_date"] = min(row["send_date"], send_date)
            row["sent"] += sent
            row["tracked"] += tracked
            row["opened"] += opened
            row["clicked"] += clicked
        else:
            campaigns[campaign] = {
                "campaign": campaign,
                "send_date": send_date,
                "sent": sent,
                "tracked": tracked,
                "opened": opened,
                "clicked": clicked,
            }

    if not campaigns:
        raise ValueError("no newsletter with recipients")
    return list(campaigns.values())


def to_csv(rows):
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def main():
    # Fetch, check, save. No load_date: always the same file with all newsletters.
    rows = to_rows(get_stats())
    logging.info(f"Number of newsletters extracted: {len(rows)}")
    return save_text(to_csv(rows), LAKE_PATH)


# Only when the script is started by hand (not by the Function App)
if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    logging.basicConfig(level=logging.INFO)     # show info messages locally
    main()
