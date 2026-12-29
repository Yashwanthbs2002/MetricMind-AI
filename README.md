# MetricMind AI

When a business number suddenly changes, did the business change, or is the data broken?
MetricMind AI watches daily metrics, finds unusual days, checks the data behind them, shows
which groups changed, and gives one of three verdicts:

- **Business change**: unusual, and every data check passed
- **Data problem**: at least one data check failed
- **Not enough evidence**: normal, or doubtful

![The investigation page: Black Friday 2017](docs/images/investigation.png)

This is a personal portfolio project on public data. No company uses it, and it has not been
deployed to a cloud service.

## What it does

| Part | How it works |
| --- | --- |
| Data loading | Seven CSV files, or tables of another database, into PostgreSQL. Bad rows are kept with every reason. |
| Metrics | Revenue, orders, new customers, average order value and delivery time, per day and week |
| Anomaly detection | A statistical method on logarithms, compared with an Isolation Forest |
| Data quality | Ten checks: missing, late, duplicate, empty and changed data |
| Root cause | Finds the state, category, product or customer group that moved differently from the rest |
| Reports | Gemini explains the evidence. Code refuses a report with a number that is not in it. |
| Document search | ChromaDB and word search combined, with the source of each passage |
| Assistant | Chooses its own checks, with read-only tools and fixed limits, and shows each step |

Monitoring, checks, verdicts and document search work without a language model.

## Results

All numbers come from the scripts in [evals/](evals) and are saved in
[evals/results/](evals/results). The cases are **simulated** changes to real data.

| What was measured | Result | Goal |
| --- | --- | --- |
| Simulated data faults recognised, five known types | 98% of 60 | |
| Real business changes recognised | 43% of 60 | |
| Correct group ranked first / in the top 3 | 97% / 100% of 36 | 80% in the top 3 |
| Unusual days found, at the setting used in the app | 36%, with 99% precision | 80% found (**not reached**) |
| Right passage in the top 5 results | 98% of 43 questions | 90% |

The system is careful: it rarely raises a false alarm, and it misses smaller changes.
[docs/ml-models.md](docs/ml-models.md) explains why, and what a Random Forest did better and
worse. The quality of Gemini's reports and answers has **not been measured yet**, because that
needs a paid key: `python -m evals.evaluate_llm`.

## Architecture

```mermaid
flowchart LR
    CSV[CSV files or a database] --> L[Loader and rules]
    L --> DB[(PostgreSQL)]
    DB --> M[Metrics and anomalies]
    M --> I[Investigation: data checks, groups, verdict]
    DB --> I
    I --> R[Report]
    K[Documents] --> C[(ChromaDB)]
    C --> R
    C --> A[Assistant]
    I --> A
    G[Gemini] --- R
    G --- A
    I & R & A --> API[FastAPI] --> UI[Streamlit dashboard]
```

## Start it

### With Docker

Copy `.env.example` to `.env`, set `DB_PASSWORD` and `DB_READER_PASSWORD`, then run:

```text
docker compose up --build
```

Open http://localhost:8501. Without the Olist files in `data/raw`, invented sample data is used.

### On Windows, without Docker

Requires Python 3.13 and PostgreSQL 18 ([database setup](docs/deployment.md)).

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt -e .
python -m metricmind.setup_all
powershell -ExecutionPolicy Bypass -File start.ps1
```

The dashboard opens at http://localhost:8501, and the API documentation is at
http://localhost:8000/docs.

## Documentation

- [Problem and requirements](docs/requirements.md)
- [Architecture and decisions](docs/architecture.md)
- [Database schema](docs/database-schema.md) and [data dictionary](docs/data-dictionary.md)
- [Models and their results](docs/ml-models.md)
- [Prompts](docs/prompts.md), [document search](docs/rag.md) and the assistant's limits
- [API](docs/api.md), [tests](docs/testing.md) and [deployment](docs/deployment.md)
- [Known limitations and next steps](docs/limitations.md)
- [Learning guide](docs/learning-guide.md) and [interview guide](docs/interview-guide.md)

## Data

The project uses the Olist Brazilian e-commerce dataset (CC BY-NC-SA 4.0), which is not included
here. See [data/README.md](data/README.md) for the source, licence and download steps.
