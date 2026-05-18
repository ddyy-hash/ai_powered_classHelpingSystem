"""题库抽取服务。

按条件从题库中抽取题目，优先从今日轮换中抽取，支持知识点和难度匹配。
增加用户级去重机制，避免短期内重复推送相同题目。
"""

import logging
import random
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Set

import redis.asyncio as aioredis
from sqlalchemy import select, func, and_, or_, text
from common.core.config import settings
from common.database.postgresql import AsyncSessionLocal
from services.intelligence.question_bank.db_models import QuestionBank

logger = logging.getLogger(__name__)

# Redis key 前缀
USER_QUESTION_HISTORY_PREFIX = "user:question_history:"
USER_QUESTION_HISTORY_TTL = 30 * 24 * 3600  # 30天（秒）


async def _get_user_seen_questions(user_id: str) -> Set[str]:
    """获取用户近30天见过的题目ID集合。"""
    try:
        redis_client = aioredis.from_url(
            settings.get_redis_url(),
            decode_responses=True,
            socket_connect_timeout=3,
            socket_timeout=3
        )
        key = f"{USER_QUESTION_HISTORY_PREFIX}{user_id}"
        seen_ids = await redis_client.smembers(key)
        await redis_client.close()
        return seen_ids
    except Exception as e:
        logger.warning(f"获取用户题目历史失败: {e}")
        return set()


async def _record_user_seen_questions(user_id: str, question_ids: List[str]) -> None:
    """记录用户见过的题目ID到Redis。"""
    if not question_ids:
        return
    try:
        redis_client = aioredis.from_url(
            settings.get_redis_url(),
            decode_responses=True,
            socket_connect_timeout=3,
            socket_timeout=3
        )
        key = f"{USER_QUESTION_HISTORY_PREFIX}{user_id}"
        await redis_client.sadd(key, *question_ids)
        await redis_client.expire(key, USER_QUESTION_HISTORY_TTL)
        await redis_client.close()
        logger.debug(f"记录用户 {user_id} 的 {len(question_ids)} 道题目历史")
    except Exception as e:
        logger.warning(f"记录用户题目历史失败: {e}")


async def extract_questions(
    question_type: Optional[str] = None,
    difficulty: Optional[str] = None,
    knowledge_points: Optional[List[str]] = None,
    count: int = 10,
    exclude_used_today: bool = True,
    type_distribution: Optional[Dict[str, int]] = None,
    user_id: Optional[str] = None,
    exclude_days: int = 30,
) -> List[Dict[str, Any]]:
    """按条件从题库抽取题目，增加用户级去重。

    Args:
        question_type: 题型过滤
        difficulty: 难度过滤
        knowledge_points: 知识点列表（任一匹配即可）
        count: 抽取数量
        exclude_used_today: 是否排除今日已使用的题目
        type_distribution: 题型分布（覆盖单一 question_type）
        user_id: 用户ID（用于去重，可选）
        exclude_days: 排除近N天见过的题目，默认30天

    Returns:
        抽取的题目列表
    """
    excluded_question_ids: Set[str] = set()
    if user_id:
        excluded_question_ids = await _get_user_seen_questions(user_id)
        if excluded_question_ids:
            logger.info(f"用户 {user_id} 去重：排除 {len(excluded_question_ids)} 道历史题目")

    today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)

    async with AsyncSessionLocal() as session:
        conditions = []

        if question_type:
            conditions.append(QuestionBank.question_type == question_type)

        if difficulty:
            conditions.append(QuestionBank.difficulty == difficulty)

        if knowledge_points:
            kp_conditions = []
            for kp in knowledge_points:
                kp_conditions.append(
                    text("knowledge_points @> :kp").bindparams(kp=f'["{kp}"]')
                )
            conditions.append(or_(*kp_conditions))

        if exclude_used_today:
            conditions.append(
                or_(
                    QuestionBank.last_used_date.is_(None),
                    QuestionBank.last_used_date < today,
                )
            )

        if excluded_question_ids:
            conditions.append(~QuestionBank.id.in_(excluded_question_ids))

        if type_distribution and not question_type:
            questions = await _extract_by_distribution(
                session, type_distribution, knowledge_points, difficulty,
                exclude_used_today, today, excluded_question_ids,
            )
        else:
            stmt = select(QuestionBank)
            if conditions:
                stmt = stmt.where(and_(*conditions))

            stmt = stmt.order_by(
                QuestionBank.usage_count.asc(),
                func.random(),
            ).limit(count)

            result = await session.execute(stmt)
            questions_db = result.scalars().all()
            questions = [_to_dict(q) for q in questions_db]

    if user_id and questions:
        question_ids = [str(q["id"]) for q in questions]
        await _record_user_seen_questions(user_id, question_ids)

    return questions


