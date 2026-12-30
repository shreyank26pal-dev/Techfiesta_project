"""Unit & API tests for EE04 DB scaffolding, sorted document upload, and conversion."""

import io
import json
import zipfile
import fitz
import openpyxl
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core import database as core_database
from app.core.database import Base, get_db
from app.main import create_app
from app.modules.ee01_learning.seed_cs301 import COURSE_ID, seed_golden_ee01
from app.modules.ee04_obe.seed_obe import seed_golden_obe


def _build_test_client(tmp_path):
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    TestingSession = sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)
    core_database.SessionLocal = TestingSession
    core_database.engine = engine
    Base.metadata.create_all(bind=engine)

    db = TestingSession()
    seed_golden_ee01(db)
    seed_golden_obe(db)
    db.close()

    import app.modules.ee04_obe.router as ee04_router
    ee04_router.UPLOAD_ROOT = tmp_path / "uploads"

    app = create_app()

    def override_db():
        s = TestingSession()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_db
    return TestClient(app)


def _faculty_headers():
    return {"X-Demo-User-Id": "user-coord", "X-Demo-Role": "FACULTY", "X-Demo-Name": "Dr. Kulkarni"}


def _student_headers():
    return {"X-Demo-User-Id": "stu-aarav", "X-Demo-Role": "STUDENT", "X-Demo-Name": "Aarav"}


def test_seeded_program_outcomes_and_cos(tmp_path):
    client = _build_test_client(tmp_path)
    po_resp = client.get("/api/v1/core/programs/prog-btech-ce/outcomes", headers=_faculty_headers())
    assert po_resp.status_code == 200
    outcomes = po_resp.json()
    assert len(outcomes) == 15  # PO1..PO12 + PSO1..PSO3

    co_resp = client.get(f"/api/v1/obe/courses/{COURSE_ID}/cos", headers=_faculty_headers())
    assert co_resp.status_code == 200
    assert len(co_resp.json()) == 5


def test_smart_sorted_document_upload_and_routing(tmp_path):
    client = _build_test_client(tmp_path)

    # 1. Upload Syllabus PDF with doc_type=AUTO -> should route directly to 1.1_CO_SETTING
    pdf_doc = fitz.open()
    page = pdf_doc.new_page()
    page.insert_text((72, 72), "CS301 Data Structures Syllabus\nUnit I: Arrays and Complexity\nUnit II: Linked Lists and Pointers")
    pdf_bytes = pdf_doc.tobytes()
    pdf_doc.close()

    r_syl = client.post(
        f"/api/v1/obe/courses/{COURSE_ID}/documents/upload",
        data={"doc_type": "AUTO"},
        files={"file": ("cs301_syllabus.pdf", pdf_bytes, "application/pdf")},
        headers=_faculty_headers(),
    )
    assert r_syl.status_code == 200
    syl = r_syl.json()
    assert syl["doc_type"] == "SYLLABUS"
    assert syl["target_destination"] == "1.1_CO_SETTING"

    # 2. Upload Student Marksheet CSV with doc_type=AUTO -> should route directly to 4.1_STUDENT_MARKS
    csv_bytes = b"Roll,Student_Id,Q1a,Q1b,Total_Marks\nCE3014,stu-aarav,4,5,9\n"
    r_marks = client.post(
        f"/api/v1/obe/courses/{COURSE_ID}/documents/upload",
        data={"doc_type": "AUTO"},
        files={"file": ("cia1_scores.csv", csv_bytes, "text/csv")},
        headers=_faculty_headers(),
    )
    assert r_marks.status_code == 200
    assert r_marks.json()["doc_type"] == "MARKSHEET"
    assert r_marks.json()["target_destination"] == "4.1_STUDENT_MARKS"

    # 3. Filter routed documents for 1.1_CO_SETTING
    r_filtered = client.get(
        f"/api/v1/obe/courses/{COURSE_ID}/documents?target_destination=1.1_CO_SETTING",
        headers=_faculty_headers(),
    )
    assert r_filtered.status_code == 200
    assert len(r_filtered.json()) == 1
    assert r_filtered.json()[0]["id"] == syl["id"]

    # 4. Batch upload sorts multiple files directly to separate destinations
    r_batch = client.post(
        f"/api/v1/obe/courses/{COURSE_ID}/documents/upload-batch",
        data={"doc_type": "AUTO"},
        files=[
            ("files", ("unit_plan.txt", b"Lesson Plan Lecture 1: Arrays", "text/plain")),
            ("files", ("cia2_paper.txt", b"Question Paper Maximum Marks: 30 Attempt any 3", "text/plain")),
        ],
        headers=_faculty_headers(),
    )
    assert r_batch.status_code == 200
    dests = {item["original_filename"]: item["target_destination"] for item in r_batch.json()}
    assert dests["unit_plan.txt"] == "2.0_TEACHING_ALIGNMENT"
    assert dests["cia2_paper.txt"] == "2.1_ASSESSMENT_ALIGNMENT"

    # 5. Student cannot upload institutional documents (RBAC 403)
    r_forbid = client.post(
        f"/api/v1/obe/courses/{COURSE_ID}/documents/upload",
        data={"doc_type": "AUTO"},
        files={"file": ("test.txt", b"hello", "text/plain")},
        headers=_student_headers(),
    )
    assert r_forbid.status_code == 403


