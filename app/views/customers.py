import ui
from ui import eur, num, pct, plural


def render(shop):
    def subtitle(period, channel):
        t, new = shop.totals(period, channel), len(shop.first_orders(period, channel))
        return f"{plural(t['customers'], 'customer')} bought in {period.label}, {new} of them for the first time"

    channels = sorted(shop.mart["dim_channel"]["channel"])
    period, channel = ui.header("Customers", subtitle, shop.as_of, "Channel", channels)

    t = shop.totals(period, channel)
    first = shop.first_orders(period, channel)
    now, _, name, _ = period.month_vs_previous()
    months = shop.customers_by_month(period.last_month)
    status = months.iloc[-1]
    again, customers = shop.repeat_rate()

    ui.kpis(
        [
            ("Customers who bought", num(t["customers"]), f"{len(first)} of them new"),
            (
                "Repeat purchase rate",
                pct(again / customers),
                f"{again} of {customers} customers, all time",
            ),
            ("New customers", num(len(first)), f"{name}: {len(shop.first_orders(now, channel))}"),
            (
                "Net sales per customer",
                eur(t["net_sales"] / t["customers"] if t["customers"] else None, 2),
                f"{eur(t['net_sales'])} net sales",
            ),
            (
                "Orders per customer",
                num(t["orders"] / t["customers"] if t["customers"] else None, 2),
                plural(t["orders"], "order"),
            ),
            (
                "Inactive customers",
                num(status["Inactive"]),
                f"of {status['Total']}, no order in 180 days",
            ),
        ]
    )

    left, middle, right = ui.row([1.75, 1, 1.05])
    with left:
        box = ui.panel(
            "status",
            f"{status['Total']} customers so far, {status['Inactive']} of them inactive",
            "Whole shop, last 12 months. Inactive: no purchase in 180 days",
            500,
        )
        ui.customers_chart(box, months, "status", 400)

    with middle:
        # Unassigned is no real channel: at a tie the known channel comes first
        by_channel = first["channel"].value_counts().rename_axis("channel").reset_index(name="n")
        by_channel["unknown"] = by_channel["channel"] == "Unassigned"
        by_channel = by_channel.sort_values(["n", "unknown"], ascending=[False, True])
        by_channel = by_channel.set_index("channel")["n"]
        title = (
            f"{by_channel.index[0]} brings the most new customers"
            if len(by_channel)
            else "New customers"
        )
        box = ui.panel("new", title, "New customers by channel of the first order", 500)
        ui.bars(box, by_channel.index[:5], by_channel.to_numpy()[:5], num, "new", 400)

    # Net sales per customer in the period: orders minus refunds
    items, refunds = shop.sales_rows(period, channel)
    top = items.groupby("customer_key").agg(
        sales=("net_revenue", "sum"), orders=("order_id", "nunique")
    )
    top["sales"] = top["sales"].sub(
        refunds.groupby("customer_key")["net_refund"].sum().reindex(top.index), fill_value=0
    )
    last_order = shop.orders.groupby("customer_key")["order_date"].max()
    top["days"] = (shop.as_of - last_order.reindex(top.index)).dt.days
    top = top.sort_values("sales", ascending=False).reset_index()
    share = top.head(5)["sales"].sum() / t["net_sales"] if t["net_sales"] > 0 else None

    first_items = items[items["order_id"].isin(first["order_id"])]
    start = (
        first_items.groupby("main_category")["customer_key"].nunique().sort_values(ascending=False)
    )

    with right:
        box = ui.panel("todo", "What to do next", "For the selected period", 500)
        todo = [
            (
                "Repeat buyers",
                f"Only {again} of {customers} customers bought again. "
                "Add a voucher for the next order to every parcel.",
            )
        ]
        if status["Inactive"]:
            todo.append(
                (
                    "Win back",
                    f"{plural(status['Inactive'], 'customer')} not seen for over 180 days. "
                    "Email those who signed up for your newsletter.",
                )
            )
        if len(top) > 5:
            todo.append(
                (
                    "Best customers",
                    f"5 customers bring {pct(share, 0)} of net sales. "
                    "Thank them personally and show them new products first.",
                )
            )
        if len(start):
            todo.append(
                (
                    "First purchase",
                    f"{start.iloc[0]} of {len(first)} new customers started with {start.index[0]}. "
                    "Suggest a matching product after the order.",
                )
            )
        ui.todo(box, todo)

    left, middle, right = ui.row([1, 1, 1])
    with left:
        box = ui.panel(
            "top",
            f"Top 5 customers bring {pct(share, 0)} of net sales",
            "Customers who bought in the selected period",
            430,
        )
        ui.table(
            box,
            top,
            {
                "customer_key": ("Customer no.", lambda v: str(int(v))),
                "sales": ("Net sales", lambda v: eur(v, 2)),
                "orders": ("Orders", num),
                "days": ("Days since last order", num),
            },
            330,
            bar="sales",
        )

    with middle:
        box = ui.panel(
            "cohorts",
            f"{again} of {customers} customers came back",
            "By month of the first purchase. All time, filters do not apply",
            430,
        )
        ui.table(
            box,
            shop.cohorts(),
            {
                "cohort": ("First purchase", str),
                "customers": ("Customers", num),
                "again": ("Bought again", num),
                "share": ("Share", lambda v: pct(v, 0)),
                "net_sales": ("Net sales so far", lambda v: eur(v, 2)),
            },
            330,
        )

    with right:
        title = (
            f"Most new customers start with {start.index[0]}" if len(start) else "First purchase"
        )
        box = ui.panel(
            "start", title, "New customers by category of the first order. Some count twice", 430
        )
        ui.bars(box, start.index, start.to_numpy(), num, "start", 330)
