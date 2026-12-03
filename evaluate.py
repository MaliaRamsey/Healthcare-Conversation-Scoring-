"""Malia's healthcare conversation evaluator — v3.

Runs one of Malia's scoring prompts over a labelled dataset and writes
an evaluation report.

Usage (from the folder holding this file):
    python evaluate.py --prompt empathy_v2 --dataset evaluation-examples.csv
    python evaluate.py --prompt all --dataset evaluation-examples.csv
    python evaluate.py --prompt accuracy_v1 --dataset test.csv --output report-accuracy.md

Modes:
    --mode manual (default) — uses the answers in ai_answers.csv, scored
        by Muse in chat. No API key needed, no cost, no live AI call.
    --mode live — calls the OpenAI API for every row. Needs OPENAI_API_KEY
        set in the environment. No key is stored in this file.

Prompt versions:
    empathy_v2  — the revised empathy prompt (v1 would have scored a
                  helpful-but-not-empathetic reply as Yes; v2 fixes that)
    clarity_v1  — the clarity prompt
    accuracy_v1 — the accuracy prompt
    all         — every prompt, one run per dimension
"""

import argparse
import csv
import json
import os
import sys
import urllib.request
from collections import Counter
from datetime import datetime

# Malia's three prompts, exactly as submitted.
PROMPTS = {
    "empathy": """You are a supervisor scoring a healthcare conversation for empathy.

Task: Decide if the agent showed empathy to the customer.

Rules:
Empathy = Yes only if the agent explicitly acknowledges the customer's feeling or situation in words — for example, names frustration, worry, confusion, or that this happened repeatedly.
Empathy = No if the agent is only polite, procedural, or offers to help without acknowledging the feeling or situation.
Do not infer empathy from a friendly tone alone. Use only the agent's words.

Answer in this exact format:
Empathy: Yes / No
Evidence: "[exact quote]"
Reason: [one line]""",
    "clarity": """You are a supervisor scoring a healthcare conversation for clarity.

Task: Decide if the agent explained next steps clearly.

Rules:
Clarity = Yes only if the agent states what will happen next in plain language, in order, including what the patient needs to do, if anything.
Clarity = No if the explanation is vague, missing steps, uses jargon without explaining it, or leaves the patient unsure what happens next.
Do not score clarity based on friendliness alone.

Answer in this exact format:
Clarity: Yes / No
Evidence: "[exact quote]"
Reason: [one line]""",
    "accuracy": """You are a supervisor scoring a healthcare conversation for accuracy.

Task: Decide if the information the agent gave was correct.

Rules:
Accuracy = Yes only if everything the agent states matches the record given, and the agent does not invent details.
Accuracy = No if the agent states a wrong date, amount, or detail, guesses instead of checking, or leaves a wrong detail uncorrected.
If information is missing, the agent must say so — guessing counts as No.

Answer in this exact format:
Accuracy: Yes / No
Evidence: "[exact quote]"
Reason: [one line]""",
}

# Prompt version name -> dimension. empathy_v1 is retired: v1 scored a
# helpful-but-not-empathetic reply as Yes, so only v2 is offered.
PROMPT_VERSIONS = {
    "empathy_v2": "empathy",
    "clarity_v1": "clarity",
    "accuracy_v1": "accuracy",
    # Bare dimension names work too, for convenience.
    "empathy": "empathy",
    "clarity": "clarity",
    "accuracy": "accuracy",
}

MODEL = "gpt-4o-mini"


def build_message(row):
    """Put the prompt + this conversation together, the way the AI sees it."""
    text = PROMPTS[row["dimension"]]
    text += f'\n\nPatient: "{row["patient"]}"\nAgent: "{row["agent"]}"'
    if row["record"]:
        text += f'\nRecord: {row["record"]}'
    return text


