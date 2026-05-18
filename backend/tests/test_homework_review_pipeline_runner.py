import asyncio

import pytest

from services.data.homework_review import main as homework_review_main


def test_run_review_pipeline_to_completion_returns_completed_payload(monkeypatch):
    async def fake_iter(_homework_id):
        yield {"event": "document_preprocessed", "data": {"step": 1}}
        yield {"event": "question_scored", "data": {"question_id": "q-1"}}
        yield {"event": "completed", "data": {"review_id": "review-1", "score": 95}}

    monkeypatch.setattr(homework_review_main, "_iterate_stream_review_pipeline", fake_iter)

    result = asyncio.run(homework_review_main._run_review_pipeline_to_completion("hw-1"))

    assert result["review_id"] == "review-1"
    assert result["score"] == 95


def test_run_review_pipeline_to_completion_raises_on_error_event(monkeypatch):
    async def fake_iter(_homework_id):
        yield {"event": "document_preprocessed", "data": {"step": 1}}
        yield {"event": "error", "data": {"detail": "boom"}}

    monkeypatch.setattr(homework_review_main, "_iterate_stream_review_pipeline", fake_iter)

    with pytest.raises(RuntimeError, match="boom"):
        asyncio.run(homework_review_main._run_review_pipeline_to_completion("hw-2"))
