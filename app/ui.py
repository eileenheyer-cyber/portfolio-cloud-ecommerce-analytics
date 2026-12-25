"""Look of the dashboard: colours, German number format, cards, tables and chart defaults."""

from html import escape

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from metrics import MONTHS, Period

# Fresh look (D140): white cards on light green grey. Green = focus, grey green = context, orange = warning only
GREEN, DEEP, PALE = "#1F8A62", "#14694A", "#9FD5BC"
GREY, SLATE = "#C2D0C8", "#7C9187"
WARNING, GOLD = "#C94A1B", "#E6B84A"
TEXT, MUTED = "#17251E", "#5D7067"
PAGE, CARD, RAISED, LINE = "#F2F6F3", "#FFFFFF", "#E3EFE8", "#E2E9E5"
CLEAR = "rgba(0,0,0,0)"
SANS = "'Avenir Next', 'Segoe UI', -apple-system, 'Helvetica Neue', Arial, sans-serif"

# Colours and corners of buttons and fields come from .streamlit/config.toml
SURFACE = f"background: {CARD}; border: 1px solid {LINE}; border-radius: 12px; box-shadow: 0 1px 2px rgba(30,50,40,.04), 0 6px 18px rgba(30,50,40,.05)"
CSS = f"""<style>
.stMainBlockContainer {{ padding: 3.6rem 1.8rem 2rem; max-width: 1700px; }}
.stMainBlockContainer [data-testid="stVerticalBlock"], .stMainBlockContainer [data-testid="stHorizontalBlock"] {{ gap: .7rem; }}
[data-testid="stHeader"] {{ background: transparent; }}
/* Tabs: text with a green line under the active one */
[data-testid="stButtonGroup"] [role="radiogroup"] {{ gap: 1.2rem; }}
[data-testid="stButtonGroup"] button {{ border: 0 !important; border-radius: 0 !important; background: transparent !important; padding: 0 2px; }}
[data-testid="stButtonGroup"] button p {{ color: {MUTED}; font-size: .95rem; }}
[data-testid="stButtonGroup"] button[aria-checked="true"] {{ box-shadow: inset 0 -1px 0 {GREEN}; }}
[data-testid="stButtonGroup"] button[aria-checked="true"] p {{ color: {TEXT}; font-weight: 500; }}
/* Filters in the row of the tabs, summary below */
.st-key-header [data-testid="stSelectbox"] label p {{ color: {MUTED}; font-size: .75rem; }}
.sub {{ color: {MUTED}; font-size: .95rem; }}
/* Key figures */
.kpibox {{ container-type: inline-size; }}
.kpis {{ display: grid; grid-template-columns: 1.5fr 1.5fr 1fr 1fr 1fr 1fr; gap: .7rem; }}
.kpi {{ {SURFACE}; padding: 11px 15px; min-width: 0; }}
.kpi .l {{ font-size: .84rem; color: {MUTED}; }}
.kpi .v {{ font-size: 1.4rem; font-weight: 400; letter-spacing: -.01em; color: {TEXT}; margin: 2px 0 1px; white-space: nowrap; }}
.kpi .n {{ font-size: .78rem; color: {MUTED}; }}
.kpi.main .v {{ font-size: 1.75rem; line-height: 1.25; }}
.bad {{ color: {WARNING} !important; }}
@container (max-width: 1050px) {{ .kpis {{ grid-template-columns: 1fr 1fr 1fr; }} .kpi.main .v {{ font-size: 1.4rem; }} }}
@container (max-width: 520px) {{ .kpis {{ grid-template-columns: 1fr 1fr; }} }}
/* Overview: large net sales next to the other key figures */
.hero {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 16px; }}
.hero .l, .hero .n {{ color: {MUTED}; font-size: .84rem; }}
.hero .v {{ font-size: 2.5rem; font-weight: 400; letter-spacing: -.02em; line-height: 1.2; color: {TEXT}; white-space: nowrap; }}
.hero .up {{ text-align: right; }} .hero .up b {{ font-size: 1.2rem; font-weight: 500; color: {GREEN}; }}
.tiles {{ display: grid; grid-template-columns: 1fr 1fr; grid-auto-rows: 1fr; gap: .7rem; height: 320px; }}
.tiles .kpi {{ display: flex; flex-direction: column; justify-content: center; }}
.tiles .kpi:first-child {{ grid-column: 1 / 3; }}
/* Panels */
[class*="st-key-panel"], .agent {{ {SURFACE}; padding: 14px 18px; }}
.st-key-panel_hero {{ background: linear-gradient(135deg, #D3EFE1, #EAF7F0 45%, {CARD}); border-color: #CFE6DA; }}
.kpi.warn {{ background: linear-gradient(135deg, #FDEBDD, {CARD} 75%); border-color: #F5DECD; }}
.ptitle {{ font-size: .95rem; font-weight: 500; color: {TEXT}; line-height: 1.3; }}
.ptitle.page {{ font-size: 1.4rem; font-weight: 400; }}
.psub {{ font-size: .8rem; color: {MUTED}; margin-top: 2px; }}
.tbl {{ overflow: auto; container-type: inline-size; }}
.tbl table {{ width: 100%; border-collapse: collapse; font-size: .84rem; font-variant-numeric: tabular-nums; }}
.tbl.dense table {{ font-size: .78rem; }} .tbl.dense th, .tbl.dense td {{ padding: 5px 5px; }}
.tbl th {{ position: sticky; top: 0; background: {CARD}; z-index: 1; color: {MUTED}; font-size: .75rem; font-weight: 500; text-align: right;
  padding: 6px 8px; white-space: nowrap; box-shadow: inset 0 -1px 0 {GREY}; }}
.tbl td {{ text-align: right; padding: 5px 8px; white-space: nowrap; color: {TEXT}; border-bottom: 1px solid {LINE}; }}
.tbl th:first-child, .tbl td:first-child {{ text-align: left; }}
.tbl td:first-child {{ overflow: hidden; text-overflow: ellipsis; }}
@container (max-width: 440px) {{ .tbl table {{ font-size: .75rem; }} .tbl th {{ font-size: .68rem; }} .tbl th, .tbl td {{ padding: 5px 4px; }}
  .tbl td:first-child {{ max-width: 135px !important; }} }}
/* Ranking: name, bar, value, note */
.rank {{ display: grid; grid-template-columns: minmax(0, 1.7fr) minmax(30px, 1fr) auto 46px; gap: 7px 12px; align-items: center; font-size: .86rem; color: {TEXT}; }}
.rank span {{ overflow: hidden; text-overflow: ellipsis; white-space: nowrap; line-height: 1.9; }}
.rank i {{ height: 4px; border-radius: 2px; background: {GREY}; }} .rank i.first {{ background: {GREEN}; }}
.rank em {{ font-style: normal; text-align: right; }} .rank .h, .rank em.m {{ color: {MUTED}; }} .rank .h {{ font-size: .75rem; }}
.empty {{ color: {MUTED}; padding: 24px 0; }}
/* Marketing: steps from visit to order, legend, list of figures */
.steps {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 22px; }}
.steps .l {{ font-size: .84rem; color: {MUTED}; }}
.steps .c {{ font-size: 1.4rem; color: {TEXT}; }} .steps .c span {{ font-size: .84rem; color: {MUTED}; margin-left: 8px; }}
.steps .bar {{ height: 4px; border-radius: 2px; background: {LINE}; margin-top: 4px; }} .steps i {{ display: block; height: 4px; border-radius: 2px; }}
.key {{ font-size: .75rem; color: {MUTED}; }} .key i {{ display: inline-block; width: 8px; height: 8px; border-radius: 2px; margin: 0 6px 0 16px; }}
.key i:first-child {{ margin-left: 0; }} .key i.dot {{ width: 14px; height: 0; border-top: 1px dotted {SLATE}; border-radius: 0; vertical-align: middle; }}
.facts div {{ display: flex; justify-content: space-between; font-size: .86rem; color: {TEXT}; padding: 5px 0; border-bottom: 1px solid {LINE}; }}
.facts div span:first-child {{ color: {MUTED}; }} .facts div:last-child {{ border: 0; }} .facts div:last-child span:last-child {{ color: {GREEN}; }}
[data-testid="stSidebar"] {{ border-right: 1px solid {LINE}; }}
[data-testid="stSidebarNavLink"][aria-current="page"] {{ background: {RAISED}; box-shadow: inset 2px 0 0 {GREEN}; }}
[data-testid="stSidebarNav"]::before {{ content: "LUANDLA"; display: block; padding: 0 1.2rem 1rem; font-size: 1.05rem;
  font-weight: 500; letter-spacing: .2em; color: {DEEP}; }}
/* Question bar */
[data-testid="stChatInput"] {{ border: 1px solid {DEEP}; border-radius: 22px; }}
[data-testid="stChatInput"] > div {{ border: 0; border-radius: 22px; }}
/* The answers stay in view while the dashboard scrolls */
[data-testid="stColumn"]:has(.st-key-chat) {{ position: sticky; top: 3.6rem; align-self: flex-start; }}
.st-key-chat {{ max-height: calc(100vh - 250px); overflow-y: auto; flex-wrap: nowrap; {SURFACE}; padding: 16px 18px; }}
.st-key-chat table {{ font-size: .82rem; }}
.question {{ background: {RAISED}; color: {TEXT}; border-radius: 8px; padding: 7px 12px; font-size: .9rem; }}
.agent {{ min-height: 125px; font-size: .9rem; }}
.badge {{ font-size: .72rem; font-weight: 600; border-radius: 10px; padding: 2px 9px; background: {LINE}; color: {MUTED}; margin-left: 8px; vertical-align: middle; }}
.badge.on {{ background: {GREEN}; color: {PAGE}; }}
</style>"""


