"""LUANDLA agents and dashboard. Start: cd app && .venv/bin/streamlit run streamlit_app.py"""

import json
import logging
import os
from pathlib import Path

import mssql_python
import streamlit as st

import ui
from data import explain, load_mart, load_new_data
from metrics import Shop

logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(name)s %(message)s")
logging.getLogger("luandla").setLevel(logging.INFO)

st.set_page_config(
    page_title="LUANDLA",
    page_icon=":material/monitoring:",
    layout="wide",
)
st.html(ui.CSS)
st.logo(ui.LOGO, size="large")

# Streamlit forgets a widget when its page is left; writing it back keeps it for all pages
for key in ("year", "quarter", "month", "channel", "category", "dashboard", "model"):
    if key in st.session_state:
        st.session_state[key] = st.session_state[key]


def short(title: str) -> str:
    """Name in the menu at the top."""
    return title.removesuffix(" agent")


# Pages that exist only on this computer; the list is not in the repository. A private page with the title of
# a public one takes its place, all others come after the public ones
PRIVATE = Path(os.getenv("PRIVATE_PAGES", Path(__file__).parents[1] / "private" / "pages.json"))
entries = json.loads(PRIVATE.read_text(encoding="utf-8")) if PRIVATE.exists() else []
entries = {p["title"]: p for p in entries if Path(p["path"]).exists()}
private_pages = {title: st.Page(p["path"], title=short(title)) for title, p in entries.items()}

views = {
    "Home": "home.py",
    "Analytics agent": "analytics.py",
    "Price agent": "price.py",
    "Marketing agent": "marketing_agent.py",
    "Market search agent": "market_search.py",
    "Business log": "business_log.py",
}
public = {
    title: st.Page(f"views/{file}", title=short(title), default=title == "Analytics agent")
    for title, file in views.items()
    if title not in private_pages
}
# Agents first, then the notes, then everything private
extra = {t: p for t, p in private_pages.items() if t not in views}
agents = [t for t in extra if entries[t].get("section") == "Agents"]
order = [*list(views)[:-1], *agents, "Business log", *(t for t in extra if t not in agents)]
st.session_state["replaced"] = {t: p for t, p in private_pages.items() if t in views}
page = st.navigation([private_pages.get(t) or public[t] for t in order], position="top")

try:
    st.session_state["shop"] = Shop(load_mart())
except mssql_python.Error as error:
    st.error(explain(error))
    with st.expander("Details"):
        st.code(str(error))
    st.stop()

if problem := st.session_state.get("data_problem"):
    st.warning(f"You see the last saved data. {problem}")
page.run()

with st.container(key="footer", horizontal=True, vertical_alignment="center"):
    as_of = st.session_state["shop"].as_of
    st.caption(f"Data as of {as_of:%d.%m.%Y}. All amounts net of VAT.", width="content")
    if st.button("Load new data", help="New data comes on Sundays by itself.", type="tertiary"):
        try:
            with st.spinner("Asking the database. This can take a minute …"):
                load_new_data()
            st.rerun()
        except mssql_python.Error as error:
            st.warning(explain(error))
