"""题库轮换选择算法。

实现每日轮换机制，确保题目按分布要求抽取，避免重复。
"""

import logging
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional

from sqlalchemy import select, func, and_, or_, update
from common.core.config import settings
from common.database.postgresql import AsyncSessionLocal
from services.intelligence.question_bank.db_models import QuestionBank

logger = logging.getLogger(__name__)

# 默认题型分布
DEFAULT_TYPE_DISTRIBUTION = {
    "choice": 50,
    "blank": 25,
    "short": 15,
    "judge": 10,
}

# 题库配置（若 settings 未配置则用默认值）
DAILY_ROTATION_SIZE = getattr(settings, "DAILY_ROTATION_SIZE", 100)
QUESTION_BANK_TOTAL_SIZE = getattr(settings, "QUESTION_BANK_TOTAL_SIZE", 400)


async def get_daily_rotation(
    force_refresh: bool = False,
    type_distribution: Optional[Dict[str, int]] = None,
) -> List[Dict[str, Any]]:
    """获取今日轮换的题目。

    策略:
    - 优先选择 last_used_date 距离今天最远的题目
    - 同一题目7天内不重复出现
    - 按题型分布要求抽取

    Args:
        force_refresh: 是否强制刷新轮换
        type_distribution: 题型分布配置，默认 {choice: 50, blank: 25, short: 15, judge: 10}

    Returns:
        今日轮换题目列表
    """
    distribution = type_distribution or DEFAULT_TYPE_DISTRIBUTION
    today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    seven_days_ago = today - timedelta(days=7)

    selected_questions = []

    async with AsyncSessionLocal() as session:
        for q_type, count in distribution.items():
            stmt = (
                select(QuestionBank)
                .where(
                    and_(
                        QuestionBank.question_type == q_type,
                        or_(
                            QuestionBank.last_used_date.is_(None),
                            QuestionBank.last_used_date < seven_days_ago,
                        ),
                    )
                )
                .order_by(
                    QuestionBank.last_used_date.asc(),
                    QuestionBank.usage_count.asc(),
                )
                .limit(count)
            )

            result = await session.execute(stmt)
            questions = result.scalars().all()

            for q in questions:
                selected_questions.append({
                    "id": q.id,
                    "question_text": q.question_text,
                    "question_type": q.question_type,
                    "difficulty": q.difficulty,
                    "knowledge_points": q.knowledge_points,
                    "options": q.options,
                    "answer": q.answer,
                    "explanation": q.explanation,
                })

        # 更新选中题目的 last_used_date 和 usage_count
        if selected_questions:
            question_ids = [q["id"] for q in selected_questions]
            await session.execute(
                update(QuestionBank)
                .where(QuestionBank.id.in_(question_ids))
                .values(
                    last_used_date=today,
                    usage_count=QuestionBank.usage_count + 1,
                    updated_at=datetime.utcnow(),
                )
            )
            await session.commit()

        logger.info(
            f"今日轮换: {len(selected_questions)} 道题 "
            f"(题型分布: {distribution})"
        )

    return selected_questions


async def assign_rotation_groups() -> Dict[str, Any]:
    """将题库分为4组，每组约100题。

    策略:
    - 按题型比例分配到各组
    - 确保每组题型分布均衡

    Returns:
        分组结果统计
    """
    total_groups = 4

    async with AsyncSessionLocal() as session:
        count_stmt = select(func.count(QuestionBank.id))
        count_result = await session.execute(count_stmt)
        total_count = count_result.scalar() or 0

        if total_count == 0:
            return {"success": False, "message": "题库为空，无法分组"}

        type_count_stmt = (
            select(QuestionBank.question_type, func.count(QuestionBank.id))
            .group_by(QuestionBank.question_type)
        )
        type_count_result = await session.execute(type_count_stmt)
        type_counts = dict(type_count_result.all())

        stmt = (
            select(QuestionBank)
            .order_by(QuestionBank.created_at.asc())
        )
        result = await session.execute(stmt)
        all_questions = result.scalars().all()

        questions_by_type: Dict[str, List] = {}
        for q in all_questions:
            questions_by_type.setdefault(q.question_type, []).append(q)

        group_assignments = {1: [], 2: [], 3: [], 4: []}

        for q_type, questions in questions_by_type.items():
            for i, q in enumerate(questions):
                group_id = (i % total_groups) + 1
                q.rotation_group = group_id
                group_assignments[group_id].append(q.id)

        await session.commit()

        group_stats = {
            str(group_id): len(ids)
            for group_id, ids in group_assignments.items()
        }

        logger.info(f"轮换分组完成: 总题目={total_count}, 分组统计={group_stats}")

        return {
            "success": True,
            "total_questions": total_count,
            "group_stats": group_stats,
            "type_counts": type_counts,
        }


async def check_rotation_needed() -> Dict[str, Any]:
    """检查是否需要执行轮换。

    Returns:
        轮换状态信息
    """
    today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)

    async with AsyncSessionLocal() as session:
        used_today_stmt = (
            select(func.count(QuestionBank.id))
            .where(QuestionBank.last_used_date >= today)
        )
        used_today_result = await session.execute(used_today_stmt)
        used_today_count = used_today_result.scalar() or 0

        group_stmt = (
            select(
                QuestionBank.rotation_group,
                func.count(QuestionBank.id),
            )
            .where(QuestionBank.rotation_group.isnot(None))
            .group_by(QuestionBank.rotation_group)
        )
        group_result = await session.execute(group_stmt)
        group_stats = dict(group_result.all())

        current_group = None
        min_count = float("inf")
        for group_id, count in group_stats.items():
            if count < min_count:
                min_count = count
                current_group = group_id

        rotation_needed = used_today_count < DAILY_ROTATION_SIZE

        return {
            "rotation_needed": rotation_needed,
            "current_group": current_group,
            "used_today_count": used_today_count,
            "daily_rotation_size": DAILY_ROTATION_SIZE,
            "group_stats": {str(k): v for k, v in group_stats.items()},
            "total_in_rotation": sum(group_stats.values()),
        }
