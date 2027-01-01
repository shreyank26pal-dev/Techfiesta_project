"""Tests for the lightweight document RAG pipeline and generation context assembly."""

from app.shared.rag import build_document_context, chunk_text, retrieve_relevant_chunks


def test_chunk_text_respects_size_and_overlap():
    text = ("Unit 1: Arrays and complexity. " * 40).strip()
    chunks = chunk_text(text, chunk_size=200, overlap=40)
    assert len(chunks) > 1
    assert all(len(c) <= 200 for c in chunks)
    assert chunks[0] != chunks[1]


def test_retrieval_prefers_relevant_document_section():
    docs = [
        {
            "id": "doc-1",
            "original_filename": "syllabus.pdf",
            "extracted_payload": {
                "raw_text": "Unit 1: Arrays\nMemory layout and indexing.\nUnit 2: Trees\nBalanced binary search trees and heaps.",
                "sections": [
                    {"heading": "Unit 1: Arrays", "content": "Memory layout and indexing."},
                    {"heading": "Unit 2: Trees", "content": "Balanced binary search trees and heaps."},
                ],
            },
        },
        {
            "id": "doc-2",
            "original_filename": "policy.pdf",
            "raw_text": "NBA accreditation policy for continuous improvement and attainment targets.",
            "sections": [],
        },
    ]
    chunks, total = retrieve_relevant_chunks(docs, "balanced trees and heaps", top_k=1)
    assert total >= 3
    assert len(chunks) == 1
    assert chunks[0].source == "syllabus.pdf"
    assert "Trees" in chunks[0].heading


def test_build_document_context_includes_citations_and_budget():
    docs = [
        {
            "id": "d1",
            "original_filename": "notes.txt",
            "raw_text": "Graph traversal with BFS and DFS " * 80,
        }
    ]
    built = build_document_context(docs, "graph traversal", top_k=4, max_chars=500)
    assert "notes.txt" in built.text
    assert len(built.text) <= 500
    meta = built.to_meta()
    assert meta["chunks_used"] >= 1
    assert meta["sources"][0]["source"] == "notes.txt"


def test_generate_returns_rag_context_metadata(tmp_path):
    from tests.unit.test_ee04_co_setting import _build_client, _coord_headers
    from app.modules.ee01_learning.seed_cs301 import COURSE_ID

    client = _build_client(tmp_path)
    up = client.post(
        f"/api/v1/obe/courses/{COURSE_ID}/documents/upload",
        data={"doc_type": "SYLLABUS"},
        files={
            "file": (
                "syllabus.txt",
                b"Unit 1: Arrays and pointers\nUnit 2: Linked lists\nUnit 3: Stacks and queues\nUnit 4: Trees\n",
                "text/plain",
            )
        },
        headers=_coord_headers(),
    )
    assert up.status_code == 200
    doc_id = up.json()["id"]

    gen = client.post(
        f"/api/v1/obe/courses/{COURSE_ID}/co-setting/generate",
        json={"doc_ids": [doc_id], "guiding_prompt": "Focus on stacks and queues."},
        headers=_coord_headers(),
    )
    assert gen.status_code == 200
    meta = gen.json()["context_meta"]
    assert meta["chunks_used"] >= 1
    assert any(src["doc_id"] == doc_id for src in meta["sources"])
