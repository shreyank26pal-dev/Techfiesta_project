"use client";

import { useCallback, useEffect, useState } from "react";
import BagView from "./components/BagView";
import Button from "./components/Button";
import FactoryView from "./components/FactoryView";
import Tabs from "./components/Tabs";
import TabletopView from "./components/TabletopView";
import WorkspaceRail from "./components/WorkspaceRail";
import { generatedOutcomes, type CourseOutcome } from "./data/outcomes";
import {
  DEFAULT_COURSE_ID,
  exportCosDocument,
  fetchCourseOutcomes,
  generateCoSettingSession,
  refineCoSettingSession,
  updateSingleCourseOutcome,
  upsertCourseOutcomes,
  type CoSettingOption,
  type ModelRoutingTelemetry,
} from "./lib/obeApi";
import styles from "./page.module.css";

const MODES = [
  { value: "bag", label: "bag" },
  { value: "tabletop", label: "tabletop" },
  { value: "factory", label: "factory" },
];

export default function Home() {
  const [mode, setMode] = useState("tabletop");
  const [courseId] = useState(DEFAULT_COURSE_ID);
  const [outcomes, setOutcomes] = useState<CourseOutcome[]>(generatedOutcomes);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [draftOptions, setDraftOptions] = useState<CoSettingOption[]>([]);
  const [modelRouting, setModelRouting] = useState<ModelRoutingTelemetry | undefined>(undefined);
  const [busy, setBusy] = useState(false);
  const [statusError, setStatusError] = useState<string | null>(null);

  const [tabletopInputs, setTabletopInputs] = useState<{
    docIds: string[];
    contextNotes: string[];
    drafts: string[];
  }>({ docIds: [], contextNotes: [], drafts: [] });

  useEffect(() => {
    let active = true;
    fetchCourseOutcomes(courseId)
      .then((rows) => {
        if (!active || rows.length === 0) return;
        setOutcomes(
          rows.map((r) => ({
            id: r.id || r.co_code,
            co_code: r.co_code,
            statement: r.statement,
            bloom_target_level: r.bloom_target_level,
            quality_score: r.quality_score,
          }))
        );
      })
      .catch(() => {
        // Keep fallback sample outcomes if backend is offline
      });
    return () => {
      active = false;
    };
  }, [courseId]);

  const handleInputsChange = useCallback(
    (inputs: { docIds: string[]; contextNotes: string[]; drafts: string[] }) => {
      setTabletopInputs(inputs);
    },
    []
  );

  const updateOutcome = async (id: string, statement: string) => {
    const existing = outcomes.find((o) => o.id === id);
    setOutcomes((prev) =>
      prev.map((o) => (o.id === id ? { ...o, statement } : o))
    );
    try {
      const updated = await updateSingleCourseOutcome(
        courseId,
        existing?.co_code ?? id,
        statement
      );
      setOutcomes((prev) =>
        prev.map((o) =>
          o.id === id
            ? {
                ...o,
                statement: updated.statement,
                bloom_target_level: updated.bloom_target_level,
                quality_score: updated.quality_score,
              }
            : o
        )
      );
    } catch (err) {
      setStatusError(err instanceof Error ? err.message : "Failed to save CO.");
    }
  };

  const handleGenerate = async () => {
    setBusy(true);
    setStatusError(null);
    try {
      const currentDrafts =
        tabletopInputs.drafts.length > 0
          ? tabletopInputs.drafts.map((stmt, idx) => ({
              co_code: `CO${idx + 1}`,
              statement: stmt,
            }))
          : outcomes.map((o, idx) => ({
              co_code: o.co_code ?? `CO${idx + 1}`,
              statement: o.statement,
            }));

      const res = await generateCoSettingSession(courseId, {
        doc_ids: tabletopInputs.docIds,
        context_notes: tabletopInputs.contextNotes,
        guiding_prompt:
          tabletopInputs.contextNotes.length === 0 && tabletopInputs.docIds.length === 0
            ? "Optimize CO clarity and Bloom's progression."
            : "",
        current_co_draft: currentDrafts,
      });
      setSessionId(res.session_id);
      setDraftOptions(res.draft_options);
      setModelRouting(res.model_routing);
      setMode("factory");
    } catch (err) {
      setStatusError(err instanceof Error ? err.message : "CO generation failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleRefine = async (nlPrompt: string) => {
    setBusy(true);
    setStatusError(null);
    try {
      let activeSessionId = sessionId;
      let selectedOptionId = draftOptions[0]?.option_id ?? "opt-balanced";

      if (!activeSessionId) {
        const gen = await generateCoSettingSession(courseId, {
          doc_ids: tabletopInputs.docIds,
          context_notes: tabletopInputs.contextNotes,
          guiding_prompt: nlPrompt,
          current_co_draft: outcomes.map((o, idx) => ({
            co_code: o.co_code ?? `CO${idx + 1}`,
            statement: o.statement,
          })),
        });
        activeSessionId = gen.session_id;
        selectedOptionId = gen.draft_options[0]?.option_id ?? "opt-balanced";
        setSessionId(activeSessionId);
      }

      const refined = await refineCoSettingSession(activeSessionId, {
        selected_option_id: selectedOptionId,
        nl_prompt: nlPrompt,
      });
      setDraftOptions(refined.draft_options);
      setModelRouting(refined.model_routing);
    } catch (err) {
      setStatusError(err instanceof Error ? err.message : "Refinement failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleReplaceOutcome = async (
    id: string,
    statement: string,
    bloom?: string
  ) => {
    const existing = outcomes.find((o) => o.id === id);
    setOutcomes((prev) =>
      prev.map((o) =>
        o.id === id
          ? { ...o, statement, ...(bloom ? { bloom_target_level: bloom } : {}) }
          : o
      )
    );
    try {
      const updated = await updateSingleCourseOutcome(
        courseId,
        existing?.co_code ?? id,
        statement,
        bloom
      );
      setOutcomes((prev) =>
        prev.map((o) =>
          o.id === id
            ? {
                ...o,
                statement: updated.statement,
                bloom_target_level: updated.bloom_target_level,
              }
            : o
        )
      );
    } catch (err) {
      setStatusError(err instanceof Error ? err.message : "Replace CO failed.");
    }
  };

  const handleAddOutcome = async (statement: string, bloom?: string) => {
    const nextNum = outcomes.length + 1;
    const nextCode = `CO${nextNum}`;
    const nextList = [
      ...outcomes.map((o, i) => ({
        id: o.id,
        co_code: o.co_code ?? `CO${i + 1}`,
        statement: o.statement,
        bloom_target_level: o.bloom_target_level ?? "L3_APPLY",
        status: "APPROVED" as const,
      })),
      {
        co_code: nextCode,
        statement,
        bloom_target_level: bloom ?? "L3_APPLY",
        status: "APPROVED" as const,
      },
    ];
    try {
      const saved = await upsertCourseOutcomes(courseId, nextList);
      setOutcomes(
        saved.map((r) => ({
          id: r.id || r.co_code,
          co_code: r.co_code,
          statement: r.statement,
          bloom_target_level: r.bloom_target_level,
          quality_score: r.quality_score,
        }))
      );
    } catch (err) {
      setStatusError(err instanceof Error ? err.message : "Add CO failed.");
    }
  };

  const handleExportBag = async () => {
    try {
      const blob = await exportCosDocument(
        `${courseId}_Course_Outcomes`,
        outcomes.map((o, i) => ({
          co_code: o.co_code ?? `CO${i + 1}`,
          statement: o.statement,
          bloom: o.bloom_target_level,
        })),
        "md"
      );
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${courseId}_course_outcomes.md`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setStatusError(err instanceof Error ? err.message : "Export failed.");
    }
  };

  return (
    <div className={`${styles.shell} page-canvas-bg`}>
      <WorkspaceRail activeRoute="co-factory" />
      <main className={styles.main}>
        <div className={styles.tabsRow}>
          <Tabs
            items={MODES}
            value={mode}
            defaultValue="tabletop"
            ariaLabel="Workspace mode"
            onValueChange={setMode}
          />
        </div>
        {statusError && (
          <div role="alert" className="type-body-md" style={{ color: "#b91c1c", marginBottom: 8 }}>
            {statusError}
          </div>
        )}
        <div className={styles.tabletopPane} hidden={mode !== "tabletop"}>
          <TabletopView
            outcomes={outcomes}
            courseId={courseId}
            onInputsChange={handleInputsChange}
          />
          <Button
            className={styles.generateButton}
            onClick={handleGenerate}
            disabled={busy}
          >
            {busy ? "generating…" : "generate"}
          </Button>
        </div>
        {mode === "bag" && (
          <BagView
            outcomes={outcomes}
            onUpdateOutcome={updateOutcome}
            onExport={handleExportBag}
          />
        )}
        {mode === "factory" && (
          <FactoryView
            outcomes={outcomes}
            draftOptions={draftOptions}
            modelRouting={modelRouting}
            busy={busy}
            onRefine={handleRefine}
            onReplaceOutcome={handleReplaceOutcome}
            onAddOutcome={handleAddOutcome}
          />
        )}
      </main>
    </div>
  );
}
