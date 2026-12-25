"""Look of the dashboard: colours, German number format, cards, tables and chart defaults."""

from html import escape

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from metrics import MONTHS, Period

GREEN, DEEP, PALE, TINT = "#73A48A", "#3A5F4B", "#D1E2D8", "#EDF4F0"
GREY, SLATE, DARK = "#B8C0CA", "#5C6670", "#222A33"
WARNING, GOLD, MUTED = "#B5461F", "#D9A441", "#5F6873"
SERIF = "'Times New Roman', Times, serif"
SANS = "'Segoe UI', -apple-system, 'Helvetica Neue', Arial, sans-serif"

CSS = f"""<style>
.stMainBlockContainer {{ padding: 3.6rem 1.4rem 2rem; max-width: 1700px; }}
[data-testid="stVerticalBlock"] {{ gap: .8rem; }}
.st-key-header {{ background: {DARK}; padding: 14px 22px; border-radius: 4px; }}
.st-key-header h1 {{ color: #fff; font-size: 1.75rem; font-weight: 600; margin: 0; padding: 0; }}
.st-key-header p.sub {{ color: #DDE2E8; font-size: 1.05rem; margin: 6px 0 0; }}
.st-key-header [data-testid="stSelectbox"] {{ background: #fff; border-radius: 8px; padding: 6px 10px 10px; }}
.st-key-header [data-testid="stSelectbox"] label p {{ font-family: {SERIF}; color: {MUTED}; font-size: .95rem; }}
[class*="st-key-panel"] {{ background: #fff; border-radius: 8px; border: 1px solid #DCE1E7; padding: 14px 18px; }}
.ptitle {{ font-family: {SERIF}; font-size: 1.18rem; color: {DARK}; line-height: 1.3; }}
.psub {{ font-size: .86rem; color: {MUTED}; margin-top: 2px; }}
.kpibox {{ container-type: inline-size; }}
.kpis {{ display: grid; grid-template-columns: 1.5fr 1.5fr 1fr 1fr 1fr 1fr; gap: 14px; }}
.kpi {{ background: #fff; border: 1px solid #DCE1E7; border-radius: 8px; padding: 12px 16px; min-width: 0; }}
.kpi .l {{ font-family: {SERIF}; font-size: 1.02rem; color: {MUTED}; }}
.kpi .v {{ font-family: {SERIF}; font-size: 1.85rem; color: {DARK}; margin: 14px 0 2px; white-space: nowrap; }}
.kpi .n {{ font-size: .86rem; color: {MUTED}; }}
.kpi.main {{ background: {TINT}; border-color: {GREEN}; box-shadow: inset 8px 0 0 -2px {GREEN}; padding-left: 24px; }}
.kpi.main .l {{ color: {DARK}; font-size: 1.12rem; }}
.kpi.main .v {{ font-size: 2.5rem; margin-top: 4px; }}
.todo {{ background: {TINT}; border-left: 5px solid {GREEN}; border-radius: 8px; padding: 8px 12px; margin-bottom: 9px; }}
.todo b {{ font-family: {SERIF}; font-weight: 400; color: {DEEP}; font-size: 1.02rem; display: block; }}
.todo span {{ font-size: .92rem; color: {DARK}; line-height: 1.35; display: block; }}
.tbl {{ overflow: auto; }}
.tbl table {{ width: 100%; border-collapse: collapse; font-size: .84rem; }}
.tbl.dense table {{ font-size: .78rem; }} .tbl.dense th, .tbl.dense td {{ padding: 4px 5px; }}
.tbl th {{ position: sticky; top: 0; background: #fff; z-index: 1; color: {MUTED}; font-weight: 400; text-align: right;
  padding: 4px 8px; border-bottom: 1px solid #444; white-space: nowrap; }}
.tbl td {{ text-align: right; padding: 3px 8px; border-bottom: 1px solid #E8EBEF; white-space: nowrap; color: {DARK}; }}
.tbl th:first-child, .tbl td:first-child {{ text-align: left; }}
.tbl td:first-child {{ overflow: hidden; text-overflow: ellipsis; border-right: 1px solid #444; }}
.empty {{ color: {MUTED}; padding: 24px 0; }}
.fun {{ font-family: {SERIF}; margin-bottom: 8px; }}
.fun .r {{ display: flex; justify-content: space-between; font-size: 1rem; margin-bottom: 4px; }}
.fun .b {{ height: 34px; margin: 0 auto; display: flex; align-items: center; justify-content: center; font-size: .95rem; }}
@container (max-width: 1050px) {{ .kpis {{ grid-template-columns: 1fr 1fr 1fr; }} .kpi.main .v {{ font-size: 1.85rem; margin-top: 14px; }} }}
@container (max-width: 520px) {{ .kpis {{ grid-template-columns: 1fr 1fr; }} }}
[data-testid="stSidebar"] {{ background: #fff; }}
[data-testid="stSidebarNav"]::before {{ content: "LUANDLA"; display: block; padding: 0 1.2rem 1rem; font-size: 1.25rem;
  font-weight: 600; letter-spacing: .08em; color: {DARK}; }}
/* The answers stay in view while the dashboard scrolls */
[data-testid="stColumn"]:has(.st-key-chat) {{ position: sticky; top: 3.6rem; align-self: flex-start; }}
.st-key-chat {{ max-height: calc(100vh - 250px); overflow-y: auto; flex-wrap: nowrap; background: #fff; border-radius: 8px; border: 1px solid #DCE1E7; padding: 14px 18px; }}
.st-key-chat table {{ font-size: .82rem; }}
.question {{ background: {DARK}; color: #fff; border-radius: 8px; padding: 8px 12px; font-size: .95rem; }}
.agent {{ background: #fff; border: 1px solid #DCE1E7; border-radius: 8px; padding: 14px 18px; min-height: 150px; }}
.badge {{ font-size: .75rem; border-radius: 10px; padding: 2px 9px; background: #E8EBEF; color: {MUTED}; margin-left: 8px; font-family: {SANS}; }}
.badge.on {{ background: {GREEN}; color: #fff; }}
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


def chat_open() -> bool:
    return st.session_state.get("chat_open", False)


def row(widths: list[float]) -> list:
    """Three panels next to each other; with the chat open the first one gets a full row."""
    if chat_open() and len(widths) == 3:
        return [st.container(), *st.columns(2)]
    return st.columns(widths)


def header(title: str, subtitle, as_of: pd.Timestamp, fourth: str, options: list[str]):
    """Dark title bar with four filters. `subtitle` is a function of (period, fourth filter)."""
    with st.container(key="header"):
        if chat_open():
            cols = [st.container(), *st.columns([1, 1, 1, 1.3])]
        else:
            cols = st.columns([5, 1, 1, 1, 1.2], vertical_alignment="center")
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
        cols[0].html(
            f"<h1>{escape(title)}</h1><p class='sub'>{escape(subtitle(period, choice))}</p>"
        )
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


def panel(name: str, title: str, subtitle: str, height: int):
    box = st.container(key=f"panel_{name}", height=height, border=False)
    box.html(f"<div class='ptitle'>{escape(title)}</div><div class='psub'>{escape(subtitle)}</div>")
    return box


def todo(box, items: list[tuple[str, str]]):
    if not items:
        return empty(box, "Nothing stands out in this period.")
    box.html(
        "".join(
            f"<div class='todo'><b>{escape(head)}</b><span>{escape(text)}</span></div>"
            for head, text in items
        )
    )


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
                style = f" style='background:linear-gradient(90deg,#BCD4C7 {width:.0f}%,transparent {width:.0f}%)'"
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
        height=height,
        margin={"l": 0, "r": 0, "t": 24, "b": 0},
        paper_bgcolor="white",
        plot_bgcolor="white",
        separators=",.",
        font={"family": SANS, "size": 13, "color": DARK},
        showlegend=False,
        bargap=0.45,
        hoverlabel={"bgcolor": "white"},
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


def customers_chart(box, df: pd.DataFrame, key: str, height: int):
    x = [month_label(m).replace(" ", "<br>") for m in df["month"]]
    fig = figure(height, barmode="stack", showlegend=True, bargap=0.5)
    for name, color in [
        ("Inactive", GREY),
        ("Other active", PALE),
        ("Returning", GOLD),
        ("New", GREEN),
    ]:
        fig.add_bar(
            x=x,
            y=df[name],
            name=name,
            marker={"color": color, "line": {"color": "white", "width": 2}},
            hovertemplate=f"%{{x}}: %{{y}} {name.lower()}<extra></extra>",
        )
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
