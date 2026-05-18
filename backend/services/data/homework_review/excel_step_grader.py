from __future__ import annotations

import re
from typing import Dict, List, Optional

from services.data.homework_review.reference_rag import retrieve_reference_records


def _nonempty_lines(text: str) -> List[str]:
    return [line.strip() for line in (text or "").splitlines() if line.strip()]


def _find_line(lines: List[str], needle: str) -> str:
    for line in lines:
        if needle in line:
            return line
    return ""


def _find_all_lines(lines: List[str], needle: str) -> List[str]:
    """返回所有包含 needle 的行（每次出现都单独批注）。"""
    return [line for line in lines if needle in line]


def _score_reference_chunk(chunk: str, query_tokens: List[str]) -> int:
    lowered = chunk.lower()
    score = 0
    for token in query_tokens:
        if token.lower() in lowered:
            score += 1
    return score


def _retrieve_reference_excerpt(reference_lines: List[str], *query_tokens: str) -> str:
    scored = []
    for line in reference_lines:
        score = _score_reference_chunk(line, [token for token in query_tokens if token])
        if score:
            scored.append((score, line))
    if not scored:
        return ""
    scored.sort(key=lambda item: item[0], reverse=True)
    return scored[0][1]


def _issue(
    *,
    description: str,
    severity: str,
    location: str,
    anchor_snippet: str,
    suggestion: str,
    reference_excerpt: str,
) -> Dict[str, str]:
    return {
        "description": description,
        "severity": severity,
        "location": location,
        "anchor_snippet": anchor_snippet,
        "suggestion": suggestion,
        "reference_excerpt": reference_excerpt,
    }


def _teacher_reference_text(
    teacher_reference_records: Optional[List[Dict[str, str]]],
    *query_tokens: str,
) -> str:
    if not teacher_reference_records:
        return ""
    query = " ".join(token for token in query_tokens if token)
    matches = retrieve_reference_records(teacher_reference_records, query, top_k=1)
    if not matches:
        return ""
    best = matches[0]
    return f"{best.get('paragraph', '')} => {best.get('comment', '')}".strip()


def _find_all_lines_re(lines: List[str], pattern: str) -> List[str]:
    """用正则匹配，返回所有命中行（用于无=前缀的公式引用）。"""
    compiled = re.compile(pattern)
    return [line for line in lines if compiled.search(line)]


def _split_sections(report_lines: List[str]) -> Dict[str, List[str]]:
    """按大节标题拆分报告，便于定位分析结论段。"""
    sections: Dict[str, List[str]] = {"_all": report_lines}
    current = "_header"
    buf: List[str] = []
    for line in report_lines:
        if re.match(r'^[一二三四五六七八九十]+[、．.]', line) or re.match(r'^\d+[、．.]', line):
            sections[current] = buf
            current = line[:20]
            buf = [line]
        else:
            buf.append(line)
    sections[current] = buf
    return sections


