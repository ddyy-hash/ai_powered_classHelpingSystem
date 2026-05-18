"""
学生状态分析模块

基于作业批改结果分析学生的学习状态，
提取薄弱点，计算掌握度，生成学习建议。

支持的课程：
1. 计算机科学与技术专业导论
2. 面向对象程序设计（Java）
"""

from __future__ import annotations

import math
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional

from services.intelligence.teaching_loop.lite_rankers import apply_risk_priority


# ============================================================
# 课程对应的知识点推断规则
# ============================================================

# 面向对象程序设计（Java）课程知识点规则
JAVA_KNOWLEDGE_POINT_RULES = [
    # 类与对象
    ("类", "类与对象"),
    ("对象", "类与对象"),
    ("class", "类与对象"),
    ("instance", "类与对象"),
    ("实例", "类与对象"),

    # 封装
    ("封装", "封装"),
    ("private", "封装"),
    ("public", "封装"),
    ("protected", "封装"),
    ("访问修饰符", "封装"),
    ("getter", "封装"),
    ("setter", "封装"),

    # 继承
    ("继承", "继承"),
    ("extends", "继承"),
    ("父类", "继承"),
    ("子类", "继承"),
    ("super", "继承"),
    ("base class", "继承"),

    # 多态
    ("多态", "多态"),
    ("polymorphism", "多态"),
    ("override", "多态"),
    ("重写", "多态"),
    ("overload", "多态"),
    ("重载", "多态"),

    # 抽象类
    ("抽象类", "抽象类"),
    ("abstract", "抽象类"),

    # 接口
    ("接口", "接口"),
    ("interface", "接口"),
    ("implements", "接口"),

    # 构造方法
    ("构造", "构造方法"),
    ("constructor", "构造方法"),
    ("new ", "构造方法"),

    # this关键字
    ("this", "this关键字"),

    # static关键字
    ("static", "static关键字"),

    # final关键字
    ("final", "final关键字"),

    # 异常处理
    ("异常", "异常处理"),
    ("exception", "异常处理"),
    ("try", "异常处理"),
    ("catch", "异常处理"),
    ("throw", "异常处理"),
    ("throws", "异常处理"),

    # 集合框架
    ("集合", "集合框架"),
    ("collection", "集合框架"),
    ("ArrayList", "集合框架"),
    ("LinkedList", "集合框架"),
    ("HashMap", "集合框架"),
    ("Map", "集合框架"),
    ("List", "集合框架"),
    ("Set", "集合框架"),

    # 泛型
    ("泛型", "泛型"),
    ("generic", "泛型"),
    ("<T>", "泛型"),

    # IO流
    ("IO", "IO流"),
    ("流", "IO流"),
    ("stream", "IO流"),
    ("file", "IO流"),
    ("File", "IO流"),

    # 线程基础
    ("线程", "线程基础"),
    ("thread", "线程基础"),
    ("Thread", "线程基础"),
    ("synchronized", "线程基础"),
    ("runnable", "线程基础"),

    # Swing GUI
    ("Swing", "Swing GUI"),
    ("GUI", "Swing GUI"),
    ("窗口", "Swing GUI"),
    ("JFrame", "Swing GUI"),
    ("JButton", "Swing GUI"),

    # 设计模式基础
    ("设计模式", "设计模式基础"),
    ("singleton", "设计模式基础"),
    ("单例", "设计模式基础"),
    ("factory", "设计模式基础"),
    ("工厂", "设计模式基础"),

    # Java反射
    ("反射", "Java反射"),
    ("reflect", "Java反射"),
    ("Class", "Java反射"),

    # 包与访问修饰符
    ("package", "包与访问修饰符"),
    ("包", "包与访问修饰符"),

    # toString方法
    ("toString", "toString方法"),

    # equals方法
    ("equals", "equals方法"),
    ("hashCode", "hashCode方法"),

    # 内部类
    ("内部类", "内部类"),
    ("inner class", "内部类"),
    ("匿名类", "内部类"),

    # lambda表达式
    ("lambda", "lambda表达式"),

    # Stream API
    ("Stream", "Stream API"),
    ("stream", "Stream API"),

    # 注解
    ("注解", "注解"),
    ("annotation", "注解"),

    # JDBC数据库连接
    ("JDBC", "JDBC数据库连接"),
    ("数据库", "JDBC数据库连接"),
    ("SQL", "JDBC数据库连接"),

    # 枚举类型
    ("枚举", "枚举类型"),
    ("enum", "枚举类型"),

    # 可变参数
    ("可变参数", "可变参数"),
    ("varargs", "可变参数"),
]

