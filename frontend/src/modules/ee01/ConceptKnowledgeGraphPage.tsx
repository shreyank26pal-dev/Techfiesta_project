import { useEffect, useMemo, useState } from 'react';
import { AlertTriangle, CheckCircle2, GitBranch, TrendingUp } from 'lucide-react';
import { ProvenanceBadge } from '../../shared/components/ProvenanceBadge';
import type { ConceptGraphResponse, ConceptNodeDTO, DemoUser } from '../../shared/types/contracts';
import { CS301_COURSE_ID, fetchCourseConceptGraph } from './api';

interface Props {
  user: DemoUser;
}

interface PositionedNode extends ConceptNodeDTO {
  x: number;
  y: number;
  layer: number;
}

function computeTopologicalLayout(graph: ConceptGraphResponse): PositionedNode[] {
  const depthMap: Record<string, number> = {};
  graph.nodes.forEach((n) => {
    depthMap[n.id] = 0;
  });

  // Relax longest path from prerequisites to compute DAG column layer
  for (let pass = 0; pass < graph.nodes.length; pass += 1) {
    let changed = false;
    for (const edge of graph.edges) {
      const candidate = (depthMap[edge.prerequisite_concept_id] ?? 0) + 1;
      if (candidate > (depthMap[edge.dependent_concept_id] ?? 0)) {
        depthMap[edge.dependent_concept_id] = candidate;
        changed = true;
      }
    }
    if (!changed) break;
  }

  const byLayer: Record<number, ConceptNodeDTO[]> = {};
  graph.nodes.forEach((n) => {
    const l = depthMap[n.id] ?? 0;
    if (!byLayer[l]) byLayer[l] = [];
    byLayer[l].push(n);
  });

  const colWidth = 210;
  const rowHeight = 96;
  const positioned: PositionedNode[] = [];

  Object.entries(byLayer).forEach(([layerStr, nodes]) => {
    const layer = Number(layerStr);
    nodes.forEach((node, rowIdx) => {
      positioned.push({
        ...node,
        layer,
        x: 24 + layer * colWidth,
        y: 28 + rowIdx * rowHeight,
      });
    });
  });

  return positioned;
}

function nodeAppearance(score: number | null) {
  if (score === null) {
    return {
      fill: 'rgba(100, 116, 139, 0.14)',
      stroke: '#64748b',
      status: 'Untested',
      Icon: TrendingUp,
    };
  }
  if (score < 0.45) {
    return {
      fill: 'rgba(225, 29, 72, 0.16)',
      stroke: '#e11d48',
      status: 'Gap / Needs Foundation',
      Icon: AlertTriangle,
    };
  }
  if (score < 0.72) {
    return {
      fill: 'rgba(217, 119, 6, 0.16)',
      stroke: '#d97706',
      status: 'Developing',
      Icon: TrendingUp,
    };
  }
  return {
    fill: 'rgba(5, 150, 105, 0.16)',
    stroke: '#059669',
    status: 'Mastered',
    Icon: CheckCircle2,
  };
}

