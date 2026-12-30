import { useCallback, useEffect, useState } from 'react';
import {
  ArrowRightLeft,
  CheckCircle2,
  Database,
  FileDown,
  FileText,
  FolderTree,
  Upload,
} from 'lucide-react';
import type { DemoUser } from '../../shared/types/contracts';
import {
  CS301_COURSE_ID,
  convertAndDownloadDocument,
  convertRawAndDownload,
  fetchCourseOutcomes,
  fetchDocumentDetail,
  fetchProgramOutcomes,
  listCourseDocuments,
  uploadSortedDocuments,
  type CourseOutcomeItem,
  type DocumentDetail,
  type DocumentSummary,
  type DocumentUploadResult,
  type OutputDocFormat,
  type ProgramOutcomeItem,
} from './api';

interface Props {
  user: DemoUser;
}

const DESTINATION_TABS = [
  { id: '', label: 'All Routed Docs' },
  { id: '1.1_CO_SETTING', label: '1.1 CO Setting' },
  { id: '1.2_CO_PO_MAPPING', label: '1.2 CO-PO Mapping' },
  { id: '2.0_TEACHING_ALIGNMENT', label: '2.0 Teaching' },
  { id: '2.1_ASSESSMENT_ALIGNMENT', label: '2.1 Assessment (Team 2)' },
  { id: '4.1_STUDENT_MARKS', label: '4.1 Student Marks' },
];

const DOC_TYPE_OPTIONS = [
  { value: 'AUTO', label: 'Auto-Detect & Route Directly (Recommended)' },
  { value: 'SYLLABUS', label: 'Course Syllabus -> 1.1 CO Setting' },
  { value: 'OLDER_ATTAINMENT', label: 'Older CO Attainment -> 1.1 CO Setting' },
  { value: 'CO_DRAFT', label: 'CO Draft -> 1.1 CO Setting' },
  { value: 'CO_PO_MATRIX', label: 'CO-PO Matrix -> 1.2 CO-PO Mapping' },
  { value: 'LESSON_PLAN', label: 'Lesson Plan -> 2.0 Teaching Alignment' },
  { value: 'QUESTION_PAPER', label: 'Question Paper -> 2.1 Assessment (Team 2)' },
  { value: 'MARKSHEET', label: 'Student Marksheet -> 4.1 Student Marks' },
];

const EXPORT_FORMATS: OutputDocFormat[] = ['md', 'xlsx', 'pdf', 'csv', 'json', 'txt'];

