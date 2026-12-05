# ============================================================
# AZURE FUNCTION APP: DAILY EXTRACTION
# Runs every day: extracts WooCommerce, GA4 and Search Console
# data and saves it as JSON to the Data Lake (raw container).
# Afterwards Data Factory loads the files into the raw tables
# (start of the pipeline follows in a later step).
# ============================================================

import logging
from datetime import date

import azure.functions as func

from extract import categories, ga4, gsc, orders, products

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
    orders.main(load_date)
    ga4.main(load_date)
    gsc.main(load_date)

    logging.info("Daily extraction finished")
