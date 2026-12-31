"use client";

import { useState } from "react";
import type { CoSettingOption } from "../lib/obeApi";
import {
  formatBloom,
  formatQuality,
} from "../lib/outcomeFormat";
import type {
  GeneratorResult,
  SaveItem,
} from "../lib/generatorTypes";
import styles from "./GeneratorWorkbench.module.css";

export type WorkbenchMode = "idle" | "generate" | "analyze";

export interface GeneratorWorkbenchProps {
  mode: WorkbenchMode;
  onSelectMode: (mode: "generate" | "analyze") => void;
  onClose: () => void;
  result: GeneratorResult | null;
  busy: boolean;
  busyLabel: string;
  saving: boolean;
  error: string | null;
  notice: string | null;
  onSave: (items: SaveItem[], mode: "improve" | "generate") => Promise<void>;
}

function Spinner() {
  return (
    <svg
      className={styles.spinner}
      viewBox="0 0 24 24"
      width="15"
      height="15"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      aria-hidden="true"
    >
      <path d="M21 12a9 9 0 1 1-6.2-8.6" />
    </svg>
  );
}

function AnalyzeReport({
  diagnostics,
}: {
  diagnostics: Extract<GeneratorResult, { kind: "analyze" }>["diagnostics"];
}) {
  const outcomes = diagnostics.outcomes ?? [];

  return (
    <div className={styles.report}>
      <section
        className={`${styles.overallCard} aurora-top`}
        aria-label="Overall analysis"
      >
        <h3 className={styles.overallTitle}>Overall analysis</h3>
        <dl className={styles.overallStats}>
          <div className={styles.overallRow}>
            <dt>COs analyzed</dt>
            <dd>{outcomes.length}</dd>
          </div>
        </dl>
      </section>

      <ul className={styles.analysisList}>
        {outcomes.map((outcome) => {
          const flags = outcome.flags ?? [];
          return (
            <li key={outcome.co_code} className={styles.analysisCard}>
              <p className={styles.analysisStatement}>{outcome.statement}</p>
              {flags.length > 0 && (
                <ul className={styles.flagList}>
                  {flags.map((flag, index) => (
                    <li
                      key={`${flag.code}-${index}`}
                      className={`${styles.flag} ${
                        flag.severity === "WARNING"
                          ? styles.flagWarning
                          : styles.flagInfo
                      }`}
                    >
                      <span className={styles.flagDot} aria-hidden="true" />
                      <span>{flag.message}</span>
                    </li>
                  ))}
                </ul>
              )}
            </li>
          );
        })}
      </ul>
    </div>
  );
}

function OptionsPanel({
  options,
  busy,
  saving,
  onSave,
}: {
  options: CoSettingOption[];
  busy: boolean;
  saving: boolean;
  onSave: (items: SaveItem[], mode: "improve" | "generate") => Promise<void>;
}) {
  const [savingId, setSavingId] = useState<string | null>(null);

  if (options.length === 0) {
    return <p className={styles.idleHint}>No results.</p>;
  }

  const saveOption = async (option: CoSettingOption) => {
    if (busy || saving) return;
    setSavingId(option.option_id);
    try {
      await onSave(
        option.outcomes.map((outcome) => ({
          co_code: outcome.co_code,
          statement: outcome.statement,
          bloom_target_level: outcome.bloom_target_level,
          quality_score: outcome.quality_score,
        })),
        "generate"
      );
    } finally {
      setSavingId(null);
    }
  };

  return (
    <div className={styles.optionsList}>
      {options.map((option) => {
        const warning = option.bloom_progression?.warning;
        const isSaving = savingId === option.option_id;
        return (
          <article key={option.option_id} className={`${styles.optionCard} aurora-top`}>
            <header className={styles.optionCardHeader}>
              <h3 className={styles.optionCardTitle}>{option.label}</h3>
            </header>
            {warning && (
              <div className={styles.progressionWarn}>
                <span className={styles.progressionIcon} aria-hidden="true">!</span>
                <span>{warning}</span>
              </div>
            )}
            <ul className={styles.optionOutcomes}>
              {option.outcomes.map((outcome) => (
                <li key={outcome.co_code} className={styles.optionOutcome}>
                  <div className={styles.optionOutcomeTop}>
                    <span className={styles.bloomChip}>
                      {formatBloom(outcome.bloom_target_level)}
                    </span>
                    {typeof outcome.quality_score === "number" && (
                      <span className={styles.qualityText}>
                        {formatQuality(outcome.quality_score)}
                      </span>
                    )}
                  </div>
                  <p className={styles.reviewStatement}>{outcome.statement}</p>
                </li>
              ))}
            </ul>
            <div className={styles.optionCardFooter}>
              <button
                type="button"
                className={styles.primaryButton}
                disabled={busy || saving}
                onClick={() => void saveOption(option)}
              >
                {isSaving ? "Saving…" : "Save to saved COs"}
              </button>
            </div>
          </article>
        );
      })}
    </div>
  );
}

export default function GeneratorWorkbench({
  mode,
  onSelectMode,
  onClose,
  result,
  busy,
  busyLabel,
  saving,
  error,
  notice,
  onSave,
}: GeneratorWorkbenchProps) {
  if (mode === "idle") {
    return (
      <section className={styles.workbench} aria-label="Outcomes workbench">
        <div className={styles.modeChooser}>
          <button
            type="button"
            className={styles.modePrimaryButton}
            onClick={() => onSelectMode("generate")}
          >
            Generate
          </button>
          <button
            type="button"
            className={styles.modeSecondaryButton}
            onClick={() => onSelectMode("analyze")}
          >
            Analyze
          </button>
        </div>
      </section>
    );
  }

  return (
    <section className={styles.workbench} aria-label="Outcomes workbench">
      <div className={styles.closeRow}>
        <button
          type="button"
          className={styles.closeButton}
          aria-label="Close"
          onClick={onClose}
        >
          ×
        </button>
      </div>

      {busy && !result ? (
        <div className={styles.waitScreen} role="status" aria-live="polite">
          <div className={styles.waitSpinner}>
            <Spinner />
          </div>
          <span className={styles.waitLabel}>{busyLabel}</span>
        </div>
      ) : (
        <div className={styles.body}>
          {notice && (
            <div role="status" className={styles.alertSuccess}>
              {notice}
            </div>
          )}

          {result?.kind === "analyze" ? (
            <AnalyzeReport diagnostics={result.diagnostics} />
          ) : result?.kind === "options" ? (
            <OptionsPanel
              options={result.options}
              busy={busy}
              saving={saving}
              onSave={onSave}
            />
          ) : null}
        </div>
      )}
    </section>
  );
}
