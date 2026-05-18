import asyncio
from datetime import datetime
from types import SimpleNamespace

import services.intelligence.evaluate.main as evaluate_main


class _FakeQueryResult:
    def __init__(self, rows):
        self._rows = rows

    def fetchall(self):
        return list(self._rows)

    def scalars(self):
        return self

    def all(self):
        return list(self._rows)


class _FakeSession:
    def __init__(self, query_rows, snapshots):
        self._query_rows = query_rows
        self._snapshots = snapshots
        self._call_count = 0

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def execute(self, _query, _params=None):
        self._call_count += 1
        if self._call_count == 1:
            return _FakeQueryResult(self._query_rows)
        return _FakeQueryResult(self._snapshots)


def test_list_mastery_predictions_returns_rows_when_snapshots_exist(monkeypatch):
    row = SimpleNamespace(
        knowledge_point_id="io-stream",
        knowledge_point="IO流",
        ability=0.62,
        difficulty=0.55,
        discrimination=1.0,
        mastery_level=0.65,
        total_responses=6,
        updated_at=datetime(2026, 4, 21, 9, 0, 0),
    )
    snapshots = [
        SimpleNamespace(knowledge_point_id="io-stream", mastery_level_after=0.65, created_at=datetime(2026, 4, 20, 9, 0, 0)),
        SimpleNamespace(knowledge_point_id="io-stream", mastery_level_after=0.60, created_at=datetime(2026, 4, 18, 9, 0, 0)),
    ]

    monkeypatch.setattr(
        evaluate_main,
        "AsyncSessionLocal",
        lambda: _FakeSession([row], snapshots),
    )

    predictions = asyncio.run(
        evaluate_main.list_mastery_predictions_for_student("student-1", limit=10)
    )

    assert len(predictions) == 1
    assert predictions[0]["knowledge_point"] == "IO流"
    assert predictions[0]["current_mastery_percent"] == 65.0
