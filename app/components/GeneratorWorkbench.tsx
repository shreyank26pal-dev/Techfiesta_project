"use client";

import { useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import type {
  CoSettingOption,
  CoSystemOneOutcome,
  CoSystemOneRegion,
} from "../lib/obeApi";
import {
  formatBloom,
  formatQuality,
} from "../lib/outcomeFormat";
import { SYSTEM_ONE_CRITERIA } from "../lib/systemOneCriteria";
import type {
  GeneratorResult,
  SaveItem,
} from "../lib/generatorTypes";
import ScoreBreakdown, { toneFor } from "./ScoreBreakdown";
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
  selectedCoCodes?: Set<string>;
  onSave: (items: SaveItem[], mode: "improve" | "generate") => Promise<void>;
  onSaveAnalyzed?: (outcome: CoSystemOneOutcome) => Promise<void>;
  onAddToSelected?: (outcome: { co_code: string; statement: string }) => void;
  onIgnoreRegion?: (coCode: string, region: CoSystemOneRegion) => void;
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

interface TooltipState {
  coCode: string;
  region: CoSystemOneRegion;
  x: number;
  y: number;
  placement: "top" | "bottom";
}

function stripExamples(reason: string): string {
  return reason
    .replace(/\s*\(e\.g\.[^)]*\)/gi, "")
    .replace(/,?\s*e\.g\.[^.;—]*(?=[.;—]|$)/gi, "")
    .replace(/\s{2,}/g, " ")
    .replace(/\s+([.,;])/g, "$1")
    .trim();
}

function SortIcon() {
  return (
    <svg
      width="12"
      height="12"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M3 6h18" />
      <path d="M7 12h10" />
      <path d="M11 18h2" />
    </svg>
  );
}

function OutcomePieChart({
  good,
  poor,
  erroneous,
  averageScore,
}: {
  good: number;
  poor: number;
  erroneous: number;
  averageScore: number | null;
}) {
  const total = good + poor + erroneous;
  const size = 72;
  const cx = size / 2;
  const cy = size / 2;
  const r = 29;
  const strokeWidth = 6.5;
  const circumference = 2 * Math.PI * r;

  const slices = [
    { key: "good", label: "Good (80+)", count: good, color: "#bae6fd" },
    { key: "poor", label: "Poor (50-79)", count: poor, color: "#ddd6fe" },
    { key: "error", label: "Erroneous (<50)", count: erroneous, color: "#fed7aa" },
  ].filter((s) => s.count > 0);

  let arcs: ReactNode = null;
  if (total === 0) {
    arcs = (
      <circle
        cx={cx}
        cy={cy}
        r={r}
        fill="none"
        stroke="var(--color-surface-container)"
        strokeWidth={strokeWidth}
      />
    );
  } else if (slices.length === 1) {
    arcs = (
      <circle
        cx={cx}
        cy={cy}
        r={r}
        fill="none"
        stroke={slices[0].color}
        strokeWidth={strokeWidth}
      />
    );
  } else {
    const gap = strokeWidth + 3.5;
    let offset = 0;
    arcs = slices.map((slice) => {
      const segLen = (slice.count / total) * circumference;
      const dash = Math.max(0.5, segLen - gap);
      const currentOffset = offset;
      offset += segLen;
      return (
        <circle
          key={slice.key}
          cx={cx}
          cy={cy}
          r={r}
          fill="none"
          stroke={slice.color}
          strokeWidth={strokeWidth}
          strokeLinecap="round"
          strokeDasharray={`${dash} ${circumference - dash}`}
          strokeDashoffset={-(currentOffset + (segLen - dash) / 2)}
          transform={`rotate(-90 ${cx} ${cy})`}
        />
      );
    });
  }

  const avgToneClass =
    averageScore === null
      ? ""
      : averageScore >= 80
        ? styles.ringAvgGood
        : averageScore >= 50
          ? styles.ringAvgPoor
          : styles.ringAvgError;

  return (
    <div
      className={styles.pieWrap}
      aria-label={`Average score ${averageScore ?? 0} out of 100. Breakdown: ${good} good, ${poor} poor, ${erroneous} erroneous`}
    >
      <div className={styles.ringWrap}>
        <svg
          width={size}
          height={size}
          viewBox={`0 0 ${size} ${size}`}
          className={styles.pieSvg}
          aria-hidden="true"
        >
          {arcs}
        </svg>
        <span className={`${styles.ringAvg} ${avgToneClass}`}>
          {averageScore === null ? "—" : averageScore}
        </span>
      </div>
      <div className={styles.pieLegend}>
        <span className={styles.pieLegendItem} title="Acceptable (80+)">
          <span className={`${styles.pieDot} ${styles.pieDotGood}`} aria-hidden="true" />
          <span>Acceptable</span>
        </span>
        <span className={styles.pieLegendItem} title="Poor (50–79)">
          <span className={`${styles.pieDot} ${styles.pieDotPoor}`} aria-hidden="true" />
          <span>Poor</span>
        </span>
        <span className={styles.pieLegendItem} title="Inaccurate (<50)">
          <span className={`${styles.pieDot} ${styles.pieDotError}`} aria-hidden="true" />
          <span>Inaccurate</span>
        </span>
      </div>
    </div>
  );
}

