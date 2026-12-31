"use client";

import { useRef, useState } from "react";
import Button from "../../components/Button";
import * as api from "../api";
import type { CourseVersion, JustificationCard, Paper, QuestionOption } from "../types";
import { BLOOMS_NAMES, slotLabels } from "../types";
import { ErrorNote, SelectField, TextAreaField } from "./fields";
import styles from "./OptionsPanel.module.css";

type CardState = "loading" | "ready" | "failed";

interface PanelOption extends QuestionOption {
  cardState: CardState;
  card: JustificationCard | null;
}

interface OptionsPanelProps {
  course: CourseVersion;
  paper: Paper;
  selectedCoId: string | null;
  onAdd: (qid: string, option: QuestionOption) => Promise<void>;
}

const SOURCE_LABELS: Record<QuestionOption["source"], string> = {
  new: "New question",
  modified: "Modified from the bank",
  bank: "Bank question",
  uploaded: "Uploaded",
};

export default function OptionsPanel({ course, paper, selectedCoId, onAdd }: OptionsPanelProps) {
  // CO and Bloom's level are independent: start at the CO's own level, but the
  // teacher can ask for any level (the panel remounts when the CO changes).
  const coLevel = course.outcomes.find((o) => o.co_id === selectedCoId)?.blooms_level ?? 3;
  const [level, setLevel] = useState<number>(coLevel);
  const [options, setOptions] = useState<PanelOption[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [targetQid, setTargetQid] = useState<string>("");
  const [editingId, setEditingId] = useState<string | null>(null);
  const rejectedRef = useRef<string[]>([]);
  const generationRef = useRef(0);

  const labels = slotLabels(paper.sections);
  const slotIds = Object.keys(paper.questions);
  const emptySlots = slotIds.filter((qid) => paper.questions[qid].text === null);
  const target = targetQid || emptySlots[0] || slotIds[0] || "";
  const targetMarks = target ? paper.questions[target].marks : 0;
  const replacing = target ? paper.questions[target].text !== null : false;

  const fetchCard = (optionId: string, generation: number) => {
    api
      .getCard(optionId)
      .then((card) => {
        if (generationRef.current !== generation) return;
        setOptions((prev) =>
          prev.map((o) =>
            o.option_id === optionId ? { ...o, card, cardState: "ready" } : o,
          ),
        );
      })
      .catch(() => {
        if (generationRef.current !== generation) return;
        setOptions((prev) =>
          prev.map((o) => (o.option_id === optionId ? { ...o, cardState: "failed" } : o)),
        );
      });
  };

  const generate = async () => {
    if (!selectedCoId || !target) return;
    setLoading(true);
    setError(null);
    generationRef.current += 1;
    const generation = generationRef.current;
    try {
      const fresh = await api.requestOptions(selectedCoId, targetMarks, rejectedRef.current, level);
      if (generationRef.current !== generation) return;
      setOptions(
        fresh.map((o) => ({
          ...o,
          cardState: o.card ? ("ready" as const) : ("loading" as const),
        })),
      );
      for (const option of fresh) {
        if (!option.card) fetchCard(option.option_id, generation);
      }
    } catch (err) {
      if (generationRef.current !== generation) return;
      setOptions([]);
      setError(err instanceof Error ? err.message : "The options could not be fetched.");
    } finally {
      if (generationRef.current === generation) setLoading(false);
    }
  };

  const reject = (option: PanelOption) => {
    rejectedRef.current = [...rejectedRef.current, option.text];
    setOptions((prev) => prev.filter((o) => o.option_id !== option.option_id));
  };

  const add = async (option: PanelOption) => {
    await onAdd(target, option);
    setOptions((prev) => prev.filter((o) => o.option_id !== option.option_id));
    // Stay on slots with the same marks, so the next option cannot change the pattern.
    const nextEmpty = emptySlots.find(
      (qid) => qid !== target && paper.questions[qid].marks === option.marks,
    );
    setTargetQid(nextEmpty ?? target);
  };

  if (!selectedCoId) {
    return (
      <section className={styles.panel} aria-label="Question options">
        <h2 className="type-title-lg">Question options</h2>
        <p className={styles.empty}>
          Select a CO in the coverage table, flagged ones first, to get questions for it.
        </p>
      </section>
    );
  }

  return (
    <section className={styles.panel} aria-label="Question options">
      <div className={styles.headRow}>
        <h2 className="type-title-lg">Options for {selectedCoId}</h2>
        <span className={styles.coLine}>Each option comes with a reason and marking scheme.</span>
      </div>
      <div className={styles.controls}>
        <SelectField
          label={replacing ? "Replace question" : "Add to slot"}
          value={target}
          onChange={(e) => setTargetQid(e.target.value)}
        >
          {slotIds.map((qid) => (
            <option key={qid} value={qid}>
              {labels[qid] ?? qid} · {paper.questions[qid].marks} marks
              {paper.questions[qid].text === null ? " · empty" : ""}
            </option>
          ))}
        </SelectField>
        <SelectField
          label="Bloom's level"
          value={level}
          onChange={(e) => setLevel(Number(e.target.value))}
        >
          {[1, 2, 3, 4, 5, 6].map((l) => (
            <option key={l} value={l}>
              L{l} {BLOOMS_NAMES[l]}
              {l === coLevel ? " (CO's level)" : ""}
            </option>
          ))}
        </SelectField>
        <Button onClick={generate} disabled={loading}>
          {loading
            ? "Getting options…"
            : options.length > 0
              ? "Regenerate"
              : "Generate questions"}
        </Button>
      </div>

      {error && <ErrorNote message={error} />}
      {loading && options.length === 0 && (
        <p className={styles.pending}>Finding bank questions and writing new ones…</p>
      )}

      <ul className={styles.list}>
        {options.map((option) => (
          <li key={option.option_id} className={styles.option}>
            {editingId === option.option_id ? (
              <TextAreaField
                label="Edit the question"
                value={option.text}
                rows={3}
                onChange={(e) =>
                  setOptions((prev) =>
                    prev.map((o) =>
                      o.option_id === option.option_id ? { ...o, text: e.target.value } : o,
                    ),
                  )
                }
              />
            ) : (
              <p className="type-body-md">{option.text}</p>
            )}
            <p className={styles.optionMeta}>
              {SOURCE_LABELS[option.source]} · {option.co_id} · L{option.blooms_level}{" "}
              {BLOOMS_NAMES[option.blooms_level]} · {option.marks} marks
              {option.written_by === "gemini" && " · Written by Gemini"}
              {option.warnings.map((w) => (
                <span key={w} className={styles.warning}>
                  {" "}
                  · {w}
                </span>
              ))}
            </p>

            <div className={styles.cardBlock}>
              {option.cardState === "loading" && (
                <p className={styles.pending}>Writing the reason and marking scheme…</p>
              )}
              {option.cardState === "failed" && (
                <p className={styles.warning}>
                  The reason could not be written. Regenerate to try again.
                </p>
              )}
              {option.cardState === "ready" && option.card && (
                <>
                  <span className={styles.cardTitle}>Why it tests {option.co_id}</span>
                  <p className={styles.cardText}>{option.card.reason}</p>
                  <span className={styles.cardTitle}>Marking scheme</span>
                  <ul className={styles.scheme}>
                    {option.card.marking_scheme.map((point) => (
                      <li key={point.point} className={`${styles.cardText} tabular-nums`}>
                        {point.point} — {point.marks} marks
                      </li>
                    ))}
                  </ul>
                  <span className={styles.cardTitle}>Model answer</span>
                  <p className={styles.cardText}>{option.card.model_answer}</p>
                </>
              )}
            </div>

            <div className={styles.optionActions}>
              <Button
                className={styles.smallAction}
                disabled={option.cardState !== "ready" || option.marks !== targetMarks}
                onClick={() => add(option)}
              >
                {option.cardState !== "ready"
                  ? "Waiting for the reason…"
                  : option.marks !== targetMarks
                    ? `Pick a ${option.marks}-mark slot`
                    : replacing
                      ? `Replace ${labels[target] ?? target}`
                      : `Add as ${labels[target] ?? target}`}
              </Button>
              <Button
                variant="secondary"
                className={styles.smallAction}
                onClick={() =>
                  setEditingId(editingId === option.option_id ? null : option.option_id)
                }
              >
                {editingId === option.option_id ? "Done editing" : "Edit"}
              </Button>
              <Button
                variant="tertiary"
                className={styles.smallAction}
                onClick={() => reject(option)}
              >
                Reject
              </Button>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}
