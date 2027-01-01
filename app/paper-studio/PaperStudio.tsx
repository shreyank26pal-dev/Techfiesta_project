"use client";

import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";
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
  const [courses, setCourses] = useState<CourseVersion[]>([]);
  const [course, setCourse] = useState<CourseVersion | null>(null);
  const [paper, setPaper] = useState<Paper | null>(null);
  const [coverage, setCoverage] = useState<CoverageReportData | null>(null);
  const [step, setStep] = useState<Step>("setup");
  const [selectedCoId, setSelectedCoId] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [toastMessage, setToastMessage] = useState<string | null>(null);

  // FLIP animation refs for gliding the Question Generation card between
  // the right rail (overview) and full-width landscape below the selected CO.
  const optionsWrapRef = useRef<HTMLDivElement | null>(null);
  const prevOptionsRectRef = useRef<DOMRect | null>(null);
  const toastTimerRef = useRef<number | null>(null);

  const showGreenToast = useCallback((msg: string, durationMs = 3600) => {
    if (toastTimerRef.current) window.clearTimeout(toastTimerRef.current);
    setToastMessage(msg);
    toastTimerRef.current = window.setTimeout(() => {
      setToastMessage(null);
      toastTimerRef.current = null;
    }, durationMs);
  }, []);

  const selectCoWithFlip = useCallback((nextCoId: string | null) => {
    if (optionsWrapRef.current) {
      prevOptionsRectRef.current = optionsWrapRef.current.getBoundingClientRect();
    }
    setSelectedCoId(nextCoId);
  }, []);

  useLayoutEffect(() => {
    const el = optionsWrapRef.current;
    const prev = prevOptionsRectRef.current;
    prevOptionsRectRef.current = null;
    if (!el || !prev) return;
    if (typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      return;
    }
    const next = el.getBoundingClientRect();
    if (next.width <= 0 || prev.width <= 0) return;
    const dx = prev.left - next.left;
    const dy = prev.top - next.top;
    const sx = prev.width / next.width;
    if (Math.abs(dx) < 3 && Math.abs(dy) < 3 && Math.abs(1 - sx) < 0.02) return;

    try {
      el.animate(
        [
          {
            transformOrigin: "top left",
            transform: `translate(${dx}px, ${dy}px) scaleX(${sx})`,
            opacity: 0.86,
          },
          {
            transformOrigin: "top left",
            transform: "translate(0px, 0px) scaleX(1)",
            opacity: 1,
          },
        ],
        {
          duration: 440,
          easing: "cubic-bezier(0.22, 1, 0.36, 1)",
        },
      );
    } catch {
      // ignore if Web Animations API unavailable
    }
  }, [selectedCoId]);

  const load = useCallback(async () => {
    try {
      const [loadedCourses, loadedCourse, loadedPaper, loadedCoverage] = await Promise.all([
        api.listCourses(),
        api.getCourse(),
        api.getPaper(),
        api.getCoverage(),
      ]);
      setCourses(loadedCourses);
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
    // eslint-disable-next-line react-hooks/set-state-in-effect
    load();
  }, [load]);

  const refresh = useCallback(async (nextPaper?: Paper) => {
    if (nextPaper) setPaper(nextPaper);
    setCoverage(await api.getCoverage());
  }, []);

  const handleSwitchCourse = async (courseVersionId: string) => {
    const filled = paper
      ? Object.values(paper.questions).filter((q) => q.text).length
      : 0;
    if (
      filled > 0 &&
      !window.confirm(
        `The draft currently has ${filled} question${filled === 1 ? "" : "s"}. Switching courses will clear the current draft slots. Continue?`,
      )
    ) {
      return;
    }
    setBusy(true);
    try {
      const nextPaper = await api.switchCourse(courseVersionId);
      const [nextCourse, nextCoverage] = await Promise.all([
        api.getCourse(),
        api.getCoverage(),
      ]);
      setSelectedCoId(null);
      setAssistQid(null);
      setCourse(nextCourse);
      setPaper(nextPaper);
      setCoverage(nextCoverage);
      showGreenToast(`Switched to ${nextCourse.course_code} · ${nextCourse.course_title}`);
    } finally {
      setBusy(false);
    }
  };

  const handleSetup = async (input: SetupInput) => {
    setBusy(true);
    try {
      const saved = await api.setupPaper(input);
      await refresh(saved);
      showGreenToast("Paper setup saved successfully!");
      // Brief pause so the faculty sees the green saved confirmation before advancing
      await new Promise((resolve) => window.setTimeout(resolve, 850));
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
      image_data_url: option.image_data_url ?? null,
      solver_summary: option.solver_summary ?? null,
    });
    await refresh(saved);
  };

  // Right-hand side / docked panel of Build paper: question options, or the question assistant.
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

  const coFocused = selectedCoId !== null;

  return (
    <div className={`${styles.page} page-canvas-bg`}>
      {toastMessage && (
        <div className={styles.greenToast} role="status" aria-live="polite">
          <span className={styles.greenToastCheck} aria-hidden="true">
            ✓
          </span>
          <span>{toastMessage}</span>
        </div>
      )}

      <header className={styles.header}>
        <div className={styles.headerLeft}>
          <h1 className="type-headline-md">Question factory</h1>
          <Badge variant="dot">
            {course.course_code} · {course.course_title} · {course.outcomes.length} approved COs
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

      <div style={shown("setup")}>
        <SetupForm
          key={course._id}
          course={course}
          courses={courses}
          paper={paper}
          busy={busy}
          onSave={handleSetup}
          onSwitchCourse={handleSwitchCourse}
        />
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

      <div
        className={coFocused ? `${styles.buildGrid} ${styles.buildGridFocused}` : styles.buildGrid}
        style={shown("build")}
      >
        <div className={styles.coverageArea}>
          <Card variant="aurora-bottom">
            <CoverageReport
              course={course}
              coverage={coverage}
              acceptedFlags={paper.accepted_flags}
              selectedCoId={selectedCoId}
              onSelectCo={(coId) => {
                if (coId) setSidePanel("options");
                selectCoWithFlip(coId);
              }}
              onAcceptFlag={handleAcceptFlag}
              onUnacceptFlag={handleUnacceptFlag}
            />
          </Card>
        </div>

        <div ref={optionsWrapRef} className={styles.optionsArea}>
          <Card className={coFocused ? styles.optionsCardFocused : styles.optionsCard}>
            <div className={styles.sideSwitchWrap}>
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
              {coFocused && (
                <button
                  type="button"
                  className={styles.dockBackBtn}
                  onClick={() => selectCoWithFlip(null)}
                >
                  Collapse back to side →
                </button>
              )}
            </div>

            <div style={sidePanel === "options" ? undefined : { display: "none" }}>
              <OptionsPanel
                key={course._id}
                course={course}
                paper={paper}
                selectedCoId={selectedCoId}
                landscape={coFocused}
                onAdd={handleAddOption}
                onReturnToOverview={() => selectCoWithFlip(null)}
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

        <div className={styles.draftArea}>
          <Card>
            <LiveDraft
              course={course}
              paper={paper}
              onUpdate={handleUpdateQuestion}
              onRefine={openAssistant}
            />
          </Card>
        </div>
      </div>

      <div style={shown("export")}>
        <Card variant="aurora-bottom">
          <ExportPanel paper={paper} coverage={coverage} onApprove={handleApprove} />
        </Card>
      </div>
    </div>
  );
}
