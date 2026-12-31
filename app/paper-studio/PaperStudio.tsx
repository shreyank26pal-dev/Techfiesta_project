"use client";

import { useCallback, useEffect, useState } from "react";
import type { CSSProperties } from "react";
import Badge from "../components/Badge";
import Button from "../components/Button";
import Card from "../components/Card";
import Tabs from "../components/Tabs";
import * as api from "./api";
import type { ConfirmedTag, QuestionPatch, SetupInput } from "./api";
import CoverageReport from "./components/CoverageReport";
import ExportPanel from "./components/ExportPanel";
import LiveDraft from "./components/LiveDraft";
import AssistantPanel from "./components/AssistantPanel";
import OptionsPanel from "./components/OptionsPanel";
import SetupForm from "./components/SetupForm";
import TagConfirm from "./components/TagConfirm";
import type {
  AcceptedFlag,
  CourseVersion,
  CoverageReportData,
  FlagKind,
  Paper,
  QuestionOption,
} from "./types";
import styles from "./PaperStudio.module.css";

type Step = "setup" | "tags" | "build" | "export";

const STEPS: { value: Step; label: string }[] = [
  { value: "setup", label: "Setup" },
  { value: "tags", label: "Confirm tags" },
  { value: "build", label: "Build paper" },
  { value: "export", label: "Export" },
];

