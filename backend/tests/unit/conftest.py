"""Shared test fixtures for unit tests."""

from __future__ import annotations

import pytest


@pytest.fixture(autouse=True)
def _offline_candidate_pipeline(monkeypatch):
    """Keep CO generation deterministic and offline in unit tests.

    Tests that exercise the NVIDIA chat/decision path override these
    attributes locally with their own fakes.
    """
    from app.modules.ee04_obe import co_candidate_pipeline as pipeline

    def _fake_chat_json(*args, **kwargs):
        return (
            {
                "candidates": [
                    {
                        "id": "c1",
                        "strategy": "A",
                        "statement": "Explain asymptotic notation and memory layout of linear arrays.",
                        "bloom_target_level": "L2_UNDERSTAND",
                    },
                    {
                        "id": "c2",
                        "strategy": "A",
                        "statement": "Implement singly and doubly linked lists using dynamic pointer allocation.",
                        "bloom_target_level": "L3_APPLY",
                    },
                    {
                        "id": "c3",
                        "strategy": "B",
                        "statement": "Analyze binary search tree and heap operations for balanced data retrieval.",
                        "bloom_target_level": "L4_ANALYZE",
                    },
                    {
                        "id": "c4",
                        "strategy": "B",
                        "statement": "Design graph traversal and hashing solutions for large-scale indexing.",
                        "bloom_target_level": "L6_CREATE",
                    },
                    {
                        "id": "c5",
                        "strategy": "C",
                        "statement": "Apply stack and queue structures to solve expression parsing and scheduling problems.",
                        "bloom_target_level": "L3_APPLY",
                    },
                    {
                        "id": "c6",
                        "strategy": "C",
                        "statement": "Evaluate algorithm trade-offs for time and space complexity under stated constraints.",
                        "bloom_target_level": "L5_EVALUATE",
                    },
                ]
            },
            "test-chat-model",
        )

    class _NoNetworkRequests:
        @staticmethod
        def post(*args, **kwargs):
            raise RuntimeError("Network disabled in unit tests")

    monkeypatch.setattr(pipeline, "chat_json", _fake_chat_json)
    monkeypatch.setattr(pipeline, "requests", _NoNetworkRequests())
