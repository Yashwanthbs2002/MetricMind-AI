# Setup and deployment

## Settings

All settings are in `.env`. Copy `.env.example` to start.

| Setting | Needed for |
| --- | --- |
| DB_PASSWORD | Everything |
| DB_READER_PASSWORD | The assistant |
| GEMINI_API_KEY | Written reports, answers and the assistant. Create one in Google AI Studio. |
| APP_ACCESS_KEY | Must be set together with the Gemini key. Choose a long random text. |
| SOURCE_DATABASE_URL | Loading from another database |

Never put a real value in `.env.example` or in Git.

## On your own computer

### 1. The database

In `psql`, as the administrator `postgres`:

```text
CREATE ROLE metricmind_app LOGIN;
\password metricmind_app
CREATE DATABASE metricmind OWNER metricmind_app;
CREATE DATABASE metricmind_test OWNER metricmind_app;
```

Put the password in `.env` as `DB_PASSWORD`.

### 2. Tables, data and metrics

```powershell
python -m metricmind.setup_all
```

It creates the tables, loads the files in `data/raw` and calculates the metrics. If the orders are
already loaded, it only updates the metrics.

### 3. Start

```powershell
powershell -ExecutionPolicy Bypass -File start.ps1
```

It opens the API and the dashboard in two windows, and then the browser. By hand, run
`uvicorn api.main:app` in one terminal and `streamlit run frontend/app.py` in another.

### 4. The AI features (optional)

Create a key in [Google AI Studio](https://aistudio.google.com/apikey), then run:

```powershell
python -m metricmind.enable_ai
```

It asks for the key and for the password of the PostgreSQL user `postgres`. It creates the account
that can only read, writes the settings to `.env` and shows the access key for the dashboard.
Google may charge for the use of the key. Check the prices and limits of your account first.

## With Docker

```text
docker compose up --build
```

| Service | What it does |
| --- | --- |
| db | PostgreSQL 18, with its data in a volume |
| setup | Creates the tables and the read-only account, loads data, calculates metrics, then stops |
| api | http://localhost:8000 |
| dashboard | http://localhost:8501 |

`docker compose down` stops everything. Adding `-v` also deletes the data.

## Loading from another database

Set `SOURCE_DATABASE_URL`. The other database needs tables with the names and columns of the Olist
files, such as `olist_orders_dataset`. Then run:

```powershell
python -m metricmind.ingestion.load_data --from-database
python -m metricmind.metrics.refresh
```

A database other than PostgreSQL also needs its own SQLAlchemy driver.

## On a server

**This has not been done.** The Docker images are ready to be used on a server, but these steps are
needed first:

1. HTTPS and real user accounts in front of the dashboard and the API. Today, everyone who can reach
   the port can start investigations and save reviews.
2. A managed PostgreSQL database with backups.
3. Secrets in the platform's secret store, not in a file.
4. A schedule for loading and `metricmind.metrics.refresh`.
5. A limit on requests per user, and alarms on errors and on Gemini costs.

The Olist licence does not allow commercial use.
