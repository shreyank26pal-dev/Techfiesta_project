"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import { generatedOutcomes } from "../data/outcomes";
import {
  exportCosDocument,
  fetchCourseOutcomes,
  updateSingleCourseOutcome,
  upsertCourseOutcomes,
  type ApiCourseOutcome,
} from "../lib/obeApi";
import {
  BLOOM_LEVELS,
  bloomTier,
  coNumber,
  formatBloom,
  formatQuality,
  normalizeBloomLevel,
  qualityPct,
  sortByCoNumber,
} from "../lib/outcomeFormat";
import styles from "./SavedOutcomesView.module.css";

export interface SavedOutcomesViewProps {
  courseId: string;
  offline: boolean;
  onOpenGenerator: () => void;
}

const SAMPLE_OUTCOMES: ApiCourseOutcome[] = generatedOutcomes.map((item, index) => ({
  id: item.id,
  co_code: item.co_code ?? `CO${index + 1}`,
  statement: item.statement,
  bloom_target_level: normalizeBloomLevel(item.bloom_target_level),
  quality_score: item.quality_score ?? 0.82,
  status: "APPROVED",
  quality_feedback: {},
}));

function outcomeKey(outcome: ApiCourseOutcome): string {
  return outcome.id || outcome.co_code;
}

// Module-level so impure Date.now() is not called during component render.
function makeTempStamp(): string {
  return Date.now().toString(36);
}

export default function SavedOutcomesView({
  courseId,
  offline,
  onOpenGenerator,
}: SavedOutcomesViewProps) {
  const [outcomes, setOutcomes] = useState<ApiCourseOutcome[]>([]);
  const [loading, setLoading] = useState(true);
  const [usingSample, setUsingSample] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [editingId, setEditingId] = useState<string | null>(null);
  const [editText, setEditText] = useState("");
  const [editBloom, setEditBloom] = useState("L3_APPLY");
  const [savingId, setSavingId] = useState<string | null>(null);

  const [rearranging, setRearranging] = useState(false);
  const [reordering, setReordering] = useState(false);

  const [showAdd, setShowAdd] = useState(false);
  const [newText, setNewText] = useState("");
  const [newBloom, setNewBloom] = useState("L3_APPLY");
  const [adding, setAdding] = useState(false);

  const [exportFormat, setExportFormat] = useState<"md" | "xlsx" | "pdf">("md");
  const [exporting, setExporting] = useState(false);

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

  const stats = useMemo(() => {
    if (outcomes.length === 0) {
      return { avgQuality: null as number | null, bloomSpan: "—", flat: false };
    }
    const avg =
      outcomes.reduce((sum, outcome) => sum + (outcome.quality_score ?? 0), 0) /
      outcomes.length;
    const tiers = outcomes.map((outcome) => bloomTier(outcome.bloom_target_level));
    const min = Math.min(...tiers);
    const max = Math.max(...tiers);
    const flat =
      tiers.length > 1 &&
      (tiers[tiers.length - 1] <= tiers[0] ||
        tiers.some((tier, index) => index > 0 && tier < tiers[index - 1] - 1));
    return {
      avgQuality: avg,
      bloomSpan: min === max ? `L${min}` : `L${min} → L${max}`,
      flat,
    };
  }, [outcomes]);

  const startEdit = (outcome: ApiCourseOutcome) => {
    setError(null);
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
      // Phase 1: detach rows from their old co_codes with unique temporary
      // codes (<= 16 chars) while preserving each row's id and data.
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
      // Phase 2: assign the final sequential co_codes in the new order.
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

  const handleExport = async () => {
    if (outcomes.length === 0) return;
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
        exportFormat
      );
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `${courseId}_course_outcomes.${exportFormat}`;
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
          <span className={styles.statChip}>
            Avg quality{" "}
            <strong>{formatQuality(stats.avgQuality)}</strong>
          </span>
          <span className={styles.statChip}>
            Bloom <strong>{stats.bloomSpan}</strong>
          </span>
          {stats.flat && (
            <span className={styles.statWarn}>
              Bloom progression looks flat or drops
            </span>
          )}
        </div>

        <div className={styles.actions}>
          <button
            type="button"
            className={styles.secondaryButton}
            onClick={onOpenGenerator}
          >
            Open generator
          </button>
          <div className={styles.exportGroup}>
            <select
              className={styles.formatSelect}
              aria-label="Export format"
              value={exportFormat}
              onChange={(event) =>
                setExportFormat(event.target.value as "md" | "xlsx" | "pdf")
              }
              disabled={outcomes.length === 0 || exporting}
            >
              <option value="md">Markdown</option>
              <option value="xlsx">Excel</option>
              <option value="pdf">PDF</option>
            </select>
            <button
              type="button"
              className={styles.secondaryButton}
              onClick={() => void handleExport()}
              disabled={outcomes.length === 0 || exporting}
            >
              {exporting ? "Exporting…" : "Export"}
            </button>
          </div>
          <button
            type="button"
            className={styles.secondaryButton}
            onClick={() => {
              setEditingId(null);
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

      {rearranging && (
        <p className={styles.reorderHint}>
          Use the arrows to reorder COs — numbers update to match.
        </p>
      )}

      {loading ? (
        <div className={styles.skeletonList} aria-label="Loading outcomes" role="status">
          <div className={styles.skeletonRow} />
          <div className={styles.skeletonRow} />
          <div className={styles.skeletonRow} />
        </div>
      ) : outcomes.length === 0 ? (
        <div className={styles.empty}>
          <h2 className={styles.emptyTitle}>No course outcomes yet</h2>
          <p className={styles.emptyText}>Generate outcomes or add one.</p>
          <div className={styles.emptyActions}>
            <button
              type="button"
              className={styles.primaryButton}
              onClick={onOpenGenerator}
            >
              Open generator
            </button>
            {!usingSample && (
              <button
                type="button"
                className={styles.secondaryButton}
                onClick={() => setShowAdd(true)}
              >
                Add outcome manually
              </button>
            )}
          </div>
        </div>
      ) : (
        <ul className={styles.list}>
          {outcomes.map((outcome, index) => {
            const key = outcomeKey(outcome);
            const editing = editingId === key;
            const saving = savingId === key;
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
                    <span className={styles.bloomChip}>
                      {formatBloom(outcome.bloom_target_level)}
                    </span>
                  )}
                  <span className={styles.qualityWrap}>
                    <span className={styles.qualityBar} aria-hidden="true">
                      <span
                        className={styles.qualityFill}
                        style={{
                          width: `${qualityPct(outcome.quality_score)}%`,
                        }}
                      />
                    </span>
                    <span className={styles.qualityText}>
                      {formatQuality(outcome.quality_score)}
                    </span>
                  </span>
                  <span className={styles.statusTag}>
                    {outcome.status === "AI_SUGGESTED"
                      ? "AI suggested"
                      : outcome.status === "DRAFT_LOCKED"
                        ? "Draft locked"
                        : "Approved"}
                  </span>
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
                      <button
                        type="button"
                        className={styles.secondarySmall}
                        onClick={() => startEdit(outcome)}
                        disabled={reordering || usingSample}
                      >
                        Edit
                      </button>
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
                  <p className={styles.statement}>{outcome.statement}</p>
                )}
              </li>
            );
          })}
        </ul>
      )}

      {outcomes.length > 0 && (
        <div className={styles.footerLinkRow}>
          <Link href="/co-po-mapping" className={styles.mappingLink}>
            CO–PO mapping →
          </Link>
        </div>
      )}
    </div>
  );
}
