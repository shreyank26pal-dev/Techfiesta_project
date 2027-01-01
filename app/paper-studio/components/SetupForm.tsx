"use client";

import { useState } from "react";
import Button from "../../components/Button";
import Card from "../../components/Card";
import type { SetupInput } from "../api";
import type { CourseVersion, Paper, PaperSection } from "../types";
import { BLOOMS_NAMES } from "../types";
import { CheckField, ErrorNote, SelectField, TextField } from "./fields";
import styles from "./SetupForm.module.css";

interface SetupFormProps {
  course: CourseVersion;
  courses?: CourseVersion[];
  paper: Paper;
  busy: boolean;
  onSave: (input: SetupInput) => Promise<void>;
  onSwitchCourse?: (courseVersionId: string) => Promise<void>;
}

interface CoRowState {
  ticked: boolean;
  min_marks: number;
}

interface SectionRow {
  name: string;
  attempt: number;
  question_count: number;
  /** Marks per question: "10", or sub-part marks like "3+2". */
  partsText: string;
  or_pairs: boolean;
}

/** "3+2" -> [3, 2]; null when the text is not marks. */
function parseParts(text: string): number[] | null {
  if (!/^\s*\d+(\s*\+\s*\d+)*\s*$/.test(text)) return null;
  const parts = text.split("+").map((p) => Number(p.trim()));
  return parts.every((p) => p >= 1 && p <= 100) ? parts : null;
}

/** Rebuild a form row from a stored section (flat, sub-parts or OR pairs). */
function toRow(section: PaperSection, questions: Paper["questions"]): SectionRow {
  const first = section.children[0];
  const partsOf = (child: typeof first): string => {
    if (typeof child === "string") return String(questions[child]?.marks ?? 2);
    if (child.attempt) return partsOf(child.children[0]);
    return child.children
      .map((qid) => (typeof qid === "string" ? (questions[qid]?.marks ?? 2) : 2))
      .join("+");
  };
  const orPairs = typeof first !== "string" && Boolean(first?.attempt);
  return {
    name: section.name,
    attempt: section.attempt,
    question_count: orPairs ? section.children.length * 2 : section.children.length,
    partsText: first === undefined ? "2" : partsOf(first),
    or_pairs: orPairs,
  };
}