export default function PaperStudio() {
  const [course, setCourse] = useState<CourseVersion | null>(null);
  const [paper, setPaper] = useState<Paper | null>(null);
  const [coverage, setCoverage] = useState<CoverageReportData | null>(null);
  const [step, setStep] = useState<Step>("setup");
  const [selectedCoId, setSelectedCoId] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [loadedCourse, loadedPaper, loadedCoverage] = await Promise.all([
        api.getCourse(),
        api.getPaper(),
        api.getCoverage(),
      ]);
      setCourse(loadedCourse);
      setPaper(loadedPaper);
      setCoverage(loadedCoverage);
    } catch (err) {
      setLoadError(
        err instanceof Error ? err.message : "The course could not be loaded.",
      );
    }
  }, []);

  useEffect(() => {
    // Initial data load; every setState in load() happens after an await,
    // so nothing is set synchronously during the effect.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    load();
  }, [load]);

  const refresh = useCallback(async (nextPaper?: Paper) => {
    if (nextPaper) setPaper(nextPaper);
    setCoverage(await api.getCoverage());
  }, []);

  const handleSetup = async (input: SetupInput) => {
    setBusy(true);
    try {
      const saved = await api.setupPaper(input);
      await refresh(saved);
      setStep("tags");
    } finally {
      setBusy(false);
    }
  };

  const handleConfirmTags = async (tags: ConfirmedTag[]) => {
    setBusy(true);
    try {
      const saved = await api.confirmTags(tags);
      await refresh(saved);
      setStep("build");
    } finally {
      setBusy(false);
    }
  };

  const shown = (s: Step): CSSProperties | undefined =>
    step === s ? undefined : { display: "none" };

  const handleStartEmpty = async () => {
    const filled = paper
      ? Object.values(paper.questions).filter((q) => q.text).length
      : 0;
    if (
      filled > 0 &&
      !window.confirm(
        `The draft already has ${filled} question${filled === 1 ? "" : "s"}. Remove them and start empty?`,
      )
    ) {
      return;
    }
    setBusy(true);
    try {
      const saved = await api.clearPaper();
      await refresh(saved);
      setStep("build");
    } finally {
      setBusy(false);
    }
  };

  const handleAddOption = async (qid: string, option: QuestionOption) => {
    const saved = await api.updateQuestion(qid, {
      text: option.text,
      marks: option.marks,
      co_id: option.co_id,
      blooms_level: option.blooms_level,
      source: option.source,
      card: option.card,
    });
    await refresh(saved);
  };

  // Right-hand side of Build paper: question options, or the question assistant.
  const [sidePanel, setSidePanel] = useState<"options" | "assistant">("options");
  const [assistQid, setAssistQid] = useState<string | null>(null);

  const openAssistant = (qid: string) => {
    setAssistQid(qid);
    setSidePanel("assistant");
  };

  const handleUseAssist = async (qid: string, text: string) => {
    const saved = await api.updateQuestion(qid, { text });
    await refresh(saved);
  };

  const handleUpdateQuestion = async (qid: string, patch: QuestionPatch | null) => {
    const saved = await api.updateQuestion(qid, patch);
    await refresh(saved);
  };

  const handleAcceptFlag = async (flag: AcceptedFlag) => {
    const saved = await api.acceptFlag(flag);
    await refresh(saved);
  };

  const handleUnacceptFlag = async (coId: string, flag: FlagKind) => {
    const saved = await api.unacceptFlag(coId, flag);
    await refresh(saved);
  };

  const handleApprove = async () => {
    const saved = await api.approvePaper();
    await refresh(saved);
  };

  if (loadError) {
    return (
      <div className={`${styles.page} page-canvas-bg`}>
        <Card className={styles.retryRow}>
          <p className="type-body-md">{loadError}</p>
          <Button
            onClick={() => {
              setLoadError(null);
              load();
            }}
          >
            Try again
          </Button>
        </Card>
      </div>
    );
  }

  if (!course || !paper || !coverage) {
    return (
      <div className={`${styles.page} page-canvas-bg`}>
        <p className={styles.stateNote}>Loading the approved course…</p>
      </div>
    );
  }

  return (
    <div className={`${styles.page} page-canvas-bg`}>
      <header className={styles.header}>
        <div className={styles.headerLeft}>
          <h1 className="type-headline-md">Question factory</h1>
          <Badge variant="dot">
            {course.course_code} · {course.outcomes.length} approved COs
          </Badge>
        </div>
        <Badge>{paper.status === "final" ? "Final" : "Draft"}</Badge>
      </header>

      <div className={styles.stepsRow}>
        <Tabs
          key={step}
          items={STEPS}
          defaultValue={step}
          ariaLabel="Paper studio steps"
          onValueChange={(value) => setStep(value as Step)}
        />
      </div>

      {/* All four steps stay mounted and only the active one is shown, so
          switching tabs never throws away a running generation, uploaded
          suggestions or unsaved setup edits. */}
      <div style={shown("setup")}>
        <SetupForm course={course} paper={paper} busy={busy} onSave={handleSetup} />
      </div>

      <div style={shown("tags")}>
        <TagConfirm
          course={course}
          tickedCoIds={paper.cos_tested.map((co) => co.co_id)}
          busy={busy}
          onConfirm={handleConfirmTags}
          onSkip={handleStartEmpty}
        />
      </div>

      <div className={styles.buildGrid} style={shown("build")}>
        <div className={styles.buildLeft}>
          <Card variant="aurora-bottom">
            <CoverageReport
              course={course}
              coverage={coverage}
              acceptedFlags={paper.accepted_flags}
              selectedCoId={selectedCoId}
              onSelectCo={setSelectedCoId}
              onAcceptFlag={handleAcceptFlag}
              onUnacceptFlag={handleUnacceptFlag}
            />
          </Card>
          <Card>
            <LiveDraft
                course={course}
                paper={paper}
                onUpdate={handleUpdateQuestion}
                onRefine={openAssistant}
              />
          </Card>
        </div>
        <Card className={styles.optionsCard}>
          <div className={styles.sideSwitch} role="tablist" aria-label="Side panel">
            <button
              type="button"
              role="tab"
              aria-selected={sidePanel === "options"}
              className={sidePanel === "options" ? styles.sideTabOn : styles.sideTab}
              onClick={() => setSidePanel("options")}
            >
              Question options
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={sidePanel === "assistant"}
              className={sidePanel === "assistant" ? styles.sideTabOn : styles.sideTab}
              onClick={() => setSidePanel("assistant")}
            >
              Assistant
            </button>
          </div>
          {/* Both stay mounted so a running generation or chat survives switching. */}
          <div style={sidePanel === "options" ? undefined : { display: "none" }}>
            {/* key: picking another CO resets the panel, so stale options never linger. */}
            <OptionsPanel
              key={selectedCoId ?? "none"}
              course={course}
              paper={paper}
              selectedCoId={selectedCoId}
              onAdd={handleAddOption}
            />
          </div>
          <div style={sidePanel === "assistant" ? undefined : { display: "none" }}>
            <AssistantPanel
              key={assistQid ?? "none"}
              course={course}
              paper={paper}
              qid={assistQid}
              onPickQuestion={setAssistQid}
              onUse={handleUseAssist}
            />
          </div>
        </Card>
      </div>

      <div style={shown("export")}>
        <Card variant="aurora-bottom">
          <ExportPanel paper={paper} coverage={coverage} onApprove={handleApprove} />
        </Card>
      </div>
    </div>
  );
}
