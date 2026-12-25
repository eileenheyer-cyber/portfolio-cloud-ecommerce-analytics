"""KPI definitions: the only place for the formulas of the dashboards and the agents.

All amounts are net of VAT. Rule numbers (BR-…, D…) refer to the project docs.
"""

from collections.abc import Callable
from dataclasses import dataclass

import pandas as pd

INACTIVE_DAYS = 180
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
ROAS_STATUS = ["completed", "processing", "on-hold"]  # BR-MKT-08

Selector = Callable[[pd.Series], pd.Series]


def between(start, end) -> Selector:
    return lambda dates: dates.between(pd.Timestamp(start), pd.Timestamp(end))


def ratio(a, b) -> float:
    return a / b if b else float("nan")


@dataclass
class Period:
    """The selection in the filter bar. None = all."""

    as_of: pd.Timestamp
    year: int | None = None
    quarter: int | None = None
    month: int | None = None

    def __call__(self, dates: pd.Series) -> pd.Series:
        keep = dates.notna()
        if self.year:
            keep &= dates.dt.year == self.year
        if self.quarter:
            keep &= dates.dt.quarter == self.quarter
        if self.month:
            keep &= dates.dt.month == self.month
        return keep

    @property
    def label(self) -> str:
        parts = []
        if self.month:
            parts.append(MONTHS[self.month - 1])
        elif self.quarter:
            parts.append(f"Q{self.quarter}")
        if self.year:
            parts.append(str(self.year))
        return " ".join(parts) or "all years"

    @property
    def last_month(self) -> pd.Timestamp:
        """First day of the latest month inside the selection that has already started."""
        days = pd.Series(pd.date_range("2025-11-01", self.as_of, freq="D"))
        days = days[self(days)]
        last = days.max() if len(days) else self.as_of
        return last.replace(day=1)

    def month_vs_previous(self) -> tuple[Selector, Selector, str, str]:
        """Latest month and the previous month, cut to the same days while the month is running."""
        start = self.last_month
        month_end = start + pd.offsets.MonthEnd(0)
        previous = start - pd.offsets.MonthBegin(1)
        name, previous_name = MONTHS[start.month - 1], MONTHS[previous.month - 1]
        if self.as_of >= month_end:
            return (
                between(start, month_end),
                between(previous, start - pd.Timedelta(days=1)),
                name,
                previous_name,
            )
        previous_end = min(
            previous + pd.Timedelta(days=self.as_of.day - 1), start - pd.Timedelta(days=1)
        )
        return (
            between(start, self.as_of),
            between(previous, previous_end),
            name,
            f"1-{previous_end.day} {previous_name}",
        )


