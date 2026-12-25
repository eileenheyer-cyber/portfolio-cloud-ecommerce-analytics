# ============================================================
# GOOGLE ANALYTICS 4 INGESTION
# Extract daily reports from the GA4 Data API,
# and save them as JSON to the Data Lake (raw/ga4/<report>, one file per report).
# Data Factory (pl_copy_ga4_to_raw) loads them into
#   raw.ga4_daily_traffic   raw.ga4_daily_events   raw.ga4_landing_pages
#   raw.ga4_page_events     raw.ga4_audience        raw.ga4_google_ads_daily
#   raw.ga4_funnel_sessions
# ============================================================

import logging
from datetime import date

from google.analytics.data_v1beta import BetaAnalyticsDataClient
from google.analytics.data_v1beta.types import (
    DateRange,
    Dimension,
    Filter,
    FilterExpression,
    Metric,
    RunReportRequest,
)

from extract.google_auth import get_credentials
from extract.lake import save_json

# GA4 property of the online shop
PROPERTY_ID = "518947113"

# Period to load: from the start of the GA4 data until yesterday (only complete days)
START_DATE = "2025-11-01"
END_DATE = "yesterday"

# Metrics with decimals (all other metrics are whole numbers)
DECIMAL_METRICS = {"advertiserAdCost"}

# Funnel steps measured in GA4 (D111): sessions with each event.
# The purchase step comes from WooCommerce orders, not from GA4.
FUNNEL_EVENTS = ["session_start", "add_to_cart", "begin_checkout"]


def run_report(client, dimensions, metrics, dimension_filter=None):
    # Run one GA4 report and return all rows as a list of dictionaries.
    # dimension_filter (optional): keep only rows matching this GA4 filter.
    # GA4 returns at most 100,000 rows per request, so read page by page.
    rows = []
    offset = 0

    while True:
        response = client.run_report(RunReportRequest(
            property=f"properties/{PROPERTY_ID}",
            date_ranges=[DateRange(start_date=START_DATE, end_date=END_DATE)],
            dimensions=[Dimension(name=name) for name in dimensions],
            metrics=[Metric(name=name) for name in metrics],
            dimension_filter=dimension_filter,
            limit=100000,
            offset=offset
        ))

        for row in response.rows:
            record = {}
            for name, value in zip(dimensions, row.dimension_values, strict=True):
                record[name] = value.value
            for name, value in zip(metrics, row.metric_values, strict=True):
                if name in DECIMAL_METRICS:
                    record[name] = float(value.value)
                else:
                    record[name] = int(value.value)
            rows.append(record)

        offset += len(response.rows)

        if offset >= response.row_count or not response.rows:
            break

    return rows


def main(load_date):
    # Extract the seven GA4 reports and save each one to the lake.
    # (keep the values as delivered: dates stay text like "20260315" and are
    # converted in staging; only long texts are cut to the column length,
    # because Data Factory does not cut them)

    credentials = get_credentials(["https://www.googleapis.com/auth/analytics.readonly"])
    client = BetaAnalyticsDataClient(credentials=credentials)

    # Daily traffic per channel, source, medium and campaign
    traffic_records = [
        {
            "report_date": row["date"],
            "session_default_channel_group": row["sessionDefaultChannelGroup"],
            "session_source": row["sessionSource"][:100],
            "session_medium": row["sessionMedium"][:100],
            "session_campaign_name": row["sessionCampaignName"][:100],
            "sessions": row["sessions"],
            "total_users": row["totalUsers"],
            "new_users": row["newUsers"],
            "engaged_sessions": row["engagedSessions"],
            "screen_page_views": row["screenPageViews"]
        }
        for row in run_report(
            client,
            ["date", "sessionDefaultChannelGroup", "sessionSource",
             "sessionMedium", "sessionCampaignName"],
            ["sessions", "totalUsers", "newUsers", "engagedSessions", "screenPageViews"]
        )
    ]

    # Daily count of every event (page_view, add_to_cart, purchase, ...)
    event_records = [
        {
            "report_date": row["date"],
            "event_name": row["eventName"],
            "event_count": row["eventCount"]
        }
        for row in run_report(client, ["date", "eventName"], ["eventCount"])
    ]

    # Daily sessions per landing page
    landing_page_records = [
        {
            "report_date": row["date"],
            "landing_page": row["landingPage"][:400],
            "sessions": row["sessions"],
            "engaged_sessions": row["engagedSessions"]
        }
        for row in run_report(client, ["date", "landingPage"], ["sessions", "engagedSessions"])
    ]

    # Daily count of every event per page (e.g. page views and add-to-cart per product page)
    page_event_records = [
        {
            "report_date": row["date"],
            "page_path": row["pagePath"][:300],
            "event_name": row["eventName"],
            "event_count": row["eventCount"]
        }
        for row in run_report(client, ["date", "pagePath", "eventName"], ["eventCount"])
    ]

    # Daily sessions per device category and country
    audience_records = [
        {
            "report_date": row["date"],
            "device_category": row["deviceCategory"],
            "country": row["country"],
            "sessions": row["sessions"],
            "total_users": row["totalUsers"],
            "engaged_sessions": row["engagedSessions"]
        }
        for row in run_report(
            client,
            ["date", "deviceCategory", "country"],
            ["sessions", "totalUsers", "engagedSessions"]
        )
    ]

    # Daily Google Ads cost, clicks and impressions per campaign
    # (from the GA4 ↔ Google Ads link; Performance Max has no ad groups
    # or keywords, so campaign is the finest level)
    google_ads_records = [
        {
            "report_date": row["date"],
            "campaign_id": row["sessionGoogleAdsCampaignId"],
            "campaign_name": row["sessionGoogleAdsCampaignName"][:100],
            "ad_cost": row["advertiserAdCost"],
            "ad_clicks": row["advertiserAdClicks"],
            "ad_impressions": row["advertiserAdImpressions"]
        }
        for row in run_report(
            client,
            ["date", "sessionGoogleAdsCampaignId", "sessionGoogleAdsCampaignName"],
            ["advertiserAdCost", "advertiserAdClicks", "advertiserAdImpressions"]
        )
    ]

    # Funnel: sessions per day, channel and funnel event (D111).
    # "sessions" counts each session once per event, however often the event
    # fired in it (event counts are kept for comparison).
    funnel_records = [
        {
            "report_date": row["date"],
            "session_default_channel_group": row["sessionDefaultChannelGroup"],
            "event_name": row["eventName"],
            "sessions": row["sessions"],
            "event_count": row["eventCount"]
        }
        for row in run_report(
            client,
            ["date", "sessionDefaultChannelGroup", "eventName"],
            ["sessions", "eventCount"],
            FilterExpression(filter=Filter(
                field_name="eventName",
                in_list_filter=Filter.InListFilter(values=FUNNEL_EVENTS)
            ))
        )
    ]

    # Report name = folder in the lake and table name raw.ga4_<report>
    reports = {
        "daily_traffic": traffic_records,
        "daily_events": event_records,
        "landing_pages": landing_page_records,
        "page_events": page_event_records,
        "audience": audience_records,
        "google_ads_daily": google_ads_records,
        "funnel_sessions": funnel_records
    }

    saved = []
    for report, records in reports.items():
        logging.info(f"{report}: {len(records)} rows extracted")
        saved.append(save_json(records, f"ga4/{report}", report, load_date))

    return saved


# Only when the script is started by hand (not by the Function App)
if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    logging.basicConfig(level=logging.INFO)     # show info messages locally
    main(date.today().isoformat())
