import { useEffect, useState } from 'react';
import { AlertTriangle, ArrowRight, BookOpen, CheckCircle2, Flame, TrendingUp } from 'lucide-react';
import { ProvenanceBadge } from '../../shared/components/ProvenanceBadge';
import type {
  DemoUser,
  LearningPathResponse,
  MasteryItemDTO,
  PersistentDifficultyItemDTO,
  StudentDashboardResponse,
} from '../../shared/types/contracts';
import {
  CS301_COURSE_ID,
  fetchPersistentDifficulties,
  fetchStudentDashboard,
  fetchStudentMastery,
} from './api';

interface Props {
  user: DemoUser;
  onOpenWorkspace: (path: LearningPathResponse) => void;
  onOpenGraph: () => void;
}

function masteryStatusMeta(score: number) {
  if (score < 0.45) {
    return {
      label: 'Needs Foundation',
      Icon: AlertTriangle,
      classes: 'border-rose-600/40 bg-rose-500/10 text-rose-800 dark:text-rose-300',
    };
  }
  if (score < 0.72) {
    return {
      label: 'Developing',
      Icon: TrendingUp,
      classes: 'border-amber-600/40 bg-amber-500/10 text-amber-900 dark:text-amber-300',
    };
  }
  return {
    label: 'Mastered',
    Icon: CheckCircle2,
    classes: 'border-emerald-600/40 bg-emerald-500/10 text-emerald-800 dark:text-emerald-300',
  };
}

