#!/usr/bin/env python3
"""Stage 1: send a course outcome to the decision endpoint and print its analysis."""

import os
import re
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent
ENV_FILE = ROOT / ".env"

DEFAULT_DECISION_URL = "https://integrate.api.nvidia.com/v1/systemone"
DEFAULT_DECISION_MODEL = "nvidia/nemotron-3.5-decision-8b"
DEFAULT_THRESHOLD = 0.5
DEFAULT_REGION_THRESHOLD = 0.5
MAX_CHOICE_OPTIONS = 256  # endpoint limit per choice/score question

# Each noul (yes/no) question asks whether that flaw applies to the course outcome.
# Question text and true/false descriptions are kept short, concrete, and parallel:
# the decision model reads each question on its own against the state, and its
# probabilities are sensitive to wording.
# (question id, criterion name, question, true description, false description)
CRITERIA = [
    (
        "not_an_outcome",
        "Not an outcome",
        "Is the text merely a topic, syllabus item, or activity list with no statement of what a student will be able to do?",
        "The text only lists topics, syllabus units, or class activities (e.g. 'Week 3: databases', 'lectures and labs', "
        "or 'singly and doubly linked lists') with no assessable student action or performance.",
        "The text states an assessable student action or skill (with or without the prefix 'Students will be able to'), "
        "e.g. 'Implement linked lists' or 'Analyze sorting complexity'.",
    ),
    (
        "non_observable_verb",
        "Non-observable verb",
        "Is the main action verb non-observable or unmeasurable, such as 'understand', 'know', 'learn', or 'appreciate'?",
        "The main verb describes an internal mental state that cannot be directly observed or graded, e.g. 'understand', "
        "'know', 'learn', 'appreciate', 'grasp', or 'be aware of'.",
        "The main verb describes an observable, verifiable performance, e.g. 'define', 'explain', 'implement', "
        "'calculate', 'solve', 'analyze', 'evaluate', or 'design'. Ignore non-verb mentions.",
    ),
    (
        "missing_object",
        "Missing object",
        "Does the main action verb lack any concrete object, topic, or content to act on?",
        "The main verb has nothing specific to act on, leaving the performance undefined, e.g. 'Students will be able to analyze.' "
        "or 'Demonstrate effectively.'",
        "The main verb acts on a stated object, concept, or task, e.g. 'analyze database schemas' or "
        "'implement linked lists using dynamic pointer allocation'.",
    ),
    (
        "compound_outcome",
        "Compound outcome",
        "Does the course outcome require two or more separate action verbs (distinct assessable tasks), rather than one action verb applied to a compound topic or list of items?",
        "Two or more distinct action verbs or separate assessable performances are combined in one outcome, e.g. "
        "'design a schema and evaluate its performance' or 'implement sorting algorithms and analyze their complexity'. "
        "A student could clearly pass one task and fail the other.",
        "There is only one main action verb / one core performance, even if it acts on multiple related nouns, "
        "subtopics, variants, or tools joined by 'and' or 'using' — e.g. 'implement singly and doubly linked lists "
        "using dynamic pointer allocation' or 'analyze time and space complexity' is NOT a compound outcome.",
    ),
    (
        "ambiguity",
        "Ambiguity",
        "Does the wording leave the core task or target genuinely unclear, supporting two or more conflicting interpretations?",
        "Key wording is vague or double-meaning so an assessor and student could reasonably pursue completely different tasks, "
        "e.g. 'handle data properly' or 'work with systems'.",
        "The wording has one clear technical meaning in context, even if it uses standard domain phrases like "
        "'dynamic pointer allocation', 'asymptotic notation', or 'balanced retrieval'.",
    ),
    (
        "scope_error",
        "Scope error",
        "Is the scope of the course outcome clearly unrealistic for a single course unit — either impossibly broad or trivially narrow?",
        "The scope spans an entire discipline (e.g. 'master all of computer science') or is trivially minor "
        "(e.g. 'open a text editor').",
        "The scope matches a normal single-module or course-level topic, such as implementing linked lists, "
        "normalizing database relations, or analyzing CPU scheduling.",
    ),
    (
        "vague_quantifiers",
        "Vague quantifiers",
        "Does the course outcome use imprecise quantifier words such as 'some', 'several', 'many', 'few', 'various', 'appropriate', or 'etc.'?",
        "The outcome explicitly contains vague quantifier or degree words such as 'some', 'several', 'many', 'few', "
        "'various', 'appropriate', 'suitable', 'properly', or 'etc.' instead of specific terms or counts.",
        "The outcome contains no vague quantifier words; any quantities or qualifiers are specific technical terms or absent.",
    ),
]

