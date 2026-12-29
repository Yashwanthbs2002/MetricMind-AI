"""A stand-in for Gemini that gives prepared answers. Tests must not cost money."""

from langchain_core.messages import AIMessage


class FakeModel:
    def __init__(self, *replies) -> None:
        self.replies = list(replies)
        self.requests: list[list] = []

    def bind_tools(self, tools):
        return self

    def with_structured_output(self, schema, **options):
        return self

    def invoke(self, messages):
        self.requests.append(list(messages))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


def says(text: str) -> AIMessage:
    return AIMessage(text, usage_metadata=_usage())


def calls(name: str, *, times: int = 1, **arguments) -> AIMessage:
    tool_calls = [{"name": name, "args": arguments, "id": f"{name}-{n}"} for n in range(times)]
    return AIMessage("", tool_calls=tool_calls, usage_metadata=_usage())


def _usage() -> dict:
    return {"input_tokens": 90, "output_tokens": 10, "total_tokens": 100}
