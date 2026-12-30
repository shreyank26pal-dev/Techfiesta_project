"use client";

import { useState } from "react";
import Badge from "../../components/Badge";
import Button from "../../components/Button";
import type { ValidationFlag, ValidationFlagType } from "../types";
import { FLAG_TYPE_LABELS } from "../validation";
import styles from "./ValidationPanel.module.css";

export interface ValidationPanelProps {
  flags: ValidationFlag[];
  onJumpToCell: (coId: string, poId: string) => void;
}

const FLAG_ORDER: ValidationFlagType[] = [
  "UNEXPLAINED_MAJOR_DISAGREEMENT",
  "CO_NO_MAPPING",
  "CO_ALL_NA",
  "PO_NO_CO",
  "MISSING_OR_DUPLICATE_ID",
];

export default function ValidationPanel({
  flags,
  onJumpToCell,
}: ValidationPanelProps) {
  const [collapsed, setCollapsed] = useState(false);

  const grouped = FLAG_ORDER.map((type) => ({
    type,
    label: FLAG_TYPE_LABELS[type],
    items: flags.filter((f) => f.type === type),
  })).filter((g) => g.items.length > 0);

  return (
    <section aria-label="Validation checks" className={styles.panel}>
      <div className={styles.header}>
        <div className={styles.titleRow}>
          <h2 className="type-title-md">Validation checks</h2>
          <Badge variant="numeric">{flags.length}</Badge>
          {flags.length === 0 && (
            <span className={styles.clearText}>
              Ready to submit — no blocking flags
            </span>
          )}
        </div>
        <Button
          variant="tertiary"
          onClick={() => setCollapsed((prev) => !prev)}
        >
          {collapsed ? "Expand checks" : "Collapse checks"}
        </Button>
      </div>

      {!collapsed && grouped.length > 0 && (
        <div className={styles.groups}>
          {grouped.map((group) => (
            <div key={group.type} className={styles.group}>
              <div className={styles.groupHeader}>
                <span className="type-label-sm">{group.label}</span>
                <Badge variant="numeric">{group.items.length}</Badge>
              </div>
              <ul className={styles.list}>
                {group.items.map((flag) => (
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
                      <span className={styles.flagDot} aria-hidden="true" />
                      <span>{flag.message}</span>
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
