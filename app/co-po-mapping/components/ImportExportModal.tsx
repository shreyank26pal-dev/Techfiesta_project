"use client";

import { useState, type ChangeEvent } from "react";
import Button from "../../components/Button";
import type {
  cellKey as cellKeyType,
  CourseMatrixRecord,
  CourseOutcomeItem,
  ProgramOutcomeItem,
} from "../types";
import { cellKey } from "../types";
import { downloadMappingExport } from "../../lib/obeApi";
import styles from "./ImportExportModal.module.css";

export interface ImportExportModalProps {
  course: CourseMatrixRecord;
  readOnly: boolean;
  onClose: () => void;
  onConfirmImport: (
    cos: CourseOutcomeItem[],
    pos: ProgramOutcomeItem[]
  ) => void;
}

interface ParsedPreview {
  cos: CourseOutcomeItem[];
  pos: ProgramOutcomeItem[];
  errors: string[];
}

function escapeXml(value: string): string {
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function buildSpreadsheetMl(course: CourseMatrixRecord): string {
  const coRows = [
    ["co_id", "co_text", "bloom_level"],
    ...course.cos.map((c) => [c.co_id, c.co_text, c.bloom_level]),
  ];
  const poRows = [
    ["po_id", "short_name", "definition", "kind"],
    ...course.pos.map((p) => [p.po_id, p.short_name, p.definition, p.kind]),
  ];
  const mapHeader = ["co_id", ...course.pos.map((p) => p.po_id)];
  const mapRows = [
    mapHeader,
    ...course.cos.map((co) => [
      co.co_id,
      ...course.pos.map((po) => {
        const val = course.cells[cellKey(co.co_id, po.po_id)]?.value;
        return val === "NA" ? "N/A" : (val ?? "");
      }),
    ]),
  ];

  const renderSheet = (name: string, rows: string[][]) =>
    `<Worksheet ss:Name="${escapeXml(name)}"><Table>${rows
      .map(
        (r) =>
          `<Row>${r
            .map(
              (cell) =>
                `<Cell><Data ss:Type="String">${escapeXml(cell)}</Data></Cell>`
            )
            .join("")}</Row>`
      )
      .join("")}</Table></Worksheet>`;

  return `<?xml version="1.0"?>
<?mso-application progid="Excel.Sheet"?>
<Workbook xmlns="urn:schemas-microsoft-com:office:spreadsheet"
  xmlns:ss="urn:schemas-microsoft-com:office:spreadsheet">
  ${renderSheet("CO", coRows)}
  ${renderSheet("PO_PSO", poRows)}
  ${renderSheet("Mapping", mapRows)}
</Workbook>`;
}

function validateParsed(
  cos: CourseOutcomeItem[],
  pos: ProgramOutcomeItem[]
): string[] {
  const errors: string[] = [];
  if (cos.length === 0) errors.push("CO sheet has no rows.");
  if (pos.length === 0) errors.push("PO_PSO sheet has no rows.");

  const coSeen = new Set<string>();
  cos.forEach((c, idx) => {
    if (!c.co_id.trim()) errors.push(`CO row ${idx + 1}: missing CO ID.`);
    else if (coSeen.has(c.co_id.trim()))
      errors.push(`Duplicate CO ID "${c.co_id}".`);
    if (!c.co_text.trim())
      errors.push(`CO row ${idx + 1}: missing CO description.`);
    coSeen.add(c.co_id.trim());
  });

  const poSeen = new Set<string>();
  pos.forEach((p, idx) => {
    if (!p.po_id.trim()) errors.push(`PO/PSO row ${idx + 1}: missing ID.`);
    else if (poSeen.has(p.po_id.trim()))
      errors.push(`Duplicate PO/PSO ID "${p.po_id}".`);
    poSeen.add(p.po_id.trim());
  });

  return errors;
}

function parseSpreadsheetXml(text: string): ParsedPreview | null {
  if (!text.includes("<Workbook")) return null;
  const parser = new DOMParser();
  const doc = parser.parseFromString(text, "application/xml");
  const sheets = Array.from(doc.getElementsByTagName("Worksheet"));

  const readSheet = (sheetName: string): string[][] => {
    const ws = sheets.find(
      (s) =>
        s.getAttribute("ss:Name")?.toLowerCase() === sheetName.toLowerCase()
    );
    if (!ws) return [];
    return Array.from(ws.getElementsByTagName("Row")).map((row) =>
      Array.from(row.getElementsByTagName("Cell")).map(
        (cell) => cell.textContent?.trim() ?? ""
      )
    );
  };

  const coRows = readSheet("CO").slice(1);
  const poRows = readSheet("PO_PSO").slice(1);

  const cos: CourseOutcomeItem[] = coRows.map((r) => ({
    co_id: r[0] ?? "",
    co_text: r[1] ?? "",
    bloom_level: r[2] || "Apply",
  }));

  const pos: ProgramOutcomeItem[] = poRows.map((r) => ({
    po_id: r[0] ?? "",
    short_name: r[1] || r[0] || "",
    definition: r[2] || r[1] || "",
    kind: (r[3]?.toUpperCase() === "PSO" ? "PSO" : "PO") as "PO" | "PSO",
  }));

  return { cos, pos, errors: validateParsed(cos, pos) };
}

function parseCsvFallback(
  text: string,
  existingPos: ProgramOutcomeItem[]
): ParsedPreview {
  const lines = text
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter(Boolean);
  const dataLines = lines.slice(1);
  const cos: CourseOutcomeItem[] = dataLines.map((line) => {
    const [co_id = "", co_text = "", bloom_level = "Apply"] = line
      .split(",")
      .map((s) => s.trim().replace(/^"|"$/g, ""));
    return { co_id, co_text, bloom_level };
  });
  return {
    cos,
    pos: existingPos,
    errors: validateParsed(cos, existingPos),
  };
}

export default function ImportExportModal({
  course,
  readOnly,
  onClose,
  onConfirmImport,
}: ImportExportModalProps) {
  const [preview, setPreview] = useState<ParsedPreview | null>(null);
  const [fileName, setFileName] = useState<string | null>(null);

  const handleDownloadExport = async (format: "xlsx" | "md" = "xlsx") => {
    try {
      const { blob, filename } = await downloadMappingExport(course.course_id, format);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = filename;
      a.click();
      URL.revokeObjectURL(url);
      return;
    } catch {
      // Fallback to client SpreadsheetML when backend is offline
    }
    if (format === "md") return;
    const xml = buildSpreadsheetMl(course);
    const blob = new Blob([xml], {
      type: "application/vnd.ms-excel;charset=utf-8",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${course.course_code}_${course.academic_year}_${course.version}_mapping.xls`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleFileChange = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setFileName(file.name);
    const text = await file.text();
    const xmlParsed = parseSpreadsheetXml(text);
    if (xmlParsed) {
      setPreview(xmlParsed);
      return;
    }
    setPreview(parseCsvFallback(text, course.pos));
  };

  const handleLoadSampleTemplate = () => {
    setFileName("sample_cs304_template.xls");
    const sampleCos: CourseOutcomeItem[] = [
      {
        co_id: "CO1",
        co_text:
          "Formulate finite automata and regular expressions for lexical analysis.",
        bloom_level: "Apply",
      },
      {
        co_id: "CO2",
        co_text:
          "Design context-free grammars and pushdown automata for syntax parsing.",
        bloom_level: "Create",
      },
      {
        co_id: "CO3",
        co_text:
          "Analyze decidability and Turing machine reductions for computational limits.",
        bloom_level: "Analyze",
      },
    ];
    setPreview({
      cos: sampleCos,
      pos: course.pos,
      errors: validateParsed(sampleCos, course.pos),
    });
  };

  return (
    <div className={styles.backdrop} role="dialog" aria-modal="true" aria-label="Import or export Excel mapping">
      <div className={`${styles.modal} aurora-top`}>
        <div className={styles.header}>
          <h2 className="type-title-lg">Import & export Excel</h2>
          <Button variant="tertiary" onClick={onClose}>
            Close
          </Button>
        </div>

        <div className={styles.section}>
          <div className={styles.sectionRow}>
            <h3 className="type-title-md">Export current matrix</h3>
            <div style={{ display: "flex", gap: 8 }}>
              <Button variant="secondary" onClick={() => handleDownloadExport("xlsx")}>
                Export to Excel
              </Button>
              <Button variant="tertiary" onClick={() => handleDownloadExport("md")}>
                Export Markdown
              </Button>
            </div>
          </div>
        </div>

        {!readOnly && (
          <div className={styles.section}>
            <h3 className="type-title-md">Import from template</h3>
            <div className={styles.uploadRow}>
              <label className={styles.fileButton}>
                <span>Choose .xls or .csv file</span>
                <input
                  type="file"
                  accept=".xls,.xml,.csv"
                  onChange={handleFileChange}
                  className={styles.fileInputHidden}
                />
              </label>
              <Button variant="tertiary" onClick={handleLoadSampleTemplate}>
                Load sample template
              </Button>
            </div>

            {preview && (
              <div className={styles.previewBox}>
                <div className={styles.previewHeader}>
                  <span className="type-label-sm">
                    Preview: {fileName} ({preview.cos.length} COs,{" "}
                    {preview.pos.length} PO/PSOs)
                  </span>
                </div>

                {preview.errors.length > 0 && (
                  <ul className={styles.errorList} role="alert">
                    {preview.errors.map((err, i) => (
                      <li key={i}>{err}</li>
                    ))}
                  </ul>
                )}

                <div className={styles.previewTableWrap}>
                  <table className={styles.previewTable}>
                    <thead>
                      <tr>
                        <th>Outcome</th>
                        <th>Statement</th>
                        <th>Bloom</th>
                      </tr>
                    </thead>
                    <tbody>
                      {preview.cos.map((c, idx) => (
                        <tr key={`${c.co_id}-${idx}`}>
                          <td>{c.co_id}</td>
                          <td>{c.co_text}</td>
                          <td>{c.bloom_level}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                <div className={styles.confirmRow}>
                  <Button
                    variant="primary"
                    disabled={preview.errors.length > 0}
                    onClick={() => {
                      onConfirmImport(preview.cos, preview.pos);
                      onClose();
                    }}
                  >
                    Confirm import & generate suggestions
                  </Button>
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
