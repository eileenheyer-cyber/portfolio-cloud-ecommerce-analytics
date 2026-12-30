"""Purchasing dashboard: money in stock, what to reorder, what does not move, what came in (D141)."""

import pandas as pd
import streamlit as st

import ui
from metrics import DELIVERY_DAYS, MONTHS, STOCK_DAYS
from ui import eur, num, pct, plural


def day_label(d: pd.Timestamp) -> str:
    return f"{d.day} {MONTHS[d.month - 1]}"


def render(shop):
    if shop.stock.empty:
        ui.header_today("Purchasing", lambda _: "No stock data yet.", "today", "Brand", [])
        return
    today = shop.stock["date"].max()

    def subtitle(brand):
        s = shop.stock_totals(brand)
        text = f"{plural(s['units'], 'unit')} in stock for {eur(s['value'])}."
        if s["order_products"]:
            text += (
                f" {plural(s['order_products'], 'product')} to reorder for {eur(s['order_value'])}"
            )
        return text

    brands = sorted(shop.stock.loc[shop.stock["date"] == today, "brand"].dropna().unique())
    brand = ui.header_today("Purchasing", subtitle, f"{today:%Y-%m-%d}", "Brand", brands)
    s, products, added = shop.stock_totals(brand), shop.stock_today(brand), shop.stock_added(brand)

    # ---------- how much money is in stock ----------
    left, right = [st.container(), st.container()] if ui.chat_open() else ui.row([2.1, 1])
    with left:
        value_panel(shop, today, brand, added)
    with right:
        ui.tiles(
            st.container(),
            [
                (
                    "Low or sold out, but selling",
                    plural(s["low"], "product"),
                    f"stock does not last {DELIVERY_DAYS} days",
                ),
                ("Sold out", num(s["sold_out"]), f"of {num(s['products'])} products and variants"),
                ("Units in stock", num(s["units"]), "including variants"),
                (
                    "Stock lasts",
                    f"{num(s['months'], 1)} months",
                    f"at the pace of the last {STOCK_DAYS} days",
                ),
                (
                    f"No sale in {STOCK_DAYS} days",
                    eur(s["idle_value"]),
                    plural(s["idle_products"], "product"),
                ),
            ],
            warn=s["low"] > 0,
        )

    # ---------- what to reorder, what does not move ----------
    left, right = st.columns([1.35, 1])
    with left:
        reorder_panel(products[products["reorder"]], s)
    with right:
        idle = products[products["idle"]].sort_values("value", ascending=False)
        box = ui.panel(
            "idle",
            f"{eur(s['idle_value'])} sit in products without a sale",
            f"In stock, not sold in {STOCK_DAYS} days. New deliveries left out",
            350,
        )
        ui.table(
            box,
            idle,
            {
                "product_name": ("Product", str),
                "stock_quantity": ("Stock", num),
                "value": ("Stock value", lambda v: "no cost" if pd.isna(v) else eur(v)),
            },
            270,
            bar="value",
        )

    # ---------- what came in, where the money is ----------
    left, right = st.columns([1.35, 1])
    with left:
        recent = added[added["date"] > today - pd.Timedelta(days=30)]
        box = ui.panel(
            "added",
            f"Stock added: {eur(recent['value'].sum())}",
            "Last 30 days, at cost. Mostly deliveries, but also returns and corrections",
            290,
        )
        ui.table(
            box,
            recent,
            {
                "product_name": ("Product", str),
                "date": ("Day", day_label),
                "units": ("Units", num),
                "value": ("Value", eur),
            },
            210,
        )
    with right:
        df = products.groupby("brand")[["value", "stock_quantity"]].sum()
        df = df[df["value"] > 0].nlargest(6, "value")
        title = f"{df.index[0]} holds the most money" if len(df) > 1 else "Stock by brand"
        box = ui.panel("brands", title, "Stock value and units by brand", 290)
        rows = [(name, r["value"], num(r["stock_quantity"])) for name, r in df.iterrows()]
        ui.ranking(box, ("", "Value", "Units"), rows)


