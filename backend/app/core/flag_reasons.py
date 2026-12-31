"""One-tap reasons for accepting a coverage flag.

The screen shows these as chips; the code is stored next to the text so later
logic can act on it (e.g. "assessed_lab" = attainment comes from the lab exam,
"choice_intended" = suggest an OR twin). "other" = free text.
Keep in step with app/paper-studio/flagReasons.ts.
"""

REASON_LABELS = {
    "assessed_lab": "Tested in the lab or practical exam",
    "assessed_assignment": "Tested in an assignment or unit test",
    "not_taught": "Not taught yet this semester",
    "choice_intended": "Student choice is intended here",
    "low_weight": "Low weight by design",
    "university_pattern": "Fixed by the university paper pattern",
    "core_co": "Core CO, heavy by design",
    "recall_intended": "Basic recall is intended here",
    "higher_elsewhere": "Higher levels are tested elsewhere",
    "one_question_enough": "One long question covers it",
}

FLAG_REASONS = {
    "missing": ["assessed_lab", "assessed_assignment", "not_taught", "university_pattern"],
    "skippable": ["choice_intended", "assessed_lab", "university_pattern"],
    "below_minimum": ["assessed_lab", "low_weight", "university_pattern"],
    "too_light": ["low_weight", "assessed_lab", "assessed_assignment"],
    "too_heavy": ["core_co", "university_pattern"],
    "blooms_too_low": ["recall_intended", "higher_elsewhere", "assessed_assignment"],
    "single_question": ["one_question_enough", "assessed_lab", "university_pattern"],
}

OTHER = "other"
