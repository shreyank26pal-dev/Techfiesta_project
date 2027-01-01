"use client";

import { useState } from "react";
import Button from "../../components/Button";
import type {
  AcceptedFlag,
  CoCoverage,
  CourseVersion,
  CoverageReportData,
  FlagKind,
} from "../types";
import { BLOOMS_NAMES, FLAG_LABELS, SEVERE_FLAGS } from "../types";
import { FLAG_REASONS, OTHER_REASON, REASON_LABELS } from "../flagReasons";
import { ErrorNote, TextField } from "./fields";
import styles from "./CoverageReport.module.css";

interface CoverageReportProps {
  course: CourseVersion;
  coverage: CoverageReportData;
  acceptedFlags: AcceptedFlag[];
  selectedCoId: string | null;
  onSelectCo: (coId: string | null) => void;
  onAcceptFlag: (flag: AcceptedFlag) => Promise<void>;
  onUnacceptFlag: (coId: string, flag: FlagKind) => Promise<void>;
}

function flagsSort(a: CoCoverage, b: CoCoverage): number {
  return Number(b.flags.length > 0) - Number(a.flags.length > 0);
}

export default function CoverageReport({
  course,
  coverage,
  acceptedFlags,
  selectedCoId,
  onSelectCo,
  onAcceptFlag,
  onUnacceptFlag,
}: CoverageReportProps) {
  const [accepting, setAccepting] = useState<{ co_id: string; flag: FlagKind } | null>(null);
  const [reason, setReason] = useState("");
  const [typing, setTyping] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const isAccepted = (coId: string, flag: FlagKind) =>
    acceptedFlags.some((f) => f.co_id === coId && f.flag === flag);

  const rows = [...coverage.cos].sort(flagsSort);
  const hasSelection = selectedCoId !== null;

  const openAccept = (coId: string, flag: FlagKind) => {
    setAccepting({ co_id: coId, flag });
    setReason("");
    setTyping(false);
    setError(null);
  };

  const toggleCo = (coId: string) => {
    onSelectCo(selectedCoId === coId ? null : coId);
  };

  const saveReason = async (code: string, text: string) => {
    if (!accepting || saving) return;
    if (!text.trim()) {
      setError("Type a reason, or pick one of the options.");
      return;
    }
    setSaving(true);
    try {
      await onAcceptFlag({ ...accepting, reason: text.trim(), reason_code: code });
    } catch (err) {
      setError(err instanceof Error ? err.message : "The flag could not be accepted.");
      return;
    } finally {
      setSaving(false);
    }
    setTyping(false);
    setAccepting(null);
    setReason("");
    setError(null);
  };

  return (
    <section className={styles.wrap} aria-label="Coverage report">
      <div className={styles.headRow}>
        <div className={styles.headTitleGroup}>
          <h2 className="type-title-lg">Coverage</h2>
          {hasSelection && (
            <button
              type="button"
              className={styles.showAllBtn}
              onClick={() => onSelectCo(null)}
            >
              ← Show all COs ({rows.length})
            </button>
          )}
        </div>
        <span className={`tabular-nums ${styles.printed}`}>
          {hasSelection
            ? `Focused on ${selectedCoId} · Accept or reject a question below to expand all COs.`
            : `Printed marks ${coverage.printed_marks}. Click any highlighted CO button to generate questions.`}
        </span>
      </div>

      <div className={styles.tableCard}>
        <table className={styles.table}>
          <thead className="aurora-top">
            <tr>
              <th scope="col">Course outcome</th>
              <th scope="col">Questions</th>
              <th scope="col">Marks</th>
              <th scope="col">Share</th>
              <th scope="col">Bloom&apos;s</th>
              <th scope="col">Lowest a student gets</th>
              <th scope="col" className={styles.flagsCol}>
                Flags
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => {
              const outcome = course.outcomes.find((co) => co.co_id === row.co_id);
              const selected = selectedCoId === row.co_id;
              const collapsed = hasSelection && !selected;

              return (
                <tr
                  key={row.co_id}
                  className={[
                    styles.rowSelectable,
                    selected ? styles.rowSelected : "",
                    collapsed ? styles.rowCollapsed : "",
                  ]
                    .filter(Boolean)
                    .join(" ")}
                  onClick={() => {
                    if (!collapsed) toggleCo(row.co_id);
                  }}
                  aria-selected={selected}
                  aria-hidden={collapsed || undefined}
                >
                  <td>
                    <div className={styles.cellCollapse}>
                      <button
                        type="button"
                        className={
                          selected
                            ? `${styles.coButton} ${styles.coButtonActive}`
                            : styles.coButton
                        }
                        tabIndex={collapsed ? -1 : 0}
                        onClick={(e) => {
                          e.stopPropagation();
                          toggleCo(row.co_id);
                        }}
                      >
                        <span className={styles.coPillRow}>
                          <span className={styles.coBadge}>{row.co_id}</span>
                          <span className={styles.coHint}>
                            {selected ? "Selected · Click to collapse" : "Select CO →"}
                          </span>
                        </span>
                        <span className={styles.coStatement}>{outcome?.statement}</span>
                      </button>
                    </div>
                  </td>
                  <td>
                    <div className={styles.cellCollapse}>
                      {row.question_ids.length > 0 ? row.question_ids.join(", ") : "none"}
                    </div>
                  </td>
                  <td className="tabular-nums">
                    <div className={styles.cellCollapse}>{row.marks}</div>
                  </td>
                  <td className="tabular-nums">
                    <div className={styles.cellCollapse}>{Math.round(row.share * 100)}%</div>
                  </td>
                  <td>
                    <div className={styles.cellCollapse}>
                      {row.blooms_levels.map((l) => BLOOMS_NAMES[l]).join(", ") || "—"}
                    </div>
                  </td>
                  <td className="tabular-nums">
                    <div className={styles.cellCollapse}>{row.lowest_marks}</div>
                  </td>
                  <td onClick={(e) => e.stopPropagation()}>
                    <div className={styles.cellCollapse}>
                      {row.flags.length === 0 && <span className={styles.flagMild}>None</span>}
                      {row.flags.map((flag) => {
                        const severe = SEVERE_FLAGS.includes(flag.flag);
                        const accepted = isAccepted(row.co_id, flag.flag);
                        return (
                          <p key={flag.flag} className={styles.flagLine}>
                            <span
                              className={severe && !accepted ? styles.flagSevere : styles.flagMild}
                            >
                              {FLAG_LABELS[flag.flag]}
                            </span>
                            {flag.flag === "skippable" && flag.example_questions && (
                              <span className={styles.example}>
                                {" "}
                                — picking {flag.example_questions.join(" and ")} skips {row.co_id}
                              </span>
                            )}
                            {accepted ? (
                              <span className={styles.acceptedNote}>
                                {" "}
                                · accepted:{" "}
                                {acceptedFlags.find(
                                  (f) => f.co_id === row.co_id && f.flag === flag.flag,
                                )?.reason || "no reason given"}{" "}
                                <Button
                                  variant="tertiary"
                                  className={styles.smallAction}
                                  onClick={() => onUnacceptFlag(row.co_id, flag.flag)}
                                >
                                  Undo
                                </Button>
                              </span>
                            ) : (
                              <>
                                {" "}
                                <Button
                                  variant="secondary"
                                  className={`${styles.smallAction} ${styles.acceptBtn}`}
                                  onClick={() => openAccept(row.co_id, flag.flag)}
                                >
                                  Accept
                                </Button>
                              </>
                            )}
                          </p>
                        );
                      })}
                      {accepting?.co_id === row.co_id && (
                        <div
                          className={styles.acceptForm}
                          role="group"
                          aria-label={`Reason to accept ${FLAG_LABELS[accepting.flag]}`}
                          ref={(el) => el?.scrollIntoView({ block: "nearest", inline: "nearest" })}
                        >
                          <span className={styles.acceptTitle}>
                            Why accept {FLAG_LABELS[accepting.flag]}?
                          </span>
                          <div className={styles.reasonChips}>
                            {FLAG_REASONS[accepting.flag].map((code) => (
                              <button
                                key={code}
                                type="button"
                                className={styles.reasonChip}
                                disabled={saving}
                                onClick={() => saveReason(code, REASON_LABELS[code])}
                              >
                                {REASON_LABELS[code]}
                              </button>
                            ))}
                            <button
                              type="button"
                              className={
                                typing
                                  ? `${styles.reasonChip} ${styles.reasonChipOn}`
                                  : styles.reasonChip
                              }
                              aria-pressed={typing}
                              disabled={saving}
                              onClick={() => {
                                setTyping(true);
                                setError(null);
                              }}
                            >
                              Other…
                            </button>
                          </div>
                          {typing && (
                            <div className={styles.otherRow}>
                              <TextField
                                className={styles.acceptField}
                                label="Your reason"
                                autoFocus
                                value={reason}
                                onChange={(e) => {
                                  setReason(e.target.value);
                                  setError(null);
                                }}
                                onKeyDown={(e) => {
                                  if (e.key === "Enter") saveReason(OTHER_REASON, reason);
                                }}
                                placeholder="Covered in the mini project"
                              />
                              <Button
                                className={styles.smallAction}
                                disabled={saving}
                                onClick={() => saveReason(OTHER_REASON, reason)}
                              >
                                Save
                              </Button>
                            </div>
                          )}
                          <Button
                            variant="tertiary"
                            className={styles.smallAction}
                            onClick={() => {
                              setAccepting(null);
                              setTyping(false);
                              setError(null);
                            }}
                          >
                            Cancel
                          </Button>
                        </div>
                      )}
                      {accepting?.co_id === row.co_id && error && (
                        <ErrorNote message={error} className={styles.acceptError} />
                      )}
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </section>
  );
}
