from services.data.homework_review.reference_rag import (
    retrieve_reference_records,
    score_reference_record,
)


def test_score_reference_record_prefers_matching_teacher_comment_terms():
    record = {
        "paragraph": "③ 选择“使用公式确定要设置格式的单元格”，输入公式 =A2>60。",
        "comment": "题目是>80",
        "keywords": ["条件格式", "80", "A2>60"],
    }

    score = score_reference_record(record, "条件格式 阈值 >80 A2>60")

    assert score > 0


def test_retrieve_reference_records_returns_best_teacher_match_first():
    records = [
        {
            "paragraph": "切换到Sheet1，点击B50单元格，输入“2/3”，按Enter键完成录入。",
            "comment": "未设置单元格格式",
            "keywords": ["2/3", "B50", "分数格式"],
        },
        {
            "paragraph": "② 选中F2单元格，输入公式 =RANK(D2,$D$2:$D$N,0)。",
            "comment": "按题目要求，应使用RANK.EQ函数",
            "keywords": ["RANK", "RANK.EQ", "排名"],
        },
    ]

    matches = retrieve_reference_records(records, "B50 2/3 分数格式", top_k=1)

    assert matches
    assert matches[0]["comment"] == "未设置单元格格式"
