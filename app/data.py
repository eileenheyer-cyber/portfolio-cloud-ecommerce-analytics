"""Read-only access to the mart. Every query is a fixed SELECT; nothing is ever written."""

import os
import time

import mssql_python
import pandas as pd
import streamlit as st

SERVER = os.getenv("SQL_SERVER", "sql-luandla-analytics.database.windows.net")
DATABASE = os.getenv("SQL_DATABASE", "ecommerce-analytics-db")

# Entra ID login, no password: on the Mac the `az login` account, in Azure the managed identity
CONNECTION = (
    f"Server=tcp:{SERVER},1433;Database={DATABASE};"
    "Authentication=ActiveDirectoryDefault;Encrypt=yes;TrustServerCertificate=no;"
)

TABLES = [
    "dim_campaign",
    "dim_channel",
    "dim_customer",
    "dim_funnel_step",
    "dim_product",
    "fact_ad_spend_daily",
    "fact_email_campaigns",
    "fact_funnel_daily",
    "fact_landing_page_daily",
    "fact_order_items",
    "fact_orders",
    "fact_refunds",
    "fact_search_daily",
    "fact_shipping_monthly",
    "fact_stock_daily",
    "fact_web_daily",
]
DATE_KEYS = [
    "date_key",
    "order_date_key",
    "refund_date_key",
    "month_key",
    "send_date_key",
]


def connect(attempts: int = 5, wait_seconds: int = 20):
    """The serverless database pauses when idle; waking it up takes about a minute."""
    for attempt in range(1, attempts + 1):
        try:
            return mssql_python.connect(CONNECTION)
        except mssql_python.Error:
            if attempt == attempts:
                raise
            time.sleep(wait_seconds)


def to_frame(cursor) -> pd.DataFrame:
    columns = [c[0] for c in cursor.description]
    df = pd.DataFrame([tuple(row) for row in cursor.fetchall()], columns=columns)
    for col in df.columns:
        # DECIMAL arrives as Python Decimal: use float for sums and charts
        if df[col].map(lambda v: type(v).__name__ == "Decimal").any():
            df[col] = df[col].astype(float)
    for col in DATE_KEYS:
        if col in df:
            df[col.removesuffix("_key")] = pd.to_datetime(
                df[col].astype("Int64").astype("string"), format="%Y%m%d"
            )
    return df


@st.cache_data(ttl="1h", show_spinner="Loading the data. The first start can take a minute …")
def load_mart() -> dict[str, pd.DataFrame]:
    """All mart tables the dashboard needs (a few thousand rows), kept for one hour."""
    connection = connect()
    try:
        cursor = connection.cursor()
        return {t: to_frame(cursor.execute(f"SELECT * FROM mart.{t}")) for t in TABLES}
    finally:
        connection.close()
