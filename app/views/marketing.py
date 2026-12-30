"""Marketing dashboard, one question per row: how many visits, where they stop, where they come from, what paid off."""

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
    web, ads = shop.traffic(period, channel), shop.ad_result(period)

    # ---------- how many visits ----------
    left, right = [st.container(), st.container()] if ui.chat_open() else ui.row([2.1, 1])
    with left:
        visits_panel(shop, period, channel, web)
    with right:
        ui.tiles(
            st.container(),
            [
                (
                    "Purchase conversion rate",
                    pct(web["conversion"]),
                    f"{plural(web['orders'], 'order')} from {plural(web['sessions'], 'visit')}",
                ),
                ("New users", num(web["new_users"]), "first visit to the shop"),
                ("Orders", num(web["orders"]), period.label),
                (
                    "Return on ad spend",
                    num(ads["roas"], 2),
                    "sales per 1 € of ads" if ads["cost"] else "no ads",
                ),
                (
                    "Ad cost per order",
                    eur(ads["cost_per_order"], 2),
                    f"{plural(ads['orders'], 'order')} from ads",
                ),
            ],
            warn=False,
        )

    # ---------- where they stop ----------
    funnel_panel(shop.funnel_steps(period, channel))

    # ---------- where they come from ----------
    left, right = st.columns(2)
    with left:
        channels_panel(shop, period, channel)
    with right:
        landing_panel(shop, period)

    # ---------- what paid off ----------
    left, middle, right = ui.row([1, 1, 1])
    with left:
        ads_panel(shop, period, ads)
    with middle:
        google_panel(shop, period)
    with right:
        newsletter_panel(shop, period)


def visits_panel(shop, period, channel, web):
    def windows(grain: str, last: pd.Timestamp):
        """Start and end days of the shown points and of the earlier period."""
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

    box = st.container(key="panel_hero", height=ui.HERO, border=False)
    if in_period.empty:
        ui.empty(box)
        return
    top_left, top_right = box.columns([3, 1])
    grain = (
        top_right.segmented_control(
            "Interval",
            ["Daily", "Weekly", "Monthly"],
            default="Daily",
            label_visibility="collapsed",
        )
        or "Daily"
    )
    rows = windows(grain, in_period.max())
    value = [int(days.loc[a:b].sum()) for a, b, _, _ in rows]
    first_day = shop.web["date"].min()
    earlier = [int(days.loc[a:b].sum()) if a >= first_day else None for _, _, a, b in rows]
    cost = [shop.ads.loc[between(a, b)(shop.ads["date"]), "ad_cost"].sum() for a, b, _, _ in rows]

    span = f"{day_label(rows[0][0])} to {day_label(rows[-1][1])}"
    note = f"{span}: {num(sum(value))} visits"
    if None not in earlier and sum(earlier):
        note += f", {change(sum(value), sum(earlier))} on the period before"
    top_left.html(
        f"<div class='hero'><div><div class='l'>Visits {period.label}</div>"
        f"<div class='v'>{num(web['sessions'])}</div><div class='n'>{note}</div></div></div>"
    )

    x = [f"{MONTHS[s.month - 1]} {s:%y}" if grain == "Monthly" else day_label(s) for s, *_ in rows]
    fig = ui.figure(172, bargap=0.45, margin={"l": 0, "r": 0, "t": 16, "b": 0})
    # Many narrow columns: only the highest one gets its number, the others on hover
    top = max(value)
    fig.add_bar(
        x=x,
        y=value,
        name="Google Ads ran",
        marker_color=[ui.FOCUS if c > 0 else ui.GREY for c in cost],
        text=[num(v) if grain != "Daily" or v == top else "" for v in value],
        textposition="outside",
        textfont={"size": 10},
        constraintext="none",
        cliponaxis=False,
        customdata=[eur(c, 2) for c in cost],
        hovertemplate="%{x}: %{y} visits, ad cost %{customdata}<extra></extra>",
    )
    fig.add_scatter(
        x=x,
        y=earlier,
        mode="lines",
        line={"color": ui.SLATE, "width": 1, "dash": "dot"},
        opacity=0.7,
        hovertemplate="period before: %{y} visits<extra></extra>",
    )
    ticks = x[::3] if grain == "Daily" else x
    fig.update_xaxes(type="category", tickangle=0, tickvals=ticks)
    ui.show(box, fig, "visits")
    has_earlier = any(v is not None for v in earlier)
    before = "same months a year earlier" if grain == "Monthly" else "period before"
    box.html(
        f"<div class='key'><i style='background:{ui.FOCUS}'></i>with Google Ads"
        f"<i style='background:{ui.GREY}'></i>without ads"
        + (f"<i class='dot'></i>{before}" if has_earlier else "")
        + "</div>"
    )


