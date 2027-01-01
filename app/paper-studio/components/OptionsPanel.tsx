"use client";

import { useEffect, useRef, useState } from "react";
import type { ChangeEvent } from "react";
import Button from "../../components/Button";
import * as api from "../api";
import type { CourseVersion, JustificationCard, Paper, QuestionOption } from "../types";
import { BLOOMS_NAMES, slotLabels } from "../types";
import { ErrorNote, SelectField, TextAreaField } from "./fields";
import styles from "./OptionsPanel.module.css";

type CardState = "loading" | "ready" | "failed";
type DiagramMode = "describe" | "upload";

interface PanelOption extends QuestionOption {
  cardState: CardState;
  card: JustificationCard | null;
}

interface CoMemoryEntry {
  options: PanelOption[];
  rejected: string[];
  level: number;
}

interface OptionsPanelProps {
  course: CourseVersion;
  paper: Paper;
  selectedCoId: string | null;
  landscape?: boolean;
  onAdd: (qid: string, option: QuestionOption) => Promise<void>;
  onReturnToOverview?: () => void;
}

const SOURCE_LABELS: Record<QuestionOption["source"], string> = {
  new: "New question",
  modified: "Modified from the bank",
  bank: "Bank question",
  uploaded: "Uploaded",
};

export default function OptionsPanel({
  course,
  paper,
  selectedCoId,
  landscape = false,
  onAdd,
  onReturnToOverview,
}: OptionsPanelProps) {
  const coOutcome = course.outcomes.find((o) => o.co_id === selectedCoId);
  const coLevel = coOutcome?.blooms_level ?? 3;

  // Per-CO memory so collapsing back on Accept or Reject preserves unrejected options & rejected history
  const coMemoryRef = useRef<Map<string, CoMemoryEntry>>(new Map());
  const activeCoRef = useRef<string | null>(null);

  const [level, setLevel] = useState<number>(coLevel);
  const [options, setOptions] = useState<PanelOption[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [targetQid, setTargetQid] = useState<string>("");
  const [editingId, setEditingId] = useState<string | null>(null);

  // Diagram Question Studio state ("Describe to create diagram" + "Upload complex diagram & assign solvable values")
  const [showDiagramBox, setShowDiagramBox] = useState(false);
  const [diagramMode, setDiagramMode] = useState<DiagramMode>("describe");
  const [diagramPrompt, setDiagramPrompt] = useState("");
  const [uploadedDiagramUrl, setUploadedDiagramUrl] = useState<string | null>(null);
  const [uploadedDiagramName, setUploadedDiagramName] = useState<string>("");
  const [diagramBusy, setDiagramBusy] = useState(false);

  const rejectedRef = useRef<string[]>([]);
  const generationRef = useRef(0);

  // Sync active CO state from per-CO cache whenever selectedCoId changes
  useEffect(() => {
    if (!selectedCoId) {
      activeCoRef.current = null;
      return;
    }
    if (activeCoRef.current === selectedCoId) return;
    activeCoRef.current = selectedCoId;
    const saved = coMemoryRef.current.get(selectedCoId);
    const defaultLvl =
      course.outcomes.find((o) => o.co_id === selectedCoId)?.blooms_level ?? 3;
    setError(null);
    setEditingId(null);
    if (saved) {
      setOptions(saved.options);
      setLevel(saved.level);
      rejectedRef.current = saved.rejected;
    } else {
      setOptions([]);
      setLevel(defaultLvl);
      rejectedRef.current = [];
    }
  }, [selectedCoId, course.outcomes]);

  // Keep per-CO cache updated whenever options or level change
  useEffect(() => {
    if (!selectedCoId) return;
    coMemoryRef.current.set(selectedCoId, {
      options,
      rejected: rejectedRef.current,
      level,
    });
  }, [selectedCoId, options, level]);

  const labels = slotLabels(paper.sections);
  const slotIds = Object.keys(paper.questions);
  const emptySlots = slotIds.filter((qid) => paper.questions[qid].text === null);
  const target = targetQid || emptySlots[0] || slotIds[0] || "";
  const targetMarks = target ? paper.questions[target].marks : 0;
  const replacing = target ? paper.questions[target].text !== null : false;

  const fetchCard = async (coForCall: string, optionId: string, generation: number) => {
    try {
      const card = await api.getCard(optionId);
      if (generationRef.current !== generation) return;
      setOptions((prev) => {
        const next = prev.map((o) =>
          o.option_id === optionId ? { ...o, card, cardState: "ready" as const } : o,
        );
        const entry = coMemoryRef.current.get(coForCall);
        if (entry) coMemoryRef.current.set(coForCall, { ...entry, options: next });
        return next;
      });
    } catch {
      if (generationRef.current !== generation) return;
      setOptions((prev) =>
        prev.map((o) => (o.option_id === optionId ? { ...o, cardState: "failed" } : o)),
      );
    }
  };

  const generate = async () => {
    if (!selectedCoId || !target) return;
    const coForCall = selectedCoId;
    setLoading(true);
    setError(null);
    generationRef.current += 1;
    const generation = generationRef.current;
    try {
      const fresh = await api.requestOptions(coForCall, targetMarks, rejectedRef.current, level);
      if (generationRef.current !== generation) return;
      const mapped: PanelOption[] = fresh.map((o) => ({
        ...o,
        cardState: o.card ? ("ready" as const) : ("loading" as const),
      }));
      setOptions(mapped);
      coMemoryRef.current.set(coForCall, {
        options: mapped,
        rejected: rejectedRef.current,
        level,
      });
      // Fetch cards cooperatively one-by-one so interactive diagram/assistant clicks
      // never queue behind 5 simultaneous background card calls on single-CPU devices.
      void (async () => {
        for (const option of fresh) {
          if (generationRef.current !== generation) break;
          if (!option.card) {
            await fetchCard(coForCall, option.option_id, generation);
          }
        }
      })();
    } catch (err) {
      if (generationRef.current !== generation) return;
      setOptions([]);
      setError(err instanceof Error ? err.message : "The options could not be fetched.");
    } finally {
      if (generationRef.current === generation) setLoading(false);
    }
  };

  const handleDiagramUploadFile = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (file.size > 4 * 1024 * 1024) {
      setError("Please choose an image smaller than 4 MB.");
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result === "string") {
        setUploadedDiagramUrl(reader.result);
        setUploadedDiagramName(file.name);
        setError(null);
      }
    };
    reader.readAsDataURL(file);
  };

  const generateDiagramOption = async () => {
    if (!selectedCoId || !target) return;
    if (diagramPrompt.trim().length < 4) {
      setError(
        diagramMode === "describe"
          ? "Describe the diagram and its values (e.g., 6m beam with 24 kN load at 2m)."
          : "Describe which parameters and solvable values the model should assign to your uploaded diagram.",
      );
      return;
    }
    if (diagramMode === "upload" && !uploadedDiagramUrl) {
      setError("Upload a PNG, JPG, or WEBP diagram image first.");
      return;
    }
    setDiagramBusy(true);
    setError(null);
    const coForCall = selectedCoId;
    try {
      const created = await api.requestDiagramQuestion({
        coId: coForCall,
        marks: targetMarks,
        bloomsLevel: level,
        mode: diagramMode,
        description: diagramPrompt.trim(),
        uploadedImageDataUrl: diagramMode === "upload" ? uploadedDiagramUrl : null,
      });
      const panelOpt: PanelOption = {
        ...created,
        cardState: created.card ? "ready" : "loading",
      };
      setOptions((prev) => {
        const next = [panelOpt, ...prev];
        coMemoryRef.current.set(coForCall, {
          options: next,
          rejected: rejectedRef.current,
          level,
        });
        return next;
      });
      setShowDiagramBox(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not generate the diagram question.");
    } finally {
      setDiagramBusy(false);
    }
  };

  const reject = (option: PanelOption) => {
    rejectedRef.current = [...rejectedRef.current, option.text];
    const remaining = options.filter((o) => o.option_id !== option.option_id);
    setOptions(remaining);
    if (selectedCoId) {
      coMemoryRef.current.set(selectedCoId, {
        options: remaining,
        rejected: rejectedRef.current,
        level,
      });
    }
    // Transition back to original right-rail position and expand all COs
    onReturnToOverview?.();
  };

  const add = async (option: PanelOption) => {
    await onAdd(target, option);
    const remaining = options.filter((o) => o.option_id !== option.option_id);
    setOptions(remaining);
    if (selectedCoId) {
      coMemoryRef.current.set(selectedCoId, {
        options: remaining,
        rejected: rejectedRef.current,
        level,
      });
    }
    const nextEmpty = emptySlots.find(
      (qid) => qid !== target && paper.questions[qid].marks === option.marks,
    );
    setTargetQid(nextEmpty ?? target);
    // Transition back to original right-rail position and expand all COs
    onReturnToOverview?.();
  };

  if (!selectedCoId) {
    return (
      <section className={styles.panel} aria-label="Question options">
        <h2 className="type-title-lg">Question options</h2>
        <p className={styles.empty}>
          Click any highlighted <strong>CO button</strong> in the coverage table to focus it and
          open the landscape question &amp; diagram generator below it.
        </p>
      </section>
    );
  }

  return (
    <section
      className={landscape ? `${styles.panel} ${styles.panelLandscape}` : styles.panel}
      aria-label="Question options"
    >
      <div className={styles.headRow}>
        <div>
          <h2 className="type-title-lg">Options for {selectedCoId}</h2>
          {coOutcome && <p className={styles.coSubtitle}>{coOutcome.statement}</p>}
        </div>
        <span className={styles.coLine}>
          Each option includes a justification, marking scheme &amp; model answer.
        </span>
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
        <Button onClick={generate} disabled={loading || diagramBusy}>
          {loading
            ? "Getting options…"
            : options.length > 0
              ? "Regenerate"
              : "Generate questions"}
        </Button>
        <Button
          variant="secondary"
          className={styles.flipBtn}
          onClick={() => setShowDiagramBox((prev) => !prev)}
          disabled={loading || diagramBusy}
        >
          {showDiagramBox ? "Close diagram studio" : "+ Diagram question"}
        </Button>
      </div>

      {showDiagramBox && (
        <div className={styles.diagramStudio}>
          <div className={styles.diagramModeBar} role="tablist" aria-label="Diagram input mode">
            <button
              type="button"
              role="tab"
              aria-selected={diagramMode === "describe"}
              className={
                diagramMode === "describe" ? styles.diagramTabActive : styles.diagramTab
              }
              onClick={() => setDiagramMode("describe")}
            >
              1. Describe diagram &amp; values (Auto-draw)
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={diagramMode === "upload"}
              className={
                diagramMode === "upload" ? styles.diagramTabActive : styles.diagramTab
              }
              onClick={() => setDiagramMode("upload")}
            >
              2. Upload complex diagram &amp; assign solvable values
            </button>
          </div>

          {diagramMode === "upload" && (
            <div className={styles.uploadRow}>
              <label className={styles.fileLabel}>
                <span>Choose diagram image (PNG / JPG / WEBP)</span>
                <input
                  type="file"
                  accept="image/png,image/jpeg,image/webp"
                  onChange={handleDiagramUploadFile}
                  className={styles.fileInput}
                />
              </label>
              {uploadedDiagramUrl && (
                <div className={styles.uploadThumbWrap}>
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={uploadedDiagramUrl}
                    alt={uploadedDiagramName || "Uploaded diagram preview"}
                    className={styles.uploadThumb}
                  />
                  <span className={styles.uploadFileName}>{uploadedDiagramName}</span>
                </div>
              )}
            </div>
          )}

          <TextAreaField
            label={
              diagramMode === "describe"
                ? "Describe the diagram, given values, and what students must calculate"
                : "Tell the model what solvable parameters & question to assign to your uploaded figure"
            }
            rows={2}
            value={diagramPrompt}
            onChange={(e) => setDiagramPrompt(e.target.value)}
            placeholder={
              diagramMode === "describe"
                ? "e.g., Simply supported 6m beam AB, hinge at A, roller at B, 24 kN point load at 2m from A. Calculate support reactions at A and B."
                : "e.g., Assign solvable values for block weight W, incline angle theta, and friction mu so block is on verge of upward motion; ask students to find pull force P."
            }
          />

          <div className={styles.diagramStudioActions}>
            <Button onClick={generateDiagramOption} disabled={diagramBusy}>
              {diagramBusy
                ? diagramMode === "describe"
                  ? "Drawing diagram & verifying math…"
                  : "Assigning solvable values…"
                : diagramMode === "describe"
                  ? "Create diagram & solvable question"
                  : "Assign solvable values to diagram"}
            </Button>
            <span className={styles.solverHint}>
              Python SymPy verifies every assigned equation is solvable before displaying.
            </span>
          </div>
        </div>
      )}

      {error && <ErrorNote message={error} />}
      {loading && options.length === 0 && (
        <p className={styles.pending}>Finding bank questions and writing new ones…</p>
      )}

      <ul className={landscape ? `${styles.list} ${styles.listLandscape}` : styles.list}>
        {options.map((option) => (
          <li
            key={option.option_id}
            className={landscape ? `${styles.option} ${styles.optionLandscape}` : styles.option}
          >
            <div className={styles.optionMainPane}>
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
                <p className={styles.questionLead}>{option.text}</p>
              )}

              {option.image_data_url && (
                <figure className={styles.diagramPreviewBox}>
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={option.image_data_url}
                    alt="Question technical diagram"
                    className={styles.diagramImg}
                  />
                  {option.solver_summary && (
                    <figcaption className={styles.solverBadge}>
                      ✓ {option.solver_summary}
                    </figcaption>
                  )}
                </figure>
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

              <div className={styles.optionActions}>
                <Button
                  className={`${styles.smallAction} ${styles.flipBtnDark}`}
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
                  className={`${styles.smallAction} ${styles.flipBtn}`}
                  onClick={() =>
                    setEditingId(editingId === option.option_id ? null : option.option_id)
                  }
                >
                  {editingId === option.option_id ? "Done editing" : "Edit"}
                </Button>
                <Button
                  variant="tertiary"
                  className={`${styles.smallAction} ${styles.flipBtn}`}
                  onClick={() => reject(option)}
                >
                  Reject
                </Button>
              </div>
            </div>

            <div className={landscape ? styles.cardBlockLandscape : styles.cardBlock}>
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
                        {point.point} —{" "}
                        <strong>
                          {point.marks} {point.marks === 1 ? "mark" : "marks"}
                        </strong>
                      </li>
                    ))}
                  </ul>
                  <span className={styles.cardTitle}>Model answer</span>
                  <p className={styles.cardText}>{option.card.model_answer}</p>
                </>
              )}
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}
