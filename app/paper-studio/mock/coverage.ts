/**
 * Mock coverage engine, used only until the FastAPI backend is connected.
 * The backend's Python stays the real source of every number; this copy
 * exists so the screens update live while we work on sample data.
 * Rules follow feature2_plan.md section 5.
 */

import type {
  CoCoverage,
  CourseVersion,
  CoverageFlag,
  CoverageReportData,
  Paper,
  Question,
} from "../types";

/** A question counts only once its tags are confirmed and it has text. */
function counts(q: Question | undefined): q is Question {
  return Boolean(q && q.text !== null && q.tags_confirmed);
}

/**
 * Lowest marks a student can get tested on for one CO, and the example
 * questions they pick on the way ("attempt k of n" takes the k smallest).
 */
function lowestForCo(paper: Paper, coId: string): { marks: number; picked: string[] } {
  let total = 0;
  const picked: string[] = [];
  for (const section of paper.sections) {
    const leaves = section.children.map((qid) => {
      const q = paper.questions[qid];
      const value = counts(q) && q.co_id === coId ? q.marks : 0;
      return { id: qid, value };
    });
    leaves.sort((a, b) => a.value - b.value);
    const chosen = leaves.slice(0, Math.min(section.attempt, leaves.length));
    total += chosen.reduce((sum, leaf) => sum + leaf.value, 0);
    // Only sections with a real choice can "cause" a low result, so
    // compulsory questions are not named in the example.
    if (section.attempt < section.children.length) {
      picked.push(...chosen.map((leaf) => leaf.id));
    }
  }
  return { marks: total, picked };
}

export function computeCoverage(course: CourseVersion, paper: Paper): CoverageReportData {
  const printed = Object.values(paper.questions).reduce((sum, q) => sum + q.marks, 0);
  const tickedCount = paper.cos_tested.length;

  const cos: CoCoverage[] = paper.cos_tested.map(({ co_id, min_marks }) => {
    const questionIds = Object.keys(paper.questions).filter((qid) => {
      const q = paper.questions[qid];
      return counts(q) && q.co_id === co_id;
    });
    const marks = questionIds.reduce((sum, qid) => sum + paper.questions[qid].marks, 0);
    const share = printed > 0 ? marks / printed : 0;
    const bloomsLevels = Array.from(
      new Set(
        questionIds
          .map((qid) => paper.questions[qid].blooms_level)
          .filter((lvl): lvl is number => lvl !== null),
      ),
    ).sort((a, b) => a - b);

    const flags: CoverageFlag[] = [];
    if (marks === 0) {
      // If a CO is missing, show only that flag.
      return {
        co_id,
        marks,
        share,
        question_ids: questionIds,
        blooms_levels: bloomsLevels,
        lowest_marks: 0,
        flags: [{ flag: "missing" }],
      };
    }

    const { marks: lowest, picked } = lowestForCo(paper, co_id);
    const culprits = picked.filter((qid) => {
      const q = paper.questions[qid];
      return !(counts(q) && q.co_id === co_id);
    });
    if (lowest === 0) {
      flags.push({ flag: "skippable", example_questions: culprits });
    } else if (lowest < min_marks) {
      flags.push({ flag: "below_minimum", example_questions: culprits });
    }
    if (share < 0.1) flags.push({ flag: "too_light" });
    if (share > 0.4 && tickedCount >= 3) flags.push({ flag: "too_heavy" });

    const outcome = course.outcomes.find((co) => co.co_id === co_id);
    if (outcome && outcome.blooms_level >= 4) {
      const l1Marks = questionIds
        .filter((qid) => paper.questions[qid].blooms_level === 1)
        .reduce((sum, qid) => sum + paper.questions[qid].marks, 0);
      if (l1Marks / marks >= 0.8) flags.push({ flag: "blooms_too_low" });
    }
    if (questionIds.length === 1) flags.push({ flag: "single_question" });

    return {
      co_id,
      marks,
      share,
      question_ids: questionIds,
      blooms_levels: bloomsLevels,
      lowest_marks: lowest,
      flags,
    };
  });

  return { printed_marks: printed, cos };
}
