"""Answer a question from the documents, and say where the answer comes from."""

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel

from metricmind.llm.evidence import find_unsupported_numbers
from metricmind.llm.prompts import load_prompt
from metricmind.rag.store import DocumentStore

NO_ANSWER = "The documents do not answer this."


class DocumentAnswer(BaseModel):
    answer: str | None  # None when no language model is configured
    passages: list[dict]
    unsupported_numbers: list[str] = []


def answer_question(
    question: str, store: DocumentStore, model: BaseChatModel | None
) -> DocumentAnswer:
    passages = store.search(question)
    if not passages:
        return DocumentAnswer(answer=NO_ANSWER, passages=[])
    if model is None:
        return DocumentAnswer(answer=None, passages=passages)

    context = "\n\n".join(f"[{item['source']}]\n{item['text']}" for item in passages)
    reply = model.invoke(
        [
            SystemMessage(load_prompt("document_answer")),
            HumanMessage(f"<passages>\n{context}\n</passages>\n\nQuestion: {question}"),
        ]
    ).text
    return DocumentAnswer(
        answer=reply,
        passages=passages,
        unsupported_numbers=find_unsupported_numbers(reply, context + question),
    )