def test_document_conversion_across_formats(tmp_path):
    client = _build_test_client(tmp_path)

    # Upload a DOCX archive created cleanly in-memory
    docx_buf = io.BytesIO()
    with zipfile.ZipFile(docx_buf, "w") as zf:
        zf.writestr(
            "word/document.xml",
            (
                '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                "<w:body><w:p><w:r><w:t>Unit 1: Stacks and Queues Syllabus</w:t></w:r></w:p></w:body>"
                "</w:document>"
            ),
        )

    up = client.post(
        f"/api/v1/obe/courses/{COURSE_ID}/documents/upload",
        data={"doc_type": "SYLLABUS"},
        files={"file": ("unit1_syllabus.docx", docx_buf.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        headers=_faculty_headers(),
    )
    assert up.status_code == 200
    doc_id = up.json()["id"]

    # Convert DOCX -> Markdown, JSON, XLSX, PDF, CSV, TXT
    r_md = client.post(f"/api/v1/obe/documents/{doc_id}/convert?target_format=md", headers=_faculty_headers())
    assert r_md.status_code == 200
    assert "Unit 1: Stacks and Queues Syllabus" in r_md.text

    r_json = client.post(f"/api/v1/obe/documents/{doc_id}/convert?target_format=json", headers=_faculty_headers())
    assert r_json.status_code == 200
    assert json.loads(r_json.text)["metadata"]["routed_to"] == "1.1_CO_SETTING"

    r_xlsx = client.post(f"/api/v1/obe/documents/{doc_id}/convert?target_format=xlsx", headers=_faculty_headers())
    assert r_xlsx.status_code == 200
    wb = openpyxl.load_workbook(io.BytesIO(r_xlsx.content))
    assert len(wb.sheetnames) >= 1

    r_pdf = client.post(f"/api/v1/obe/documents/{doc_id}/convert?target_format=pdf", headers=_faculty_headers())
    assert r_pdf.status_code == 200
    assert r_pdf.content.startswith(b"%PDF")

    # Direct raw CO-PO matrix JSON -> XLSX conversion
    r_raw = client.post(
        "/api/v1/obe/documents/convert-raw",
        json={
            "title": "CS301_CO_PO_Matrix",
            "target_format": "xlsx",
            "tables": [
                {
                    "sheet_name": "CO_PO_Matrix",
                    "columns": ["CO", "PO1", "PO2", "PSO1"],
                    "rows": [{"CO": "CO1", "PO1": 3, "PO2": 2, "PSO1": 3}],
                }
            ],
        },
        headers=_faculty_headers(),
    )
    assert r_raw.status_code == 200
    wb2 = openpyxl.load_workbook(io.BytesIO(r_raw.content))
    assert wb2["CO_PO_Matrix"]["B2"].value == 3


def test_scanned_image_pdf_ocr_extraction_and_download(tmp_path):
    client = _build_test_client(tmp_path)

    # Render crisp text onto a raster image and embed it in a PDF (zero selectable text layer)
    img = Image.new("RGB", (900, 260), "white")
    draw = ImageDraw.Draw(img)
    font_path = Path(r"C:\Windows\Fonts\arial.ttf")
    font = ImageFont.truetype(str(font_path), 28) if font_path.exists() else ImageFont.load_default()
    draw.text((40, 50), "CS301 Course Syllabus", fill="black", font=font)
    draw.text((40, 110), "Unit 1: Arrays and Pointers", fill="black", font=font)
    img_buf = io.BytesIO()
    img.save(img_buf, format="PNG")

    scanned_pdf = fitz.open()
    page = scanned_pdf.new_page(width=900, height=260)
    page.insert_image(fitz.Rect(0, 0, 900, 260), stream=img_buf.getvalue())
    pdf_bytes = scanned_pdf.tobytes()
    scanned_pdf.close()

    up = client.post(
        f"/api/v1/obe/courses/{COURSE_ID}/documents/upload",
        data={"doc_type": "AUTO"},
        files={"file": ("scanned_syllabus.pdf", pdf_bytes, "application/pdf")},
        headers=_faculty_headers(),
    )
    assert up.status_code == 200
    doc_id = up.json()["id"]
    assert "Syllabus" in up.json()["text_preview"]

    r_md = client.post(f"/api/v1/obe/documents/{doc_id}/convert?target_format=md", headers=_faculty_headers())
    assert r_md.status_code == 200
    assert "Syllabus" in r_md.text
    assert "Pointers" in r_md.text

    r_xlsx = client.post(f"/api/v1/obe/documents/{doc_id}/convert?target_format=xlsx", headers=_faculty_headers())
    assert r_xlsx.status_code == 200
    wb = openpyxl.load_workbook(io.BytesIO(r_xlsx.content))
    sheet_text = " ".join(str(cell) for row in wb.active.iter_rows(values_only=True) for cell in row if cell)
    assert "Pointers" in sheet_text

    r_pdf = client.post(f"/api/v1/obe/documents/{doc_id}/convert?target_format=pdf", headers=_faculty_headers())
    assert r_pdf.status_code == 200
    assert r_pdf.content.startswith(b"%PDF")
    out_pdf = fitz.open(stream=r_pdf.content, filetype="pdf")
    out_text = "".join(p.get_text("text") for p in out_pdf)
    out_pdf.close()
    assert "Pointers" in out_text


def test_save_cos_and_co_po_mappings(tmp_path):
    client = _build_test_client(tmp_path)

    r_cos = client.put(
        f"/api/v1/obe/courses/{COURSE_ID}/cos",
        json={
            "outcomes": [
                {
                    "id": "co-cs301-co3",
                    "co_code": "CO3",
                    "statement": "Implement stack and queue data structures for expression evaluation.",
                    "bloom_target_level": "L3_APPLY",
                    "status": "APPROVED",
                }
            ]
        },
        headers=_faculty_headers(),
    )
    assert r_cos.status_code == 200
    assert r_cos.json()[0]["co_code"] == "CO3"

    r_map = client.put(
        f"/api/v1/obe/courses/{COURSE_ID}/mappings",
        json={
            "mappings": [
                {
                    "co_id": "co-cs301-co3",
                    "po_id": "po-ce-po1",
                    "correlation_level": 3,
                    "ai_suggested_level": 3,
                    "ai_rationale": "Strong algorithmic foundation.",
                    "approval_status": "APPROVED",
                },
                {
                    "co_id": "co-cs301-co3",
                    "po_id": "po-ce-po7",
                    "correlation_level": None,
                    "ai_suggested_level": None,
                    "ai_rationale": "Not applicable to environment/sustainability.",
                    "approval_status": "APPROVED",
                },
            ]
        },
        headers=_faculty_headers(),
    )
    assert r_map.status_code == 200
    assert len(r_map.json()) == 2
