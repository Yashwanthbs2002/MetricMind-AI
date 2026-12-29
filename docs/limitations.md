# Known limitations and next steps

## Limitations

**Data**
- One public dataset from 2016 to 2018. Nothing arrives live, so "monitoring" means replaying history.
- There are no visits and no marketing costs, so conversion and acquisition cost cannot be calculated.
- About 3% of customers return, so retention is not useful here.

**Detection**
- Falls of 40% or less on one day are usually missed (38% found), and so are rises of 50%. The goal of 80% recall was not reached.
- The first 98 days have no score, because the method needs history.
- A change in one small group is often shown in the breakdown but not marked as unusual.
- Slow changes over many weeks become the new normal and are not marked.

**Verdicts**
- They were measured with simulated faults that I designed.
- Rows lost evenly at all hours look like fewer customers. Only a comparison with the source system
  can show the difference.
- The gradual end of the data from 22 to 24 August 2018 is wrongly called a business change.
- Duplicate orders are only found when the copy has the same hour.

**Language model**
- Reports and the assistant were tested with a fake model. With Gemini, only the connection and the
  error handling were tested, not the quality.
- The number check finds invented numbers, not wrong meaning.
- Documents and questions must be in English for the best results.

**Operation**
- One shared access key, without user accounts or roles.
- Not deployed to a cloud service, and not tested with many users at once.

## Next steps, most useful first

1. Run `evals/evaluate_llm.py` with a Gemini key and add the results to the README.
2. Score every group as well as the total. This targets the largest weakness: 33 of 60 business
   changes were missed.
3. Compare each day's row count with a count from the source system, to find evenly lost rows.
4. Use the analysts' reviews as real training examples, and test the Random Forest again.
5. Schedule the loading and refresh, and send a message when a day is unusual.
6. User accounts, and a limit on requests per user.