QUESTIONS = {
    qid: {
        "type": "noul",
        "instructions": question,
        "criteria": {"true": true_desc, "false": false_desc},
    }
    for qid, _, question, true_desc, false_desc in CRITERIA
}

# Follow-up choice questions: which region of the course outcome causes a flagged flaw?
REGION_INSTRUCTIONS = {
    "not_an_outcome": "Which word or phrase in the course outcome names a topic or activity rather than an assessable student action?",
    "non_observable_verb": "Which word or phrase in the course outcome is a main verb such as 'understand' or 'know' that cannot be observed or measured?",
    "missing_object": "Which word or phrase in the course outcome is an action verb with no concrete object after it?",
    "compound_outcome": "Which word or phrase in the course outcome introduces a SECOND distinct action verb or separate performance (NOT just a paired noun, variant, or tool like 'and doubly linked lists')?",
    "ambiguity": "Which word or phrase in the course outcome makes the core task genuinely unclear or open to conflicting interpretations?",
    "scope_error": "Which word or phrase in the course outcome makes the scope impossibly broad for one course or trivially narrow?",
    "vague_quantifiers": "Which word or phrase in the course outcome is an imprecise quantifier word such as 'some', 'several', 'many', 'various', 'appropriate', or 'etc.'?",
}
NONE_REGION = "No specific word or phrase; the flaw is absent or applies to the outcome as a whole."


def get_config():
    api_key = os.environ.get("NVIDIA_API_KEY", "").strip()
    if not api_key:
        sys.exit("Missing NVIDIA_API_KEY (set it in .env)")
    return {
        "api_key": api_key,
        "url": os.environ.get("DECISION_API_URL", "").strip() or DEFAULT_DECISION_URL,
        "model": os.environ.get("DECISION_MODEL", "").strip() or DEFAULT_DECISION_MODEL,
        "context": os.environ.get("CONTEXT_PROMPT", "").strip(),
    }


def get_threshold(name, default):
    raw = os.environ.get(name, "").strip()
    try:
        return float(raw) if raw else default
    except ValueError:
        sys.exit(f"{name} must be a number between 0 and 1.")


def build_spans(text):
    """Candidate regions of the verbatim: each word and each adjacent word pair."""
    words = [(m.start(), m.end()) for m in re.finditer(r"[^\W_][\w'’\-]*", text)]
    spans = [
        (f"w{i}", text[start:end], start, end, f'"{text[start:end]}" (word {i + 1})')
        for i, (start, end) in enumerate(words)
    ]
    pairs = [
        (
            f"w{i}_{i + 1}",
            text[words[i][0] : words[i + 1][1]],
            words[i][0],
            words[i + 1][1],
            f'"{text[words[i][0]:words[i + 1][1]]}" (words {i + 1}-{i + 2})',
        )
        for i in range(len(words) - 1)
    ]
    if len(spans) + len(pairs) + 1 > MAX_CHOICE_OPTIONS:
        return spans[: MAX_CHOICE_OPTIONS - 1]  # fall back to single words only
    return spans + pairs


def decision_request(config, state, questions):
    payload = {"model": config["model"], "state": state, "questions": questions}
    try:
        response = requests.post(
            config["url"],
            headers={"Authorization": f"Bearer {config['api_key']}"},
            json=payload,
            timeout=30,
        )
        response.raise_for_status()
    except requests.RequestException as exc:
        detail = exc.response.text if exc.response is not None else exc
        sys.exit(f"Decision request failed: {detail}")
    return response.json().get("answers", {})


