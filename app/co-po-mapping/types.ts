/**
 * Shared contract types aligned with CONTRACTS.md & EE04 CO-PO/PSO Matrix brief.
 */

export type UserRole = "FACULTY" | "HOD";

export interface CurrentActor {
  id: string;
  name: string;
  role: UserRole;
  is_coordinator: boolean;
}

/**
 * Canonical CONTRACTS.md CorrelationLevel: 0 | 1 | 2 | 3.
 * In this matrix, UI "NA" maps to 0 (excluded from attainment calculations, not numeric zero).
 */
export type ContractCorrelationLevel = 0 | 1 | 2 | 3;

export type CellValue = "3" | "2" | "1" | "NA" | null;
export type CellSource = "ai" | "manual" | "edited";

export type CourseStatus = "Draft" | "Submitted" | "Approved" | "Locked";

export type ValidationFlagType =
  | "CO_NO_MAPPING"
  | "PO_NO_CO"
  | "CO_ALL_NA"
  | "UNEXPLAINED_MAJOR_DISAGREEMENT"
  | "MISSING_OR_DUPLICATE_ID";

export interface ValidationFlag {
  id: string;
  type: ValidationFlagType;
  label: string;
  message: string;
  co_id?: string;
  po_id?: string;
  blocking: boolean;
}

export interface MappingCell {
  co_id: string;
  co_text: string;
  bloom_level: string;
  po_id: string;
  value: CellValue;
  source: CellSource;
  ai_value: Exclude<CellValue, null>;
  rationale: string;
  notes?: string;
  validation_flags: string[];
}

export interface CourseOutcomeItem {
  co_id: string;
  co_text: string;
  bloom_level: string;
}

export interface ProgramOutcomeItem {
  po_id: string;
  short_name: string;
  definition: string;
  kind: "PO" | "PSO";
}

export interface CourseMatrixRecord {
  course_id: string;
  course_code: string;
  course_title: string;
  academic_year: string;
  version: string;
  department: string;
  coordinator_name: string;
  status: CourseStatus;
  approved_at?: string;
  hod_comment?: string;
  cos: CourseOutcomeItem[];
  pos: ProgramOutcomeItem[];
  cells: Record<string, MappingCell>;
}

export function cellKey(coId: string, poId: string): string {
  return `${coId}::${poId}`;
}

export function toContractCorrelationLevel(
  value: CellValue
): ContractCorrelationLevel | null {
  if (value === null) return null;
  if (value === "NA") return 0;
  return Number(value) as 1 | 2 | 3;
}

export function computeDisagreementGap(
  manualValue: CellValue,
  aiValue: Exclude<CellValue, null>
): { differs: boolean; steps: number; severity: "none" | "minor" | "major" } {
  if (manualValue === null || manualValue === aiValue) {
    return { differs: false, steps: 0, severity: "none" };
  }
  const rank = (v: Exclude<CellValue, null>): number =>
    v === "NA" ? 0 : Number(v);
  const steps = Math.abs(rank(manualValue) - rank(aiValue));
  return {
    differs: true,
    steps,
    severity: steps >= 2 ? "major" : "minor",
  };
}
