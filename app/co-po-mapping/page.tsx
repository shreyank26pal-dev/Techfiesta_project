"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Button from "../components/Button";
import WorkspaceRail from "../components/WorkspaceRail";
import {
  aiSuggestMapping,
  approveMappingMatrix,
  fetchMappingCourses,
  importMappingMatrix,
  returnMappingMatrix,
  saveMappingCells,
  submitMappingForHod,
} from "../lib/obeApi";
import CoursePicker from "./components/CoursePicker";
import ImportExportModal from "./components/ImportExportModal";
import MappingGrid from "./components/MappingGrid";
import RationalePanel from "./components/RationalePanel";
import SuggestionsPanel from "./components/SuggestionsPanel";
import ValidationPanel from "./components/ValidationPanel";
import { INITIAL_COURSES } from "./mockData";
import styles from "./page.module.css";
import {
  cellKey,
  type CellSource,
  type CellValue,
  type CourseMatrixRecord,
  type CourseOutcomeItem,
  type ProgramOutcomeItem,
  type UserRole,
} from "./types";
import { validateCourseMatrix } from "./validation";

export default function CoPoMappingPage() {
  const [courses, setCourses] = useState<CourseMatrixRecord[]>(INITIAL_COURSES);
  const [actorRole, setActorRole] = useState<UserRole>("FACULTY");
  const academicYears = useMemo(
    () => Array.from(new Set(courses.map((c) => c.academic_year))),
    [courses]
  );
  const [selectedYear, setSelectedYear] = useState<string>("2026-27");
  const [selectedCourseId, setSelectedCourseId] = useState<string | null>(
    "cs301-2026"
  );
  const [showPicker, setShowPicker] = useState<boolean>(false);

  // Focused cell state
  const [focusedCoord, setFocusedCoord] = useState<{
    coId: string;
    poId: string;
  } | null>({ coId: "CO1", poId: "PO3" });

  // Screen 6 modals
  const [showImportExport, setShowImportExport] = useState(false);

  // Screen 8 loading / error / workflow states
  const [coursesLoading, setCoursesLoading] = useState(true);
  const [coursesError, setCoursesError] = useState<string | null>(null);
  const [aiGenerating, setAiGenerating] = useState(false);
  const [gridError, setGridError] = useState<string | null>(null);
  const [workflowBusy, setWorkflowBusy] = useState(false);

  const loadCourses = useCallback(async () => {
    setCoursesLoading(true);
    setCoursesError(null);
    try {
      const apiCourses = await fetchMappingCourses(actorRole);
      if (apiCourses.length > 0) {
        // Put guru-ui courses first, preserve legacy course-cs301 if needed
        const preferred = apiCourses.filter((c) => c.course_id !== "course-cs301");
        const finalCourses = preferred.length > 0 ? preferred : apiCourses;
        setCourses(finalCourses);
        setSelectedCourseId((prev) =>
          prev && finalCourses.some((c) => c.course_id === prev)
            ? prev
            : finalCourses[0].course_id
        );
      }
    } catch (err) {
      setCoursesError(
        err instanceof Error
          ? `Using offline mock data (backend unavailable: ${err.message})`
          : "Using offline mock data"
      );
    } finally {
      setCoursesLoading(false);
    }
  }, [actorRole]);

  useEffect(() => {
    loadCourses();
  }, [loadCourses]);

  const activeCourse = useMemo(
    () => courses.find((c) => c.course_id === selectedCourseId) ?? null,
    [courses, selectedCourseId]
  );

  const validation = useMemo(() => {
    if (!activeCourse) return { flags: [], cellFlags: {} };
    return validateCourseMatrix(activeCourse);
  }, [activeCourse]);

  const isReadOnly = useMemo(() => {
    if (!activeCourse) return true;
    return (
      activeCourse.status === "Approved" ||
      activeCourse.status === "Locked" ||
      activeCourse.status === "Submitted"
    );
  }, [activeCourse]);

  const replaceCourseRecord = (updated: CourseMatrixRecord) => {
    setCourses((prev) =>
      prev.map((c) => (c.course_id === updated.course_id ? updated : c))
    );
  };

  const updateCourse = (
    courseId: string,
    updater: (course: CourseMatrixRecord) => CourseMatrixRecord
  ) => {
    setCourses((prev) =>
      prev.map((c) => (c.course_id === courseId ? updater(c) : c))
    );
  };

  const handleSelectCourse = (courseId: string) => {
    setSelectedCourseId(courseId);
    setShowPicker(false);
    setGridError(null);
    const target = courses.find((c) => c.course_id === courseId);
    if (target && target.cos[0] && target.pos[0]) {
      setFocusedCoord({
        coId: target.cos[0].co_id,
        poId: target.pos[0].po_id,
      });
    } else {
      setFocusedCoord(null);
    }
  };

  const handleAttemptSaveCell = (
    coId: string,
    poId: string,
    nextValue: CellValue,
    nextSource: CellSource
  ): boolean => {
    if (!activeCourse || isReadOnly) return false;
    const key = cellKey(coId, poId);
    const existing = activeCourse.cells[key];
    if (!existing) return false;

    const courseId = activeCourse.course_id;
    setGridError(null);
    updateCourse(courseId, (c) => ({
      ...c,
      cells: {
        ...c.cells,
        [key]: {
          ...existing,
          value: nextValue,
          source: nextSource,
        },
      },
    }));

    saveMappingCells(
      courseId,
      [{ co_id: coId, po_id: poId, value: nextValue, source: nextSource }],
      actorRole
    )
      .then((updated) => replaceCourseRecord(updated))
      .catch((err) =>
        setGridError(err instanceof Error ? err.message : "Failed to save cell.")
      );
    return true;
  };

  const handleSaveNotes = (coId: string, poId: string, notes: string) => {
    if (!activeCourse || isReadOnly) return;
    const key = cellKey(coId, poId);
    const existing = activeCourse.cells[key];
    if (!existing) return;

    const courseId = activeCourse.course_id;
    setGridError(null);
    updateCourse(courseId, (c) => ({
      ...c,
      cells: {
        ...c.cells,
        [key]: {
          ...existing,
          notes,
        },
      },
    }));

    saveMappingCells(courseId, [{ co_id: coId, po_id: poId, notes }], actorRole)
      .then((updated) => replaceCourseRecord(updated))
      .catch((err) =>
        setGridError(err instanceof Error ? err.message : "Failed to save notes.")
      );
  };

  const handleAcceptAi = (coId: string, poId: string) => {
    if (!activeCourse || isReadOnly) return;
    const key = cellKey(coId, poId);
    const existing = activeCourse.cells[key];
    if (!existing) return;

    const courseId = activeCourse.course_id;
    setGridError(null);
    updateCourse(courseId, (c) => ({
      ...c,
      cells: {
        ...c.cells,
        [key]: {
          ...existing,
          value: existing.ai_value,
          source: "ai",
        },
      },
    }));

    saveMappingCells(
      courseId,
      [{ co_id: coId, po_id: poId, accept_ai: true, source: "ai" }],
      actorRole
    )
      .then((updated) => replaceCourseRecord(updated))
      .catch((err) =>
        setGridError(err instanceof Error ? err.message : "Failed to apply suggestion.")
      );
  };

  const handleConfirmImport = async (
    cos: CourseOutcomeItem[],
    pos: ProgramOutcomeItem[]
  ) => {
    if (!activeCourse) return;
    setAiGenerating(true);
    setGridError(null);

    try {
      const updated = await importMappingMatrix(
        activeCourse.course_id,
        cos,
        pos,
        actorRole
      );
      replaceCourseRecord(updated);
      if (updated.cos[0] && updated.pos[0]) {
        setFocusedCoord({
          coId: updated.cos[0].co_id,
          poId: updated.pos[0].po_id,
        });
      }
    } catch (err) {
      setGridError(err instanceof Error ? err.message : "Import failed.");
    } finally {
      setAiGenerating(false);
    }
  };

  const handleRunAiSuggest = async () => {
    if (!activeCourse || isReadOnly) return;
    setAiGenerating(true);
    setGridError(null);
    try {
      const updated = await aiSuggestMapping(activeCourse.course_id, false, actorRole);
      replaceCourseRecord(updated);
    } catch (err) {
      setGridError(err instanceof Error ? err.message : "AI suggest failed.");
    } finally {
      setAiGenerating(false);
    }
  };

  const handleSubmitHod = async () => {
    if (!activeCourse) return;
    setWorkflowBusy(true);
    setGridError(null);
    try {
      const updated = await submitMappingForHod(activeCourse.course_id, actorRole);
      replaceCourseRecord(updated);
    } catch (err) {
      setGridError(err instanceof Error ? err.message : "Submit failed.");
    } finally {
      setWorkflowBusy(false);
    }
  };

  const handleApproveHod = async () => {
    if (!activeCourse) return;
    setWorkflowBusy(true);
    setGridError(null);
    try {
      const updated = await approveMappingMatrix(activeCourse.course_id, "HOD");
      replaceCourseRecord(updated);
    } catch (err) {
      setGridError(err instanceof Error ? err.message : "Approval failed.");
    } finally {
      setWorkflowBusy(false);
    }
  };

  const handleReturnHod = async () => {
    if (!activeCourse) return;
    const comment = window.prompt(
      "Enter HoD revision comment for returning this matrix to Draft:",
      "Please review PO alignment and add notes for overrides."
    );
    if (!comment || !comment.trim()) return;
    setWorkflowBusy(true);
    setGridError(null);
    try {
      const updated = await returnMappingMatrix(
        activeCourse.course_id,
        comment.trim(),
        "HOD"
      );
      replaceCourseRecord(updated);
    } catch (err) {
      setGridError(err instanceof Error ? err.message : "Return failed.");
    } finally {
      setWorkflowBusy(false);
    }
  };

  const focusedCell = useMemo(() => {
    if (!activeCourse || !focusedCoord) return null;
    return (
      activeCourse.cells[cellKey(focusedCoord.coId, focusedCoord.poId)] ?? null
    );
  }, [activeCourse, focusedCoord]);

  const focusedCo = useMemo(() => {
    if (!activeCourse || !focusedCoord) return null;
    return (
      activeCourse.cos.find((c) => c.co_id === focusedCoord.coId) ?? null
    );
  }, [activeCourse, focusedCoord]);

  const focusedPo = useMemo(() => {
    if (!activeCourse || !focusedCoord) return null;
    return (
      activeCourse.pos.find((p) => p.po_id === focusedCoord.poId) ?? null
    );
  }, [activeCourse, focusedCoord]);

  return (
    <div className={`${styles.shell} page-canvas-bg`}>
      <WorkspaceRail activeRoute="co-po-mapping" />

      <main className={styles.main}>
        <header className={styles.topBar}>
          <div className={styles.floatingPill}>
            <h1 className={`type-title-lg ${styles.courseTitle}`}>
              {activeCourse ? activeCourse.course_title : "CO–PO/PSO Mapping"}
            </h1>
            {activeCourse && (
              <span className="type-label-sm" style={{ opacity: 0.72 }}>
                {activeCourse.status}
              </span>
            )}
            <Button
              variant="secondary"
              onClick={() => setShowPicker((prev) => !prev)}
            >
              {showPicker ? "Close courses" : "Switch course"}
            </Button>
          </div>

          {activeCourse && (
            <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
              <Button
                variant="tertiary"
                onClick={() =>
                  setActorRole((r) => (r === "FACULTY" ? "HOD" : "FACULTY"))
                }
              >
                Role: {actorRole}
              </Button>

              {activeCourse.status === "Draft" && (
                <>
                  <Button
                    variant="secondary"
                    onClick={handleRunAiSuggest}
                    disabled={aiGenerating || workflowBusy}
                  >
                    {aiGenerating ? "Suggesting…" : "AI Suggest"}
                  </Button>
                  <Button
                    variant="primary"
                    onClick={handleSubmitHod}
                    disabled={workflowBusy || aiGenerating}
                  >
                    Submit to HoD
                  </Button>
                </>
              )}

              {actorRole === "HOD" &&
                (activeCourse.status === "Submitted" ||
                  activeCourse.status === "Approved") && (
                  <>
                    <Button
                      variant="primary"
                      onClick={handleApproveHod}
                      disabled={workflowBusy}
                    >
                      Approve & Lock
                    </Button>
                    <Button
                      variant="secondary"
                      onClick={handleReturnHod}
                      disabled={workflowBusy}
                    >
                      Return to Draft
                    </Button>
                  </>
                )}

              <Button
                variant="secondary"
                onClick={() => setShowImportExport(true)}
                aria-label="Import or Export"
              >
                <svg
                  width="15"
                  height="15"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  aria-hidden="true"
                  style={{ marginRight: 6, verticalAlign: "-2px" }}
                >
                  <path d="M7 16V4m0 0L3 8m4-4l4 4" />
                  <path d="M17 8v12m0 0l4-4m-4 4l-4-4" />
                </svg>
                Import / Export
              </Button>
            </div>
          )}
        </header>

        {activeCourse?.hod_comment && (
          <div role="status" className="type-body-md" style={{ color: "#9a3412" }}>
            HoD Revision Note: {activeCourse.hod_comment}
          </div>
        )}

        {showPicker && (
          <CoursePicker
            courses={courses}
            academicYears={academicYears}
            selectedYear={selectedYear}
            onSelectYear={setSelectedYear}
            selectedCourseId={selectedCourseId}
            onSelectCourse={handleSelectCourse}
            loading={coursesLoading}
            error={coursesError}
            onRetry={loadCourses}
          />
        )}

        {activeCourse ? (
          <div className={styles.workspaceStack}>
            <MappingGrid
              course={activeCourse}
              readOnly={isReadOnly}
              aiGenerating={aiGenerating}
              error={gridError}
              onRetry={() => {
                setGridError(null);
                loadCourses();
              }}
              focusedCoord={focusedCoord}
              onFocusCell={(coId, poId) => {
                setFocusedCoord({ coId, poId });
              }}
              onAttemptSaveCell={handleAttemptSaveCell}
              cellFlags={validation.cellFlags}
            />

            <div className={styles.bottomDock}>
              <RationalePanel
                cell={focusedCell}
                co={focusedCo}
                po={focusedPo}
                readOnly={isReadOnly}
                onSaveNotes={handleSaveNotes}
              />

              <SuggestionsPanel
                cell={focusedCell}
                readOnly={isReadOnly}
                onAcceptAi={handleAcceptAi}
              />
            </div>

            <ValidationPanel
              flags={validation.flags}
              onJumpToCell={(coId, poId) => {
                setFocusedCoord({ coId, poId });
              }}
            />
          </div>
        ) : (
          <div className={styles.emptySelection}>
            <p className="type-title-md">Select a course to open its matrix</p>
            <Button variant="secondary" onClick={() => setShowPicker(true)}>
              Open course picker
            </Button>
          </div>
        )}
      </main>

      {showImportExport && activeCourse && (
        <ImportExportModal
          course={activeCourse}
          readOnly={isReadOnly}
          onClose={() => setShowImportExport(false)}
          onConfirmImport={handleConfirmImport}
        />
      )}
    </div>
  );
}
