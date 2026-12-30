"use client";

import { useMemo, useState } from "react";
import Button from "../components/Button";
import Tabs from "../components/Tabs";
import WorkspaceRail from "../components/WorkspaceRail";
import CoursePicker from "./components/CoursePicker";
import ImportExportModal from "./components/ImportExportModal";
import MappingGrid from "./components/MappingGrid";
import RationalePanel from "./components/RationalePanel";
import ValidationPanel from "./components/ValidationPanel";
import { INITIAL_COURSES, MOCK_ACTORS } from "./mockData";
import styles from "./page.module.css";
import {
  cellKey,
  computeDisagreementGap,
  type CellSource,
  type CellValue,
  type CourseMatrixRecord,
  type CourseOutcomeItem,
  type MappingCell,
  type ProgramOutcomeItem,
} from "./types";
import { validateCourseMatrix } from "./validation";

const ROLE_TABS = [
  { value: "COORDINATOR", label: "Course Coordinator" },
  { value: "HOD", label: "HoD" },
];

export default function CoPoMappingPage() {
  const [actorKey, setActorKey] = useState<"COORDINATOR" | "HOD">(
    "COORDINATOR"
  );
  const actor = MOCK_ACTORS[actorKey];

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

  // Focused cell & pending disagreement state
  const [focusedCoord, setFocusedCoord] = useState<{
    coId: string;
    poId: string;
  } | null>({ coId: "CO1", poId: "PO3" });
  const [pendingDisagreement, setPendingDisagreement] = useState<{
    coId: string;
    poId: string;
    value: CellValue;
  } | null>(null);
  const [disagreementError, setDisagreementError] = useState<string | null>(
    null
  );

  // Screen 6 & Screen 7 modals/prompts
  const [showImportExport, setShowImportExport] = useState(false);
  const [returnComment, setReturnComment] = useState("");
  const [showReturnBox, setShowReturnBox] = useState(false);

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
    if (activeCourse.status === "Approved" || activeCourse.status === "Locked") {
      return true;
    }
    if (actor.role === "HOD") {
      return true;
    }
    // Coordinator cannot edit once Submitted unless returned
    return activeCourse.status === "Submitted";
  }, [activeCourse, actor.role]);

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
    setPendingDisagreement(null);
    setDisagreementError(null);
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

    const gap = computeDisagreementGap(nextValue, existing.ai_value);
    const hasNotes = Boolean(existing.notes && existing.notes.trim().length > 0);

    // Screen 4: Require notes before saving when manual value differs from AI value
    if (gap.differs && !hasNotes) {
      setFocusedCoord({ coId, poId });
      setPendingDisagreement({ coId, poId, value: nextValue });
      setDisagreementError(
        `Notes are required before saving a ${gap.severity} disagreement (${existing.ai_value} → ${nextValue === "NA" ? "N/A" : nextValue}).`
      );
      return false;
    }

    setPendingDisagreement(null);
    setDisagreementError(null);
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

  const handleSaveWithNotes = (
    coId: string,
    poId: string,
    value: CellValue,
    source: CellSource,
    notes: string
  ) => {
    if (!activeCourse || isReadOnly) return;
    const key = cellKey(coId, poId);
    const existing = activeCourse.cells[key];
    if (!existing) return;

    const gap = computeDisagreementGap(value, existing.ai_value);
    if (gap.differs && notes.trim().length === 0) {
      setDisagreementError(
        "Add a faculty note explaining why this value differs from the suggested value."
      );
      return;
    }

    setPendingDisagreement(null);
    setDisagreementError(null);
    updateCourse(activeCourse.course_id, (c) => ({
      ...c,
      cells: {
        ...c.cells,
        [key]: {
          ...existing,
          value,
          source,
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
    setPendingDisagreement(null);
    setDisagreementError(null);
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

  const handleSubmit = () => {
    if (!activeCourse || validation.flags.length > 0) return;
    updateCourse(activeCourse.course_id, (c) => ({
      ...c,
      status: "Submitted",
      hod_comment: undefined,
    }));
  };

  const handleApproveAndLock = () => {
    if (!activeCourse || actor.role !== "HOD") return;
    const today = new Date().toISOString().slice(0, 10);
    updateCourse(activeCourse.course_id, (c) => ({
      ...c,
      status: "Locked",
      approved_at: today,
      hod_comment: undefined,
    }));
    setShowReturnBox(false);
  };

  const handleReturnWithComment = () => {
    if (!activeCourse || actor.role !== "HOD" || !returnComment.trim()) return;
    updateCourse(activeCourse.course_id, (c) => ({
      ...c,
      status: "Draft",
      hod_comment: returnComment.trim(),
    }));
    setReturnComment("");
    setShowReturnBox(false);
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

  const pendingForFocused =
    pendingDisagreement &&
    focusedCoord &&
    pendingDisagreement.coId === focusedCoord.coId &&
    pendingDisagreement.poId === focusedCoord.poId
      ? pendingDisagreement.value
      : undefined;

  return (
    <div className={`${styles.shell} page-canvas-bg`}>
      <WorkspaceRail activeRoute="co-po-mapping" />

      <main className={styles.main}>
        <header className={styles.topBar}>
          <div className={styles.titleBlock}>
            <h1 className="type-headline-md">
              {activeCourse
                ? `${activeCourse.course_code} — ${activeCourse.course_title}`
                : "CO–PO/PSO Mapping"}
            </h1>
            {activeCourse && (
              <span className={styles.statusMeta}>
                {activeCourse.academic_year} · {activeCourse.version} ·{" "}
                {activeCourse.status}
                {activeCourse.approved_at
                  ? ` · Approved ${activeCourse.approved_at}`
                  : ""}
              </span>
            )}
          </div>

          <div className={styles.toolbarActions}>
            <Tabs
              items={ROLE_TABS}
              defaultValue="COORDINATOR"
              ariaLabel="Active role"
              onValueChange={(val) => {
                setActorKey(val as "COORDINATOR" | "HOD");
                setShowReturnBox(false);
              }}
            />

            <Button
              variant="secondary"
              onClick={() => setShowPicker((prev) => !prev)}
            >
              {showPicker ? "Hide courses" : "Switch course"}
            </Button>

            {activeCourse && (
              <Button
                variant="secondary"
                onClick={() => setShowImportExport(true)}
              >
                Import / Export
              </Button>
            )}

            {actor.is_coordinator &&
              activeCourse &&
              activeCourse.status === "Draft" && (
                <Button
                  variant="primary"
                  disabled={validation.flags.length > 0 || aiGenerating}
                  onClick={handleSubmit}
                >
                  Submit for HoD review
                </Button>
              )}

            {actor.role === "HOD" &&
              activeCourse &&
              activeCourse.status === "Submitted" && (
                <>
                  <Button variant="primary" onClick={handleApproveAndLock}>
                    Approve & lock
                  </Button>
                  <Button
                    variant="secondary"
                    onClick={() => setShowReturnBox((prev) => !prev)}
                  >
                    Return with comment
                  </Button>
                </>
              )}
          </div>
        </header>

        {activeCourse?.hod_comment && (
          <div className={styles.hodBanner} role="status">
            <span className="type-label-sm">HoD return comment:</span>
            <span className="type-body-md">{activeCourse.hod_comment}</span>
          </div>
        )}

        {showReturnBox && actor.role === "HOD" && (
          <div className={styles.returnBox}>
            <label className={styles.returnLabel}>
              <span className="type-label-sm">
                Reason for returning to Course Coordinator
              </span>
              <input
                type="text"
                value={returnComment}
                onChange={(e) => setReturnComment(e.target.value)}
                placeholder="Specify which CO–PO alignments need revision..."
                className={styles.returnInput}
              />
            </label>
            <Button
              variant="primary"
              disabled={!returnComment.trim()}
              onClick={handleReturnWithComment}
            >
              Confirm return
            </Button>
            <Button
              variant="tertiary"
              onClick={() => setShowReturnBox(false)}
            >
              Cancel
            </Button>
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
            onRetry={() => {
              setCoursesError(null);
              setCoursesLoading(false);
            }}
          />
        )}

        {activeCourse ? (
          <div className={styles.workspaceGrid}>
            <div className={styles.matrixColumn}>
              <MappingGrid
                course={activeCourse}
                readOnly={isReadOnly}
                aiGenerating={aiGenerating}
                error={gridError}
                onRetry={() => setGridError(null)}
                focusedCoord={focusedCoord}
                onFocusCell={(coId, poId) => {
                  setFocusedCoord({ coId, poId });
                  setDisagreementError(null);
                }}
                onAttemptSaveCell={handleAttemptSaveCell}
                cellFlags={validation.cellFlags}
              />

              <ValidationPanel
                flags={validation.flags}
                onJumpToCell={(coId, poId) => {
                  setFocusedCoord({ coId, poId });
                }}
              />
            </div>

            <div className={styles.sideColumn}>
              <RationalePanel
                cell={focusedCell}
                co={focusedCo}
                po={focusedPo}
                readOnly={isReadOnly}
                pendingDisagreementValue={pendingForFocused}
                disagreementError={disagreementError}
                onSaveWithNotes={handleSaveWithNotes}
                onAcceptAi={handleAcceptAi}
                onCancelPending={() => {
                  setPendingDisagreement(null);
                  setDisagreementError(null);
                }}
              />
            </div>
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
