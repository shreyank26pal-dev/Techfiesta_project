"use client";

import { useState } from "react";
import Button from "./Button";
import Card from "./Card";
import type { CourseOutcome } from "../data/outcomes";
import styles from "./BagView.module.css";

export interface BagViewProps {
  outcomes: CourseOutcome[];
  onUpdateOutcome: (id: string, statement: string) => void;
  onExport?: () => void;
}

/** Inline SVG pencil icon for the card's "Edit" button. */
function PencilIcon() {
  return (
    <svg
      width="14"
      height="14"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M17 3a2.85 2.83 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5Z" />
      <path d="m15 5 4 4" />
    </svg>
  );
}

export default function BagView({
  outcomes,
  onUpdateOutcome,
  onExport,
}: BagViewProps) {
  const [editingId, setEditingId] = useState<string | null>(null);
  const [draft, setDraft] = useState("");

  const startEdit = (outcome: CourseOutcome) => {
    setEditingId(outcome.id);
    setDraft(outcome.statement);
  };

  const cancelEdit = () => {
    setEditingId(null);
  };

  const saveEdit = (outcome: CourseOutcome) => {
    const statement = draft.trim();
    if (statement && statement !== outcome.statement) {
      onUpdateOutcome(outcome.id, statement);
    }
    setEditingId(null);
  };

  return (
    <section aria-label="Generated course outcomes" className={styles.bag}>
      <header className={styles.header}>
        <h1 className={`type-headline-md ${styles.title}`}>Course outcomes</h1>
        <Button
          variant="secondary"
          className={styles.exportButton}
          onClick={onExport}
        >
          Export
        </Button>
      </header>
      <ul className={styles.list}>
        {outcomes.map((o) => (
          <li key={o.id}>
            <Card as="article" className={styles.card}>
              {editingId === o.id ? (
                <div className={styles.editForm}>
                  <textarea
                    className={`type-body-md ${styles.editTextarea}`}
                    aria-label="Edit statement"
                    value={draft}
                    onChange={(event) => setDraft(event.target.value)}
                  />
                  <div className={styles.editActions}>
                    <Button
                      className={styles.smallButton}
                      aria-label="Save statement"
                      onClick={() => saveEdit(o)}
                    >
                      Save
                    </Button>
                    <Button
                      variant="tertiary"
                      className={styles.smallButton}
                      aria-label="Cancel editing"
                      onClick={cancelEdit}
                    >
                      Cancel
                    </Button>
                  </div>
                </div>
              ) : (
                <>
                  {(o.co_code || o.bloom_target_level) && (
                    <div className="type-label-sm" style={{ opacity: 0.72, marginBottom: 4 }}>
                      {[
                        o.co_code,
                        o.bloom_target_level,
                        typeof o.quality_score === "number"
                          ? `${Math.round(o.quality_score * 100)}% quality`
                          : null,
                      ]
                        .filter(Boolean)
                        .join(" · ")}
                    </div>
                  )}
                  <p className={`type-body-md ${styles.cardBody}`}>
                    {o.statement}
                  </p>
                  <div className={styles.cardActions}>
                    <Button
                      variant="tertiary"
                      className={`${styles.smallButton} ${styles.editButton}`}
                      aria-label="Edit statement"
                      onClick={() => startEdit(o)}
                    >
                      <PencilIcon />
                      Edit
                    </Button>
                  </div>
                </>
              )}
            </Card>
          </li>
        ))}
      </ul>
    </section>
  );
}