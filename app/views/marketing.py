import pandas as pd
import streamlit as st

import ui
from metrics import MONTHS, between
from ui import change, eur, num, pct, plural

DAY = pd.Timedelta(days=1)


def render(shop):
    def subtitle(period, channel):
        web, ads = shop.traffic(period, channel), shop.ad_result(period)
        text = f"{plural(web['sessions'], 'visit')} and {plural(web['orders'], 'order')} in {period.label}."
        if ads["cost"] > 0:
            result = ads["margin"] - ads["cost"]
            text += f" The ads {'earned' if result >= 0 else 'lost'} {eur(abs(result))}"
        return text

    channels = sorted(shop.mart["dim_channel"]["channel"])
    period, channel = ui.header("Marketing & Channels", subtitle, shop.as_of, "Channel", channels)
    web, ads, google = shop.traffic(period, channel), shop.ad_result(period), shop.google(period)

    ui.kpis(
        [
            (
                "Purchase conversion rate",
                pct(web["conversion"]),
                f"{plural(web['orders'], 'order')} from {plural(web['sessions'], 'visit')}",
            ),
            (
                "Return on ad spend",
                num(ads["roas"], 2),
                f"{eur(ads['sales'])} sales for {eur(ads['cost'])} of ads"
                if ads["cost"]
                else "no ads in this period",
            ),
            ("Website visits", num(web["sessions"]), f"{num(web['new_users'])} new users"),
            ("Search impressions", num(google["impressions"]), f"{num(google['clicks'])} clicks"),
            ("Search CTR", pct(google["ctr"]), f"Average position {num(google['position'], 1)}"),
            (
                "Ad cost per order",
                eur(ads["cost_per_order"], 2),
                f"{plural(ads['orders'], 'order')} from ads",
            ),
        ]
    )

    # ---------- visits over time ----------
    def windows(grain: str, last: pd.Timestamp):
        """Start days of the shown bars, bar length and the shift to the earlier period."""
        if grain == "Daily":
            starts = pd.date_range(end=last, periods=28, freq="D")
            return [(s, s, s - 28 * DAY, s - 28 * DAY) for s in starts]
        if grain == "Weekly":  # full weeks, Monday to Sunday
            sunday = last - pd.Timedelta(days=(last.day_of_week + 1) % 7)
            starts = pd.date_range(end=sunday - 6 * DAY, periods=12, freq="7D")
            return [(s, s + 6 * DAY, s - 84 * DAY, s - 78 * DAY) for s in starts]
        starts = pd.date_range(end=last.replace(day=1), periods=12, freq="MS")
        year = pd.DateOffset(years=1)
        # The running month is compared with the same days one year earlier
        ends = [min(s + pd.offsets.MonthEnd(0), last) for s in starts]
        return [(s, e, s - year, e - year) for s, e in zip(starts, ends, strict=True)]

    def day_label(d):
        return f"{d.day} {MONTHS[d.month - 1]}"

    visits = shop.web if channel is None else shop.web[shop.web["channel"] == channel]
    days = visits.groupby("date")["sessions"].sum()
    in_period = shop.web.loc[period(shop.web["date"]), "date"]

    left, middle, right = ui.row([1.75, 1, 1.05])
    with left:
        box = st.container(key="panel_visits", height=620, border=False)
        if in_period.empty:
            ui.empty(box)
        else:
            title_slot = box.empty()
            grain = box.segmented_control(
                "Interval",
                ["Daily", "Weekly", "Monthly"],
                default="Daily",
                label_visibility="collapsed",
            )
            rows = windows(grain or "Daily", in_period.max())
            value = [int(days.loc[a:b].sum()) for a, b, _, _ in rows]
            first_day = shop.web["date"].min()
            earlier = [int(days.loc[a:b].sum()) if a >= first_day else None for _, _, a, b in rows]
            cost = [
                shop.ads.loc[between(a, b)(shop.ads["date"]), "ad_cost"].sum()
                for a, b, _, _ in rows
            ]

            a, b = between(rows[0][0], rows[-1][1]), between(rows[0][2], rows[-1][3])
            new, old = shop.traffic(a, channel), shop.traffic(b, channel)
            start, end = rows[0][0], rows[-1][1]
            note = f"Visits, {day_label(start)} {start.year} to {day_label(end)} {end.year}."
            if None not in earlier and old["sessions"]:
                title = (
                    f"Visits {change(new['sessions'], old['sessions'])} on the earlier period, orders from "
                    f"{old['orders']} to {new['orders']}, conversion from {pct(old['conversion'])} "
                    f"to {pct(new['conversion'])}"
                )
                note += f" Dashed line: {day_label(rows[0][2])} to {day_label(rows[-1][3])} {rows[-1][3].year}."
            else:
                title = f"{plural(new['sessions'], 'visit')}, {plural(new['orders'], 'order')}, conversion {pct(new['conversion'])}"
                note += " Dashed line: earlier period, as far as there is data."
            note += " Green: Google Ads ran."
            title_slot.html(f"<div class='ptitle'>{title}</div><div class='psub'>{note}</div>")

            x = [
                f"{MONTHS[s.month - 1]} {s:%y}" if grain == "Monthly" else day_label(s)
                for s, *_ in rows
            ]
            fig = ui.figure(460, bargap=0.35)
            fig.add_bar(
                x=x,
                y=value,
                marker_color=[ui.GREEN if c > 0 else ui.GREY for c in cost],
                text=[num(v) for v in value],
                textposition="outside",
                cliponaxis=False,
                customdata=[eur(c, 2) for c in cost],
                hovertemplate="%{x}: %{y} visits, ad cost %{customdata}<extra></extra>",
            )
            fig.add_scatter(
                x=x,
                y=earlier,
                mode="lines",
                line={"color": ui.SLATE, "width": 2, "dash": "dash"},
                hovertemplate="earlier period: %{y} visits<extra></extra>",
            )
            fig.update_xaxes(type="category", tickangle=-35 if grain != "Monthly" else 0)
            ui.show(box, fig, "visits")

    # ---------- funnel ----------
    steps = shop.funnel_steps(period, channel)
    names = ["Visits", "Add to cart", "Checkout started", "Orders"]
    with middle:
        ratio_text = (
            f"1 in {num(steps[0] / steps[3])} visits becomes an order"
            if steps[3]
            else "Visits to orders"
        )
        box = ui.panel(
            "funnel",
            ratio_text,
            "Shares of all visits. Tracked since 26 Jan 2026. Orders include cancelled ones",
            620,
        )
        if not steps[0]:
            ui.empty(box)
        else:
            colors = [ui.SLATE, "#8FB5A1", ui.GREEN, ui.DEEP]
            html = (
                f"<div class='fun'><div class='r'><span>Google impressions (whole shop)</span>"
                f"<span>{num(google['impressions'])}</span></div>"
                f"<div class='b' style='background:#CACFD8;color:{ui.DARK}'>Not to scale</div></div>"
            )
            for name, count, color in zip(names, steps, colors, strict=True):
                share = count / steps[0]
                inside, outside = (pct(share), "") if share > 0.2 else ("", pct(share))
                html += (
                    f"<div class='fun'><div class='r'><span>{name}</span><span>{num(count)}</span></div>"
                    f"<div style='display:flex;justify-content:center;align-items:center;gap:8px;color:{ui.DEEP}'>"
                    f"<div class='b' style='margin:0;width:{max(share * 78, 0.8):.1f}%;background:{color};color:#fff'>"
                    f"{inside}</div>{outside}</div></div>"
                )
            box.html(html)

    # ---------- next steps ----------
    with right:
        box = ui.panel("todo", "What to do next", "Whole shop, for the selected period", 620)
        items = []
        if len(in_period):
            last = in_period.max()
            sunday = last - pd.Timedelta(days=(last.day_of_week + 1) % 7)
            a = shop.traffic(between(sunday - 27 * DAY, sunday))
            b = shop.traffic(between(sunday - 55 * DAY, sunday - 28 * DAY))
            if diff := change(a["sessions"], b["sessions"]):
                text = (
                    f"Last 4 full weeks: visits {diff}, orders from {b['orders']} to {a['orders']}."
                )
                if a["sessions"] > b["sessions"] and a["conversion"] < b["conversion"]:
                    text += " More traffic, but a smaller share buys. Check where it comes from."
                items.append(("Traffic quality", text))
        whole = shop.funnel_steps(period)
        if whole[1]:
            lost = whole[1] - whole[2]
            items.append(
                (
                    "Shopping cart",
                    f"{num(lost)} of {num(whole[1])} visits with a cart did not start the checkout. "
                    "Show shipping costs and payment methods earlier.",
                )
            )
        if ads["cost"] > 0:
            good = ads["margin"] >= ads["cost"]
            items.append(
                (
                    "Ads",
                    f"Ads cost {eur(ads['cost'])} and brought {eur(ads['margin'])} gross margin. "
                    + (
                        "They paid off."
                        if good
                        else "Check targeting and products before the next campaign."
                    ),
                )
            )
        orders = shop.orders[period(shop.orders["order_date"])]
        unknown = int((orders["channel"] == "Unassigned").sum())
        if unknown:
            items.append(
                (
                    "Tracking",
                    f"Orders without a known channel: {unknown} of {len(orders)}. "
                    "Add UTM tags to your links.",
                )
            )
        if google["impressions"] and google["position"] > 10:
            items.append(
                (
                    "Google search",
                    f"Average Google position is {num(google['position'], 1)}, so many results are on page 2. "
                    "Improve the texts of your most shown pages.",
                )
            )
        ui.todo(box, items)

    # ---------- channels, landing pages, Google ----------
    left, middle, right = ui.row([1, 1, 1])
    with left:
        w = shop.web[period(shop.web["date"])].groupby("channel")["sessions"].sum().rename("visits")
        s = shop.sales_by("channel", period).set_index("channel")[["orders", "net_sales"]]
        df = pd.concat([w, s], axis=1).fillna(0.0).rename_axis("channel").reset_index()
        df["share"] = df["visits"] / max(df["visits"].sum(), 1)
        # Unassigned orders and visits are not the same people: no rate (as in Power BI)
        has_rate = (df["orders"] > 0) & (df["visits"] > 0) & (df["channel"] != "Unassigned")
        df["conversion"] = (df["orders"] / df["visits"]).where(has_rate)
        if channel:
            df = df[df["channel"] == channel]
        df = df.sort_values("visits", ascending=False)
        title = "Channels"
        if len(df):
            title = f"{df.iloc[0]['channel']} brings {pct(df.iloc[0]['share'], 0)} of visits"
        box = ui.panel("channels", title, "Visits, orders and net sales by channel", 430)
        ui.table(
            box,
            df,
            {
                "channel": ("Channel", str),
                "visits": ("Visits", num),
                "share": ("Share", pct),
                "orders": ("Orders", lambda v: num(v) if v else ""),
                "conversion": ("Conversion", lambda v: "" if pd.isna(v) else pct(v)),
                "net_sales": ("Net sales", lambda v: eur(v, 2) if v else ""),
            },
            330,
            bar="visits",
        )

    with middle:
        df = shop.landing[period(shop.landing["date"])].groupby("landing_page", as_index=False)
        df = df[["sessions", "sales_orders"]].sum().nlargest(10, "sessions")
        df["conversion"] = (df["sales_orders"] / df["sessions"]).where(df["sessions"] > 0)
        box = ui.panel(
            "landing", "Top 10 landing pages", "First page of a visit, all channels together", 430
        )
        ui.table(
            box,
            df,
            {
                "landing_page": ("Landing page", str),
                "sessions": ("Visits", num),
                "sales_orders": ("Orders", num),
                "conversion": ("Conversion", pct),
            },
            330,
            bar="sessions",
        )

    with right:
        box = ui.panel(
            "google",
            f"Google: {num(google['clicks'])} clicks, CTR {pct(google['ctr'])}",
            "Columns: impressions. Green line: CTR, clicks per impression",
            430,
        )
        s = shop.search[period(shop.search["date"])]
        if s.empty:
            ui.empty(box)
        else:
            g = s.groupby(s["date"].dt.to_period("M"))[["clicks", "impressions"]].sum().tail(12)
            x = [f"{MONTHS[p.month - 1]}<br>{p.year % 100}" for p in g.index]
            ctr, top = g["clicks"] / g["impressions"], g["impressions"].max()
            fig = ui.figure(330)
            fig.add_bar(
                x=x,
                y=g["impressions"],
                marker_color=["#8D969F" if v == top else "#CACFD8" for v in g["impressions"]],
                text=[num(v) for v in g["impressions"]],
                textposition="outside",
                textfont={"size": 11, "color": ui.MUTED},
                hovertemplate="%{x}: %{y:,.0f} impressions<extra></extra>",
            )
            fig.add_scatter(
                x=x,
                y=ctr,
                yaxis="y2",
                mode="lines+markers+text",
                line={"color": ui.GREEN, "width": 2},
                text=[f"<b>{pct(v)}</b>" for v in ctr],
                textposition="top center",
                textfont={"size": 11, "color": ui.DEEP},
                cliponaxis=False,
                hoverinfo="skip",
            )
            # Columns use the lower part, the CTR line the upper part
            fig.update_layout(
                yaxis={"range": [0, top * 2.1]},
                yaxis2={
                    "overlaying": "y",
                    "visible": False,
                    "range": [-ctr.max() * 1.7, ctr.max() * 1.15],
                },
            )
            ui.show(box, fig, "google")

    # ---------- ads and newsletters ----------
    left, right = st.columns(2)
    with left:
        result = ads["margin"] - ads["cost"]
        title = "Google Ads: no costs in this period"
        if ads["cost"]:
            title = f"Google Ads {'earned' if result >= 0 else 'lost'} {eur(abs(result))} after product and ad costs"
        box = ui.panel(
            "ads", title, "Orders from paid channels, without refunded orders (whole shop)", 250
        )
        df = pd.DataFrame([ads]) if ads["cost"] else pd.DataFrame()
        if len(df):
            a = shop.ads[period(shop.ads["date"])].merge(
                shop.mart["dim_campaign"], on="campaign_key"
            )
            df["name"] = ", ".join(sorted(a.loc[a["ad_cost"] > 0, "campaign_name"].unique()))
            df["ctr"] = df["clicks"] / df["impressions"]
            df["cpc"] = df["cost"] / df["clicks"]
        ui.table(
            box,
            df,
            {
                "name": ("Campaign", str),
                "cost": ("Cost", lambda v: eur(v, 2)),
                "impressions": ("Impressions", num),
                "clicks": ("Clicks", num),
                "ctr": ("CTR", pct),
                "cpc": ("Cost per click", lambda v: eur(v, 2)),
                "orders": ("Orders", num),
                "sales": ("Sales", lambda v: eur(v, 2)),
                "margin": ("Gross margin", lambda v: eur(v, 2)),
            },
            150,
            first=170,
        )

    with right:
        df = shop.emails
        # Automatic welcome emails have no send date and are always shown
        df = df[period(df["send_date"]) | df["send_date"].isna()].copy()
        df["day"] = [f"{d:%d.%m.%Y}" if pd.notna(d) else "automatic" for d in df["send_date"]]
        df["click_rate"] = (df["clicked"] / df["tracked"]).where(df["tracked"] > 0)
        box = ui.panel(
            "email",
            f"Newsletters brought {plural(int(df['sales_orders'].sum()), 'order')}, "
            f"{eur(df['net_revenue'].sum())} sales",
            "Click rate = clicked ÷ tracked recipients. Automatic emails: all time, before refunds",
            250,
        )
        ui.table(
            box,
            df.sort_values("net_revenue", ascending=False),
            {
                "campaign": ("Newsletter", str),
                "day": ("Sent on", str),
                "sent": ("Sent", num),
                "tracked": ("Tracked", num),
                "clicked": ("Clicked", num),
                "click_rate": ("Click rate", pct),
                "sessions": ("Visits", num),
                "sales_orders": ("Orders", num),
                "net_revenue": ("Sales", lambda v: eur(v, 2)),
            },
            150,
            first=170,
        )
