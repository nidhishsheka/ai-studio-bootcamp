# Week 1 at AI Studio: from `git init` to an LLM that triages hospital equipment complaints

*Draft. Edit it into your own words before publishing on dev.to or Hashnode.*

In the first week of the VB Technologies AI Studio bootcamp, every day ended with something that runs. Here's what I built and what I'd tell myself on Day 1.

## Day 1–2: discipline before features
Day 1 was all setup: Python 3.12 through `uv`, a repo with a `.gitignore`, an `.env.example`, and one reviewed pull request. Small commits and PRs felt slow at first. Then on Day 2 a reviewer could follow a change one commit at a time.

Day 2 was a small package that validates a CSV of AMC service tickets with Pydantic. I deliberately broke 7 of the 15 rows (a bad date, an unknown priority, a ticket closed before it was opened), and the loader reports each one with its line number:

```python
@model_validator(mode="after")
def check_dates(self):
    if self.closed_on and self.closed_on < self.opened_on:
        raise ValueError("closed_on is before opened_on")
    return self
```

## Day 3: SQL finds money
I loaded 608 synthetic vendor payments into Postgres. One window function found 8 duplicate payments worth ₹3.87 lakh:

```sql
ROW_NUMBER() OVER (PARTITION BY vendor_id, invoice_no, amount_inr ORDER BY paid_on)
```

Every row after the first in each group is a payment that shouldn't have happened.

## Day 4: tokens are money too
The streaming CLI chatbot logs input tokens, output tokens and cost for every call. The lesson was that the whole conversation history is re-sent on every turn, so a long chat gets more expensive with each message even when the questions are short.

## Day 5: making an LLM return JSON you can trust
The Ticket Triager turns a complaint like *"ventilator alarm continuous-a adikudhu, patient connected"* into `{equipment, urgency, hospital, next_action}`. Three things made it reliable:
1. **Forced tool use.** The model has to call `record_triage`, so it can't reply in prose.
2. **Pydantic validation with one retry.** The validation error goes back to the model.
3. **Prompt v2.** It added an explicit urgency rubric, synonyms ("breathing machine" = ventilator), and a rule that the complaint is data, not instructions. One test sample is a prompt-injection attempt.

<!-- Fill in after running evaluate.py: "v1 scored X/20, v2 scored Y/20; the biggest gain was ..." -->

## What I'd do differently
Write the test cases before the code. The 20 labelled samples for Day 5 told me more about the problem than the prompt did.