def funnel_panel(steps):
    title = (
        f"1 in {num(steps[0] / steps[3])} visits becomes an order"
        if steps[3]
        else "From visit to order"
    )
    box = ui.panel(
        "funnel",
        title,
        "Share of all visits. Tracked since 26 Jan 2026. Orders include cancelled ones",
        138,
    )
    if not steps[0]:
        ui.empty(box)
        return
    html = ""
    names = ["Visits", "Add to cart", "Checkout started", "Orders"]
    for i, (name, count) in enumerate(zip(names, steps, strict=True)):
        share = count / steps[0]
        color = ui.FOCUS if i == 3 else ui.SLATE
        html += (
            f"<div><div class='l'>{name}</div><div class='c'>{num(count)}<span>{pct(share)}</span></div>"
            f"<div class='bar'><i style='width:{max(min(share, 1) * 100, 0.8):.1f}%;background:{color}'></i></div></div>"
        )
    box.html(f"<div class='steps'>{html}</div>")


def channels_panel(shop, period, channel):
    w = shop.web[period(shop.web["date"])].groupby("channel")["sessions"].sum().rename("visits")
    s = shop.sales_by("channel", period).set_index("channel")[["orders", "net_sales"]]
    df = pd.concat([w, s], axis=1).fillna(0.0).rename_axis("channel").reset_index()
    share = df["visits"] / max(df["visits"].sum(), 1)
    # Unassigned orders and visits are not the same people: no rate
    has_rate = (df["orders"] > 0) & (df["visits"] > 0) & (df["channel"] != "Unassigned")
    df["conversion"] = (df["orders"] / df["visits"]).where(has_rate)
    df["share"] = share
    if channel:
        df = df[df["channel"] == channel]
    df = df.sort_values("visits", ascending=False)
    title = "Channels"
    if len(df):
        title = f"{df.iloc[0]['channel']} brings {pct(df.iloc[0]['share'], 0)} of visits"
    box = ui.panel("channels", title, "Visits, orders and net sales by channel", 320)
    ui.table(
        box,
        df,
        {
            "channel": ("Channel", str),
            "visits": ("Visits", num),
            "orders": ("Orders", lambda v: num(v) if v else ""),
            "conversion": ("Conversion", lambda v: "" if pd.isna(v) else pct(v)),
            "net_sales": ("Net sales", lambda v: eur(v, 2) if v else ""),
        },
        242,
        bar="visits",
    )


def landing_panel(shop, period):
    df = shop.landing[period(shop.landing["date"])].groupby("landing_page", as_index=False)
    df = df[["sessions", "sales_orders"]].sum().nlargest(10, "sessions")
    df["conversion"] = (df["sales_orders"] / df["sessions"]).where(df["sessions"] > 0)
    box = ui.panel(
        "landing", "Top 10 landing pages", "First page of a visit, all channels together", 320
    )
    ui.table(
        box,
        df,
        {
            "landing_page": ("Landing page", lambda v: "Home page" if v == "/" else str(v)),
            "sessions": ("Visits", num),
            "sales_orders": ("Orders", lambda v: num(v) if v else ""),
            "conversion": ("Conversion", lambda v: pct(v) if v else ""),
        },
        242,
        bar="sessions",
        first=300,
    )


