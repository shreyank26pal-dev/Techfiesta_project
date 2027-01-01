"use client";

import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { generatedOutcomes } from "../data/outcomes";
import {
  deleteCourseOutcome,
  exportCosDocument,
  fetchCourseOutcomes,
  updateSingleCourseOutcome,
  upsertCourseOutcomes,
  type ApiCourseOutcome,
  type CoSystemOneRegion,
} from "../lib/obeApi";
import {
  BLOOM_LEVELS,
  bloomTier,
  coNumber,
  formatBloom,
  normalizeBloomLevel,
  sortByCoNumber,
} from "../lib/outcomeFormat";
import ScoreBreakdown from "./ScoreBreakdown";
import styles from "./SavedOutcomesView.module.css";

export interface SavedOutcomesViewProps {
  courseId: string;
  offline: boolean;
  onOpenGenerator: () => void;
}

interface SavedSystemOneAnalysis {
  score: number;
  criteria: Record<string, number | null>;
  flagged_regions: CoSystemOneRegion[];
}

interface TooltipState {
  coKey: string;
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

const SAMPLE_OUTCOMES: ApiCourseOutcome[] = generatedOutcomes.map(
  (item, index) => ({
    id: item.id,
    co_code: item.co_code ?? `CO${index + 1}`,
    statement: item.statement,
    bloom_target_level: normalizeBloomLevel(item.bloom_target_level),
    quality_score: item.quality_score ?? 0.82,
    status: "APPROVED",
    quality_feedback: {},
  })
);

const EXPORT_OPTIONS: Array<{
  format: "md" | "xlsx" | "pdf";
  label: string;
  ext: string;
}> = [
  { format: "md", label: "Markdown", ext: ".md" },
  { format: "xlsx", label: "Excel", ext: ".xlsx" },
  { format: "pdf", label: "PDF", ext: ".pdf" },
];

function outcomeKey(outcome: ApiCourseOutcome): string {
  return outcome.id || outcome.co_code;
}

function makeTempStamp(): string {
  return Date.now().toString(36);
}

function extractSystemOne(
  feedback?: Record<string, unknown>
): SavedSystemOneAnalysis | null {
  const raw = feedback?.system_one;
  if (!raw || typeof raw !== "object") return null;
  const obj = raw as Record<string, unknown>;
  if (typeof obj.score !== "number" || Number.isNaN(obj.score)) return null;
  const regions = Array.isArray(obj.flagged_regions)
    ? (obj.flagged_regions as CoSystemOneRegion[])
    : [];
  const criteria =
    obj.criteria && typeof obj.criteria === "object"
      ? (obj.criteria as Record<string, number | null>)
      : {};
  return {
    score: Math.round(Math.max(0, Math.min(100, obj.score))),
    criteria,
    flagged_regions: regions,
  };
}

function bloomClassFor(level: string): string {
  switch (bloomTier(level)) {
    case 1:
      return styles.bloomL1;
    case 2:
      return styles.bloomL2;
    case 3:
      return styles.bloomL3;
    case 4:
      return styles.bloomL4;
    case 5:
      return styles.bloomL5;
    case 6:
      return styles.bloomL6;
    default:
      return styles.bloomL3;
  }
}

function PenIcon() {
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
      <path d="M17 3a2.85 2.85 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5L17 3z" />
    </svg>
  );
}

function TrashIcon() {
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
      <path d="M3 6h18" />
      <path d="M8 6V4a1 1 0 0 1 1-1h6a1 1 0 0 1 1 1v2" />
      <path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6" />
      <path d="M10 11v6" />
      <path d="M14 11v6" />
    </svg>
  );
}

function ChevronDownIcon() {
  return (
    <svg
      width="13"
      height="13"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="m6 9 6 6 6-6" />
    </svg>
  );
}

function HighlightedStatement({
  coKey,
  statement,
  regions,
  onShowTooltip,
  onHideTooltip,
}: {
  coKey: string;
  statement: string;
  regions: CoSystemOneRegion[];
  onShowTooltip: (coKey: string, region: CoSystemOneRegion, el: HTMLElement) => void;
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
    return <p className={styles.statement}>{statement}</p>;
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
    parts.push(
      <mark
        key={`${region.criterion_id}-${region.start}-${index}`}
        tabIndex={0}
        className={`${styles.highlightMark} ${
          isError ? styles.highlightError : styles.highlightWarning
        }`}
        onMouseEnter={(event) => onShowTooltip(coKey, region, event.currentTarget)}
        onMouseLeave={onHideTooltip}
        onFocus={(event) => onShowTooltip(coKey, region, event.currentTarget)}
        onBlur={onHideTooltip}
      >
        {statement.slice(region.start, region.end)}
      </mark>
    );
    cursor = region.end;
  });

  if (cursor < statement.length) {
    parts.push(statement.slice(cursor));
  }

  return <p className={styles.statement}>{parts}</p>;
}

