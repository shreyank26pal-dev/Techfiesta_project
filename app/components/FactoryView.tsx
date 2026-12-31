"use client";

import { useState } from "react";
import Button from "./Button";
import type { CourseOutcome } from "../data/outcomes";
import type {
  CoSettingOption,
  ModelRoutingTelemetry,
} from "../lib/obeApi";
import styles from "./FactoryView.module.css";

export interface FactoryViewProps {
  outcomes: CourseOutcome[];
  draftOptions: CoSettingOption[];
  modelRouting?: ModelRoutingTelemetry;
  busy?: boolean;
  onRefine: (nlPrompt: string) => Promise<void>;
  onReplaceOutcome: (id: string, statement: string, bloom?: string) => Promise<void>;
  onAddOutcome: (statement: string, bloom?: string) => Promise<void>;
}

export default function FactoryView({
  outcomes,
  draftOptions,
  modelRouting,
  busy = false,
  onRefine,
  onReplaceOutcome,
  onAddOutcome,
}: FactoryViewProps) {
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [selectedChoiceIdx, setSelectedChoiceIdx] = useState<number>(0);
  const [promptText, setPromptText] = useState("");
  const [refreshCount, setRefreshCount] = useState(0);
  const [promptOpen, setPromptOpen] = useState(true);

  const toggleSelect = (id: string) => {
    setSelectedId((prev) => (prev === id ? null : id));
  };

  const handleRefresh = async () => {
    setRefreshCount((count) => count + 1);
    setPromptOpen(true);
    await onRefine(promptText.trim() || "Improve Bloom progression and clarity");
  };

  const activeOption = draftOptions[0] ?? null;
  const targetIndex = selectedId
    ? Math.max(
        0,
        outcomes.findIndex((o) => o.id === selectedId)
      )
    : -1;

  // Build visible choice cards: either options across draft sets for the selected CO,
  // or the top CO candidates from the active draft option.
  const choices: Array<{ label: string; statement: string; hint: string; bloom?: string }> =
    draftOptions.length > 1 && targetIndex >= 0
      ? draftOptions
          .map((opt) => {
            const match = opt.outcomes[targetIndex] ?? opt.outcomes[0];
            if (!match) return null;
            return {
              label: `${opt.label} (${match.co_code})`,
              statement: match.statement,
              hint: match.phrasing_rationale || `${match.bloom_target_level}`,
              bloom: match.bloom_target_level,
            };
          })
          .filter((x): x is NonNullable<typeof x> => x !== null)
      : activeOption && activeOption.outcomes.length > 0
        ? activeOption.outcomes.slice(0, 4).map((o) => ({
            label: `${o.co_code} · ${o.bloom_target_level}`,
            statement: o.statement,
            hint: o.phrasing_rationale || activeOption.label,
            bloom: o.bloom_target_level,
          }))
        : outcomes.slice(0, 3).map((o, idx) => ({
            label: o.co_code ?? `CO${idx + 1}`,
            statement: o.statement,
            hint: "Enter a prompt below (e.g. 'make this CO concise') and click Refresh.",
            bloom: o.bloom_target_level,
          }));

  const safeChoiceIdx = Math.min(selectedChoiceIdx, Math.max(0, choices.length - 1));
  const chosen = choices[safeChoiceIdx];

  const handleApplyAction = async () => {
    if (!chosen) return;
    if (selectedId) {
      await onReplaceOutcome(selectedId, chosen.statement, chosen.bloom);
    } else {
      await onAddOutcome(chosen.statement, chosen.bloom);
    }
  };

  return (
    <section aria-label="Factory" className={styles.factory}>
      <div aria-label="Iterative improvement" className={styles.workspace}>
        {modelRouting?.model_used && (
          <div className="type-label-sm" style={{ opacity: 0.72, marginBottom: 6 }}>
            Model: {modelRouting.model_used} ({modelRouting.modality ?? "text"}) — {modelRouting.routing_reason}
          </div>
        )}
        <ul key={refreshCount} className={styles.choiceList}>
          {choices.map((choice, index) => {
            const isPicked = index === safeChoiceIdx;
            return (
              <li
                key={`${choice.label}-${index}`}
                className={styles.choiceCard}
                onClick={() => setSelectedChoiceIdx(index)}
                style={{
                  cursor: "pointer",
                  outline: isPicked ? "2px solid var(--color-tertiary)" : undefined,
                }}
              >
                <span className={styles.choiceBadge} aria-hidden="true">
                  {index + 1}
                </span>
                <span className={styles.choiceBody}>
                  <span className={`type-label-lg ${styles.choiceLabel}`}>
                    {choice.label}
                  </span>
                  <span className="type-body-md" style={{ marginTop: 2 }}>
                    {choice.statement}
                  </span>
                  <span className={`type-body-md ${styles.choiceHint}`}>
                    {choice.hint}
                  </span>
                </span>
              </li>
            );
          })}
        </ul>
        {promptOpen && (
          <div className={styles.promptCard}>
            <textarea
              className={styles.promptInput}
              placeholder="Optional prompt… (e.g. make this CO concise)"
              aria-label="Optional prompt"
              rows={2}
              value={promptText}
              onChange={(e) => setPromptText(e.target.value)}
            />
          </div>
        )}
        <button
          type="button"
          className={styles.refreshButton}
          aria-label="Refresh choices"
          onClick={handleRefresh}
          disabled={busy}
        >
          <svg
            key={refreshCount}
            className={
              refreshCount > 0 || busy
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
          <span className="type-label-lg">
            {busy ? "Refining…" : "Refresh"}
          </span>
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
                    {o.co_code ? `${o.co_code}: ` : ""}
                    {o.statement}
                  </span>
                </button>
              </li>
            );
          })}
        </ul>
        <footer className={styles.footer}>
          <Button
            variant="primary"
            className={styles.actionButton}
            disabled={busy || !chosen}
            onClick={handleApplyAction}
          >
            {selectedId ? "Replace" : "Add new"}
          </Button>
        </footer>
      </aside>
    </section>
  );
}
