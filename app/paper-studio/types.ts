/** Shared types for Paper Studio. Matches feature2_plan.md section 10. */

export interface CourseOutcome {
  co_id: string;
  statement: string;
  blooms_level: number;
  topics: string[];
}

export interface CourseVersion {
  _id: string;
  course_code: string;
  course_title: string;
  status: "approved" | "draft";
  outcomes: CourseOutcome[];
}

export interface CoTested {
  co_id: string;
  min_marks: number;
}

export interface SectionGroup {
  /** Display label, e.g. "Q3" for a question with sub-parts, "Q1 / Q2" for an OR pair. */
  label: string;
  /** How many children a student answers; null or absent = all (sub-parts). */
  attempt?: number | null;
  children: SectionChild[];
}

/** A slot id such as "Q1", or a group (sub-parts or an OR pair). */
export type SectionChild = string | SectionGroup;

export interface PaperSection {
  name: string;
  /** How many of the children a student must attempt. */
  attempt: number;
  children: SectionChild[];
}

/** All slot ids under these children, in paper order. */
export function leafIds(children: SectionChild[]): string[] {
  return children.flatMap((child) =>
    typeof child === "string" ? [child] : leafIds(child.children),
  );
}

/** Display labels per slot id, e.g. { Q1a: "Q1 (a)" }. Plain slots map to themselves. */
export function slotLabels(sections: PaperSection[]): Record<string, string> {
  const labels: Record<string, string> = {};
  const walk = (child: SectionChild) => {
    if (typeof child === "string") {
      labels[child] = child;
    } else if (child.attempt) {
      child.children.forEach(walk);
    } else {
      child.children.forEach((qid, i) => {
        if (typeof qid === "string") {
          labels[qid] = `${child.label} (${String.fromCharCode(97 + i)})`;
        } else {
          walk(qid);
        }
      });
    }
  };
  for (const section of sections) section.children.forEach(walk);
  return labels;
}

export type QuestionSource = "uploaded" | "bank" | "modified" | "new";

export interface MarkingPoint {
  point: string;
  marks: number;
}

export type WrittenBy = "qwen-finetuned" | "qwen" | "gemini";

export interface JustificationCard {
  reason: string;
  marking_scheme: MarkingPoint[];
  model_answer: string;
}

export interface Question {
  /** null means an empty slot. */
  text: string | null;
  marks: number;
  co_id: string | null;
  blooms_level: number | null;
  tags_confirmed: boolean;
  source: QuestionSource | null;
  card: JustificationCard | null;
  image_data_url?: string | null;
  solver_summary?: string | null;
}

export interface AcceptedFlag {
  co_id: string;
  flag: FlagKind;
  reason: string;
  /** One-tap reason code from flagReasons.ts, or "other" for typed text. */
  reason_code?: string | null;
}

export interface Paper {
  _id: string;
  course_version_id: string;
  status: "draft" | "final";
  total_marks: number;
  cos_tested: CoTested[];
  sections: PaperSection[];
  questions: Record<string, Question>;
  accepted_flags: AcceptedFlag[];
}

export type FlagKind =
  | "missing"
  | "skippable"
  | "below_minimum"
  | "too_light"
  | "too_heavy"
  | "blooms_too_low"
  | "single_question";

export interface CoverageFlag {
  flag: FlagKind;
  /** For skippable / below_minimum: the questions a student picks to cause it. */
  example_questions?: string[];
}

export interface CoCoverage {
  co_id: string;
  marks: number;
  /** 0..1 share of printed marks. */
  share: number;
  question_ids: string[];
  blooms_levels: number[];
  /** Lowest marks any student can get tested on for this CO. */
  lowest_marks: number;
  flags: CoverageFlag[];
}

export interface CoverageReportData {
  printed_marks: number;
  cos: CoCoverage[];
}

export interface QuestionOption {
  option_id: string;
  source: QuestionSource;
  bank_question_id: string | null;
  text: string;
  marks: number;
  co_id: string;
  blooms_level: number;
  written_by: WrittenBy;
  /** null while the card is still being written. */
  card: JustificationCard | null;
  warnings: string[];
  image_data_url?: string | null;
  solver_summary?: string | null;
}

export interface SuggestedQuestion {
  id: string;
  text: string;
  marks: number;
  /** Closest CO first; two entries when the top two are close. */
  suggested_cos: string[];
  suggested_blooms: number;
}

export const BLOOMS_NAMES: Record<number, string> = {
  1: "Remember",
  2: "Understand",
  3: "Apply",
  4: "Analyze",
  5: "Evaluate",
  6: "Create",
};

export const FLAG_LABELS: Record<FlagKind, string> = {
  missing: "Missing",
  skippable: "Skippable",
  below_minimum: "Below minimum",
  too_light: "Too light",
  too_heavy: "Too heavy",
  blooms_too_low: "Bloom's too low",
  single_question: "Single question",
};

/** Flags shown in the error colour; the rest stay grey. */
export const SEVERE_FLAGS: FlagKind[] = ["missing", "skippable", "below_minimum"];

/** Question assistant (Build paper side panel): one instruction, one rewrite. */
export interface AssistTurn {
  instruction: string;
  text: string;
}

export interface AssistResult {
  text: string;
  suggested_blooms: number;
  warnings: string[];
  written_by: "qwen-finetuned" | "qwen" | "gemini";
}
