# ============================================================
# GOOGLE SEARCH CONSOLE INGESTION
# Extract two reports from the Search Console API and save them
# as JSON to the Data Lake:
#   raw/gsc/search_performance: per query, page, country and device
#   raw/gsc/daily_totals:       site totals per day (rare queries included)
# Data Factory (pl_copy_gsc_to_raw) loads them into raw.gsc_search_performance
# and raw.gsc_daily_totals.
# ============================================================

import logging
from datetime import date, timedelta
from urllib.parse import quote

from google.auth.transport.requests import AuthorizedSession

from extract.google_auth import get_credentials
from extract.lake import save_json

# URL-prefix property of the online shop
SITE_URL = "https://luandla.de/"

API_URL = (
    "https://searchconsole.googleapis.com/webmasters/v3/sites/"
    f"{quote(SITE_URL, safe='')}/searchAnalytics/query"
)

# Search types to load (Discover and Google News do not support the query dimension)
SEARCH_TYPES = ["web", "image", "video", "news"]

# Search Console keeps 16 months of data
DAYS_BACK = 486

# Seconds to wait for an answer before giving up
TIMEOUT = 120


def get_rows(session, search_type, start_date, end_date, dimensions):
    # Read all rows of one search type, grouped by the given dimensions.
    # The API returns at most 25,000 rows per request, so read page by page.
    rows = []
    start_row = 0

    while True:
        response = session.post(API_URL, json={
            "startDate": start_date.isoformat(),
            "endDate": end_date.isoformat(),
            "dimensions": dimensions,
            "type": search_type,
            "rowLimit": 25000,
            "startRow": start_row
        }, timeout=TIMEOUT)
        response.raise_for_status()

        page_rows = response.json().get("rows", [])
        rows.extend(page_rows)

        if len(page_rows) < 25000:
            break

        start_row += 25000

    return rows


def main(load_date):
    # Extract the search performance of all search types and save it to the lake.
    # (keep the values as delivered: dates stay text like "2026-03-15" and are
    # converted in staging; only long texts are cut to the column length,
    # because Data Factory does not cut them)

    credentials = get_credentials(["https://www.googleapis.com/auth/webmasters.readonly"])
    session = AuthorizedSession(credentials)

    # Period: calculated when the script runs, not when the file is loaded
    end_date = date.today()
    start_date = end_date - timedelta(days=DAYS_BACK)

    search_records = []
    total_records = []

    for search_type in SEARCH_TYPES:
        rows = get_rows(session, search_type, start_date, end_date,
                        ["date", "query", "page", "country", "device"])
        logging.info(f"Search type {search_type}: {len(rows)} rows extracted")

        for row in rows:
            report_date, query, page, country, device = row["keys"]

            search_records.append({
                "report_date": report_date,
                # Cut very long values to the column length
                "query": query[:300],
                "page": page[:500],
                "country": country,
                "device": device,
                "search_type": search_type,
                "clicks": int(row["clicks"]),
                "impressions": int(row["impressions"]),
                # The API sends whole numbers (e.g. 1) and decimals (e.g. 0.25) mixed,
                # so always convert to float; the database driver needs one type per column
                "ctr": float(row["ctr"]),
                "position": float(row["position"])
            })

        # Site totals per day: Google leaves out rare queries in the rows above,
        # so their sum is far below the real clicks and impressions
        for row in get_rows(session, search_type, start_date, end_date, ["date"]):
            total_records.append({
                "report_date": row["keys"][0],
                "search_type": search_type,
                "clicks": int(row["clicks"]),
                "impressions": int(row["impressions"]),
                "ctr": float(row["ctr"]),
                "position": float(row["position"])
            })

    logging.info(f"Number of rows: {len(search_records)}, daily totals: {len(total_records)}")

    save_json(search_records, "gsc/search_performance", "search_performance", load_date)
    save_json(total_records, "gsc/daily_totals", "daily_totals", load_date)


# Only when the script is started by hand (not by the Function App)
if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    logging.basicConfig(level=logging.INFO)     # show info messages locally
    main(date.today().isoformat())
