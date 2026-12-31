import {
  cellKey,
  computeDisagreementGap,
  type CourseMatrixRecord,
  type ValidationFlag,
  type ValidationFlagType,
} from "./types";

export const FLAG_TYPE_LABELS: Record<ValidationFlagType, string> = {
  CO_NO_MAPPING: "CO with no mapping",
  PO_NO_CO: "PO/PSO with no CO mapped",
  CO_ALL_NA: "CO that is all N/A",
  UNEXPLAINED_MAJOR_DISAGREEMENT: "Unexplained major disagreement",
  MISSING_OR_DUPLICATE_ID: "Missing or duplicate IDs",
};

export function validateCourseMatrix(
  course: CourseMatrixRecord
): { flags: ValidationFlag[]; cellFlags: Record<string, string[]> } {
  const flags: ValidationFlag[] = [];
  const cellFlags: Record<string, string[]> = {};

  const pushCellFlag = (coId: string, poId: string, reason: string) => {
    const key = cellKey(coId, poId);
    if (!cellFlags[key]) cellFlags[key] = [];
    cellFlags[key].push(reason);
  };

  // 1. Missing or duplicate CO IDs
  const seenCos = new Set<string>();
  course.cos.forEach((co, index) => {
    const id = co.co_id.trim();
    if (!id) {
      flags.push({
        id: `missing-co-${index}`,
        type: "MISSING_OR_DUPLICATE_ID",
        label: FLAG_TYPE_LABELS.MISSING_OR_DUPLICATE_ID,
        message: `Row ${index + 1} is missing a CO identifier.`,
        co_id: co.co_id,
        blocking: true,
      });
    } else if (seenCos.has(id)) {
      flags.push({
        id: `dup-co-${id}-${index}`,
        type: "MISSING_OR_DUPLICATE_ID",
        label: FLAG_TYPE_LABELS.MISSING_OR_DUPLICATE_ID,
        message: `Duplicate outcome identifier "${id}" found in course outcomes.`,
        co_id: id,
        blocking: true,
      });
    }
    seenCos.add(id);
  });

  // Missing or duplicate PO/PSO IDs
  const seenPos = new Set<string>();
  course.pos.forEach((po, index) => {
    const id = po.po_id.trim();
    if (!id) {
      flags.push({
        id: `missing-po-${index}`,
        type: "MISSING_OR_DUPLICATE_ID",
        label: FLAG_TYPE_LABELS.MISSING_OR_DUPLICATE_ID,
        message: `Column ${index + 1} is missing a PO/PSO identifier.`,
        po_id: po.po_id,
        blocking: true,
      });
    } else if (seenPos.has(id)) {
      flags.push({
        id: `dup-po-${id}-${index}`,
        type: "MISSING_OR_DUPLICATE_ID",
        label: FLAG_TYPE_LABELS.MISSING_OR_DUPLICATE_ID,
        message: `Duplicate outcome identifier "${id}" found in PO/PSO columns.`,
        po_id: id,
        blocking: true,
      });
    }
    seenPos.add(id);
  });

  // 2. CO with no mapping / CO that is all N/A
  course.cos.forEach((co) => {
    if (!co.co_id.trim() || course.pos.length === 0) return;
    const rowCells = course.pos.map(
      (po) => course.cells[cellKey(co.co_id, po.po_id)]
    );
    const nonNull = rowCells.filter((c) => c && c.value !== null);
    const numericCount = nonNull.filter(
      (c) => c && (c.value === "1" || c.value === "2" || c.value === "3")
    ).length;

    if (nonNull.length === 0) {
      const msg = `${co.co_id} has no mapped values across any PO or PSO.`;
      flags.push({
        id: `co-empty-${co.co_id}`,
        type: "CO_NO_MAPPING",
        label: FLAG_TYPE_LABELS.CO_NO_MAPPING,
        message: msg,
        co_id: co.co_id,
        po_id: course.pos[0]?.po_id,
        blocking: true,
      });
      if (course.pos[0]) {
        pushCellFlag(co.co_id, course.pos[0].po_id, msg);
      }
    } else if (numericCount === 0 && nonNull.length === course.pos.length) {
      const msg = `${co.co_id} is marked N/A across every PO and PSO.`;
      flags.push({
        id: `co-all-na-${co.co_id}`,
        type: "CO_ALL_NA",
        label: FLAG_TYPE_LABELS.CO_ALL_NA,
        message: msg,
        co_id: co.co_id,
        po_id: course.pos[0]?.po_id,
        blocking: true,
      });
      if (course.pos[0]) {
        pushCellFlag(co.co_id, course.pos[0].po_id, msg);
      }
    }
  });

  // 3. PO/PSO with no CO mapped
  course.pos.forEach((po) => {
    if (!po.po_id.trim() || course.cos.length === 0) return;
    const hasMapping = course.cos.some((co) => {
      const c = course.cells[cellKey(co.co_id, po.po_id)];
      return c && (c.value === "1" || c.value === "2" || c.value === "3");
    });
    if (!hasMapping) {
      const msg = `No CO maps to ${po.po_id} (${po.short_name}).`;
      flags.push({
        id: `po-unmapped-${po.po_id}`,
        type: "PO_NO_CO",
        label: FLAG_TYPE_LABELS.PO_NO_CO,
        message: msg,
        co_id: course.cos[0]?.co_id,
        po_id: po.po_id,
        blocking: true,
      });
      if (course.cos[0]) {
        pushCellFlag(course.cos[0].co_id, po.po_id, msg);
      }
    }
  });

  // 4. Unexplained major disagreement
  course.cos.forEach((co) => {
    course.pos.forEach((po) => {
      const c = course.cells[cellKey(co.co_id, po.po_id)];
      if (!c || c.value === null) return;
      const gap = computeDisagreementGap(c.value, c.ai_value);
      if (
        c.source === "edited" &&
        gap.severity === "major" &&
        (!c.notes || c.notes.trim().length === 0)
      ) {
        const msg = `${co.co_id} × ${po.po_id} differs from suggested value (${c.ai_value} → ${c.value}) without faculty notes.`;
        flags.push({
          id: `major-diff-${co.co_id}-${po.po_id}`,
          type: "UNEXPLAINED_MAJOR_DISAGREEMENT",
          label: FLAG_TYPE_LABELS.UNEXPLAINED_MAJOR_DISAGREEMENT,
          message: msg,
          co_id: co.co_id,
          po_id: po.po_id,
          blocking: true,
        });
        pushCellFlag(co.co_id, po.po_id, msg);
      }
    });
  });

  return { flags, cellFlags };
}
