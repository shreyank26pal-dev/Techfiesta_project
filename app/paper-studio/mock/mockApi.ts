/**
 * In-memory mock of the FastAPI backend, so every screen works before the
 * real endpoints exist. Delays and occasional failures are faked so the
 * loading and error states can be built now.
 */

import { computeCoverage } from "./coverage";
import {
  SAMPLE_BANK,
  SAMPLE_COURSE,
  SAMPLE_UPLOAD,
  VARIANTS,
  buildEmptyPaper,
} from "./sampleData";
import type {
  AssistResult,
  AcceptedFlag,
  CoTested,
  CourseVersion,
  CoverageReportData,
  FlagKind,
  JustificationCard,
  Paper,
  Question,
  QuestionOption,
  SectionChild,
  SuggestedQuestion,
} from "../types";
import { BLOOMS_NAMES } from "../types";

export interface SetupSectionInput {
  name: string;
  attempt: number;
  question_count: number;
  /** Marks per question: a single number, or sub-part marks via `parts`. */
  marks_per_question?: number;
  parts?: number[];
  /** Questions are paired (Q1 OR Q2); a student answers one per pair. */
  or_pairs?: boolean;
}

export interface SetupInput {
  total_marks: number;
  cos_tested: CoTested[];
  sections: SetupSectionInput[];
}

const state: { course: CourseVersion; paper: Paper } = {
  course: SAMPLE_COURSE,
  paper: buildEmptyPaper(),
};

const pendingCards = new Map<string, JustificationCard>();
const generationCount = new Map<string, number>();
let optionSeq = 0;

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function clone<T>(value: T): T {
  return JSON.parse(JSON.stringify(value)) as T;
}

export async function listCourses(): Promise<CourseVersion[]> {
  await sleep(120);
  return [clone(state.course)];
}

export async function getCourse(): Promise<CourseVersion> {
  await sleep(200);
  return clone(state.course);
}

export async function switchCourse(_courseVersionId: string): Promise<Paper> {
  await sleep(200);
  return clone(state.paper);
}

export async function getPaper(): Promise<Paper> {
  await sleep(150);
  return clone(state.paper);
}

/** The two checks from step 1 of the plan. Throws with a readable message. */
export async function setupPaper(input: SetupInput): Promise<Paper> {
  await sleep(250);
  if (input.cos_tested.length === 0) {
    throw new Error("Tick at least one CO for this paper.");
  }
  const resolved: number[][] = [];
  for (const section of input.sections) {
    const parts = section.parts ?? (section.marks_per_question ? [section.marks_per_question] : null);
    if (!parts || parts.length === 0) {
      throw new Error(`Section ${section.name}: give marks per question, e.g. 10, or 3+2 for sub-parts.`);
    }
    if (section.or_pairs) {
      if (section.question_count % 2 !== 0) {
        throw new Error(`Section ${section.name}: OR pairs need an even number of questions.`);
      }
    } else if (section.attempt < 1 || section.attempt > section.question_count) {
      throw new Error(
        `Section ${section.name}: students must attempt between 1 and ${section.question_count} questions.`,
      );
    }
    resolved.push(parts);
  }
  const total = (parts: number[]) => parts.reduce((a, b) => a + b, 0);
  const attempted = input.sections.reduce(
    (sum, s, i) =>
      sum + (s.or_pairs ? s.question_count / 2 : s.attempt) * total(resolved[i]),
    0,
  );
  if (attempted !== input.total_marks) {
    throw new Error(
      `The section marks add up to ${attempted}, not the paper total of ${input.total_marks}.`,
    );
  }
  const minSum = input.cos_tested.reduce((sum, co) => sum + co.min_marks, 0);
  if (minSum > input.total_marks) {
    throw new Error(
      `The minimum marks of the ticked COs add up to ${minSum}, which cannot fit in ${input.total_marks} marks.`,
    );
  }

  let questions: Paper["questions"] = {};
  const sections: Paper["sections"] = [];
  let qNo = 1;
  const blankQ = (marks: number): Question => ({
    text: null,
    marks,
    co_id: null,
    blooms_level: null,
    tags_confirmed: false,
    source: null,
    card: null,
  });
  const buildQuestion = (parts: number[]): SectionChild => {
    if (parts.length === 1) {
      const qid = `Q${qNo}`;
      qNo += 1;
      questions[qid] = blankQ(parts[0]);
      return qid;
    }
    const label = `Q${qNo}`;
    const ids = parts.map((m, i) => {
      const qid = `Q${qNo}${String.fromCharCode(97 + i)}`;
      questions[qid] = blankQ(m);
      return qid;
    });
    qNo += 1;
    return { label, children: ids };
  };
  const lbl = (c: SectionChild) => (typeof c === "string" ? c : c.label);

  input.sections.forEach((section, i) => {
    const children: SectionChild[] = [];
    let attempt = section.attempt;
    if (section.or_pairs) {
      for (let p = 0; p < section.question_count / 2; p += 1) {
        const first = buildQuestion(resolved[i]);
        const second = buildQuestion(resolved[i]);
        children.push({
          label: `${lbl(first)} / ${lbl(second)}`,
          attempt: 1,
          children: [first, second],
        });
      }
      attempt = children.length;
    } else {
      for (let q = 0; q < section.question_count; q += 1) {
        children.push(buildQuestion(resolved[i]));
      }
    }
    sections.push({ name: section.name, attempt, children });
  });

  // The same pattern as before keeps the questions.
  const sameShape =
    JSON.stringify(sections) === JSON.stringify(state.paper.sections) &&
    JSON.stringify(Object.fromEntries(Object.entries(questions).map(([k, v]) => [k, v.marks]))) ===
      JSON.stringify(
        Object.fromEntries(Object.entries(state.paper.questions).map(([k, v]) => [k, v.marks])),
      );
  if (sameShape) questions = state.paper.questions;

  state.paper = {
    ...state.paper,
    total_marks: input.total_marks,
    cos_tested: input.cos_tested,
    sections,
    questions,
    status: "draft",
  };
  return clone(state.paper);
}

