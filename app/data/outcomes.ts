export interface CourseOutcome {
  id: string;
  statement: string;
  co_code?: string;
  bloom_target_level?: string;
  quality_score?: number;
}

export const generatedOutcomes: CourseOutcome[] = [
  {
    id: "rhetorical-strategies",
    statement:
      "Evaluate the effectiveness of rhetorical appeals in scholarly essays using a four-point rubric.",
  },
  {
    id: "policy-brief-synthesis",
    statement:
      "Compose a policy brief that synthesizes six or more peer-reviewed sources and rebuts a counter-argument.",
  },
  {
    id: "inquiry-and-analysis",
    statement:
      "Apply inquiry and analysis criteria to evaluate evidence across disciplinary sources.",
  },
  {
    id: "evidence-and-citation",
    statement:
      "Integrate evidence using MLA 9th edition conventions and accurate attribution.",
  },
];