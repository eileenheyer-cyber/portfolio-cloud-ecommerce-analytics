"""Page of an agent that is not built yet: what it will do and what is still missing."""

import streamlit as st

import ui


def show(title: str, job: str, questions: list[str], ready: list[str], missing: list[str]):
    st.html(
        f"<div class='ptitle' style='font-size:1.7rem'>{title}<span class='badge'>planned</span></div>"
    )
    st.markdown(job)
    left, middle, right = st.columns(3)
    for column, key, head, lines in [
        (left, "ask", "What you can ask", questions),
        (middle, "ready", "Data it can use already", ready),
        (right, "missing", "Still missing", missing),
    ]:
        with column:
            box = ui.panel(key, head, "", 260)
            box.markdown("\n".join(f"- {line}" for line in lines))
    st.caption(
        "Until then, the Analytics agent answers questions on these topics from the dashboard data."
    )
