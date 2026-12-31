"use client";

import { useState } from "react";
import Badge from "../../components/Badge";
import Button from "../../components/Button";
import type { ValidationFlag } from "../types";
import { FLAG_TYPE_LABELS } from "../validation";
import styles from "./ValidationPanel.module.css";

export interface ValidationPanelProps {
  flags: ValidationFlag[];
  onJumpToCell: (coId: string, poId: string) => void;
}

export default function ValidationPanel({
  flags,
  onJumpToCell,
}: ValidationPanelProps) {
  const [expanded, setExpanded] = useState(false);

  return (
    <section aria-label="System checks" className={styles.panel}>
      <div className={styles.header}>
        <div className={styles.titleRow}>
          <h2 className="type-title-md">System checks</h2>
          <Badge variant="numeric">{flags.length}</Badge>
          <span className={flags.length === 0 ? styles.clearText : styles.reviewText}>
            {flags.length === 0
              ? "All automated checks passed"
              : `${flags.length} flagged for your review`}
          </span>
        </div>
        {flags.length > 0 && (
          <Button
            variant="tertiary"
            onClick={() => setExpanded((prev) => !prev)}
          >
            {expanded ? "Hide details" : "Show details"}
          </Button>
        )}
      </div>

      {expanded && flags.length > 0 && (
        <ul className={styles.list}>
          {flags.map((flag) => (
            <li key={flag.id}>
              <button
                type="button"
                onClick={() => {
                  if (flag.co_id && flag.po_id) {
                    onJumpToCell(flag.co_id, flag.po_id);
                  }
                }}
                disabled={!flag.co_id || !flag.po_id}
                className={styles.flagButton}
              >
                {FLAG_TYPE_LABELS[flag.type]} — {flag.message}
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
