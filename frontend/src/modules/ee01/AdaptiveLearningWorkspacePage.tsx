import { useState } from 'react';
import { Award, CheckCircle2, HelpCircle, Lock, Play, Sparkles, XCircle } from 'lucide-react';
import type {
  DemoUser,
  LearningPathResponse,
  PathStepDTO,
  QuizStartResponse,
  QuizSubmitResponse,
} from '../../shared/types/contracts';
import { startStepQuiz, submitStepQuiz } from './api';

interface Props {
  user: DemoUser;
  path: LearningPathResponse | null;
  onRefreshPath: () => Promise<void>;
}

export function AdaptiveLearningWorkspacePage({ user, path, onRefreshPath }: Props) {
  const [activeStep, setActiveStep] = useState<PathStepDTO | null>(null);
  const [quiz, setQuiz] = useState<QuizStartResponse | null>(null);
  const [answers, setAnswers] = useState<Record<string, number>>({});
  const [revealedHints, setRevealedHints] = useState<Record<string, boolean>>({});
  const [result, setResult] = useState<QuizSubmitResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (user.role !== 'STUDENT') {
    return (
      <div className="card-surface rounded-xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900">
        <h1 className="text-xl font-bold">Adaptive Learning Workspace</h1>
        <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">
          Switch the demo user in the top bar to <strong>Aarav Sharma (Student)</strong> to experience the 4-stage
          DIAGNOSE → RECOMMEND → ASSESS → ADAPT learning cycle live.
        </p>
      </div>
    );
  }

  if (!path) {
    return (
      <div className="card-surface rounded-xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900">
        <h1 className="text-xl font-bold">Adaptive Learning Workspace</h1>
        <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">
          Open the Learning Dashboard first to select an active personalized pathway.
        </p>
      </div>
    );
  }

  async function handleStartStep(step: PathStepDTO) {
    if (!path || step.status === 'LOCKED') return;
    setBusy(true);
    setError(null);
    setResult(null);
    setAnswers({});
    setRevealedHints({});
    setActiveStep(step);
    try {
      const started = await startStepQuiz(user, path.id, step.id);
      setQuiz(started);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to start step');
    } finally {
      setBusy(false);
    }
  }

  async function handleSubmitQuiz(e: React.FormEvent) {
    e.preventDefault();
    if (!quiz) return;
    setBusy(true);
    setError(null);
    try {
      const payload = quiz.questions.map((q) => ({
        question_id: q.question_id,
        selected_index: answers[q.question_id] ?? 0,
      }));
      const res = await submitStepQuiz(user, quiz.attempt_id, payload);
      setResult(res);
      await onRefreshPath();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to submit quiz');
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">
          Adaptive Workspace — {path.target_co_code} Remediation
        </h1>
        <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">{path.explanation}</p>
      </div>

      {/* 4-Stage Stepper */}
      <ol className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {path.steps.map((step) => {
          const isLocked = step.status === 'LOCKED';
          const isDone = step.status === 'DONE';
          const isSelected = activeStep?.id === step.id;
          return (
            <li
              key={step.id}
              className={`card-surface flex flex-col justify-between rounded-xl border p-4 ${
                isSelected
                  ? 'border-blue-600 bg-blue-500/5'
                  : 'border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900'
              }`}
            >
              <div>
                <div className="flex items-center justify-between gap-2 text-xs">
                  <span className="font-semibold text-slate-500">Step {step.step_order}</span>
                  {isDone ? (
                    <span className="inline-flex items-center gap-1 text-emerald-700 dark:text-emerald-300 font-medium">
                      <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" /> Done
                    </span>
                  ) : isLocked ? (
                    <span className="inline-flex items-center gap-1 text-slate-500">
                      <Lock className="h-3.5 w-3.5" aria-hidden="true" /> Locked
                    </span>
                  ) : (
                    <span className="rounded-full bg-blue-600/15 px-2 py-0.5 font-semibold text-blue-700 dark:text-blue-300">
                      {step.target_difficulty}
                    </span>
                  )}
                </div>
                <p className="mt-2 font-semibold text-sm">{step.title}</p>
              </div>
              <button
                type="button"
                disabled={isLocked || busy}
                onClick={() => handleStartStep(step)}
                className="mt-4 inline-flex items-center justify-center gap-1.5 rounded-lg bg-blue-600 px-3 py-2 text-xs font-semibold text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:bg-slate-300 disabled:text-slate-600 dark:disabled:bg-slate-800 dark:disabled:text-slate-500"
              >
                <Play className="h-3.5 w-3.5" aria-hidden="true" />
                <span>{isDone ? 'Practice Again' : isLocked ? 'Complete Previous' : 'Start Step'}</span>
              </button>
            </li>
          );
        })}
      </ol>

      {error && (
        <div role="alert" className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-sm">
          {error}
        </div>
      )}

      {/* Study Resources for Concept Review */}
      {activeStep && activeStep.resources.length > 0 && (
        <section className="card-surface rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <h2 className="text-base font-semibold">Study Resources for {activeStep.concept_name}</h2>
          <ul className="mt-2 space-y-2 text-sm">
            {activeStep.resources.map((r, idx) => (
              <li key={idx} className="rounded-lg border border-slate-200 p-3 dark:border-slate-800">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold">{r.title}</span>
                  <span className="rounded bg-slate-100 px-2 py-0.5 text-xs dark:bg-slate-800">{r.source}</span>
                </div>
                <p className="mt-1 text-slate-600 dark:text-slate-300">{r.summary}</p>
              </li>
            ))}
          </ul>
        </section>
      )}

      {/* Quiz Player */}
      {quiz && !result && (
        <form
          onSubmit={handleSubmitQuiz}
          className="card-surface space-y-5 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900"
        >
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 pb-3 dark:border-slate-800">
            <h2 className="text-lg font-bold">
              {quiz.attempt_mode.replace('_', ' ')} ({quiz.questions.length} Questions)
            </h2>
            <span className="inline-flex items-center gap-1 rounded-full bg-blue-600/15 px-2.5 py-1 text-xs font-semibold text-blue-700 dark:text-blue-300">
              <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
              Initial Difficulty: {quiz.initial_difficulty}
            </span>
          </div>

          {quiz.questions.map((q, qIdx) => (
            <fieldset key={q.question_id} className="rounded-lg border border-slate-200 p-4 dark:border-slate-800">
              <legend className="px-1 text-sm font-semibold">
                Q{qIdx + 1} · {q.concept_name} ({q.difficulty} · {q.bloom_level})
              </legend>
              <p className="mt-2 whitespace-pre-wrap text-sm">{q.prompt}</p>
              <div className="mt-3 space-y-2">
                {q.options.map((opt, optIdx) => {
                  const inputId = `${q.question_id}-${optIdx}`;
                  return (
                    <label
                      key={inputId}
                      htmlFor={inputId}
                      className="flex cursor-pointer items-start gap-2.5 rounded-md border border-slate-200 p-2.5 text-sm hover:bg-slate-50 dark:border-slate-800 dark:hover:bg-slate-800/60"
                    >
                      <input
                        id={inputId}
                        type="radio"
                        name={q.question_id}
                        checked={answers[q.question_id] === optIdx}
                        onChange={() => setAnswers((prev) => ({ ...prev, [q.question_id]: optIdx }))}
                        className="mt-0.5 accent-blue-600"
                      />
                      <span>{opt}</span>
                    </label>
                  );
                })}
              </div>

              <div className="mt-3">
                <button
                  type="button"
                  aria-expanded={Boolean(revealedHints[q.question_id])}
                  onClick={() =>
                    setRevealedHints((prev) => ({ ...prev, [q.question_id]: !prev[q.question_id] }))
                  }
                  className="inline-flex items-center gap-1 text-xs font-medium text-blue-700 hover:underline dark:text-blue-300"
                >
                  <HelpCircle className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>{revealedHints[q.question_id] ? 'Hide Hint' : 'Need a Hint?'}</span>
                </button>
                {revealedHints[q.question_id] && (
                  <p className="mt-1.5 rounded bg-amber-500/10 px-3 py-2 text-xs text-amber-900 dark:text-amber-200">
                    {q.hint}
                  </p>
                )}
              </div>
            </fieldset>
          ))}

          <button
            type="submit"
            disabled={busy}
            className="rounded-lg bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-60"
          >
            {busy ? 'Evaluating & Adapting Mastery...' : 'Submit Answers'}
          </button>
        </form>
      )}

      {/* Results & Closed-Loop Telemetry */}
      {result && (
        <section
          aria-live="polite"
          className="card-surface space-y-4 rounded-xl border-2 border-emerald-600/35 bg-white p-5 dark:bg-slate-900"
        >
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="flex items-center gap-2 text-lg font-bold">
                <Award className="h-5 w-5 text-emerald-600" aria-hidden="true" />
                <span>Step Score: {result.score_pct}%</span>
              </h2>
              <p className="text-xs text-slate-600 dark:text-slate-300">
                Adaptive Difficulty Trace: {result.difficulty_progression.join(' → ')}
              </p>
            </div>
            {result.improvement_delta_pct !== null && (
              <span className="rounded-full bg-emerald-600 px-3 py-1 text-xs font-semibold text-white">
                Verified Gain: {result.improvement_delta_pct >= 0 ? '+' : ''}
                {result.improvement_delta_pct}% (Synced to EE07 & EE04 CQI)
              </span>
            )}
          </div>

          {result.diagnosed_root_concept_name && (
            <p className="rounded-lg bg-blue-500/10 px-3 py-2 text-sm text-blue-900 dark:text-blue-200">
              Root Prerequisite Pinpointed: <strong>{result.diagnosed_root_concept_name}</strong>
            </p>
          )}

          <ul className="space-y-2.5">
            {result.feedback.map((fb) => (
              <li
                key={fb.question_id}
                className="rounded-lg border border-slate-200 p-3 text-sm dark:border-slate-800"
              >
                <div className="flex items-center gap-2 font-semibold">
                  {fb.is_correct ? (
                    <CheckCircle2 className="h-4 w-4 text-emerald-600" aria-hidden="true" />
                  ) : (
                    <XCircle className="h-4 w-4 text-rose-600" aria-hidden="true" />
                  )}
                  <span>
                    {fb.concept_name} ({fb.difficulty}) — {fb.is_correct ? 'Correct' : 'Needs Review'}
                  </span>
                </div>
                <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">{fb.explanation}</p>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
