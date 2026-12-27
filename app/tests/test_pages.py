"""Every page must open for every kind of selection, also without any data."""

import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import agent
import data

APP = str(Path(__file__).parents[1] / "streamlit_app.py")
DASHBOARDS = ["Overview", "Products", "Marketing", "Customers", "Purchasing"]
SELECTIONS = [
    {},
    {"year": "All"},
    {"year": 2025},
    {"month": "Nov"},
    {"brand": "C"},
    {"quarter": "Q2"},
    {"channel": "Paid Search", "category": "Kitchen"},
    {"year": 2025, "month": "Jan", "channel": "Unassigned", "category": "Scents"},
]


@pytest.fixture
def app(mart, monkeypatch):
    monkeypatch.setattr(data, "load_mart", lambda: mart)
    monkeypatch.setenv("PRIVATE_PAGES", "/does/not/exist")  # only the public pages
    return AppTest.from_file(APP, default_timeout=30)


def html(app):
    return "".join(e.proto.body for e in app.get("html"))


@pytest.mark.parametrize("dashboard", DASHBOARDS)
@pytest.mark.parametrize("selection", [*SELECTIONS, {"chat_open": True}], ids=str)
def test_dashboard_opens(app, dashboard, selection):
    for key, value in {**selection, "dashboard": dashboard}.items():
        app.session_state[key] = value
    app.run()
    assert not app.exception
    assert not app.error
    assert app.session_state["screen"].startswith(
        dashboard.replace("Overview", "Executive Overview")
    )


@pytest.mark.parametrize(
    "page", ["home", "price", "marketing_agent", "market_search", "business_log"]
)
def test_other_pages_open(app, page):
    app.run()
    app.switch_page(f"views/{page}.py").run()
    assert not app.exception


def test_private_page_takes_the_place_of_a_public_one(app, monkeypatch, tmp_path):
    pages = []
    for title, name in (("Price agent", "one.py"), ("Something else", "two.py")):
        (tmp_path / name).write_text("import streamlit as st\nst.html('own page')")
        pages.append({"path": str(tmp_path / name), "title": title, "icon": ":material/sell:"})
    (tmp_path / "pages.json").write_text(json.dumps(pages))
    monkeypatch.setenv("PRIVATE_PAGES", str(tmp_path / "pages.json"))
    app.run()
    app.switch_page("views/home.py").run()
    assert not app.exception
    assert html(app).count("badge on") == 2


def test_purchasing_without_stock_data(app, mart):
    mart["fact_stock_daily"] = mart["fact_stock_daily"].iloc[:0]
    app.session_state["dashboard"] = "Purchasing"
    app.run()
    assert not app.exception
    assert "No stock data yet" in html(app)


def test_filters_survive_a_visit_to_purchasing(app):
    app.session_state["month"] = "Nov"
    app.run()
    for dashboard in ("Purchasing", "Products"):
        app.session_state["dashboard"] = dashboard
        app.run()
    assert app.session_state["month"] == "Nov"


def test_product_names_are_escaped(app):
    app.session_state["dashboard"] = "Products"
    app.run()
    assert "Pot &lt;b&gt;" in html(app)
    assert "Pot <b>" not in html(app)


def test_question_opens_the_answer(app, monkeypatch):
    def fake(shop, chat, question, screen, on_text, on_tool, client=None):
        on_tool("Sales figures")
        turn = {
            "question": question,
            "screen": screen,
            "answer": "It costs $5 and $6.",
            "cost": 0.01,
            "tools": [],
        }
        chat["turns"].append(turn)
        return turn

    monkeypatch.setattr(agent, "ask", fake)
    app.run()
    app.chat_input[0].set_value("Why <i>?").run()
    assert not app.exception
    assert any(r"\$5" in m.value for m in app.markdown)
    assert "Why &lt;i&gt;?" in html(app)
    app.run()  # the answer is still there after another click
    assert any(r"\$5" in m.value for m in app.markdown)


def test_missing_sign_in_shows_the_setup(app, monkeypatch):
    def fake(*args, **kwargs):
        raise agent.NotConnected("no key")

    monkeypatch.setattr(agent, "ask", fake)
    app.run()
    app.button(key="suggest_Why is the margin so low?").click().run()
    assert not app.exception
    assert any("not connected yet" in m.value for m in app.markdown)


def test_private_page_in_the_agents_section(app, monkeypatch, tmp_path):
    (tmp_path / "own.py").write_text("import streamlit as st\nst.html('own page')")
    entry = {"path": str(tmp_path / "own.py"), "title": "Own", "icon": ":material/sell:"}
    (tmp_path / "pages.json").write_text(json.dumps([{**entry, "section": "Agents"}]))
    monkeypatch.setenv("PRIVATE_PAGES", str(tmp_path / "pages.json"))
    app.run()
    app.switch_page(str(tmp_path / "own.py")).run()
    assert not app.exception
    assert "own page" in html(app)
