export interface SystemOneCriterion {
  id: string;
  name: string;
  description: string;
}

/** The 7 flaw categories scored by the System One CO analyzer, in display order. */
export const SYSTEM_ONE_CRITERIA: SystemOneCriterion[] = [
  {
    id: "not_an_outcome",
    name: "Not an outcome",
    description: "Reads as a topic, syllabus item, or activity rather than an assessable action.",
  },
  {
    id: "non_observable_verb",
    name: "Non-observable verb",
    description: "Main verb describes an internal state that cannot be observed or graded.",
  },
  {
    id: "missing_object",
    name: "Missing object",
    description: "Main action verb has no concrete object or content to act on.",
  },
  {
    id: "compound_outcome",
    name: "Compound outcome",
    description: "Combines two or more separate action verbs that should be assessed independently.",
  },
  {
    id: "ambiguity",
    name: "Ambiguity",
    description: "Wording is unclear and supports conflicting interpretations of the task.",
  },
  {
    id: "scope_error",
    name: "Scope error",
    description: "Scope is unrealistic for a single course unit—too broad or too narrow.",
  },
  {
    id: "vague_quantifiers",
    name: "Vague quantifiers",
    description: "Uses imprecise quantifier or degree words instead of specific terms or counts.",
  },
];