const CRITERIA_SUMMARY_SIZE = 32;
const CRITERIA_SUMMARY_STROKE = 7;
const CRITERIA_SUMMARY_RADIUS =
  (CRITERIA_SUMMARY_SIZE - CRITERIA_SUMMARY_STROKE) / 2;
const CRITERIA_SUMMARY_CENTER = CRITERIA_SUMMARY_SIZE / 2;
const CRITERIA_SUMMARY_CIRCUMFERENCE =
  2 * Math.PI * CRITERIA_SUMMARY_RADIUS;

const CRITERIA_TONE_COLORS = {
  high: "#fed7aa",
  moderate: "#fde68a",
  low: "#bae6fd",
  noData: "#e2e8f0",
} as const;

/**
 * One mini pie per analyzer criterion: how the analyzed outcomes spread
 * across risk levels for that criterion. Thresholds match the
 * ScoreBreakdown tooltip tones (>0.5 high, >=0.2 moderate, else low).
 */
function CriteriaSummary({ outcomes }: { outcomes: CoSystemOneOutcome[] }) {
  const rows = useMemo(
    () =>
      SYSTEM_ONE_CRITERIA.map((criterion) => {
        let high = 0;
        let moderate = 0;
        let low = 0;
        let missing = 0;
        for (const outcome of outcomes) {
          const raw = outcome.criteria[criterion.id];
          const value =
            typeof raw === "number" && !Number.isNaN(raw) ? raw : null;
          if (value === null) {
            missing += 1;
            continue;
          }
          const tone = toneFor(Math.max(0, Math.min(1, value)));
          if (tone === "error") high += 1;
          else if (tone === "warning") moderate += 1;
          else low += 1;
        }
        return { criterion, high, moderate, low, missing };
      }),
    [outcomes]
  );

  return (
    <div className={styles.criteriaSummary} aria-label="Per-criterion summary">
      {rows.map(({ criterion, high, moderate, low, missing }) => {
        const total = high + moderate + low;
        const slices: Array<{ color: string; value: number }> = [];
        if (high > 0)
          slices.push({ color: CRITERIA_TONE_COLORS.high, value: high });
        if (moderate > 0)
          slices.push({
            color: CRITERIA_TONE_COLORS.moderate,
            value: moderate,
          });
        if (low > 0)
          slices.push({ color: CRITERIA_TONE_COLORS.low, value: low });
        const title =
          total === 0
            ? `${criterion.name}: no data`
            : `${criterion.name}: High ${high} · Moderate ${moderate} · Low ${low}${
                missing > 0 ? ` · Not scored ${missing}` : ""
              }`;
        return (
          <div
            key={criterion.id}
            className={styles.criteriaSummaryItem}
            title={title}
          >
            <svg
              className={styles.criteriaSummarySvg}
              width={CRITERIA_SUMMARY_SIZE}
              height={CRITERIA_SUMMARY_SIZE}
              viewBox={`0 0 ${CRITERIA_SUMMARY_SIZE} ${CRITERIA_SUMMARY_SIZE}`}
              aria-hidden="true"
            >
              {slices.length === 0 ? (
                <circle
                  cx={CRITERIA_SUMMARY_CENTER}
                  cy={CRITERIA_SUMMARY_CENTER}
                  r={CRITERIA_SUMMARY_RADIUS}
                  fill="none"
                  stroke={CRITERIA_TONE_COLORS.noData}
                  strokeWidth={CRITERIA_SUMMARY_STROKE}
                />
              ) : (
                slices.map((slice, index) => {
                  const fraction = slice.value / total;
                  const dash = `${Math.max(
                    0,
                    fraction * CRITERIA_SUMMARY_CIRCUMFERENCE - 0.75
                  )} ${CRITERIA_SUMMARY_CIRCUMFERENCE}`;
                  const rotation = slices
                    .slice(0, index)
                    .reduce(
                      (sum, previous) => sum + (previous.value / total) * 360,
                      0
                    );
                  return (
                    <circle
                      key={`${criterion.id}-${slice.color}`}
                      cx={CRITERIA_SUMMARY_CENTER}
                      cy={CRITERIA_SUMMARY_CENTER}
                      r={CRITERIA_SUMMARY_RADIUS}
                      fill="none"
                      stroke={slice.color}
                      strokeWidth={CRITERIA_SUMMARY_STROKE}
                      strokeDasharray={dash}
                      transform={`rotate(${rotation - 90} ${CRITERIA_SUMMARY_CENTER} ${CRITERIA_SUMMARY_CENTER})`}
                    />
                  );
                })
              )}
            </svg>
            <span className={styles.criteriaSummaryName}>{criterion.name}</span>
          </div>
        );
      })}
    </div>
  );
}