# ---------- numbers ----------


def num(value, decimals: int = 0) -> str:
    """1234.5 → 1.234,5; no value → –"""
    if value is None or pd.isna(value):
        return "–"
    value = round(float(value), decimals) + 0.0  # + 0.0 turns -0.0 into 0.0
    return f"{value:,.{decimals}f}".translate(str.maketrans(",.", ".,"))


def eur(value, decimals: int = 0) -> str:
    text = num(value, decimals)
    return text if text == "–" else f"{text} €"


def pct(value, decimals: int = 1) -> str:
    return "–" if value is None or pd.isna(value) else f"{num(value * 100, decimals)}%"


def change(new, old) -> str:
    """+41%; empty when there is nothing to compare with."""
    if not old or pd.isna(old) or old < 0:
        return ""
    return f"{(new / old - 1) * 100:+.0f}%"


def month_label(day: pd.Timestamp) -> str:
    return f"{MONTHS[day.month - 1]} {day:%y}"


def plural(n: int, word: str) -> str:
    return f"{num(n)} {word}{'' if n == 1 else 's'}"


# ---------- page parts ----------

DASHBOARDS = ["Overview", "Products", "Marketing", "Customers", "Purchasing"]


def chat_open() -> bool:
    return st.session_state.get("chat_open", False)


