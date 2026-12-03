# Healthcare Conversation Scoring & Prompt Evaluation

Malia Ramsey — November 2026

A reusable library of three structured prompts for scoring empathy,
communication clarity, and accuracy in healthcare conversations, plus a
small Python evaluator that runs them over a labelled set of synthetic
examples and writes a report.

All examples are synthetic, not real patient data.

## What it does

- **Empathy (v2):** Yes only if the agent explicitly acknowledges the
  customer's feeling or situation in words. No if the agent is only
  polite, procedural, or offers to help without acknowledging it.
- **Clarity (v1):** Yes only if the agent states what will happen next
  in plain language, in order, including what the patient needs to do,
  if anything.
- **Accuracy (v1):** Yes only if everything the agent states matches
  the record given, and the agent does not invent details. Guessing
  counts as No.

Each prompt uses the same structure: role, task, rules for what counts
as Yes / No, and a fixed output format (Yes / No, evidence with an
exact quote, reason in one line).

## Results — honest note on how they were produced

Labelled set: **18 synthetic examples, 10 Yes / 8 No**
(empathy 7, clarity 5, accuracy 6).

Final run: **18/18 correct live** — empathy 7/7, clarity 5/5, accuracy 6/6,
no misses, no false positives, no false negatives.

This run was **live, through the OpenAI API** (model `gpt-4o-mini`,
temperature 0, run December 2, 2026): the model itself applied each
prompt to each conversation, and `evaluate.py` compared the answers to
the expected labels and counted the matches. The 18 calls used 3,716
tokens, about $0.0009. The key is stored securely and is never in this
repo. An earlier manual run (prompts applied in chat, answers saved in
`ai_answers.csv`) also scored 18/18.

## How to run it

```bash
python evaluate.py --prompt all --dataset evaluation-examples.csv
python evaluate.py --prompt empathy_v2 --dataset evaluation-examples.csv
python evaluate.py --prompt empathy_v2 --dataset evaluation-examples.csv --output evaluation-report-empathy.md
```

`--mode live` calls the OpenAI API and needs an API key.
`run_live.py` runs the live mode using a key stored securely outside
the repo. Without a key, `--mode live` stops with a clear message
instead of crashing.
`--mode manual` (the default) uses `ai_answers.csv` and needs no key
and no cost.

The evaluator writes a report (`evaluation-report.md` by default)
with the overall score, the score per dimension, false Yes and false
No counted separately, and every miss listed with its expected and
actual answer. An unparseable reply or a failed call counts as a miss
and the run keeps going.

## Try it in your browser (Streamlit app)

**Live demo: https://healthcare-conversation-scoring.streamlit.app/** — deployed
December 3, 2026 on Streamlit Community Cloud and verified scoring
live (Example #3 scored Empathy: No, correct).

`streamlit_app.py` is a small web app around the same three prompts:
pick a dimension, paste a conversation in (plus the record, for
accuracy), and it shows the Yes / No score, the exact quote used as
evidence, and the reason in one line. It can also load any of the 18
labelled examples to try.

```bash
pip install -r requirements.txt
streamlit run streamlit_app.py
```

It needs an OpenAI API key: set `OPENAI_API_KEY` in the environment,
or add it in Streamlit secrets (on Streamlit Community Cloud: App
settings -> Secrets). No key is stored in this repo. The live app
above is already deployed from this repo with the key in Secrets.

## Files

- `evaluate.py` — the evaluator (prompts, CLI, loop, report)
- `run_live.py` — runs `evaluate.py` in live mode with a securely
  stored key
- `evaluation-examples.csv` — the 18 labelled examples
- `ai_answers.csv` — the manually scored answers used in manual mode
- `evaluation-report.md` — the report from the full 18/18 manual run
- `evaluation-report-live.md` — the report from the full 18/18 live run
- `live_calls.jsonl` — the raw model replies from the live run
- `portfolio-writeup-2026-11-30.md` — method, results, what worked,
  what failed (including empathy v1 → v2), and limits
- `streamlit_app.py` — a small web app around the same three prompts:
  paste a conversation in, get the Yes / No score with evidence and a
  reason (needs an OpenAI API key, set in the environment or in
  Streamlit secrets — no key in the repo)
- `requirements.txt` — what the Streamlit app needs (`streamlit`)

## What I learned

- Defining Yes / No in the prompt itself, instead of leaving it to
  tone or helpfulness. My first empathy draft (v1) had no rules and
  could have scored a helpful-but-not-empathetic reply as Yes.
  Example 3 — "This is the third time I've called about this." /
  "Okay, let me check that for you." — is polite and helpful but
  does not acknowledge the frustration, so it is No. V2 fixed that.
- Vague is a No for clarity, even when polite. A promise to explain
  later is not an explanation now.
- Partly right is still No for accuracy. One wrong fact fails the
  whole answer.

## Limits and next steps

Small, synthetic set (18 examples). The final run was live via the
OpenAI API, but the set is still small. Next steps: add more borderline
cases (accuracy is now balanced at 3 Yes / 3 No, so the next additions
could target any dimension), and re-test after any prompt change.