function HighlightedStatement({
  coCode,
  statement,
  regions,
  onShowTooltip,
  onHideTooltip,
}: {
  coCode: string;
  statement: string;
  regions: CoSystemOneRegion[];
  onShowTooltip: (coCode: string, region: CoSystemOneRegion, el: HTMLElement) => void;
  onHideTooltip: () => void;
}) {
  const validRegions = [...regions]
    .filter(
      (r) =>
        r.start >= 0 &&
        r.end > r.start &&
        r.end <= statement.length &&
        (r.criterion_score ?? r.probability) > 0.2
    )
    .sort((a, b) => a.start - b.start);

  if (validRegions.length === 0) {
    return <p className={styles.analysisStatement}>{statement}</p>;
  }

  const parts: ReactNode[] = [];
  let cursor = 0;

  validRegions.forEach((region, index) => {
    if (region.start < cursor) return;
    if (region.start > cursor) {
      parts.push(statement.slice(cursor, region.start));
    }
    const errScore = region.criterion_score ?? region.probability;
    const isError = errScore > 0.5;
    const highlightText = statement.slice(region.start, region.end);
    parts.push(
      <mark
        key={`${region.criterion_id}-${region.start}-${index}`}
        tabIndex={0}
        className={`${styles.highlightMark} ${
          isError ? styles.highlightError : styles.highlightWarning
        }`}
        onMouseEnter={(event) => onShowTooltip(coCode, region, event.currentTarget)}
        onMouseLeave={onHideTooltip}
        onFocus={(event) => onShowTooltip(coCode, region, event.currentTarget)}
        onBlur={onHideTooltip}
      >
        {highlightText}
      </mark>
    );
    cursor = region.end;
  });

  if (cursor < statement.length) {
    parts.push(statement.slice(cursor));
  }

  return <p className={styles.analysisStatement}>{parts}</p>;
}

