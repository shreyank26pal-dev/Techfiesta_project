"use client";

import { useEffect, useRef, useState } from "react";
import Button from "../../components/Button";
import {
  computeDisagreementGap,
  type CellSource,
  type CellValue,
  type CourseOutcomeItem,
  type MappingCell,
  type ProgramOutcomeItem,
} from "../types";
import styles from "./RationalePanel.module.css";

export interface RationalePanelProps {
  cell: MappingCell | null;
  co: CourseOutcomeItem | null;
  po: ProgramOutcomeItem | null;
  readOnly: boolean;
  pendingDisagreementValue: CellValue | undefined;
  disagreementError: string | null;
  onSaveWithNotes: (
    coId: string,
    poId: string,
    value: CellValue,
    source: CellSource,
    notes: string
  ) => void;
  onAcceptAi: (coId: string, poId: string) => void;
  onCancelPending: () => void;
}

function formatVal(v: CellValue): string {
  if (v === null) return "—";
  if (v === "NA") return "N/A";
  return v;
}

export default function RationalePanel({
  cell,
  co,
  po,
  readOnly,
  pendingDisagreementValue,
  disagreementError,
  onSaveWithNotes,
  onAcceptAi,
  onCancelPending,
}: RationalePanelProps) {
  const [notes, setNotes] = useState(cell?.notes ?? "");
  const [selectedVal, setSelectedVal] = useState<CellValue>(
    pendingDisagreementValue !== undefined
      ? pendingDisagreementValue
      : (cell?.value ?? null)
  );
  const notesRef = useRef<HTMLTextAreaElement | null>(null);

  useEffect(() => {
    setNotes(cell?.notes ?? "");
    setSelectedVal(
      pendingDisagreementValue !== undefined
        ? pendingDisagreementValue
        : (cell?.value ?? null)
    );
  }, [cell?.co_id, cell?.po_id, cell?.value, cell?.notes, pendingDisagreementValue]);

  useEffect(() => {
    if (pendingDisagreementValue !== undefined && notesRef.current) {
      notesRef.current.focus();
    }
  }, [pendingDisagreementValue]);

  if (!cell || !co || !po) {
    return (
      <aside aria-label="Cell rationale" className={styles.panel}>
        <h2 className="type-title-md">Cell rationale</h2>
        <p className="type-body-md">
          Select any cell in the matrix to inspect its CO statement, PO/PSO
          definition, baseline rationale, and faculty notes.
        </p>
      </aside>
    );
  }

  const activeVal =
    pendingDisagreementValue !== undefined
      ? pendingDisagreementValue
      : selectedVal;
  const gap = computeDisagreementGap(activeVal, cell.ai_value);
  const needsNotes = gap.differs && notes.trim().length === 0;

  const handleSave = () => {
    if (readOnly) return;
    const nextSource: CellSource =
      activeVal !== null && activeVal !== cell.ai_value ? "edited" : "manual";
    onSaveWithNotes(cell.co_id, cell.po_id, activeVal, nextSource, notes);
  };

  return (
    <aside aria-label="Cell rationale" className={`${styles.panel} aurora-bottom`}>
      <div className={styles.header}>
        <h2 className="type-title-md">
          {co.co_id} × {po.po_id}
        </h2>
        <span className={styles.sourceLabel}>
          {cell.source === "ai"
            ? "Suggested"
            : cell.source === "edited"
              ? "Edited"
              : "Manual"}
        </span>
      </div>

      <div className={styles.block}>
        <span className={styles.blockTitle}>
          Course outcome ({co.bloom_level})
        </span>
        <p className="type-body-md">{co.co_text}</p>
      </div>

      <div className={styles.block}>
        <span className={styles.blockTitle}>
          {po.po_id} — {po.short_name}
        </span>
        <p className="type-body-md">{po.definition}</p>
      </div>

      <div className={styles.block}>
        <span className={styles.blockTitle}>
          Suggested value: {formatVal(cell.ai_value)}
        </span>
        <p className="type-body-md">{cell.rationale}</p>
      </div>

      {gap.differs && (
        <div
          className={
            gap.severity === "major" ? styles.gapMajor : styles.gapMinor
          }
          role="status"
        >
          <span className="type-label-sm">
            {gap.severity === "major"
              ? `Major disagreement (${gap.steps} steps from suggested)`
              : `Minor disagreement (${gap.steps} step from suggested)`}
          </span>
          <span className={styles.gapHint}>
            {formatVal(cell.ai_value)} → {formatVal(activeVal)}. Notes are
            required before saving.
          </span>
        </div>
      )}

      {!readOnly && (
        <div className={styles.controls}>
          <label className={styles.fieldLabel}>
            <span className="type-label-sm">Selected correlation</span>
            <select
              value={activeVal ?? ""}
              onChange={(e) => {
                const raw = e.target.value;
                setSelectedVal(raw === "" ? null : (raw as CellValue));
              }}
              className={styles.select}
            >
              <option value="">Unmapped (—)</option>
              <option value="3">3 — Fully supports</option>
              <option value="2">2 — Partial</option>
              <option value="1">1 — Very weak link</option>
              <option value="NA">N/A — Not comparable</option>
            </select>
          </label>
        </div>
      )}

      <div className={styles.block}>
        <label className={styles.fieldLabel}>
          <span className="type-label-sm">
            Faculty notes {gap.differs ? "(required)" : "(optional)"}
          </span>
          <textarea
            ref={notesRef}
            rows={3}
            readOnly={readOnly}
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder={
              readOnly
                ? "No faculty notes recorded."
                : "Explain syllabus evidence or reason for changing the suggested value..."
            }
            className={styles.textarea}
          />
        </label>
        {(disagreementError || (pendingDisagreementValue !== undefined && needsNotes)) && (
          <p className={styles.errorText} role="alert">
            {disagreementError ??
              "Add a justification note before saving a value that differs from the suggested value."}
          </p>
        )}
      </div>

      {!readOnly && (
        <div className={styles.actions}>
          <Button
            variant="primary"
            onClick={handleSave}
            disabled={needsNotes}
          >
            Save cell decision
          </Button>
          <Button
            variant="secondary"
            onClick={() => onAcceptAi(cell.co_id, cell.po_id)}
          >
            Accept suggested value
          </Button>
          {pendingDisagreementValue !== undefined && (
            <Button variant="tertiary" onClick={onCancelPending}>
              Cancel
            </Button>
          )}
        </div>
      )}
    </aside>
  );
}
