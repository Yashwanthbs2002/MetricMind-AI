"""Store passages in ChromaDB and find them by meaning.

ChromaDB turns each text into 384 numbers with the model all-MiniLM-L6-v2 from Sentence
Transformers. It runs on this computer through ONNX, so it needs no API key and no PyTorch.
The first use downloads the model (about 80 MB).
"""

import logging
from functools import lru_cache
from pathlib import Path

import chromadb
import numpy as np
from chromadb.config import Settings as ChromaSettings
from sklearn.feature_extraction.text import TfidfVectorizer

from metricmind.config import PROJECT_ROOT
from metricmind.rag.chunking import split_document

logger = logging.getLogger(__name__)

INDEX_FOLDER = PROJECT_ROOT / "data" / "processed" / "chroma"
DOCUMENTS = (
    *sorted((PROJECT_ROOT / "docs" / "knowledge").glob("*.md")),
    PROJECT_ROOT / "docs" / "data-dictionary.md",
)
COLLECTION = "documents"

# Passages below this similarity are left out: no answer is better than a wrong one.
MIN_SIMILARITY = 0.25
DEFAULT_LIMIT = 5
RANK_CONSTANT = 60  # the usual value for reciprocal rank fusion


class DocumentStore:
    def __init__(self, folder: Path = INDEX_FOLDER) -> None:
        self.client = chromadb.PersistentClient(
            path=str(folder), settings=ChromaSettings(anonymized_telemetry=False)
        )

    def build(self, paths: tuple[Path, ...] = DOCUMENTS) -> int:
        """Replace the index with the current documents. Return the number of passages."""
        chunks = [chunk for path in paths for chunk in split_document(path)]
        if COLLECTION in [collection.name for collection in self.client.list_collections()]:
            self.client.delete_collection(COLLECTION)
        self._collection().add(
            ids=[chunk.id for chunk in chunks],
            documents=[chunk.text for chunk in chunks],
            metadatas=[{"source": chunk.source, "heading": chunk.heading} for chunk in chunks],
        )
        return len(chunks)

    def search(
        self, question: str, limit: int = DEFAULT_LIMIT, min_similarity: float = MIN_SIMILARITY
    ) -> list[dict]:
        """Return the best passages for a question, best first.

        Two searches are combined. Search by meaning understands other words for the same
        thing, but it is weak on dates and names. Search by words is the opposite.
        """
        by_meaning = self.search_by_meaning(question)
        by_words = self.search_by_words(question)

        # Reciprocal rank fusion: a place near the top of either list gives many points.
        points = {
            passage["id"]: sum(
                1 / (RANK_CONSTANT + ranking.index(passage["id"]))
                for ranking in ([item["id"] for item in by_meaning], by_words)
                if passage["id"] in ranking
            )
            for passage in by_meaning
        }
        relevant = [item for item in by_meaning if item["similarity"] >= min_similarity]
        return sorted(relevant, key=lambda item: points[item["id"]], reverse=True)[:limit]

    def search_by_meaning(self, question: str) -> list[dict]:
        """Return every passage with its similarity, closest in meaning first."""
        collection = self._collection()
        found = collection.query(query_texts=[question], n_results=collection.count())
        return [
            {
                "id": passage_id,
                "text": text,
                "source": metadata["source"],
                "heading": metadata["heading"],
                "similarity": round(1 - distance, 3),
            }
            for passage_id, text, metadata, distance in zip(
                found["ids"][0],
                found["documents"][0],
                found["metadatas"][0],
                found["distances"][0],
                strict=True,
            )
        ]

    def search_by_words(self, question: str) -> list[str]:
        """Return the IDs of passages that share words with the question, best first."""
        stored = self._collection().get()
        vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True)
        passages = vectorizer.fit_transform(stored["documents"])
        similarity = (vectorizer.transform([question]) @ passages.T).toarray()[0]
        order = np.argsort(-similarity)
        return [stored["ids"][n] for n in order if similarity[n] > 0]

    def _collection(self) -> chromadb.Collection:
        return self.client.get_or_create_collection(
            COLLECTION, configuration={"hnsw": {"space": "cosine"}}
        )


@lru_cache
def get_store() -> DocumentStore:
    """Return the shared store. Build the index when it is still empty."""
    store = DocumentStore()
    if store._collection().count() == 0:
        logger.info("The document index is empty. Building it now.")
        store.build()
    return store


def main() -> None:
    count = DocumentStore().build()
    print(f"Indexed {count} passages from {len(DOCUMENTS)} documents.")


if __name__ == "__main__":
    main()
