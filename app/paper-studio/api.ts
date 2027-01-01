/**
 * API layer for Paper Studio. One function per endpoint from
 * feature2_plan.md section 10.
 *
 * NEXT_PUBLIC_USE_MOCK=false switches to the real FastAPI backend;
 * anything else (including unset) uses the in-memory mock, so the
 * screens work with no backend running.
 */

import * as mock from "./mock/mockApi";
import type {
  AcceptedFlag,
  AssistResult,
  AssistTurn,
  CourseVersion,
  CoverageReportData,
  FlagKind,
  JustificationCard,
  Paper,
  QuestionOption,
  SuggestedQuestion,
} from "./types";

export type { ConfirmedTag, QuestionPatch, SetupInput, SetupSectionInput } from "./mock/mockApi";

const USE_MOCK = process.env.NEXT_PUBLIC_USE_MOCK !== "false";
const BASE = process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000/api/v1";
const PAPER_ID = "paper_001";

async function http<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    let message = `${res.status} ${res.statusText}`;
    try {
      const body = (await res.json()) as { detail?: string };
      if (body.detail) message = body.detail;
    } catch {
      // keep the status text
    }
    throw new Error(message);
  }
  return (await res.json()) as T;
}

export function listCourses(): Promise<CourseVersion[]> {
  if (USE_MOCK) return mock.listCourses();
  return http<CourseVersion[]>(`/courses`);
}

export function getCourse(): Promise<CourseVersion> {
  if (USE_MOCK) return mock.getCourse();
  return http<CourseVersion>(`/papers/${PAPER_ID}/course`);
}

export function switchCourse(courseVersionId: string): Promise<Paper> {
  if (USE_MOCK) return mock.switchCourse(courseVersionId);
  return http<Paper>(`/papers/${PAPER_ID}/course`, {
    method: "PUT",
    body: JSON.stringify({ course_version_id: courseVersionId }),
  });
}

export function getPaper(): Promise<Paper> {
  if (USE_MOCK) return mock.getPaper();
  return http<Paper>(`/papers/${PAPER_ID}`);
}

export function setupPaper(input: mock.SetupInput): Promise<Paper> {
  if (USE_MOCK) return mock.setupPaper(input);
  return http<Paper>(`/papers/${PAPER_ID}/setup`, {
    method: "PUT",
    body: JSON.stringify(input),
  });
}

export function uploadPaper(file: File | null, pastedText: string): Promise<SuggestedQuestion[]> {
  if (USE_MOCK) return mock.uploadPaper();
  const form = new FormData();
  if (file) form.append("file", file);
  if (pastedText) form.append("text", pastedText);
  return http<SuggestedQuestion[]>(`/papers/${PAPER_ID}/upload`, {
    method: "POST",
    headers: {},
    body: form,
  });
}

export function confirmTags(tags: mock.ConfirmedTag[]): Promise<Paper> {
  if (USE_MOCK) return mock.confirmTags(tags);
  return http<Paper>(`/papers/${PAPER_ID}/tags`, {
    method: "PUT",
    body: JSON.stringify({ tags }),
  });
}

export function getCoverage(): Promise<CoverageReportData> {
  if (USE_MOCK) return mock.getCoverage();
  return http<CoverageReportData>(`/papers/${PAPER_ID}/coverage`);
}

export function requestOptions(
  coId: string,
  marks: number,
  rejectedTexts: string[],
  bloomsLevel?: number,
): Promise<QuestionOption[]> {
  if (USE_MOCK) return mock.requestOptions(coId, marks, rejectedTexts, bloomsLevel);
  return http<QuestionOption[]>(`/factory/options`, {
    method: "POST",
    body: JSON.stringify({
      paper_id: PAPER_ID,
      co_id: coId,
      marks,
      rejected: rejectedTexts,
      blooms_level: bloomsLevel ?? null,
    }),
  });
}

export function getCard(optionId: string): Promise<JustificationCard> {
  if (USE_MOCK) return mock.getCard(optionId);
  return http<JustificationCard>(`/factory/options/${optionId}/card`);
}

export function updateQuestion(qid: string, patch: mock.QuestionPatch | null): Promise<Paper> {
  if (USE_MOCK) return mock.updateQuestion(qid, patch);
  return http<Paper>(`/papers/${PAPER_ID}/questions`, {
    method: "PUT",
    body: JSON.stringify({ question_id: qid, patch }),
  });
}

/** "Start with an empty draft": empties every slot, keeps the pattern. */
export function clearPaper(): Promise<Paper> {
  if (USE_MOCK) return mock.clearPaper();
  return http<Paper>(`/papers/${PAPER_ID}/clear`, { method: "POST" });
}

export function acceptFlag(flag: AcceptedFlag): Promise<Paper> {
  if (USE_MOCK) return mock.acceptFlag(flag);
  return http<Paper>(`/papers/${PAPER_ID}/accepted-flags`, {
    method: "PUT",
    body: JSON.stringify(flag),
  });
}

export function unacceptFlag(coId: string, flag: FlagKind): Promise<Paper> {
  if (USE_MOCK) return mock.unacceptFlag(coId, flag);
  const query = new URLSearchParams({ co_id: coId, flag });
  return http<Paper>(`/papers/${PAPER_ID}/accepted-flags?${query}`, { method: "DELETE" });
}

export function approvePaper(): Promise<Paper> {
  if (USE_MOCK) return mock.approvePaper();
  return http<Paper>(`/papers/${PAPER_ID}/approve`, { method: "POST" });
}

export function exportJson(): Promise<string> {
  if (USE_MOCK) return mock.exportJson();
  return http<string>(`/papers/${PAPER_ID}/export?format=json`);
}

/** The Word download needs the real backend; the mock has no file to give. */
export function wordExportUrl(): string | null {
  if (USE_MOCK) return null;
  return `${BASE}/papers/${PAPER_ID}/export?format=docx`;
}

/** Question assistant: apply one plain-language instruction to one question. Saves nothing. */
export function assistQuestion(input: {
  text: string;
  instruction: string;
  co_id?: string | null;
  marks?: number | null;
  blooms_level?: number | null;
  history: AssistTurn[];
}): Promise<AssistResult> {
  if (USE_MOCK) return mock.assistQuestion(input.text, input.instruction);
  return http<AssistResult>(`/factory/assist`, {
    method: "POST",
    body: JSON.stringify({ paper_id: PAPER_ID, ...input }),
  });
}

export function requestDiagramQuestion(input: {
  coId: string;
  marks: number;
  bloomsLevel?: number;
  mode: "describe" | "upload";
  description: string;
  uploadedImageDataUrl?: string | null;
}): Promise<QuestionOption> {
  if (USE_MOCK) return mock.requestDiagramQuestion(input);
  return http<QuestionOption>(`/factory/diagram-question`, {
    method: "POST",
    body: JSON.stringify({
      paper_id: PAPER_ID,
      co_id: input.coId,
      marks: input.marks,
      blooms_level: input.bloomsLevel ?? null,
      mode: input.mode,
      description: input.description,
      uploaded_image_data_url: input.uploadedImageDataUrl ?? null,
    }),
  });
}
