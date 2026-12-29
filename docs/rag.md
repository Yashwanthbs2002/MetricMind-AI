# Document search (RAG)

Retrieval-augmented generation means: first find the right passages, then let the model answer from
them. The model does not know this project's definitions, so without the search it would guess.

## Steps

1. **Split** ([chunking.py](../src/metricmind/rag/chunking.py)). Each document is split at its
   headings, and long sections between paragraphs. Every passage keeps the document title and the
   heading. Six documents give 48 passages.
2. **Embed and store** ([store.py](../src/metricmind/rag/store.py)). The model all-MiniLM-L6-v2 turns
   each passage into 384 numbers. Texts with a similar meaning get similar numbers. ChromaDB stores
   them in `data/processed/chroma`.
3. **Search.** Two lists are made for each question: closest in meaning, and most shared rare words
   (TF-IDF). Reciprocal rank fusion combines them.
4. **Filter.** A passage must have a similarity of at least 0.25. If none has, the answer is "The
   documents do not answer this", and the language model is not called.
5. **Answer** ([answer.py](../src/metricmind/rag/answer.py)). The model gets the five best passages
   and must name its sources. Numbers that are not in the passages are marked.

After you change a document, run `python -m metricmind.rag.store`.

## Result

43 questions, written in everyday words, each with one right passage:

| Search | First | Top 3 | Top 5 |
| --- | --- | --- | --- |
| Words only | 65% | 81% | 84% |
| Meaning only | 72% | 86% | 95% |
| **Both combined (application)** | 67% | 91% | 98% |

The first version searched only by meaning. It did not find the strike for "Why did orders fall in
the last week of May 2018?", because this kind of model is weak on dates. The word search was added
for that reason. It puts the right passage first a little less often, but the language model reads
five passages, so the top 5 matters more.

All 8 unrelated questions, such as "How do I bake sourdough bread?", returned nothing. One real
question also returned nothing: "Can I overrule the system's decision?".

I wrote the documents and the questions, and I decided to add the word search after seeing these same
questions. Real users will ask differently, so expect lower numbers.
