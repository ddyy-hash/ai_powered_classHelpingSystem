from types import SimpleNamespace

from services.intelligence.evaluate.main import (
    _serialize_mastery_prediction,
    build_mastery_signals_from_review,
)


def test_build_mastery_signals_from_review_uses_knowledge_tags_and_evidence():
    signals = build_mastery_signals_from_review(
        {
            "score": 78,
            "total_score": 100,
            "grading_confidence": 0.72,
            "knowledge_tags": ["多线程同步", "泛型通配符"],
            "evidence_chain": [
                {"knowledge_point": "多线程同步"},
                {"knowledge_point": "多线程同步"},
                {"knowledge_point": "泛型通配符"},
            ],
            "summary": "多线程与泛型存在失分。",
        }
    )

    assert len(signals) == 2
    assert signals[0]["knowledge_point"] == "多线程同步"
    assert signals[0]["target_score_ratio"] < 0.78
    assert signals[0]["confidence"] >= 0.72


def test_serialize_mastery_prediction_prefers_snapshot_trend_when_available():
    row = SimpleNamespace(
        knowledge_point_id="kp-1",
        knowledge_point="多线程同步",
        ability=0.2,
        difficulty=0.5,
        discrimination=1.0,
        mastery_level=0.45,
        total_responses=5,
        updated_at=None,
    )
    snapshots = [
        SimpleNamespace(mastery_level_after=0.52),
        SimpleNamespace(mastery_level_after=0.44),
    ]

    payload = _serialize_mastery_prediction(row, snapshots=snapshots)

    assert payload["current_mastery_percent"] == 45.0
    assert payload["predicted_mastery_7d"] > payload["current_mastery_percent"]
    assert payload["mastery_trend"] == "up"