def row(widths: list[float]) -> list:
    """Three panels next to each other; with the chat open the first one gets a full row."""
    if chat_open() and len(widths) == 3:
        return [st.container(), *st.columns(2)]
    return st.columns(widths)


def tabs(box):
    box.segmented_control(
        "Dashboard", DASHBOARDS, key="dashboard", required=True, label_visibility="collapsed"
    )


def header_today(title: str, subtitle, day: str, name: str, options: list[str]):
    """Header of a page that shows today's state: tabs and one filter. `subtitle` is a function of the filter."""
    # Streamlit forgets filters that are not on the page: keep them for the way back
    for key in ("year", "quarter", "month"):
        if key in st.session_state:
            st.session_state[key] = st.session_state[key]
    with st.container(key="header"):
        cols = st.columns([3, 1.2] if chat_open() else [8, 1.2], vertical_alignment="bottom")
        tabs(cols[0])
        choice = cols[1].selectbox(name, ["All", *options], key=name.lower())
        choice = None if choice == "All" else choice
        st.html(f"<div class='sub'>{escape(subtitle(choice))}</div>")
    st.session_state["screen"] = f"{title}, state of {day}, {name.lower()} {choice or 'all'}"
    return choice


def header(title: str, subtitle, as_of: pd.Timestamp, fourth: str, options: list[str]):
    """Tabs and four filters in one row, a summary below. `subtitle` is a function of (period, fourth filter);
    `title` tells the agent which dashboard is open."""
    with st.container(key="header"):
        if chat_open():
            cols = [st.container(), *st.columns([1, 1, 1, 1.3])]
        else:
            cols = st.columns([5, 1, 1, 1, 1.2], vertical_alignment="bottom")
        tabs(cols[0])
        years = ["All", *range(as_of.year, 2024, -1)]
        st.session_state.setdefault("year", as_of.year)
        year = cols[1].selectbox("Year", years, key="year")
        quarter = cols[2].selectbox("Quarter", ["All", "Q1", "Q2", "Q3", "Q4"], key="quarter")
        q = None if quarter == "All" else int(quarter[1])
        months = MONTHS if q is None else MONTHS[(q - 1) * 3 : q * 3]
        if st.session_state.get("month") not in months:
            st.session_state["month"] = "All"
        month = cols[3].selectbox("Month", ["All", *months], key="month")
        choice = cols[4].selectbox(fourth, ["All", *options], key=fourth.lower())
        period = Period(
            as_of,
            None if year == "All" else year,
            q,
            None if month == "All" else MONTHS.index(month) + 1,
        )
        choice = None if choice == "All" else choice
        st.html(f"<div class='sub'>{escape(subtitle(period, choice))}</div>")
    # What the owner sees now: the agent gets it together with a question
    st.session_state["screen"] = (
        f"{title}, period {period.label}, {fourth.lower()} {choice or 'all'}"
    )
    return period, choice


