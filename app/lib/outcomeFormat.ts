export interface BloomLevelOption {
  value: string;
  label: string;
  short: string;
  tier: number;
}

export const BLOOM_LEVELS: BloomLevelOption[] = [
  { value: "L1_REMEMBER", label: "L1 · Remember", short: "Remember", tier: 1 },
  { value: "L2_UNDERSTAND", label: "L2 · Understand", short: "Understand", tier: 2 },
  { value: "L3_APPLY", label: "L3 · Apply", short: "Apply", tier: 3 },
  { value: "L4_ANALYZE", label: "L4 · Analyze", short: "Analyze", tier: 4 },
  { value: "L5_EVALUATE", label: "L5 · Evaluate", short: "Evaluate", tier: 5 },
  { value: "L6_CREATE", label: "L6 · Create", short: "Create", tier: 6 },
];

const BLOOM_NAME_TO_CODE: Record<string, string> = {
  remember: "L1_REMEMBER",
  understand: "L2_UNDERSTAND",
  apply: "L3_APPLY",
  analyze: "L4_ANALYZE",
  analyse: "L4_ANALYZE",
  evaluate: "L5_EVALUATE",
  create: "L6_CREATE",
};

export function normalizeBloomLevel(level?: string | null): string {
  if (!level) return "L3_APPLY";
  const trimmed = level.trim();
  if (BLOOM_LEVELS.some((b) => b.value === trimmed.toUpperCase())) {
    return trimmed.toUpperCase();
  }
  const byName = BLOOM_NAME_TO_CODE[trimmed.toLowerCase()];
  return byName ?? "L3_APPLY";
}

export function formatBloom(level?: string | null): string {
  const code = normalizeBloomLevel(level);
  return BLOOM_LEVELS.find((b) => b.value === code)?.label ?? code;
}

export function bloomTier(level?: string | null): number {
  const code = normalizeBloomLevel(level);
  return BLOOM_LEVELS.find((b) => b.value === code)?.tier ?? 3;
}

export function formatQuality(score?: number | null): string {
  if (typeof score !== "number" || Number.isNaN(score)) return "—";
  const pct = score <= 1 ? score * 100 : score;
  return `${Math.round(pct)}%`;
}

export function qualityPct(score?: number | null): number {
  if (typeof score !== "number" || Number.isNaN(score)) return 0;
  const pct = score <= 1 ? score * 100 : score;
  return Math.max(0, Math.min(100, Math.round(pct)));
}

export function coNumber(code: string): number {
  const match = /(\d+)/.exec(code);
  return match ? Number(match[1]) : 0;
}

export function sortByCoNumber<T extends { co_code: string }>(items: T[]): T[] {
  return [...items].sort((a, b) => {
    const diff = coNumber(a.co_code) - coNumber(b.co_code);
    return diff !== 0 ? diff : a.co_code.localeCompare(b.co_code);
  });
}
