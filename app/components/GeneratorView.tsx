"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import ContextBoard, {
  type BoardCard,
  type DraftItem,
} from "./ContextBoard";
import GeneratorWorkbench from "./GeneratorWorkbench";
import {
  analyzeCoDrafts,
  fetchCourseOutcomes,
  generateCoSettingSession,
  uploadObeDocument,
  upsertCourseOutcomes,
  type ApiCourseOutcome,
  type CoSystemOneOutcome,
  type CoSystemOneRegion,
} from "../lib/obeApi";
import type {
  DraftOutcomeInput,
  GeneratorResult,
  Goal,
  SaveItem,
} from "../lib/generatorTypes";
import { sortByCoNumber } from "../lib/outcomeFormat";
import styles from "./GeneratorView.module.css";

export interface GeneratorViewProps {
  courseId: string;
  offline: boolean;
}

const BASE_CARD_ID = "base";

function makeId(prefix: string): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return `${prefix}-${crypto.randomUUID()}`;
  }
  return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

function fileExtension(name: string): string {
  const dot = name.lastIndexOf(".");
  return dot >= 0 ? name.slice(dot + 1).toLowerCase() : "file";
}

export default function GeneratorView({
  courseId,
  offline,
}: GeneratorViewProps) {
  const [cards, setCards] = useState<BoardCard[]>([
    { id: BASE_CARD_ID, kind: "draft", items: [] },
  ]);
  const [savedOutcomes, setSavedOutcomes] = useState<ApiCourseOutcome[]>([]);
  const [savedLoading, setSavedLoading] = useState(true);
  const [result, setResult] = useState<GeneratorResult | null>(null);
  const [mode, setMode] = useState<"idle" | "generate" | "analyze">("idle");
  const [busy, setBusy] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const refreshSaved = useCallback(async () => {
    setSavedLoading(true);
    try {
      const rows = await fetchCourseOutcomes(courseId);
      setSavedOutcomes(sortByCoNumber(rows));
    } catch {
      setSavedOutcomes([]);
    } finally {
      setSavedLoading(false);
    }
  }, [courseId]);

  useEffect(() => {
    void (async () => {
      await refreshSaved();
    })();
  }, [refreshSaved]);

  const draftCard = cards.find((card) => card.kind === "draft");
  const selectedCoCodes = useMemo(() => {
    const set = new Set<string>();
    if (draftCard && draftCard.kind === "draft") {
      for (const item of draftCard.items) {
        if (item.co_code) set.add(item.co_code.toLowerCase());
      }
    }
    return set;
  }, [draftCard]);
  const draftCOs = useMemo<DraftOutcomeInput[]>(() => {
    if (!draftCard || draftCard.kind !== "draft") return [];
    const items = draftCard.items.filter(
      (item) => item.text.trim().length > 0
    );
    const usedCodes = new Set<string>();
    let maxNumber = 0;
    const codes = [
      ...items.map((item) => item.co_code),
      ...savedOutcomes.map((outcome) => outcome.co_code),
    ];
    for (const code of codes) {
      if (!code) continue;
      const normalized = code.toLowerCase();
      if (usedCodes.has(normalized)) continue;
      usedCodes.add(normalized);
      const match = /(\d+)/.exec(normalized);
      const number = match ? Number(match[1]) : 0;
      if (number > maxNumber) maxNumber = number;
    }
    let nextNumber = maxNumber + 1;
    return items.map((item) => {
      if (item.co_code) {
        return { co_code: item.co_code, statement: item.text.trim() };
      }
      const code = `CO${nextNumber}`;
      nextNumber += 1;
      return { co_code: code, statement: item.text.trim() };
    });
  }, [draftCard, savedOutcomes]);

  const notes = useMemo(
    () =>
      cards
        .filter((card) => card.kind === "note")
        .map((card) => (card.kind === "note" ? card.body.trim() : ""))
        .filter((body) => body.length > 0),
    [cards]
  );

  const readyDocs = useMemo(
    () =>
      cards.filter(
        (card): card is Extract<BoardCard, { kind: "document" }> =>
          card.kind === "document" && card.status === "ready" && Boolean(card.docId)
      ),
    [cards]
  );

  const uploading = cards.some(
    (card) => card.kind === "document" && card.status === "uploading"
  );

  const analyzeBase = draftCOs;

  const handleUploadFiles = async (files: File[]) => {
    const uploaded: Array<{ cardId: string; file: File }> = [];
    const newCards: BoardCard[] = files.map((file) => {
      const cardId = makeId("doc");
      uploaded.push({ cardId, file });
      return {
        id: cardId,
        kind: "document",
        filename: file.name,
        ext: fileExtension(file.name),
        status: "uploading",
        preview: "",
      };
    });
    setCards((prev) => [...prev, ...newCards]);

    for (const { cardId, file } of uploaded) {
      try {
        const response = await uploadObeDocument(courseId, file, "AUTO");
        setCards((prev) =>
          prev.map((card) =>
            card.id === cardId && card.kind === "document"
              ? {
                  ...card,
                  status: "ready",
                  docId: response.id,
                  destination: response.target_destination,
                  preview:
                    response.text_preview?.slice(0, 200) ||
                    `Parsed ${response.source_extension.toUpperCase()} document.`,
                }
              : card
          )
        );
      } catch (err) {
        setCards((prev) =>
          prev.map((card) =>
            card.id === cardId && card.kind === "document"
              ? {
                  ...card,
                  status: "error",
                  error:
                    err instanceof Error ? err.message : "Upload failed.",
                }
              : card
          )
        );
      }
    }
  };

  const handleAddNote = () => {
    setCards((prev) => [
      ...prev,
      { id: makeId("note"), kind: "note", body: "" },
    ]);
  };

  const handleAddDraft = () => {
    setCards((prev) =>
      prev.map((card) =>
        card.id === BASE_CARD_ID && card.kind === "draft"
          ? {
              ...card,
              items: [...card.items, { id: makeId("draft"), text: "" }],
            }
          : card
      )
    );
  };

  const handleUpdateDraft = (id: string, items: DraftItem[]) => {
    setCards((prev) =>
      prev.map((card) =>
        card.id === id && card.kind === "draft" ? { ...card, items } : card
      )
    );
  };

  const handleLoadSaved = (
    draftCardId: string,
    selected: Array<{ co_code: string; statement: string }>
  ) => {
    if (selected.length === 0) return;
    setCards((prev) =>
      prev.map((card) => {
        if (card.id !== draftCardId || card.kind !== "draft") return card;
        const seenCodes = new Set<string>();
        for (const item of card.items) {
          if (item.co_code) seenCodes.add(item.co_code.toLowerCase());
        }
        const appended: DraftItem[] = [];
        for (const outcome of selected) {
          const code = outcome.co_code.toLowerCase();
          if (seenCodes.has(code)) continue;
          seenCodes.add(code);
          appended.push({
            id: makeId("draft"),
            text: outcome.statement,
            co_code: outcome.co_code,
            locked: true,
          });
        }
        return {
          ...card,
          sourceLabel: "Saved",
          items: [...card.items, ...appended],
        };
      })
    );
  };

  const runAction = async (
    targetGoal: Goal,
    overrideBase?: DraftOutcomeInput[]
  ) => {
    setBusy(true);
    setError(null);
    setNotice(null);
    setResult(null);

    const docIds = readyDocs
      .map((card) => (card.kind === "document" ? card.docId : undefined))
      .filter((id): id is string => Boolean(id));

    try {
      if (targetGoal === "analyze") {
        const input = overrideBase ?? analyzeBase;
        if (input.length === 0) {
          throw new Error("Add COs to Selected COs on the board to analyze.");
        }
        const analysis = await analyzeCoDrafts(courseId, input);
        setResult({ kind: "analyze", analysis });
        return;
      }

      if (targetGoal === "improve") {
        const base = overrideBase ?? analyzeBase;
        if (base.length === 0) {
          throw new Error("Add COs to Selected COs on the board to improve.");
        }
        const response = await generateCoSettingSession(courseId, {
          doc_ids: docIds,
          context_notes: notes,
          guiding_prompt:
            "Improve these existing course outcomes so each is measurable, clear, and aligned to a suitable Bloom level while preserving their intent.",
          current_co_draft: base,
        });
        setResult({
          kind: "options",
          mode: "improve",
          sessionId: response.session_id,
          iteration: response.iteration,
          options: response.draft_options,
          original: base,
          originalIsSaved: draftCOs.length === 0,
          modelRouting: response.model_routing,
        });
        return;
      }

      if (readyDocs.length === 0 && notes.length === 0) {
        throw new Error(
          "Add a syllabus, document, or context note on the board first."
        );
      }
      const response = await generateCoSettingSession(courseId, {
        doc_ids: docIds,
        context_notes: notes,
        current_co_draft: draftCOs,
      });
      setResult({
        kind: "options",
        mode: "generate",
        sessionId: response.session_id,
        iteration: response.iteration,
        options: response.draft_options,
        original: draftCOs,
        originalIsSaved: false,
        modelRouting: response.model_routing,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Generation failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleSelectMode = (nextMode: "generate" | "analyze") => {
    setMode(nextMode);
    setResult(null);
    setError(null);
    setNotice(null);
    void runAction(nextMode);
  };

  const handleCloseMode = () => {
    setMode("idle");
    setResult(null);
    setError(null);
    setNotice(null);
  };

  const handleSave = async (
    items: SaveItem[],
    mode: "improve" | "generate"
  ) => {
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      if (mode === "improve") {
        const merged = new Map<
          string,
          {
            id?: string | null;
            co_code: string;
            statement: string;
            bloom_target_level: string;
            quality_score: number;
            quality_feedback?: Record<string, unknown>;
            older_attainment_pct?: number | null;
            status: ApiCourseOutcome["status"];
          }
        >();
        for (const outcome of savedOutcomes) {
          merged.set(outcome.co_code, {
            id: outcome.id,
            co_code: outcome.co_code,
            statement: outcome.statement,
            bloom_target_level: outcome.bloom_target_level,
            quality_score: outcome.quality_score,
            quality_feedback: outcome.quality_feedback,
            older_attainment_pct: outcome.older_attainment_pct,
            status: outcome.status ?? "APPROVED",
          });
        }
        for (const item of items) {
          const existing = merged.get(item.co_code);
          merged.set(item.co_code, {
            id: existing?.id ?? undefined,
            co_code: item.co_code,
            statement: item.statement,
            bloom_target_level: item.bloom_target_level,
            quality_score: item.quality_score ?? existing?.quality_score ?? 0.9,
            quality_feedback: existing?.quality_feedback,
            older_attainment_pct: existing?.older_attainment_pct,
            status: existing?.status ?? "APPROVED",
          });
        }
        const payload = sortByCoNumber(Array.from(merged.values()));
        const saved = await upsertCourseOutcomes(courseId, payload);
        setSavedOutcomes(sortByCoNumber(saved));
        setNotice(
          `Applied ${items.length} change${items.length === 1 ? "" : "s"} to saved outcomes.`
        );
      } else {
        const existingByCoCode = new Map(
          savedOutcomes.map((outcome) => [
            outcome.co_code.toLowerCase(),
            outcome,
          ])
        );
        const payload = items.map((item) => {
          const existing = existingByCoCode.get(item.co_code.toLowerCase());
          return {
            id: existing?.id ?? undefined,
            co_code: item.co_code,
            statement: item.statement,
            bloom_target_level: item.bloom_target_level,
            quality_score: item.quality_score ?? 0.9,
            quality_feedback: existing?.quality_feedback,
            older_attainment_pct: existing?.older_attainment_pct,
            status: existing?.status ?? ("APPROVED" as const),
          };
        });
        const saved = await upsertCourseOutcomes(courseId, payload);
        setSavedOutcomes(sortByCoNumber(saved));
        setNotice(
          `Saved ${items.length} outcome${items.length === 1 ? "" : "s"} to this course.`
        );
        await refreshSaved();
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Save failed.");
    } finally {
      setSaving(false);
    }
  };

  const handleAddToSelected = (outcome: { co_code: string; statement: string }) => {
    const target = cards.find((card) => card.kind === "draft");
    if (!target) {
      setCards((prev) => [
        ...prev,
        {
          id: BASE_CARD_ID,
          kind: "draft",
          items: [
            {
              id: makeId("draft"),
              text: outcome.statement,
              co_code: outcome.co_code,
              locked: true,
            },
          ],
        },
      ]);
      setNotice(`Added ${outcome.co_code} to selected COs.`);
      return;
    }
    handleLoadSaved(target.id, [outcome]);
    setNotice(`Added ${outcome.co_code} to selected COs.`);
  };

  const handleSaveAnalyzed = async (outcome: CoSystemOneOutcome) => {
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const existing = savedOutcomes.find(
        (row) => row.co_code.toLowerCase() === outcome.co_code.toLowerCase()
      );
      const merged = new Map(
        savedOutcomes.map((row) => [
          row.co_code,
          {
            id: row.id,
            co_code: row.co_code,
            statement: row.statement,
            bloom_target_level: row.bloom_target_level,
            quality_score: row.quality_score,
            quality_feedback: row.quality_feedback,
            older_attainment_pct: row.older_attainment_pct,
            status: row.status ?? "APPROVED",
          },
        ])
      );
      merged.set(outcome.co_code, {
        id: existing?.id ?? undefined,
        co_code: outcome.co_code,
        statement: outcome.statement,
        bloom_target_level: existing?.bloom_target_level ?? "L3_APPLY",
        quality_score: Number((outcome.score / 100).toFixed(4)),
        quality_feedback: {
          ...(existing?.quality_feedback ?? {}),
          system_one: {
            score: outcome.score,
            criteria: outcome.criteria,
            flagged_criteria: outcome.flagged_criteria,
            flagged_regions: outcome.flagged_regions,
            annotated_statement: outcome.annotated_statement,
            statement: outcome.statement,
            analyzed_at: new Date().toISOString(),
          },
        },
        older_attainment_pct: existing?.older_attainment_pct,
        status: existing?.status ?? "APPROVED",
      });
      const payload = sortByCoNumber(Array.from(merged.values()));
      const saved = await upsertCourseOutcomes(courseId, payload);
      setSavedOutcomes(sortByCoNumber(saved));
      setNotice(`Saved ${outcome.co_code} to saved COs.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Save failed.");
    } finally {
      setSaving(false);
    }
  };

  const handleIgnoreRegion = (coCode: string, region: CoSystemOneRegion) => {
    if (!result || result.kind !== "analyze") return;
    const currentOutcome = result.analysis.outcomes.find(
      (outcome) => outcome.co_code === coCode
    );
    if (!currentOutcome) return;

    const nextRegions = currentOutcome.flagged_regions.filter(
      (r) =>
        !(
          r.criterion_id === region.criterion_id &&
          r.start === region.start &&
          r.end === region.end
        )
    );
    const stillFlagged = new Set(nextRegions.map((r) => r.criterion_id));
    const nextFlaggedCriteria = currentOutcome.flagged_criteria.filter(
      (cid) => cid !== region.criterion_id || stillFlagged.has(cid)
    );
    const updatedOutcome: CoSystemOneOutcome = {
      ...currentOutcome,
      flagged_regions: nextRegions,
      flagged_criteria: nextFlaggedCriteria,
    };

    setResult({
      kind: "analyze",
      analysis: {
        ...result.analysis,
        outcomes: result.analysis.outcomes.map((outcome) =>
          outcome.co_code === coCode ? updatedOutcome : outcome
        ),
      },
    });

    const existing = savedOutcomes.find(
      (row) => row.co_code.toLowerCase() === coCode.toLowerCase()
    );
    if (existing) {
      const nextFeedback = {
        ...(existing.quality_feedback ?? {}),
        system_one: {
          ...((existing.quality_feedback?.system_one as Record<string, unknown>) ?? {}),
          score: updatedOutcome.score,
          criteria: updatedOutcome.criteria,
          flagged_criteria: updatedOutcome.flagged_criteria,
          flagged_regions: updatedOutcome.flagged_regions,
          annotated_statement: updatedOutcome.annotated_statement,
          statement: updatedOutcome.statement,
        },
      };
      setSavedOutcomes((prev) =>
        prev.map((row) =>
          row.co_code.toLowerCase() === coCode.toLowerCase()
            ? { ...row, quality_feedback: nextFeedback }
            : row
        )
      );
      void upsertCourseOutcomes(courseId, [
        {
          id: existing.id,
          co_code: existing.co_code,
          statement: existing.statement,
          bloom_target_level: existing.bloom_target_level,
          quality_score: existing.quality_score,
          quality_feedback: nextFeedback,
          older_attainment_pct: existing.older_attainment_pct,
          status: existing.status,
        },
      ]).catch(() => {
        // local state already updated
      });
    }
  };

  return (
    <div className={styles.wrapper}>
      {offline && (
        <div className={styles.offlineBanner} role="status">
          Backend offline — actions may fail.
        </div>
      )}

      <div className={styles.workspace}>
        <ContextBoard
          cards={cards}
          savedOutcomes={savedOutcomes}
          savedLoading={savedLoading}
          onAddNote={handleAddNote}
          onAddDraft={handleAddDraft}
          onRemoveCard={(id) =>
            setCards((prev) =>
              id === BASE_CARD_ID ? prev : prev.filter((card) => card.id !== id)
            )
          }
          onUpdateNote={(id, body) =>
            setCards((prev) =>
              prev.map((card) =>
                card.id === id && card.kind === "note"
                  ? { ...card, body }
                  : card
              )
            )
          }
          onUpdateDraft={handleUpdateDraft}
          onUploadFiles={handleUploadFiles}
          onLoadSaved={handleLoadSaved}
        />
        <GeneratorWorkbench
          mode={mode}
          onSelectMode={handleSelectMode}
          onClose={handleCloseMode}
          result={result}
          busy={busy}
          busyLabel={mode === "analyze" ? "Analyzing…" : "Generating…"}
          saving={saving}
          error={error}
          notice={notice}
          selectedCoCodes={selectedCoCodes}
          onSave={handleSave}
          onSaveAnalyzed={handleSaveAnalyzed}
          onAddToSelected={handleAddToSelected}
          onIgnoreRegion={handleIgnoreRegion}
        />
      </div>
    </div>
  );
}
