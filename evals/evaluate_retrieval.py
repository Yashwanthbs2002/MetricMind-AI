"""Measure the document search, and compare three ways to search.

Run: python -m evals.evaluate_retrieval
"""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from evals.retrieval_questions import ANSWERABLE, UNANSWERABLE
from metricmind.rag.chunking import split_document
from metricmind.rag.store import DOCUMENTS, MIN_SIMILARITY, DocumentStore

RESULTS = Path(__file__).parent / "results"
TOP = 5


def score(ranked_headings: list[list[str]]) -> dict[str, float]:
    ranks = [
        found.index(right) + 1 if right in found else None
        for found, (_, right) in zip(ranked_headings, ANSWERABLE, strict=True)
    ]
    return {
        "right_passage_first": round(np.mean([rank == 1 for rank in ranks]), 3),
        "right_passage_in_top_3": round(np.mean([rank in (1, 2, 3) for rank in ranks]), 3),
        "right_passage_in_top_5": round(np.mean([rank is not None for rank in ranks]), 3),
        "mean_reciprocal_rank": round(np.mean([1 / rank if rank else 0 for rank in ranks]), 3),
    }


def _headings(passages: list[dict]) -> list[str]:
    return [passage["heading"] for passage in passages]


def main() -> None:
    questions = [question for question, _ in ANSWERABLE]
    chunks = [chunk for path in DOCUMENTS for chunk in split_document(path)]
    headings = [chunk.heading for chunk in chunks]
    unknown = {right for _, right in ANSWERABLE} - set(headings)
    if unknown:
        raise SystemExit(f"These headings do not exist any more: {unknown}")

    with TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        store = DocumentStore(Path(folder))
        store.build()
        heading_of = dict(zip([chunk.id for chunk in chunks], headings, strict=True))
        by_meaning = [_headings(store.search_by_meaning(q)[:TOP]) for q in questions]
        by_words = [[heading_of[i] for i in store.search_by_words(q)[:TOP]] for q in questions]
        combined = [_headings(store.search(q, TOP)) for q in questions]
        refused = [not store.search(question) for question in UNANSWERABLE]

    output = {
        "questions": len(questions),
        "passages": len(chunks),
        "methods": {
            "by_words": score(by_words),
            "by_meaning": score(by_meaning),
            "combined_as_used_in_the_app": score(combined),
        },
        "minimum_similarity": MIN_SIMILARITY,
        "unanswerable_questions_with_no_result": f"{sum(refused)} of {len(refused)}",
        "missed": [
            {"question": question, "right": right, "first_result": names[0] if names else None}
            for (question, right), names in zip(ANSWERABLE, combined, strict=True)
            if right not in names
        ],
    }
    (RESULTS / "retrieval.json").write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
