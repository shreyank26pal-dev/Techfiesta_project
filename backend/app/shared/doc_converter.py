"""Unified document parsing (with RapidOCR scanned-PDF fallback), routing, and conversion."""

import base64
import csv
import io
import json
import re
import zipfile
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from functools import lru_cache
from html import escape as html_escape
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill
import pandas as pd
from PIL import Image
import pymupdf
from rapidocr_onnxruntime import RapidOCR
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer


SUPPORTED_INPUT_EXTENSIONS = {"pdf", "docx", "csv", "xlsx", "md", "txt", "json", "png", "jpg", "jpeg", "webp"}
SUPPORTED_OUTPUT_FORMATS = {"txt", "md", "json", "csv", "xlsx", "pdf"}


@lru_cache(maxsize=1)
def _get_ocr_engine() -> RapidOCR:
    """Lazy-load singleton RapidOCR ONNX engine."""
    return RapidOCR()


@dataclass
class ParsedDocument:
    """Normalized representation of any uploaded academic document."""

    detected_extension: str
    raw_text: str
    tables: list[dict[str, Any]]
    sections: list[dict[str, str]]
    page_count: int
    has_images_or_diagrams: bool = False
    diagram_pages: list[int] = field(default_factory=list)
    diagram_previews_b64: list[dict[str, Any]] = field(default_factory=list)
    recommended_llm: str = "qwen"


@dataclass
class RoutingDecision:
    """Target module & pipeline stage where an uploaded file should be routed."""

    doc_type: str
    target_destination: str
    confidence: float
    reason: str


def _extract_docx_text(raw_bytes: bytes) -> str:
    """Extract paragraph text from a DOCX archive using Python stdlib XML."""
    with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
        if "word/document.xml" not in zf.namelist():
            return ""
        xml_bytes = zf.read("word/document.xml")
    root = ET.fromstring(xml_bytes)
    paragraphs: list[str] = []
    ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    for para in root.iter(f"{ns}p"):
        runs = [node.text for node in para.iter(f"{ns}t") if node.text]
        line = "".join(runs).strip()
        if line:
            paragraphs.append(line)
    return "\n".join(paragraphs)


