# Architecture

## The parts

| Folder | Responsibility |
| --- | --- |
| `src/metricmind/ingestion` | Files or another database into `core`, with rules and history |
| `src/metricmind/metrics` | Metric definitions, calculation and stored results |
| `src/metricmind/anomaly_detection` | Expected value and score for each day |
| `src/metricmind/data_quality` | Ten checks for a period |
| `src/metricmind/root_cause` | Comparison periods, groups and the verdict |
| `src/metricmind/llm` | Gemini client, evidence, report and its checks |
| `src/metricmind/rag` | Splitting, storing and searching documents |
| `src/metricmind/agents` | The assistant and its tools |
| `api` | FastAPI endpoints. They check input and call the modules above. |
| `frontend` | Streamlit pages. They only talk to the API. |
| `evals` | Scripts that measure quality |

## What happens in an investigation

1. The dashboard sends the metric and dates to `POST /investigations`.
2. `measure_change` compares the period with four earlier ones and calculates the score.
3. `run_checks` checks the data of the period against the 28 days before it.
4. `explain_change` splits the change by each dimension.
5. `decide` turns the score and the checks into a verdict.
6. The result is saved in `analytics.investigations`.
7. When the user asks for a report, the saved evidence and matching documents go to Gemini. Code
   checks the answer. After two refused answers, a template writes the report.

## Main decisions

**Code decides, the language model explains.** A language model can calculate wrongly and sound
sure. Here it never calculates and never chooses the verdict. If it fails, only the wording is
lost.

**Data checks come before explanations.** A breakdown of broken data gives a convincing but wrong
story. One failed check is enough for "data problem".

**A plain loop for the assistant.** An agent framework such as LangGraph is useful for long,
branching or interrupted workflows. This assistant has one loop of about 60 lines, in which every
limit is visible and can be tested.

**The dashboard uses the API.** It never opens a database connection, so another program could
replace the dashboard without repeating any logic.

**Metrics are calculated ahead of time.** `refresh` stores them, so the dashboard reads small
tables. Investigations are calculated when asked, because there are too many possible periods.

## Why each technology is used

| Technology | Reason |
| --- | --- |
| PostgreSQL | Strong SQL for the metrics, and rules that keep wrong data out |
| SQLAlchemy | Connections, transactions and safe parameters. Queries are plain SQL. |
| pandas, scikit-learn | Rolling statistics, and the models for comparison |
| LangChain | Only `langchain-core` and the Gemini package: tool calls, structured answers, and an easy change of provider |
| ChromaDB | Stores vectors on disk without a server, and brings a small embedding model |
| FastAPI, Pydantic | Checks every request and writes the API documentation |
| Streamlit, Plotly | A dashboard in Python, without a separate JavaScript project |
| Docker | The same environment on every computer |
| Pytest, Ruff | Tests, and a check for common mistakes |

FAISS is not used, because ChromaDB already stores the vectors together with text and source.
PyTorch is not installed: the embedding model (Sentence Transformers, all-MiniLM-L6-v2 from
Hugging Face) runs through ONNX, which is much smaller.

## Security

- Secrets are only in `.env`, which Git ignores. Settings use `SecretStr`, so they are not printed.
- Values go into SQL as parameters. Names that must be part of the text come from fixed lists.
- The assistant's SQL tool uses an account that can only read, with a time limit of 5 seconds.
  Checking the text of a query is not a protection, so the database enforces it.
- Everything that costs money needs an access key.
- Prompts say that documents and tool results are data and not instructions. That lowers the risk
  of prompt injection but does not remove it. The read-only account limits what could happen.