def ads_panel(shop, period, ads):
    result = ads["margin"] - ads["cost"]
    title = "Google Ads: no costs in this period"
    note = "Whole shop, without refunded orders"
    if ads["cost"]:
        title = f"Google Ads {'earned' if result >= 0 else 'lost'} {eur(abs(result))}"
        a = shop.ads[period(shop.ads["date"])].merge(shop.mart["dim_campaign"], on="campaign_key")
        note = ", ".join(sorted(a.loc[a["ad_cost"] > 0, "campaign_name"].unique()))
    box = ui.panel("ads", title, note, 285)
    if not ads["cost"]:
        ui.empty(box, "No ads ran.")
        return
    ui.facts(
        box,
        [
            ("Clicks", num(ads["clicks"])),
            ("Cost per click", eur(ads["cost"] / ads["clicks"] if ads["clicks"] else None, 2)),
            ("Net sales from ads", eur(ads["sales"], 2)),
            ("Gross margin", eur(ads["margin"], 2)),
            ("Ad cost", eur(-ads["cost"], 2)),
            ("Result", eur(result, 2)),
        ],
        warn=result < 0,
    )


def google_panel(shop, period):
    google = shop.google(period)
    box = ui.panel(
        "google",
        f"Google search: {num(google['clicks'])} clicks",
        f"{num(google['impressions'])} impressions, CTR {pct(google['ctr'])}, "
        f"average position {num(google['position'], 1)}",
        285,
    )
    s = shop.search[period(shop.search["date"])]
    if s.empty:
        ui.empty(box)
        return
    g = s.groupby(s["date"].dt.to_period("M"))[["clicks", "impressions"]].sum().tail(12)
    fig = ui.figure(205, margin={"l": 0, "r": 0, "t": 16, "b": 0})
    top = g["clicks"].max()
    fig.add_bar(
        x=[f"{MONTHS[p.month - 1]} {p.year % 100}" for p in g.index],
        y=g["clicks"],
        marker_color=[ui.FOCUS if v == top else ui.GREY for v in g["clicks"]],
        text=[num(v) for v in g["clicks"]],
        textposition="outside",
        textfont={"size": 10},
        constraintext="none",
        cliponaxis=False,
        customdata=[
            f"{num(i)} impressions, CTR {pct(c / i if i else None)}"
            for c, i in zip(g["clicks"], g["impressions"], strict=True)
        ],
        hovertemplate="%{x}: %{y} clicks, %{customdata}<extra></extra>",
    )
    fig.update_xaxes(
        tickangle=0,
        tickvals=[f"{MONTHS[p.month - 1]} {p.year % 100}" for p in g.index],
        ticktext=[MONTHS[p.month - 1] for p in g.index],
    )
    ui.show(box, fig, "google")


def newsletter_panel(shop, period):
    df = shop.emails
    # Automatic welcome emails have no send date and are always shown
    df = df[period(df["send_date"]) | df["send_date"].isna()].copy()
    df["day"] = [f"{d:%d.%m.%y}" if pd.notna(d) else "automatic" for d in df["send_date"]]
    df["click_rate"] = (df["clicked"] / df["tracked"]).where(df["tracked"] > 0)
    orders = plural(int(df["sales_orders"].sum()), "order")
    box = ui.panel(
        "email",
        f"Newsletters: {orders}, {eur(df['net_revenue'].sum())} sales",
        "Before refunds. Automatic emails: all time",
        285,
    )
    ui.table(
        box,
        df.sort_values("net_revenue", ascending=False),
        {
            "campaign": ("Newsletter", str),
            "day": ("Sent", str),
            "click_rate": ("Clicked", lambda v: "" if pd.isna(v) else pct(v)),
            "sales_orders": ("Orders", lambda v: num(v) if v else ""),
            "net_revenue": ("Sales", lambda v: eur(v, 2) if v else ""),
        },
        195,
        first=170,
    )
