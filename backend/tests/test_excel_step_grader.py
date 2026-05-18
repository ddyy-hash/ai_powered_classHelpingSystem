from services.data.homework_review.excel_step_grader import grade_excel_report_against_assignment


ASSIGNMENT_TEXT = """
条件格式：语文列数据 >80 的单元格设置红色加粗。
单元格录入：在 B50 输入 2/3 前需要先将单元格设置为分数格式。
数组公式：总分和平均分应使用数组公式，并按 Ctrl+Shift+Enter 确认。
RANK.EQ：排名请使用 RANK.EQ 函数。
高级筛选：条件区域应按同一行表示 AND 条件，不同列对应不同字段。
"""


REPORT_TEXT = """
1. 条件格式设置（语文列数据＞60的单元格格式）
③ 选择“使用公式确定要设置格式的单元格”，输入公式 =A2>60。
2. 单元格录入分数
切换到Sheet1，点击B50单元格，输入“2/3”，按Enter键完成录入。
3. 数组公式计算总分与平均分
② 计算总分：选中D2单元格，输入数组公式 =SUM(B2:C2)，按Enter键。
③ 计算平均分：选中E2单元格，输入数组公式 =AVERAGE(B2:C2)，按Enter键。
4. RANK函数排名
② 选中F2单元格，输入公式 =RANK(D2,$D$2:$D$N,0)。
7. 高级筛选
② 在Sheet3的空白区域（如I1:J5）设置筛选条件：I1填“语文”，I2填“>75”；I3填“数学”，I4填“>75”。
"""


def test_grade_excel_report_against_assignment_finds_multiple_step_level_issues():
    result = grade_excel_report_against_assignment(REPORT_TEXT, ASSIGNMENT_TEXT)

    issues = result["issues"]
    descriptions = [issue["description"] for issue in issues]
    anchors = [issue["anchor_snippet"] for issue in issues]

    assert len(issues) >= 6
    assert any(">80" in desc or "阈值" in desc for desc in descriptions)
    assert any("2/3" in anchor for anchor in anchors)
    assert any("SUM(B2:C2)" in anchor for anchor in anchors)
    assert any("RANK(D2,$D$2:$D$N,0)" in anchor for anchor in anchors)
    assert any("I1:J5" in anchor for anchor in anchors)


def test_grade_excel_report_against_assignment_attaches_reference_excerpt():
    result = grade_excel_report_against_assignment(REPORT_TEXT, ASSIGNMENT_TEXT)

    assert result["issues"]
    assert all(issue.get("reference_excerpt") for issue in result["issues"])


def test_grade_excel_report_against_assignment_prefers_teacher_reference_comment():
    teacher_records = [
        {
            "paragraph": "切换到Sheet1，点击B50单元格，输入“2/3”，按Enter键完成录入。",
            "comment": "未设置单元格格式",
            "keywords": ["2/3", "B50", "分数格式"],
        }
    ]

    result = grade_excel_report_against_assignment(REPORT_TEXT, ASSIGNMENT_TEXT, teacher_reference_records=teacher_records)

    fraction_issue = next(issue for issue in result["issues"] if "2/3" in issue["anchor_snippet"])
    assert "未设置单元格格式" in fraction_issue["suggestion"] or "未设置单元格格式" in fraction_issue["reference_excerpt"]
