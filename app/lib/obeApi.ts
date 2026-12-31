/**
 * Typed Next.js API client for AcadIQ FastAPI EE04 OBE backend (/api/v1/obe).
 */

import type {
  CellSource,
  CellValue,
  CourseMatrixRecord,
  CourseOutcomeItem,
  ProgramOutcomeItem,
  UserRole,
  ValidationFlag,
} from "../co-po-mapping/types";

export const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE ?? "http://127.0.0.1:8000/api/v1";

export const DEFAULT_COURSE_ID = "cs301-2026";

function actorHeaders(role: UserRole = "FACULTY"): Record<string, string> {
  if (role === "HOD") {
    return {
      "X-Demo-User-Id": "hod-201",
      "X-Demo-Role": "HOD",
      "X-Demo-Name": "Prof. Rajesh Deshmukh",
    };
  }
  return {
    "X-Demo-User-Id": "fac-101",
    "X-Demo-Role": "FACULTY",
    "X-Demo-Name": "Dr. Ananya Kulkarni",
  };
}

async function apiFetch<T>(
  path: string,
  options: RequestInit & { role?: UserRole } = {}
): Promise<T> {
  const { role = "FACULTY", headers, ...rest } = options;
  const isFormData =
    typeof FormData !== "undefined" && rest.body instanceof FormData;
  const res = await fetch(`${API_BASE}${path}`, {
    ...rest,
    headers: {
      ...actorHeaders(role),
      ...(isFormData ? {} : { "Content-Type": "application/json" }),
      ...headers,
    },
  });
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const payload = await res.json();
      message =
        payload?.detail?.error?.message ??
        payload?.detail?.message ??
        (typeof payload?.detail === "string" ? payload.detail : message);
    } catch {
      // keep HTTP status fallback
    }
    throw new Error(message);
  }
  return (await res.json()) as T;
}

export interface ApiCourseOutcome {
  id?: string | null;
  co_code: string;
  statement: string;
  bloom_target_level: string;
  quality_score: number;
  quality_feedback?: Record<string, unknown>;
  older_attainment_pct?: number | null;
  status: "AI_SUGGESTED" | "APPROVED" | "DRAFT_LOCKED";
}

export interface CoSettingOptionOutcome {
  co_code: string;
  statement: string;
  bloom_target_level: string;
  phrasing_rationale?: string;
  quality_score?: number;
}

export interface CoSettingOption {
  option_id: string;
  label: string;
  outcomes: CoSettingOptionOutcome[];
  bloom_progression?: {
    levels?: number[];
    is_climbing?: boolean;
    warning?: string | null;
  };
}

export interface ModelRoutingTelemetry {
  model_used?: string;
  modality?: "text" | "diagram_or_image";
  routing_reason?: string;
}

export interface CoSettingSessionResponse {
  session_id: string;
  course_id: string;
  iteration: number;
  status: string;
  first_view_diagnostics: Array<Record<string, unknown>>;
  draft_options: CoSettingOption[];
  model_routing?: ModelRoutingTelemetry;
}

export interface UploadedDocumentResponse {
  id: string;
  course_id: string;
  original_filename: string;
  source_extension: string;
  doc_type: string;
  target_destination: string;
  routing_confidence: number;
  routing_reason: string;
  has_images_or_diagrams?: boolean;
  diagram_pages?: number[];
  recommended_llm?: string;
  text_preview: string;
}

export interface MatrixValidationPayload {
  is_valid: boolean;
  flags: ValidationFlag[];
  cellFlags: Record<string, string[]>;
}

export interface ApiCourseMatrixRecord extends CourseMatrixRecord {
  validation: MatrixValidationPayload;
}

// ------------------------------------------------------------------ 1.1 APIs
export function fetchCourseOutcomes(
  courseId: string = DEFAULT_COURSE_ID
): Promise<ApiCourseOutcome[]> {
  return apiFetch<ApiCourseOutcome[]>(`/obe/courses/${courseId}/cos`);
}

export function updateSingleCourseOutcome(
  courseId: string,
  coIdOrCode: string,
  statement: string,
  bloomTargetLevel?: string
): Promise<ApiCourseOutcome> {
  return apiFetch<ApiCourseOutcome>(
    `/obe/courses/${courseId}/cos/${encodeURIComponent(coIdOrCode)}`,
    {
      method: "PATCH",
      body: JSON.stringify({
        statement,
        ...(bloomTargetLevel ? { bloom_target_level: bloomTargetLevel } : {}),
      }),
    }
  );
}

