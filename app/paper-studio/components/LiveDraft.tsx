"use client";

import { useState } from "react";
import Button from "../../components/Button";
import type { QuestionPatch } from "../api";
import type { CourseVersion, Paper, SectionChild } from "../types";
import { BLOOMS_NAMES } from "../types";

type DraftRow = { kind: "slot"; qid: string; label: string } | { kind: "or" };

/** Flatten a section's children into display rows, with OR dividers. */
function draftRows(children: SectionChild[]): DraftRow[] {
  const rows: DraftRow[] = [];
  const add = (child: SectionChild) => {
    if (typeof child === "string") {
      rows.push({ kind: "slot", qid: child, label: child });
    } else if (child.attempt) {
      child.children.forEach((sub, i) => {
        if (i) rows.push({ kind: "or" });
        add(sub);
      });
    } else {
      child.children.forEach((qid, i) => {
        if (typeof qid === "string") {
          rows.push({
            kind: "slot",
            qid,
            label: `${child.label} (${String.fromCharCode(97 + i)})`,
          });
        }
      });
    }
  };
  children.forEach(add);
  return rows;
}
import { SelectField, TextAreaField, TextField } from "./fields";
import styles from "./LiveDraft.module.css";

interface LiveDraftProps {
  course: CourseVersion;
  paper: Paper;
  onUpdate: (qid: string, patch: QuestionPatch | null) => Promise<void>;
  /** Open this question in the assistant panel. */
  onRefine?: (qid: string) => void;
}

interface EditState {
  qid: string;
  text: string;
  marks: number;
  co_id: string;
  blooms_level: number;
  image_data_url: string | null;
}

