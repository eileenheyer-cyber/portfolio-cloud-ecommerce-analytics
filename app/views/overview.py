import ui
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
    again, customers = shop.repeat_rate()

    def versus(value, new, old):
        diff = change(new, old)
        return f"{name}: {value}" + (f", {diff} vs {previous}" if diff else "")

    ui.kpis(
        [
            (
                "Net sales",
                eur(t["net_sales"], 2),
                versus(eur(m["net_sales"], 2), m["net_sales"], p["net_sales"]),
            ),
            ("Gross margin %", pct(t["margin_pct"]), f"{name}: {pct(m['margin_pct'])}"),
            ("Total orders", num(t["orders"]), versus(num(m["orders"]), m["orders"], p["orders"])),
            ("Average order value", eur(t["aov"], 2), f"{name}: {eur(m['aov'], 2)}"),
            (
                "Purchase conversion rate",
                pct(web["conversion"]),
                f"{num(web['sessions'])} sessions",
            ),
            (
                "Repeat purchase rate",
                pct(again / customers),
                f"{again} of {customers} customers, all time",
            ),
        ]
    )

    # ---------- sales over time, categories, channels ----------
    left, middle, right = ui.row([1.6, 1, 1.15])

    months = shop.monthly_contribution(period.last_month)
    focus = months.tail(3)
    profit = focus["contribution"].sum()
    result = f"but {eur(-profit)} lost" if profit < 0 else f"{eur(profit)} left"
    span = f"{month_label(focus['month'].iloc[0])} to {month_label(focus['month'].iloc[-1])}"
    with left:
        box = ui.panel(
            "trend",
            f"{span}: {eur(focus['net_sales'].sum())} net sales, {result} after all costs",
            "Whole shop. Columns: net sales. Red line: contribution margin, before operating costs",
            430,
        )
    x = [month_label(d).replace(" ", "<br>") for d in months["month"]]
    fig = ui.figure(330)
    fig.add_bar(
        x=x,
        y=months["net_sales"],
        marker_color=[ui.GREY] * (len(x) - 3) + [ui.GREEN] * 3,
        text=[eur(v) if v else "" for v in months["net_sales"]],
        textposition="outside",
        cliponaxis=False,
        hovertemplate="%{x}: %{y:,.2f} € net sales<extra></extra>",
    )
    fig.add_scatter(
        x=x,
        y=months["contribution"],
        mode="lines+markers+text",
        line={"color": ui.WARNING, "width": 2},
        marker={"size": 7},
        text=[""] * (len(x) - 3) + [f"<b>{eur(v)}</b>" for v in focus["contribution"]],
        textposition="bottom center",
        textfont={"color": ui.WARNING},
        cliponaxis=False,
        hovertemplate="%{x}: %{y:,.2f} € contribution margin<extra></extra>",
    )
    low, high = min(months["contribution"].min(), 0), max(months["net_sales"].max(), 1)
    fig.update_yaxes(range=[low - high * 0.14, high * 1.12])
    with left:
        ui.show(box, fig, "trend")

    with middle:
        df = shop.sales_by("main_category", period, channel).query("net_sales > 0").head(5)
        box = ui.panel("categories", "Top categories", "Net sales", 430)
        ui.bars(box, df["main_category"], df["net_sales"], eur, "categories", 330)

    with right:
        df = shop.sales_by("channel", period, channel).query("net_sales > 0").head(5)
        box = ui.panel("channels", "Top channels", "Net sales, top 5", 430)
        ui.bars(box, df["channel"], df["net_sales"], eur, "channels", 330)

    # ---------- costs, customers, next steps ----------
    left, middle, right = ui.row([1.2, 1.05, 1.05])
    c = shop.contribution(period)

    with left:
        note = "From net sales to contribution margin, whole shop"
        if c["no_invoice"]:
            note += f". No DHL invoice: {', '.join(month_label(d) for d in c['no_invoice'])}"
        share = c["net_cogs"] / c["net_sales"] if c["net_sales"] > 0 else None
        box = ui.panel("waterfall", f"Product costs = {pct(share, 0)} of net sales", note, 450)
        steps = [
            ("Net sales", c["net_sales"], True),
            ("Product<br>costs", -c["net_cogs"], False),
            ("Gross<br>margin", c["gross_margin"], True),
            ("Payment<br>fees", -c["fees"], False),
            ("Shipping", -c["shipping"], False),
            ("Ads", -c["ads"], False),
            ("Contribution<br>margin", c["contribution"], True),
        ]
        fig, level = ui.figure(350), 0.0
        for label, value, is_total in steps:
            start = 0.0 if is_total else level
            level = value if is_total else level + value
            color = (ui.WARNING if value < 0 else ui.GREEN) if is_total else ui.GREY
            fig.add_bar(x=[label], y=[value], base=[start], marker_color=color, hoverinfo="skip")
            fig.add_annotation(
                x=label, y=max(start, level), text=eur(value), showarrow=False, yshift=11
            )
        ui.show(box, fig, "waterfall")

    with middle:
        box = ui.panel(
            "customers", "Customers by month", "Whole shop. Inactive: no purchase in 180 days", 450
        )
        ui.customers_chart(box, shop.customers_by_month(period.last_month), "customers", 350)

    with right:
        box = ui.panel("todo", "What to do next", "Whole shop, for the selected period", 450)
        items = []
        if c["contribution"] < 0:
            costs = {"shipping": c["shipping"], "ads": c["ads"], "payment fees": c["fees"]}
            advice = {
                "shipping": "Review the free shipping limit.",
                "ads": "Review the campaigns.",
                "payment fees": "Compare the payment providers.",
            }
            top = max(costs, key=costs.get)
            items.append(
                (
                    "Margin",
                    f"Contribution margin is {eur(c['contribution'])}. "
                    f"Largest deduction: {top} ({eur(costs[top])}). {advice[top]}",
                )
            )
        whole = shop.totals(period)
        if whole["returns"] > 0:
            refunds = shop.sales_by("main_category", period).nlargest(1, "refunds").iloc[0]
            share = whole["returns"] / whole["gross_sales"] if whole["gross_sales"] else None
            items.append(
                (
                    "Products",
                    f"Refunds took {eur(whole['returns'])} ({pct(share, 0)} of sales), "
                    f"most in {refunds['main_category']}. Find out why.",
                )
            )
        visits = shop.web[period(shop.web["date"])].groupby("channel")["sessions"].sum()
        buyers = set(shop.orders.loc[period(shop.orders["order_date"]), "channel"])
        idle = visits[~visits.index.isin(buyers)].nlargest(1)
        if len(idle) and idle.iloc[0] >= 20:
            items.append(
                (
                    "Traffic",
                    f"{idle.index[0]}: {num(idle.iloc[0])} sessions and no tracked orders. "
                    "Review its targeting and landing page.",
                )
            )
        ui.todo(box, items)
