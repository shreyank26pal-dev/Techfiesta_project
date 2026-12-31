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
import { ErrorNote, TextField } from "./fields";
import styles from "./CoverageReport.module.css";

interface CoverageReportProps {
  course: CourseVersion;
  coverage: CoverageReportData;
  acceptedFlags: AcceptedFlag[];
  selectedCoId: string | null;
  onSelectCo: (coId: string) => void;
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
  const [error, setError] = useState<string | null>(null);

  const isAccepted = (coId: string, flag: FlagKind) =>
    acceptedFlags.some((f) => f.co_id === coId && f.flag === flag);

  const rows = [...coverage.cos].sort(flagsSort);

  const submitAccept = async () => {
    if (!accepting) return;
    if (!reason.trim()) {
      setError("Give a reason for accepting this flag.");
      return;
    }
    try {
      await onAcceptFlag({ ...accepting, reason });
    } catch (err) {
      setError(err instanceof Error ? err.message : "The flag could not be accepted.");
      return;
    }
    setAccepting(null);
    setReason("");
    setError(null);
  };

  return (
    <section className={styles.wrap} aria-label="Coverage report">
      <div className={styles.headRow}>
        <h2 className="type-title-lg">Coverage</h2>
        <span className={`tabular-nums ${styles.printed}`}>
          Printed marks {coverage.printed_marks}. Select a CO to get questions for it.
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
              <th scope="col">Flags</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => {
              const outcome = course.outcomes.find((co) => co.co_id === row.co_id);
              const selected = selectedCoId === row.co_id;
              return (
                <tr
                  key={row.co_id}
                  className={
                    selected
                      ? `${styles.rowSelectable} ${styles.rowSelected}`
                      : styles.rowSelectable
                  }
                  onClick={() => onSelectCo(row.co_id)}
                  aria-selected={selected}
                >
                  <td>
                    <button
                      type="button"
                      className={styles.coButton}
                      onClick={() => onSelectCo(row.co_id)}
                    >
                      {row.co_id}
                      <span className={styles.coStatement}>{outcome?.statement}</span>
                    </button>
                  </td>
                  <td>{row.question_ids.length > 0 ? row.question_ids.join(", ") : "none"}</td>
                  <td className="tabular-nums">{row.marks}</td>
                  <td className="tabular-nums">{Math.round(row.share * 100)}%</td>
                  <td>{row.blooms_levels.map((l) => BLOOMS_NAMES[l]).join(", ") || "—"}</td>
                  <td className="tabular-nums">{row.lowest_marks}</td>
                  <td onClick={(e) => e.stopPropagation()}>
                    {row.flags.length === 0 && <span className={styles.flagMild}>None</span>}
                    {row.flags.map((flag) => {
                      const severe = SEVERE_FLAGS.includes(flag.flag);
                      const accepted = isAccepted(row.co_id, flag.flag);
                      return (
                        <p key={flag.flag} className={styles.flagLine}>
                          <span className={severe && !accepted ? styles.flagSevere : styles.flagMild}>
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
                                onClick={() => {
                                  setAccepting({ co_id: row.co_id, flag: flag.flag });
                                  setReason("");
                                  setError(null);
                                }}
                              >
                                Accept
                              </Button>
                            </>
                          )}
                        </p>
                      );
                    })}
                    {accepting?.co_id === row.co_id && (
                      <span
                        className={styles.acceptForm}
                        ref={(el) => el?.scrollIntoView({ block: "nearest", inline: "nearest" })}
                      >
                        <TextField
                          className={styles.acceptField}
                          label={`Reason to accept ${FLAG_LABELS[accepting.flag]}`}
                          autoFocus
                          value={reason}
                          onChange={(e) => {
                            setReason(e.target.value);
                            setError(null);
                          }}
                          placeholder="Tested in the lab exam"
                        />
                        <Button className={styles.smallAction} onClick={submitAccept}>
                          Save
                        </Button>
                        <Button
                          variant="tertiary"
                          className={styles.smallAction}
                          onClick={() => {
                            setAccepting(null);
                            setError(null);
                          }}
                        >
                          Cancel
                        </Button>
                      </span>
                    )}
                    {accepting?.co_id === row.co_id && error && (
                      <ErrorNote message={error} className={styles.acceptError} />
                    )}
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
