from services.intelligence.learning_diagnosis.main import (
    build_portrait_snapshot,
    extract_weak_points_from_reviews,
)


def test_extract_weak_points_from_reviews_groups_review_issues():
    reviews = [
        {
            "score": 72,
            "issues": [
                {
                    "reason": "循环边界错误",
                    "suggestion": "检查 for 范围",
                    "type": "logic",
                    "location": "第 12 行",
                },
                {
                    "reason": "变量命名不清晰",
                    "suggestion": "使用更有语义的变量名",
                    "type": "style",
                    "location": "第 3 行",
                },
            ],
        }
    ]

    weak_points = extract_weak_points_from_reviews(reviews)

    assert weak_points
    assert all("knowledge_point" in item for item in weak_points)
    assert all("latest_source" in item for item in weak_points)
    assert all("suggestions" in item for item in weak_points)


def test_build_portrait_snapshot_contains_recommended_actions():
    reviews = [
        {
            "score": 68,
            "issues": [
                {
                    "reason": "条件判断遗漏",
                    "suggestion": "补充边界判断",
                    "type": "logic",
                    "location": "第 2 段",
                }
            ],
        }
    ]

    snapshot = build_portrait_snapshot("stu-1", reviews)

    assert "weak_points" in snapshot
    assert "risk" in snapshot
    assert "next_actions" in snapshot
    assert snapshot["weak_points"][0]["knowledge_point"]