def value_panel(shop, today, brand, added):
    df = shop.stock if brand is None else shop.stock[shop.stock["brand"] == brand]
    df = df[df["date"] > today - pd.Timedelta(days=STOCK_DAYS)]
    # A night without a load keeps the value of the day before
    value = df.groupby("date")["value"].sum()
    value = value.reindex(pd.date_range(value.index[0], today)).ffill()
    box = st.container(key="panel_hero", height=ui.HERO, border=False)
    # Variants are recorded later than the products: compare only days with the same scope
    has_variants = (df["variation_key"] > 0).any() and shop.variants_since in value.index[1:]
    new_scope = shop.variants_since if has_variants else None
    start = new_scope or value.index[0]
    diff = value.iloc[-1] - value[start]
    side = (
        f"<div class='up'><b>{'+' if diff > 0 else ''}{eur(diff)}</b>"
        f"<div class='n'>since {day_label(start)}</div></div>"
    )
    box.html(
        f"<div class='hero'><div><div class='l'>Stock value at cost, {day_label(today)} {today.year}</div>"
        f"<div class='v'>{eur(value.iloc[-1], 2)}</div></div>{side if start < today else ''}</div>"
    )
    fig = ui.figure(222, margin={"l": 14, "r": 44, "t": 24, "b": 0})
    fig.add_scatter(
        x=value.index,
        y=value,
        mode="lines",
        line={"color": ui.FOCUS, "width": 2.4, "shape": "hv"},
        fill="tozeroy",
        fillgradient={
            "type": "vertical",
            "colorscale": [[0, "rgba(61,91,224,0)"], [1, "rgba(61,91,224,.24)"]],
        },
        hovertemplate="%{x|%d.%m.%Y}: %{y:,.2f} €<extra></extra>",
    )
    # The largest additions explain the steps up; days with more sold than added get no label
    rising = value.index[(value.diff() > 0) & (value.index != new_scope)]
    steps = added[added["date"].isin(rising)].groupby("date")["value"].sum().nlargest(3)
    fig.add_scatter(
        x=steps.index,
        y=value[steps.index],
        mode="markers+text",
        marker={"size": 5, "color": ui.FOCUS},
        text=[f"+{eur(v)}" for v in steps],
        textposition="top left",
        cliponaxis=False,
        hoverinfo="skip",
    )
    fig.add_scatter(
        x=[value.index[-1]],
        y=[value.iloc[-1]],
        mode="text",
        text=[eur(value.iloc[-1])],
        textposition="middle right",
        cliponaxis=False,
        hoverinfo="skip",
    )
    if new_scope:
        fig.add_scatter(
            x=[new_scope],
            y=[value[new_scope]],
            mode="markers+text",
            marker={"size": 5, "color": ui.SLATE},
            text=["variants recorded from here"],
            textposition="top left",
            textfont={"color": ui.MUTED},
            cliponaxis=False,
            hoverinfo="skip",
        )
    fig.update_yaxes(range=[0, max(value.max(), 1) * 1.15])
    ticks = value.index[:: max(len(value) // 8, 1)]
    fig.update_xaxes(tickvals=ticks, ticktext=[day_label(d) for d in ticks])
    ui.show(box, fig, "stock_value")


def reorder_panel(df: pd.DataFrame, s: dict):
    def advice(r):
        if r["margin_pct"] <= 0:
            return "check price first"
        cost = "no cost" if pd.isna(r["order_value"]) else eur(r["order_value"])
        return f"{num(r['order_units'])} for {cost}"

    title = "Nothing to reorder"
    if s["low"]:
        title = f"{plural(s['low'], 'product')} low in stock, but priced below cost"
    if s["order_products"]:
        title = f"Reorder {plural(s['order_products'], 'product')} for {eur(s['order_value'])}"
    box = ui.panel(
        "reorder",
        title,
        f"Stock lasts less than {DELIVERY_DAYS} days (assumed delivery time). Quantity covers {STOCK_DAYS} days. "
        "Christmas goods left out",
        350,
    )
    if df.empty:
        ui.empty(box, "No product that sells is low in stock.")
        return
    df = df.assign(advice=df.apply(advice, axis=1), below=df["margin_pct"] <= 0)
    ui.table(
        box,
        df.sort_values("below", kind="stable"),
        {
            "product_name": ("Product", str),
            "stock_quantity": ("Stock", num),
            "sold": (f"Sold {STOCK_DAYS} days", num),
            "margin_pct": ("Margin %", pct),
            "advice": ("Suggested order", str),
        },
        270,
        first=300,
    )
