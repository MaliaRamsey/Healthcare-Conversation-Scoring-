# Healthcare Conversation Scoring — Prompt Library and Evaluation

Malia Ramsey — training project, November 30, 2026 (updated December 2, 2026: set expanded to 18 examples and run live via the OpenAI API)
All examples are synthetic, not real patient data.

## What I built

Three scoring prompts for healthcare conversations, each in the same 4-part structure: role, task, rules for what counts as Yes / No, and a fixed output format (Yes / No, Evidence with an exact quote, Reason in one line).

- **Empathy (v2):** Yes only if the agent explicitly acknowledges the customer's feeling or situation in words. No if the agent is only polite, procedural, or offers to help without acknowledging it. Do not infer empathy from a friendly tone alone.
- **Clarity (v1):** Yes only if the agent states what will happen next in plain language, in order, including what the patient needs to do, if anything. No if the explanation is vague, missing steps, uses unexplained jargon, or leaves the patient unsure what happens next.
- **Accuracy (v1):** Yes only if everything the agent states matches the record given, and the agent does not invent details. No if the agent states a wrong date, amount, or detail, guesses instead of checking, or leaves a wrong detail uncorrected. If information is missing, the agent must say so — guessing counts as No.

## Method

I built a labelled set of 18 synthetic examples, 10 Yes / 8 No: empathy 7 (4 Yes / 3 No), clarity 5 (3 Yes / 2 No), accuracy 6 (3 Yes / 3 No).

Four more examples (#10–#13) were added on December 2, 2026 after I confirmed their expected answers, taking the set from 10 to 14. Four more (#14–#17) were added the same day after I confirmed their expected answers, taking the set from 14 to 18 — including two Accuracy Yes cases, which had been the thinnest part of the set (1 Yes / 3 No).

I then built a tiny Python evaluator (`evaluate.py`) that reads the set from `evaluation-examples.csv`, builds each prompt plus that conversation (plus the record, for accuracy), scores it, compares the Yes / No to the expected answer, and counts matches per dimension and overall, listing any misses.

Honest note on how it ran: the first runs were manual scoring counted by Python — the prompts were applied in chat, the answers saved in `ai_answers.csv`, and Python did the comparing and counting. On December 2, 2026 I ran the evaluator live through the OpenAI API (model `gpt-4o-mini`, temperature 0, key stored securely, no key in the repo): the model itself applied each prompt to each conversation, and Python compared the answers to the expected labels. The live run scored 18/18, matching the manual run. The 18 calls used 3,716 tokens, about $0.0009. The live report is `evaluation-report-live.md` and the raw model replies are saved in `live_calls.jsonl`.

## Results

| Dimension | Correct |
|---|---|
| Empathy | 7 / 7 |
| Clarity | 5 / 5 |
| Accuracy | 6 / 6 |
| **Overall** | **18 / 18** |

Misses: none in the final run. These are the live-run results (December 2, 2026); the earlier manual run also scored 18/18.

## Before / after

My first empathy draft (v1) had only a role and a task — no rules and no output format. It could have scored the borderline case as Yes just for being helpful.

Example 3: Patient: "This is the third time I've called about this." Agent: "Okay, let me check that for you." That is polite and helpful, but it does not acknowledge the frustration or the repeated calls, so the expected answer is No.

Adding explicit Yes / No rules and a fixed output format in v2 fixed that. Empathy v2 scored 3 / 3 on Examples 1–3, and 7 / 7 in the full 18-example run.

Clarity and accuracy v1 were tested the same way, both as No on their first test cases, both matching expected: clarity failed on vagueness ("We'll handle it through the usual process and someone will be in touch"), accuracy failed on wrong facts ("Your charge was $150 on Oct 20" vs. the record of $120 on Oct 15).

## What worked

- Defining Yes / No in the prompt itself, instead of leaving it to tone or helpfulness.
- Requiring an exact quote as evidence, so a score can be checked.
- For accuracy, giving the record with the prompt, and treating a guess as No.

## What failed, and what I learned

- **V1 was too loose.** Without rules, "helpful" looked like "empathetic." The fix was naming what counts, in words.
- **Vague is a No for clarity, even when polite.** A promise to explain later is not an explanation now.
- **Partly right is still No for accuracy.** Example 9: the agent got the referral question wrong by inventing an approval ("Yes, it was approved last week") when the record listed no referral status. Amount right and timing wrong is the same lesson — one wrong fact fails the whole answer.

## Limits and next steps

This is a small, synthetic set (18 examples), but the final run was live via the OpenAI API (see Method), not manual scoring. Next steps would be: add more borderline cases (accuracy is now balanced at 3 Yes / 3 No, so the next additions could target any dimension), and re-test after any prompt change to see if accuracy holds.

Files: `portfolio-progress-2026-11-29.md`, `evaluation-examples.csv`, `evaluate.py`, `ai_answers.csv`, `evaluation-report-live.md`, `live_calls.jsonl`, `run_live.py`
