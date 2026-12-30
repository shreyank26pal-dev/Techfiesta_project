import { apiRequest } from '../../shared/api/client';
import type { DemoUser } from '../../shared/types/contracts';

export const CS301_COURSE_ID = 'course-cs301';
export const BTECH_CE_PROGRAM_ID = 'prog-btech-ce';

export type OutputDocFormat = 'md' | 'xlsx' | 'pdf' | 'csv' | 'json' | 'txt';

export interface DocumentUploadResult {
  id: string;
  course_id: string;
  original_filename: string;
  source_extension: string;
  doc_type: string;
  target_destination: string;
  routing_confidence: number;
  routing_reason: string;
  storage_path: string;
  page_count: number;
  sections_count: number;
  tables_count: number;
  text_preview: string;
  available_export_formats: string[];
  created_at: string;
}

export interface DocumentSummary {
  id: string;
  course_id: string;
  original_filename: string;
  source_extension: string;
  doc_type: string;
  target_destination: string;
  routing_confidence: number;
  parse_status: string;
  created_at: string;
}

export interface DocumentDetail {
  id: string;
  course_id: string;
  original_filename: string;
  source_extension: string;
  doc_type: string;
  target_destination: string;
  routing_confidence: number;
  routing_reason: string;
  storage_path: string;
  parse_status: string;
  extracted_payload: {
    raw_text: string;
    sections: Array<{ heading: string; content: string }>;
    tables: Array<{ sheet_name: string; columns: string[]; rows: Array<Record<string, unknown>> }>;
    page_count: number;
  };
  created_at: string;
}

export interface CourseOutcomeItem {
  id?: string;
  co_code: string;
  statement: string;
  bloom_target_level: string;
  quality_score: number;
  older_attainment_pct?: number | null;
  status: string;
}

export interface ProgramOutcomeItem {
  id: string;
  program_id: string;
  code: string;
  po_type: string;
  title: string;
  description: string;
}

function authHeaders(user: DemoUser): HeadersInit {
  return {
    'X-Demo-User-Id': user.id,
    'X-Demo-Role': user.role,
    'X-Demo-Name': user.full_name,
  };
}

export async function uploadSortedDocuments(
  user: DemoUser,
  files: File[],
  docType: string,
  courseId = CS301_COURSE_ID,
): Promise<DocumentUploadResult[]> {
  const form = new FormData();
  files.forEach((f) => form.append('files', f));
  form.append('doc_type', docType);

  const resp = await fetch(`/api/v1/obe/courses/${encodeURIComponent(courseId)}/documents/upload-batch`, {
    method: 'POST',
    headers: authHeaders(user),
    body: form,
  });

  if (!resp.ok) {
    let msg = `Upload failed (${resp.status})`;
    try {
      const err = await resp.json();
      msg = err?.detail?.error?.message || msg;
    } catch {
      // ignore non-json error
    }
    throw new Error(msg);
  }
  return resp.json() as Promise<DocumentUploadResult[]>;
}

export function listCourseDocuments(
  user: DemoUser,
  targetDestination?: string,
  courseId = CS301_COURSE_ID,
) {
  const qs = targetDestination ? `?target_destination=${encodeURIComponent(targetDestination)}` : '';
  return apiRequest<DocumentSummary[]>(
    `/obe/courses/${encodeURIComponent(courseId)}/documents${qs}`,
    user,
  );
}

export function fetchDocumentDetail(user: DemoUser, docId: string) {
  return apiRequest<DocumentDetail>(`/obe/documents/${encodeURIComponent(docId)}`, user);
}

function triggerBlobDownload(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export async function convertAndDownloadDocument(
  user: DemoUser,
  docId: string,
  originalFilename: string,
  targetFormat: OutputDocFormat,
) {
  const resp = await fetch(
    `/api/v1/obe/documents/${encodeURIComponent(docId)}/convert?target_format=${encodeURIComponent(targetFormat)}`,
    {
      method: 'POST',
      headers: authHeaders(user),
    },
  );
  if (!resp.ok) {
    throw new Error(`Conversion failed (${resp.status})`);
  }
  const blob = await resp.blob();
  const stem = originalFilename.replace(/\.[^.]+$/, '') || 'converted';
  triggerBlobDownload(blob, `${stem}.${targetFormat}`);
}

export async function convertRawAndDownload(
  user: DemoUser,
  payload: {
    title: string;
    target_format: OutputDocFormat;
    raw_text: string;
  },
) {
  const resp = await fetch('/api/v1/obe/documents/convert-raw', {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      ...authHeaders(user),
    },
    body: JSON.stringify(payload),
  });
  if (!resp.ok) {
    throw new Error(`Raw conversion failed (${resp.status})`);
  }
  const blob = await resp.blob();
  triggerBlobDownload(blob, `${payload.title.replace(/\s+/g, '_')}.${payload.target_format}`);
}

export function fetchCourseOutcomes(user: DemoUser, courseId = CS301_COURSE_ID) {
  return apiRequest<CourseOutcomeItem[]>(`/obe/courses/${encodeURIComponent(courseId)}/cos`, user);
}

export function fetchProgramOutcomes(user: DemoUser, programId = BTECH_CE_PROGRAM_ID) {
  return apiRequest<ProgramOutcomeItem[]>(`/core/programs/${encodeURIComponent(programId)}/outcomes`, user);
}