def kpis(cards: list[tuple[str, str, str]]):
    """Six cards (label, value, note); the first two are the main ones."""
    html = "".join(
        f"<div class='kpi{' main' if i < 2 else ''}'><div class='l'>{escape(label)}</div>"
        f"<div class='v'>{escape(value)}</div><div class='n'>{escape(note)}</div></div>"
        for i, (label, value, note) in enumerate(cards)
    )
    st.html(f"<div class='kpibox'><div class='kpis'>{html}</div></div>")


def tiles(box, cards: list[tuple[str, str, str]], warn: bool):
    """Key figures next to the large chart; the first one is wide, `warn` marks it."""
    html = "".join(
        f"<div class='kpi{' main' if i == 0 else ''}{' warn' if warn and i == 0 else ''}'><div class='l'>{escape(label)}</div>"
        f"<div class='v{' bad' if warn and i == 0 else ''}'>{escape(value)}</div><div class='n'>{escape(note)}</div></div>"
        for i, (label, value, note) in enumerate(cards)
    )
    box.html(f"<div class='tiles'>{html}</div>")


def ranking(box, heads: tuple[str, str, str], rows: list[tuple[str, float, str]]):
    """Name, bar, amount in EUR and a short note per row; the first row is in focus."""
    if not rows:
        return empty(box)
    top = max(value for _, value, _ in rows)
    html = f"<span class='h'>{heads[0]}</span><b></b><em class='h'>{heads[1]}</em><em class='h'>{heads[2]}</em>"
    for i, (name, value, note) in enumerate(rows):
        html += (
            f"<span title='{escape(name)}'>{escape(name)}</span>"
            f"<i class='{'first' if i == 0 else ''}' style='width:{value / top * 100:.0f}%'></i>"
            f"<em>{eur(value)}</em><em class='m'>{escape(note)}</em>"
        )
    box.html(f"<div class='rank'>{html}</div>")


def facts(box, items: list[tuple[str, str]], warn: bool):
    """Name and value per line; the last line is the result, `warn` marks it as a loss."""
    html = ""
    for i, (name, value) in enumerate(items):
        bad = " class='bad'" if warn and i == len(items) - 1 else ""
        html += f"<div><span>{escape(name)}</span><span{bad}>{escape(value)}</span></div>"
    box.html(f"<div class='facts'>{html}</div>")


def panel(name: str, title: str, subtitle: str, height: int):
    box = st.container(key=f"panel_{name}", height=height, border=False)
    box.html(f"<div class='ptitle'>{escape(title)}</div><div class='psub'>{escape(subtitle)}</div>")
    return box


def empty(box, text: str = "No data in this period."):
    box.html(f"<div class='empty'>{escape(text)}</div>")


