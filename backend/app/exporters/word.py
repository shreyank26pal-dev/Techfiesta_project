"""Step 8: the editable Word paper, with CO and Bloom's level beside each
question, and a short coverage table at the end for NBA records."""

from __future__ import annotations

import base64
import io
import re
from typing import Any

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt

BLOOM = {1: "L1", 2: "L2", 3: "L3", 4: "L4", 5: "L5", 6: "L6"}


def _widths(table, inches):
    from docx.shared import Inches

    for row in table.rows:
        for cell, w in zip(row.cells, inches):
            cell.width = Inches(w)


def build_docx(course: dict[str, Any], paper: dict[str, Any], coverage: dict[str, Any]) -> bytes:
    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)

    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run(f"{course['course_code']}: {course['course_title']}")
    run.bold = True
    run.font.size = Pt(14)
    meta = doc.add_paragraph(f"Maximum marks: {paper['total_marks']}")
    meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if paper.get("status") != "final":
        doc.add_paragraph("Draft: not yet approved.").runs[0].italic = True

    def _slot_row(table, label: str, qid: str) -> None:
        q = paper["questions"].get(qid, {})
        row = table.add_row().cells
        row[0].text = label
        row[1].text = q.get("text") or "(empty)"
        img_url = q.get("image_data_url")
        if img_url:
            m = re.match(r"^data:image/[^;]+;base64,(.+)$", img_url.strip(), flags=re.DOTALL)
            if m:
                try:
                    raw_img = base64.b64decode(m.group(1))
                    img_para = row[1].add_paragraph()
                    img_para.paragraph_format.space_before = Pt(4)
                    img_para.add_run().add_picture(io.BytesIO(raw_img), width=Inches(3.2))
                except Exception:
                    pass
        row[2].text = str(q.get("marks", ""))
        row[3].text = q.get("co_id") or ""
        row[4].text = BLOOM.get(q.get("blooms_level") or 0, "")

    def _child_rows(table, child, label: str | None = None) -> None:
        if isinstance(child, str):
            _slot_row(table, label or child, child)
        elif child.get("attempt"):  # choice group: Q1 OR Q2
            for i, sub in enumerate(child["children"]):
                if i:
                    cells = table.add_row().cells
                    cells[1].text = "OR"
                    cells[1].paragraphs[0].runs[0].bold = True
                _child_rows(table, sub)
        else:  # one question with sub-parts
            for i, qid in enumerate(child["children"]):
                _child_rows(table, qid, f"{child['label']} ({chr(97 + i)})")

    for section in paper["sections"]:
        children = section["children"]
        n = len(children)
        if any(isinstance(c, dict) and c.get("attempt") for c in children):
            rule = "Solve one question from each pair."
        elif section["attempt"] >= n:
            rule = "Attempt all questions."
        else:
            rule = f"Attempt any {section['attempt']} of {n}."
        doc.add_heading(f"Section {section['name']}", level=2)
        doc.add_paragraph(rule)
        table = doc.add_table(rows=1, cols=5)
        table.style = "Table Grid"
        for cell, head in zip(table.rows[0].cells, ["Q.No", "Question", "Marks", "CO", "BL"]):
            cell.text = head
            cell.paragraphs[0].runs[0].bold = True
        for child in children:
            _child_rows(table, child)
        _widths(table, [0.6, 4.4, 0.6, 0.6, 0.5])

    doc.add_heading("CO coverage", level=2)
    cov = doc.add_table(rows=1, cols=5)
    cov.style = "Table Grid"
    for cell, head in zip(cov.rows[0].cells, ["CO", "Marks", "Share", "Lowest a student gets", "Flags"]):
        cell.text = head
        cell.paragraphs[0].runs[0].bold = True
    accepted = {(f["co_id"], f["flag"]): f["reason"] for f in paper.get("accepted_flags", [])}
    for row in coverage["cos"]:
        flags = []
        for f in row["flags"]:
            label = f["flag"].replace("_", " ")
            reason = accepted.get((row["co_id"], f["flag"]))
            flags.append(f"{label} (accepted: {reason})" if reason else label)
        cells = cov.add_row().cells
        cells[0].text = row["co_id"]
        cells[1].text = str(row["marks"])
        cells[2].text = f"{row['share']:.0%}"
        cells[3].text = str(row["lowest_marks"])
        cells[4].text = ", ".join(flags) or "none"

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