export function DocumentHubPage({ user }: Props) {
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [docType, setDocType] = useState('AUTO');
  const [uploading, setUploading] = useState(false);
  const [recentUploads, setRecentUploads] = useState<DocumentUploadResult[]>([]);
  const [activeDestFilter, setActiveDestFilter] = useState('');
  const [docs, setDocs] = useState<DocumentSummary[]>([]);
  const [selectedDoc, setSelectedDoc] = useState<DocumentDetail | null>(null);
  const [cos, setCos] = useState<CourseOutcomeItem[]>([]);
  const [pos, setPos] = useState<ProgramOutcomeItem[]>([]);
  const [rawTitle, setRawTitle] = useState('CS301_Quick_Note');
  const [rawText, setRawText] = useState(
    'Unit 1: Arrays and Complexity\nUnit 2: Pointers and Linked Lists\nUnit 3: Stacks and Queues',
  );
  const [rawFormat, setRawFormat] = useState<OutputDocFormat>('md');
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadWorkspaceData = useCallback(async () => {
    try {
      const [docList, coList, poList] = await Promise.all([
        listCourseDocuments(user, activeDestFilter || undefined, CS301_COURSE_ID),
        fetchCourseOutcomes(user, CS301_COURSE_ID),
        fetchProgramOutcomes(user),
      ]);
      setDocs(docList);
      setCos(coList);
      setPos(poList);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load OBE scaffolding data');
    }
  }, [user, activeDestFilter]);

  useEffect(() => {
    loadWorkspaceData();
  }, [loadWorkspaceData]);

  async function handleUploadSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (selectedFiles.length === 0) {
      setError('Select at least one file (PDF, DOCX, CSV, XLSX, MD, TXT, or JSON) before uploading.');
      return;
    }
    setUploading(true);
    setError(null);
    setStatusMessage(null);
    try {
      const uploaded = await uploadSortedDocuments(user, selectedFiles, docType, CS301_COURSE_ID);
      setRecentUploads(uploaded);
      setSelectedFiles([]);
      setStatusMessage(
        `Sorted and stored ${uploaded.length} document(s) directly into their target module folders.`,
      );
      await loadWorkspaceData();
      if (uploaded[0]) {
        const detail = await fetchDocumentDetail(user, uploaded[0].id);
        setSelectedDoc(detail);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Upload failed');
    } finally {
      setUploading(false);
    }
  }

  async function handleInspectDoc(docId: string) {
    setError(null);
    try {
      const detail = await fetchDocumentDetail(user, docId);
      setSelectedDoc(detail);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not inspect document');
    }
  }

  async function handleConvert(doc: DocumentDetail, fmt: OutputDocFormat) {
    setError(null);
    try {
      await convertAndDownloadDocument(user, doc.id, doc.original_filename, fmt);
      setStatusMessage(`Converted "${doc.original_filename}" to .${fmt.toUpperCase()}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Conversion failed');
    }
  }

  async function handleRawConvert(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await convertRawAndDownload(user, {
        title: rawTitle || 'AcadIQ_Export',
        target_format: rawFormat,
        raw_text: rawText,
      });
      setStatusMessage(`Exported "${rawTitle}.${rawFormat}".`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Raw export failed');
    }
  }

  const canUpload = user.role !== 'STUDENT';

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">
            EE04 Scaffolding: Sorted Document Hub &amp; Format Converter
          </h1>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">
            Upload files once to route them straight to 1.1 CO Setting, 1.2 Mapping, Team 2 Question Setting, or Attainment—and convert between PDF, DOCX, MD, XLSX, CSV, JSON, and TXT.
          </p>
        </div>

        <div className="flex items-center gap-3 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs dark:border-slate-800 dark:bg-slate-900">
          <Database className="h-4 w-4 text-emerald-600" aria-hidden="true" />
          <span>
            DB Seeded: <strong>{cos.length} COs</strong> · <strong>{pos.length} PO/PSOs</strong> (CS301)
          </span>
        </div>
      </div>

      {error && (
        <div role="alert" className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-sm text-rose-900 dark:text-rose-200">
          {error}
        </div>
      )}

      {statusMessage && (
        <div role="status" aria-live="polite" className="flex items-center gap-2 rounded-lg border border-emerald-600/40 bg-emerald-500/10 p-3 text-sm text-emerald-900 dark:text-emerald-200">
          <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
          <span>{statusMessage}</span>
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Left: Sorted Document Upload Form */}
        <section className="card-surface rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <h2 id="upload-form-heading" className="flex items-center gap-2 text-lg font-semibold">
            <Upload className="h-5 w-5 text-blue-600" aria-hidden="true" />
            <span>Sorted Document Upload</span>
          </h2>

          {!canUpload ? (
            <p className="mt-3 text-sm text-slate-600 dark:text-slate-300">
              Switch Demo Persona to <strong>Dr. S. Kulkarni (Coordinator)</strong> or <strong>Prof. R. Deshmukh</strong> to upload and route course documents.
            </p>
          ) : (
            <form
              method="POST"
              aria-labelledby="upload-form-heading"
              onSubmit={handleUploadSubmit}
              className="mt-4 space-y-4"
            >
              <div className="flex flex-col gap-1.5">
                <label htmlFor="doc-type-select" className="text-sm font-medium">
                  Target Routing Mode
                </label>
                <select
                  id="doc-type-select"
                  name="doc_type"
                  value={docType}
                  onChange={(e) => setDocType(e.target.value)}
                  aria-describedby="doc-type-help"
                  className="min-h-11 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-800"
                >
                  {DOC_TYPE_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </select>
                <span id="doc-type-help" className="text-xs text-slate-500 dark:text-slate-400">
                  AUTO inspects columns and headings to route directly into 1.1, 1.2, 2.1 (Team 2), or 4.1.
                </span>
              </div>

              <div className="flex flex-col gap-1.5">
                <label htmlFor="doc-file-input" className="text-sm font-medium">
                  Select File(s) <span aria-hidden="true">*</span>
                </label>
                <input
                  id="doc-file-input"
                  name="files"
                  type="file"
                  multiple
                  accept=".pdf,.docx,.csv,.xlsx,.md,.txt,.json"
                  onChange={(e) => setSelectedFiles(Array.from(e.target.files || []))}
                  className="rounded-lg border border-dashed border-slate-400 p-3 text-sm dark:border-slate-700"
                />
                {selectedFiles.length > 0 && (
                  <p className="text-xs text-slate-600 dark:text-slate-300">
                    Selected: {selectedFiles.map((f) => f.name).join(', ')}
                  </p>
                )}
              </div>

              <button
                type="submit"
                disabled={uploading}
                className="inline-flex min-h-11 items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-60"
              >
                <Upload className="h-4 w-4" aria-hidden="true" />
                <span>{uploading ? 'Parsing & Routing...' : 'Upload & Sort to Target Module'}</span>
              </button>
            </form>
          )}

          {recentUploads.length > 0 && (
            <div className="mt-5 space-y-2 border-t border-slate-200 pt-4 dark:border-slate-800">
              <h3 className="text-xs font-semibold uppercase text-slate-500">Latest Routing Decisions</h3>
              <ul className="space-y-2 text-xs">
                {recentUploads.map((r) => (
                  <li key={r.id} className="rounded-lg border border-slate-200 p-2.5 dark:border-slate-800">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-semibold">{r.original_filename}</span>
                      <span className="rounded-full bg-blue-600/15 px-2 py-0.5 font-mono font-semibold text-blue-700 dark:text-blue-300">
                        {r.target_destination}
                      </span>
                    </div>
                    <p className="mt-1 text-slate-600 dark:text-slate-300">{r.routing_reason}</p>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </section>

        {/* Right: Standalone Text / Payload Format Converter */}
        <section className="card-surface rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <h2 id="raw-convert-heading" className="flex items-center gap-2 text-lg font-semibold">
            <ArrowRightLeft className="h-5 w-5 text-emerald-600" aria-hidden="true" />
            <span>Quick Document Format Converter</span>
          </h2>
          <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">
            Convert raw CO/syllabus text directly into Markdown, Excel (.xlsx), PDF, CSV, JSON, or TXT.
          </p>

          <form
            method="POST"
            aria-labelledby="raw-convert-heading"
            onSubmit={handleRawConvert}
            className="mt-4 space-y-3"
          >
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div className="flex flex-col gap-1">
                <label htmlFor="raw-title-input" className="text-xs font-medium">
                  Output Filename
                </label>
                <input
                  id="raw-title-input"
                  name="title"
                  type="text"
                  value={rawTitle}
                  onChange={(e) => setRawTitle(e.target.value)}
                  required
                  className="min-h-10 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm dark:border-slate-700 dark:bg-slate-800"
                />
              </div>

              <div className="flex flex-col gap-1">
                <label htmlFor="raw-format-select" className="text-xs font-medium">
                  Target Format
                </label>
                <select
                  id="raw-format-select"
                  name="target_format"
                  value={rawFormat}
                  onChange={(e) => setRawFormat(e.target.value as OutputDocFormat)}
                  className="min-h-10 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm uppercase dark:border-slate-700 dark:bg-slate-800"
                >
                  {EXPORT_FORMATS.map((fmt) => (
                    <option key={fmt} value={fmt}>
                      .{fmt.toUpperCase()}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="flex flex-col gap-1">
              <label htmlFor="raw-content-area" className="text-xs font-medium">
                Source Content
              </label>
              <textarea
                id="raw-content-area"
                name="raw_text"
                rows={4}
                value={rawText}
                onChange={(e) => setRawText(e.target.value)}
                required
                className="rounded-lg border border-slate-300 bg-white p-2.5 text-sm dark:border-slate-700 dark:bg-slate-800"
              />
            </div>

            <button
              type="submit"
              className="inline-flex min-h-11 items-center gap-2 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-700"
            >
              <FileDown className="h-4 w-4" aria-hidden="true" />
              <span>Convert &amp; Download .{rawFormat.toUpperCase()}</span>
            </button>
          </form>
        </section>
      </div>

      {/* Routed Document Library + Inspector */}
      <section className="card-surface rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="flex items-center gap-2 text-lg font-semibold">
            <FolderTree className="h-5 w-5 text-blue-600" aria-hidden="true" />
            <span>Documents Sorted by Target Module ({docs.length})</span>
          </h2>
          <div className="flex flex-wrap gap-1.5">
            {DESTINATION_TABS.map((t) => (
              <button
                key={t.id || 'all'}
                type="button"
                aria-pressed={activeDestFilter === t.id}
                onClick={() => setActiveDestFilter(t.id)}
                className={`rounded-md border px-2.5 py-1 text-xs font-medium ${
                  activeDestFilter === t.id
                    ? 'border-blue-600 bg-blue-600 text-white'
                    : 'border-slate-300 bg-slate-50 text-slate-800 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>
        </div>

        <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-3">
          <div className="space-y-2">
            {docs.length === 0 ? (
              <p className="text-sm text-slate-500">
                No documents in this folder yet. Upload a file above to see it routed here automatically.
              </p>
            ) : (
              docs.map((d) => (
                <button
                  key={d.id}
                  type="button"
                  onClick={() => handleInspectDoc(d.id)}
                  className={`w-full rounded-lg border p-3 text-left text-sm transition-colors ${
                    selectedDoc?.id === d.id
                      ? 'border-blue-600 bg-blue-500/5'
                      : 'border-slate-200 hover:bg-slate-50 dark:border-slate-800 dark:hover:bg-slate-800/50'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="truncate font-semibold">{d.original_filename}</span>
                    <span className="shrink-0 rounded bg-slate-100 px-1.5 py-0.5 font-mono text-xs uppercase dark:bg-slate-800">
                      {d.source_extension}
                    </span>
                  </div>
                  <div className="mt-1 flex items-center justify-between text-xs text-slate-500">
                    <span>{d.doc_type}</span>
                    <span className="font-mono text-blue-700 dark:text-blue-300">{d.target_destination}</span>
                  </div>
                </button>
              ))
            )}
          </div>

          <div className="lg:col-span-2 rounded-lg border border-slate-200 p-4 dark:border-slate-800">
            {!selectedDoc ? (
              <div className="flex h-40 items-center justify-center text-sm text-slate-500">
                Select any uploaded document on the left to preview extracted content and convert formats.
              </div>
            ) : (
              <div className="space-y-4">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <h3 className="flex items-center gap-2 text-base font-bold">
                      <FileText className="h-4 w-4 text-blue-600" aria-hidden="true" />
                      <span>{selectedDoc.original_filename}</span>
                    </h3>
                    <p className="mt-0.5 text-xs text-slate-600 dark:text-slate-300">
                      Routed to <strong>{selectedDoc.target_destination}</strong> ({Math.round(selectedDoc.routing_confidence * 100)}% confidence) — {selectedDoc.routing_reason}
                    </p>
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-xs font-semibold uppercase text-slate-500">Convert &amp; Download:</span>
                  {EXPORT_FORMATS.map((fmt) => (
                    <button
                      key={fmt}
                      type="button"
                      onClick={() => handleConvert(selectedDoc, fmt)}
                      className="inline-flex items-center gap-1 rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs font-semibold uppercase hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:hover:bg-slate-700"
                    >
                      <FileDown className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>{fmt}</span>
                    </button>
                  ))}
                </div>

                <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-950/60">
                  <p className="text-xs font-semibold uppercase text-slate-500">
                    Extracted Text Preview ({selectedDoc.extracted_payload.sections?.length || 0} sections,{' '}
                    {selectedDoc.extracted_payload.tables?.length || 0} tables)
                  </p>
                  <pre className="mt-2 max-h-56 overflow-auto whitespace-pre-wrap text-xs leading-relaxed text-slate-800 dark:text-slate-200">
                    {selectedDoc.extracted_payload.raw_text || '(No text extracted)'}
                  </pre>
                </div>
              </div>
            )}
          </div>
        </div>
      </section>
    </div>
  );
}