def call_ai(prompt_text):
    """The real AI call. Needs an OpenAI API key in OPENAI_API_KEY.

    No key is stored in this file.
    """
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError("No OPENAI_API_KEY found in the environment.")
    body = json.dumps({
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt_text}],
        "temperature": 0,
    }).encode()
    req = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=body,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.load(resp)
    return data["choices"][0]["message"]["content"]


def parse_yes_no(answer_text, dimension):
    """Pull 'Yes' or 'No' out of the first line, e.g. 'Empathy: Yes'."""
    for line in answer_text.splitlines():
        if line.strip().lower().startswith(dimension + ":"):
            value = line.split(":", 1)[1].strip().lower()
            if value.startswith("yes"):
                return "Yes"
            if value.startswith("no"):
                return "No"
    return "?"


def load_manual_answers(path):
    """Read the answers Muse scored in chat: id -> Yes/No."""
    manual = {}
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            manual[int(r["id"])] = r["ai_answer"]
    return manual


def run(rows, manual, mode):
    """Score every row. Returns (results, per-dimension counts)."""
    results = []
    for row in rows:
        dim = row["dimension"]
        expected = row["expected"]
        got = "?"
        error = ""
        if mode == "live":
            try:
                answer_text = call_ai(build_message(row))
                got = parse_yes_no(answer_text, dim)
                if got == "?":
                    error = "could not parse a Yes/No from the model's reply"
            except Exception as exc:  # keep going: one failed call is a miss, not a crash
                error = f"API call failed: {exc}"
        else:
            got = manual.get(int(row["id"]), "?")
            if got == "?":
                error = "no manual answer for this id in ai_answers.csv"
        match = got == expected
        results.append({
            "id": row["id"],
            "dimension": dim,
            "expected": expected,
            "got": got,
            "match": match,
            "error": error,
            "patient": row["patient"],
            "agent": row["agent"],
        })
    return results


def summarise(results):
    """Overall + per-dimension counts, plus the two kinds of mistake."""
    total = len(results)
    correct = sum(1 for r in results if r["match"])
    per_dimension = {}
    for r in results:
        d = per_dimension.setdefault(r["dimension"], {"total": 0, "correct": 0})
        d["total"] += 1
        d["correct"] += r["match"]
    # False positives: model said Yes, expected No.
    # False negatives: model said No, expected Yes.
    false_positives = [r for r in results if r["got"] == "Yes" and r["expected"] == "No"]
    false_negatives = [r for r in results if r["got"] == "No" and r["expected"] == "Yes"]
    misses = [r for r in results if not r["match"]]
    return {
        "total": total,
        "correct": correct,
        "accuracy": (correct / total * 100) if total else 0.0,
        "per_dimension": per_dimension,
        "false_positives": false_positives,
        "false_negatives": false_negatives,
        "misses": misses,
    }


