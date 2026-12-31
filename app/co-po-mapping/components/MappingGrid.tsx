"use client";

import {
  useEffect,
  useRef,
  useState,
  type KeyboardEvent,
  type UIEvent,
} from "react";
import Button from "../../components/Button";
import {
  cellKey,
  type CellSource,
  type CellValue,
  type CourseMatrixRecord,
} from "../types";
import styles from "./MappingGrid.module.css";

export interface MappingGridProps {
  course: CourseMatrixRecord;
  readOnly: boolean;
  aiGenerating: boolean;
  error: string | null;
  onRetry: () => void;
  focusedCoord: { coId: string; poId: string } | null;
  onFocusCell: (coId: string, poId: string) => void;
  onAttemptSaveCell: (
    coId: string,
    poId: string,
    nextValue: CellValue,
    nextSource: CellSource
  ) => boolean;
  cellFlags: Record<string, string[]>;
}

const ROW_HEIGHT = 48;
const OVERSCAN_ROWS = 4;

const VALUE_CLASS: Record<Exclude<CellValue, null>, string> = {
  "3": styles.val3,
  "2": styles.val2,
  "1": styles.val1,
  NA: styles.valNa,
};

const SOURCE_DOT_CLASS: Record<CellSource, string> = {
  ai: styles.dotAi,
  manual: styles.dotManual,
  edited: styles.dotEdited,
};

const SOURCE_LABEL: Record<CellSource, string> = {
  ai: "Suggested",
  manual: "Manual",
  edited: "Edited",
};

function displayValue(val: CellValue): string {
  if (val === null) return "—";
  if (val === "NA") return "N/A";
  return val;
}

