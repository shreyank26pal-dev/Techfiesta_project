"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { SYSTEM_ONE_CRITERIA } from "../lib/systemOneCriteria";
import styles from "./ScoreBreakdown.module.css";

export interface ScoreBreakdownProps {
  score: number;
  criteria?: Record<string, number | null> | null;
  className?: string;
  label?: string;
  children: ReactNode;
}

interface Position {
  x: number;
  y: number;
  placement: "top" | "bottom";
}

export function toneFor(value: number): "error" | "warning" | "clean" {
  if (value > 0.5) return "error";
  if (value >= 0.2) return "warning";
  return "clean";
}

/**
 * Wraps a score readout so hovering (or focusing) it reveals the
 * per-category flaw probability breakdown for the 7 analyzer criteria.
 */
export default function ScoreBreakdown({
  score,
  criteria,
  className,
  label,
  children,
}: ScoreBreakdownProps) {
  const triggerRef = useRef<HTMLSpanElement>(null);
  const [position, setPosition] = useState<Position | null>(null);

  const open = () => {
    const el = triggerRef.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    const width = 292;
    const rawX = rect.left + rect.width / 2;
    const clampedX = Math.max(
      width / 2 + 12,
      Math.min(window.innerWidth - width / 2 - 12, rawX)
    );
    const placeBelow = rect.top < 280;
    setPosition({
      x: clampedX,
      y: placeBelow ? rect.bottom + 10 : rect.top - 10,
      placement: placeBelow ? "bottom" : "top",
    });
  };

  const close = () => setPosition(null);

  useEffect(() => {
    if (!position) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setPosition(null);
    };
    document.addEventListener("keydown", onKeyDown);
    return () => document.removeEventListener("keydown", onKeyDown);
  }, [position]);

  return (
    <>
      <span
        ref={triggerRef}
        className={`${styles.trigger} ${className ?? ""}`}
        tabIndex={0}
        aria-label={label}
        aria-describedby={position ? `score-breakdown-${score}` : undefined}
        onMouseEnter={open}
        onMouseLeave={close}
        onFocus={open}
        onBlur={close}
      >
        {children}
      </span>
      {position &&
        typeof document !== "undefined" &&
        createPortal(
          <div
            id={`score-breakdown-${score}`}
            role="tooltip"
            className={styles.tooltip}
            style={{
              left: `${position.x}px`,
              top: `${position.y}px`,
              transform:
                position.placement === "bottom"
                  ? "translate(-50%, 0)"
                  : "translate(-50%, -100%)",
            }}
          >
            <div className={styles.header}>
              <span className={styles.title}>Score breakdown (7 categories)</span>
              <span className={styles.score}>{score}/100</span>
            </div>
            <ul className={styles.list}>
              {SYSTEM_ONE_CRITERIA.map((criterion) => {
                const raw = criteria?.[criterion.id];
                const value =
                  typeof raw === "number" && !Number.isNaN(raw) ? raw : null;
                if (value === null) {
                  return (
                    <li key={criterion.id} className={styles.row}>
                      <span className={styles.name}>{criterion.name}</span>
                      <span className={`${styles.pct} ${styles.pctMissing}`}>
                        —
                      </span>
                      <span className={styles.barTrack} aria-hidden="true">
                        <span
                          className={`${styles.barFill} ${styles.barClean}`}
                          style={{ width: "0%" }}
                        />
                      </span>
                    </li>
                  );
                }
                const clamped = Math.max(0, Math.min(1, value));
                const pct = Math.round(clamped * 100);
                const tone = toneFor(clamped);
                return (
                  <li key={criterion.id} className={styles.row}>
                    <span className={styles.name}>{criterion.name}</span>
                    <span
                      className={`${styles.pct} ${
                        tone === "error"
                          ? styles.pctError
                          : tone === "warning"
                            ? styles.pctWarning
                            : styles.pctClean
                      }`}
                    >
                      {pct}%
                    </span>
                    <span className={styles.barTrack} aria-hidden="true">
                      <span
                        className={`${styles.barFill} ${
                          tone === "error"
                            ? styles.barError
                            : tone === "warning"
                              ? styles.barWarning
                              : styles.barClean
                        }`}
                        style={{ width: `${pct}%` }}
                      />
                    </span>
                  </li>
                );
              })}
            </ul>
            <p className={styles.footnote}>
              Each value is the likelihood that category applies; lower is
              better. Score = 100 × (1 − RMS of category values).
            </p>
          </div>,
          document.body
        )}
    </>
  );
}
