"""An assistant that chooses its own checks, inside fixed limits.

The loop is written by hand, because it is short and every limit is then visible:
ask the model, run the tools it asks for, give it the results, and repeat.
"""

import logging
from typing import Literal

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import BaseTool
from pydantic import BaseModel

from metricmind.llm.evidence import find_unsupported_numbers
from metricmind.llm.prompts import load_prompt

logger = logging.getLogger(__name__)

MAX_STEPS = 8  # tool calls for one question
MAX_TOKENS = 60_000  # for one question, input and output together
MAX_RESULT_CHARACTERS = 6_000
HISTORY_MESSAGES = 6

OUT_OF_BUDGET = (
    "You have no tool calls left. Answer now with what you know, and say what is still open."
)


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    text: str


class Step(BaseModel):
    tool: str
    arguments: dict
    result: str
    failed: bool = False


class AssistantAnswer(BaseModel):
    answer: str
    steps: list[Step]
    tokens: int
    stopped_early: bool
    unsupported_numbers: list[str]  # numbers in the answer that no tool returned


def ask_assistant(
    question: str,
    model: BaseChatModel,
    tools: list[BaseTool],
    history: list[ChatMessage] | None = None,
) -> AssistantAnswer:
    earlier = (history or [])[-HISTORY_MESSAGES:]
    messages = [
        SystemMessage(load_prompt("assistant")),
        *(
            HumanMessage(item.text) if item.role == "user" else AIMessage(item.text)
            for item in earlier
        ),
        HumanMessage(question),
    ]
    tools_by_name = {item.name: item for item in tools}
    model_with_tools = model.bind_tools(tools)
    steps: list[Step] = []
    tokens = 0

    while True:
        reply = model_with_tools.invoke(messages)
        tokens += _tokens(reply)
        # The whole reply is kept, because Gemini needs its own hidden signatures back.
        messages.append(reply)
        if not reply.tool_calls:
            stopped_early = False
            break

        for call in reply.tool_calls:
            if len(steps) < MAX_STEPS:
                step = _run_tool(tools_by_name, call)
                steps.append(step)
                result, failed = step.result, step.failed
            else:
                # Every request needs an answer, or the provider refuses the conversation.
                result, failed = "Not run: the limit of tool calls is reached.", True
            messages.append(
                ToolMessage(
                    result,
                    tool_call_id=call["id"],
                    name=call["name"],
                    status="error" if failed else "success",
                )
            )

        if len(steps) >= MAX_STEPS or tokens >= MAX_TOKENS:
            messages.append(HumanMessage(OUT_OF_BUDGET))
            reply = model.invoke(messages)
            tokens += _tokens(reply)
            stopped_early = True
            break

    known = " ".join([question, *(m.text for m in earlier), *(s.result for s in steps)])
    logger.info("Assistant answered with %s tool calls and %s tokens", len(steps), tokens)
    return AssistantAnswer(
        answer=reply.text or "I could not find an answer.",
        steps=steps,
        tokens=tokens,
        stopped_early=stopped_early,
        unsupported_numbers=find_unsupported_numbers(reply.text, known),
    )


def _run_tool(tools: dict[str, BaseTool], call: dict) -> Step:
    """Run one tool. An error goes back to the model as text, so that it can try again."""
    name, arguments = call["name"], call["args"]
    try:
        result = tools[name].invoke(arguments)
        failed = False
    except KeyError:
        result, failed = f"There is no tool called {name}.", True
    except Exception as error:
        logger.warning("Tool %s failed: %s", name, type(error).__name__)
        result, failed = f"Error: {error}", True
    if len(result) > MAX_RESULT_CHARACTERS:
        result = result[:MAX_RESULT_CHARACTERS] + " ... (cut off)"
    return Step(tool=name, arguments=arguments, result=result, failed=failed)


def _tokens(reply: AIMessage) -> int:
    return reply.usage_metadata["total_tokens"] if reply.usage_metadata else 0
