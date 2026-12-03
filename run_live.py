#!/usr/bin/env python3
"""Run evaluate.py in live mode using the stored custom.openai credential.

evaluate.py's --mode live reads OPENAI_API_KEY from the environment, but
Malia's key lives in the Secure Vault, not in an environment variable.
This runner patches evaluate.call_ai to call the OpenAI API through the
custom.openai connector helper (which gets the credential via the
surrogate exchange), then runs evaluate.py's own main() so all the
counting, per-dimension scores, and report writing stay in one place.

The live report goes to evaluation-report-live.md so the manual-mode
report (evaluation-report.md) is kept as-is for comparison. Every raw
model reply is also appended to live_calls.jsonl as an audit trail.
"""

import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import evaluate

HELPER = "/home/hatch/workspace/custom-connectors/custom.openai/bin/chat_completion.py"
LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "live_calls.jsonl")


def call_ai_via_connector(prompt_text):
    payload = {
        "model": evaluate.MODEL,
        "messages": [{"role": "user", "content": prompt_text}],
        "temperature": 0,
    }
    proc = subprocess.run(
        [sys.executable, HELPER],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        timeout=90,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or "chat completion helper failed")
    data = json.loads(proc.stdout)
    reply = data["choices"][0]["message"]["content"]
    with open(LOG, "a") as f:
        f.write(json.dumps({"prompt": prompt_text, "reply": reply, "usage": data.get("usage")}) + "\n")
    return reply


evaluate.call_ai = call_ai_via_connector
# Sentinel only: passes evaluate.py's guard that a key is set. This is
# not a real key — the real credential stays in the Secure Vault and is
# only used inside the connector helper.
os.environ["OPENAI_API_KEY"] = "stored-in-secure-vault"
sys.argv = [
    "evaluate.py",
    "--prompt", "all",
    "--dataset", "evaluation-examples.csv",
    "--mode", "live",
    "--output", "evaluation-report-live.md",
]
evaluate.main()