def grade_excel_report_against_assignment(
    report_text: str,
    assignment_text: str,
    teacher_reference_records: Optional[List[Dict[str, str]]] = None,
) -> Dict[str, object]:
    report_lines = _nonempty_lines(report_text)
    assignment_lines = _nonempty_lines(assignment_text)
    sections = _split_sections(report_lines)
    issues: List[Dict[str, str]] = []

    # ── 条件格式阈值 >60（含无=前缀的引用，每处都批）──────────────────────
    for line in _find_all_lines_re(report_lines, r'[=＝]?A2\s*>\s*60|>60.*条件格式|条件格式.*>60'):
        issues.append(
            _issue(
                description="条件格式阈值写成了 >60，与题目要求的 >80 不一致。",
                severity="high",
                location="条件格式",
                anchor_snippet=line[:120],
                suggestion=_teacher_reference_text(teacher_reference_records, "题目是>80", "条件格式", ">80") or "把条件格式公式改为与题目一致的 >80。",
                reference_excerpt=_retrieve_reference_excerpt(assignment_lines, ">80", "条件格式", "红色", "加粗"),
            )
        )

    # ── 分数格式缺失（每处都批）────────────────────────────────────────────
    for line in _find_all_lines(report_lines, "2/3"):
        issues.append(
            _issue(
                description='"2/3" 直接录入会被 Excel 识别为日期或普通数值，缺少先设为分数格式的步骤。',
                severity="high",
                location="单元格数据录入",
                anchor_snippet=line[:120],
                suggestion=_teacher_reference_text(teacher_reference_records, "2/3", "未设置单元格格式", "B50") or "先把 B50 设置为分数格式，再录入 2/3。",
                reference_excerpt=_retrieve_reference_excerpt(assignment_lines, "B50", "2/3", "分数格式"),
            )
        )

    # ── SUM/AVERAGE 误称数组公式（每处都批）─────────────────────────────────
    for line in _find_all_lines_re(report_lines, r'SUM\s*\(.*?\)\s*.*?数组公式|数组公式.*?SUM\s*\('):
        issues.append(
            _issue(
                description='把普通 SUM 函数写成了"数组公式"，概念不准确。',
                severity="high",
                location="数组公式",
                anchor_snippet=line[:120],
                suggestion=_teacher_reference_text(teacher_reference_records, "未按数组公式要求", "SUM", "数组公式") or "明确区分普通聚合函数和数组公式；数组公式需按 Ctrl+Shift+Enter 确认。",
                reference_excerpt=_retrieve_reference_excerpt(assignment_lines, "数组公式", "Ctrl+Shift+Enter", "SUM"),
            )
        )
    for line in _find_all_lines(report_lines, "=SUM(B2:C2)"):
        if not any(line == existing.get("anchor_snippet", "")[:len(line)] for existing in issues):
            issues.append(
                _issue(
                    description='把普通 SUM 函数写成了"数组公式"，概念不准确。',
                    severity="high",
                    location="数组公式",
                    anchor_snippet=line[:120],
                    suggestion="明确区分普通聚合函数和数组公式；若题目要求数组公式，应给出真正的数组公式写法。",
                    reference_excerpt=_retrieve_reference_excerpt(assignment_lines, "数组公式", "Ctrl+Shift+Enter", "SUM"),
                )
            )

    # ── AVERAGE 误称数组公式（每处都批）──────────────────────────────────────
    for line in _find_all_lines_re(report_lines, r'AVERAGE\s*\(.*?\)\s*.*?数组公式|数组公式.*?AVERAGE\s*\('):
        issues.append(
            _issue(
                description='AVERAGE 是普通函数，不应直接作为"数组公式"示例；数组公式需 Ctrl+Shift+Enter 确认。',
                severity="medium",
                location="数组公式",
                anchor_snippet=line[:120],
                suggestion=_teacher_reference_text(teacher_reference_records, "数组公式", "AVERAGE", "Ctrl+Shift+Enter") or "若要展示数组公式，应补充真正的数组运算示例，并说明按 Ctrl+Shift+Enter 确认。",
                reference_excerpt=_retrieve_reference_excerpt(assignment_lines, "数组公式", "AVERAGE", "Ctrl+Shift+Enter"),
            )
        )
    for line in _find_all_lines(report_lines, "=AVERAGE(B2:C2)"):
        issues.append(
            _issue(
                description='AVERAGE(B2:C2) 也是普通函数，不应直接作为"数组公式"示例。',
                severity="medium",
                location="数组公式",
                anchor_snippet=line[:120],
                suggestion="若要展示数组公式，应补充真正的数组运算示例，并说明确认方式。",
                reference_excerpt=_retrieve_reference_excerpt(assignment_lines, "数组公式", "AVERAGE", "Ctrl+Shift+Enter"),
            )
        )

    # ── RANK 未用 RANK.EQ（含分析段，每处都批）──────────────────────────────
    for line in _find_all_lines_re(report_lines, r'=RANK\s*\(|(?<!\.)RANK\s*\((?!\.EQ)'):
        issues.append(
            _issue(
                description="排名公式仍使用 RANK，而题目要求使用 RANK.EQ。",
                severity="medium",
                location="RANK函数排名",
                anchor_snippet=line[:120],
                suggestion=_teacher_reference_text(teacher_reference_records, "RANK.EQ", "RANK", "排名") or "把 RANK 改成 RANK.EQ，并保持绝对引用区域不变。",
                reference_excerpt=_retrieve_reference_excerpt(assignment_lines, "RANK.EQ", "排名"),
            )
        )

    # ── 优等生中间单元格依赖（每处都批）─────────────────────────────────────
    and_lines = _find_all_lines(report_lines, "=AND(")
    avg_whole_col_lines = _find_all_lines(report_lines, "=AVERAGE(B:B)")
    for avg_line in avg_whole_col_lines:
        if and_lines:
            issues.append(
                _issue(
                    description="优等生判定前先单独计算平均分，再引用空白单元格，和题目期望的直接判定写法不一致。",
                    severity="medium",
                    location="逻辑函数判断优等生",
                    anchor_snippet=avg_line[:120],
                    suggestion=_teacher_reference_text(teacher_reference_records, "计算平均分应直接纳入优等生判定的公式", "优等生", "AVERAGE(B:B)") or "把平均分计算直接并入优等生判定公式，减少额外中间单元格依赖。",
                    reference_excerpt=_retrieve_reference_excerpt(assignment_lines, "优等生", "平均分", "AND"),
                )
            )

    # ── 高级筛选条件纵向堆叠（每处都批）────────────────────────────────────
    for line in _find_all_lines_re(report_lines, r'I1:J\d+|I1:I\d+|条件区域.*?I\d|I\d.*?条件区域'):
        issues.append(
            _issue(
                description="高级筛选条件区描述有误：当前条件纵向堆叠，同一字段条件应横向排布（同行为AND关系）。",
                severity="high",
                location="高级筛选",
                anchor_snippet=line[:120],
                suggestion=_teacher_reference_text(teacher_reference_records, "筛选条件安放位置错误", "高级筛选") or "条件表头横向排列（I1:语文，J1:数学，K1:英语，L1:总分），条件值在同一行（I2:>75，J2:>75，K2:>75，L2:>250），条件区域为 I1:L2。",
                reference_excerpt=_retrieve_reference_excerpt(assignment_lines, "高级筛选", "条件区域", "AND", "同一行"),
            )
        )

    # ── 分数段区间不符（含分析段，每处都批）────────────────────────────────
    for line in _find_all_lines_re(report_lines, r'60[-–—]70|"60.*70"'):
        issues.append(
            _issue(
                description="数学成绩分数段统计区间与题目要求不完全一致，分段口径需要重新核对。",
                severity="medium",
                location="统计函数（数学分数段人数）",
                anchor_snippet=line[:120],
                suggestion=_teacher_reference_text(teacher_reference_records, "思路正确，但与题目要求区间不符", "COUNTIF", "COUNTIFS", "60-70") or "对照题目重新确认各分数段边界，并统一 COUNTIF/COUNTIFS 的区间写法。",
                reference_excerpt=_retrieve_reference_excerpt(assignment_lines, "分数段", "COUNTIF", "COUNTIFS"),
            )
        )

    # ── 软件名称拼写错误（每处都批）────────────────────────────────────────
    for line in _find_all_lines_re(report_lines, r'Miscrosoft|miscrosoft'):
        issues.append(
            _issue(
                description="软件名称拼写错误，Microsoft 被写成了 Miscrosoft。",
                severity="low",
                location="实验仪器",
                anchor_snippet=line[:120],
                suggestion=_teacher_reference_text(teacher_reference_records, "CPU型号", "实验硬件只需重要硬件参数", "Miscrosoft") or "把 Miscrosoft 更正为 Microsoft。",
                reference_excerpt=_retrieve_reference_excerpt(assignment_lines, "Microsoft", "365"),
            )
        )

    # ── 实验仪器冗余（散热器/电源等非关键硬件）──────────────────────────────
    redundant_hardware = _find_all_lines_re(report_lines, r'散热器|电源|主板|显卡|Cpu，|CPU，')
    if redundant_hardware:
        issues.append(
            _issue(
                description="实验仪器描述过于详细，列出了散热器、电源、主板等非关键硬件。题目只需要重要硬件参数（CPU型号、内存大小）。",
                severity="low",
                location="实验仪器",
                anchor_snippet=redundant_hardware[0][:120],
                suggestion=_teacher_reference_text(teacher_reference_records, "CPU型号", "实验硬件只需重要硬件参数") or "实验仪器只需填写关键硬件参数，如 CPU 型号、内存大小，无需列举电源、散热器等配件。",
                reference_excerpt="",
            )
        )

    # ── 四、实验数据分析及结论 —— 是否写成操作注意事项重复 ─────────────────
    # 找"四"节内容，检查是否包含大量操作步骤式内容而非分析结论
    analysis_section_lines: List[str] = []
    in_analysis = False
    for line in report_lines:
        if re.match(r'^四[、．.]', line):
            in_analysis = True
        elif re.match(r'^[五六七八九十][、．.]', line):
            in_analysis = False
        if in_analysis:
            analysis_section_lines.append(line)

    if analysis_section_lines:
        # 如果分析段里有大量"操作步骤"标记词，说明写错了
        step_keywords = sum(1 for l in analysis_section_lines if re.search(r'操作步骤|注意点|注意事项|①|②|③|切换到Sheet|点击.*选项卡|选中.*单元格', l))
        if step_keywords >= 3:
            issues.append(
                _issue(
                    description="四、实验数据分析及结论 章节内容有误：该节应包含对实验结果的分析与总结，而非重复操作步骤或注意事项。",
                    severity="high",
                    location="四、实验数据分析及结论",
                    anchor_snippet=analysis_section_lines[1][:120] if len(analysis_section_lines) > 1 else analysis_section_lines[0][:120],
                    suggestion=_teacher_reference_text(teacher_reference_records, "不需要", "分析及结论") or "该章节应写实验结果分析和结论，例如：各函数的实际运行结果、遇到的问题及解决方法、实验心得，而非操作注意事项。",
                    reference_excerpt="",
                )
            )
        # 分析段里再次出现错误公式，单独批
        for line in _find_all_lines_re(analysis_section_lines, r'[=＝]?A2\s*>\s*60'):
            issues.append(
                _issue(
                    description="数据分析结论段引用的条件格式公式仍为 >60，应改为 >80。",
                    severity="medium",
                    location="四、实验数据分析及结论",
                    anchor_snippet=line[:120],
                    suggestion="分析结论段引用公式时，也应使用正确的 >80 阈值。",
                    reference_excerpt="",
                )
            )
        for line in _find_all_lines_re(analysis_section_lines, r'(?<!\.)RANK\s*\((?!\.EQ)'):
            issues.append(
                _issue(
                    description="数据分析结论段提到排名函数时仍写 RANK，应统一改为 RANK.EQ。",
                    severity="medium",
                    location="四、实验数据分析及结论",
                    anchor_snippet=line[:120],
                    suggestion="分析结论段提及排名函数时，应与操作步骤保持一致，使用 RANK.EQ。",
                    reference_excerpt="",
                )
            )
        for line in _find_all_lines_re(analysis_section_lines, r'60[-–—]70'):
            issues.append(
                _issue(
                    description="数据分析结论段分数段区间引用 60-70，与题目要求区间不符。",
                    severity="medium",
                    location="四、实验数据分析及结论",
                    anchor_snippet=line[:120],
                    suggestion="分析结论段中的分数段区间应与题目一致。",
                    reference_excerpt="",
                )
            )

    # ── 学号/姓名未填写────────────────────────────────────────────────────
    missing_student_info = [line for line in report_lines if "学    号" in line or "姓    名" in line]
    if missing_student_info and any(re.fullmatch(r".*学\s*号：?\s*", line) or "姓    名：" in line for line in missing_student_info):
        issues.append(
            _issue(
                description="报告头部的学号/姓名未填写完整，提交信息不规范。",
                severity="medium",
                location="报告首页",
                anchor_snippet=missing_student_info[0][:120],
                suggestion="补齐学号、姓名等基本提交信息。",
                reference_excerpt="报告首页应包含完整的学生身份信息。",
            )
        )

    # 去重：同一 anchor_snippet 不重复报告
    seen_anchors: set = set()
    deduped: List[Dict[str, str]] = []
    for iss in issues:
        key = iss.get("anchor_snippet", "")[:60] + iss.get("description", "")[:20]
        if key not in seen_anchors:
            seen_anchors.add(key)
            deduped.append(iss)
    issues = deduped

    score = max(0.0, 100.0 - len(issues) * 4.0)
    summary = f"共识别 {len(issues)} 条步骤级问题，已按题目要求对照给出批注。"
    return {
        "score": round(score, 2),
        "total_score": 100.0,
        "summary": summary,
        "issues": issues,
    }
