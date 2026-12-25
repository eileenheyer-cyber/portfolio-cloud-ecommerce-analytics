"""Analytics agent: the dashboards, a question bar and the answers next to them."""

from html import escape

import streamlit as st

import agent
import ui
from views import customers, marketing, overview, products, purchasing

DASHBOARDS = {
    "Overview": overview.render,
    "Products": products.render,
    "Marketing": marketing.render,
    "Customers": customers.render,
    "Purchasing": purchasing.render,
}
SUGGESTIONS = {
    "Overview": ["Why is the margin so low?", "What changed compared with last month?"],
    "Products": ["Which products lose money, and why?", "What did not sell, and what should I do?"],
    "Marketing": ["Did the Google Ads pay off?", "Where do we lose visitors before the order?"],
    "Customers": ["Which channel brings the best customers?", "Who comes back, and who does not?"],
    "Purchasing": ["What should I reorder now?", "Which stock should I sell off?"],
}
SETUP = """**The agent is not connected yet.** It needs a Claude API account with prepaid credit:

1. Create an account and a key at [platform.claude.com](https://platform.claude.com)
2. Add the line `ANTHROPIC_API_KEY=...` to the file `.env` in the project folder
3. Ask your question again"""

shop = st.session_state["shop"]


def plain(text: str) -> str:
    """Markdown without formulas and pictures: $ would start a formula."""
    return text.replace("$", r"\$").replace("![", "[")


def start_over():
    st.session_state.pop("chat", None)


def show_numbers(turn: dict):
    if turn["tools"]:
        with st.expander(f"Numbers used ({len(turn['tools'])})"):
            for call in turn["tools"]:
                details = ", ".join(str(v) for v in call["input"].values() if v)
                st.caption(
                    f"**{agent.LABELS[call['name']]}**" + (f": {plain(details)}" if details else "")
                )
                st.json(call["result"], expanded=False)
    st.caption(f"About {ui.num(turn['cost'] * 100, 1)} US cents")


def answer(chat: dict, question: str):
    """Shows the new question, the steps of the agent and the answer while it is written."""
    st.html(f"<div class='question'>{escape(question)}</div>")
    status = st.status("Thinking …")
    text = st.empty()

    def on_tool(label):
        text.empty()
        status.update(label=f"Reading: {label}")
        status.write(label)

    try:
        turn = agent.ask(
            shop,
            chat,
            question,
            st.session_state["screen"],
            on_text=lambda t: text.markdown(plain(t)),
            on_tool=on_tool,
        )
    except agent.NotConnected:
        status.update(label="Not connected", state="error")
        text.markdown(SETUP)
    except agent.AgentError as error:
        status.update(label="No answer", state="error")
        text.warning(str(error))
    else:
        status.update(label="Done", state="complete")
        text.markdown(plain(turn["answer"]))
        show_numbers(turn)


# ---------- question bar, always at the bottom ----------
if st.session_state.get("dashboard") not in DASHBOARDS:
    st.session_state["dashboard"] = "Overview"
name = st.session_state["dashboard"]

with st.bottom:
    columns = st.columns([1.2, 1.4, 2], vertical_alignment="center")
    asked = None
    for column, suggestion in zip(columns[:2], SUGGESTIONS[name], strict=True):
        if column.button(suggestion, key=f"suggest_{suggestion}", width="stretch"):
            asked = suggestion
    question = st.chat_input("Ask a question about your shop …", max_chars=2000) or asked
if question:
    st.session_state["chat_open"] = True

# ---------- dashboard, with the answers next to it ----------
if ui.chat_open():
    left, right = st.columns([2.1, 1])
else:
    left, right = st.container(), None

with left:
    DASHBOARDS[name](shop)

if right:
    with right, st.container(key="chat"):
        top = st.columns([1.8, 1.3, 0.9], vertical_alignment="center")
        top[0].html("<div class='ptitle'>Analytics agent</div>")
        top[1].button("New", help="Start a new conversation", on_click=start_over)
        if top[2].button("", icon=":material/close:", help="Close the answers"):
            st.session_state["chat_open"] = False
            st.rerun()
        # A conversation stays with one model, so another model starts a new one
        model = st.selectbox(
            "Model",
            list(agent.MODELS),
            format_func=agent.MODELS.get,
            key="model",
            on_change=start_over,
        )

        if "chat" not in st.session_state:
            st.session_state["chat"] = agent.new_chat(shop, model)
        chat = st.session_state["chat"]
        # Newest question on top: no scrolling next to the long dashboard
        if question:
            earlier = list(chat["turns"])
            answer(chat, question)
        else:
            earlier = chat["turns"]
            if not earlier:
                st.caption("Ask a question at the bottom of the page.")
        for turn in reversed(earlier):
            st.divider()
            st.html(f"<div class='question'>{escape(turn['question'])}</div>")
            st.markdown(plain(turn["answer"]))
            show_numbers(turn)