/** Mock of POST /papers/{id}/upload: "reads" the sample Word paper. */
export async function uploadPaper(): Promise<SuggestedQuestion[]> {
  await sleep(900);
  return clone(SAMPLE_UPLOAD);
}

export interface ConfirmedTag {
  id: string;
  text: string;
  marks: number;
  co_id: string;
  blooms_level: number;
}

export async function confirmTags(tags: ConfirmedTag[]): Promise<Paper> {
  await sleep(250);
  for (const tag of tags) {
    const q = state.paper.questions[tag.id];
    if (!q) continue;
    state.paper.questions[tag.id] = {
      ...q,
      text: tag.text,
      marks: tag.marks,
      co_id: tag.co_id,
      blooms_level: tag.blooms_level,
      tags_confirmed: true,
      source: "uploaded",
    };
  }
  return clone(state.paper);
}

export async function getCoverage(): Promise<CoverageReportData> {
  await sleep(120);
  return computeCoverage(state.course, state.paper);
}

function makeCard(text: string, coId: string, marks: number): JustificationCard {
  const co = state.course.outcomes.find((o) => o.co_id === coId);
  const verb = marks >= 10 ? "work through" : "state";
  const scheme =
    marks >= 10
      ? [
          { point: "Correct method and intermediate working", marks: Math.ceil(marks * 0.6) },
          { point: "Final result with justification", marks: marks - Math.ceil(marks * 0.6) },
        ]
      : [{ point: "Correct and complete answer", marks }];
  return {
    reason: `The student must ${verb} ${co ? co.topics[0].toLowerCase() : "the topic"} on given material, which is what ${coId} asks for.`,
    marking_scheme: scheme,
    model_answer: `Outline: identify the given data, apply the standard ${co ? co.topics[0] : "course"} method, and justify the final answer in one or two lines. (${text.slice(0, 40)}…)`,
  };
}

/**
 * Mock of POST /factory/options. Cards arrive later through getCard, so the
 * panel must show questions first and fill reasons in as they are written.
 * The third regenerate for a CO fails once, to exercise the error state,
 * and the batch after a failure comes labelled as Gemini (the fallback).
 */
