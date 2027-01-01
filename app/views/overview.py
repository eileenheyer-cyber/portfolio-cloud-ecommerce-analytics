import pandas as pd
import streamlit as st

import ui
from metrics import MONTHS, between
from ui import change, eur, month_label, num, pct


def render(shop):
    def subtitle(period, channel):
        now, before, name, previous = period.month_vs_previous()
        a, b = shop.totals(now, channel)["net_sales"], shop.totals(before, channel)["net_sales"]
        text = f"Net sales in {period.label}: {eur(shop.totals(period, channel)['net_sales'])}."
        if diff := change(a, b):
            direction = "up" if a >= b else "down"
            days = "the same days of " if "-" in previous else ""
            text += f" {name} is {direction} {diff.strip('+-')} on {days}{previous.split()[-1]}"
        return text

    channels = sorted(shop.mart["dim_channel"]["channel"])
    period, channel = ui.header("Executive Overview", subtitle, shop.as_of, "Channel", channels)

    t = shop.totals(period, channel)
    now, before, name, previous = period.month_vs_previous()
    m, p = shop.totals(now, channel), shop.totals(before, channel)
    web = shop.traffic(period, channel)
    c, c_now = shop.contribution(period), shop.contribution(now)

    # ---------- net sales and key figures ----------
    # Next to the answers there is no room for two columns
    left, right = [st.container(), st.container()] if ui.chat_open() else ui.row([2.1, 1])
    with left:
        box = st.container(key="panel_hero", height=ui.HERO, border=False)
        diff = change(m["net_sales"], p["net_sales"])
        side = f"<div class='up'><b>{diff}</b><div class='n'>{name} vs {previous}</div></div>"
        box.html(
            f"<div class='hero'><div><div class='l'>Net sales {period.label}</div>"
            f"<div class='v'>{eur(t['net_sales'], 2)}</div></div>{side if diff else ''}</div>"
        )
        months = list(shop.last_months(period.last_month))
        sales = [
            shop.totals(between(d, d + pd.offsets.MonthEnd(0)), channel)["net_sales"]
            for d in months
        ]
        ui.show(box, sales_curve(months, sales), "trend")
    with right:
        ui.tiles(
            st.container(),
            [
                (
                    "Contribution margin, whole shop",
                    eur(c["contribution"], 2),
                    f"{name}: {eur(c_now['contribution'], 2)}. Before operating costs",
                ),
                ("Gross margin %", pct(t["margin_pct"]), f"{name}: {pct(m['margin_pct'])}"),
                ("Total orders", num(t["orders"]), f"{name}: {num(m['orders'])}"),
                ("Average order value", eur(t["aov"], 2), f"{name}: {eur(m['aov'], 2)}"),
                (
                    "Purchase conversion",
                    pct(web["conversion"]),
                    f"{num(web['sessions'])} sessions",
                ),
            ],
            warn=c["contribution"] < 0,
        )

    # ---------- result by month, categories, channels ----------
    left, middle, right = ui.row([1.25, 1, 1])
    with left:
        df = shop.monthly_contribution(period.last_month)
        lost = int((df["contribution"] < -0.5).sum())
        title = f"The shop lost money in {lost} of the last {len(df)} months"
        box = ui.panel("margin", title, "Contribution margin by month, whole shop", 250)
        ui.show(box, margin_line(df), "margin")
    for column, field, title in (
        (middle, "main_category", "Categories"),
        (right, "channel", "Channels"),
    ):
        with column:
            df = shop.sales_by(field, period, channel).query("net_sales > 0").head(6)
            box = ui.panel(field, title, "Net sales and gross margin %", 250)
            rows = [(r[field], r["net_sales"], pct(r["margin_pct"])) for _, r in df.iterrows()]
            ui.ranking(box, ("", "Net sales", "Margin"), rows)

    # ---------- costs, customers ----------
    left, right = ui.row([1.15, 1])
    with left:
        note = "From net sales to contribution margin, whole shop"
        if c["no_invoice"]:
            note += f". No DHL invoice: {', '.join(month_label(d) for d in c['no_invoice'])}"
        share = c["net_cogs"] / c["net_sales"] if c["net_sales"] > 0 else None
        box = ui.panel("costs", f"Product costs take {pct(share, 0)} of net sales", note, 310)
        ui.show(box, cost_steps(c), "costs")
    with right:
        box = ui.panel(
            "customers", "Customers by month", "Whole shop. Inactive: no purchase in 180 days", 310
        )
        ui.customers_chart(box, shop.customers_by_month(period.last_month), "customers", 240)


