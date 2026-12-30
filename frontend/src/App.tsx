import { useCallback, useEffect, useState } from 'react';
import { FolderUp, GitBranch, GraduationCap, LayoutDashboard, PlayCircle } from 'lucide-react';
import { AdaptiveLearningWorkspacePage } from './modules/ee01/AdaptiveLearningWorkspacePage';
import { CS301_COURSE_ID, fetchStudentDashboard } from './modules/ee01/api';
import { ConceptKnowledgeGraphPage } from './modules/ee01/ConceptKnowledgeGraphPage';
import { StudentLearningDashboardPage } from './modules/ee01/StudentLearningDashboardPage';
import { DocumentHubPage } from './modules/ee04/DocumentHubPage';
import type { DemoUser, LearningPathResponse } from './shared/types/contracts';

const DEMO_USERS: DemoUser[] = [
  {
    id: 'user-coord',
    email: 'kulkarni@acadiq.edu',
    full_name: 'Dr. S. Kulkarni (Course Coordinator)',
    role: 'FACULTY',
  },
  {
    id: 'user-faculty',
    email: 'deshmukh@acadiq.edu',
    full_name: 'Prof. R. Deshmukh (Faculty)',
    role: 'FACULTY',
  },
  {
    id: 'stu-aarav',
    email: 'aarav@acadiq.edu',
    full_name: 'Aarav Sharma (Student)',
    role: 'STUDENT',
    roll_number: 'CE3014',
  },
  {
    id: 'stu-priya',
    email: 'priya@acadiq.edu',
    full_name: 'Priya Nair (Student)',
    role: 'STUDENT',
    roll_number: 'CE3022',
  },
];

type TabId = 'docs' | 'dashboard' | 'graph' | 'workspace';

export function App() {
  const [user, setUser] = useState<DemoUser>(DEMO_USERS[0]);
  const [tab, setTab] = useState<TabId>('docs');
  const [activePath, setActivePath] = useState<LearningPathResponse | null>(null);

  const refreshActivePath = useCallback(async () => {
    if (user.role !== 'STUDENT') {
      setActivePath(null);
      return;
    }
    try {
      const dash = await fetchStudentDashboard(user, CS301_COURSE_ID);
      setActivePath(dash.learning_paths[0] || null);
    } catch {
      // handled in page views
    }
  }, [user]);

  useEffect(() => {
    refreshActivePath();
  }, [refreshActivePath]);

  useEffect(() => {
    const titles: Record<TabId, string> = {
      docs: 'Document Hub & Converter | AcadIQ EE04',
      dashboard: 'Learning Dashboard | AcadIQ EE01',
      graph: 'Concept Knowledge Graph | AcadIQ EE01',
      workspace: 'Adaptive Workspace | AcadIQ EE01',
    };
    document.title = titles[tab];
  }, [tab]);

  return (
    <div className="min-h-dvh flex flex-col">
      <a href="#main-content" className="skip-link">
        Skip to main content
      </a>

      <header className="border-b border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3">
          <div className="flex items-center gap-2.5">
            <GraduationCap className="h-6 w-6 text-blue-600" aria-hidden="true" />
            <div>
              <span className="text-base font-bold tracking-tight">AcadIQ</span>
              <span className="ml-2 rounded bg-blue-600/15 px-2 py-0.5 text-xs font-semibold text-blue-700 dark:text-blue-300">
                EE04 + EE01 Unified Workspace
              </span>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <label htmlFor="demo-user-select" className="text-xs font-medium text-slate-600 dark:text-slate-300">
              Demo Persona:
            </label>
            <select
              id="demo-user-select"
              value={user.id}
              onChange={(e) => {
                const next = DEMO_USERS.find((u) => u.id === e.target.value);
                if (next) {
                  setUser(next);
                  if (next.role === 'STUDENT' && tab === 'docs') setTab('dashboard');
                }
              }}
              className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium dark:border-slate-700 dark:bg-slate-800"
            >
              {DEMO_USERS.map((u) => (
                <option key={u.id} value={u.id}>
                  {u.full_name}
                </option>
              ))}
            </select>
          </div>
        </div>

        <nav aria-label="Primary" className="mx-auto flex max-w-6xl flex-wrap gap-1 px-4 pb-2">
          <button
            type="button"
            aria-current={tab === 'docs' ? 'page' : undefined}
            onClick={() => setTab('docs')}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium ${
              tab === 'docs'
                ? 'bg-blue-600 text-white'
                : 'text-slate-700 hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-800'
            }`}
          >
            <FolderUp className="h-4 w-4" aria-hidden="true" />
            <span>Document Hub &amp; Converter</span>
          </button>

          <button
            type="button"
            aria-current={tab === 'dashboard' ? 'page' : undefined}
            onClick={() => setTab('dashboard')}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium ${
              tab === 'dashboard'
                ? 'bg-blue-600 text-white'
                : 'text-slate-700 hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-800'
            }`}
          >
            <LayoutDashboard className="h-4 w-4" aria-hidden="true" />
            <span>EE01 Learning Dashboard</span>
          </button>

          <button
            type="button"
            aria-current={tab === 'graph' ? 'page' : undefined}
            onClick={() => setTab('graph')}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium ${
              tab === 'graph'
                ? 'bg-blue-600 text-white'
                : 'text-slate-700 hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-800'
            }`}
          >
            <GitBranch className="h-4 w-4" aria-hidden="true" />
            <span>Concept Knowledge Graph</span>
          </button>

          <button
            type="button"
            aria-current={tab === 'workspace' ? 'page' : undefined}
            onClick={() => setTab('workspace')}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium ${
              tab === 'workspace'
                ? 'bg-blue-600 text-white'
                : 'text-slate-700 hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-800'
            }`}
          >
            <PlayCircle className="h-4 w-4" aria-hidden="true" />
            <span>Adaptive Workspace</span>
          </button>
        </nav>
      </header>

      <main id="main-content" tabIndex={-1} className="mx-auto w-full max-w-6xl flex-1 px-4 py-6">
        {tab === 'docs' && <DocumentHubPage user={user} />}
        {tab === 'dashboard' && (
          <StudentLearningDashboardPage
            user={user}
            onOpenGraph={() => setTab('graph')}
            onOpenWorkspace={(path) => {
              setActivePath(path);
              setTab('workspace');
            }}
          />
        )}
        {tab === 'graph' && <ConceptKnowledgeGraphPage user={user} />}
        {tab === 'workspace' && (
          <AdaptiveLearningWorkspacePage
            user={user}
            path={activePath}
            onRefreshPath={refreshActivePath}
          />
        )}
      </main>
    </div>
  );
}

export default App;