export function deleteCourseOutcome(
  courseId: string,
  coIdOrCode: string
): Promise<{ deleted: boolean; id: string; co_code: string }> {
  return apiFetch<{ deleted: boolean; id: string; co_code: string }>(
    `/obe/courses/${courseId}/cos/${encodeURIComponent(coIdOrCode)}`,
    {
      method: "DELETE",
    }
  );
}

export function upsertCourseOutcomes(
  courseId: string,
  outcomes: Array<{
    id?: string | null;
    co_code: string;
    statement: string;
    bloom_target_level?: string;
    quality_score?: number;
    quality_feedback?: Record<string, unknown>;
    older_attainment_pct?: number | null;
    status?: "AI_SUGGESTED" | "APPROVED" | "DRAFT_LOCKED";
  }>
): Promise<ApiCourseOutcome[]> {
  return apiFetch<ApiCourseOutcome[]>(`/obe/courses/${courseId}/cos`, {
    method: "PUT",
    body: JSON.stringify({ outcomes }),
  });
}

export interface CoDiagnoseOutcome {
  co_code: string;
  statement: string;
  bloom_target_level: string;
  bloom_tier: number;
  quality_score: number;
  highlights?: Array<{
    start: number;
    end: number;
    text: string;
    kind: string;
    tooltip?: string;
    suggested_replacement?: string | null;
  }>;
  flags?: Array<{
    code: string;
    severity: "WARNING" | "INFO" | string;
    message: string;
  }>;
}

export interface CoDiagnoseResponse {
  course_id: string;
  bloom_progression: {
    levels?: number[];
    is_climbing?: boolean;
    warning?: string | null;
  };
  outcomes: CoDiagnoseOutcome[];
}

export function diagnoseCoDrafts(
  courseId: string,
  outcomes: Array<{ co_code: string; statement: string }>
): Promise<CoDiagnoseResponse> {
  return apiFetch<CoDiagnoseResponse>(
    `/obe/courses/${courseId}/co-setting/diagnose`,
    {
      method: "POST",
      body: JSON.stringify({ outcomes }),
    }
  );
}

export interface CoSystemOneRegion {
  criterion_id: string;
  criterion_name: string;
  probability: number;
  criterion_score: number;
  severity: "warning" | "error";
  reason: string;
  start: number;
  end: number;
  text: string;
}

export interface CoSystemOneOutcome {
  co_code: string;
  statement: string;
  score: number;
  criteria: Record<string, number | null>;
  flagged_criteria: string[];
  flagged_regions: CoSystemOneRegion[];
  annotated_statement: string;
}

export interface CoSystemOneAnalyzeResponse {
  course_id: string;
  model: string;
  threshold: number;
  region_threshold: number;
  outcomes: CoSystemOneOutcome[];
}

export function analyzeCoDrafts(
  courseId: string,
  outcomes: Array<{ co_code: string; statement: string }>
): Promise<CoSystemOneAnalyzeResponse> {
  return apiFetch<CoSystemOneAnalyzeResponse>(
    `/obe/courses/${courseId}/co-setting/analyze`,
    {
      method: "POST",
      body: JSON.stringify({ outcomes }),
    }
  );
}

export async function uploadObeDocument(
  courseId: string,
  file: File,
  docType = "AUTO"
): Promise<UploadedDocumentResponse> {
  const form = new FormData();
  form.append("file", file);
  form.append("doc_type", docType);
  return apiFetch<UploadedDocumentResponse>(
    `/obe/courses/${courseId}/documents/upload`,
    {
      method: "POST",
      body: form,
    }
  );
}

