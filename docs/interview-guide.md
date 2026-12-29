# Interview guide

Say these answers in your own words. Only say what you have understood and tried yourself.

## The project in one minute

> When a business number suddenly changes, the first question is whether the business changed or the
> data is broken. I built a system that finds unusual days, runs ten data checks, shows which group
> moved, and gives a verdict with evidence. A language model writes the explanation, but code makes
> the decision and checks every number the model writes. I measured it with simulated faults on 99,000
> real public orders. It recognised 98% of the data faults of known types, and it missed more than half
> of the business changes, mostly those in a single state or category. That is what I would improve
> next.

**Be open about these points**
- It is a personal project on public data. It has no real users and is not deployed.
- The faults are simulated, and the quality of Gemini's texts is only known after you run
  `evaluate_llm`.
- You used an AI assistant to help build it. If you are asked, say so, and then show that you
  understand the code. This is the reason for the exercises in the
  [learning guide](learning-guide.md).

## Loading and database

**What problem does it solve?** Files arrive twice, incomplete or with errors. The loader is safe to
repeat and keeps every refused row with its reasons.

**Why this way?** `COPY` into text tables, then SQL rules. The database checks 100,000 rows faster than
a Python loop, and text tables accept bad values, so they can be reported and not crash the load.

**Alternatives?** pandas `to_sql` is shorter but slow, and stops at the first bad row. Airflow or dbt
make sense with many sources and schedules, which this project does not have.

**What was difficult?** `customer_id` looks like a person but is new for each order. Counting it would
make every customer new. The person is `customer_unique_id`.

**How is it tested?** Load twice and compare; bad rows with two errors; a renamed column must change
nothing.

**In production?** A schedule, only new rows, alarms on failed loads, and row counts compared with the
source.

## Metrics

**Why SQL views?** One definition for all pages, checks and tools.

**A detail worth telling:** days without orders must give 0. A simple `GROUP BY` drops them, and then the
worst day is invisible. The query starts from a list of all days.

**Why is AOV not split by group?** Averages of groups do not add up to the total average, so a
"contribution" would be wrong.

## Anomaly detection

**How does it work inside?** Median of the last 28 days, corrected for the weekday, on logarithms. The
score is the distance divided by the usual movement, measured with the median absolute deviation.

**Why not mean and standard deviation?** Black Friday would raise both for weeks and hide later
problems.

**Why logarithms?** On a normal scale a fall can be at most 100%, while a rise has no limit. My first
version could not flag falls at all for this reason.

**Alternatives?** Isolation Forest, which I compared: better ROC-AUC (0.91 against 0.88), lower F1 at the
threshold chosen on 2017, and harder to explain. Prophet or an LSTM need more history and work, and the
main limit here is noise, not the model.

**Why is recall only 36%?** Normal days vary a lot, so a fall of 25% is not visible in one day. I chose
few false alarms. For more recall I would look at groups and at several days together, not only lower the
threshold.

**How did you avoid leakage?** Only earlier days are used, and a test proves it: changing later days must
not change earlier scores.

## Data quality and verdict

**How do you tell a data problem from a real change?** Faults leave traces: empty hours, copies, orders
without items, strange prices. A real change does not.

**When does it fail?** When rows are lost evenly. That looks the same as fewer customers. You need a count
from the source system.

**Rules or machine learning?** The Random Forest had the better average F1 (0.75 against 0.72). On fault
types it had never seen it fell to 35% accuracy, against 60% for the rules, and it called half of the
quiet periods a change. In this task, new kinds of faults are normal, so I kept the rules.

**Is 60% a fair number?** Partly. The model never saw these faults, but I knew them when I wrote the
checks. I say this openly.

## Root cause

**Why not show the group with the largest change?** São Paulo has about 40% of the orders, so it would
always win. I compare each group with the general trend.

**Is this causal?** No. It shows where the change is, not why. A cause needs an experiment or outside
information.

## Reports with a language model

**How do you prevent invented numbers?** The model only gets finished facts. It returns fields and names
its sources. Code compares every number with the facts, asks once more, and then uses a template.

**What does that not prevent?** A true number in a false sentence. That needs human reading or a second
model as a judge, which can also be wrong.

**Why Gemini and LangChain?** Gemini supports structured answers and tool calls. LangChain keeps the
provider in one file. I use only its core package.

## Document search

**Explain RAG simply.** Find the right passages first, then let the model answer only from them.

**Why these settings?** One passage per heading, because each section covers one subject. A small model
that runs on the computer, because 48 passages do not need a paid one.

**What did you learn?** Search by meaning was weak on dates. Adding word search raised the top 5 result
from 95% to 98%. That is one question out of 43, so I would not call it proven.

**With a million documents?** An index server such as pgvector or Qdrant, filters by date and access
rights, a second model that sorts the results again, and a larger set of test questions.

## Assistant

**What makes it an agent?** The model decides which check comes next. In the investigation page, the order
is fixed.

**When is an agent the wrong choice?** When the steps are always the same. That is why verdicts do not
depend on it.

**How do you keep it safe?** Its database account can only read, queries stop after 5 seconds, and there
are limits on steps and tokens. A user can put instructions into a question, but there is nothing
harmful it could run.

**Why no LangGraph?** One loop of about 60 lines is easier to read and test. I would use it for approvals
in the middle or several agents.

## API, tests and operation

**Why does the dashboard not read the database?** The rules then exist once, and another program can use
them too.

**How do you test something that uses an LLM?** The code around it with a fake model, in every push. The
model itself with a separate evaluation, repeated three times, because answers vary.

**What is missing for production?** User accounts, HTTPS, a schedule, monitoring of the system itself,
request limits and backups.

**What would you do differently?** Build the evaluation first. It showed that the total alone hides
changes in one state, and I would have designed the score per group from the start.

## Questions to practise

1. Draw what happens after a click on "Investigate".
2. Explain precision and recall with the numbers of this project.
3. A manager says: "36% recall is useless." What do you answer?
4. How would you add a second shop with another currency?
5. The API becomes slow. Where do you look first?
6. How would you notice that Gemini's reports became worse after a model update?

## For your résumé

Use only what you can explain. For example:

- Built a metric monitoring and root cause application (Python, PostgreSQL, FastAPI, Streamlit, Docker)
  on 99,000 public e-commerce orders, with more than 100 automated tests.
- Compared a rule-based method with a Random Forest on 204 simulated cases, and kept the rules because
  they handled unseen fault types better (60% against 35%).
- Built document search and a tool-calling assistant with Gemini, with a check that refuses reports with
  unsupported numbers.