class Shop:
    """The mart tables, prepared once: revenue rows only, with product and channel names."""

    def __init__(self, mart: dict[str, pd.DataFrame]):
        self.mart = mart
        channels = mart["dim_channel"][["channel_key", "channel", "is_paid"]]
        products = mart["dim_product"][["product_key", "product_name", "brand", "main_category"]]
        self.products = mart["dim_product"]
        self.as_of = mart["fact_orders"]["loaded_at"].max().normalize()

        orders = mart["fact_orders"].merge(channels, on="channel_key", how="left")
        self.orders = orders[orders["is_sale"]]  # BR-ORD-02

        items = mart["fact_order_items"]
        self.items = (
            items[items["is_sale"]]
            .merge(products, on="product_key", how="left")
            .merge(channels, on="channel_key", how="left")
        )
        # Sales returns, by refund date; shipping refunds are not revenue (BR-ORD-05)
        refunds = mart["fact_refunds"]
        self.refunds = (
            refunds[refunds["is_revenue_deduction"] & (refunds["line_type"] != "shipping")]
            .merge(products, on="product_key", how="left")
            .merge(channels, on="channel_key", how="left")
        )
        self.web = mart["fact_web_daily"].merge(channels, on="channel_key", how="left")
        search = mart["fact_search_daily"]
        self.search = search[search["search_type"] == "web"]
        self.ads = mart["fact_ad_spend_daily"]
        self.shipping = mart["fact_shipping_monthly"]
        self.landing = mart["fact_landing_page_daily"].query("is_shop_page")
        self.funnel = mart["fact_funnel_daily"].merge(channels, on="channel_key", how="left")
        self.emails = mart["fact_email_campaigns"]

    # ---------- sales ----------

    def sales_rows(self, select: Selector, channel=None, category=None):
        items = self.items[select(self.items["order_date"])]
        refunds = self.refunds[select(self.refunds["refund_date"])]
        if channel:
            items = items[items["channel"] == channel]
            refunds = refunds[refunds["channel"] == channel]
        if category:
            items = items[items["main_category"] == category]
            refunds = refunds[refunds["main_category"] == category]
        return items, refunds

    def totals(self, select: Selector, channel=None, category=None) -> dict:
        items, refunds = self.sales_rows(select, channel, category)
        gross, returns = items["net_revenue"].sum(), refunds["net_refund"].sum()
        net = gross - returns
        # Lines without a purchase cost stay out of the margin (BR-CST-02, BR-CST-06)
        margin = items["gross_margin"].sum() - (returns - refunds["cogs_net"].sum())
        with_cost = items.loc[items["cogs_net"].notna(), "net_revenue"].sum() - returns
        orders, units = items["order_id"].nunique(), items["quantity"].sum()
        returned = refunds.loc[refunds["is_return"], "quantity"].sum()
        shipped = items.loc[items["is_shipped"], "quantity"].sum()
        return {
            "gross_sales": gross,
            "returns": returns,
            "net_sales": net,
            "gross_margin": margin,
            "margin_pct": ratio(margin, with_cost),
            "net_cogs": with_cost - margin,
            "orders": orders,
            "units": units,
            "aov": ratio(gross, orders),
            "price_per_unit": ratio(gross, units),
            "customers": items["customer_key"].nunique(),
            "products": items["product_key"].nunique(),
            "returned_units": returned,
            "return_rate": ratio(returned, shipped),  # K48
        }

    def sales_by(self, columns, select: Selector, channel=None, category=None) -> pd.DataFrame:
        """Net sales, units, orders and gross margin per product, brand, category or channel."""
        items, refunds = self.sales_rows(select, channel, category)
        sold = items.groupby(columns).agg(
            gross=("net_revenue", "sum"),
            units=("quantity", "sum"),
            orders=("order_id", "nunique"),
            margin=("gross_margin", "sum"),
        )
        back = refunds.groupby(columns).agg(
            refunds=("net_refund", "sum"), cogs_back=("cogs_net", "sum")
        )
        df = sold.join(back, how="outer").fillna(0.0)
        df["net_sales"] = df["gross"] - df["refunds"]
        df["margin"] -= df["refunds"] - df["cogs_back"]
        df["margin_pct"] = (df["margin"] / df["net_sales"]).where(df["net_sales"].abs() > 0.005)
        return df.sort_values("net_sales", ascending=False).reset_index()

    def unsold(self, select: Selector, category=None) -> pd.DataFrame:
        """Products in the shop now without a sale in the period, with days in the shop."""
        sold = self.items.loc[select(self.items["order_date"]), "product_key"]
        df = self.products[self.products["is_in_shop"] & ~self.products["product_key"].isin(sold)]
        if category:
            df = df[df["main_category"] == category]
        days = (self.as_of - pd.to_datetime(df["created_date"])).dt.days
        return df.assign(days=days).sort_values(["days", "product_name"], ascending=[False, True])

    # ---------- costs, whole shop ----------

    def contribution(self, select: Selector) -> dict:
        """From net sales to contribution margin. Shipping exists per month only (BR-CST-08)."""
        t = self.totals(select)
        # Failed, pending and cancelled orders carry a fee in the data, but it is never charged (D139).
        # Refunded orders keep theirs (BR-CST-13)
        fees = self.orders.loc[select(self.orders["order_date"]), "payment_fee"].sum()
        months = self.shipping[select(self.shipping["month"])]
        shipping = months["shop_paid_shipping_net"].sum()
        ads = self.ads.loc[select(self.ads["date"]), "ad_cost"].sum()
        return {
            "net_sales": t["net_sales"],
            "net_cogs": t["net_sales"] - t["gross_margin"],
            "gross_margin": t["gross_margin"],
            "fees": fees,
            "shipping": shipping,
            "ads": ads,
            "contribution": t["gross_margin"] - fees - shipping - ads,
            "no_invoice": list(months.loc[months["shop_paid_shipping_net"].isna(), "month"]),
        }

    def last_months(self, last_month: pd.Timestamp, n: int = 12) -> pd.DatetimeIndex:
        return pd.date_range(end=last_month, periods=n, freq="MS")

    def monthly_contribution(self, last_month: pd.Timestamp) -> pd.DataFrame:
        rows = []
        for month in self.last_months(last_month):
            c = self.contribution(between(month, month + pd.offsets.MonthEnd(0)))
            rows.append({"month": month, **c})
        return pd.DataFrame(rows)

    # ---------- customers, whole shop ----------

    def repeat_rate(self) -> tuple[int, int]:
        orders = self.orders.groupby("customer_key")["order_id"].nunique()
        return int((orders > 1).sum()), len(orders)

    def customer_status(self, day: pd.Timestamp) -> dict:
        """All customers so far, on one day of a month: each customer is in exactly one group."""
        o = self.orders[self.orders["order_date"] <= day]
        dates = o.groupby("customer_key")["order_date"].agg(["min", "max"])
        month_start = day.replace(day=1)
        new = dates["min"] >= month_start
        returning = ~new & (dates["max"] >= month_start)
        inactive = (day - dates["max"]).dt.days > INACTIVE_DAYS
        return {
            "New": int(new.sum()),
            "Returning": int(returning.sum()),
            "Other active": int((~new & ~returning & ~inactive).sum()),
            "Inactive": int(inactive.sum()),
            "Total": len(dates),
        }

    def customers_by_month(self, last_month: pd.Timestamp) -> pd.DataFrame:
        rows = []
        for month in self.last_months(last_month):
            day = min(month + pd.offsets.MonthEnd(0), self.as_of)
            rows.append({"month": month, **self.customer_status(day)})
        return pd.DataFrame(rows)

    def first_orders(self, select: Selector, channel=None) -> pd.DataFrame:
        o = self.orders[
            (self.orders["customer_order_number"] == 1) & select(self.orders["order_date"])
        ]
        return o[o["channel"] == channel] if channel else o

    def cohorts(self) -> pd.DataFrame:
        o = self.orders
        c = o.groupby("customer_key").agg(
            first=("order_date", "min"),
            orders=("order_id", "nunique"),
            gross=("net_revenue", "sum"),
        )
        c["net"] = c["gross"].sub(
            self.refunds.groupby("customer_key")["net_refund"].sum(), fill_value=0
        )
        c["cohort"] = c["first"].dt.strftime("%Y-%m")
        c["again"] = c["orders"] > 1
        df = c.groupby("cohort").agg(
            customers=("orders", "size"), again=("again", "sum"), net_sales=("net", "sum")
        )
        df["share"] = df["again"] / df["customers"]
        return df.sort_index(ascending=False).reset_index()

    # ---------- marketing ----------

    def traffic(self, select: Selector, channel=None) -> dict:
        w = self.web[select(self.web["date"])]
        o = self.orders[select(self.orders["order_date"])]
        if channel:
            w, o = w[w["channel"] == channel], o[o["channel"] == channel]
        return {
            "sessions": int(w["sessions"].sum()),
            "engaged": int(w["engaged_sessions"].sum()),
            "new_users": int(w["new_users"].sum()),
            "orders": len(o),
            "conversion": ratio(len(o), w["sessions"].sum()),
        }

    def ad_result(self, select: Selector) -> dict:
        """ROAS: paid orders that were not refunded in full (BR-MKT-08) against ad cost."""
        a = self.ads[select(self.ads["date"])]
        o = self.orders[
            self.orders["is_paid"]
            & self.orders["status"].isin(ROAS_STATUS)
            & select(self.orders["order_date"])
        ]
        sales, cost = o["net_revenue"].sum(), a["ad_cost"].sum()
        margin = self.items.loc[self.items["order_id"].isin(o["order_id"]), "gross_margin"].sum()
        return {
            "cost": cost,
            "clicks": int(a["ad_clicks"].sum()),
            "impressions": int(a["ad_impressions"].sum()),
            "orders": len(o),
            "sales": sales,
            "margin": margin,
            "roas": ratio(sales, cost),
            "cost_per_order": ratio(cost, len(o)),
        }

    def google(self, select: Selector) -> dict:
        s = self.search[select(self.search["date"])]
        impressions = s["impressions"].sum()
        return {
            "impressions": int(impressions),
            "clicks": int(s["clicks"].sum()),
            "ctr": ratio(s["clicks"].sum(), impressions),
            "position": ratio(s["weighted_position"].sum(), impressions),  # D60
        }

    def funnel_steps(self, select: Selector, channel=None) -> list[int]:
        """Visits, add to cart, checkout started (GA4 sessions), orders (WooCommerce) – D133."""
        f = self.funnel[select(self.funnel["date"])]
        if channel:
            f = f[f["channel"] == channel]
        return [int(f.loc[f["funnel_step_key"] == k, "step_count"].sum()) for k in (1, 2, 3, 4)]
