"""
练习推荐模块

基于学生的薄弱点生成针对性的练习推荐，
为学生提供个性化的学习路径和练习建议。

支持的课程：
1. 计算机科学与技术专业导论
2. 面向对象程序设计（Java）
"""

from typing import Dict, List, Optional

from services.intelligence.teaching_loop.lite_rankers import apply_blueprint_score


# Java课程核心知识点（按优先级排序）
JAVA_CORE_KNOWLEDGE_POINTS = [
    "类与对象",
    "继承",
    "多态",
    "封装",
    "接口",
    "构造方法",
    "异常处理",
    "集合框架",
    "抽象类",
    "this关键字",
    "static关键字",
    "final关键字",
]

# 导论课程核心知识点
INTRO_CS_CORE_KNOWLEDGE_POINTS = [
    "计算机基础知识",
    "程序设计基础",
    "算法概念",
    "数据结构基础",
    "编程规范",
    "问题求解方法",
    "二进制与编码",
    "算法复杂度",
]


def build_recommendations_for_student(
    student_id: str,
    weak_points: List[Dict],
    course_name: Optional[str] = None
) -> List[Dict[str, any]]:
    """
    为学生生成练习推荐

    Args:
        student_id: 学生ID
        weak_points: 薄弱点列表
        course_name: 课程名称

    Returns:
        推荐练习列表
    """
    recommendations = []

    # 根据课程选择核心知识点
    if course_name:
        if "导论" in course_name:
            core_kps = INTRO_CS_CORE_KNOWLEDGE_POINTS
        else:
            core_kps = JAVA_CORE_KNOWLEDGE_POINTS
    else:
        core_kps = JAVA_CORE_KNOWLEDGE_POINTS

    # 如果有真实薄弱点，优先基于薄弱点推荐
    if weak_points:
        for index, weak_point in enumerate(weak_points[:5]):
            recommendation = _build_single_recommendation(
                student_id=student_id,
                weak_point=weak_point,
                index=index,
                course_name=course_name
            )
            recommendations.append(recommendation)
    else:
        # 没有薄弱点时，推荐核心知识点
        for index, kp in enumerate(core_kps[:5]):
            recommendation = _build_default_recommendation(
                student_id=student_id,
                knowledge_point=kp,
                index=index,
                course_name=course_name
            )
            recommendations.append(recommendation)

    return recommendations


def _build_single_recommendation(
    student_id: str,
    weak_point: Dict,
    index: int,
    course_name: Optional[str] = None
) -> Dict[str, any]:
    """基于单个薄弱点构建推荐"""
    knowledge_point = weak_point.get("knowledge_point", "基础概念")
    issue_count = weak_point.get("issue_count", 1)
    mastery_gap = weak_point.get("mastery_gap", 0.3)

    # ── 难度：以 mastery_gap 为主轴，issue_count 为次轴微调 ──────────────────
    # mastery_gap 大（>0.5）→ 说明基础还没建立，先 easy 巩固
    # mastery_gap 中（0.3~0.5）→ 有基础但不稳，medium
    # mastery_gap 小（<0.3）→ 接近掌握，用 issue_count 决定是否进阶
    if mastery_gap > 0.5:
        difficulty = "easy"
    elif mastery_gap > 0.3:
        difficulty = "medium"
    else:
        # 快接近掌握了：错误次数多才值得出难题
        difficulty = "hard" if issue_count >= 4 else "medium"

    # ── Bloom 层次：gap 大时先理解，gap 小且错误多时升到分析 ─────────────────
    if mastery_gap > 0.5:
        bloom_level = "understand"
    elif mastery_gap > 0.3 or issue_count <= 2:
        bloom_level = "apply"
    else:
        bloom_level = "analyze"

    # 决定题型
    if "类" in knowledge_point or "对象" in knowledge_point or "继承" in knowledge_point or "多态" in knowledge_point:
        exercise_type = "coding"
    else:
        exercise_type = "choice" if index % 2 == 0 else "blank"

    # 构建题目蓝图
    question_blueprint = {
        "knowledge_point": knowledge_point,
        "bloom_level": bloom_level,
        "difficulty": difficulty,
        "exercise_type": exercise_type,
        "evidence_source": weak_point.get("latest_source", "近期批改问题"),
        "target_misconception": (weak_point.get("suggestions") or ["先完成一组针对性练习"])[0],
    }

    # 应用蓝图评分
    scored_blueprint = apply_blueprint_score(question_blueprint)

    # 生成推荐理由
    if issue_count == 1:
        reason = f"最近在\"{knowledge_point}\"相关问题上出现过一次错误，需要巩固理解。"
    else:
        reason = f"最近作业中\"{knowledge_point}\"相关问题出现 {issue_count} 次，需要重点练习。"

    return {
        "exercise_id": f"rec_{student_id}_{index}",
        "knowledge_point": knowledge_point,
        "course_name": course_name,
        "reason": reason,
        "difficulty": scored_blueprint["difficulty"],
        "bloom_level": bloom_level,
        "exercise_type": exercise_type,
        "suggestion": (weak_point.get("suggestions") or ["先完成一组针对性练习"])[0],
        "question_blueprint": scored_blueprint,
        "blueprint_score": scored_blueprint["blueprint_score"],
        "recommended_actions": [
            f"先回看 {question_blueprint['evidence_source']} 暴露的问题，再做这组练习。",
            f"完成练习后复盘\"{knowledge_point}\"的核心概念与常见误区。",
            f"如果仍然出错，建议观看相关教学视频。",
        ],
        "issue_count": issue_count,
        "mastery_gap": mastery_gap,
        "priority_score": weak_point.get("priority_score", 0),
    }


