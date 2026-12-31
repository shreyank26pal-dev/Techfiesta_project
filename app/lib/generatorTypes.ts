import type {
  ApiCourseOutcome,
  CoSettingOption,
  CoSystemOneAnalyzeResponse,
  ModelRoutingTelemetry,
} from "./obeApi";

export type Goal = "analyze" | "improve" | "generate";

export interface DraftOutcomeInput {
  co_code: string;
  statement: string;
}

export interface SaveItem {
  co_code: string;
  statement: string;
  bloom_target_level: string;
  quality_score?: number;
}

export type GeneratorResult =
  | { kind: "analyze"; analysis: CoSystemOneAnalyzeResponse }
  | {
      kind: "options";
      mode: "improve" | "generate";
      sessionId: string;
      iteration: number;
      options: CoSettingOption[];
      original: DraftOutcomeInput[];
      originalIsSaved: boolean;
      modelRouting?: ModelRoutingTelemetry;
    };

export type SavedOutcome = ApiCourseOutcome;

export const GOAL_META: Record<
  Goal,
  { label: string; description: string; actionHint: string }
> = {
  analyze: {
    label: "Analyze",
    description: "Review draft COs for Bloom level, clarity, and quality flags.",
    actionHint:
      "We check visible action verbs, vague language, packed outcomes, and Bloom progression.",
  },
  improve: {
    label: "Improve",
    description: "Rewrite existing COs into stronger, measurable versions.",
    actionHint:
      "We generate candidate rewrites that you can compare and accept per outcome.",
  },
  generate: {
    label: "Generate new",
    description: "Create course outcomes from a syllabus, document, or context note.",
    actionHint:
      "Add a syllabus, a document, or a context note on the board. Rich context gives better outcomes.",
  },
};