export function ConceptKnowledgeGraphPage({ user }: Props) {
  const [graph, setGraph] = useState<ConceptGraphResponse | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const targetStudent = user.role === 'STUDENT' ? user.id : 'stu-aarav';
    fetchCourseConceptGraph(user, CS301_COURSE_ID, targetStudent)
      .then((res) => {
        if (active) {
          setGraph(res);
          const weak = res.nodes.find((n) => n.slug === 'pointers') || res.nodes[0];
          setSelectedId(weak?.id || null);
        }
      })
      .catch((err: Error) => {
        if (active) setError(err.message);
      });
    return () => {
      active = false;
    };
  }, [user]);

  const layout = useMemo(() => (graph ? computeTopologicalLayout(graph) : []), [graph]);
  const posById = useMemo(() => Object.fromEntries(layout.map((n) => [n.id, n])), [layout]);

  const maxLayer = useMemo(() => Math.max(0, ...layout.map((n) => n.layer)), [layout]);
  const maxY = useMemo(() => Math.max(360, ...layout.map((n) => n.y + 92)), [layout]);
  const svgWidth = Math.max(900, (maxLayer + 1) * 210 + 24);

  const selectedNode = selectedId ? posById[selectedId] : null;
  const prereqsOfSelected = useMemo(() => {
    if (!graph || !selectedId) return [];
    return graph.edges
      .filter((e) => e.dependent_concept_id === selectedId)
      .map((e) => posById[e.prerequisite_concept_id])
      .filter(Boolean);
  }, [graph, selectedId, posById]);

  if (error) {
    return (
      <div role="alert" className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-4 text-sm">
        {error}
      </div>
    );
  }

  if (!graph) {
    return <p className="text-sm text-slate-600 dark:text-slate-300">Loading NetworkX Concept DAG...</p>;
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="flex items-center gap-2 text-2xl font-bold tracking-tight">
          <GitBranch className="h-6 w-6 text-blue-600" aria-hidden="true" />
          <span>CS301 Concept Dependency Knowledge Graph</span>
        </h1>
        <p className="mt-1 text-sm text-slate-600 dark:text-slate-300">
          Directed Acyclic Graph (NetworkX) linking prerequisites to Course Outcomes.{' '}
          {user.role !== 'STUDENT' && 'Previewing Aarav Sharma mastery overlay.'}
        </p>
      </div>

      {/* Color + Icon + Text Legend */}
      <div className="flex flex-wrap items-center gap-4 text-xs">
        <span className="inline-flex items-center gap-1.5 rounded-full border border-rose-600/40 bg-rose-500/10 px-2.5 py-1 font-medium text-rose-800 dark:text-rose-300">
          <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Needs Foundation (&lt;45%)</span>
        </span>
        <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-600/40 bg-amber-500/10 px-2.5 py-1 font-medium text-amber-900 dark:text-amber-300">
          <TrendingUp className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Developing (45–71%)</span>
        </span>
        <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-600/40 bg-emerald-500/10 px-2.5 py-1 font-medium text-emerald-800 dark:text-emerald-300">
          <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Mastered (≥72%)</span>
        </span>
      </div>

      {/* Visual DAG */}
      <div className="card-surface overflow-x-auto rounded-xl border border-slate-200 bg-white p-3 dark:border-slate-800 dark:bg-slate-900">
        <svg
          role="img"
          aria-label="CS301 Concept Dependency Graph showing prerequisite flow from Variables and Arrays through Pointers, Linked Lists, Stacks, Trees, and Graphs"
          viewBox={`0 0 ${svgWidth} ${maxY}`}
          className="min-w-[820px] w-full h-auto"
        >
          <title>CS301 Concept Dependency Graph</title>
          <defs>
            <marker id="dag-arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto">
              <path d="M 0 1 L 10 5 L 0 9 z" fill="#64748b" />
            </marker>
          </defs>

          {graph.edges.map((e) => {
            const from = posById[e.prerequisite_concept_id];
            const to = posById[e.dependent_concept_id];
            if (!from || !to) return null;
            const x1 = from.x + 168;
            const y1 = from.y + 34;
            const x2 = to.x - 4;
            const y2 = to.y + 34;
            const cx = (x1 + x2) / 2;
            return (
              <path
                key={e.id}
                d={`M ${x1} ${y1} C ${cx} ${y1}, ${cx} ${y2}, ${x2} ${y2}`}
                fill="none"
                stroke="#64748b"
                strokeWidth="1.6"
                markerEnd="url(#dag-arrow)"
              />
            );
          })}

          {layout.map((node) => {
            const app = nodeAppearance(node.mastery_score);
            const isSel = node.id === selectedId;
            return (
              <g
                key={node.id}
                onClick={() => setSelectedId(node.id)}
                className="cursor-pointer"
              >
                <rect
                  x={node.x}
                  y={node.y}
                  width={168}
                  height={68}
                  rx={10}
                  fill={app.fill}
                  stroke={app.stroke}
                  strokeWidth={isSel ? 3 : 1.5}
                />
                <text
                  x={node.x + 10}
                  y={node.y + 23}
                  fill="currentColor"
                  fontSize="12"
                  fontWeight="600"
                >
                  {node.name.length > 21 ? `${node.name.slice(0, 20)}…` : node.name}
                </text>
                <text x={node.x + 10} y={node.y + 42} fill="#64748b" fontSize="11">
                  {node.co_codes.join(', ')} · {node.mastery_score !== null ? `${Math.round(node.mastery_score * 100)}%` : 'Untested'}
                </text>
                <text x={node.x + 10} y={node.y + 57} fill={app.stroke} fontSize="11" fontWeight="600">
                  {app.status}
                </text>
              </g>
            );
          })}
        </svg>
      </div>

      {/* Keyboard-Accessible Concept Selector + Detail Inspector */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="card-surface rounded-xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900">
          <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
            Select Concept (Keyboard Accessible)
          </h2>
          <div className="mt-3 flex flex-wrap gap-2">
            {layout.map((n) => (
              <button
                key={n.id}
                type="button"
                aria-pressed={n.id === selectedId}
                onClick={() => setSelectedId(n.id)}
                className={`rounded-md border px-2.5 py-1.5 text-xs font-medium transition-colors ${
                  n.id === selectedId
                    ? 'border-blue-600 bg-blue-600 text-white'
                    : 'border-slate-300 bg-slate-50 text-slate-800 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200'
                }`}
              >
                {n.name}
              </button>
            ))}
          </div>
        </div>

        {selectedNode && (
          <div className="card-surface lg:col-span-2 rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-lg font-bold">{selectedNode.name}</h2>
              <div className="flex items-center gap-2">
                <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-xs dark:bg-slate-800">
                  {selectedNode.co_codes.join(', ')}
                </span>
                <ProvenanceBadge provenance={selectedNode.provenance} />
              </div>
            </div>
            <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">{selectedNode.description}</p>

            <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div className="rounded-lg border border-slate-200 p-3 dark:border-slate-800">
                <p className="text-xs font-semibold uppercase text-slate-500">Current Mastery</p>
                <p className="mt-1 text-2xl font-bold tabular-nums">
                  {selectedNode.mastery_score !== null ? `${Math.round(selectedNode.mastery_score * 100)}%` : 'Untested'}
                </p>
              </div>
              <div className="rounded-lg border border-slate-200 p-3 dark:border-slate-800">
                <p className="text-xs font-semibold uppercase text-slate-500">Direct Prerequisites</p>
                <p className="mt-1 text-sm">
                  {prereqsOfSelected.length > 0
                    ? prereqsOfSelected.map((p) => p.name).join(', ')
                    : 'Foundational entry concept'}
                </p>
              </div>
            </div>

            {selectedNode.learning_resources.length > 0 && (
              <div className="mt-4">
                <h3 className="text-xs font-semibold uppercase text-slate-500">Curriculum Study Resources</h3>
                <ul className="mt-2 space-y-1.5 text-sm">
                  {selectedNode.learning_resources.map((r, i) => (
                    <li key={i} className="rounded-md bg-slate-50 px-3 py-2 dark:bg-slate-800/60">
                      <span className="font-medium">{r.title}</span>
                      {r.summary && <span className="text-slate-600 dark:text-slate-300"> — {r.summary}</span>}
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