def _build_default_recommendation(
    student_id: str,
    knowledge_point: str,
    index: int,
    course_name: Optional[str] = None
) -> Dict[str, any]:
    """构建默认推荐（没有薄弱点时）"""
    # 根据知识点决定题型
    if "类" in knowledge_point or "对象" in knowledge_point or "继承" in knowledge_point or "多态" in knowledge_point:
        exercise_type = "coding"
    else:
        exercise_type = "choice"

    difficulty = "medium"

    # 构建题目蓝图
    question_blueprint = {
        "knowledge_point": knowledge_point,
        "bloom_level": "understand",
        "difficulty": difficulty,
        "exercise_type": exercise_type,
        "evidence_source": "核心知识点推荐",
        "target_misconception": "先完成一组基础练习",
    }

    scored_blueprint = apply_blueprint_score(question_blueprint)

    return {
        "exercise_id": f"rec_{student_id}_{index}",
        "knowledge_point": knowledge_point,
        "course_name": course_name,
        "reason": f"核心知识点\"{knowledge_point}\"推荐练习",
        "difficulty": difficulty,
        "bloom_level": "understand",
        "exercise_type": exercise_type,
        "suggestion": "先完成一组基础练习来巩固理解",
        "question_blueprint": scored_blueprint,
        "blueprint_score": scored_blueprint["blueprint_score"],
        "recommended_actions": [
            "完成练习后复盘相关知识点的核心概念。",
            "如果有疑问，回看相关教学材料。",
        ],
        "issue_count": 0,
        "mastery_gap": 0.2,
        "priority_score": 0.5,
    }


def get_knowledge_point_priority(
    knowledge_point: str,
    course_name: Optional[str] = None
) -> float:
    """
    获取知识点的优先级

    Args:
        knowledge_point: 知识点名称
        course_name: 课程名称

    Returns:
        优先级分数（0-1之间）
    """
    # Java课程优先级
    java_priorities = {
        "类与对象": 0.95,
        "继承": 0.9,
        "多态": 0.85,
        "封装": 0.85,
        "接口": 0.8,
        "构造方法": 0.75,
        "异常处理": 0.75,
        "集合框架": 0.7,
        "抽象类": 0.7,
        "this关键字": 0.6,
        "static关键字": 0.6,
        "final关键字": 0.55,
    }

    # 导论课程优先级
    intro_priorities = {
        "计算机基础知识": 0.95,
        "程序设计基础": 0.9,
        "算法概念": 0.85,
        "数据结构基础": 0.8,
        "编程规范": 0.7,
        "问题求解方法": 0.7,
        "二进制与编码": 0.65,
        "算法复杂度": 0.6,
    }

    if course_name:
        if "导论" in course_name:
            priorities = intro_priorities
        else:
            priorities = java_priorities
    else:
        priorities = java_priorities

    return priorities.get(knowledge_point, 0.5)
