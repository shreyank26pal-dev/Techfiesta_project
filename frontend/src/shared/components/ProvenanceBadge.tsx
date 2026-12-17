import { CheckCircle2, Sparkles, Compass } from 'lucide-react';

interface ProvenanceBadgeProps {
  provenance: string | null | undefined;
}

export function ProvenanceBadge({ provenance }: ProvenanceBadgeProps) {
  const normalized = (provenance || 'PREDICTED').toUpperCase();

  if (normalized === 'OBSERVED') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-emerald-600/40 bg-emerald-500/10 px-2 py-0.5 text-xs font-medium text-emerald-800 dark:text-emerald-300">
        <CheckCircle2 className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        <span>Observed</span>
      </span>
    );
  }

  if (normalized === 'AI_SUGGESTED') {
    return (
      <span className="inline-flex items-center gap-1 rounded-full border border-violet-600/40 bg-violet-500/10 px-2 py-0.5 text-xs font-medium text-violet-800 dark:text-violet-300">
        <Sparkles className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
        <span>AI Suggested</span>
      </span>
    );
  }

  return (
    <span className="inline-flex items-center gap-1 rounded-full border border-amber-600/40 bg-amber-500/10 px-2 py-0.5 text-xs font-medium text-amber-900 dark:text-amber-300">
      <Compass className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>Estimated</span>
    </span>
  );
}
