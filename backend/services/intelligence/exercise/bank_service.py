"""
exercise_bank_service.py — 分级题库服务
三级架构：Redis 热缓存 → PostgreSQL 题库 → LLM 实时生成
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import random
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import (
    Boolean, Column, DateTime, Float, Integer, String, Text,
    select, update, func, Index
)
from sqlalchemy.dialects.postgresql import UUID, JSONB

from common.database.postgresql import Base, AsyncSessionLocal

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────────
# Redis 客户端（懒加载，失败时静默降级）
# ──────────────────────────────────────────────────
_redis_client = None

async def get_redis():
    global _redis_client
    if _redis_client is not None:
        return _redis_client
    try:
        import redis.asyncio as aioredis
        _redis_client = aioredis.Redis(host="127.0.0.1", port=6379, db=2,
                                        decode_responses=True, socket_timeout=0.3)
        await _redis_client.ping()
        logger.info("[BankCache] Redis connected (db=2)")
    except Exception as e:
        logger.warning(f"[BankCache] Redis unavailable: {e}, falling back to DB only")
        _redis_client = None
    return _redis_client


# ──────────────────────────────────────────────────
# SQLAlchemy 模型：exercise_bank
# ──────────────────────────────────────────────────
class ExerciseBank(Base):
    """与学生无关的纯题目库。存 LLM 生成 + 模板题，按知识点/难度/题型索引。"""
    __tablename__ = "exercise_bank"

    id          = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    bank_id     = Column(String(120), unique=True, index=True, nullable=False)
    course_name = Column(String(200), nullable=False, index=True)
    knowledge_point = Column(String(200), nullable=False, index=True)
    difficulty  = Column(String(20), nullable=False, index=True)   # easy/medium/hard
    exercise_type = Column(String(50), nullable=False, index=True) # choice/blank/coding
    question    = Column(Text, nullable=False)
    question_hash = Column(String(64), unique=True, index=True)    # SHA-256，去重
    options     = Column(JSONB, nullable=True)
    answer      = Column(Text, nullable=True)
    explanation = Column(Text, nullable=True)
    bloom_level = Column(String(50), nullable=True)
    difficulty_score = Column(JSONB, nullable=True)
    quality_score = Column(Float, default=0.5)     # [0,1]，由答题结果更新
    use_count   = Column(Integer, default=0)
    correct_count = Column(Integer, default=0)
    generated_by = Column(String(20), default="llm")  # llm / template
    is_active   = Column(Boolean, default=True)
    created_at  = Column(DateTime, default=datetime.utcnow)
    last_used_at = Column(DateTime, nullable=True)

    __table_args__ = (
        Index("idx_bank_lookup",
              "course_name", "knowledge_point", "difficulty", "exercise_type", "is_active"),
        Index("idx_bank_quality", "quality_score"),
    )


# ──────────────────────────────────────────────────
# 辅助：计算题目指纹（去重）
# ──────────────────────────────────────────────────
def _question_hash(question_text: str) -> str:
    return hashlib.sha256(question_text.strip().encode()).hexdigest()


# ──────────────────────────────────────────────────
# Redis key 规范
# ──────────────────────────────────────────────────
BANK_CACHE_TTL = 6 * 3600  # 6 小时

def _cache_key(course: str, kp: str, diff: str, etype: str) -> str:
    safe = lambda s: s.replace(" ", "_").replace("（", "").replace("）", "")[:30]
    return f"bank:{safe(course)}:{safe(kp)}:{diff}:{etype}"

def _fill_queue_key() -> str:
    return "bank_fill_queue"


# ──────────────────────────────────────────────────
# 写入题库
# ──────────────────────────────────────────────────
async def save_to_bank(exercise: Dict[str, Any], course_name: str,
                       knowledge_point: str) -> Optional[str]:
    """
    将 LLM / 模板生成的题目写入 exercise_bank。
    - 去重：question_hash 已存在则跳过
    - 返回 bank_id（新写入）或 None（重复）
    """
    q_text = exercise.get("question", "").strip()
    if not q_text:
        return None

    q_hash = _question_hash(q_text)
    bank_id = f"bank_{uuid.uuid4().hex[:16]}"

    async with AsyncSessionLocal() as session:
        # 检查是否重复
        existing = await session.execute(
            select(ExerciseBank.bank_id).where(ExerciseBank.question_hash == q_hash)
        )
        if existing.scalar_one_or_none():
            return None   # 重复，跳过

        row = ExerciseBank(
            bank_id=bank_id,
            course_name=course_name,
            knowledge_point=knowledge_point,
            difficulty=exercise.get("difficulty", "medium"),
            exercise_type=exercise.get("type", exercise.get("exercise_type", "choice")),
            question=q_text,
            question_hash=q_hash,
            options=exercise.get("options"),
            answer=exercise.get("answer"),
            explanation=exercise.get("explanation"),
            bloom_level=exercise.get("bloom_level"),
            difficulty_score=exercise.get("difficulty_score"),
            generated_by=exercise.get("generated_by", "llm"),
        )
        session.add(row)
        try:
            await session.commit()
        except Exception:
            await session.rollback()
            return None

    # 回填 Redis：追加到对应列表
    await _redis_append(course_name, knowledge_point,
                        exercise.get("difficulty", "medium"),
                        exercise.get("type", "choice"),
                        {**exercise, "bank_id": bank_id})
    return bank_id


# ──────────────────────────────────────────────────
# Redis 缓存操作
# ──────────────────────────────────────────────────
async def _redis_append(course, kp, diff, etype, exercise_data: dict):
    r = await get_redis()
    if not r:
        return
    key = _cache_key(course, kp, diff, etype)
    try:
        # 存 JSON list（RPUSH），限制最多 30 题
        payload = json.dumps(exercise_data, ensure_ascii=False)
        await r.rpush(key, payload)
        await r.ltrim(key, -30, -1)
        await r.expire(key, BANK_CACHE_TTL)
    except Exception as e:
        logger.debug(f"[BankCache] redis_append failed: {e}")


async def _redis_get_random(course, kp, diff, etype,
                             exclude_questions: List[str] = None) -> Optional[Dict]:
    """从 Redis 随机取一道题，排除已做过的。"""
    r = await get_redis()
    if not r:
        return None
    key = _cache_key(course, kp, diff, etype)
    try:
        length = await r.llen(key)
        if not length:
            return None
        # 随机取最多 8 个候选，选第一个未做过的
        indices = random.sample(range(length), min(8, length))
        for idx in indices:
            raw = await r.lindex(key, idx)
            if not raw:
                continue
            ex = json.loads(raw)
            if exclude_questions and ex.get("question", "") in exclude_questions:
                continue
            return ex
    except Exception as e:
        logger.debug(f"[BankCache] redis_get_random failed: {e}")
    return None


async def _redis_preload(course, kp, diff, etype, exercises: List[Dict]):
    """批量写入 Redis（预热时使用）。"""
    r = await get_redis()
    if not r:
        return
    key = _cache_key(course, kp, diff, etype)
    try:
        pipe = r.pipeline()
        pipe.delete(key)
        for ex in exercises:
            pipe.rpush(key, json.dumps(ex, ensure_ascii=False))
        pipe.expire(key, BANK_CACHE_TTL)
        await pipe.execute()
        logger.debug(f"[BankCache] Preloaded {len(exercises)} to {key}")
    except Exception as e:
        logger.debug(f"[BankCache] redis_preload failed: {e}")


# ──────────────────────────────────────────────────
# Tier-2：PostgreSQL 题库检索
# ──────────────────────────────────────────────────
async def fetch_from_bank(
    course_name: str,
    knowledge_point: str,
    difficulty: str,
    exercise_type: str,
    exclude_seen: List[str] = None,   # 已做过的 bank_id
    count: int = 1,
) -> List[Dict]:
    """
    从 PostgreSQL 题库取题，排除已做过的，按质量分降序随机化。
    """
    async with AsyncSessionLocal() as session:
        q = select(ExerciseBank).where(
            ExerciseBank.course_name == course_name,
            ExerciseBank.knowledge_point == knowledge_point,
            ExerciseBank.difficulty == difficulty,
            ExerciseBank.exercise_type == exercise_type,
            ExerciseBank.is_active == True,
        )
        if exclude_seen:
            from sqlalchemy import not_
            q = q.where(not_(ExerciseBank.bank_id.in_(exclude_seen)))
        # 按质量分加权随机：取 top-30，再在内存里随机选
        q = q.order_by(ExerciseBank.quality_score.desc()).limit(30)
        res = await session.execute(q)
        rows = res.scalars().all()

    if not rows:
        return []

    # 加权随机（quality_score 高的概率更大）
    weights = [max(0.1, r.quality_score) for r in rows]
    selected = random.choices(rows, weights=weights, k=min(count, len(rows)))
    # 去重（random.choices 允许重复）
    seen_ids = set()
    unique = []
    for r in selected:
        if r.bank_id not in seen_ids:
            seen_ids.add(r.bank_id)
            unique.append(r)

    return [_bank_row_to_dict(r) for r in unique]


def _bank_row_to_dict(row: ExerciseBank) -> Dict:
    return {
        "bank_id":      row.bank_id,
        "question":     row.question,
        "options":      row.options,
        "answer":       row.answer,
        "explanation":  row.explanation,
        "knowledge_points": [row.knowledge_point],
        "difficulty":   row.difficulty,
        "exercise_type": row.exercise_type,
        "bloom_level":  row.bloom_level,
        "difficulty_score": row.difficulty_score,
        "generated_by": row.generated_by,
        "source":       "bank",          # 告诉前端：来自题库
        "quality_score": row.quality_score,
    }


# ──────────────────────────────────────────────────
# 题库主入口：三级查询
# ──────────────────────────────────────────────────
async def get_exercise_from_bank(
    course_name: str,
    knowledge_point: str,
    difficulty: str,
    exercise_type: str,
    exclude_questions: List[str] = None,
    exclude_bank_ids: List[str] = None,
) -> Optional[Dict]:
    """
    三级查询：Redis → PostgreSQL → None (需要 LLM 生成)
    """
    exclude_questions = exclude_questions or []

    # Tier 1: Redis
    ex = await _redis_get_random(course_name, knowledge_point, difficulty,
                                  exercise_type, exclude_questions)
    if ex:
        ex["source"] = "cache"
        return ex

    # Tier 2: PostgreSQL
    results = await fetch_from_bank(
        course_name, knowledge_point, difficulty, exercise_type,
        exclude_seen=exclude_bank_ids, count=1
    )
    if results:
        ex = results[0]
        # 回写 Redis（热点预热）
        await _redis_append(course_name, knowledge_point, difficulty, exercise_type, ex)
        return ex

    # Tier 3: 未命中，返回 None，调用方负责 LLM 生成
    return None


# ──────────────────────────────────────────────────
# 质量反馈回流（答题后调用）
# ──────────────────────────────────────────────────
async def update_bank_quality(bank_id: str, is_correct: bool):
    """
    学生答题后更新题目质量分：
    - 答对：quality_score 微升（0.02），说明题目难度适当
    - 答错：quality_score 微降（0.01），高错误率题可能过难或有歧义
    - 连续被所有学生答错率 > 90%：自动标记 is_active=False（下次预热时排除）
    """
    if not bank_id:
        return
    async with AsyncSessionLocal() as session:
        res = await session.execute(
            select(ExerciseBank).where(ExerciseBank.bank_id == bank_id)
        )
        row = res.scalar_one_or_none()
        if not row:
            return
        row.use_count += 1
        if is_correct:
            row.correct_count += 1
        row.last_used_at = datetime.utcnow()
        # 更新质量分（指数移动平均，α=0.1）
        actual = 1.0 if is_correct else 0.0
        row.quality_score = row.quality_score * 0.9 + actual * 0.1
        # 低质量自动下架：做了 ≥10 次且正确率 < 20%
        if row.use_count >= 10 and row.correct_count / row.use_count < 0.20:
            row.is_active = False
            logger.info(f"[BankQuality] {bank_id} deactivated (low quality)")
        await session.commit()


# ──────────────────────────────────────────────────
# 统计：各组合现有题目数
# ──────────────────────────────────────────────────
async def get_bank_stats() -> Dict[str, int]:
    """返回 {'{kp}:{diff}:{type}': count} 方便预热决策。"""
    async with AsyncSessionLocal() as session:
        res = await session.execute(
            select(
                ExerciseBank.knowledge_point,
                ExerciseBank.difficulty,
                ExerciseBank.exercise_type,
                func.count(ExerciseBank.id).label("cnt"),
            )
            .where(ExerciseBank.is_active == True)
            .group_by(
                ExerciseBank.knowledge_point,
                ExerciseBank.difficulty,
                ExerciseBank.exercise_type,
            )
        )
        return {
            f"{r.knowledge_point}:{r.difficulty}:{r.exercise_type}": r.cnt
            for r in res.all()
        }


# ──────────────────────────────────────────────────
# 后台预热 Worker
# ──────────────────────────────────────────────────
PREHEAT_TARGETS = {
    "面向对象程序设计（Java）": {
        "kps": [
            "类与对象", "封装", "继承", "多态", "抽象类", "接口",
            "构造方法", "异常处理", "集合框架", "泛型",
            "lambda表达式", "Stream API", "IO流", "线程基础",
        ],
        "difficulties": ["easy", "medium", "hard"],
        "types": ["choice", "blank"],   # coding 不预热（答案太长，随机性太大）
        "min_per_combo": 10,
    },
    "计算机科学与技术专业导论": {
        "kps": [
            "计算机基础知识", "程序设计基础", "算法概念", "数据结构基础",
            "二进制与编码", "软件工程概念", "计算机网络基础",
        ],
        "difficulties": ["easy", "medium"],
        "types": ["choice", "blank"],
        "min_per_combo": 8,
    }
}


async def preheat_worker(max_concurrent: int = 3, max_total_new: int = 50):
    """
    后台预热：遍历所有 KP×diff×type 组合，不足 min_per_combo 的补充生成。
    max_concurrent: 同时并发的 LLM 调用数
    max_total_new:  本次预热最多新生成的题目数（防止启动时打爆 API）
    """
    from services.intelligence.exercise.main import (
        generate_exercise_with_llm, normalize_knowledge_point, get_course_config
    )

    stats = await get_bank_stats()
    total_new = 0
    semaphore = asyncio.Semaphore(max_concurrent)

    async def fill_combo(course, kp, diff, etype, need):
        nonlocal total_new
        async with semaphore:
            generated = 0
            for _ in range(need):
                if total_new >= max_total_new:
                    return
                try:
                    # 已有题目作去重参考
                    existing = await fetch_from_bank(course, kp, diff, etype, count=30)
                    prev_qs = [e["question"] for e in existing]

                    ex = await asyncio.wait_for(
                        generate_exercise_with_llm(
                            knowledge_point=kp,
                            difficulty=diff,
                            exercise_type=etype,
                            course_name=course,
                            previous_questions=prev_qs,
                        ),
                        timeout=30,
                    )
                    ex["type"] = etype
                    bank_id = await save_to_bank(ex, course, kp)
                    if bank_id:
                        generated += 1
                        total_new += 1
                except asyncio.TimeoutError:
                    logger.warning(f"[Preheat] Timeout: {course}:{kp}:{diff}:{etype}")
                except Exception as e:
                    logger.warning(f"[Preheat] Error {kp}: {e}")
                await asyncio.sleep(0.5)   # 避免突发请求过多

            if generated:
                logger.info(f"[Preheat] {kp}:{diff}:{etype} +{generated} new")

    tasks = []
    for course, cfg in PREHEAT_TARGETS.items():
        min_per = cfg["min_per_combo"]
        for kp in cfg["kps"]:
            nkp = normalize_knowledge_point(kp, course)
            for diff in cfg["difficulties"]:
                for etype in cfg["types"]:
                    have = stats.get(f"{nkp}:{diff}:{etype}", 0)
                    need = max(0, min_per - have)
                    if need > 0:
                        tasks.append(fill_combo(course, nkp, diff, etype, need))

    if tasks:
        logger.info(f"[Preheat] Starting: {len(tasks)} combos need filling")
        await asyncio.gather(*tasks)
        logger.info(f"[Preheat] Done: {total_new} new questions added to bank")
    else:
        logger.info("[Preheat] Bank already warm, nothing to fill")


async def daily_maintenance():
    """
    每日维护：
    1. 预热不足的组合
    2. Redis 过期 key 不用管（TTL 自动）
    3. 清理低质量题（use_count>=20 且正确率<15%）
    """
    async with AsyncSessionLocal() as session:
        from sqlalchemy import and_
        await session.execute(
            update(ExerciseBank)
            .where(
                and_(
                    ExerciseBank.use_count >= 20,
                    ExerciseBank.correct_count < ExerciseBank.use_count * 0.15,
                )
            )
            .values(is_active=False)
        )
        await session.commit()
    await preheat_worker(max_concurrent=2, max_total_new=100)