# 计算机科学与技术专业导论课程知识点规则
INTRO_CS_KNOWLEDGE_POINT_RULES = [
    # 计算机基础知识
    ("计算机", "计算机基础知识"),
    ("CPU", "计算机基础知识"),
    ("内存", "计算机基础知识"),
    ("硬盘", "计算机基础知识"),
    ("硬件", "计算机基础知识"),

    # 程序设计基础
    ("程序", "程序设计基础"),
    ("编程", "程序设计基础"),
    ("代码", "程序设计基础"),
    ("语句", "程序设计基础"),

    # 算法概念
    ("算法", "算法概念"),
    ("algorithm", "算法概念"),
    ("排序", "算法概念"),
    ("查找", "算法概念"),

    # 数据结构基础
    ("数据结构", "数据结构基础"),
    ("数组", "数据结构基础"),
    ("链表", "数据结构基础"),
    ("栈", "数据结构基础"),
    ("队列", "数据结构基础"),
    ("树", "数据结构基础"),

    # 软件工程概念
    ("软件工程", "软件工程概念"),
    ("开发", "软件工程概念"),
    ("测试", "软件工程概念"),
    ("调试", "软件工程概念"),

    # 计算机网络基础
    ("网络", "计算机网络基础"),
    ("TCP", "计算机网络基础"),
    ("IP", "计算机网络基础"),
    ("HTTP", "计算机网络基础"),
    ("协议", "计算机网络基础"),

    # 数据库基础
    ("数据库", "数据库基础"),
    ("SQL", "数据库基础"),
    ("表", "数据库基础"),
    ("查询", "数据库基础"),

    # 操作系统概念
    ("操作系统", "操作系统概念"),
    ("OS", "操作系统概念"),
    ("进程", "操作系统概念"),
    ("线程", "操作系统概念"),
    ("调度", "操作系统概念"),

    # 信息技术发展
    ("AI", "信息技术发展"),
    ("人工智能", "信息技术发展"),
    ("大数据", "信息技术发展"),
    ("云计算", "信息技术发展"),
    ("物联网", "信息技术发展"),

    # 编程规范
    ("规范", "编程规范"),
    ("注释", "编程规范"),
    ("命名", "编程规范"),
    ("风格", "编程规范"),

    # 问题求解方法
    ("问题求解", "问题求解方法"),
    ("分解", "问题求解方法"),
    ("递归", "问题求解方法"),

    # 计算机历史
    ("历史", "计算机历史"),
    ("发展", "计算机历史"),
    ("图灵", "计算机历史"),

    # 二进制与编码
    ("二进制", "二进制与编码"),
    ("bit", "二进制与编码"),
    ("byte", "二进制与编码"),
    ("编码", "二进制与编码"),
    ("ASCII", "二进制与编码"),
    ("Unicode", "二进制与编码"),

    # 算法复杂度
    ("复杂度", "算法复杂度"),
    ("O(n)", "算法复杂度"),
    ("时间复杂度", "算法复杂度"),
    ("空间复杂度", "算法复杂度"),

    # 流程图
    ("流程图", "流程图"),

    # 伪代码
    ("伪代码", "伪代码"),
]

# 合并知识点规则
KNOWLEDGE_POINT_RULES = JAVA_KNOWLEDGE_POINT_RULES + INTRO_CS_KNOWLEDGE_POINT_RULES