export async function requestOptions(
  coId: string,
  marks: number,
  rejectedTexts: string[],
  bloomsLevel?: number,
): Promise<QuestionOption[]> {
  await sleep(900);
  const count = generationCount.get(coId) ?? 0;
  generationCount.set(coId, count + 1);
  if (count === 2) {
    throw new Error("The model did not answer in time. Try again.");
  }
  const fromFallback = count === 3;
  const co = state.course.outcomes.find((o) => o.co_id === coId);
  if (!co) throw new Error(`Unknown CO: ${coId}`);

  const options: QuestionOption[] = [];
  const variant = (i: number) => VARIANTS[(count + i) % VARIANTS.length];
  const level = bloomsLevel ?? co.blooms_level;
  const levelName = BLOOMS_NAMES[level] ?? "Apply";

  const newTexts = [
    `${levelName} ${co.topics[0].toLowerCase()} ${variant(0)}, and justify your conclusion.`,
    `Using ${co.topics[1 % co.topics.length].toLowerCase()}, solve the problem ${variant(1)} and state your assumptions.`,
    `Compare two approaches to ${co.topics[0].toLowerCase()} ${variant(2)}, and recommend one with reasons.`,
  ].filter((text) => !rejectedTexts.includes(text));

  for (const text of newTexts) {
    optionSeq += 1;
    const id = `opt_${optionSeq}`;
    options.push({
      option_id: id,
      source: "new",
      bank_question_id: null,
      text,
      marks,
      co_id: coId,
      blooms_level: level,
      written_by: fromFallback ? "gemini" : "qwen-finetuned",
      card: null,
      warnings: [],
    });
    pendingCards.set(id, makeCard(text, coId, marks));
  }

  const bank = SAMPLE_BANK[coId] ?? [];
  bank.slice(0, 2).forEach((text, i) => {
    optionSeq += 1;
    const id = `opt_${optionSeq}`;
    options.push({
      option_id: id,
      source: i === 0 ? "bank" : "modified",
      bank_question_id: `bank_${coId}_${i + 1}`,
      text: i === 0 ? text : `${text.replace(/\.$/, "")}, ${variant(3)}.`,
      marks,
      co_id: coId,
      blooms_level: level,
      written_by: fromFallback ? "gemini" : "qwen",
      card: null,
      warnings: i === 1 ? ["Check the level"] : [],
    });
    pendingCards.set(id, makeCard(text, coId, marks));
  });

  return options;
}

/** The justification card for one option, written after the question. */
export async function getCard(optionId: string): Promise<JustificationCard> {
  await sleep(1400 + Math.random() * 1400);
  const card = pendingCards.get(optionId);
  if (!card) throw new Error("The reason could not be written. Regenerate this option.");
  return clone(card);
}

export interface QuestionPatch {
  text?: string;
  marks?: number;
  co_id?: string;
  blooms_level?: number;
  source?: Question["source"];
  card?: JustificationCard | null;
  image_data_url?: string | null;
  solver_summary?: string | null;
}

/** Mock of PUT /papers/{id}/questions for one slot (add, edit or remove). */
export async function updateQuestion(
  qid: string,
  patch: QuestionPatch | null,
): Promise<Paper> {
  await sleep(150);
  const q = state.paper.questions[qid];
  if (!q) throw new Error(`Unknown question slot: ${qid}`);
  if (patch === null) {
    state.paper.questions[qid] = {
      text: null,
      marks: q.marks,
      co_id: null,
      blooms_level: null,
      tags_confirmed: false,
      source: null,
      card: null,
    };
  } else {
    state.paper.questions[qid] = {
      ...q,
      ...patch,
      tags_confirmed: true,
    };
  }
  return clone(state.paper);
}

/** Mock of POST /papers/{id}/clear. */
export async function clearPaper(): Promise<Paper> {
  await sleep(150);
  for (const qid of Object.keys(state.paper.questions)) {
    const q = state.paper.questions[qid];
    state.paper.questions[qid] = {
      text: null,
      marks: q.marks,
      co_id: null,
      blooms_level: null,
      tags_confirmed: false,
      source: null,
      card: null,
    };
  }
  state.paper.accepted_flags = [];
  state.paper.status = "draft";
  return clone(state.paper);
}

export async function acceptFlag(flag: AcceptedFlag): Promise<Paper> {
  await sleep(120);
  state.paper.accepted_flags = [
    ...state.paper.accepted_flags.filter(
      (f) => !(f.co_id === flag.co_id && f.flag === flag.flag),
    ),
    flag,
  ];
  return clone(state.paper);
}

export async function unacceptFlag(coId: string, flag: FlagKind): Promise<Paper> {
  await sleep(120);
  state.paper.accepted_flags = state.paper.accepted_flags.filter(
    (f) => !(f.co_id === coId && f.flag === flag),
  );
  return clone(state.paper);
}

export async function approvePaper(): Promise<Paper> {
  await sleep(250);
  state.paper.status = "final";
  return clone(state.paper);
}

/** The question-to-CO list (GET /papers/{id}/export?format=json). */
export async function exportJson(): Promise<string> {
  await sleep(120);
  const rows = Object.entries(state.paper.questions)
    .filter(([, q]) => q.text !== null)
    .map(([qid, q]) => ({
      question_id: qid,
      co_id: q.co_id,
      blooms_level: q.blooms_level,
      max_marks: q.marks,
    }));
  return JSON.stringify({ paper_id: state.paper._id, questions: rows }, null, 2);
}

