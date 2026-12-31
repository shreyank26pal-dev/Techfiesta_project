"use client";

import { useEffect, useState } from "react";
import type {
  CellValue,
  CourseOutcomeItem,
  MappingCell,
  ProgramOutcomeItem,
} from "../types";
import styles from "./RationalePanel.module.css";

export interface RationalePanelProps {
  cell: MappingCell | null;
  co: CourseOutcomeItem | null;
  po: ProgramOutcomeItem | null;
  readOnly: boolean;
  onSaveNotes: (coId: string, poId: string, notes: string) => void;
}

function formatCurrentLevel(v: CellValue): string {
  if (v === "3") return "3 (Full)";
  if (v === "2") return "2 (Partial)";
  if (v === "1") return "1 (Weak)";
  if (v === "NA") return "N/A (Excluded)";
  return "Unmapped";
}

export default function RationalePanel({
  cell,
  co,
  po,
  readOnly,
  onSaveNotes,
}: RationalePanelProps) {
  const [notes, setNotes] = useState(cell?.notes ?? "");

  useEffect(() => {
    setNotes(cell?.notes ?? "");
  }, [cell?.co_id, cell?.po_id, cell?.notes]);

  if (!cell || !co || !po) {
    return (
      <section aria-label="Selected CO and PO" className={styles.panel}>
        <h2 className="type-title-md">Selected CO × PO</h2>
        <p className="type-body-md">
          Select any cell in the matrix above to inspect the course outcome and
          program outcome.
        </p>
      </section>
    );
  }

  return (
    <section
      aria-label="Selected CO and PO"
      className={`${styles.panel} aurora-bottom`}
    >
      <div className={styles.header}>
        <h2 className="type-title-md">
          {co.co_id} × {po.po_id}
        </h2>
        <span className={styles.levelLabel}>
          {formatCurrentLevel(cell.value)}
        </span>
      </div>

      <div className={styles.outcomeGrid}>
        <div className={styles.outcomeCard}>
          <span className={styles.blockTitle}>
            {co.co_id} ({co.bloom_level})
          </span>
          <p className="type-body-md">{co.co_text}</p>
        </div>

        <div className={styles.outcomeCard}>
          <span className={styles.blockTitle}>
            {po.po_id} — {po.short_name}
          </span>
          <p className="type-body-md">{po.definition}</p>
        </div>
      </div>

      <label className={styles.fieldLabel}>
        <span className="type-label-sm">Faculty notes (optional)</span>
        <textarea
          rows={1}
          readOnly={readOnly}
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
          onBlur={() => {
            if (!readOnly && notes !== (cell.notes ?? "")) {
              onSaveNotes(cell.co_id, cell.po_id, notes);
            }
          }}
          placeholder={
            readOnly
              ? "No faculty notes recorded."
              : "Add optional syllabus evidence or note..."
          }
          className={styles.textarea}
        />
      </label>
    </section>
  );
}
