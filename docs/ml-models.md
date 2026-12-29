# Models and their results

The results are in [evals/results](../evals/results). Run the scripts again with
`python -m evals.evaluate_anomalies` and `python -m evals.evaluate_verdicts`. The second one takes
several minutes and changes the database only inside transactions that are rolled back. PostgreSQL
chooses the random orders, so results can differ by a case or two between runs.

## Where the right answers come from

Olist does not say which days were unusual. The scripts therefore change real data in a known way
and look at whether the system notices. Settings are chosen on 2017 days, and results are measured
on 2018 days. Black Friday and the strike of May 2018 are left out of both.

This has a weakness: I designed the faults and the checks. Real faults can look different, so
real results may be worse.

## 1. Is this day unusual?

### The statistical method, used in the application

    expected = median of the last 28 days, adjusted for the weekday
    score    = (real value - expected) / normal day-to-day movement

All steps use logarithms, so that half and double are equally far away. Medians are used because
one extreme day hardly moves them. Each day only uses days before it.

### Isolation Forest, for comparison

It builds 300 random trees on eight features: the distance from the expected value and the change
since yesterday, for four metrics. Days that are easy to separate get a high score.

### Result on 203 days of 2018, repeated 30 times with 508 changed days

| Method | Precision | Recall | F1 | ROC-AUC | False alarms per 30 days |
| --- | --- | --- | --- | --- | --- |
| Statistical, threshold 2.26 chosen on 2017 | 0.875 | 0.484 | 0.624 | 0.884 | 0.3 |
| Isolation Forest, threshold chosen on 2017 | 0.551 | 0.522 | 0.536 | 0.912 | 0.3 |
| **Statistical, threshold 3 (application)** | 0.989 | 0.356 | 0.524 | 0.884 | 0.0 |

- The goal of 80% recall was **not reached**. A normal day in this data moves so much that a fall
  of 25% does not stand out: only 5% of those days are found, against 71% of falls of 60%.
- The Isolation Forest orders the days slightly better (ROC-AUC), but its best threshold from 2017
  did not suit 2018 as well.
- The statistical method is used because its answer can be explained: value, expected value and
  limits. Threshold 3 was set by hand, so that people do not learn to ignore alarms.

## 2. Is it the business or the data?

Two ways to decide use the same evidence:

- **Rules**: a failed check means data problem; unusual with clean data means business change.
- **Random Forest**: 400 trees, trained on 144 simulated cases from 2017.

### Result on 144 cases of 2018 with known fault types

| | Rules | Random Forest |
| --- | --- | --- |
| Accuracy | 0.750 | 0.806 |
| Average F1 | 0.716 | 0.751 |
| F1 business change | 0.598 | 0.780 |
| F1 data problem | 0.983 | 0.926 |
| F1 not enough evidence | 0.568 | 0.545 |
| Quiet periods judged correctly | 23 of 24 | 12 of 24 |
| ROC-AUC | no probabilities | 0.920 |
| **Accuracy on 60 cases with fault types it never saw** | **0.600** | **0.350** |

Confusion matrix of the rules (rows are the truth):

| | Business change | Data problem | Not enough evidence |
| --- | --- | --- | --- |
| **Business change** | 26 | 1 | 33 |
| **Data problem** | 0 | 59 | 1 |
| **Not enough evidence** | 1 | 0 | 23 |

The Random Forest has the better average, and the application still uses the rules:

- The forest calls half of the quiet periods a change. The rules do that once in 24.
- It fails on fault types that were not in its training data. A new check protects the rules at
  once, while the forest needs new examples and training.
- A person can read the reason for a verdict.

The weakness of the rules is clear too: they miss 33 of 60 business changes. When only one state
or category changes, the total often stays in its normal range, although the breakdown shows it.

Two fault types are never found by the rules. Copies that arrive three hours later do not look
like copies. Rows that are lost evenly at all hours look exactly like fewer customers, and no
method can tell the difference from this data alone.

## 3. Which group is responsible?

A large state explains a large part of every change. The ranking therefore uses the group's **own
effect**: how far it moved from the general trend, as a share of the usual total.

In 36 cases in which one state or category was changed, that group was ranked first in 97% and in
the top three in 100%. These changes were large (a fall of 70% or more, or growth by 2 to 8 times),
so smaller ones will be harder.

## Real events

| Period | Verdict | Is it right? |
| --- | --- | --- |
| Black Friday, 24 Nov 2017 | Business change (+559% revenue) | Yes |
| Strike, 21 to 31 May 2018 | Business change (-46% orders) | Yes |
| 2 Aug 2018 | Data problem: 12 hours without orders | Yes, as far as the data shows |
| 3 to 9 Sep 2018, after the data ends | Data problem, four failed checks | Yes |
| 5 to 11 Mar 2018, a normal week | Not enough evidence | Yes |
| 22 to 24 Aug 2018, data fades out | Business change | **No**, the fall is too gradual for the checks |
