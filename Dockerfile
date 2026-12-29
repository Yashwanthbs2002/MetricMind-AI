# One image for the API, the dashboard and the setup job. Each one starts another command.
FROM python:3.13-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app

# Dependencies change less often than code, so Docker can reuse this step.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY pyproject.toml ./
COPY src src
COPY api api
COPY frontend frontend
COPY evals evals
COPY sql sql
COPY prompts prompts
COPY docs docs
COPY .streamlit .streamlit
# An editable install keeps the files in /app, where the code looks for sql and prompts.
RUN pip install --no-cache-dir --no-deps -e .

# An attacker who breaks out of the application should not become root.
RUN useradd --create-home app && mkdir -p data/raw data/processed && chown -R app data
USER app

# Download the embedding model now, so that the first search is not slow.
RUN python -m metricmind.rag.store

EXPOSE 8000
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
