"use client";

import { useState } from "react";
import Button from "../../components/Button";
import Card from "../../components/Card";
import type { SetupInput, SetupSectionInput } from "../api";
import type { CourseVersion, Paper } from "../types";
import { BLOOMS_NAMES } from "../types";
import { CheckField, ErrorNote, TextField } from "./fields";
import styles from "./SetupForm.module.css";

interface SetupFormProps {
  course: CourseVersion;
  paper: Paper;
  busy: boolean;
  onSave: (input: SetupInput) => Promise<void>;
}

interface CoRowState {
  ticked: boolean;
  min_marks: number;
}

export default function SetupForm({ course, paper, busy, onSave }: SetupFormProps) {
  const [totalMarks, setTotalMarks] = useState(paper.total_marks);
  const [coRows, setCoRows] = useState<Record<string, CoRowState>>(() => {
    const rows: Record<string, CoRowState> = {};
    for (const co of course.outcomes) {
      const tested = paper.cos_tested.find((t) => t.co_id === co.co_id);
      rows[co.co_id] = { ticked: Boolean(tested), min_marks: tested?.min_marks ?? 2 };
    }
    return rows;
  });
  const [sections, setSections] = useState<SetupSectionInput[]>(() =>
    paper.sections.map((s) => ({
      name: s.name,
      attempt: s.attempt,
      question_count: s.children.length,
      marks_per_question: paper.questions[s.children[0]]?.marks ?? 2,
    })),
  );
  const [error, setError] = useState<string | null>(null);

  const attempted = sections.reduce((sum, s) => sum + s.attempt * s.marks_per_question, 0);
  const printed = sections.reduce((sum, s) => sum + s.question_count * s.marks_per_question, 0);

  const patchSection = (index: number, patch: Partial<SetupSectionInput>) => {
    setSections((prev) => prev.map((s, i) => (i === index ? { ...s, ...patch } : s)));
  };

  const handleSave = async () => {
    setError(null);
    const input: SetupInput = {
      total_marks: totalMarks,
      cos_tested: Object.entries(coRows)
        .filter(([, row]) => row.ticked)
        .map(([co_id, row]) => ({ co_id, min_marks: row.min_marks })),
      sections,
    };
    try {
      await onSave(input);
    } catch (err) {
      setError(err instanceof Error ? err.message : "The setup could not be saved.");
    }
  };

  return (
    <Card as="section" className={styles.form}>
      <div className={styles.block}>
        <h2 className={`type-title-lg ${styles.blockTitle}`}>
          {course.course_title} — COs this paper tests
        </h2>
        {course.outcomes.map((co) => {
          const row = coRows[co.co_id];
          return (
            <div key={co.co_id} className={styles.coRow}>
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
              label="Marks each"
              type="number"
              min={1}
              narrow
              value={section.marks_per_question}
              onChange={(e) => patchSection(index, { marks_per_question: Number(e.target.value) })}
            />
            <TextField
              label="Attempt"
              type="number"
              min={1}
              narrow
              value={section.attempt}
              onChange={(e) => patchSection(index, { attempt: Number(e.target.value) })}
            />
            <Button
              variant="tertiary"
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
            onClick={() =>
              setSections((prev) => [
                ...prev,
                {
                  name: String.fromCharCode(65 + prev.length),
                  attempt: 1,
                  question_count: 2,
                  marks_per_question: 5,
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

      <div className={styles.actions}>
        <Button onClick={handleSave} disabled={busy}>
          {busy ? "Saving…" : "Save setup"}
        </Button>
      </div>
    </Card>
  );
}
