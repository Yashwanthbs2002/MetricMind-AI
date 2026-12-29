# Problem and requirements

## The business problem

A dashboard shows that orders fell by 40%. Two very different things can be behind it: customers
bought less, or some of the data did not arrive. Both look the same on the chart. An analyst has
to check load times, duplicates, regions and categories by hand. If they skip the data check, a
team may react to a problem that does not exist.

MetricMind AI does these checks in a fixed order and shows the evidence.

**Who it is for:** a data or business analyst who has to answer "why did this number change?".

**What it does not do:** it does not forecast, does not repair data and does not prove causes.

## Functional requirements

| | Requirement | Status |
| --- | --- | --- |
| FR1 | Load orders from CSV files or a database, and reject invalid rows with a reason | Done |
| FR2 | A second load of the same data changes nothing | Done |
| FR3 | Daily and weekly metrics from one definition | Done |
| FR4 | Mark unusual values and show the expected range | Done |
| FR5 | Find missing, duplicate, empty, late and changed data | Done |
| FR6 | Split a change by region, category, product and customer group | Done for metrics that add up |
| FR7 | Give one of three verdicts with the evidence | Done |
| FR8 | Write a structured report that code checks | Done; quality with Gemini not measured |
| FR9 | Search documents and cite the source | Done |
| FR10 | An assistant that runs read-only checks and shows each step | Done; quality with Gemini not measured |
| FR11 | An analyst can accept or correct a verdict | Done |
| FR12 | Protect features that cost money | Done with one shared key, without user accounts |

## Non-functional requirements

| Requirement | Status |
| --- | --- |
| Dashboard data in under 2 seconds | Measured on one computer: stored metrics in about 0.01 s, data checks in under 1 s |
| An investigation in under 60 seconds | Measured: 1 to 2 s without a language model |
| Monitoring works when the language model does not | Done |
| The assistant cannot change data | Done: its own database account can only read |
| Limits on steps and tokens | Done: 8 tool calls and about 60,000 tokens per question |
| Each number in a report can be traced | Done: code compares every number with the evidence |
| Tests on every push | Done with GitHub Actions |
| One command starts everything | Done with Docker Compose |