export default function MappingGrid({
  course,
  readOnly,
  aiGenerating,
  error,
  onRetry,
  focusedCoord,
  onFocusCell,
  onAttemptSaveCell,
  cellFlags,
}: MappingGridProps) {
  const scrollRef = useRef<HTMLDivElement | null>(null);
  const cellRefs = useRef<Record<string, HTMLDivElement | null>>({});
  const [editingKey, setEditingKey] = useState<string | null>(null);
  const [draftValue, setDraftValue] = useState<CellValue>(null);
  const [hoveredCell, setHoveredCell] = useState<{
    coId: string;
    poId: string;
    top: number;
    bottom: number;
    left: number;
    width: number;
  } | null>(null);
  const [scrollTop, setScrollTop] = useState(0);
  const [viewportHeight, setViewportHeight] = useState(520);

  const cos = course.cos;
  const pos = course.pos;

  useEffect(() => {
    const el = scrollRef.current;
    if (!el) return;
    setViewportHeight(el.clientHeight || 520);
  }, [course.course_id]);

  // Focus DOM element when focusedCoord changes programmatically (e.g. validation jump)
  useEffect(() => {
    if (!focusedCoord) return;
    const key = cellKey(focusedCoord.coId, focusedCoord.poId);
    const el = cellRefs.current[key];
    if (el && document.activeElement !== el && editingKey !== key) {
      el.focus({ preventScroll: false });
    }
  }, [focusedCoord, editingKey]);

  const handleScroll = (e: UIEvent<HTMLDivElement>) => {
    setScrollTop(e.currentTarget.scrollTop);
  };

  // Virtualization window for large CO matrices (> 24 rows)
  const useVirtual = cos.length > 24;
  const startRow = useVirtual
    ? Math.max(0, Math.floor(scrollTop / ROW_HEIGHT) - OVERSCAN_ROWS)
    : 0;
  const visibleCount = useVirtual
    ? Math.ceil(viewportHeight / ROW_HEIGHT) + OVERSCAN_ROWS * 2
    : cos.length;
  const endRow = useVirtual
    ? Math.min(cos.length, startRow + visibleCount)
    : cos.length;

  const topSpacer = useVirtual ? startRow * ROW_HEIGHT : 0;
  const bottomSpacer = useVirtual ? (cos.length - endRow) * ROW_HEIGHT : 0;
  const visibleCos = cos.slice(startRow, endRow);

  const moveFocus = (rowIdx: number, colIdx: number) => {
    const nextRow = Math.max(0, Math.min(cos.length - 1, rowIdx));
    const nextCol = Math.max(0, Math.min(pos.length - 1, colIdx));
    const co = cos[nextRow];
    const po = pos[nextCol];
    if (!co || !po) return;
    setEditingKey(null);
    onFocusCell(co.co_id, po.po_id);
  };

  const handleCellKeyDown = (
    e: KeyboardEvent<HTMLDivElement>,
    rowIdx: number,
    colIdx: number
  ) => {
    const co = cos[rowIdx];
    const po = pos[colIdx];
    if (!co || !po) return;
    const key = cellKey(co.co_id, po.po_id);
    const cell = course.cells[key];

    if (editingKey === key) {
      if (e.key === "Escape") {
        e.preventDefault();
        setEditingKey(null);
        return;
      }
      if (e.key === "Enter") {
        e.preventDefault();
        const nextSource: CellSource =
          cell && draftValue !== null && draftValue !== cell.ai_value
            ? "edited"
            : "manual";
        const saved = onAttemptSaveCell(
          co.co_id,
          po.po_id,
          draftValue,
          nextSource
        );
        if (saved) {
          setEditingKey(null);
        }
        return;
      }
      return;
    }

    switch (e.key) {
      case "ArrowUp":
        e.preventDefault();
        moveFocus(rowIdx - 1, colIdx);
        break;
      case "ArrowDown":
        e.preventDefault();
        moveFocus(rowIdx + 1, colIdx);
        break;
      case "ArrowLeft":
        e.preventDefault();
        moveFocus(rowIdx, colIdx - 1);
        break;
      case "ArrowRight":
        e.preventDefault();
        moveFocus(rowIdx, colIdx + 1);
        break;
      case "Enter":
        if (readOnly) return;
        e.preventDefault();
        setDraftValue(cell?.value ?? null);
        setEditingKey(key);
        break;
      case "Tab": {
        if (readOnly || e.shiftKey) return;
        if (!cell) return;
        e.preventDefault();
        // Tab accepts the AI suggestion and saves it as the faculty decision
        const saved = onAttemptSaveCell(
          co.co_id,
          po.po_id,
          cell.ai_value,
          "manual"
        );
        if (saved) {
          if (colIdx + 1 < pos.length) {
            moveFocus(rowIdx, colIdx + 1);
          } else if (rowIdx + 1 < cos.length) {
            moveFocus(rowIdx + 1, 0);
          }
        }
        break;
      }
      case "Escape":
        setEditingKey(null);
        break;
      case "3":
      case "2":
      case "1": {
        if (readOnly || !cell) return;
        e.preventDefault();
        const val = e.key as "3" | "2" | "1";
        const nextSource: CellSource =
          val !== cell.ai_value ? "edited" : "manual";
        onAttemptSaveCell(co.co_id, po.po_id, val, nextSource);
        break;
      }
      case "0":
      case "n":
      case "N": {
        if (readOnly || !cell) return;
        e.preventDefault();
        const nextSource: CellSource =
          "NA" !== cell.ai_value ? "edited" : "manual";
        onAttemptSaveCell(co.co_id, po.po_id, "NA", nextSource);
        break;
      }
    }
  };

  if (aiGenerating) {
    return (
      <div className={styles.stateWrapper} role="status" aria-live="polite">
        <div className={styles.spinner} aria-hidden="true" />
        <p className="type-title-md">Generating baseline suggestions…</p>
        <p className="type-body-md">
          Matching imported CO statements against NBA PO1–PO12 and department
          PSOs.
        </p>
      </div>
    );
  }

  if (error) {
    return (
      <div className={styles.errorWrapper} role="alert">
        <p className="type-body-md">{error}</p>
        <Button variant="secondary" onClick={onRetry}>
          Retry loading matrix
        </Button>
      </div>
    );
  }

  if (cos.length === 0 || pos.length === 0) {
    return (
      <div className={styles.stateWrapper}>
        <p className="type-title-md">No mapping matrix available</p>
        <p className="type-body-md">
          Import an Excel template with CO and PO/PSO sheets to initialize this
          matrix.
        </p>
      </div>
    );
  }

  return (
    <div className={styles.matrixShell}>
      <div className={`${styles.legendBar} aurora-top`}>
        <div className={styles.legendGroup}>
          <span className={styles.legendTitle}>Scale</span>
          <span className={styles.legendChip}>3 = Full</span>
          <span className={styles.legendChip}>2 = Partial</span>
          <span className={styles.legendChip}>1 = Weak</span>
          <span className={styles.legendChip}>N/A = Excluded</span>
        </div>
      </div>

      <div
        ref={scrollRef}
        onScroll={handleScroll}
        className={styles.tableScroll}
        role="grid"
        aria-label={`${course.course_code} CO–PO/PSO mapping matrix`}
        aria-readonly={readOnly}
      >
        <table className={styles.table}>
          <thead>
            <tr>
              <th scope="col" className={styles.cornerHeader}>
                Course outcome
              </th>
              {pos.map((po) => {
                const isColActive =
                  focusedCoord?.poId === po.po_id ||
                  hoveredCell?.poId === po.po_id;
                return (
                  <th
                    key={po.po_id}
                    scope="col"
                    title={`${po.po_id} — ${po.short_name}: ${po.definition}`}
                    className={[
                      styles.colHeader,
                      isColActive ? styles.headerActive : "",
                    ]
                      .filter(Boolean)
                      .join(" ")}
                  >
                    <span className={styles.colId}>{po.po_id}</span>
                    <span className={styles.colName}>{po.short_name}</span>
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody>
            {topSpacer > 0 && (
              <tr aria-hidden="true">
                <td
                  colSpan={pos.length + 1}
                  style={{ height: `${topSpacer}px`, padding: 0 }}
                />
              </tr>
            )}
            {visibleCos.map((co, vIdx) => {
              const rowIdx = startRow + vIdx;
              const isRowActive =
                focusedCoord?.coId === co.co_id ||
                hoveredCell?.coId === co.co_id;
              return (
                <tr key={`${co.co_id}-${rowIdx}`} className={styles.row}>
                  <th
                    scope="row"
                    title={`${co.co_id} (${co.bloom_level}): ${co.co_text}`}
                    className={[
                      styles.rowHeader,
                      isRowActive ? styles.headerActive : "",
                    ]
                      .filter(Boolean)
                      .join(" ")}
                  >
                    <span className={styles.rowId}>{co.co_id}</span>
                    <span className={styles.rowBloom}>{co.bloom_level}</span>
                  </th>
                  {pos.map((po, colIdx) => {
                    const key = cellKey(co.co_id, po.po_id);
                    const cell = course.cells[key];
                    const flags = cellFlags[key] ?? [];
                    const isFlagged = flags.length > 0;
                    const isFocused =
                      focusedCoord?.coId === co.co_id &&
                      focusedCoord?.poId === po.po_id;
                    const isEditing = editingKey === key;
                    const val = cell?.value ?? null;
                    const src: CellSource = cell?.source ?? "ai";

                    return (
                      <td key={key} className={styles.td}>
                        <div
                          ref={(el) => {
                            cellRefs.current[key] = el;
                          }}
                          role="gridcell"
                          tabIndex={
                            isFocused ||
                            (!focusedCoord && rowIdx === 0 && colIdx === 0)
                              ? 0
                              : -1
                          }
                          aria-selected={isFocused}
                          aria-label={`${co.co_id} ${po.po_id} value ${displayValue(val)}, source ${SOURCE_LABEL[src]}${isFlagged ? `, flagged: ${flags[0]}` : ""}`}
                          onMouseEnter={(e) => {
                            const rect = e.currentTarget.getBoundingClientRect();
                            setHoveredCell({
                              coId: co.co_id,
                              poId: po.po_id,
                              top: rect.top,
                              bottom: rect.bottom,
                              left: rect.left,
                              width: rect.width,
                            });
                          }}
                          onMouseLeave={() => setHoveredCell(null)}
                          onClick={() => {
                            onFocusCell(co.co_id, po.po_id);
                            if (!readOnly && isFocused && !isEditing) {
                              setDraftValue(val);
                              setEditingKey(key);
                            }
                          }}
                          onDoubleClick={() => {
                            if (readOnly) return;
                            onFocusCell(co.co_id, po.po_id);
                            setDraftValue(val);
                            setEditingKey(key);
                          }}
                          onFocus={() => onFocusCell(co.co_id, po.po_id)}
                          onKeyDown={(e) =>
                            handleCellKeyDown(e, rowIdx, colIdx)
                          }
                          className={[
                            styles.cell,
                            val === null || val === "NA"
                              ? styles.cellMuted
                              : styles.cellValue,
                            isFocused ? styles.cellFocused : "",
                          ]
                            .filter(Boolean)
                            .join(" ")}
                        >
                          {isEditing ? (
                            <select
                              autoFocus
                              aria-label={`Select value for ${co.co_id} ${po.po_id}`}
                              value={draftValue ?? ""}
                              onChange={(e) => {
                                const raw = e.target.value;
                                const nextVal: CellValue =
                                  raw === "" ? null : (raw as CellValue);
                                setDraftValue(nextVal);
                                const nextSource: CellSource =
                                  cell &&
                                  nextVal !== null &&
                                  nextVal !== cell.ai_value
                                    ? "edited"
                                    : "manual";
                                const saved = onAttemptSaveCell(
                                  co.co_id,
                                  po.po_id,
                                  nextVal,
                                  nextSource
                                );
                                if (saved) {
                                  setEditingKey(null);
                                }
                              }}
                              onBlur={() => setEditingKey(null)}
                              onKeyDown={(e) => {
                                if (e.key === "Escape") {
                                  e.stopPropagation();
                                  setEditingKey(null);
                                }
                              }}
                              className={styles.cellSelect}
                            >
                              <option value="">—</option>
                              <option value="3">3</option>
                              <option value="2">2</option>
                              <option value="1">1</option>
                              <option value="NA">N/A</option>
                            </select>
                          ) : (
                            <span className={styles.cellText}>
                              {displayValue(val)}
                            </span>
                          )}
                        </div>
                      </td>
                    );
                  })}
                </tr>
              );
            })}
            {bottomSpacer > 0 && (
              <tr aria-hidden="true">
                <td
                  colSpan={pos.length + 1}
                  style={{ height: `${bottomSpacer}px`, padding: 0 }}
                />
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {hoveredCell &&
        !editingKey &&
        (() => {
          const hoveredData =
            course.cells[cellKey(hoveredCell.coId, hoveredCell.poId)];
          if (!hoveredData) return null;
          const showBelow = hoveredCell.top < 140;
          const clampedLeft = Math.max(
            12,
            Math.min(
              typeof window !== "undefined" ? window.innerWidth - 260 : 800,
              hoveredCell.left + hoveredCell.width / 2 - 120
            )
          );
          return (
            <div
              role="tooltip"
              className={styles.hoverPopover}
              style={{
                left: `${clampedLeft}px`,
                ...(showBelow
                  ? { top: `${hoveredCell.bottom + 8}px` }
                  : {
                      bottom: `${(typeof window !== "undefined" ? window.innerHeight : 900) - hoveredCell.top + 8}px`,
                    }),
              }}
            >
              <span className={styles.hoverTitle}>
                Suggested: {displayValue(hoveredData.ai_value)}
              </span>
              <span className={styles.hoverBody}>{hoveredData.rationale}</span>
            </div>
          );
        })()}
    </div>
  );
}