export function generateCoSettingSession(
  courseId: string,
  payload: {
    syllabus_text?: string;
    doc_ids?: string[];
    context_notes?: string[];
    guiding_prompt?: string;
    current_co_draft?: Array<{ co_code: string; statement: string }>;
  }
): Promise<CoSettingSessionResponse> {
  return apiFetch<CoSettingSessionResponse>(
    `/obe/courses/${courseId}/co-setting/generate`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

export function refineCoSettingSession(
  sessionId: string,
  payload: {
    selected_option_id: string;
    nl_prompt: string;
    bloom_target?: string;
    target_co_codes?: string[];
    locked_co_codes?: string[];
  }
): Promise<CoSettingSessionResponse> {
  return apiFetch<CoSettingSessionResponse>(
    `/obe/co-setting/sessions/${sessionId}/refine`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

export async function exportCosDocument(
  title: string,
  outcomes: Array<{ co_code: string; statement: string; bloom?: string }>,
  targetFormat: "md" | "xlsx" | "pdf" = "md"
): Promise<Blob> {
  const sections = outcomes.map((o) => ({
    heading: `${o.co_code}${o.bloom ? ` (${o.bloom})` : ""}`,
    content: o.statement,
  }));
  const tables = [
    {
      sheet_name: "Course_Outcomes",
      columns: ["co_code", "statement", "bloom"],
      rows: outcomes.map((o) => ({
        co_code: o.co_code,
        statement: o.statement,
        bloom: o.bloom ?? "Apply",
      })),
    },
  ];
  const res = await fetch(`${API_BASE}/obe/documents/convert-raw`, {
    method: "POST",
    headers: {
      ...actorHeaders("FACULTY"),
      "Content-Type": "application/json",
    },
    body: JSON.stringify({
      title,
      target_format: targetFormat,
      sections,
      tables,
    }),
  });
  if (!res.ok) throw new Error(`Export failed (${res.status})`);
  return res.blob();
}

// ------------------------------------------------------------------ 1.2 APIs
export function fetchMappingCourses(
  role: UserRole = "FACULTY"
): Promise<ApiCourseMatrixRecord[]> {
  return apiFetch<ApiCourseMatrixRecord[]>("/obe/co-po-mapping/courses", {
    role,
  });
}

export function saveMappingCells(
  courseId: string,
  cells: Array<{
    co_id: string;
    po_id: string;
    value?: CellValue;
    notes?: string;
    accept_ai?: boolean;
    source?: CellSource;
  }>,
  role: UserRole = "FACULTY"
): Promise<ApiCourseMatrixRecord> {
  return apiFetch<ApiCourseMatrixRecord>(
    `/obe/co-po-mapping/courses/${courseId}/cells`,
    {
      method: "PUT",
      role,
      body: JSON.stringify({ cells }),
    }
  );
}

export function aiSuggestMapping(
  courseId: string,
  overwriteManual = false,
  role: UserRole = "FACULTY"
): Promise<ApiCourseMatrixRecord> {
  return apiFetch<ApiCourseMatrixRecord>(
    `/obe/co-po-mapping/courses/${courseId}/ai-suggest`,
    {
      method: "POST",
      role,
      body: JSON.stringify({ overwrite_manual: overwriteManual }),
    }
  );
}

export function importMappingMatrix(
  courseId: string,
  cos: CourseOutcomeItem[],
  pos: ProgramOutcomeItem[],
  role: UserRole = "FACULTY"
): Promise<ApiCourseMatrixRecord> {
  return apiFetch<ApiCourseMatrixRecord>(
    `/obe/co-po-mapping/courses/${courseId}/import`,
    {
      method: "POST",
      role,
      body: JSON.stringify({ cos, pos, run_ai_suggest: true }),
    }
  );
}

export function submitMappingForHod(
  courseId: string,
  role: UserRole = "FACULTY"
): Promise<ApiCourseMatrixRecord> {
  return apiFetch<ApiCourseMatrixRecord>(
    `/obe/co-po-mapping/courses/${courseId}/submit`,
    {
      method: "POST",
      role,
    }
  );
}

export function approveMappingMatrix(
  courseId: string,
  role: UserRole = "HOD"
): Promise<ApiCourseMatrixRecord> {
  return apiFetch<ApiCourseMatrixRecord>(
    `/obe/co-po-mapping/courses/${courseId}/approve`,
    {
      method: "POST",
      role,
    }
  );
}

export function returnMappingMatrix(
  courseId: string,
  comment: string,
  role: UserRole = "HOD"
): Promise<ApiCourseMatrixRecord> {
  return apiFetch<ApiCourseMatrixRecord>(
    `/obe/co-po-mapping/courses/${courseId}/return`,
    {
      method: "POST",
      role,
      body: JSON.stringify({ comment }),
    }
  );
}

export async function downloadMappingExport(
  courseId: string,
  format: "xlsx" | "md" = "xlsx",
  role: UserRole = "FACULTY"
): Promise<{ blob: Blob; filename: string }> {
  const res = await fetch(
    `${API_BASE}/obe/co-po-mapping/courses/${courseId}/export?format=${format}`,
    {
      headers: actorHeaders(role),
    }
  );
  if (!res.ok) throw new Error(`Export failed (${res.status})`);
  const disp = res.headers.get("content-disposition") ?? "";
  const match = /filename="([^"]+)"/.exec(disp);
  const filename = match?.[1] ?? `${courseId}_CO_PO_Matrix.${format}`;
  return { blob: await res.blob(), filename };
}
