# Tests

```powershell
python -m pytest
ruff check .
```

The database tests need `DB_PASSWORD` in `.env` and an empty database called `metricmind_test`. The
tests **delete and rebuild** that database. They never touch `metricmind`. Without a password they are
skipped.

| File | What it proves |
| --- | --- |
| test_config.py, test_database.py | Settings, and rules that the tables enforce |
| test_setup.py | Writing `.env`, and an account that really cannot write |
| test_load_data.py | Loading twice changes nothing, bad rows keep all reasons, a failed file changes nothing |
| test_metrics.py | Metrics equal simple counts, weeks equal their days, groups add up to the total |
| test_anomaly_detection.py | Changes are found, quiet days are not, and later days are never used |
| test_investigations.py | Each kind of fault fails its own check, and the verdict rules |
| test_reports.py | Invented numbers are refused, and the template takes over |
| test_documents.py | Splitting, searching, and no model call for unrelated questions |
| test_assistant.py | Step limit, tool errors, and SQL that is not a SELECT |
| test_api.py | Every status code, the access key and a full investigation |
| test_dashboard.py | Every page opens |

## Choices

- **Real PostgreSQL, not a replacement.** The SQL uses PostgreSQL functions, so another database would
  test something else.
- **Invented sample data.** It is small, contains a known spike and a known gap, and can be used in
  GitHub Actions, where the Olist files are not allowed to be.
- **A fake language model.** Tests must be free and give the same answer each time. They prove that
  the code around the model works, not that Gemini writes good reports. That is the job of
  `python -m evals.evaluate_llm`.

GitHub Actions runs everything on each push ([tests.yml](../.github/workflows/tests.yml)).
