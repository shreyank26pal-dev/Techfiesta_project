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
  SectionChild,
} from "../types";
import { leafIds } from "../types";

/** A question counts only once its tags are confirmed and it has text. */
function counts(q: Question | undefined): q is Question {
  return Boolean(q && q.text !== null && q.tags_confirmed);
}

/**
 * Lowest marks a student can get tested on for one CO, and the example
 * questions they pick on the way ("attempt k of n" takes the k smallest).
 * A child is a slot id, a question with sub-parts (all answered), or an
 * OR pair (attempt 1 of its children).
 */
function lowestOf(
  children: SectionChild[],
  attempt: number,
  paper: Paper,
  coId: string,
): { marks: number; picked: string[] } {
  const results = children.map((child) => {
    if (typeof child === "string") {
      const q = paper.questions[child];
      return { marks: counts(q) && q.co_id === coId ? q.marks : 0, picked: [child] };
    }
    return lowestOf(child.children, child.attempt ?? child.children.length, paper, coId);
  });
  results.sort((a, b) => a.marks - b.marks);
  const chosen = results.slice(0, Math.min(attempt, results.length));
  return {
    marks: chosen.reduce((sum, r) => sum + r.marks, 0),
    picked: chosen.flatMap((r) => r.picked),
  };
}

function lowestForCo(paper: Paper, coId: string): { marks: number; picked: string[] } {
  let total = 0;
  const picked: string[] = [];
  for (const section of paper.sections) {
    const r = lowestOf(section.children, section.attempt, paper, coId);
    total += r.marks;
    picked.push(...r.picked);
  }
  // Only questions the student actually chooses can "cause" a low result,
  // so compulsory ones are not named in the example.
  const choice = choiceQuestions(paper);
  return { marks: total, picked: picked.filter((qid) => choice.has(qid)) };
}

/** Slot ids under any group where the student has a real choice. */
function choiceQuestions(paper: Paper): Set<string> {
  const out = new Set<string>();
  const walk = (children: SectionChild[], attempt: number) => {
    const choice = attempt < children.length;
    for (const child of children) {
      if (choice) for (const qid of leafIds([child])) out.add(qid);
      if (typeof child !== "string") {
        walk(child.children, child.attempt ?? child.children.length);
      }
    }
  };
  for (const section of paper.sections) walk(section.children, section.attempt);
  return out;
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
