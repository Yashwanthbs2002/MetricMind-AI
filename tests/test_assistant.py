import pytest
from fake_model import FakeModel, calls, says
from langchain_core.messages import ToolMessage

from metricmind.agents.assistant import MAX_STEPS, ChatMessage, ask_assistant
from metricmind.agents.tools import build_tools

DAY = {"start": "2017-08-20", "end": "2017-08-20"}


@pytest.fixture(scope="module")
def tools(sample_engine):
    return build_tools(sample_engine, store=None)


def test_assistant_runs_a_tool_and_answers(tools):
    model = FakeModel(calls("run_investigation", metric="orders", **DAY), says("It is real."))

    answer = ask_assistant("Is the rise real?", model, tools)

    assert answer.answer == "It is real."
    assert answer.steps[0].tool == "run_investigation"
    assert '"business_change"' in answer.steps[0].result
    assert (answer.tokens, answer.stopped_early) == (200, False)
    # The model received the result of the tool it asked for.
    assert model.requests[1][-1].tool_call_id == "run_investigation-0"


def test_assistant_stops_at_the_limit(tools):
    model = FakeModel(
        calls("find_anomalies", times=MAX_STEPS + 3, metric="orders", **DAY), says("So far.")
    )

    answer = ask_assistant("Check everything", model, tools)

    assert len(answer.steps) == MAX_STEPS
    assert answer.stopped_early
    # Each request has an answer, also the ones that did not run.
    replies = [m for m in model.requests[1] if isinstance(m, ToolMessage)]
    assert len(replies) == MAX_STEPS + 3


def test_tool_error_goes_back_to_the_model(tools):
    model = FakeModel(
        calls("get_metric_values", metric="profit", **DAY), calls("fly_away"), says("Sorry.")
    )

    answer = ask_assistant("What is our profit?", model, tools)

    assert [step.failed for step in answer.steps] == [True, True]
    assert "no tool called fly_away" in answer.steps[1].result


def test_number_without_a_source_is_flagged(tools):
    answer = ask_assistant("How many orders?", FakeModel(says("There were 777.")), tools)

    assert answer.unsupported_numbers == ["777"]


def test_earlier_messages_are_sent_along(tools):
    model = FakeModel(says("Yes."))
    history = [ChatMessage(role="user", text="Hi"), ChatMessage(role="assistant", text="Hello")]

    ask_assistant("Are you there?", model, tools, history)

    assert [m.type for m in model.requests[0]] == ["system", "human", "ai", "human"]


def sql(tools, query):
    return next(tool for tool in tools if tool.name == "run_sql").invoke({"query": query})


def test_sql_tool_returns_rows(tools):
    query = "SELECT DISTINCT state FROM analytics.order_facts WHERE state LIKE 'S%';"

    assert sql(tools, query) == '[{"state": "SP"}]'


@pytest.mark.parametrize(
    "query", ["DROP TABLE core.orders", "SELECT 1; DELETE FROM core.orders", "UPDATE core.orders"]
)
def test_sql_tool_refuses_other_statements(tools, query):
    with pytest.raises(ValueError, match="Only one SELECT"):
        sql(tools, query)