def sales_curve(months, sales):
    """Smooth area; the months are the points, the curve between them is only drawn."""
    xs, ys = [], []
    for i in range(len(sales) - 1):
        for step in range(20):
            s = step / 20
            xs.append(i + s)
            ys.append(sales[i] + (sales[i + 1] - sales[i]) * s * s * (3 - 2 * s))
    xs.append(len(sales) - 1)
    ys.append(sales[-1])
    fig = ui.figure(222, margin={"l": 18, "r": 28, "t": 20, "b": 0})
    fig.add_scatter(
        x=xs,
        y=ys,
        mode="lines",
        line={"color": ui.FOCUS, "width": 2.4},
        fill="tozeroy",
        fillgradient={
            "type": "vertical",
            "colorscale": [[0, "rgba(61,91,224,0)"], [1, "rgba(61,91,224,.28)"]],
        },
        hoverinfo="skip",
    )
    top = max(*sales, 1)
    large = [v >= top * 0.35 for v in sales]  # only the peaks get a number, the rest on hover
    fig.add_scatter(
        x=list(range(len(sales))),
        y=sales,
        mode="markers+text",
        marker={"size": 5, "color": ui.FOCUS, "opacity": [1 if v else 0 for v in large]},
        text=[eur(v) if keep else "" for v, keep in zip(sales, large, strict=True)],
        # A low point between two higher months gets its number below the curve
        textposition=[
            "bottom center"
            if 0 < i < len(sales) - 1 and v < min(sales[i - 1], sales[i + 1])
            else "top center"
            for i, v in enumerate(sales)
        ],
        customdata=[month_label(d) for d in months],
        hovertemplate="%{customdata}: %{y:,.2f} € net sales<extra></extra>",
        cliponaxis=False,
    )
    fig.update_xaxes(
        tickvals=list(range(len(sales))),
        ticktext=[
            f"{MONTHS[d.month - 1]}<br>{d:%Y}" if d.month == 1 or i == 0 else MONTHS[d.month - 1]
            for i, d in enumerate(months)
        ],
        range=[-0.2, len(sales) - 0.8],
    )
    fig.update_yaxes(range=[min(*sales, 0) * 1.2, top * 1.2])
    return fig


def label_side(values, i):
    """Side of the point where the line does not run through the number."""
    if i == len(values) - 1:
        return "middle right"
    steep = values[i] - values[i + 1] > 20
    return "top center" if values[i] >= 0 or steep else "bottom center"


def margin_line(df):
    y = df["contribution"]
    fig = ui.figure(180, margin={"l": 0, "r": 34, "t": 10, "b": 0})
    fig.add_hline(y=0, line={"color": ui.GREY, "width": 1, "dash": "dot"})
    fig.add_scatter(
        x=[month_label(d) for d in df["month"]],
        y=y,
        mode="lines+markers+text",
        line={"color": ui.SLATE, "width": 1.2},
        marker={"size": 6, "color": [ui.WARNING if v < 0 else ui.FOCUS for v in y]},
        text=[eur(v) for v in y],
        textposition=[label_side(list(y), i) for i in range(len(y))],
        textfont={"size": 10, "color": [ui.WARNING if v < 0 else ui.FOCUS for v in y]},
        cliponaxis=False,
        hovertemplate="%{x}: %{y:,.2f} € contribution margin<extra></extra>",
    )
    low, high = min(y.min(), 0), max(y.max(), 0)
    space = max(high - low, 1) * 0.22
    fig.update_yaxes(range=[low - space, high + space])
    fig.update_xaxes(
        tickangle=0,
        tickvals=[month_label(d) for d in df["month"]],
        ticktext=[MONTHS[d.month - 1] for d in df["month"]],
    )
    return fig


def cost_steps(c):
    """Horizontal waterfall."""
    fig, level = ui.figure(240, margin={"l": 0, "r": 60, "t": 0, "b": 0}, bargap=0.6), 0.0
    for label, value, is_total in [
        ("Net sales", c["net_sales"], True),
        ("Product costs", -c["net_cogs"], False),
        ("Gross margin", c["gross_margin"], True),
        ("Shipping", -c["shipping"], False),
        ("Ads", -c["ads"], False),
        ("Payment fees", -c["fees"], False),
        ("Contribution margin", c["contribution"], True),
    ]:
        start = 0.0 if is_total else level
        level = value if is_total else level + value
        color = (ui.WARNING if value < 0 else ui.FOCUS) if is_total else ui.GREY
        fig.add_bar(
            y=[label],
            x=[value],
            base=[start],
            orientation="h",
            marker_color=color,
            hoverinfo="skip",
        )
        fig.add_annotation(
            y=label,
            x=max(start, level),
            text=eur(value),
            showarrow=False,
            xanchor="left",
            xshift=5,
        )
    fig.update_xaxes(visible=False)
    fig.update_yaxes(
        visible=True,
        autorange="reversed",
        automargin=True,
        ticksuffix="  ",
        tickfont={"color": ui.MUTED},
    )
    return fig
