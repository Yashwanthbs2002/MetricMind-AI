"""Chat with the assistant and see every check it ran."""

import streamlit as st
from client import call
from labels import readable

EXAMPLES = (
    "Why did orders fall at the end of May 2018?",
    "Can I trust the order numbers of 2 August 2018?",
    "How is average order value calculated?",
)


def show() -> None:
    st.title("Assistant")
    status = call("GET", "/health")
    if not status["assistant"]:
        st.info(
            "The assistant needs GEMINI_API_KEY and DB_READER_PASSWORD in the .env file. "
            "Every other page works without them, and you can search the documents here."
        )
        _show_search()
        return

    st.caption(f"For example: {' / '.join(EXAMPLES)}")
    chat = st.session_state.setdefault("chat", [])
    for message in chat:
        _show_message(message)

    question = st.chat_input("Ask about a metric", max_chars=1000)
    if not question:
        return
    _show_message({"role": "user", "text": question})
    with st.spinner("Checking..."):
        reply = call(
            "POST",
            "/assistant",
            json={
                "question": question,
                "history": [{"role": m["role"], "text": m["text"]} for m in chat[-6:]],
            },
        )
    answer = {"role": "assistant", "text": reply["answer"], "details": reply}
    chat += [{"role": "user", "text": question}, answer]
    _show_message(answer)


def _show_message(message: dict) -> None:
    with st.chat_message(message["role"]):
        st.markdown(message["text"])
        details = message.get("details")
        if not details:
            return
        if details["unsupported_numbers"]:
            numbers = ", ".join(details["unsupported_numbers"])
            st.warning(f"These numbers did not come from a tool. Do not rely on them: {numbers}")
        if details["stopped_early"]:
            st.info("The assistant reached its limit, so the answer may be incomplete.")
        with st.expander(f"{len(details['steps'])} checks, {details['tokens']:,} tokens"):
            for number, step in enumerate(details["steps"], start=1):
                st.markdown(f"**{number}. {readable(step['tool'])}**")
                st.json(step["arguments"])
                st.code(step["result"], language=None, wrap_lines=True)


def _show_search() -> None:
    question = st.text_input("Search the documents", max_chars=1000)
    if len(question) < 3:
        return
    passages = call("POST", "/documents/search", json={"question": question})
    if not passages:
        st.write("The documents do not answer this.")
    for passage in passages:
        with st.expander(f"{passage['heading']} ({passage['source']})", expanded=True):
            st.write(passage["text"])