def table(
    box, df: pd.DataFrame, columns: dict, height: int, bar: str | None = None, first: int = 270
):
    """columns: {column: (heading, format function)}; `bar` draws a data bar behind one column, `first` is the
    largest width of the first column in pixels."""
    if df.empty:
        return empty(box)
    top = df[bar].max() if bar else 0
    head = "".join(f"<th>{escape(h)}</th>" for h, _ in columns.values())
    rows = []
    for _, row in df.iterrows():
        cells = []
        for col, (_, fmt) in columns.items():
            text, style = escape(str(fmt(row[col]))), ""
            if col == bar and top > 0:
                width = max(row[col], 0) / top * 100
                style = f" style='background:linear-gradient(90deg,rgba(31,138,98,.16) {width:.0f}%,transparent {width:.0f}%)'"
            if not cells:
                style = f" style='max-width:{first}px'"
            cells.append(f"<td{style} title='{text}'>{text}</td>")
        rows.append(f"<tr>{''.join(cells)}</tr>")
    box.html(
        f"<div class='tbl{' dense' if len(columns) > 7 else ''}' style='max-height:{height}px'><table><thead><tr>{head}</tr></thead>"
        f"<tbody>{''.join(rows)}</tbody></table></div>"
    )


# ---------- charts ----------


def figure(height: int, **layout) -> go.Figure:
    fig = go.Figure()
    fig.update_layout(
        barcornerradius=7,
        height=height,
        margin={"l": 0, "r": 0, "t": 24, "b": 0},
        paper_bgcolor=CLEAR,
        plot_bgcolor=CLEAR,
        separators=",.",
        font={"family": SANS, "size": 11, "color": TEXT},
        showlegend=False,
        bargap=0.62,
        hoverlabel={"bgcolor": DEEP, "bordercolor": GREEN, "font": {"color": "white"}},
        legend={"orientation": "h", "y": 1.12, "x": 0, "traceorder": "normal"},
    )
    fig.update_xaxes(
        automargin=True, showgrid=False, zeroline=False, tickfont={"color": MUTED}, fixedrange=True
    )
    fig.update_yaxes(visible=False, fixedrange=True)
    fig.update_layout(**layout)
    return fig


def show(box, fig: go.Figure, key: str):
    box.plotly_chart(fig, key=key, theme=None, config={"displayModeBar": False})


def bars(box, labels, values, fmt, key: str, height: int):
    """Horizontal bars, largest on top and in green."""
    if not len(values):
        return empty(box)
    fig = figure(height, margin={"l": 0, "r": 60, "t": 8, "b": 0})
    fig.add_bar(
        x=list(values),
        y=list(labels),
        orientation="h",
        marker_color=[GREEN] + [GREY] * (len(values) - 1),
        text=[fmt(v) for v in values],
        textposition="outside",
        cliponaxis=False,
        hoverinfo="skip",
    )
    fig.update_xaxes(visible=False)
    fig.update_yaxes(
        automargin=True,
        visible=True,
        autorange="reversed",
        ticksuffix="  ",
        tickfont={"color": MUTED},
    )
    show(box, fig, key)


def stacked(fig: go.Figure, x: list, parts: list[tuple], hover):
    """Stacked columns in which every block has round corners. `parts`: (name, values, colour), bottom first."""
    # Plotly only rounds the end of a stack, so each block gets its own start and nothing is stacked
    up, down = [0.0] * len(x), [0.0] * len(x)
    for name, values, color in parts:
        values = [float(v) for v in values]
        base = [u if v >= 0 else d for v, u, d in zip(values, up, down, strict=True)]
        fig.add_bar(
            x=x,
            y=values,
            base=base,
            name=name,
            marker={"color": color, "line": {"color": CARD, "width": 2}},
            hovertext=[f"{label}: {hover(v)} {name}" for label, v in zip(x, values, strict=True)],
            hoverinfo="text",
        )
        up = [u + max(v, 0) for u, v in zip(up, values, strict=True)]
        down = [d + min(v, 0) for d, v in zip(down, values, strict=True)]
    # Hiding a part would leave a hole
    fig.update_layout(barmode="overlay", legend={"itemclick": False, "itemdoubleclick": False})


def customers_chart(box, df: pd.DataFrame, key: str, height: int):
    x = [month_label(m).replace(" ", "<br>") for m in df["month"]]
    fig = figure(height, showlegend=True)
    colors = [
        ("Inactive", GREY),
        ("Other active", PALE),
        ("Returning", GOLD),
        ("New", GREEN),
    ]
    stacked(fig, x, [(name, df[name], color) for name, color in colors], num)
    fig.add_scatter(
        x=x,
        y=df["Total"],
        mode="text",
        text=df["Total"],
        textposition="top center",
        showlegend=False,
        hoverinfo="skip",
    )
    fig.update_yaxes(range=[0, max(df["Total"].max(), 1) * 1.15])
    show(box, fig, key)