# 严重程度权重
SEVERITY_WEIGHTS = {
    "low": 0.2,
    "info": 0.2,
    "medium": 0.45,
    "warning": 0.45,
    "high": 0.75,
    "error": 0.75
}


def _parse_timestamp(value: Any) -> datetime | None:
    """解析时间戳"""
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, str) and value:
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
        except ValueError:
            return None
    return None


def infer_knowledge_point(issue: Dict[str, Any], course_name: Optional[str] = None) -> str:
    """
    根据问题内容推断知识点

    Args:
        issue: 问题数据
        course_name: 课程名称，用于优先匹配特定课程的规则

    Returns:
        知识点名称
    """
    haystack = " ".join(
        str(issue.get(key, "") or "")
        for key in ("title", "reason", "description", "suggestion", "location", "type")
    ).lower()

    # 根据课程选择知识点规则
    if course_name:
        if "导论" in course_name or "intro" in course_name.lower():
            rules = INTRO_CS_KNOWLEDGE_POINT_RULES
        else:
            rules = JAVA_KNOWLEDGE_POINT_RULES
    else:
        rules = KNOWLEDGE_POINT_RULES

    # 遍历规则进行匹配
    for keyword, point in rules:
        if keyword.lower() in haystack:
            return point

    return "基础概念"


def infer_course_from_filename(filename: str) -> Optional[str]:
    """
    根据文件名推断课程名称

    Args:
        filename: 文件名

    Returns:
        课程名称
    """
    if not filename:
        return None

    filename_lower = filename.lower()

    # Java课程标识
    if any(keyword in filename_lower for keyword in ["oop", "java", "面向对象", "oop_java"]):
        return "面向对象程序设计（Java）"

    # 导论课程标识
    if any(keyword in filename_lower for keyword in ["intro", "导论", "专业导论", "cs_intro", "计算机科学"]):
        return "计算机科学与技术专业导论"

    return None


