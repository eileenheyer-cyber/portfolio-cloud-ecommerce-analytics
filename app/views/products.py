import pandas as pd

import ui
from metrics import MONTHS, between
from ui import eur, num, pct, plural


def render(shop):
    def subtitle(period, category):
        t = shop.totals(period, category=category)
        return (
            f"{plural(t['units'], 'unit')} of {plural(t['products'], 'product')} sold in {period.label}, "
            f"{eur(t['net_sales'])} net sales"
        )

    categories = sorted(shop.products["main_category"].unique())
    period, category = ui.header("Products", subtitle, shop.as_of, "Category", categories)

    t = shop.totals(period, category=category)
    sales = shop.sales_by(["product_key", "product_name"], period, category=category)
    in_shop = shop.products[shop.products["is_in_shop"]]
    if category:
        in_shop = in_shop[in_shop["main_category"] == category]
    unsold = shop.unsold(period, category)

    ui.kpis(
        [
            (
                "Product net sales",
                eur(t["net_sales"], 2),
                f"{eur(t['returns'])} refunds already taken off",
            ),
            (
                "Gross margin %",
                pct(t["margin_pct"]),
                f"{eur(t['gross_margin'])} left after product costs",
            ),
            ("Units sold", num(t["units"]), f"in {plural(t['orders'], 'order')}"),
            ("Average price per unit", eur(t["price_per_unit"], 2), "net of VAT and discounts"),
            (
                "Products sold",
                num(t["products"]),
                f"{len(in_shop) - len(unsold)} of {len(in_shop)} now in the shop",
            ),
            (
                "Return rate (units)",
                pct(t["return_rate"]),
                f"{plural(t['returned_units'], 'unit')} returned",
            ),
        ]
    )

    def refund(value):
        return eur(value, 2) if value else ""

    left, right = ui.row([1.6, 1])
    with left:
        top5 = sales.head(5)["net_sales"].sum()
        share = top5 / t["net_sales"] if t["net_sales"] > 0 else None
        box = ui.panel(
            "products",
            f"Top 5 products bring {pct(share, 0)} of net sales",
            "All sold products. Net of VAT, discounts and refunds",
            410,
        )
        ui.table(
            box,
            sales,
            {
                "product_name": ("Product", str),
                "units": ("Units", num),
                "net_sales": ("Net sales", lambda v: eur(v, 2)),
                "margin": ("Gross margin", lambda v: eur(v, 2)),
                "margin_pct": ("Margin %", pct),
                "refunds": ("Refunds", refund),
            },
            325,
            bar="net_sales",
        )

    losing = sales[sales["margin"] < -0.005].sort_values("margin")
    with right:
        box = ui.panel(
            "losing",
            f"{plural(len(losing), 'product')} below cost: {eur(losing['margin'].sum())}",
            "Net sales are lower than the product cost",
            410,
        )
        if losing.empty:
            ui.empty(box, "No product was sold below its cost.")
        else:
            ui.table(
                box,
                losing,
                {
                    "product_name": ("Product", str),
                    "margin": ("Margin", lambda v: eur(v, 2)),
                    "margin_pct": ("Margin %", pct),
                },
                325,
                first=190,
            )

    left, middle, right = ui.row([1, 1, 1])
    with left:
        by_category = shop.sales_by("main_category", period, category=category).query(
            "net_sales > 0"
        )
        title = "Net sales by month"
        if len(by_category):
            first = by_category.iloc[0]
            title = f"{first['main_category']} sells the most: {eur(first['net_sales'])}"
        box = ui.panel("months", title, "Net sales by month and category", 335)
        # Months of the selected year; without a year the last 12 months
        if period.year:
            months = pd.date_range(f"{period.year}-01-01", periods=12, freq="MS")
            months = months[period(pd.Series(months)).to_numpy()]
        else:
            months = shop.last_months(period.last_month)
        parts = []
        for month in months:
            df = shop.sales_by(
                "main_category", between(month, month + pd.offsets.MonthEnd(0)), category=category
            )
            parts.append(df.set_index("main_category")["net_sales"].rename(month))
        grid = pd.concat(parts, axis=1).fillna(0.0)
        if grid.empty or not len(by_category):
            ui.empty(box)
        else:
            colors = {
                "Accessoires": ui.GREY,
                "Küche & Tisch": ui.DEEP,
                "Raumdüfte": ui.GREEN,
                "Self Care": ui.GOLD,
                "Wohnen & Deko": "#9FD5BC",
            }
            x = [MONTHS[d.month - 1] for d in months]
            fig = ui.figure(255, barmode="relative", showlegend=True)
            for cat in sorted(grid.index):
                fig.add_bar(
                    x=x,
                    y=grid.loc[cat],
                    name=cat,
                    marker={
                        "color": colors.get(cat, ui.SLATE),
                        "line": {"color": ui.CARD, "width": 2},
                    },
                    hovertemplate=f"%{{x}}: %{{y:,.2f}} € {cat}<extra></extra>",
                )
            total, tops = grid.sum(), grid.clip(lower=0).sum()
            fig.add_scatter(
                x=x,
                y=tops,
                mode="text",
                text=[eur(v) if abs(v) > 0.5 else "" for v in total],
                textposition="top center",
                textfont={"size": 11},
                showlegend=False,
                hoverinfo="skip",
                cliponaxis=False,
            )
            fig.update_yaxes(
                range=[min(grid.clip(upper=0).sum().min(), 0) * 1.1, max(tops.max(), 1) * 1.15]
            )
            ui.show(box, fig, "months")

    with middle:
        brands = shop.sales_by("brand", period, category=category)
        title = "Brands"
        if len(brands):
            title = f"{brands.iloc[0]['brand']} is the biggest brand, margin {pct(brands.iloc[0]['margin_pct'], 0)}"
        box = ui.panel("brands", title, "Net sales, units and gross margin by brand", 335)
        ui.table(
            box,
            brands,
            {
                "brand": ("Brand", str),
                "net_sales": ("Net sales", lambda v: eur(v, 2)),
                "units": ("Units", num),
                "margin_pct": ("Margin %", pct),
            },
            255,
            bar="net_sales",
        )

    with right:
        box = ui.panel(
            "unsold",
            f"{len(unsold)} of {len(in_shop)} shop products did not sell",
            "Products in the shop without a sale in the selected period",
            335,
        )
        if unsold.empty:
            ui.empty(box, "Every product in the shop was sold.")
        else:
            ui.table(
                box,
                unsold.sort_values(["days", "product_name"], ascending=[False, True]),
                {"product_name": ("Product", str), "days": ("Days in shop", num)},
                255,
            )
