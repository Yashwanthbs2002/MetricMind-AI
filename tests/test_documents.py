import pytest
from fake_model import FakeModel, says

from metricmind.rag.answer import NO_ANSWER, answer_question
from metricmind.rag.chunking import MAX_CHARACTERS, split_document
from metricmind.rag.store import DOCUMENTS, DocumentStore


@pytest.fixture(scope="module")
def store(tmp_path_factory):
    """The first run downloads the embedding model (about 80 MB)."""
    store = DocumentStore(tmp_path_factory.mktemp("index"))
    store.build()
    return store


def test_passages_keep_their_title_and_heading(tmp_path):
    file = tmp_path / "guide.md"
    file.write_text("# Guide\n\nHello.\n\n## Late data\n\nWait.\n\n## Empty\n", encoding="utf-8")

    chunks = split_document(file)

    assert [chunk.heading for chunk in chunks] == ["Introduction", "Late data"]
    assert chunks[1].text == "Guide: Late data\n\nWait."
    assert chunks[1].id == "guide.md#2"


def test_long_section_is_split_between_paragraphs(tmp_path):
    file = tmp_path / "long.md"
    file.write_text("# T\n\n## A\n\n" + "\n\n".join(["word " * 80] * 6), encoding="utf-8")

    chunks = split_document(file)

    assert len(chunks) > 1
    assert all(len(chunk.text) < MAX_CHARACTERS + 50 for chunk in chunks)


@pytest.mark.parametrize(
    ("question", "heading"),
    [
        ("How is AOV worked out?", "Average order value"),
        ("What happened on 24 November 2017?", "Black Friday, 24 November 2017"),
    ],
)
def test_search_finds_the_right_passage(store, question, heading):
    assert heading in [passage["heading"] for passage in store.search(question)]


def test_building_twice_does_not_double_the_passages(store):
    first = store.build()

    assert store.build() == first
    assert len(store.search_by_meaning("orders")) == first
    assert first == sum(len(split_document(path)) for path in DOCUMENTS)


def test_unrelated_question_never_reaches_the_model(store):
    model = FakeModel()

    result = answer_question("How do I bake sourdough bread?", store, model)

    assert result.answer == NO_ANSWER
    assert model.requests == []


def test_answer_with_an_invented_number_is_flagged(store):
    model = FakeModel(says("Black Friday had 9,999 orders (known-events.md)."))

    result = answer_question("What happened on Black Friday 2017?", store, model)

    assert result.unsupported_numbers == ["9,999"]
    assert result.passages
