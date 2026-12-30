"""Read-only access to the mart. Every query is a fixed SELECT; nothing is ever written to the database.
On the Mac a copy of the tables is kept, so the app starts without waking the database (it has a monthly free amount)."""

import os
import sys
import time
from pathlib import Path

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


# The copy stays on this computer, outside the repository. None (in Azure) = always ask the database
HOME_COPY = Path.home() / "Library" / "Application Support" / "LUANDLA" / "mart.pkl"
COPY = Path(os.environ["MART_COPY"]) if os.getenv("MART_COPY") else None
if COPY is None and sys.platform == "darwin":
    COPY = HOME_COPY
CHECK_AGAIN = pd.Timedelta(hours=12)  # if the Sunday load is late or the database does not answer


def free_amount_used_up(error: Exception) -> bool:
    return "free amount" in str(error).lower()


def explain(error: Exception) -> str:
    """What the owner can do about it, in plain words."""
    if free_amount_used_up(error):
        return (
            "The database has used up its free amount for this month and is paused. "
            "It works again on the first day of next month. You do not need to sign in."
        )
    return (
        "The database does not answer. Check the internet connection, that you are signed in "
        "(`az login`) and that your IP address is in the SQL firewall."
    )


def connect(attempts: int = 5, wait_seconds: int = 20):
    """The serverless database pauses when idle; waking it up takes about a minute."""
    for attempt in range(1, attempts + 1):
        try:
            return mssql_python.connect(CONNECTION)
        except mssql_python.Error as error:
            if attempt == attempts or free_amount_used_up(error):  # waiting does not help there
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


def read_database() -> dict[str, pd.DataFrame]:
    """All mart tables the dashboard needs (a few thousand rows)."""
    connection = connect()
    try:
        cursor = connection.cursor()
        return {t: to_frame(cursor.execute(f"SELECT * FROM mart.{t}")) for t in TABLES}
    finally:
        connection.close()


# ---------- the copy on this computer ----------


def now() -> pd.Timestamp:
    return pd.Timestamp.now(tz="UTC").tz_localize(None)


def last_load_due() -> pd.Timestamp:
    """The database is loaded on Sundays at 03:00 UTC (D145); one hour later the load is finished."""
    ready = now() - pd.Timedelta(hours=1)
    sunday = (
        ready.normalize() - pd.Timedelta(days=(ready.dayofweek + 1) % 7) + pd.Timedelta(hours=3)
    )
    return sunday if sunday <= ready else sunday - pd.Timedelta(days=7)


def read_copy() -> dict | None:
    """{"tables", "checked"} or None if there is no usable copy."""
    if COPY is None or not COPY.exists():
        return None
    try:
        copy = pd.read_pickle(COPY)
        return copy if set(TABLES) <= set(copy["tables"]) else None
    except Exception:  # damaged, or written by another version: the database is asked again
        return None


def write_copy(tables: dict[str, pd.DataFrame]):
    if COPY is None:
        return
    COPY.parent.mkdir(parents=True, exist_ok=True)
    temporary = COPY.with_suffix(".tmp")
    pd.to_pickle({"tables": tables, "checked": now()}, temporary)
    temporary.chmod(0o600)
    os.replace(temporary, COPY)


def is_current(copy: dict) -> bool:
    loaded = copy["tables"]["fact_orders"]["loaded_at"].max()
    return loaded >= last_load_due() or now() - copy["checked"] < CHECK_AGAIN


@st.cache_data(ttl="1h", show_spinner="Loading the data. New data can take a minute …")
def tables_and_problem() -> tuple[dict[str, pd.DataFrame], str | None]:
    """The copy if it is up to date, otherwise the database. Without an answer the older copy is used."""
    copy = read_copy()
    if copy and is_current(copy):
        return copy["tables"], None
    try:
        tables = read_database()
    except mssql_python.Error as error:
        if copy is None:
            raise
        return copy["tables"], explain(error)
    write_copy(tables)
    return tables, None


def load_mart() -> dict[str, pd.DataFrame]:
    tables, st.session_state["data_problem"] = tables_and_problem()
    return tables


def load_new_data():
    """Asks the database now, for example after a load started by hand."""
    write_copy(read_database())
    tables_and_problem.clear()