function AnalyzeReport({
  analysis,
  saving,
  selectedCoCodes,
  onSaveAnalyzed,
  onAddToSelected,
  onIgnoreRegion,
}: {
  analysis: Extract<GeneratorResult, { kind: "analyze" }>["analysis"];
  saving: boolean;
  selectedCoCodes?: Set<string>;
  onSaveAnalyzed?: (outcome: CoSystemOneOutcome) => Promise<void>;
  onAddToSelected?: (outcome: { co_code: string; statement: string }) => void;
  onIgnoreRegion?: (coCode: string, region: CoSystemOneRegion) => void;
}) {
  const [sortBy, setSortBy] = useState<"score-asc" | "score-desc" | "name">(
    "score-asc"
  );
  const [tooltip, setTooltip] = useState<TooltipState | null>(null);
  const [savingCode, setSavingCode] = useState<string | null>(null);
  const hideTimerRef = useRef<number | null>(null);

  useEffect(
    () => () => {
      if (hideTimerRef.current !== null) {
        window.clearTimeout(hideTimerRef.current);
      }
    },
    []
  );

  const outcomes = useMemo(() => analysis.outcomes ?? [], [analysis.outcomes]);

  const counts = useMemo(() => {
    let good = 0;
    let poor = 0;
    let erroneous = 0;
    let sum = 0;
    for (const outcome of outcomes) {
      sum += outcome.score;
      if (outcome.score >= 80) good += 1;
      else if (outcome.score >= 50) poor += 1;
      else erroneous += 1;
    }
    const averageScore =
      outcomes.length > 0 ? Math.round(sum / outcomes.length) : null;
    return { good, poor, erroneous, averageScore };
  }, [outcomes]);

  const sortedOutcomes = useMemo(() => {
    const copy = [...outcomes];
    if (sortBy === "score-asc") {
      copy.sort((a, b) => a.score - b.score || a.statement.localeCompare(b.statement));
    } else if (sortBy === "score-desc") {
      copy.sort((a, b) => b.score - a.score || a.statement.localeCompare(b.statement));
    } else {
      copy.sort((a, b) => a.statement.localeCompare(b.statement));
    }
    return copy;
  }, [outcomes, sortBy]);

  const cycleSort = () => {
    setSortBy((prev) =>
      prev === "score-asc"
        ? "score-desc"
        : prev === "score-desc"
          ? "name"
          : "score-asc"
    );
  };

  const sortLabel =
    sortBy === "score-asc"
      ? "Score ↑"
      : sortBy === "score-desc"
        ? "Score ↓"
        : "Name";

  const nextSortLabel =
    sortBy === "score-asc"
      ? "score descending"
      : sortBy === "score-desc"
        ? "name"
        : "score ascending";

  const cancelHideTooltip = () => {
    if (hideTimerRef.current !== null) {
      window.clearTimeout(hideTimerRef.current);
      hideTimerRef.current = null;
    }
  };

  const scheduleHideTooltip = () => {
    cancelHideTooltip();
    hideTimerRef.current = window.setTimeout(() => {
      setTooltip(null);
      hideTimerRef.current = null;
    }, 150);
  };

  const showTooltip = (
    coCode: string,
    region: CoSystemOneRegion,
    el: HTMLElement
  ) => {
    cancelHideTooltip();
    const rect = el.getBoundingClientRect();
    const tooltipWidth = 260;
    const rawX = rect.left + rect.width / 2;
    const clampedX = Math.max(
      tooltipWidth / 2 + 12,
      Math.min(window.innerWidth - tooltipWidth / 2 - 12, rawX)
    );
    const placeBelow = rect.top < 120;
    setTooltip({
      coCode,
      region,
      x: clampedX,
      y: placeBelow ? rect.bottom + 8 : rect.top - 8,
      placement: placeBelow ? "bottom" : "top",
    });
  };

  return (
    <div className={styles.report}>
      <section
        className={`${styles.overallCard} aurora-top`}
        aria-label="Overall analysis"
      >
        <div className={styles.overallHeader}>
          <h3 className={styles.overallTitle}>Overall analysis</h3>
          {outcomes.length > 0 && (
            <CriteriaSummary outcomes={outcomes} />
          )}
          <OutcomePieChart
            good={counts.good}
            poor={counts.poor}
            erroneous={counts.erroneous}
            averageScore={counts.averageScore}
          />
        </div>
      </section>

      <div className={styles.sortRow}>
        <button
          type="button"
          className={styles.sortButton}
          onClick={cycleSort}
          aria-label={`Sorted by ${sortLabel}. Click to sort by ${nextSortLabel}.`}
        >
          <SortIcon />
          <span>Sort: {sortLabel}</span>
        </button>
      </div>

      <ul className={styles.analysisList}>
        {sortedOutcomes.map((outcome) => {
          const cardToneClass =
            outcome.score >= 80
              ? styles.analysisCardGood
              : outcome.score >= 50
                ? styles.analysisCardPoor
                : styles.analysisCardError;
          const scoreToneClass =
            outcome.score >= 80
              ? styles.scoreGood
              : outcome.score >= 50
                ? styles.scorePoor
                : styles.scoreError;
          const isInSelected = selectedCoCodes?.has(
            outcome.co_code.toLowerCase()
          );
          const isSavingThis = savingCode === outcome.co_code;
          return (
            <li key={outcome.co_code} className={styles.analysisItem}>
              <div className={`${styles.analysisCard} ${cardToneClass}`}>
                <HighlightedStatement
                  coCode={outcome.co_code}
                  statement={outcome.statement}
                  regions={outcome.flagged_regions ?? []}
                  onShowTooltip={showTooltip}
                  onHideTooltip={scheduleHideTooltip}
                />
                <ScoreBreakdown
                  score={outcome.score}
                  criteria={outcome.criteria}
                  className={`${styles.analysisScore} ${scoreToneClass}`}
                  label={`Score ${outcome.score} out of 100. Hover for category breakdown.`}
                >
                  <span className={styles.analysisScoreValue}>
                    {outcome.score}
                  </span>
                  <span className={styles.analysisScoreDenom}>/100</span>
                </ScoreBreakdown>
              </div>
              {(onAddToSelected || onSaveAnalyzed) && (
                <div className={styles.analysisCardActions}>
                  {onAddToSelected && (
                    <button
                      type="button"
                      className={styles.cardActionButton}
                      disabled={Boolean(isInSelected)}
                      onClick={() =>
                        onAddToSelected({
                          co_code: outcome.co_code,
                          statement: outcome.statement,
                        })
                      }
                    >
                      {isInSelected ? "In selected COs" : "Add to selected COs"}
                    </button>
                  )}
                  {onSaveAnalyzed && (
                    <button
                      type="button"
                      className={styles.cardActionButton}
                      disabled={saving}
                      onClick={async () => {
                        setSavingCode(outcome.co_code);
                        try {
                          await onSaveAnalyzed(outcome);
                        } finally {
                          setSavingCode(null);
                        }
                      }}
                    >
                      {isSavingThis ? "Saving…" : "Save to saved COs"}
                    </button>
                  )}
                </div>
              )}
            </li>
          );
        })}
      </ul>

      {tooltip &&
        typeof document !== "undefined" &&
        createPortal(
          <div
            role="tooltip"
            className={`${styles.highlightTooltip} ${
              (tooltip.region.criterion_score ?? tooltip.region.probability) > 0.5
                ? styles.highlightTooltipError
                : styles.highlightTooltipWarning
            }`}
            style={{
              left: `${tooltip.x}px`,
              top: `${tooltip.y}px`,
              transform:
                tooltip.placement === "bottom"
                  ? "translate(-50%, 0)"
                  : "translate(-50%, -100%)",
            }}
            onMouseEnter={cancelHideTooltip}
            onMouseLeave={scheduleHideTooltip}
          >
            <div className={styles.highlightTooltipTop}>
              <span className={styles.highlightTooltipTitleWrap}>
                <span
                  className={`${styles.highlightTooltipDot} ${
                    (tooltip.region.criterion_score ?? tooltip.region.probability) > 0.5
                      ? styles.tooltipDotError
                      : styles.tooltipDotWarning
                  }`}
                  aria-hidden="true"
                />
                <span className={styles.highlightTooltipTitle}>
                  {tooltip.region.criterion_name}
                </span>
              </span>
              <span className={styles.highlightTooltipPct}>
                {Math.round(
                  (tooltip.region.criterion_score ?? tooltip.region.probability) * 100
                )}
                %
              </span>
            </div>
            {tooltip.region.reason && (
              <p className={styles.highlightTooltipReason}>
                {stripExamples(tooltip.region.reason)}
              </p>
            )}
            {onIgnoreRegion && (
              <div className={styles.tooltipActions}>
                <button
                  type="button"
                  className={styles.tooltipIgnoreButton}
                  onClick={() => {
                    onIgnoreRegion(tooltip.coCode, tooltip.region);
                    cancelHideTooltip();
                    setTooltip(null);
                  }}
                >
                  Ignore
                </button>
              </div>
            )}
          </div>,
          document.body
        )}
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
  selectedCoCodes,
  onSave,
  onSaveAnalyzed,
  onAddToSelected,
  onIgnoreRegion,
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
          {error && (
            <div role="alert" className={styles.alertError}>
              {error}
            </div>
          )}

          {notice && (
            <div role="status" className={styles.alertSuccess}>
              {notice}
            </div>
          )}

          {result?.kind === "analyze" ? (
            <AnalyzeReport
              analysis={result.analysis}
              saving={saving}
              selectedCoCodes={selectedCoCodes}
              onSaveAnalyzed={onSaveAnalyzed}
              onAddToSelected={onAddToSelected}
              onIgnoreRegion={onIgnoreRegion}
            />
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