def build_mastery_states(
    reviews: Iterable[Dict[str, Any]],
    course_name: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    从作业批改结果构建掌握度状态

    Args:
        reviews: 作业批改结果列表
        course_name: 课程名称

    Returns:
        掌握度状态列表
    """
    grouped: Dict[str, Dict[str, Any]] = defaultdict(
        lambda: {
            "knowledge_point": "",
            "issue_count": 0,
            "severity_score": 0.0,
            "latest_source": "",
            "suggestions": [],
            "sources": [],
            "related_reviews": set(),
            "evidence_sources": set(),
            "scores": [],
            "review_scores": {},
            "last_seen_at": None,
        }
    )

    for review in reviews or []:
        review_id = review.get("review_id")
        review_score = float(review.get("score", 0) or 0)
        review_time = _parse_timestamp(review.get("created_at") or review.get("grading_time"))

        # 从批改结果中提取课程信息
        review_course = review.get("course") or review.get("course_name")
        if review_course and not course_name:
            # 尝试从批改结果推断课程
            pass

        for issue in review.get("issues", []) or []:
            point = infer_knowledge_point(issue, course_name)
            bucket = grouped[point]
            source = issue.get("location") or issue.get("reason") or "近期作业问题"
            severity = str(issue.get("severity", "medium")).lower()

            bucket["knowledge_point"] = point
            bucket["issue_count"] += 1
            bucket["severity"] = severity
            bucket["severity_score"] += SEVERITY_WEIGHTS.get(severity, 0.45)
            bucket["latest_source"] = source
            bucket["scores"].append(review_score)
            score_key = review_id or (review_time.isoformat() if review_time else f"review-{len(bucket['review_scores']) + 1}")
            bucket["review_scores"][score_key] = review_score
            if review_id:
                bucket["related_reviews"].add(review_id)
            bucket["evidence_sources"].add(source)
            if review_time and (bucket["last_seen_at"] is None or review_time > bucket["last_seen_at"]):
                bucket["last_seen_at"] = review_time

            suggestion = issue.get("suggestion")
            if suggestion and suggestion not in bucket["suggestions"]:
                bucket["suggestions"].append(suggestion)

            bucket["sources"].append(
                {
                    "review_id": review_id,
                    "source": source,
                    "reason": issue.get("reason") or issue.get("message") or issue.get("description"),
                    "severity": severity,
                }
            )

    now = datetime.now(timezone.utc)
    mastery_states: List[Dict[str, Any]] = []

    for bucket in grouped.values():
        avg_score = (sum(bucket["scores"]) / len(bucket["scores"])) if bucket["scores"] else 78.0
        score_series = list(bucket["review_scores"].values())
        latest_score = score_series[0] if score_series else avg_score
        previous_score = score_series[1] if len(score_series) > 1 else latest_score
        score_delta = round(float(latest_score) - float(previous_score), 2)
        last_seen_at = bucket["last_seen_at"] or now
        days_since_seen = max((now - last_seen_at).total_seconds() / 86400, 0)
        recency_factor = round(math.exp(-days_since_seen / 30.0), 4)
        recurrence = bucket["issue_count"]
        severity_mean = bucket["severity_score"] / max(recurrence, 1)
        mastery_estimate = max(0.05, min(0.95, avg_score / 100 - severity_mean * 0.2 - recurrence * 0.03))
        mastery_gap = round(1 - mastery_estimate, 4)
        current_mastery_percent = round(mastery_estimate * 100, 1)
        predicted_mastery_7d = max(
            5.0,
            min(
                98.0,
                current_mastery_percent
                + score_delta * 0.35
                - (1 - recency_factor) * 12
                - min(recurrence, 5) * 2.6
                + min(len(bucket["evidence_sources"]), 4) * 1.4,
            ),
        )
        prediction_confidence = round(
            max(
                0.15,
                min(
                    0.98,
                    0.24
                    + min(len(score_series), 5) * 0.11
                    + min(len(bucket["evidence_sources"]), 5) * 0.07
                    + recency_factor * 0.18,
                ),
            ),
            3,
        )
        mastery_trend = "up" if score_delta > 1 else "down" if score_delta < -1 else "stable"

        mastery_states.append(
            {
                "knowledge_point": bucket["knowledge_point"],
                "issue_count": recurrence,
                "severity": bucket.get("severity", "medium"),
                "latest_source": bucket["latest_source"],
                "suggestions": list(bucket["suggestions"]),
                "sources": list(bucket["sources"]),
                "related_review_count": len(bucket["related_reviews"]),
                "evidence_source_count": len(bucket["evidence_sources"]),
                "last_seen_at": last_seen_at.isoformat(),
                "recency_factor": recency_factor,
                "mastery_estimate": round(mastery_estimate, 4),
                "current_mastery_percent": current_mastery_percent,
                "mastery_gap": mastery_gap,
                "score_delta": score_delta,
                "mastery_trend": mastery_trend,
                "predicted_mastery_7d": round(predicted_mastery_7d, 1),
                "prediction_confidence": prediction_confidence,
            }
        )

    mastery_states.sort(key=lambda item: (item["mastery_gap"], item["issue_count"], item["recency_factor"]), reverse=True)
    return mastery_states


def extract_weak_points_from_reviews(
    reviews: Iterable[Dict[str, Any]],
    course_name: Optional[str] = None
) -> List[Dict[str, Any]]:
    """
    从作业批改结果中提取薄弱点

    Args:
        reviews: 作业批改结果列表
        course_name: 课程名称

    Returns:
        薄弱点列表（已按优先级排序）
    """
    mastery_states = build_mastery_states(reviews, course_name)
    return apply_risk_priority(mastery_states)


def build_student_state_from_reviews(
    student_id: str,
    reviews: Iterable[Dict[str, Any]],
    course_name: Optional[str] = None
) -> Dict[str, Any]:
    """
    从作业批改结果构建学生学习状态

    Args:
        student_id: 学生ID
        reviews: 作业批改结果列表
        course_name: 课程名称

    Returns:
        学生学习状态数据
    """
    review_list = list(reviews or [])
    weak_points = extract_weak_points_from_reviews(review_list, course_name)
    scores = [float(item.get("score", 0) or 0) for item in review_list if item.get("score") is not None]

    mastery = round(sum(scores) / len(scores), 1) if scores else 78.0
    top_states = weak_points[:3]

    # 计算风险评分
    weighted_mastery_gap = sum(state["mastery_gap"] * 0.55 for state in top_states)
    weighted_recurrence = sum(min(state["issue_count"], 5) * 0.06 for state in top_states)
    weighted_recency = sum(state["recency_factor"] * 0.12 for state in top_states)
    risk_score = max(0.05, min(0.99, weighted_mastery_gap + weighted_recurrence + weighted_recency))

    # 确定风险等级
    if risk_score >= 0.7:
        risk = "高风险"
    elif risk_score >= 0.45:
        risk = "中风险"
    else:
        risk = "低风险"

    # 风险因素
    risk_factors = [
        {
            "knowledge_point": state["knowledge_point"],
            "mastery_gap": state["mastery_gap"],
            "recurrence": state["issue_count"],
            "recency_factor": state["recency_factor"],
            "evidence_support": state["evidence_source_count"],
            "priority_score": state.get("priority_score", 0),
        }
        for state in top_states
    ]

    # 证据引用
    evidence_refs = [
        {
            "knowledge_point": state["knowledge_point"],
            "source": state["latest_source"],
            "review_count": state["related_review_count"],
        }
        for state in top_states
    ]

    # 下一步行动建议
    next_actions: List[str] = []
    if weak_points:
        top = weak_points[0]
        next_actions.append(f"优先复习\"{top['knowledge_point']}\"，并完成一次针对性练习。")
        next_actions.append("先回看最近批改中的证据位置，再做增量练习巩固。")
    else:
        next_actions.append("当前作业表现稳定，建议继续保持并尝试更高难度练习。")

    # 证据列表
    evidence = [
        {
            "label": point["knowledge_point"],
            "source": point["latest_source"],
            "issue_count": point["issue_count"],
            "mastery_gap": point["mastery_gap"],
            "recency_factor": point["recency_factor"],
        }
        for point in weak_points[:3]
    ]

    # 遗忘因子
    forgetting_factor = round(
        max(0.08, min(0.98, max((1 - state["recency_factor"]) * 0.75 for state in top_states))),
        4,
    ) if top_states else 0.12
    evidence_support = round(sum(state["evidence_source_count"] for state in top_states) / max(len(top_states), 1), 3) if top_states else 0.0

    # 掌握状态
    if risk_score >= 0.72:
        mastery_state = "fragile"
    elif risk_score >= 0.45:
        mastery_state = "recovering"
    else:
        mastery_state = "stable"

    recommended_actions = list(next_actions)
    if top_states:
        recommended_actions.append(
            f"优先根据\"{top_states[0]['latest_source']}\"回看证据，再完成围绕\"{top_states[0]['knowledge_point']}\"的补救任务。"
        )

    return {
        "student_id": student_id,
        "course_name": course_name,
        "state_version": "research_v3",
        "mastery": mastery,
        "focus": max(45.0, min(95.0, mastery - 6)),
        "completion": max(50.0, min(98.0, 68 + len(review_list) * 4)),
        "risk": risk,
        "risk_score": round(risk_score, 3),
        "risk_factors": risk_factors,
        "evidence_refs": evidence_refs,
        "mastery_states": weak_points,
        "knowledge_point_predictions": weak_points,
        "mastery_state": mastery_state,
        "weak_points": weak_points,
        "forgetting_factor": forgetting_factor,
        "evidence_support": evidence_support,
        "next_actions": next_actions,
        "recommended_actions": recommended_actions,
        "evidence": evidence,
    }
