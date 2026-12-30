"use client";

import Button from "../../components/Button";
import type { CellValue, MappingCell } from "../types";
import styles from "./SuggestionsPanel.module.css";

export interface SuggestionsPanelProps {
  cell: MappingCell | null;
  readOnly: boolean;
  onAcceptAi: (coId: string, poId: string) => void;
}

function formatVal(v: CellValue): string {
  if (v === null) return "—";
  if (v === "NA") return "N/A";
  return v;
}

export default function SuggestionsPanel({
  cell,
  readOnly,
  onAcceptAi,
}: SuggestionsPanelProps) {
  if (!cell) {
    return (
      <section aria-label="PO suggestions" className={styles.panel}>
        <h2 className="type-title-md">PO suggestion</h2>
        <p className="type-body-md">
          Select a cell in the matrix to view its suggested correlation.
        </p>
      </section>
    );
  }

  const matches = cell.value === cell.ai_value;

  return (
    <section
      aria-label="PO suggestions"
      className={`${styles.panel} aurora-top`}
    >
      <div className={styles.header}>
        <h2 className="type-title-md">PO suggestion</h2>
        {!readOnly && (
          matches ? (
            <span className={styles.matchedText}>Matches cell</span>
          ) : (
            <Button
              variant="secondary"
              onClick={() => onAcceptAi(cell.co_id, cell.po_id)}
            >
              Apply suggestion
            </Button>
          )
        )}
      </div>

      <div className={styles.choiceCard}>
        <span className={styles.choiceBadge} aria-hidden="true">
          {formatVal(cell.ai_value)}
        </span>
        <div className={styles.choiceBody}>
          <span className="type-label-lg">
            Suggested level: {formatVal(cell.ai_value)}
          </span>
          <p className={`type-body-md ${styles.rationale}`}>
            {cell.rationale}
          </p>
        </div>
      </div>
    </section>
  );
}
