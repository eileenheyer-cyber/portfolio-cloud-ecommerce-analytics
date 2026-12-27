import streamlit as st

import ui
from metrics import Period
from ui import change, eur, num, pct

shop = st.session_state["shop"]
now, before, name, previous = Period(shop.as_of).month_vs_previous()
a, b = shop.totals(now), shop.totals(before)
web, web_before = shop.traffic(now), shop.traffic(before)


def note(new, old):
    diff = change(new, old)
    return f"{diff} vs {previous}" if diff else f"vs {previous}: no comparison"


st.html(f"<div class='ptitle page'>Your shop in {name} {shop.as_of.year}</div>")
again, customers = shop.repeat_rate()
ui.kpis(
    [
        ("Net sales", eur(a["net_sales"], 2), note(a["net_sales"], b["net_sales"])),
        ("Gross margin %", pct(a["margin_pct"]), f"{pct(b['margin_pct'])} in {previous}"),
        ("Orders", num(a["orders"]), note(a["orders"], b["orders"])),
        ("Average order value", eur(a["aov"], 2), note(a["aov"], b["aov"])),
        ("Website visits", num(web["sessions"]), note(web["sessions"], web_before["sessions"])),
        (
            "Repeat purchase rate",
            pct(again / customers),
            f"{again} of {customers} customers, all time",
        ),
    ]
)

st.html("<div class='ptitle' style='margin-top:14px'>Your agents</div>")
agents = [
    (
        "Analytics agent",
        "Explains what happened and why, next to the four dashboards.",
        "views/analytics.py",
        True,
    ),
    (
        "Price agent",
        "Finds products priced too low and suggests a new price.",
        "views/price.py",
        False,
    ),
    (
        "Marketing agent",
        "Suggests what to do with ads, newsletters and channels.",
        "views/marketing_agent.py",
        False,
    ),
    (
        "Market search agent",
        "Searches the market for rising topics and seasons.",
        "views/market_search.py",
        False,
    ),
]
for column, (title, job, path, live) in zip(st.columns(4), agents, strict=True):
    # A private page in place of the public one (streamlit_app.py)
    replaced = st.session_state["replaced"].get(title)
    live = live or replaced is not None
    badge = "<span class='badge on'>ready</span>" if live else "<span class='badge'>planned</span>"
    column.html(f"<div class='agent'><div class='ptitle'>{title}{badge}</div><p>{job}</p></div>")
    column.page_link(replaced or path, label="Open", icon=":material/arrow_forward:")