/** Mock of POST /factory/assist: a few canned edits so the panel works offline. */
export async function assistQuestion(text: string, instruction: string): Promise<AssistResult> {
  await sleep(700);
  const ask = instruction.toLowerCase();
  let out = text.trim();
  if (ask.includes("concise") || ask.includes("short")) {
    out = out.split(/,| and (?=state|explain|justify)/)[0].replace(/[.;]?$/, ".");
  } else if (ask.includes("harder")) {
    out = `${out.replace(/[.]$/, "")}, and justify your choice with an example.`;
  } else if (ask.includes("easier") || ask.includes("simpl")) {
    out = out.replace(/^(Analyze|Analyse|Evaluate|Design|Compare)/i, "Explain");
  } else if (ask.includes("numerical") || ask.includes("number")) {
    out = `${out.replace(/[.]$/, "")} for processes P1-P4 with burst times 5, 3, 8 and 6 ms.`;
  } else if (ask.includes("part")) {
    out = `(a) ${out.replace(/[.]$/, "")}. (b) Give one real-world example.`;
  } else {
    out = `${out.replace(/[.]$/, "")} (revised).`;
  }
  return { text: out, suggested_blooms: 3, warnings: [], written_by: "qwen" };
}

/** Mock of POST /factory/diagram-question so visual preview also works in mock mode. */
export async function requestDiagramQuestion(input: {
  coId: string;
  marks: number;
  bloomsLevel?: number;
  mode: "describe" | "upload";
  description: string;
  uploadedImageDataUrl?: string | null;
}): Promise<QuestionOption> {
  await sleep(750);
  optionSeq += 1;
  const id = `opt_diag_${optionSeq}`;
  const co = state.course.outcomes.find((o) => o.co_id === input.coId);
  const level = input.bloomsLevel ?? co?.blooms_level ?? 3;
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="520" height="170" viewBox="0 0 520 170"><rect width="520" height="170" fill="#ffffff"/><line x1="60" y1="95" x2="460" y2="95" stroke="#111827" stroke-width="5"/><polygon points="60,98 46,126 74,126" fill="#e5e7eb" stroke="#111827" stroke-width="2"/><polygon points="460,98 446,122 474,122" fill="#f3f4f6" stroke="#111827" stroke-width="2"/><circle cx="452" cy="127" r="4" fill="#fff" stroke="#111827"/><circle cx="468" cy="127" r="4" fill="#fff" stroke="#111827"/><line x1="193" y1="28" x2="193" y2="90" stroke="#b91c1c" stroke-width="3"/><polygon points="193,93 187,81 199,81" fill="#b91c1c"/><text x="193" y="22" text-anchor="middle" font-family="sans-serif" font-size="13" font-weight="bold" fill="#991b1b">P = 24 kN</text><text x="60" y="145" text-anchor="middle" font-family="sans-serif" font-size="13" font-weight="bold">A</text><text x="460" y="145" text-anchor="middle" font-family="sans-serif" font-size="13" font-weight="bold">B</text><text x="126" y="116" text-anchor="middle" font-family="sans-serif" font-size="12" fill="#374151">2 m</text><text x="326" y="116" text-anchor="middle" font-family="sans-serif" font-size="12" fill="#374151">4 m</text></svg>`;
  const fallbackImg = `data:image/svg+xml;base64,${typeof btoa !== "undefined" ? btoa(svg) : ""}`;
  const img =
    input.mode === "upload" && input.uploadedImageDataUrl
      ? input.uploadedImageDataUrl
      : fallbackImg;
  const card: JustificationCard = {
    reason: `Tests ${input.coId} using a verified schematic and solvable engineering parameters.`,
    marking_scheme: [
      { point: "Governing equations from diagram geometry", marks: Math.floor(input.marks / 2) },
      { point: "Exact numerical calculation with units", marks: input.marks - Math.floor(input.marks / 2) },
    ],
    model_answer: "Verified solvable (SymPy): R_Ay = 16 kN, R_B = 8 kN.",
  };
  pendingCards.set(id, card);
  return {
    option_id: id,
    source: "new",
    bank_question_id: null,
    text: `Refer to the figure (${input.description.trim()}). Determine the required unknown quantities showing all intermediate steps.`,
    marks: input.marks,
    co_id: input.coId,
    blooms_level: level,
    written_by: "qwen",
    card,
    warnings: [],
    image_data_url: img,
    solver_summary: "Verified solvable (SymPy): R_Ay = 16 kN, R_B = 8 kN",
  };
}