export default function SetupForm({
  course,
  courses = [],
  paper,
  busy,
  onSave,
  onSwitchCourse,
}: SetupFormProps) {
  const [totalMarks, setTotalMarks] = useState(paper.total_marks);
  const [coRows, setCoRows] = useState<Record<string, CoRowState>>(() => {
    const rows: Record<string, CoRowState> = {};
    for (const co of course.outcomes) {
      const tested = paper.cos_tested.find((t) => t.co_id === co.co_id);
      rows[co.co_id] = { ticked: Boolean(tested), min_marks: tested?.min_marks ?? 2 };
    }
    return rows;
  });
  const [sections, setSections] = useState<SectionRow[]>(() =>
    paper.sections.map((s) => toRow(s, paper.questions)),
  );
  const [error, setError] = useState<string | null>(null);
  const [savedNotice, setSavedNotice] = useState(false);

  const totalOf = (row: SectionRow) => {
    const parts = parseParts(row.partsText);
    return parts ? parts.reduce((a, b) => a + b, 0) : 0;
  };
  const attemptedOf = (row: SectionRow) =>
    (row.or_pairs ? Math.floor(row.question_count / 2) : row.attempt) * totalOf(row);
  const attempted = sections.reduce((sum, s) => sum + attemptedOf(s), 0);
  const printed = sections.reduce((sum, s) => sum + s.question_count * totalOf(s), 0);

  const patchSection = (index: number, patch: Partial<SectionRow>) => {
    setSections((prev) => prev.map((s, i) => (i === index ? { ...s, ...patch } : s)));
  };

  const handleSave = async () => {
    setError(null);
    for (const row of sections) {
      if (!parseParts(row.partsText)) {
        setError(
          `Section ${row.name}: marks must be a number such as 10, or sub-parts such as 3+2.`,
        );
        return;
      }
    }
    const input: SetupInput = {
      total_marks: totalMarks,
      cos_tested: Object.entries(coRows)
        .filter(([, row]) => row.ticked)
        .map(([co_id, row]) => ({ co_id, min_marks: row.min_marks })),
      sections: sections.map((row) => ({
        name: row.name,
        attempt: row.or_pairs ? Math.max(1, Math.floor(row.question_count / 2)) : row.attempt,
        question_count: row.question_count,
        parts: parseParts(row.partsText) ?? [],
        or_pairs: row.or_pairs,
      })),
    };
    try {
      setSavedNotice(false);
      await onSave(input);
      setSavedNotice(true);
      window.setTimeout(() => setSavedNotice(false), 3500);
    } catch (err) {
      setError(err instanceof Error ? err.message : "The setup could not be saved.");
    }
  };

  return (
    <Card as="section" className={styles.form}>
      {courses.length > 1 && onSwitchCourse && (
        <div className={styles.block}>
          <h2 className={`type-title-lg ${styles.blockTitle}`}>Subject / Course</h2>
          <div className={styles.coursePickerWrap}>
            <SelectField
              label="Select approved syllabus course"
              value={course._id}
              disabled={busy}
              onChange={async (e) => {
                const nextId = e.target.value;
                if (nextId === course._id) return;
                setError(null);
                try {
                  await onSwitchCourse(nextId);
                } catch (err) {
                  setError(
                    err instanceof Error ? err.message : "The course could not be switched.",
                  );
                }
              }}
            >
              {courses.map((c) => (
                <option key={c._id} value={c._id}>
                  {c.course_code} — {c.course_title} ({c.outcomes.length} COs)
                </option>
              ))}
            </SelectField>
          </div>
        </div>
      )}

      <div className={styles.block}>
        <h2 className={`type-title-lg ${styles.blockTitle}`}>
          {course.course_code} · {course.course_title} — COs this paper tests
        </h2>
        {course.outcomes.map((co) => {
          const row = coRows[co.co_id] ?? { ticked: true, min_marks: 2 };
          return (
            <div key={co.co_id} className={styles.coRow}>
              <div className={styles.coMain}>
                <CheckField
                  label={`${co.co_id}: ${co.statement} (${BLOOMS_NAMES[co.blooms_level]})`}
                  checked={row.ticked}
                  onChange={(e) =>
                    setCoRows((prev) => ({
                      ...prev,
                      [co.co_id]: { ...row, ticked: e.target.checked },
                    }))
                  }
                />
                {co.topics && co.topics.length > 0 && (
                  <p className={styles.coTopics}>
                    Syllabus topics: {co.topics.join(" · ")}
                  </p>
                )}
              </div>
              {row.ticked && (
                <span className={styles.minMarks}>
                  <span className={styles.minMarksLabel}>Minimum marks</span>
                  <TextField
                    label=""
                    aria-label={`Minimum marks for ${co.co_id}`}
                    type="number"
                    min={0}
                    narrow
                    value={row.min_marks}
                    onChange={(e) =>
                      setCoRows((prev) => ({
                        ...prev,
                        [co.co_id]: { ...row, min_marks: Number(e.target.value) },
                      }))
                    }
                  />
                </span>
              )}
            </div>
          );
        })}
      </div>

      <div className={styles.block}>
        <h2 className={`type-title-lg ${styles.blockTitle}`}>Paper pattern</h2>
        <TextField
          label="Total marks"
          type="number"
          min={1}
          narrow
          value={totalMarks}
          onChange={(e) => setTotalMarks(Number(e.target.value))}
        />
        {sections.map((section, index) => (
          <div key={index} className={styles.sectionRow}>
            <TextField
              label="Section"
              narrow
              value={section.name}
              onChange={(e) => patchSection(index, { name: e.target.value })}
            />
            <TextField
              label="Questions"
              type="number"
              min={1}
              narrow
              value={section.question_count}
              onChange={(e) => patchSection(index, { question_count: Number(e.target.value) })}
            />
            <TextField
              label="Marks each (10, or 3+2 for sub-parts)"
              narrow
              value={section.partsText}
              onChange={(e) => patchSection(index, { partsText: e.target.value })}
            />
            {section.or_pairs ? (
              <TextField label="Attempt" narrow disabled value="1 per pair" />
            ) : (
              <TextField
                label="Attempt"
                type="number"
                min={1}
                narrow
                value={section.attempt}
                onChange={(e) => patchSection(index, { attempt: Number(e.target.value) })}
              />
            )}
            <CheckField
              label="OR pairs"
              checked={section.or_pairs}
              onChange={(e) => patchSection(index, { or_pairs: e.target.checked })}
            />
            <Button
              variant="tertiary"
              className={styles.flipBtn}
              disabled={sections.length <= 1}
              onClick={() => setSections((prev) => prev.filter((_, i) => i !== index))}
            >
              Remove section
            </Button>
          </div>
        ))}
        <div className={styles.actions}>
          <Button
            variant="secondary"
            className={styles.flipBtn}
            onClick={() =>
              setSections((prev) => [
                ...prev,
                {
                  name: String.fromCharCode(65 + prev.length),
                  attempt: 1,
                  question_count: 2,
                  partsText: "5",
                  or_pairs: false,
                },
              ])
            }
          >
            Add section
          </Button>
          <span className={`tabular-nums ${styles.totals}`}>
            Printed marks {printed} · attempted marks {attempted} of {totalMarks}
          </span>
        </div>
      </div>

      {error && <ErrorNote message={error} />}

      {savedNotice && (
        <div className={styles.savedBanner} role="status" aria-live="polite">
          <span className={styles.savedIcon} aria-hidden="true">
            ✓
          </span>
          <span>Paper setup saved successfully!</span>
        </div>
      )}

      <div className={styles.actions}>
        <Button onClick={handleSave} disabled={busy}>
          {busy ? "Saving…" : "Save setup"}
        </Button>
      </div>
    </Card>
  );
}
