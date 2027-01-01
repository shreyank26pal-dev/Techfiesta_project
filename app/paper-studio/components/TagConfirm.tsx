"use client";

import { useState } from "react";
import Button from "../../components/Button";
import Card from "../../components/Card";
import * as api from "../api";
import type { ConfirmedTag } from "../api";
import type { CourseVersion, SuggestedQuestion } from "../types";
import { BLOOMS_NAMES } from "../types";
import {
  ErrorNote,
  FileField,
  SelectField,
  TextAreaField,
  TextField,
} from "./fields";
import styles from "./TagConfirm.module.css";

interface TagConfirmProps {
  course: CourseVersion;
  tickedCoIds: string[];
  busy: boolean;
  onConfirm: (tags: ConfirmedTag[]) => Promise<void>;
  onSkip: () => void;
}

interface RowState extends SuggestedQuestion {
  co_id: string;
  blooms_level: number;
  confirmed: boolean;
}

export default function TagConfirm({
  course,
  tickedCoIds,
  busy,
  onConfirm,
  onSkip,
}: TagConfirmProps) {
  const [file, setFile] = useState<File | null>(null);
  const [pasted, setPasted] = useState("");
  const [rows, setRows] = useState<RowState[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const patchRow = (id: string, patch: Partial<RowState>) => {
    setRows((prev) => prev.map((r) => (r.id === id ? { ...r, ...patch } : r)));
  };

  const handleUpload = async () => {
    setLoading(true);
    setError(null);
    try {
      const suggestions = await api.uploadPaper(file, pasted);
      setRows(
        suggestions.map((s) => ({
          ...s,
          co_id: s.suggested_cos[0],
          blooms_level: s.suggested_blooms,
          confirmed: false,
        })),
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "The file could not be read.");
    } finally {
      setLoading(false);
    }
  };

  const handleConfirmAll = async () => {
    setError(null);
    try {
      await onConfirm(
        rows.map(({ id, text, marks, co_id, blooms_level }) => ({
          id,
          text,
          marks,
          co_id,
          blooms_level,
        })),
      );
      // Saved: start the tab fresh, as it was when tabs were remounted.
      setRows([]);
      setPasted("");
      setFile(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "The tags could not be saved.");
    }
  };

  return (
    <Card as="section" className={styles.wrap}>
      <h2 className="type-title-lg">Upload a paper or draft</h2>
      <div className={styles.uploadRow}>
        <FileField label="Choose a Word file" accept=".docx,.txt,.md" onFile={setFile} />
        <TextAreaField
          label="Or paste the questions"
          className={styles.pasteField}
          rows={2}
          value={pasted}
          onChange={(e) => setPasted(e.target.value)}
          placeholder="Q1. Define a process… [2]"
        />
        <Button onClick={handleUpload} disabled={loading}>
          {loading ? "Reading…" : "Read and suggest tags"}
        </Button>
        <Button variant="tertiary" className={styles.flipBtn} onClick={onSkip}>
          Start with an empty draft
        </Button>
      </div>
      <p className={styles.hint}>
        No question is counted until its tags are confirmed. Until the backend is
        connected, reading returns the sample paper whatever you upload.
      </p>

      {rows.length > 0 && (
        <>
          <ul className={styles.rows}>
            {rows.map((row) => {
              const outsideCo = !tickedCoIds.includes(row.co_id);
              return (
                <li
                  key={row.id}
                  className={row.confirmed ? `${styles.row} ${styles.rowConfirmed}` : styles.row}
                >
                  <div className={styles.rowTop}>
                    <span className={styles.slot}>{row.id}</span>
                    <TextAreaField
                      label="Question text"
                      className={styles.rowText}
                      rows={2}
                      value={row.text}
                      onChange={(e) => patchRow(row.id, { text: e.target.value, confirmed: false })}
                    />
                  </div>
                  <div className={styles.rowFields}>
                    <TextField
                      label="Marks"
                      type="number"
                      min={1}
                      narrow
                      value={row.marks}
                      onChange={(e) =>
                        patchRow(row.id, { marks: Number(e.target.value), confirmed: false })
                      }
                    />
                    <SelectField
                      label="CO"
                      value={row.co_id}
                      onChange={(e) => patchRow(row.id, { co_id: e.target.value, confirmed: false })}
                    >
                      {course.outcomes.map((co) => (
                        <option key={co.co_id} value={co.co_id}>
                          {co.co_id}: {co.statement.slice(0, 40)}…
                        </option>
                      ))}
                    </SelectField>
                    <SelectField
                      label="Bloom's level"
                      value={row.blooms_level}
                      onChange={(e) =>
                        patchRow(row.id, { blooms_level: Number(e.target.value), confirmed: false })
                      }
                    >
                      {Object.entries(BLOOMS_NAMES).map(([level, name]) => (
                        <option key={level} value={level}>
                          L{level} {name}
                        </option>
                      ))}
                    </SelectField>
                    <span className={styles.suggested}>
                      Suggested: {row.suggested_cos.join(" or ")}, L{row.suggested_blooms}
                      {outsideCo && " — outside this paper's COs"}
                    </span>
                    {row.confirmed && <span className={styles.confirmedNote}>Confirmed</span>}
                  </div>
                </li>
              );
            })}
          </ul>
          {error && <ErrorNote message={error} />}
          <div className={styles.actions}>
            <Button onClick={handleConfirmAll} disabled={busy}>
              {busy ? "Saving…" : "Confirm all tags"}
            </Button>
          </div>
        </>
      )}
      {error && rows.length === 0 && <ErrorNote message={error} />}
    </Card>
  );
}
