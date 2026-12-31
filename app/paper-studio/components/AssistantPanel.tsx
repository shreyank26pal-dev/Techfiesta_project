"use client";

/**
 * Question assistant: pick a question from the draft, say what to change in
 * plain words ("make it concise"), see the rewrite, and use it or keep going.
 * Same idea as the CO refine step in feature 1, for one question at a time.
 * Nothing is saved until the teacher clicks "Use this".
 */

import { useState } from "react";
import Button from "../../components/Button";
import * as api from "../api";
import type { AssistResult, AssistTurn, CourseVersion, Paper } from "../types";
import { BLOOMS_NAMES, slotLabels } from "../types";
import { ErrorNote, SelectField, TextAreaField } from "./fields";
import styles from "./AssistantPanel.module.css";

const QUICK_ASKS = [
  "Make it concise",
  "Make it harder",
  "Make it easier",
  "Add a numerical with given data",
  "Split into parts (a) and (b)",
  "Use simpler English",
  "Match the university exam style",
];

interface Turn extends AssistTurn {
  result: AssistResult;
}

interface AssistantPanelProps {
  course: CourseVersion;
  paper: Paper;
  qid: string | null;
  onPickQuestion: (qid: string) => void;
  onUse: (qid: string, text: string) => Promise<void>;
}

export default function AssistantPanel({
  course,
  paper,
  qid,
  onPickQuestion,
  onUse,
}: AssistantPanelProps) {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [ask, setAsk] = useState("");
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const labels = slotLabels(paper.sections);
  const filled = Object.keys(paper.questions).filter((id) => paper.questions[id].text);
  const question = qid ? paper.questions[qid] : undefined;
  const outcome = course.outcomes.find((o) => o.co_id === question?.co_id);
  const working = turns.length > 0 ? turns[turns.length - 1].text : (question?.text ?? "");

  const pick = (id: string) => {
    setTurns([]);
    setAsk("");
    setError(null);
    onPickQuestion(id);
  };

  const send = async (instruction: string) => {
    const text = instruction.trim();
    if (!qid || !question?.text || !text || loading) return;
    setLoading(true);
    setError(null);
    try {
      const result = await api.assistQuestion({
        text: working,
        instruction: text,
        co_id: question.co_id,
        marks: question.marks,
        blooms_level: question.blooms_level,
        history: turns.map(({ instruction: i, text: t }) => ({ instruction: i, text: t })),
      });
      setTurns((prev) => [...prev, { instruction: text, text: result.text, result }]);
      setAsk("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "The assistant could not answer.");
    } finally {
      setLoading(false);
    }
  };

  const use = async () => {
    if (!qid || turns.length === 0) return;
    setSaving(true);
    setError(null);
    try {
      await onUse(qid, working);
      setTurns([]); // the saved version is the new starting point
    } catch (err) {
      setError(err instanceof Error ? err.message : "The question could not be saved.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <section className={styles.panel} aria-label="Question assistant">
      <div className={styles.head}>
        <h2 className="type-title-lg">Question assistant</h2>
        <span className={styles.sub}>
          Say what to change. Nothing is saved until you click Use this.
        </span>
      </div>

      {filled.length === 0 ? (
        <p className={styles.empty}>Add questions to the draft first, then refine them here.</p>
      ) : (
        <>
          <SelectField
            label="Question"
            value={qid ?? ""}
            onChange={(e) => pick(e.target.value)}
          >
            <option value="" disabled>
              Pick a question
            </option>
            {filled.map((id) => (
              <option key={id} value={id}>
                {labels[id] ?? id} · {paper.questions[id].marks} marks
              </option>
            ))}
          </SelectField>

          {question?.text && (
            <>
              <div className={styles.current}>
                <span className={styles.label}>
                  {turns.length > 0 ? "Latest version" : "Current question"}
                </span>
                <p className="type-body-md">{working}</p>
                <span className={styles.meta}>
                  {question.co_id}
                  {outcome ? ` · ${outcome.statement}` : ""} · L{question.blooms_level}{" "}
                  {question.blooms_level ? BLOOMS_NAMES[question.blooms_level] : ""} ·{" "}
                  {question.marks} marks
                </span>
              </div>

              <div className={styles.chips} role="group" aria-label="Quick changes">
                {QUICK_ASKS.map((q) => (
                  <button
                    key={q}
                    type="button"
                    className={styles.chip}
                    disabled={loading}
                    onClick={() => send(q)}
                  >
                    {q}
                  </button>
                ))}
              </div>

              <div className={styles.askRow}>
                <TextAreaField
                  className={styles.askField}
                  label="Or type your own"
                  rows={2}
                  value={ask}
                  disabled={loading}
                  placeholder="Make it about round robin with quantum 4"
                  onChange={(e) => setAsk(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" && !e.shiftKey) {
                      e.preventDefault();
                      send(ask);
                    }
                  }}
                />
                <Button onClick={() => send(ask)} disabled={loading || !ask.trim()}>
                  {loading ? "Thinking…" : "Ask"}
                </Button>
              </div>

              {error && <ErrorNote message={error} />}

              {turns.length > 0 && (
                <ol className={styles.turns}>
                  {turns.map((turn, i) => {
                    const latest = i === turns.length - 1;
                    return (
                      <li key={i} className={latest ? `${styles.turn} ${styles.turnLatest}` : styles.turn}>
                        <span className={styles.ask}>You: {turn.instruction}</span>
                        <p className="type-body-md">{turn.text}</p>
                        <span className={styles.meta}>
                          Reads as L{turn.result.suggested_blooms}{" "}
                          {BLOOMS_NAMES[turn.result.suggested_blooms]}
                          {turn.result.written_by === "gemini" ? " · written by Gemini" : ""}
                        </span>
                        {turn.result.warnings.map((w) => (
                          <span key={w} className={styles.warning}>
                            {w}
                          </span>
                        ))}
                      </li>
                    );
                  })}
                </ol>
              )}

              {turns.length > 0 && (
                <div className={styles.actions}>
                  <Button onClick={use} disabled={saving || loading}>
                    {saving ? "Saving…" : `Use this in ${labels[qid!] ?? qid}`}
                  </Button>
                  <Button
                    variant="tertiary"
                    disabled={loading}
                    onClick={() => setTurns((prev) => prev.slice(0, -1))}
                  >
                    Undo last change
                  </Button>
                  <Button variant="tertiary" disabled={loading} onClick={() => setTurns([])}>
                    Start over
                  </Button>
                </div>
              )}
            </>
          )}
        </>
      )}
    </section>
  );
}