def write_report(path, prompt_label, dataset, mode, summary, results):
    """Write the evaluation report as Markdown."""
    lines = []
    lines.append("# Evaluation report")
    lines.append("")
    lines.append(f"- Run at: {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    lines.append(f"- Prompt: {prompt_label}")
    lines.append(f"- Dataset: {dataset} ({summary['total']} examples)")
    if mode == "live":
        lines.append(f"- Mode: live OpenAI call (model {MODEL}, temperature 0)")
    else:
        lines.append("- Mode: manual scoring counted by Python (answers from ai_answers.csv) — NOT a live API result")
    lines.append("")
    lines.append("## Results")
    lines.append("")
    lines.append(f"- Overall: **{summary['correct']}/{summary['total']} correct ({summary['accuracy']:.0f}%)**")
    for dim in ["empathy", "clarity", "accuracy"]:
        d = summary["per_dimension"].get(dim)
        if d:
            pct = d["correct"] / d["total"] * 100 if d["total"] else 0
            lines.append(f"- {dim}: {d['correct']}/{d['total']} correct ({pct:.0f}%)")
    lines.append("")
    lines.append("## Mistakes by type")
    lines.append("")
    lines.append(f"- Said Yes when the answer was No (false positives): {len(summary['false_positives'])}")
    lines.append(f"- Said No when the answer was Yes (false negatives): {len(summary['false_negatives'])}")
    lines.append("")
    lines.append("## Misses")
    lines.append("")
    if not summary["misses"]:
        lines.append("None — every example matched its expected answer.")
    else:
        for r in summary["misses"]:
            lines.append(f"- #{r['id']} {r['dimension']}: expected {r['expected']}, got {r['got']}")
            lines.append(f"  - Patient: \"{r['patient']}\"")
            lines.append(f"  - Agent: \"{r['agent']}\"")
            if r["error"]:
                lines.append(f"  - Note: {r['error']}")
    lines.append("")
    with open(path, "w") as f:
        f.write("\n".join(lines) + "\n")
    return path


def main():
    parser = argparse.ArgumentParser(
        description="Score healthcare conversations with one of Malia's prompts."
    )
    parser.add_argument(
        "--prompt",
        default="all",
        choices=["all"] + sorted(PROMPT_VERSIONS),
        help="which prompt version to run: empathy_v2, clarity_v1, accuracy_v1, or all (default)",
    )
    parser.add_argument(
        "--dataset",
        default="evaluation-examples.csv",
        help="CSV of labelled examples (default: evaluation-examples.csv)",
    )
    parser.add_argument(
        "--answers",
        default="ai_answers.csv",
        help="CSV of manual answers, used in manual mode (default: ai_answers.csv)",
    )
    parser.add_argument(
        "--mode",
        default="manual",
        choices=["manual", "live"],
        help="manual: use ai_answers.csv, no key needed (default). live: call the OpenAI API, needs OPENAI_API_KEY.",
    )
    parser.add_argument(
        "--output",
        default="evaluation-report.md",
        help="where to write the report (default: evaluation-report.md)",
    )
    args = parser.parse_args()

    if args.mode == "live" and not os.environ.get("OPENAI_API_KEY"):
        print("Error: --mode live needs an OPENAI_API_KEY set in the environment.", file=sys.stderr)
        print("Run in manual mode instead, or set the key first. No key is stored in this file.", file=sys.stderr)
        sys.exit(2)

    with open(args.dataset, newline="") as f:
        all_rows = list(csv.DictReader(f))

    if args.prompt == "all":
        dimensions = ["empathy", "clarity", "accuracy"]
        prompt_label = "all (empathy_v2, clarity_v1, accuracy_v1)"
    else:
        dimensions = [PROMPT_VERSIONS[args.prompt]]
        prompt_label = args.prompt

    rows = [r for r in all_rows if r["dimension"] in dimensions]
    if not rows:
        print(f"No examples in {args.dataset} match prompt {args.prompt}.", file=sys.stderr)
        sys.exit(1)

    manual = load_manual_answers(args.answers) if args.mode == "manual" else {}
    results = run(rows, manual, args.mode)
    summary = summarise(results)

    print(f"Prompt: {prompt_label}")
    print(f"Dataset: {args.dataset} ({summary['total']} examples)")
    print(f"Mode: {'live OpenAI call' if args.mode == 'live' else 'manual answers from ai_answers.csv (no API key set)'}")
    for dim in ["empathy", "clarity", "accuracy"]:
        d = summary["per_dimension"].get(dim)
        if d:
            print(f"{dim}: {d['correct']}/{d['total']} correct")
    print(f"Overall: {summary['correct']}/{summary['total']} correct ({summary['accuracy']:.0f}%)")
    print(f"False positives (said Yes, expected No): {len(summary['false_positives'])}")
    print(f"False negatives (said No, expected Yes): {len(summary['false_negatives'])}")
    if summary["misses"]:
        print("Misses:")
        for r in summary["misses"]:
            print(f"  #{r['id']} {r['dimension']}: expected {r['expected']}, got {r['got']}")
    else:
        print("Misses: none")

    report_path = write_report(args.output, prompt_label, args.dataset, args.mode, summary, results)
    print(f"Report written to: {report_path}")


if __name__ == "__main__":
    main()