export default function SavedOutcomesView({
  courseId,
  offline,
}: SavedOutcomesViewProps) {
  const [outcomes, setOutcomes] = useState<ApiCourseOutcome[]>([]);
  const [loading, setLoading] = useState(true);
  const [usingSample, setUsingSample] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [editingId, setEditingId] = useState<string | null>(null);
  const [editText, setEditText] = useState("");
  const [editBloom, setEditBloom] = useState("L3_APPLY");
  const [savingId, setSavingId] = useState<string | null>(null);

  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  const [rearranging, setRearranging] = useState(false);
  const [reordering, setReordering] = useState(false);

  const [showAdd, setShowAdd] = useState(false);
  const [newText, setNewText] = useState("");
  const [newBloom, setNewBloom] = useState("L3_APPLY");
  const [adding, setAdding] = useState(false);

  const [exportMenuOpen, setExportMenuOpen] = useState(false);
  const [exporting, setExporting] = useState(false);
  const exportAnchorRef = useRef<HTMLDivElement>(null);

  const [tooltip, setTooltip] = useState<TooltipState | null>(null);
  const hideTimerRef = useRef<number | null>(null);

  useEffect(
    () => () => {
      if (hideTimerRef.current !== null) {
        window.clearTimeout(hideTimerRef.current);
      }
    },
    []
  );

  useEffect(() => {
    if (confirmDeleteId === null) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !deletingId) setConfirmDeleteId(null);
    };
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [confirmDeleteId, deletingId]);

  const loadOutcomes = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const rows = await fetchCourseOutcomes(courseId);
      setOutcomes(sortByCoNumber(rows));
      setUsingSample(false);
    } catch {
      setOutcomes(sortByCoNumber(SAMPLE_OUTCOMES));
      setUsingSample(true);
    } finally {
      setLoading(false);
    }
  }, [courseId]);

  useEffect(() => {
    void (async () => {
      await loadOutcomes();
    })();
  }, [loadOutcomes]);

  useEffect(() => {
    if (!exportMenuOpen) return;
    const onPointerDown = (event: MouseEvent) => {
      if (
        exportAnchorRef.current &&
        !exportAnchorRef.current.contains(event.target as Node)
      ) {
        setExportMenuOpen(false);
      }
    };
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setExportMenuOpen(false);
    };
    document.addEventListener("mousedown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [exportMenuOpen]);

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
    coKey: string,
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
      coKey,
      region,
      x: clampedX,
      y: placeBelow ? rect.bottom + 8 : rect.top - 8,
      placement: placeBelow ? "bottom" : "top",
    });
  };

  const handleIgnoreRegion = async (
    coKey: string,
    region: CoSystemOneRegion
  ) => {
    const target = outcomes.find((row) => outcomeKey(row) === coKey);
    if (!target) return;
    const existingSys =
      (target.quality_feedback?.system_one as Record<string, unknown>) ?? null;
    if (!existingSys) return;
    const currentRegions = Array.isArray(existingSys.flagged_regions)
      ? (existingSys.flagged_regions as CoSystemOneRegion[])
      : [];
    const nextRegions = currentRegions.filter(
      (r) =>
        !(
          r.criterion_id === region.criterion_id &&
          r.start === region.start &&
          r.end === region.end
        )
    );
    const stillFlagged = new Set(nextRegions.map((r) => r.criterion_id));
    const currentFlagged = Array.isArray(existingSys.flagged_criteria)
      ? (existingSys.flagged_criteria as string[])
      : [];
    const nextFlagged = currentFlagged.filter(
      (cid) => cid !== region.criterion_id || stillFlagged.has(cid)
    );
    const nextFeedback = {
      ...(target.quality_feedback ?? {}),
      system_one: {
        ...existingSys,
        flagged_regions: nextRegions,
        flagged_criteria: nextFlagged,
      },
    };
    setOutcomes((prev) =>
      prev.map((row) =>
        outcomeKey(row) === coKey
          ? { ...row, quality_feedback: nextFeedback }
          : row
      )
    );
    if (!usingSample) {
      try {
        await upsertCourseOutcomes(courseId, [
          {
            id: target.id,
            co_code: target.co_code,
            statement: target.statement,
            bloom_target_level: target.bloom_target_level,
            quality_score: target.quality_score,
            quality_feedback: nextFeedback,
            older_attainment_pct: target.older_attainment_pct,
            status: target.status,
          },
        ]);
      } catch (err) {
        setError(
          err instanceof Error ? err.message : "Could not update analysis."
        );
      }
    }
  };

  const startEdit = (outcome: ApiCourseOutcome) => {
    setError(null);
    setConfirmDeleteId(null);
    setEditingId(outcomeKey(outcome));
    setEditText(outcome.statement);
    setEditBloom(normalizeBloomLevel(outcome.bloom_target_level));
  };

  const cancelEdit = () => {
    setEditingId(null);
  };

  const saveEdit = async (outcome: ApiCourseOutcome) => {
    const statement = editText.trim();
    if (!statement) return;
    const key = outcomeKey(outcome);
    setSavingId(key);
    setError(null);
    try {
      const updated = await updateSingleCourseOutcome(
        courseId,
        key,
        statement,
        editBloom
      );
      setOutcomes((prev) =>
        sortByCoNumber(
          prev.map((row) =>
            outcomeKey(row) === key
              ? {
                  ...row,
                  statement: updated.statement,
                  bloom_target_level: updated.bloom_target_level,
                  quality_score: updated.quality_score,
                  quality_feedback: updated.quality_feedback,
                  status: updated.status,
                }
              : row
          )
        )
      );
      setEditingId(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not save outcome.");
    } finally {
      setSavingId(null);
    }
  };

  const confirmDelete = async (outcome: ApiCourseOutcome) => {
    const key = outcomeKey(outcome);
    setDeletingId(key);
    setError(null);
    try {
      await deleteCourseOutcome(courseId, key);
      setOutcomes((prev) => prev.filter((row) => outcomeKey(row) !== key));
      setConfirmDeleteId(null);
      setEditingId((current) => (current === key ? null : current));
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Could not delete outcome."
      );
    } finally {
      setDeletingId(null);
    }
  };

  const moveOutcome = async (index: number, direction: -1 | 1) => {
    if (reordering) return;
    const target = index + direction;
    if (index < 0 || index >= outcomes.length) return;
    if (target < 0 || target >= outcomes.length) return;

    const swapped = [...outcomes];
    const [moved] = swapped.splice(index, 1);
    swapped.splice(target, 0, moved);
    const next = swapped.map((row, position) => ({
      ...row,
      co_code: `CO${position + 1}`,
    }));
    setOutcomes(next);

    setReordering(true);
    setError(null);
    try {
      const stamp = makeTempStamp();
      const detached = next.map((row, position) => ({
        id: row.id ?? null,
        co_code: `TMP${position}${stamp}`.slice(0, 16),
        statement: row.statement,
        bloom_target_level: row.bloom_target_level,
        quality_score: row.quality_score,
        quality_feedback: row.quality_feedback,
        older_attainment_pct: row.older_attainment_pct,
        status: row.status,
      }));
      await upsertCourseOutcomes(courseId, detached);
      const saved = await upsertCourseOutcomes(
        courseId,
        next.map((row, position) => ({
          id: row.id ?? null,
          co_code: `CO${position + 1}`,
          statement: row.statement,
          bloom_target_level: row.bloom_target_level,
          quality_score: row.quality_score,
          quality_feedback: row.quality_feedback,
          older_attainment_pct: row.older_attainment_pct,
          status: row.status,
        }))
      );
      setOutcomes(sortByCoNumber(saved));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not reorder COs.");
      try {
        const rows = await fetchCourseOutcomes(courseId);
        setOutcomes(sortByCoNumber(rows));
      } catch {
        // keep the reorder error visible
      }
    } finally {
      setReordering(false);
    }
  };

  const handleAdd = async () => {
    if (adding || reordering) return;
    const statement = newText.trim();
    if (!statement) return;
    setAdding(true);
    setError(null);
    try {
      const maxNum = outcomes.reduce(
        (max, outcome) => Math.max(max, coNumber(outcome.co_code)),
        0
      );
      const coCode = `CO${maxNum + 1}`;
      const saved = await upsertCourseOutcomes(courseId, [
        {
          co_code: coCode,
          statement,
          bloom_target_level: newBloom,
          status: "APPROVED",
        },
      ]);
      setOutcomes((prev) => {
        const byKey = new Map(prev.map((row) => [row.co_code, row]));
        for (const row of saved) byKey.set(row.co_code, row);
        return sortByCoNumber(Array.from(byKey.values()));
      });
      setNewText("");
      setNewBloom("L3_APPLY");
      setShowAdd(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not add outcome.");
    } finally {
      setAdding(false);
    }
  };

  const handleExport = async (format: "md" | "xlsx" | "pdf") => {
    if (outcomes.length === 0) return;
    setExportMenuOpen(false);
    setExporting(true);
    setError(null);
    try {
      const blob = await exportCosDocument(
        `${courseId}_Course_Outcomes`,
        outcomes.map((outcome) => ({
          co_code: outcome.co_code,
          statement: outcome.statement,
          bloom: outcome.bloom_target_level,
        })),
        format
      );
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `${courseId}_course_outcomes.${format}`;
      anchor.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Export failed.");
    } finally {
      setExporting(false);
    }
  };

  return (
    <div className={styles.wrapper}>
      <header className={styles.header}>
        <h1 className={styles.title}>Saved COs</h1>
      </header>

      {usingSample && (
        <div className={styles.warnBanner} role="status">
          <span>Backend offline — sample data shown.</span>
          <button
            type="button"
            className={styles.bannerButton}
            onClick={() => void loadOutcomes()}
          >
            Retry
          </button>
        </div>
      )}

      {offline && !usingSample && (
        <div className={styles.warnBanner} role="status">
          Backend offline.
        </div>
      )}

      {error && (
        <div className={styles.errorBanner} role="alert">
          <span>{error}</span>
          <button
            type="button"
            className={styles.bannerButton}
            aria-label="Dismiss error"
            onClick={() => setError(null)}
          >
            Dismiss
          </button>
        </div>
      )}

      <div className={styles.toolbar}>
        <div className={styles.stats} aria-label="Outcome summary">
          <span className={styles.statChip}>
            <strong>{outcomes.length}</strong> outcome
            {outcomes.length === 1 ? "" : "s"}
          </span>
        </div>

        <div className={styles.actions}>
          <div className={styles.exportAnchor} ref={exportAnchorRef}>
            <button
              type="button"
              className={styles.secondaryButton}
              aria-haspopup="menu"
              aria-expanded={exportMenuOpen}
              onClick={() => setExportMenuOpen((open) => !open)}
              disabled={outcomes.length === 0 || exporting}
            >
              <span>{exporting ? "Exporting…" : "Export"}</span>
              <ChevronDownIcon />
            </button>
            {exportMenuOpen && (
              <div className={styles.exportMenu} role="menu">
                {EXPORT_OPTIONS.map((opt) => (
                  <button
                    key={opt.format}
                    type="button"
                    role="menuitem"
                    className={styles.exportMenuItem}
                    onClick={() => void handleExport(opt.format)}
                  >
                    <span>{opt.label}</span>
                    <span className={styles.exportMenuExt}>{opt.ext}</span>
                  </button>
                ))}
              </div>
            )}
          </div>
          <button
            type="button"
            className={styles.secondaryButton}
            onClick={() => {
              setEditingId(null);
              setConfirmDeleteId(null);
              setRearranging((prev) => !prev);
              setError(null);
            }}
            disabled={usingSample || outcomes.length < 2 || reordering}
          >
            {rearranging ? "Done" : "Rearrange"}
          </button>
          <button
            type="button"
            className={styles.primaryButton}
            onClick={() => {
              setShowAdd((prev) => !prev);
              setError(null);
            }}
            disabled={usingSample || reordering}
          >
            {showAdd ? "Close" : "+ Add outcome"}
          </button>
        </div>
      </div>

      {showAdd && (
        <section className={styles.addPanel} aria-label="Add outcome">
          <h2 className={styles.addTitle}>
            Add outcome CO
            {outcomes.reduce(
              (max, outcome) => Math.max(max, coNumber(outcome.co_code)),
              0
            ) + 1}
          </h2>
          <textarea
            className={styles.addArea}
            aria-label="New outcome statement"
            placeholder="Students will be able to…"
            rows={3}
            value={newText}
            onChange={(event) => setNewText(event.target.value)}
            autoFocus
          />
          <div className={styles.addRow}>
            <label className={styles.bloomLabel}>
              <span>Bloom level</span>
              <select
                className={styles.bloomSelect}
                value={newBloom}
                onChange={(event) => setNewBloom(event.target.value)}
              >
                {BLOOM_LEVELS.map((level) => (
                  <option key={level.value} value={level.value}>
                    {level.label}
                  </option>
                ))}
              </select>
            </label>
            <div className={styles.addActions}>
              <button
                type="button"
                className={styles.secondaryButton}
                onClick={() => {
                  setShowAdd(false);
                  setNewText("");
                }}
                disabled={adding}
              >
                Cancel
              </button>
              <button
                type="button"
                className={styles.primaryButton}
                onClick={() => void handleAdd()}
                disabled={adding || reordering || newText.trim().length === 0}
              >
                {adding ? "Saving…" : "Save outcome"}
              </button>
            </div>
          </div>
        </section>
      )}

      {loading ? (
        <div
          className={styles.skeletonList}
          aria-label="Loading outcomes"
          role="status"
        >
          <div className={styles.skeletonRow} />
          <div className={styles.skeletonRow} />
          <div className={styles.skeletonRow} />
        </div>
      ) : outcomes.length === 0 ? (
        <div className={styles.empty}>
          <h2 className={styles.emptyTitle}>No course outcomes yet</h2>
          <p className={styles.emptyText}>Add a course outcome to get started.</p>
          {!usingSample && (
            <div className={styles.emptyActions}>
              <button
                type="button"
                className={styles.primaryButton}
                onClick={() => setShowAdd(true)}
              >
                + Add outcome
              </button>
            </div>
          )}
        </div>
      ) : (
        <ul className={styles.list}>
          {outcomes.map((outcome, index) => {
            const key = outcomeKey(outcome);
            const editing = editingId === key;
            const saving = savingId === key;
            const analysis = extractSystemOne(outcome.quality_feedback);

            return (
              <li key={key} className={styles.row}>
                <div className={styles.rowTop}>
                  <span className={styles.codePill}>{outcome.co_code}</span>
                  {editing ? (
                    <select
                      className={styles.bloomSelect}
                      aria-label={`Bloom level for ${outcome.co_code}`}
                      value={editBloom}
                      onChange={(event) => setEditBloom(event.target.value)}
                      disabled={saving}
                    >
                      {BLOOM_LEVELS.map((level) => (
                        <option key={level.value} value={level.value}>
                          {level.label}
                        </option>
                      ))}
                    </select>
                  ) : (
                    <span
                      className={`${styles.bloomChip} ${bloomClassFor(outcome.bloom_target_level)}`}
                    >
                      {formatBloom(outcome.bloom_target_level)}
                    </span>
                  )}

                  <div className={styles.rowActions}>
                    {rearranging ? (
                      <>
                        <button
                          type="button"
                          className={styles.secondarySmall}
                          aria-label={`Move ${outcome.co_code} up`}
                          onClick={() => void moveOutcome(index, -1)}
                          disabled={index === 0 || reordering}
                        >
                          ↑
                        </button>
                        <button
                          type="button"
                          className={styles.secondarySmall}
                          aria-label={`Move ${outcome.co_code} down`}
                          onClick={() => void moveOutcome(index, 1)}
                          disabled={index === outcomes.length - 1 || reordering}
                        >
                          ↓
                        </button>
                      </>
                    ) : editing ? (
                      <>
                        <button
                          type="button"
                          className={styles.primarySmall}
                          onClick={() => void saveEdit(outcome)}
                          disabled={saving || editText.trim().length === 0}
                        >
                          {saving ? "Saving…" : "Save"}
                        </button>
                        <button
                          type="button"
                          className={styles.secondarySmall}
                          onClick={cancelEdit}
                          disabled={saving}
                        >
                          Cancel
                        </button>
                      </>
                    ) : (
                      <>
                        <button
                          type="button"
                          className={styles.iconActionButton}
                          aria-label={`Edit ${outcome.co_code}`}
                          title="Edit"
                          onClick={() => startEdit(outcome)}
                          disabled={reordering || usingSample}
                        >
                          <PenIcon />
                        </button>
                        <button
                          type="button"
                          className={`${styles.iconActionButton} ${styles.deleteIconButton}`}
                          aria-label={`Delete ${outcome.co_code}`}
                          title="Delete"
                          onClick={() => {
                            setEditingId(null);
                            setConfirmDeleteId(key);
                          }}
                          disabled={reordering || usingSample}
                        >
                          <TrashIcon />
                        </button>
                      </>
                    )}
                  </div>
                </div>

                {editing ? (
                  <textarea
                    className={styles.editArea}
                    aria-label={`Statement for ${outcome.co_code}`}
                    rows={3}
                    value={editText}
                    onChange={(event) => setEditText(event.target.value)}
                    disabled={saving}
                  />
                ) : (
                  <div className={styles.rowBody}>
                    {analysis ? (
                      <>
                        <HighlightedStatement
                          coKey={key}
                          statement={outcome.statement}
                          regions={analysis.flagged_regions}
                          onShowTooltip={showTooltip}
                          onHideTooltip={scheduleHideTooltip}
                        />
                        <ScoreBreakdown
                          score={analysis.score}
                          criteria={analysis.criteria}
                          className={styles.analysisScore}
                          label={`Score ${analysis.score} out of 100. Hover for category breakdown.`}
                        >
                          <span className={styles.analysisScoreValue}>
                            {analysis.score}
                          </span>
                          <span className={styles.analysisScoreDenom}>
                            /100
                          </span>
                        </ScoreBreakdown>
                      </>
                    ) : (
                      <p className={styles.statement}>{outcome.statement}</p>
                    )}
                  </div>
                )}
              </li>
            );
          })}
        </ul>
      )}

      {confirmDeleteId !== null && (() => {
        const target = outcomes.find((row) => outcomeKey(row) === confirmDeleteId);
        if (!target) return null;
        const deleting = deletingId === confirmDeleteId;
        return (
          <div
            className={styles.modalOverlay}
            onMouseDown={(event) => {
              if (event.target === event.currentTarget && !deleting) {
                setConfirmDeleteId(null);
              }
            }}
          >
            <div
              className={styles.modalDialog}
              role="dialog"
              aria-modal="true"
              aria-labelledby="delete-co-title"
            >
              <h2 id="delete-co-title" className={styles.modalTitle}>
                Delete {target.co_code}?
              </h2>
              <p className={styles.modalText}>{target.statement}</p>
              <div className={styles.modalActions}>
                <button
                  type="button"
                  className={styles.secondaryButton}
                  onClick={() => setConfirmDeleteId(null)}
                  disabled={deleting}
                >
                  Cancel
                </button>
                <button
                  type="button"
                  className={styles.dangerButton}
                  onClick={() => void confirmDelete(target)}
                  disabled={deleting}
                >
                  {deleting ? "Deleting…" : "Delete"}
                </button>
              </div>
            </div>
          </div>
        );
      })()}

      {tooltip &&
        typeof document !== "undefined" &&
        createPortal(
          <div
            role="tooltip"
            className={`${styles.highlightTooltip} ${
              (tooltip.region.criterion_score ?? tooltip.region.probability) >
              0.5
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
                    (tooltip.region.criterion_score ??
                      tooltip.region.probability) > 0.5
                      ? styles.dotError
                      : styles.dotWarning
                  }`}
                  aria-hidden="true"
                />
                <span className={styles.highlightTooltipTitle}>
                  {tooltip.region.criterion_name}
                </span>
              </span>
              <span className={styles.highlightTooltipPct}>
                {Math.round(
                  (tooltip.region.criterion_score ??
                    tooltip.region.probability) * 100
                )}
                %
              </span>
            </div>
            {tooltip.region.reason && (
              <p className={styles.highlightTooltipReason}>
                {stripExamples(tooltip.region.reason)}
              </p>
            )}
            <div className={styles.tooltipActions}>
              <button
                type="button"
                className={styles.tooltipIgnoreButton}
                onClick={() => {
                  void handleIgnoreRegion(tooltip.coKey, tooltip.region);
                  cancelHideTooltip();
                  setTooltip(null);
                }}
              >
                Ignore
              </button>
            </div>
          </div>,
          document.body
        )}
    </div>
  );
}
