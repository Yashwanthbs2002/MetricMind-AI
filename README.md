# MetricMind AI

AI-powered business metric monitoring, anomaly detection and root cause investigation.

> Status: in development. Project setup is in progress; no features are built yet.

## The problem

When a business number suddenly changes, analysts must work out whether the
business really changed or the data is broken. Both look the same on a dashboard.

## The planned solution

MetricMind AI will detect unusual changes, check the data behind them, find which
groups explain the change, and return one of three verdicts:

- Business change
- Data problem
- Not enough evidence

## Planned technology

Python, PostgreSQL, scikit-learn, FastAPI, Streamlit, Gemini, LangChain, ChromaDB, Docker

## Getting started (Windows PowerShell)

Requires Python 3.13.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip install -e .
Copy-Item .env.example .env
python -m pytest
```
## Data

The project uses the Olist Brazilian e-commerce dataset, which is not included here.
See [data/README.md](data/README.md) for the source, licence and download steps.

## About

This is a personal portfolio project. It is not used by any company.