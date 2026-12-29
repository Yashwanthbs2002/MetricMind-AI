# Prompts

Prompts are files in [prompts/](../prompts), so that a change is visible in Git like a change in code.

| File | Used for | Answer |
| --- | --- | --- |
| [report.md](../prompts/report.md) | Investigation report | JSON that matches the `Report` class |
| [document_answer.md](../prompts/document_answer.md) | Question about documents | Short text with sources |
| [assistant.md](../prompts/assistant.md) | Assistant | Tool calls, then short text |

The model is `gemini-3.8-flash`. Another Gemini model can be set with `LLM_MODEL`.

## How the report prompt works

1. Code writes the result of the investigation as numbered facts: E1, E2 and so on. Passages from
   documents become D1, D2 and so on.
2. The prompt tells the model to use only these facts, to copy numbers and to name the ID of each
   fact it uses. The verdict is one of the facts.
3. Pydantic checks the structure of the answer.
4. `find_problems` checks the content. Every number must be in the evidence, allowing for rounding.
   Every ID must exist, and every finding needs one.
5. If something is wrong, the model receives the list of problems and gets one more try. After
   that, a template writes the report.

## What the checks cannot do

A number can be real and still be used in a wrong sentence, such as "orders fell to 1,176" when
they rose. The check finds invented numbers, not wrong meaning. For that reason the evidence is
always shown below the report.

## Cost control

- One report uses at most two model calls. One assistant question uses at most 8 tool calls, and
  the loop stops after about 60,000 tokens. The last call can go slightly above that.
- The dashboard shows the number of tokens for each answer.
- Set a budget limit in your Google account as well.