def _ocr_image_bytes(png_bytes: bytes) -> tuple[str, float]:
    """Run RapidOCR and sort recognized lines top-to-bottom."""
    ocr = _get_ocr_engine()
    res, _ = ocr(png_bytes)
    if not res:
        return "", 0.0

    # Sort by vertical bucket (12px) then horizontal coordinate
    ordered = sorted(res, key=lambda item: (int(item[0][0][1] // 12), item[0][0][0]))
    lines = [str(item[1]).strip() for item in ordered if str(item[1]).strip()]
    scores = [float(item[2]) for item in ordered if len(item) > 2]
    avg_score = sum(scores) / len(scores) if scores else 0.0
    # Reward multi-word alphabetic lines so upright orientation beats mirrored/vertical noise
    alpha_words = sum(1 for ln in lines for w in ln.split() if len(w) >= 3 and w.isalpha())
    quality = avg_score + min(1.0, alpha_words / 25.0)
    return "\n".join(lines), quality


def _ocr_pdf_page(page: pymupdf.Page, preferred_angle: int | None = None) -> tuple[str, int]:
    """Render a scanned PDF page and detect best upright orientation for OCR."""
    if preferred_angle is not None:
        pix = page.get_pixmap(dpi=150)
        base_img = Image.open(io.BytesIO(pix.tobytes("png")))
        rotated = base_img if preferred_angle == 0 else base_img.rotate(preferred_angle, expand=True)
        buf = io.BytesIO()
        rotated.save(buf, format="PNG")
        txt, _ = _ocr_image_bytes(buf.getvalue())
        return txt, preferred_angle

    # Fast orientation probe at 110 DPI on first scanned page
    probe_pix = page.get_pixmap(dpi=110)
    probe_img = Image.open(io.BytesIO(probe_pix.tobytes("png")))
    best_quality = -1.0
    best_angle = 0
    for angle in (0, -90, 90, 180):
        rotated = probe_img if angle == 0 else probe_img.rotate(angle, expand=True)
        buf = io.BytesIO()
        rotated.save(buf, format="PNG")
        _, qual = _ocr_image_bytes(buf.getvalue())
        if qual > best_quality:
            best_quality = qual
            best_angle = angle
        if qual >= 1.75:
            break

    pix = page.get_pixmap(dpi=150)
    base_img = Image.open(io.BytesIO(pix.tobytes("png")))
    final_img = base_img if best_angle == 0 else base_img.rotate(best_angle, expand=True)
    buf = io.BytesIO()
    final_img.save(buf, format="PNG")
    txt, _ = _ocr_image_bytes(buf.getvalue())
    return txt, best_angle


def _split_sections(text: str) -> list[dict[str, str]]:
    """Split extracted text into logical sections using Markdown/unit/page headings."""
    lines = text.splitlines()
    sections: list[dict[str, str]] = []
    current_title = "Overview"
    buffer: list[str] = []

    heading_pattern = re.compile(
        r"^(#{1,4}\s+.+|---\s*Page\s+\d+\s*---|Unit\s+[IVX\d]+[:.\s-].*|Module\s+\d+[:.\s-].*|CO\d+[:.\s-].*)",
        re.IGNORECASE,
    )
    for line in lines:
        stripped = line.strip()
        if heading_pattern.match(stripped) and len(stripped) <= 120:
            if buffer:
                sections.append({"heading": current_title, "content": "\n".join(buffer).strip()})
                buffer = []
            current_title = stripped.strip("#- ").strip()
        else:
            buffer.append(line)

    if buffer or not sections:
        sections.append({"heading": current_title, "content": "\n".join(buffer).strip()})
    return sections


def parse_document_bytes(filename: str, raw_bytes: bytes) -> ParsedDocument:
    """Parse PDF (with OCR fallback), DOCX, CSV, XLSX, MD, TXT, or JSON."""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else "txt"
    if ext not in SUPPORTED_INPUT_EXTENSIONS:
        ext = "txt"

    raw_text = ""
    tables: list[dict[str, Any]] = []
    page_count = 1
    diagram_pages: list[int] = []
    diagram_previews_b64: list[dict[str, Any]] = []

    if ext in {"png", "jpg", "jpeg", "webp"}:
        img = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        png_bytes = buf.getvalue()
        raw_text, _ = _ocr_image_bytes(png_bytes)
        diagram_pages = [1]
        diagram_previews_b64.append(
            {
                "page": 1,
                "mime_type": "image/png",
                "data_b64": base64.b64encode(png_bytes).decode("ascii"),
            }
        )

    elif ext == "pdf":
        doc = pymupdf.open(stream=raw_bytes, filetype="pdf")
        page_count = len(doc)
        pages_text: list[str] = []
        locked_ocr_angle: int | None = None
        for idx, page in enumerate(doc, start=1):
            raw_page_text = page.get_text("text").strip()
            has_bitmap = len(page.get_images(full=True)) > 0
            has_vectors = len(page.get_drawings()) >= 8
            is_scanned = len(raw_page_text) < 40
            text = raw_page_text
            if is_scanned:
                ocr_text, locked_ocr_angle = _ocr_pdf_page(page, preferred_angle=locked_ocr_angle)
                if ocr_text:
                    text = ocr_text
            if has_bitmap or has_vectors or is_scanned:
                diagram_pages.append(idx)
                if len(diagram_previews_b64) < 3:
                    pix = page.get_pixmap(dpi=110)
                    diagram_previews_b64.append(
                        {
                            "page": idx,
                            "mime_type": "image/png",
                            "data_b64": base64.b64encode(pix.tobytes("png")).decode("ascii"),
                        }
                    )
            pages_text.append(f"--- Page {idx} ---\n{text}")
        raw_text = "\n\n".join(pages_text).strip()
        doc.close()

    elif ext == "docx":
        raw_text = _extract_docx_text(raw_bytes)
        with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
            media_files = [n for n in zf.namelist() if n.startswith("word/media/") and n.lower().endswith((".png", ".jpg", ".jpeg", ".webp"))]
            if media_files:
                diagram_pages = [1]
                for m_name in media_files[:2]:
                    try:
                        img = Image.open(io.BytesIO(zf.read(m_name))).convert("RGB")
                        buf = io.BytesIO()
                        img.save(buf, format="PNG")
                        diagram_previews_b64.append(
                            {
                                "page": 1,
                                "mime_type": "image/png",
                                "data_b64": base64.b64encode(buf.getvalue()).decode("ascii"),
                            }
                        )
                    except Exception:
                        pass

    elif ext == "csv":
        decoded = raw_bytes.decode("utf-8", errors="replace")
        df = pd.read_csv(io.StringIO(decoded))
        tables.append(
            {
                "sheet_name": "csv_data",
                "columns": [str(c) for c in df.columns.tolist()],
                "rows": df.fillna("").astype(str).to_dict(orient="records"),
            }
        )
        raw_text = df.to_string(index=False)

    elif ext == "xlsx":
        excel_file = pd.ExcelFile(io.BytesIO(raw_bytes))
        page_count = len(excel_file.sheet_names)
        text_parts: list[str] = []
        for sheet in excel_file.sheet_names:
            df = excel_file.parse(sheet)
            tables.append(
                {
                    "sheet_name": str(sheet),
                    "columns": [str(c) for c in df.columns.tolist()],
                    "rows": df.fillna("").astype(str).to_dict(orient="records"),
                }
            )
            text_parts.append(f"### Sheet: {sheet}\n{df.to_string(index=False)}")
        raw_text = "\n\n".join(text_parts)

    elif ext == "json":
        decoded = raw_bytes.decode("utf-8", errors="replace")
        parsed_json = json.loads(decoded)
        raw_text = json.dumps(parsed_json, indent=2)
        if isinstance(parsed_json, list) and parsed_json and isinstance(parsed_json[0], dict):
            cols = list(parsed_json[0].keys())
            tables.append({"sheet_name": "json_records", "columns": cols, "rows": parsed_json})

    else:  # md / txt
        raw_text = raw_bytes.decode("utf-8", errors="replace")
        md_rows = [ln.strip() for ln in raw_text.splitlines() if ln.strip().startswith("|") and ln.strip().endswith("|")]
        if len(md_rows) >= 2:
            headers = [c.strip() for c in md_rows[0].strip("|").split("|")]
            data_rows = []
            for row_line in md_rows[2:]:
                vals = [c.strip() for c in row_line.strip("|").split("|")]
                if len(vals) == len(headers):
                    data_rows.append(dict(zip(headers, vals)))
            if data_rows:
                tables.append({"sheet_name": "markdown_table", "columns": headers, "rows": data_rows})

    has_diagrams = len(diagram_pages) > 0 or len(diagram_previews_b64) > 0
    return ParsedDocument(
        detected_extension=ext,
        raw_text=raw_text,
        tables=tables,
        sections=_split_sections(raw_text),
        page_count=page_count,
        has_images_or_diagrams=has_diagrams,
        diagram_pages=diagram_pages,
        diagram_previews_b64=diagram_previews_b64,
        recommended_llm="gemini" if has_diagrams else "qwen",
    )


def classify_and_route_document(
    filename: str, parsed: ParsedDocument, requested_doc_type: str = "AUTO"
) -> RoutingDecision:
    """Sort an uploaded document directly to its target module/feature destination."""
    explicit_map = {
        "SYLLABUS": ("1.1_CO_SETTING", "Explicitly uploaded as course syllabus for 1.1 CO Setting."),
        "OLDER_ATTAINMENT": ("1.1_CO_SETTING", "Historical CO attainment rates routed to 1.1 retrospective analysis."),
        "CO_DRAFT": ("1.1_CO_SETTING", "CO draft routed directly to 1.1 diagnostics & refinement."),
        "CO_PO_MATRIX": ("1.2_CO_PO_MAPPING", "CO-PO-PSO mapping matrix routed to 1.2 Mapping."),
        "PO_PSO_DEFINITIONS": ("1.2_CO_PO_MAPPING", "Program Outcome definitions routed to 1.2 & Core Registry."),
        "LESSON_PLAN": ("2.0_TEACHING_ALIGNMENT", "Lesson plan routed to EE04 Teaching Alignment."),
        "STUDY_MATERIAL": ("2.0_TEACHING_ALIGNMENT", "Study material routed to EE04 Teaching Alignment & EE01."),
        "QUESTION_PAPER": ("2.1_ASSESSMENT_ALIGNMENT", "Question paper routed to EE04 Assessment Alignment."),
        "RUBRIC": ("2.1_ASSESSMENT_ALIGNMENT", "Assessment rubric routed to EE04 Assessment Alignment."),
        "MARKSHEET": ("4.1_STUDENT_MARKS", "Student marksheet routed to EE04 Attainment & EE07 Early Warning."),
        "EXIT_SURVEY": ("4.2_INDIRECT_ATTAINMENT", "Course exit survey routed to EE04 Indirect Attainment."),
    }

    req_upper = requested_doc_type.upper().strip()
    if req_upper != "AUTO" and req_upper in explicit_map:
        dest, reason = explicit_map[req_upper]
        return RoutingDecision(doc_type=req_upper, target_destination=dest, confidence=1.0, reason=reason)

    haystack = f"{filename.lower()} {parsed.raw_text[:2500].lower()}"
    cols_flat = " ".join(c.lower() for t in parsed.tables for c in t.get("columns", []))

    if any(k in cols_flat for k in ["roll", "marks", "q1", "q1a", "student_id"]) or "marksheet" in haystack:
        return RoutingDecision(
            doc_type="MARKSHEET",
            target_destination="4.1_STUDENT_MARKS",
            confidence=0.92,
            reason="Detected student roll/question marks columns; routed directly to Attainment & Early Warning.",
        )
    if any(k in haystack for k in ["co1", "po1", "pso1"]) and any(k in cols_flat for k in ["po1", "po2", "pso1"]):
        return RoutingDecision(
            doc_type="CO_PO_MATRIX",
            target_destination="1.2_CO_PO_MAPPING",
            confidence=0.90,
            reason="Detected CO x PO/PSO correlation matrix columns; routed directly to 1.2 CO-PO Mapping.",
        )
    if any(k in haystack for k in ["maximum marks", "attempt any", "q.1", "question paper", "time:"]):
        return RoutingDecision(
            doc_type="QUESTION_PAPER",
            target_destination="2.1_ASSESSMENT_ALIGNMENT",
            confidence=0.88,
            reason="Detected exam question paper cues; routed directly to 2.1 Assessment Alignment.",
        )
    if any(k in haystack for k in ["lesson plan", "lecture no", "teaching plan", "pedagogy"]):
        return RoutingDecision(
            doc_type="LESSON_PLAN",
            target_destination="2.0_TEACHING_ALIGNMENT",
            confidence=0.86,
            reason="Detected lecture/lesson schedule cues; routed directly to Teaching Alignment.",
        )
    if any(k in haystack for k in ["attainment %", "previous attainment", "older co", "cohort score"]):
        return RoutingDecision(
            doc_type="OLDER_ATTAINMENT",
            target_destination="1.1_CO_SETTING",
            confidence=0.84,
            reason="Detected historical CO attainment figures; routed to 1.1 retrospective input.",
        )
    if any(k in haystack for k in ["unit i", "unit 1", "syllabus", "course objectives", "text books", "course outcomes"]):
        return RoutingDecision(
            doc_type="SYLLABUS",
            target_destination="1.1_CO_SETTING",
            confidence=0.90,
            reason="Detected syllabus units/objectives; routed directly to 1.1 CO Setting.",
        )

    return RoutingDecision(
        doc_type="CO_DRAFT",
        target_destination="1.1_CO_SETTING",
        confidence=0.65,
        reason="Defaulted to 1.1 CO Setting draft/text input for coordinator review.",
    )


def _ascii_safe(text: str) -> str:
    """Normalize punctuation so built-in PDF Helvetica renders cleanly without missing glyphs."""
    return (
        text.replace("→", "->")
        .replace("—", "-")
        .replace("–", "-")
        .replace("•", "*")
        .replace("“", '"')
        .replace("”", '"')
        .replace("’", "'")
        .replace("‘", "'")
    )


def convert_to_target_format(
    title: str,
    raw_text: str,
    tables: list[dict[str, Any]],
    sections: list[dict[str, str]],
    target_format: str,
    metadata: dict[str, Any] | None = None,
) -> tuple[bytes, str, str]:
    """Convert parsed document or structured payload into txt, md, json, csv, xlsx, or pdf."""
    fmt = target_format.lower().strip()
    if fmt not in SUPPORTED_OUTPUT_FORMATS:
        raise ValueError(f"Unsupported target format '{target_format}'. Allowed: {sorted(SUPPORTED_OUTPUT_FORMATS)}")

    safe_stem = re.sub(r"[^a-zA-Z0-9_-]+", "_", title).strip("_") or "document"

    if fmt == "txt":
        return raw_text.encode("utf-8"), "text/plain; charset=utf-8", f"{safe_stem}.txt"

    if fmt == "json":
        payload = {
            "title": title,
            "metadata": metadata or {},
            "sections": sections,
            "tables": tables,
            "raw_text": raw_text,
        }
        return json.dumps(payload, indent=2).encode("utf-8"), "application/json", f"{safe_stem}.json"

    if fmt == "md":
        md_lines = [f"# {title}", ""]
        if metadata:
            for k, v in metadata.items():
                md_lines.append(f"- **{k}:** {v}")
            md_lines.append("")
        for sec in sections:
            md_lines.append(f"## {sec.get('heading', 'Section')}")
            md_lines.append(sec.get("content", ""))
            md_lines.append("")
        for tbl in tables:
            cols = tbl.get("columns", [])
            rows = tbl.get("rows", [])
            if cols:
                md_lines.append(f"### Table: {tbl.get('sheet_name', 'Data')}")
                md_lines.append("| " + " | ".join(str(c) for c in cols) + " |")
                md_lines.append("| " + " | ".join("---" for _ in cols) + " |")
                for r in rows:
                    md_lines.append("| " + " | ".join(str(r.get(c, "")).replace("\n", " ") for c in cols) + " |")
                md_lines.append("")
        return "\n".join(md_lines).encode("utf-8"), "text/markdown; charset=utf-8", f"{safe_stem}.md"

    if fmt == "csv":
        buf = io.StringIO()
        if tables and tables[0].get("columns"):
            cols = tables[0]["columns"]
            writer = csv.DictWriter(buf, fieldnames=cols)
            writer.writeheader()
            for r in tables[0].get("rows", []):
                writer.writerow({c: r.get(c, "") for c in cols})
        else:
            writer = csv.writer(buf)
            writer.writerow(["section", "line_no", "content"])
            for sec in sections:
                heading = sec.get("heading", "Section")
                lines = [ln.strip() for ln in sec.get("content", "").splitlines() if ln.strip()] or [""]
                for idx, ln in enumerate(lines, start=1):
                    writer.writerow([heading, idx, ln])
        return buf.getvalue().encode("utf-8"), "text/csv; charset=utf-8", f"{safe_stem}.csv"

    if fmt == "xlsx":
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Content"
        header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True)

        if tables:
            for t_idx, tbl in enumerate(tables):
                sheet = ws if t_idx == 0 else wb.create_sheet(title=str(tbl.get("sheet_name", f"Sheet_{t_idx+1}"))[:31])
                if t_idx == 0:
                    sheet.title = str(tbl.get("sheet_name", "Data"))[:31]
                cols = tbl.get("columns", [])
                sheet.append(cols)
                for col_idx in range(1, len(cols) + 1):
                    cell = sheet.cell(row=1, column=col_idx)
                    cell.fill = header_fill
                    cell.font = header_font
                for r in tbl.get("rows", []):
                    sheet.append([r.get(c, "") for c in cols])
        else:
            ws.append(["Section", "Line", "Content"])
            for col_idx in (1, 2, 3):
                cell = ws.cell(row=1, column=col_idx)
                cell.fill = header_fill
                cell.font = header_font
            for sec in sections:
                heading = sec.get("heading", "Section")
                lines = [ln.strip() for ln in sec.get("content", "").splitlines() if ln.strip()]
                for idx, ln in enumerate(lines, start=1):
                    ws.append([heading, idx, ln])
            ws.column_dimensions["A"].width = 24
            ws.column_dimensions["B"].width = 8
            ws.column_dimensions["C"].width = 96
            for row in ws.iter_rows(min_row=2, max_col=3):
                row[2].alignment = Alignment(wrap_text=True, vertical="top")

        out = io.BytesIO()
        wb.save(out)
        return (
            out.getvalue(),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            f"{safe_stem}.xlsx",
        )

    # Wrapped multi-page PDF via reportlab Platypus
    pdf_buf = io.BytesIO()
    doc_pdf = SimpleDocTemplate(
        pdf_buf,
        pagesize=A4,
        leftMargin=0.7 * inch,
        rightMargin=0.7 * inch,
        topMargin=0.7 * inch,
        bottomMargin=0.7 * inch,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("DocTitle", parent=styles["Heading1"], fontSize=15, spaceAfter=10)
    sec_style = ParagraphStyle("SecHeading", parent=styles["Heading2"], fontSize=12, spaceBefore=10, spaceAfter=4)
    body_style = ParagraphStyle("DocBody", parent=styles["BodyText"], fontSize=10, leading=14, spaceAfter=4)

    story: list[Any] = [Paragraph(html_escape(_ascii_safe(title)), title_style), Spacer(1, 4)]
    if sections:
        for sec in sections:
            story.append(Paragraph(html_escape(_ascii_safe(sec.get("heading", "Section"))), sec_style))
            for ln in sec.get("content", "").splitlines():
                if ln.strip():
                    story.append(Paragraph(html_escape(_ascii_safe(ln)), body_style))
    else:
        for ln in (raw_text or "(No text extracted)").splitlines():
            if ln.strip():
                story.append(Paragraph(html_escape(_ascii_safe(ln)), body_style))

    doc_pdf.build(story)
    return pdf_buf.getvalue(), "application/pdf", f"{safe_stem}.pdf"
