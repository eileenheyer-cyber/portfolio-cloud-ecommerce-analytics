"""LUANDLA agents and dashboard. Start: cd app && .venv/bin/streamlit run streamlit_app.py"""

import json
import logging
import os
from pathlib import Path

import mssql_python
import streamlit as st

import ui
from data import load_mart
from metrics import Shop

logging.basicConfig(level=logging.WARNING, format="%(asctime)s %(name)s %(message)s")
logging.getLogger("luandla").setLevel(logging.INFO)

st.set_page_config(
    page_title="LUANDLA",
    page_icon=":material/monitoring:",
    layout="wide",
    initial_sidebar_state=200,
)
st.html(ui.CSS)

# Streamlit forgets a widget when its page is left; writing it back keeps it for all pages
for key in ("year", "quarter", "month", "channel", "category", "dashboard", "model"):
    if key in st.session_state:
        st.session_state[key] = st.session_state[key]

# Pages that exist only on this computer; the list is not in the repository. A private page with the title of
# a public one takes its place, all others get their own section
PRIVATE = Path(os.getenv("PRIVATE_PAGES", Path(__file__).parents[1] / "private" / "pages.json"))
private_pages = {
    p["title"]: st.Page(p["path"], title=p["title"], icon=p["icon"])
    for p in (json.loads(PRIVATE.read_text(encoding="utf-8")) if PRIVATE.exists() else [])
    if Path(p["path"]).exists()
}

sections = {
    "": [st.Page("views/home.py", title="Home", icon=":material/home:")],
    "Agents": [
        st.Page(
            "views/analytics.py",
            title="Analytics agent",
            icon=":material/monitoring:",
            default=True,
        ),
        st.Page("views/price.py", title="Price agent", icon=":material/sell:"),
        st.Page("views/marketing_agent.py", title="Marketing agent", icon=":material/campaign:"),
        st.Page("views/trend.py", title="Trend agent", icon=":material/trending_up:"),
    ],
    "Notes": [st.Page("views/business_log.py", title="Business log", icon=":material/edit_note:")],
}
public_titles = {p.title for pages in sections.values() for p in pages}
sections = {
    name: [private_pages.get(p.title, p) for p in pages] for name, pages in sections.items()
}
own_section = [p for title, p in private_pages.items() if title not in public_titles]
if own_section:
    sections["Private"] = own_section
st.session_state["replaced"] = {t: p for t, p in private_pages.items() if t in public_titles}
page = st.navigation(sections)

try:
    st.session_state["shop"] = Shop(load_mart())
except mssql_python.Error as error:
    st.error(
        "The database cannot be reached. Check that you are signed in (`az login`) and that your "
        "IP address is in the SQL firewall, then reload the page."
    )
    st.code(str(error))
    st.stop()

st.sidebar.caption(f"Data as of {st.session_state['shop'].as_of:%d.%m.%Y}. All amounts net of VAT.")
page.run()