async def _extract_by_distribution(
    session,
    type_distribution: Dict[str, int],
    knowledge_points: Optional[List[str]],
    difficulty: Optional[str],
    exclude_used_today: bool,
    today: datetime,
    excluded_question_ids: Optional[Set[str]] = None,
) -> List[Dict[str, Any]]:
    """按题型分布抽取题目。"""
    all_questions = []

    for q_type, target_count in type_distribution.items():
        conditions = [QuestionBank.question_type == q_type]

        if difficulty:
            conditions.append(QuestionBank.difficulty == difficulty)

        if knowledge_points:
            kp_conditions = []
            for kp in knowledge_points:
                kp_conditions.append(
                    text("knowledge_points @> :kp").bindparams(kp=f'["{kp}"]')
                )
            conditions.append(or_(*kp_conditions))

        if exclude_used_today:
            conditions.append(
                or_(
                    QuestionBank.last_used_date.is_(None),
                    QuestionBank.last_used_date < today,
                )
            )

        if excluded_question_ids:
            conditions.append(~QuestionBank.id.in_(excluded_question_ids))

        stmt = (
            select(QuestionBank)
            .where(and_(*conditions))
            .order_by(
                QuestionBank.usage_count.asc(),
                func.random(),
            )
            .limit(target_count)
        )

        result = await session.execute(stmt)
        questions = result.scalars().all()
        all_questions.extend(questions)

    return [_to_dict(q) for q in all_questions]


async def get_available_count(
    question_type: Optional[str] = None,
    difficulty: Optional[str] = None,
    knowledge_points: Optional[List[str]] = None,
    exclude_used_today: bool = False,
) -> int:
    """查询可用题目数量。"""
    today = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)

    async with AsyncSessionLocal() as session:
        conditions = []

        if question_type:
            conditions.append(QuestionBank.question_type == question_type)

        if difficulty:
            conditions.append(QuestionBank.difficulty == difficulty)

        if knowledge_points:
            kp_conditions = []
            for kp in knowledge_points:
                kp_conditions.append(
                    text("knowledge_points @> :kp").bindparams(kp=f'["{kp}"]')
                )
            conditions.append(or_(*kp_conditions))

        if exclude_used_today:
            conditions.append(
                or_(
                    QuestionBank.last_used_date.is_(None),
                    QuestionBank.last_used_date < today,
                )
            )

        stmt = select(func.count(QuestionBank.id))
        if conditions:
            stmt = stmt.where(and_(*conditions))

        result = await session.execute(stmt)
        return result.scalar() or 0


def _to_dict(q: QuestionBank) -> Dict[str, Any]:
    """将 QuestionBank 模型转为字典。"""
    return {
        "id": q.id,
        "question_text": q.question_text,
        "question_type": q.question_type,
        "difficulty": q.difficulty,
        "knowledge_points": q.knowledge_points,
        "options": q.options,
        "answer": q.answer,
        "explanation": q.explanation,
        "source": q.source,
        "source_file": q.source_file,
        "is_ai_generated": q.is_ai_generated,
        "rotation_group": q.rotation_group,
        "last_used_date": q.last_used_date.isoformat() if q.last_used_date else None,
        "usage_count": q.usage_count,
        "quality_score": q.quality_score,
        "created_at": q.created_at.isoformat() if q.created_at else None,
        "updated_at": q.updated_at.isoformat() if q.updated_at else None,
    }