export function StudentLearningDashboardPage({ user, onOpenWorkspace, onOpenGraph }: Props) {
  const [dashboard, setDashboard] = useState<StudentDashboardResponse | null>(null);
  const [facultyEscalations, setFacultyEscalations] = useState<PersistentDifficultyItemDTO[]>([]);
  const [selectedStudentMastery, setSelectedStudentMastery] = useState<MasteryItemDTO[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);

    if (user.role === 'STUDENT') {
      fetchStudentDashboard(user, CS301_COURSE_ID)
        .then((res) => {
          if (active) setDashboard(res);
        })
        .catch((err: Error) => {
          if (active) setError(err.message);
        })
        .finally(() => {
          if (active) setLoading(false);
        });
    } else {
      Promise.all([
        fetchPersistentDifficulties(user, CS301_COURSE_ID),
        fetchStudentMastery(user, 'stu-aarav', CS301_COURSE_ID),
      ])
        .then(([escalations, aaravMastery]) => {
          if (active) {
            setFacultyEscalations(escalations);
            setSelectedStudentMastery(aaravMastery);
          }
        })
        .catch((err: Error) => {
          if (active) setError(err.message);
        })
        .finally(() => {
          if (active) setLoading(false);
        });
    }

    return () => {
      active = false;
    };
  }, [user]);

  if (loading) {
    return (
      <div className="space-y-4" role="status" aria-live="polite">
        <p className="text-sm text-slate-600 dark:text-slate-300">Loading EE01 learning analytics...</p>
      </div>
    );
  }

  if (error) {
    return (
      <div
        role="alert"
        className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-4 text-sm text-rose-900 dark:text-rose-200"
      >
        <p className="font-semibold">Unable to load EE01 data</p>
        <p className="mt-1">{error} — Ensure the FastAPI backend is running on port 8000.</p>
      </div>
    );
  }

  if (user.role !== 'STUDENT') {
    return (
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl font-bold tracking-tight">EE01 Faculty Oversight — CS301</h1>
            <p className="text-sm text-slate-600 dark:text-slate-300">
              Monitor persistent concept difficulties escalated from adaptive practice to EE07.
            </p>
          </div>
          <button
            type="button"
            onClick={onOpenGraph}
            className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
          >
            <BookOpen className="h-4 w-4" aria-hidden="true" />
            <span>Inspect CS301 Concept Graph</span>
          </button>
        </div>

        <section className="card-surface rounded-xl border border-slate-200 bg-white p-5 shadow-xs dark:border-slate-800 dark:bg-slate-900">
          <h2 className="flex items-center gap-2 text-lg font-semibold">
            <Flame className="h-5 w-5 text-rose-600" aria-hidden="true" />
            <span>Persistent Concept Difficulty Escalations ({facultyEscalations.length})</span>
          </h2>
          {facultyEscalations.length === 0 ? (
            <p className="mt-3 text-sm text-slate-600 dark:text-slate-300">
              No persistent difficulty flags currently raised.
            </p>
          ) : (
            <div className="mt-4 overflow-x-auto">
              <table className="w-full border-collapse text-left text-sm">
                <caption className="sr-only">Students flagged for persistent concept difficulty</caption>
                <thead>
                  <tr className="border-b border-slate-200 text-xs uppercase text-slate-500 dark:border-slate-800 dark:text-slate-400">
                    <th scope="col" className="py-2 pr-4">Student</th>
                    <th scope="col" className="py-2 pr-4">Root Concept</th>
                    <th scope="col" className="py-2 pr-4">Mastery</th>
                    <th scope="col" className="py-2 pr-4">Attempts</th>
                    <th scope="col" className="py-2">Action Status</th>
                  </tr>
                </thead>
                <tbody>
                  {facultyEscalations.map((item) => (
                    <tr key={`${item.student_id}-${item.concept_id}`} className="border-b border-slate-100 dark:border-slate-800/60">
                      <td className="py-3 pr-4 font-medium">{item.student_name}</td>
                      <td className="py-3 pr-4">{item.concept_name}</td>
                      <td className="py-3 pr-4 tabular-nums">{Math.round(item.mastery_score * 100)}%</td>
                      <td className="py-3 pr-4 tabular-nums">{item.attempts_count}</td>
                      <td className="py-3">
                        <span className="inline-flex items-center gap-1 rounded-full border border-rose-600/40 bg-rose-500/10 px-2.5 py-0.5 text-xs font-medium text-rose-800 dark:text-rose-300">
                          <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
                          <span>Escalated to EE07 Advisor</span>
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>

        <section className="card-surface rounded-xl border border-slate-200 bg-white p-5 shadow-xs dark:border-slate-800 dark:bg-slate-900">
          <h2 className="text-lg font-semibold">Sample Student Profile — Aarav Sharma (CE3014)</h2>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">
            Concept-level mastery synchronized from EE04 marks and EE01 adaptive exercises.
          </p>
          <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {selectedStudentMastery.slice(0, 9).map((m) => {
              const meta = masteryStatusMeta(m.mastery_score);
              const StatusIcon = meta.Icon;
              return (
                <div key={m.concept_id} className="rounded-lg border border-slate-200 p-3 dark:border-slate-800">
                  <div className="flex items-start justify-between gap-2">
                    <span className="font-medium text-sm">{m.concept_name}</span>
                    <ProvenanceBadge provenance={m.provenance} />
                  </div>
                  <div className="mt-2 flex items-center justify-between text-xs">
                    <span className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 font-medium ${meta.classes}`}>
                      <StatusIcon className="h-3 w-3" aria-hidden="true" />
                      <span>{meta.label}</span>
                    </span>
                    <span className="font-semibold tabular-nums">{Math.round(m.mastery_score * 100)}%</span>
                  </div>
                </div>
              );
            })}
          </div>
        </section>
      </div>
    );
  }

  if (!dashboard) return null;

  const activePath = dashboard.learning_paths[0] || null;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">My Personalized Learning — CS301</h1>
          <p className="text-sm text-slate-600 dark:text-slate-300">
            Diagnostic-driven pathways anchored to Course Outcomes and prerequisite mastery.
          </p>
        </div>
        <button
          type="button"
          onClick={onOpenGraph}
          className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-800 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100 dark:hover:bg-slate-800"
        >
          <BookOpen className="h-4 w-4" aria-hidden="true" />
          <span>Explore Concept Dependency Graph</span>
        </button>
      </div>

      {/* KPI Row */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="card-surface rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <p className="text-xs font-medium uppercase text-slate-500 dark:text-slate-400">Average Concept Mastery</p>
          <p className="mt-1 text-3xl font-bold tabular-nums">{Math.round(dashboard.average_mastery * 100)}%</p>
        </div>
        <div className="card-surface rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <p className="text-xs font-medium uppercase text-slate-500 dark:text-slate-400">Concepts Needing Support</p>
          <p className="mt-1 text-3xl font-bold tabular-nums">{dashboard.weak_concepts_count}</p>
        </div>
        <div className="card-surface rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <p className="text-xs font-medium uppercase text-slate-500 dark:text-slate-400">Active Focus Paths</p>
          <p className="mt-1 text-3xl font-bold tabular-nums">{dashboard.learning_paths.length}</p>
        </div>
      </div>

      {/* Explainable Recommendation Card */}
      {activePath ? (
        <section className="card-surface rounded-xl border-2 border-blue-600/35 bg-white p-5 shadow-xs dark:bg-slate-900">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="min-w-0 flex-1 space-y-2">
              <div className="flex flex-wrap items-center gap-2">
                <span className="rounded-full bg-blue-600 px-2.5 py-0.5 text-xs font-semibold text-white">
                  {activePath.target_co_code} Focus Path
                </span>
                <span className="rounded-full border border-slate-300 px-2.5 py-0.5 text-xs font-medium dark:border-slate-700">
                  Status: {activePath.status}
                </span>
                {activePath.diagnosed_root_concept_name && (
                  <span className="inline-flex items-center gap-1 rounded-full border border-rose-600/40 bg-rose-500/10 px-2.5 py-0.5 text-xs font-medium text-rose-800 dark:text-rose-300">
                    <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>Root Gap: {activePath.diagnosed_root_concept_name}</span>
                  </span>
                )}
              </div>
              <h2 className="text-lg font-semibold">Why this pathway was recommended</h2>
              <p className="text-sm leading-relaxed text-slate-700 dark:text-slate-300">{activePath.explanation}</p>
              <div className="flex flex-wrap items-center gap-4 pt-1 text-xs text-slate-600 dark:text-slate-400">
                <span>Baseline {activePath.target_co_code} Score: <strong className="tabular-nums">{activePath.baseline_score_pct}%</strong></span>
                {activePath.reassessment_score_pct !== null && (
                  <span className="font-semibold text-emerald-700 dark:text-emerald-300">
                    Post-Path Reassessment: {activePath.reassessment_score_pct}% (+{(activePath.reassessment_score_pct - activePath.baseline_score_pct).toFixed(1)}%)
                  </span>
                )}
              </div>
            </div>
            <button
              type="button"
              onClick={() => onOpenWorkspace(activePath)}
              className="inline-flex shrink-0 items-center gap-2 rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700"
            >
              <span>{activePath.status === 'COMPLETED' ? 'Review Completed Path' : 'Continue Adaptive Path'}</span>
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        </section>
      ) : (
        <section className="card-surface rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <h2 className="text-lg font-semibold">No remedial pathways assigned</h2>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">
            Your CO and concept mastery are currently on track. Explore the Concept Dependency Graph to practice advanced topics.
          </p>
        </section>
      )}

      {/* Concept Mastery Breakdown Table */}
      <section className="card-surface rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
        <h2 className="text-lg font-semibold">Concept Mastery Breakdown (14 CS301 Concepts)</h2>
        <div className="mt-4 overflow-x-auto">
          <table className="w-full border-collapse text-left text-sm">
            <caption className="sr-only">Student concept mastery breakdown with CO links and provenance</caption>
            <thead>
              <tr className="border-b border-slate-200 text-xs uppercase text-slate-500 dark:border-slate-800 dark:text-slate-400">
                <th scope="col" className="py-2 pr-4">Concept</th>
                <th scope="col" className="py-2 pr-4">Course Outcome</th>
                <th scope="col" className="py-2 pr-4">Mastery</th>
                <th scope="col" className="py-2 pr-4">Status</th>
                <th scope="col" className="py-2">Data Source</th>
              </tr>
            </thead>
            <tbody>
              {dashboard.mastery_items.map((item) => {
                const meta = masteryStatusMeta(item.mastery_score);
                const StatusIcon = meta.Icon;
                return (
                  <tr key={item.concept_id} className="border-b border-slate-100 dark:border-slate-800/60">
                    <td className="py-3 pr-4 font-medium">
                      {item.concept_name}
                      {item.persistent_difficulty && (
                        <span className="ml-2 inline-flex items-center gap-1 rounded bg-rose-500/15 px-1.5 py-0.5 text-xs text-rose-800 dark:text-rose-300">
                          Persistent Flag
                        </span>
                      )}
                    </td>
                    <td className="py-3 pr-4 text-xs font-mono">{item.co_codes.join(', ') || '—'}</td>
                    <td className="py-3 pr-4 w-44">
                      <div className="flex items-center gap-2">
                        <div className="h-2 flex-1 rounded-full bg-slate-200 dark:bg-slate-800" aria-hidden="true">
                          <div
                            className="h-2 rounded-full bg-blue-600"
                            style={{ width: `${Math.round(item.mastery_score * 100)}%` }}
                          />
                        </div>
                        <span className="w-10 text-right text-xs font-semibold tabular-nums">
                          {Math.round(item.mastery_score * 100)}%
                        </span>
                      </div>
                    </td>
                    <td className="py-3 pr-4">
                      <span className={`inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-xs font-medium ${meta.classes}`}>
                        <StatusIcon className="h-3.5 w-3.5" aria-hidden="true" />
                        <span>{meta.label}</span>
                      </span>
                    </td>
                    <td className="py-3">
                      <ProvenanceBadge provenance={item.provenance} />
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
