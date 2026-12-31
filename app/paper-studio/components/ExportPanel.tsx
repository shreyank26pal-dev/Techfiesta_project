"use client";

import { useState } from "react";
import Button from "../../components/Button";
import Card from "../../components/Card";
import * as api from "../api";
import type { CoverageReportData, Paper } from "../types";
import { BLOOMS_NAMES, FLAG_LABELS, SEVERE_FLAGS } from "../types";
import { ErrorNote } from "./fields";
import styles from "./ExportPanel.module.css";

interface ExportPanelProps {
  paper: Paper;
  coverage: CoverageReportData;
  onApprove: () => Promise<void>;
}

export default function ExportPanel({ paper, coverage, onApprove }: ExportPanelProps) {
  const [error, setError] = useState<string | null>(null);
  const [approving, setApproving] = useState(false);

  const bloomsMix = new Map<number, number>();
  for (const q of Object.values(paper.questions)) {
    if (q.text !== null && q.blooms_level !== null) {
      bloomsMix.set(q.blooms_level, (bloomsMix.get(q.blooms_level) ?? 0) + q.marks);
    }
  }

  const openFlags = coverage.cos.flatMap((co) =>
    co.flags
      .filter(
        (f) => !paper.accepted_flags.some((a) => a.co_id === co.co_id && a.flag === f.flag),
      )
      .map((f) => ({ co_id: co.co_id, flag: f.flag })),
  );

  const handleApprove = async () => {
    setApproving(true);
    setError(null);
    try {
      await onApprove();
    } catch (err) {
      setError(err instanceof Error ? err.message : "The paper could not be approved.");
    } finally {
      setApproving(false);
    }
  };

  const downloadJson = async () => {
    const json = await api.exportJson();
    const blob = new Blob([json], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `${paper._id}_question_co_list.json`;
    link.click();
    URL.revokeObjectURL(url);
  };

  const wordUrl = api.wordExportUrl();

  return (
    <section className={styles.wrap} aria-label="Approve and export">
      <h2 className="type-title-lg">Final summary</h2>
      <div className={styles.grid}>
        <Card className={styles.summaryCard}>
          <h3 className="type-title-md">Coverage</h3>
          {coverage.cos.map((co) => (
            <p key={co.co_id} className={`${styles.line} tabular-nums`}>
              {co.co_id}: {co.marks} marks, lowest {co.lowest_marks}
            </p>
          ))}
          <p className={`${styles.line} ${styles.muted} tabular-nums`}>
            Printed marks {coverage.printed_marks}, paper out of {paper.total_marks}
          </p>
        </Card>
        <Card className={styles.summaryCard}>
          <h3 className="type-title-md">Bloom&apos;s mix</h3>
          {[...bloomsMix.entries()]
            .sort((a, b) => a[0] - b[0])
            .map(([level, marks]) => (
              <p key={level} className={`${styles.line} tabular-nums`}>
                L{level} {BLOOMS_NAMES[level]}: {marks} marks
              </p>
            ))}
        </Card>
        <Card className={styles.summaryCard}>
          <h3 className="type-title-md">Flags</h3>
          {openFlags.length === 0 && paper.accepted_flags.length === 0 && (
            <p className={`${styles.line} ${styles.muted}`}>No flags left.</p>
          )}
          {openFlags.map(({ co_id, flag }) => (
            <p
              key={`${co_id}-${flag}`}
              className={
                SEVERE_FLAGS.includes(flag)
                  ? `${styles.line} ${styles.severe}`
                  : `${styles.line} ${styles.muted}`
              }
            >
              {co_id}: {FLAG_LABELS[flag]} — still open
            </p>
          ))}
          {paper.accepted_flags.map((flag) => (
            <p key={`${flag.co_id}-${flag.flag}`} className={`${styles.line} ${styles.muted}`}>
              {flag.co_id}: {FLAG_LABELS[flag.flag]} accepted — {flag.reason || "no reason given"}
            </p>
          ))}
        </Card>
      </div>

      {error && <ErrorNote message={error} />}

      <div className={styles.actions}>
        {paper.status === "final" ? (
          <span className={styles.finalNote}>Approved. This paper is final.</span>
        ) : (
          <Button onClick={handleApprove} disabled={approving || openFlags.length > 0}>
            {approving ? "Approving…" : "Approve paper"}
          </Button>
        )}
        <Button variant="secondary" className={styles.downloadBtn} onClick={downloadJson}>
          Download question-to-CO list
        </Button>
        {wordUrl ? (
          <a href={wordUrl}>
            <Button variant="secondary" className={styles.downloadBtn}>
              Download Word file
            </Button>
          </a>
        ) : (
          <Button variant="secondary" disabled>
            Download Word file
          </Button>
        )}
      </div>
      {openFlags.length > 0 && paper.status !== "final" && (
        <p className={styles.note}>
          Fix or accept the open flags above before approving.
        </p>
      )}
      {!wordUrl && (
        <p className={styles.note}>
          The Word file needs the backend. It becomes available once the real API is connected.
        </p>
      )}
    </section>
  );
}
