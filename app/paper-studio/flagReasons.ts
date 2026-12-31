/**
 * One-tap reasons for accepting a coverage flag (like picking a reason when
 * cancelling a ride). The code is saved with the text so later features can
 * act on it, e.g. "assessed_lab" means CO attainment comes from the lab exam.
 * Keep in step with backend/app/core/flag_reasons.py.
 */
import type { FlagKind } from "./types";

export const REASON_LABELS: Record<string, string> = {
  assessed_lab: "Tested in the lab or practical exam",
  assessed_assignment: "Tested in an assignment or unit test",
  not_taught: "Not taught yet this semester",
  choice_intended: "Student choice is intended here",
  low_weight: "Low weight by design",
  university_pattern: "Fixed by the university paper pattern",
  core_co: "Core CO, heavy by design",
  recall_intended: "Basic recall is intended here",
  higher_elsewhere: "Higher levels are tested elsewhere",
  one_question_enough: "One long question covers it",
};

export const FLAG_REASONS: Record<FlagKind, string[]> = {
  missing: ["assessed_lab", "assessed_assignment", "not_taught", "university_pattern"],
  skippable: ["choice_intended", "assessed_lab", "university_pattern"],
  below_minimum: ["assessed_lab", "low_weight", "university_pattern"],
  too_light: ["low_weight", "assessed_lab", "assessed_assignment"],
  too_heavy: ["core_co", "university_pattern"],
  blooms_too_low: ["recall_intended", "higher_elsewhere", "assessed_assignment"],
  single_question: ["one_question_enough", "assessed_lab", "university_pattern"],
};

export const OTHER_REASON = "other";
