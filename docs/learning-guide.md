# Learning guide

Read one part at a time, with the code open next to it. Each part has an exercise. Do the
exercises yourself: that is what makes you able to explain the project.

Start the application first (see the [README](../README.md)) and run `python -m pytest` once.

## 1. Loading: `ingestion/`

**Idea.** A load must be safe to repeat, and it must never lose a row silently.

- `sources.py` describes each file: target table, columns and rules. It is data, not logic.
- `rules.py` builds SQL conditions for bad rows, such as "missing" or "not found".
- `load_data.py` does the work. Follow `load_source`:
  1. `start_run` writes a row in `audit.load_runs`, in its own transaction, so that a crash is
     still visible.
  2. `copy_to_staging` copies the file as plain text with `COPY`, the fastest way into PostgreSQL.
  3. `reject_bad_rows` collects **all** reasons for each row and saves the bad rows.
  4. `save_good_rows` uses `INSERT ... ON CONFLICT DO UPDATE`. A second load updates the same rows.
- `from_database.py` exports another database to CSV first, so the same rules apply.

**Exercise.** Copy the customers file to another folder, put a letter in one postal code, and load it
into the test database. Find your row in `audit.rejected_rows`.

## 2. Metrics: `metrics/` and `sql/queries/kpis.sql`

**Idea.** One definition per metric. If two pages calculate revenue differently, nobody trusts either.

- The views `order_facts` and `item_facts` define terms such as "new customer". Look at
  `row_number() OVER (PARTITION BY customer_unique_id ...)`: a person's first order gets number 1.
- `kpis.sql` starts from `generate_series`, a list of all days. A day without orders therefore gives
  0 and does not disappear. A missing day would be the most important day of all.
- `segment_totals` puts a column name into SQL text. That is only safe because the name is first
  compared with a fixed list.

**Exercise.** Add the metric `items_sold`. You need `definitions.py`, `kpis.sql` and the column list in
`kpis.py`. Which test fails first, and why?

## 3. Anomaly detection: `anomaly_detection/`

**Idea.** "Unusual" only means something compared with an expectation.

Follow `detect_anomalies`:
1. `np.log1p` makes "half" and "double" equally far away.
2. `shift(1)` before `rolling` leaves today out. Without it, today would influence its own
   expectation. This mistake is called data leakage.
3. The weekday effect is the median difference on the same weekday in recent weeks.
4. The spread is the median absolute distance (MAD) times 1.4826, which equals the standard
   deviation for normal data but ignores extreme days.

**Exercise.** Remove `shift(1)` from the level and run the tests. Which test fails? Put it back.

## 4. Data quality: `data_quality/checks.py`

**Idea.** Compare with the data's own past, not with a fixed number.

- `_empty_stretches` finds hours without orders. Each hour counts by its usual share of orders, so a
  quiet night is not reported.
- Each check returns the value, the limit and a sentence. The evaluation, the page and the report
  all use the same `CheckResult`.

**Exercise.** Write a check for orders that were handed to the carrier before they were bought. The whole
dataset has 166 of them.

## 5. Root cause: `root_cause/`

**Idea.** The largest group is not automatically the cause.

- `comparison_periods` moves back by whole weeks, so a Friday is compared with Fridays.
- `own_effect` is the group's value minus what it would have been if it had grown like the total.
- `decide` is only a few lines. The order matters: data problems first.

**Example.** Orders go from 100 to 130. SP goes from 50 to 65 and MG from 10 to 25. Both added 15.
SP grew like the total, so its own effect is 0. MG should have been 13, so its own effect is 12%.

**Exercise.** Run an investigation for 24 November 2017 and explain why MG is named and not SP.

## 6. Evaluation: `evals/`

**Idea.** Without known answers you cannot say how good a system is.

- `scenarios.py` changes real data in a transaction. `connection.rollback()` always follows.
- Settings are chosen on 2017 and measured on 2018. Testing on the days you tuned on gives numbers
  that are too good.
- **Precision**: how many alarms were right? **Recall**: how many real changes were found? **F1**
  combines both. Raising the threshold helps precision and hurts recall.

**Exercise.** Change `DEFAULT_THRESHOLD` to 2.5, run `evaluate_anomalies` and describe the trade.

## 7. Reports: `llm/`

**Idea.** Never trust a language model with a number. Give it facts and check its answer.

- `collect_evidence` numbers the facts.
- `with_structured_output(Report)` makes the model return fields, not free text.
- `find_problems` is normal code. That is why the promise "every number is in the evidence" holds,
  whatever the model does.
- The template keeps the page useful when Gemini is down.

**Exercise.** Read `test_reports.py`. Write a sentence that uses only real numbers and is still wrong.
Why does the check accept it?

## 8. Document search: `rag/`

**Idea.** An embedding places a text in a space where similar meanings are close together.

- `split_document` cuts at headings. Passages that are too long mix subjects, and passages that are too
  short lose their context.
- `search` joins two ranked lists. A passage in place r gets 1 / (60 + r) points from each list, so the
  different scales of the two methods do not matter.

**Exercise.** Add a document about a new event, rebuild the index and ask about it. Then add two
questions to `retrieval_questions.py`.

## 9. Assistant: `agents/`

**Idea.** An agent is a loop in which the model chooses the next step. The code sets the limits.

Follow `ask_assistant`:
1. The model gets the question and the descriptions of the tools. The descriptions come from the
   docstrings, so their wording changes what the model does.
2. It answers with text or with tool calls. The model never runs anything itself.
3. The code runs the tools and adds the results. An error also goes back, so the model can correct
   itself.
4. After 8 tool calls or about 60,000 tokens, it must answer with what it has.

**Exercise.** Read `test_assistant_stops_at_the_limit`. Why does each tool call need an answer, also
when it did not run?

## 10. API and dashboard: `api/` and `frontend/`

- `Depends` gives each endpoint what it needs. Tests replace these parts with their own.
- `database()` opens a transaction. An error undoes everything the request did.
- `secrets.compare_digest` always takes the same time, so a wrong key gives no hints.
- Streamlit runs the whole page again after every click. Values that must survive are in
  `st.session_state`.

**Exercise.** Add an endpoint `GET /metrics/{name}` that returns one definition, with a test for a
name that does not exist.

## 11. Docker and GitHub Actions

- `COPY requirements.txt` comes before the code, so that a code change does not install everything
  again.
- `depends_on` with `service_healthy` waits until the database answers, not only until it started.
- The container does not run as root.

**Exercise.** Make a branch, break a test on purpose, push it and look at the Actions page on GitHub.
