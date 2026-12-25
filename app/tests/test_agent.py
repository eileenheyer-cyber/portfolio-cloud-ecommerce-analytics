"""The agent with a simulated Claude: no key, no internet, no cost."""

import json
from types import SimpleNamespace as NS

import pytest

import agent
from metrics import Shop

YEAR = {"start_date": "2026-01-01", "end_date": "2026-12-31"}
ALL = {**YEAR, "channel": None, "category": None}
INPUTS = {
    "sales_summary": ALL,
    "monthly_trend": {},
    "sales_breakdown": {**ALL, "group_by": "product", "order": "highest_sales"},
    "unsold_products": YEAR,
    "customer_summary": YEAR,
    "marketing_summary": YEAR,
    "landing_pages": YEAR,
    "newsletters": {},
    "stock_summary": {},
}


class FakeClaude:
    """Plays back prepared responses and remembers the requests."""

    def __init__(self, *responses):
        self.responses, self.requests = list(responses), []
        self.beta = NS(messages=NS(stream=self.stream))

    def stream(self, **request):
        self.requests.append({**request, "messages": list(request["messages"])})
        response = self.responses.pop(0)
        texts = [b.text for b in response.content if b.type == "text"]

        class Stream:
            text_stream = texts

            def __enter__(self):
                return self

            def __exit__(self, *_):
                return False

            def get_final_message(self):
                return response

        return Stream()


def reply(stop, *content):
    usage = NS(
        input_tokens=1000,
        output_tokens=100,
        cache_creation_input_tokens=0,
        cache_read_input_tokens=None,
    )
    return NS(stop_reason=stop, content=list(content), usage=usage)


def text(value):
    return NS(type="text", text=value)


def call(name, args, id="t1"):
    return NS(type="tool_use", id=id, name=name, input=args)


@pytest.fixture
def shop(mart):
    return Shop(mart)


def ask(shop, client, model="claude-opus-5-6", chat=None):
    chat = chat or agent.new_chat(shop, model)
    turn = agent.ask(
        shop, chat, "Why?", "Overview, period 2026", lambda t: None, lambda t: None, client
    )
    return chat, turn


@pytest.mark.parametrize("name", [t["name"] for t in agent.TOOLS])
def test_every_tool_gives_valid_json(shop, name):
    json.loads(json.dumps(agent.run_tool(shop, name, INPUTS[name]), allow_nan=False))


def test_tools_give_the_dashboard_figures(shop):
    result = agent.run_tool(shop, "sales_summary", ALL)
    assert result["net_sales"] == 180
    assert result["costs"]["contribution"] == pytest.approx(30 - 7.5 - 11 - 20)
    part = agent.run_tool(shop, "sales_summary", {**ALL, "start_date": "2026-01-15"})
    assert "costs" not in part and "note" in part


def test_question_tool_answer(shop):
    client = FakeClaude(
        reply("tool_use", call("sales_summary", ALL, "a"), call("monthly_trend", {}, "b")),
        reply("end_turn", text("Net sales are 180,00 €.")),
    )
    chat, turn = ask(shop, client)
    assert turn["answer"] == "Net sales are 180,00 €."
    assert [t["name"] for t in turn["tools"]] == ["sales_summary", "monthly_trend"]
    assert turn["cost"] == pytest.approx(2 * (1000 * 4 + 100 * 20) / 1e6)
    first, results = client.requests[1]["messages"][0], client.requests[1]["messages"][-1]
    assert first["content"].startswith("[Screen: Overview, period 2026]")
    assert [r["tool_use_id"] for r in results["content"]] == [
        "a",
        "b",
    ]  # all results in one message
    assert len(chat["messages"]) == 4


def test_wrong_tool_input_goes_back_as_an_error(shop):
    client = FakeClaude(
        reply("tool_use", call("sales_summary", {**ALL, "channel": "TikTok"})),
        reply("end_turn", text("There is no such channel.")),
    )
    _, turn = ask(shop, client)
    result = client.requests[1]["messages"][-1]["content"][0]
    assert result["is_error"] and "Paid Search" in result["content"]
    assert turn["tools"] == []


@pytest.mark.parametrize("stop", ["refusal", "schema_enforcement_failed"])
def test_failed_answer_leaves_the_conversation_unchanged(shop, stop):
    chat = agent.new_chat(shop, "claude-opus-5-6")
    with pytest.raises(agent.AgentError):
        ask(shop, FakeClaude(reply(stop, call("monthly_trend", {}))), chat=chat)
    assert chat["messages"] == [] and chat["turns"] == []


def test_endless_tool_calls_are_stopped(shop):
    client = FakeClaude(*[reply("tool_use", call("monthly_trend", {}))] * agent.MAX_ROUNDS)
    with pytest.raises(agent.AgentError, match="too many steps"):
        ask(shop, client)


def test_fallback_only_where_it_exists(shop):
    for model in agent.MODELS:
        client = FakeClaude(reply("end_turn", text("ok")))
        ask(shop, client, model)
        assert ("fallbacks" in client.requests[0]) == (model != "claude-haiku-5-5")
