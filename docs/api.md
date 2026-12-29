# API

Start it with `uvicorn api.main:app` and open http://localhost:8000/docs to see and try every
endpoint.

| Method and path | What it does | Access key |
| --- | --- | --- |
| GET /health | Is the API and its database working? | No |
| GET /metrics | The metric definitions | No |
| GET /metrics/{name}/history | Values per day or week (`grain`, `start`, `end`) | No |
| GET /anomalies | Unusual days (`metric`, `start`, `end`) | No |
| GET /data-quality | The ten checks for a period (`start`, `end`) | No |
| GET /loads | The newest loads | No |
| POST /investigations | Run and save an investigation | No |
| GET /investigations, /investigations/{id} | Saved investigations | No |
| PUT /investigations/{id}/review | Save the analyst's own verdict and note | No |
| POST /investigations/{id}/report | Write the report | Yes* |
| POST /documents/search | Find passages | No |
| POST /documents/answer | Answer from the documents | Yes* |
| POST /assistant | Ask the assistant | Yes |
| GET /evaluations | Saved evaluation results | No |

*Only when a Gemini key is set. Without one, the report comes from a template and the document
endpoint returns only the passages, so nothing costs money.

Send the access key in the header `X-API-Key`. Its value is `APP_ACCESS_KEY` from `.env`.

## Example

```powershell
$body = @{ metric = "orders"; start = "2018-05-21"; end = "2018-05-31" } | ConvertTo-Json
Invoke-RestMethod http://localhost:8000/investigations -Method Post -Body $body -ContentType "application/json"
```

## Errors

Every error has the form `{"detail": "..."}`.

| Status | Meaning |
| --- | --- |
| 401 | The access key is missing or wrong |
| 404 | This investigation does not exist |
| 422 | A value is not valid, such as an unknown metric or a period over 31 days |
| 502 | Gemini did not answer |
| 503 | The database is down, or a setting is missing |

Each response has the header `X-Request-ID`. The same ID is in the log, next to the full error.
