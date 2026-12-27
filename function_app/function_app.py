# ============================================================
# AZURE FUNCTION APP: DAILY EXTRACTION
# Runs every day: extracts WooCommerce (incl. refunds), GA4, Search Console
# and MailPoet data and saves it to the Data Lake (raw container).
# Once a week (Sunday) it then starts the Data Factory pipeline
# pl_daily_load, which loads the files into the raw tables (D145).
# ============================================================

import logging
from datetime import date

import azure.functions as func

import data_factory
from extract import (
    categories,
    ga4,
    gsc,
    mailpoet,
    orders,
    products,
    refunds,
    stock_history,
    variations,
)

# The Azure libraries log every HTTP request (headers etc.) at INFO level.
# Show only their warnings and errors, so the run log stays readable
# and Application Insights does not store hundreds of lines per run.
logging.getLogger("azure").setLevel(logging.WARNING)

app = func.FunctionApp()


# Every day at 03:00 UTC (04:00 in German winter time, 05:00 in summer time)
@app.timer_trigger(schedule="0 0 3 * * *", arg_name="timer", run_on_startup=False)
def daily_extract(timer: func.TimerRequest) -> None:

    if timer.past_due:
        logging.warning("The timer is past due (the run starts later than planned)")

    # One load_date for all files of this load
    load_date = date.today().isoformat()
    logging.info(f"Daily extraction started, load_date = {load_date}")

    # Run the extract scripts one after another.
    # If one fails, the error stops the function: the run is marked as failed
    # in Application Insights and Data Factory is not started.
    categories.main(load_date)
    products.main(load_date)
    variations.main(load_date)
    orders.main(load_date)
    refunds.main(load_date)
    ga4.main(load_date)
    gsc.main(load_date)

    # Two steps may fail without stopping the run; the last good file is loaded again.

    # Stock and prices of the days since the last weekly load (D146)
    try:
        stock_history.main(load_date)
    except Exception:
        logging.exception("Stock history failed, the last good file is used")

    # Newsletter totals: this step reads MailPoet's internal tables, which an update can change (D134).
    try:
        mailpoet.main()
    except Exception:
        logging.exception("MailPoet extract failed, the last good file is used")

    logging.info("Daily extraction finished")

    # All files are in the lake: load them with Data Factory once a week (same load_date)
    data_factory.start_weekly_load(load_date)
