"use client";

import { useMemo, useState } from "react";
import Button from "../components/Button";
import WorkspaceRail from "../components/WorkspaceRail";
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
  type MappingCell,
  type ProgramOutcomeItem,
} from "./types";
import { validateCourseMatrix } from "./validation";

export default function CoPoMappingPage() {
  const [courses, setCourses] = useState<CourseMatrixRecord[]>(INITIAL_COURSES);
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

  // Screen 8 loading / error / empty simulation states
  const [coursesLoading, setCoursesLoading] = useState(false);
  const [coursesError, setCoursesError] = useState<string | null>(null);
  const [aiGenerating, setAiGenerating] = useState(false);
  const [gridError, setGridError] = useState<string | null>(null);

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

    updateCourse(activeCourse.course_id, (c) => ({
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
    return true;
  };

  const handleSaveNotes = (coId: string, poId: string, notes: string) => {
    if (!activeCourse || isReadOnly) return;
    const key = cellKey(coId, poId);
    const existing = activeCourse.cells[key];
    if (!existing) return;

    updateCourse(activeCourse.course_id, (c) => ({
      ...c,
      cells: {
        ...c.cells,
        [key]: {
          ...existing,
          notes,
        },
      },
    }));
  };

  const handleAcceptAi = (coId: string, poId: string) => {
    if (!activeCourse || isReadOnly) return;
    const key = cellKey(coId, poId);
    const existing = activeCourse.cells[key];
    if (!existing) return;
    updateCourse(activeCourse.course_id, (c) => ({
      ...c,
      cells: {
        ...c.cells,
        [key]: {
          ...existing,
          value: existing.ai_value,
          source: "manual",
        },
      },
    }));
  };

  const handleConfirmImport = (
    cos: CourseOutcomeItem[],
    pos: ProgramOutcomeItem[]
  ) => {
    if (!activeCourse) return;
    setAiGenerating(true);
    setGridError(null);

    // Simulate async AI suggestion generation after Excel import
    setTimeout(() => {
      const nextCells: Record<string, MappingCell> = {};
      cos.forEach((co, rIdx) => {
        pos.forEach((po, cIdx) => {
          const aiVal: Exclude<CellValue, null> =
            (rIdx + cIdx) % 4 === 0
              ? "3"
              : (rIdx + cIdx) % 3 === 0
                ? "2"
                : (rIdx + cIdx) % 5 === 0
                  ? "NA"
                  : "1";
          nextCells[cellKey(co.co_id, po.po_id)] = {
            co_id: co.co_id,
            co_text: co.co_text,
            bloom_level: co.bloom_level,
            po_id: po.po_id,
            value: aiVal,
            source: "ai",
            ai_value: aiVal,
            rationale: `Baseline rubric match (${aiVal === "NA" ? "N/A" : `level ${aiVal}`}) for ${co.co_id} (${co.bloom_level}) and ${po.po_id} (${po.short_name}).`,
            notes: "",
            validation_flags: [],
          };
        });
      });

      updateCourse(activeCourse.course_id, (c) => ({
        ...c,
        status: "Draft",
        cos,
        pos,
        cells: nextCells,
      }));
      if (cos[0] && pos[0]) {
        setFocusedCoord({ coId: cos[0].co_id, poId: pos[0].po_id });
      }
      setAiGenerating(false);
    }, 1100);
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
            <Button
              variant="secondary"
              onClick={() => setShowPicker((prev) => !prev)}
            >
              {showPicker ? "Close courses" : "Switch course"}
            </Button>
          </div>

          {activeCourse && (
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
          )}
        </header>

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
            onRetry={() => {
              setCoursesError(null);
              setCoursesLoading(false);
            }}
          />
        )}

        {activeCourse ? (
          <div className={styles.workspaceStack}>
            <MappingGrid
              course={activeCourse}
              readOnly={isReadOnly}
              aiGenerating={aiGenerating}
              error={gridError}
              onRetry={() => setGridError(null)}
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