export default function LiveDraft({ course, paper, onUpdate, onRefine }: LiveDraftProps) {
  const [edit, setEdit] = useState<EditState | null>(null);

  const startEdit = (qid: string) => {
    const q = paper.questions[qid];
    setEdit({
      qid,
      text: q.text ?? "",
      marks: q.marks,
      co_id: q.co_id ?? course.outcomes[0].co_id,
      blooms_level: q.blooms_level ?? 1,
      image_data_url: q.image_data_url ?? null,
    });
  };

  const saveEdit = async () => {
    if (!edit) return;
    await onUpdate(edit.qid, {
      text: edit.text,
      marks: edit.marks,
      co_id: edit.co_id,
      blooms_level: edit.blooms_level,
      image_data_url: edit.image_data_url,
    });
    setEdit(null);
  };

  return (
    <section className={styles.wrap} aria-label="Paper draft">
      <h2 className="type-title-lg">Draft</h2>
      {paper.sections.map((section) => (
        <div key={section.name} className={styles.section}>
          <div className={styles.sectionHead}>
            <h3 className="type-title-md">Section {section.name}</h3>
            <span className={styles.sectionNote}>
              {section.children.some((c) => typeof c !== "string" && c.attempt)
                ? "answer one from each pair"
                : `attempt ${section.attempt} of ${section.children.length}`}
            </span>
          </div>
          <ul className={styles.slots}>
            {draftRows(section.children).map((row, rowIndex) => {
              if (row.kind === "or") {
                return (
                  <li key={`or-${rowIndex}`} className={styles.orDivider} aria-hidden>
                    OR
                  </li>
                );
              }
              const { qid, label } = row;
              const q = paper.questions[qid];
              const empty = q.text === null;
              if (edit?.qid === qid) {
                return (
                  <li key={qid} className={styles.slot}>
                    <div className={styles.slotTop}>
                      <span className={styles.slotId}>{label}</span>
                      <TextAreaField
                        label="Question text"
                        className={styles.slotText}
                        rows={2}
                        value={edit.text}
                        onChange={(e) => setEdit({ ...edit, text: e.target.value })}
                      />
                    </div>
                    <div className={styles.editFields}>
                      <TextField
                        label="Marks"
                        type="number"
                        min={1}
                        narrow
                        value={edit.marks}
                        onChange={(e) => setEdit({ ...edit, marks: Number(e.target.value) })}
                      />
                      <SelectField
                        label="CO"
                        value={edit.co_id}
                        onChange={(e) => setEdit({ ...edit, co_id: e.target.value })}
                      >
                        {course.outcomes.map((co) => (
                          <option key={co.co_id} value={co.co_id}>
                            {co.co_id}
                          </option>
                        ))}
                      </SelectField>
                      <SelectField
                        label="Bloom's level"
                        value={edit.blooms_level}
                        onChange={(e) =>
                          setEdit({ ...edit, blooms_level: Number(e.target.value) })
                        }
                      >
                        {Object.entries(BLOOMS_NAMES).map(([level, name]) => (
                          <option key={level} value={level}>
                            L{level} {name}
                          </option>
                        ))}
                      </SelectField>
                      <Button className={styles.smallAction} onClick={saveEdit}>
                        Save
                      </Button>
                      <label className={styles.attachLabel}>
                        <span>{edit.image_data_url ? "Replace diagram" : "Attach diagram"}</span>
                        <input
                          type="file"
                          accept="image/png,image/jpeg,image/webp"
                          className={styles.hiddenFile}
                          onChange={(e) => {
                            const f = e.target.files?.[0];
                            if (!f) return;
                            const r = new FileReader();
                            r.onload = () => {
                              if (typeof r.result === "string") {
                                setEdit((prev) =>
                                  prev ? { ...prev, image_data_url: r.result as string } : prev,
                                );
                              }
                            };
                            r.readAsDataURL(f);
                          }}
                        />
                      </label>
                      {edit.image_data_url && (
                        <Button
                          variant="tertiary"
                          className={styles.smallAction}
                          onClick={() => setEdit({ ...edit, image_data_url: null })}
                        >
                          Remove diagram
                        </Button>
                      )}
                      <Button
                        variant="tertiary"
                        className={styles.smallAction}
                        onClick={() => setEdit(null)}
                      >
                        Cancel
                      </Button>
                    </div>
                  </li>
                );
              }
              return (
                <li key={qid} className={empty ? `${styles.slot} ${styles.slotEmpty}` : styles.slot}>
                  <div className={styles.slotTop}>
                    <span className={styles.slotId}>{label}</span>
                    <div className={styles.slotText}>
                      {empty ? (
                        <p className={styles.emptyText}>Empty slot — {q.marks} marks</p>
                      ) : (
                        <>
                          <p className="type-body-md">{q.text}</p>
                          {q.image_data_url && (
                            <div className={styles.draftDiagramWrap}>
                              {/* eslint-disable-next-line @next/next/no-img-element */}
                              <img
                                src={q.image_data_url}
                                alt={`Diagram for ${label}`}
                                className={styles.draftDiagramImg}
                              />
                              {q.solver_summary && (
                                <span className={styles.draftSolverNote}>
                                  ✓ {q.solver_summary}
                                </span>
                              )}
                            </div>
                          )}
                          <p className={styles.slotMeta}>
                            {q.co_id} · L{q.blooms_level}{" "}
                            {q.blooms_level ? BLOOMS_NAMES[q.blooms_level] : ""} · {q.marks} marks
                            {q.source ? ` · ${q.source}` : ""}
                          </p>
                        </>
                      )}
                    </div>
                    {!empty && (
                      <span className={styles.actions}>
                        <Button
                          variant="secondary"
                          className={styles.smallAction}
                          onClick={() => startEdit(qid)}
                        >
                          Edit
                        </Button>
                        {onRefine && (
                          <Button
                            variant="secondary"
                            className={styles.smallAction}
                            onClick={() => onRefine(qid)}
                          >
                            Refine
                          </Button>
                        )}
                        <Button
                          variant="tertiary"
                          className={styles.smallAction}
                          onClick={() => onUpdate(qid, null)}
                        >
                          Remove
                        </Button>
                      </span>
                    )}
                  </div>
                </li>
              );
            })}
          </ul>
        </div>
      ))}
    </section>
  );
}