def load_env(path):
    """Load KEY=VALUE pairs from .env without overriding variables already set."""
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        os.environ.setdefault(key, value.replace("\\n", "\n"))


def build_state(course_outcome, context):
    # JSON state keeps the verbatim outcome cleanly separated from extra context.
    state = {"course_outcome": course_outcome}
    if context:
        state["additional_context"] = context
    return state


def analyze(course_outcome):
    config = get_config()
    state = build_state(course_outcome, config["context"])
    return decision_request(config, state, QUESTIONS)


def find_regions(course_outcome, flagged, spans):
    """Follow-up request: one choice question per flagged criterion, over the same state."""
    config = get_config()
    questions = {}
    for qid in flagged:
        criteria = {"none": NONE_REGION}
        criteria.update({sid: desc for sid, _, _, _, desc in spans})
        questions[f"{qid}_region"] = {
            "type": "choice",
            "instructions": REGION_INSTRUCTIONS[qid],
            "criteria": criteria,
        }
    state = build_state(course_outcome, config["context"])
    return decision_request(config, state, questions)


def pick_regions(region_answers, flagged, spans, threshold):
    """Highest-probability non-overlapping spans at or above threshold."""
    by_id = {sid: (start, end) for sid, _, start, end, _ in spans}
    hits = []
    for qid in flagged:
        answer = region_answers.get(f"{qid}_region", {})
        probabilities = answer.get("probabilities") or {}
        if probabilities:
            chosen = [
                (sid, p)
                for sid, p in probabilities.items()
                if sid != "none" and sid in by_id and p >= threshold
            ]
        else:
            choice = answer.get("choice")
            chosen = [(choice, 1.0)] if choice in by_id else []
        for sid, p in chosen:
            start, end = by_id[sid]
            hits.append((start, end, qid, p))

    picked = []
    for hit in sorted(hits, key=lambda h: -h[3]):
        start, end = hit[0], hit[1]
        if all(end <= s or start >= e for s, e, _, _ in picked):
            picked.append(hit)
    return sorted(picked)


def annotate(text, spans):
    out, pos = [], 0
    for start, end in spans:
        out.append(text[pos:start])
        out.append(f"[[{text[start:end]}]]")
        pos = end
    out.append(text[pos:])
    return "".join(out)


def main():
    load_env(ENV_FILE)
    if len(sys.argv) > 1:
        course_outcome = " ".join(sys.argv[1:]).strip()
    elif not sys.stdin.isatty():
        course_outcome = sys.stdin.read().strip()
    else:
        sys.exit('Usage: python analyze.py "Students will be able to ..."  (or pipe the CO on stdin)')
    if not course_outcome:
        sys.exit("Empty course outcome.")

    threshold = get_threshold("DECISION_THRESHOLD", DEFAULT_THRESHOLD)
    region_threshold = get_threshold("REGION_THRESHOLD", DEFAULT_REGION_THRESHOLD)

    answers = analyze(course_outcome)

    print(f"Course outcome: {course_outcome}\n")
    flagged = []
    for qid, name, *_ in CRITERIA:
        probability = answers.get(qid, {}).get("noul")
        if probability is None:
            print(f"{name:<22} {'n/a':>6}  no answer")
        else:
            verdict = "FLAG" if probability >= threshold else "clear"
            if verdict == "FLAG":
                flagged.append(qid)
            print(f"{name:<22} {probability:>6.2f}  {verdict}")

    print(f"\nFLAG = probability >= {threshold:.2f} that the criterion applies.")

    if flagged:
        spans = build_spans(course_outcome)
        region_answers = find_regions(course_outcome, flagged, spans)
        picked = pick_regions(region_answers, flagged, spans, region_threshold)
        names = {qid: name for qid, name, *_ in CRITERIA}
        if picked:
            print("\nFlagged regions:")
            for start, end, qid, probability in picked:
                print(f'  {names[qid]:<22} {probability:.2f}  "{course_outcome[start:end]}"')
            print(f"\n{annotate(course_outcome, [(s, e) for s, e, _, _ in picked])}")
        else:
            print(f"\nNo region reached probability >= {region_threshold:.2f} for the flagged criteria.")


if __name__ == "__main__":
    main()
