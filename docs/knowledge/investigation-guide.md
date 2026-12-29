# How to investigate a metric change

## The order of work

1. Confirm the change: compare the period with the four earlier periods that start on the same
   weekday.
2. Check the data before looking for a business reason.
3. Find the groups that changed more than the general trend.
4. Look for a known event on the same dates.
5. Decide on a verdict, and write down what is still unknown.

## The three verdicts

"Business change" means the change is unusual and every data check passed. "Data problem" means
at least one data check failed. "Not enough evidence" means the metric stayed in its normal
range, or some checks are doubtful.

## What the anomaly score means

The score is the distance between the real value and the expected one, measured in normal
day-to-day movements. A score of 3 or more, up or down, is called unusual. The expected value
uses the last 28 days and the usual effect of the weekday.

## Reading a breakdown

A large state such as Sao Paulo almost always explains a large part of any change, because it
is large. The useful question is which group moved differently from the rest. The value "own
effect" shows this. If no group stands out, the change is broad.

## What the system cannot do

The system shows what changed and whether the data looks healthy. It cannot prove why something
happened. If rows are lost evenly at all hours, the result looks exactly like a real fall in
demand, and no check can see the difference. Compare with the source system in that case.

## Reviewing a verdict

An analyst can accept or correct each verdict, and add a note. The decision is saved with the
investigation.
