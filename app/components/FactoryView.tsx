"use client";

import { useState } from "react";
import Button from "./Button";
import type { CourseOutcome } from "../data/outcomes";
import styles from "./FactoryView.module.css";

export interface FactoryViewProps {
  outcomes: CourseOutcome[];
}

const CHOICE_SETS: string[][] = [
  ["Sample choice one", "Sample choice two", "Sample choice three"],
  ["Alternative choice one", "Alternative choice two", "Alternative choice three"],
  ["Draft choice one", "Draft choice two", "Draft choice three"],
];

const CHOICE_HINT = "Placeholder refinement idea — to be refined.";

export default function FactoryView({ outcomes }: FactoryViewProps) {
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [refreshCount, setRefreshCount] = useState(0);
  const [promptOpen, setPromptOpen] = useState(false);

  const toggleSelect = (id: string) => {
    setSelectedId((prev) => (prev === id ? null : id));
  };

  const handleRefresh = () => {
    setRefreshCount((count) => count + 1);
    setPromptOpen(true);
  };

  const choices = CHOICE_SETS[refreshCount % CHOICE_SETS.length];

  return (
    <section aria-label="Factory" className={styles.factory}>
      <div aria-label="Iterative improvement" className={styles.workspace}>
        <ul key={refreshCount} className={styles.choiceList}>
          {choices.map((label, index) => (
            <li key={label} className={styles.choiceCard}>
              <span className={styles.choiceBadge} aria-hidden="true">
                {index + 1}
              </span>
              <span className={styles.choiceBody}>
                <span className={`type-label-lg ${styles.choiceLabel}`}>
                  {label}
                </span>
                <span className={`type-body-md ${styles.choiceHint}`}>
                  {CHOICE_HINT}
                </span>
              </span>
            </li>
          ))}
        </ul>
        {promptOpen && (
          <div className={styles.promptCard}>
            <textarea
              className={styles.promptInput}
              placeholder="Optional prompt…"
              aria-label="Optional prompt"
              rows={2}
            />
          </div>
        )}
        <button
          type="button"
          className={styles.refreshButton}
          aria-label="Refresh choices"
          onClick={handleRefresh}
        >
          <svg
            key={refreshCount}
            className={
              refreshCount > 0
                ? `${styles.refreshIcon} ${styles.refreshIconSpin}`
                : styles.refreshIcon
            }
            width="14"
            height="14"
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
            aria-hidden="true"
          >
            <polyline points="23 4 23 10 17 10" />
            <polyline points="1 20 1 14 7 14" />
            <path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l5.14 4.36A9 9 0 0 0 20.49 15" />
          </svg>
          <span className="type-label-lg">Refresh</span>
        </button>
      </div>
      <aside aria-label="Outcome bag preview" className={styles.bagPanel}>
        <ul className={styles.list}>
          {outcomes.map((o) => {
            const selected = selectedId === o.id;
            return (
              <li key={o.id}>
                <button
                  type="button"
                  className={[
                    styles.item,
                    selected ? "aurora-top" : "",
                    selected ? styles.itemSelected : "",
                  ]
                    .filter(Boolean)
                    .join(" ")}
                  aria-pressed={selected}
                  onClick={() => toggleSelect(o.id)}
                >
                  <span className={`type-body-md ${styles.itemStatement}`}>
                    {o.statement}
                  </span>
                </button>
              </li>
            );
          })}
        </ul>
        <footer className={styles.footer}>
          <Button variant="primary" className={styles.actionButton}>
            {selectedId ? "Replace" : "Add new"}
          </Button>
        </footer>
      </aside>
    </section>
  );
}