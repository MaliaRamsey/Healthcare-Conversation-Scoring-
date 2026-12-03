"""Healthcare Conversation Scoring — Streamlit app.

Malia Ramsey's third portfolio project (December 2026).

Try the same three prompts from `evaluate.py` — empathy, clarity, and
accuracy — on any conversation you paste in. Pick a dimension, paste
what the patient and the agent said (plus the record, for accuracy),
and the app sends the prompt to the OpenAI API and shows the Yes / No
score, the exact quote it used as evidence, and the reason in one line.

Run it:
    pip install -r requirements.txt
    streamlit run streamlit_app.py

It needs an OpenAI API key. Set it one of these ways:
  - an OPENAI_API_KEY environment variable, or
  - a Streamlit secret (on Streamlit Community Cloud: App settings ->
    Secrets, add OPENAI_API_KEY = "sk-...").
On this machine it can also use the securely stored key through the
local connector helper, if that file exists — no key is ever in this
file or in the repo.

All examples are synthetic, not real patient data.
"""

import csv
import json
import os
import subprocess
import sys

import streamlit as st

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from evaluate import MODEL, PROMPTS, build_message, call_ai, parse_yes_no

# Local connector helper (this machine only). Same helper run_live.py
# uses: it fetches the stored credential and calls the OpenAI API.
HELPER = "/home/hatch/workspace/custom-connectors/custom.openai/bin/chat_completion.py"


def get_api_key():
    """API key from Streamlit secrets, then the environment. None if unset."""
    try:
        key = st.secrets.get("OPENAI_API_KEY")
    except Exception:
        key = None
    return key or os.environ.get("OPENAI_API_KEY")


def call_ai_via_helper(prompt_text):
    """Call the API through the local connector helper (key stays vaulted)."""
    payload = {
        "model": MODEL,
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
        raise RuntimeError(proc.stderr.strip() or "helper call failed")
    data = json.loads(proc.stdout)
    return data["choices"][0]["message"]["content"]


def call_ai_anywhere(prompt_text):
    """One call, however the key is available. Raises a clear error if not."""
    key = get_api_key()
    if key:
        os.environ["OPENAI_API_KEY"] = key
        return call_ai(prompt_text)
    if os.path.exists(HELPER):
        return call_ai_via_helper(prompt_text)
    raise RuntimeError(
        "No OpenAI API key found. Set OPENAI_API_KEY in the environment "
        "or in Streamlit secrets (App settings -> Secrets)."
    )


def parse_reply(answer_text, dimension):
    """Pull Yes/No, Evidence, and Reason out of the model's reply."""
    verdict = parse_yes_no(answer_text, dimension)
    evidence = ""
    reason = ""
    for line in answer_text.splitlines():
        stripped = line.strip()
        if stripped.lower().startswith("evidence:"):
            evidence = stripped.split(":", 1)[1].strip().strip('"')
        elif stripped.lower().startswith("reason:"):
            reason = stripped.split(":", 1)[1].strip()
    return verdict, evidence, reason


def score_conversation(dimension, patient, agent, record):
    """Score one conversation. Returns (verdict, evidence, reason, reply, prompt)."""
    row = {
        "dimension": dimension,
        "patient": patient,
        "agent": agent,
        "record": record,
    }
    prompt_text = build_message(row)
    reply = call_ai_anywhere(prompt_text)
    verdict, evidence, reason = parse_reply(reply, dimension)
    return verdict, evidence, reason, reply, prompt_text


def load_examples():
    """The labelled set from evaluation-examples.csv, for the picker."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "evaluation-examples.csv")
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


DIMENSION_HELP = {
    "empathy": "Yes only if the agent explicitly acknowledges the customer's feeling or situation in words.",
    "clarity": "Yes only if the agent states what will happen next in plain language, in order, including what the patient needs to do.",
    "accuracy": "Yes only if everything the agent states matches the record given, and the agent does not invent details.",
}


def main():
    st.set_page_config(page_title="Healthcare Conversation Scoring", layout="centered")
    st.title("Healthcare Conversation Scoring")
    st.write(
        "Three prompts that score empathy, clarity, and accuracy in "
        "healthcare conversations — the same prompts and the same "
        "evaluator from my portfolio project. Paste a conversation in, "
        "pick a dimension, and see the score."
    )

    with st.sidebar:
        st.header("About this project")
        st.write(
            "A library of three structured prompts (role, task, Yes / No "
            "rules, fixed output format) plus a Python evaluator. "
            "Tested on 18 labelled synthetic examples: **18/18 correct "
            "live** through the OpenAI API (gpt-4o-mini, temperature 0) "
            "— empathy 7/7, clarity 5/5, accuracy 6/6."
        )
        st.write("All examples are synthetic, not real patient data.")

    examples = load_examples()
    options = ["Write my own conversation"] + [
        f"#{row['id']} — {row['dimension']} (expected {row['expected']})" for row in examples
    ]

    def load_example():
        choice = st.session_state.example_choice
        if choice.startswith("#"):
            row = examples[options.index(choice) - 1]
            st.session_state.patient = row["patient"]
            st.session_state.agent = row["agent"]
            st.session_state.record = row["record"]
            st.session_state.dimension = row["dimension"]

    st.selectbox(
        "Try a labelled example, or write your own",
        options,
        key="example_choice",
        on_change=load_example,
    )

    dimension = st.radio(
        "What should I score?",
        ["empathy", "clarity", "accuracy"],
        key="dimension",
        format_func=lambda d: d.capitalize(),
        help="Each dimension has its own prompt and Yes / No rules.",
    )
    st.caption(DIMENSION_HELP[dimension])

    patient = st.text_area(
        "What the patient said", key="patient", height=70,
        placeholder="e.g. This is the third time I've called about this.",
    )
    agent = st.text_area(
        "What the agent said", key="agent", height=70,
        placeholder="e.g. Okay, let me check that for you.",
    )
    record = st.text_area(
        "The record (only used for Accuracy)",
        key="record",
        height=70,
        placeholder="e.g. $120 charge on Oct 15, appears twice",
        help="Leave blank unless you are scoring accuracy — the accuracy prompt checks the agent's words against this record.",
    )

    if st.button("Score this conversation", type="primary"):
        if not patient.strip() or not agent.strip():
            st.warning("Type or pick a conversation first — I need both sides of it.")
            return
        with st.spinner("Asking the model…"):
            try:
                verdict, evidence, reason, reply, prompt_text = score_conversation(
                    dimension, patient.strip(), agent.strip(), record.strip()
                )
            except Exception as exc:
                st.error(f"Could not score that: {exc}")
                return
        if verdict == "Yes":
            st.success(f"**{dimension.capitalize()}: Yes**")
        elif verdict == "No":
            st.error(f"**{dimension.capitalize()}: No**")
        else:
            st.warning(f"**{dimension.capitalize()}: could not tell** — the reply did not include a clear Yes / No.")
        if evidence:
            st.write(f"**Evidence:** \"{evidence}\"")
        if reason:
            st.write(f"**Reason:** {reason}")
        with st.expander("See the full model reply"):
            st.code(reply)
        with st.expander("See the exact prompt that was sent"):
            st.code(prompt_text)


if __name__ == "__main__":
    main()
