"""INTELLIGENCE - Evaluate service with real PostgreSQL storage and IRT algorithm."""

import uuid
from datetime import datetime
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, HTTPException, status, Query
from pydantic import BaseModel, Field
from sqlalchemy import Column, String, Integer, Float, DateTime, Text, JSON, Boolean, select
from sqlalchemy.dialects.postgresql import UUID
from common.models.response import ResponseModel
from common.database.postgresql import Base, AsyncSessionLocal
import math

router = APIRouter(prefix="/evaluate", tags=["Intelligence - Evaluate"])

# SQLAlchemy Models
class MasteryRecord(Base):
    __tablename__ = "mastery_records"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    student_id = Column(String(255), index=True, nullable=False)
    knowledge_point_id = Column(String(255), index=True, nullable=False)
    course_id = Column(String(100), index=True, default="")
    ability = Column(Float, default=0.0)  # IRT能力参数 (theta)
    difficulty = Column(Float, default=0.5)  # 知识点难度 (beta)
    discrimination = Column(Float, default=1.0)  # 区分度 (alpha)
    guessing = Column(Float, default=0.25)  # 猜测概率 (c)
    mastery_level = Column(Float, default=0.5)  # 掌握度 (0-1)
    total_responses = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class MasteryRecordSnapshot(Base):
    __tablename__ = "mastery_record_snapshots"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    student_id = Column(String(255), index=True, nullable=False)
    knowledge_point_id = Column(String(255), index=True, nullable=False)
    source_type = Column(String(50), nullable=False)
    source_id = Column(String(255), index=True)
    target_score_ratio = Column(Float, default=0.5)
    confidence = Column(Float, default=0.0)
    ability_before = Column(Float, default=0.0)
    ability_after = Column(Float, default=0.0)
    mastery_level_before = Column(Float, default=0.0)
    mastery_level_after = Column(Float, default=0.0)
    meta_data = Column(JSON, default={})
    created_at = Column(DateTime, default=datetime.utcnow)


class EvaluationHistory(Base):
    __tablename__ = "evaluation_history"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    student_id = Column(String(255), index=True, nullable=False)
    evaluation_type = Column(String(100))  # 评估类型
    score = Column(Integer)  # 分数
    score_class = Column(String(50))  # excellent/good/medium/poor
    knowledge_points = Column(JSON)  # JSON array
    eval_metadata = Column(JSON)  # 其他元数据
    created_at = Column(DateTime, default=datetime.utcnow)


# IRT Parameters class
class IRTParameters:
    def __init__(self, ability: float = 0.0, difficulty: float = 0.5):
        self.ability = ability
        self.difficulty = difficulty
        self.discrimination = 1.0
        self.guessing = 0.25
    
    def calculate_probability(self) -> float:
        """计算正确答题的概率 - IRT 2PL模型"""
        exponent = -self.discrimination * (self.ability - self.difficulty)
        probability = self.guessing + (1 - self.guessing) / (1 + math.exp(exponent))
        return probability
    
    def update_ability(self, correct: bool, difficulty: float):
        """根据答题结果更新能力估计"""
        p = self.calculate_probability()
        info = self.discrimination ** 2 * (1 - p) * (p - self.guessing) / ((1 - self.guessing) ** 2)
        
        if info > 0.0001:
            if correct:
                self.ability += 0.1 * math.sqrt(info) * 0.1
            else:
                self.ability -= 0.1 * math.sqrt(info) * 0.1
        
        self.ability = max(-3, min(3, self.ability))
    
    def to_dict(self) -> Dict:
        return {
            "ability": round(self.ability, 3),
            "difficulty": round(self.difficulty, 3),
            "discrimination": round(self.discrimination, 3)
        }


def calculate_mastery_level(ability: float) -> float:
    """将IRT能力值转换为掌握度 (0-1)"""
    return 1 / (1 + math.exp(-ability))


def calculate_confidence(responses: int, info: float) -> float:
    """计算评估置信度"""
    if responses == 0:
        return 0.0
    base_confidence = min(1.0, responses / 10)
    info_bonus = min(0.2, info * 0.1)
    return round(base_confidence + info_bonus, 3)


def _clamp(value: float, lower: float, upper: float) -> float:
    return max(lower, min(upper, value))


def _logit(probability: float) -> float:
    safe = _clamp(probability, 0.02, 0.98)
    return math.log(safe / (1 - safe))


def _serialize_mastery_prediction(row: Any, snapshots: List[Any] | None = None) -> Dict[str, Any]:
    mastery_level = float(row.mastery_level or 0)
    current_mastery_percent = round(mastery_level * 100, 1)
    confidence = calculate_confidence(int(row.total_responses or 0), 1.0)
    snapshot_list = snapshots or []
    if len(snapshot_list) >= 2:
        latest = float(snapshot_list[0].mastery_level_after or mastery_level)
        previous = float(snapshot_list[1].mastery_level_after or latest)
        trend_delta = (latest - previous) * 100
    else:
        trend_delta = (
            (float(row.ability or 0) * 6.5)
            - ((float(row.difficulty or 0.5) - 0.5) * 12)
            + min(int(row.total_responses or 0), 12) * 0.45
        )
    predicted_mastery_7d = _clamp(current_mastery_percent + trend_delta, 0, 100)
    delta = round(predicted_mastery_7d - current_mastery_percent, 1)
    mastery_trend = "up" if delta > 2 else "down" if delta < -2 else "stable"

    return {
        "knowledge_point_id": row.knowledge_point_id,
        "knowledge_point": row.knowledge_point,
        "ability": round(float(row.ability or 0), 3),
        "difficulty": round(float(row.difficulty or 0.5), 3),
        "discrimination": round(float(row.discrimination or 1.0), 3),
        "mastery_level": round(mastery_level, 4),
        "current_mastery_percent": current_mastery_percent,
        "predicted_mastery_7d": round(predicted_mastery_7d, 1),
        "prediction_confidence": confidence,
        "mastery_trend": mastery_trend,
        "mastery_gap": round(1 - mastery_level, 4),
        "issue_count": 0,
        "latest_source": "IRT掌握记录",
        "evidence_source_count": int(row.total_responses or 0),
        "total_responses": int(row.total_responses or 0),
        "updated_at": row.updated_at.isoformat() if getattr(row, "updated_at", None) else "",
    }


async def _resolve_knowledge_point_id(session: Any, knowledge_point: str, knowledge_point_id: str | None = None) -> str:
    from sqlalchemy import text

    if knowledge_point_id:
        return str(knowledge_point_id)

    normalized_name = str(knowledge_point or "").strip()
    if not normalized_name:
        return ""

    try:
        result = await session.execute(
            text(
                """
                SELECT point_id
                FROM knowledge_points
                WHERE
                    LOWER(name) = LOWER(:name)
                    OR LOWER(point_id) = LOWER(:name)
                    OR name ILIKE :contains_name
                    OR :name ILIKE ('%' || name || '%')
                ORDER BY
                    CASE
                        WHEN LOWER(name) = LOWER(:name) THEN 0
                        WHEN LOWER(point_id) = LOWER(:name) THEN 1
                        WHEN name ILIKE :contains_name THEN 2
                        ELSE 3
                    END,
                    LENGTH(name) ASC,
                    updated_at DESC NULLS LAST
                LIMIT 1
                """
            ),
            {
                "name": normalized_name,
                "contains_name": f"%{normalized_name}%",
            },
        )
        row = result.first()
        if row and row[0]:
            return str(row[0])
    except Exception:
        pass

    return normalized_name


def build_mastery_signals_from_review(review_payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    score = float(review_payload.get("score", 0) or 0)
    total_score = float(review_payload.get("total_score", 100) or 100)
    overall_ratio = _clamp(score / total_score if total_score else 0.5, 0.05, 0.98)
    grading_confidence = _clamp(float(review_payload.get("grading_confidence", 0.62) or 0.62), 0.2, 0.98)

    evidence_chain = review_payload.get("evidence_chain") or []
    issue_counter: Dict[str, int] = {}
    for item in evidence_chain:
        knowledge_point = str(item.get("knowledge_point") or "").strip()
        if not knowledge_point:
            continue
        issue_counter[knowledge_point] = issue_counter.get(knowledge_point, 0) + 1

    tags = [
        str(item).strip()
        for item in (review_payload.get("knowledge_tags") or issue_counter.keys())
        if str(item).strip()
    ]

    signals: List[Dict[str, Any]] = []
    for knowledge_point in dict.fromkeys(tags):
        issue_count = issue_counter.get(knowledge_point, 0)
        target_ratio = _clamp(overall_ratio - min(issue_count * 0.12, 0.42) + 0.05, 0.08, 0.96)
        signals.append(
            {
                "knowledge_point": knowledge_point,
                "target_score_ratio": target_ratio,
                "confidence": _clamp(grading_confidence + min(issue_count, 3) * 0.08, 0.2, 0.98),
                "difficulty": 0.6 if issue_count >= 2 else 0.5,
                "meta_data": {
                    "issue_count": issue_count,
                    "latest_source": review_payload.get("summary"),
                },
            }
        )
    return signals


async def apply_mastery_signals(
    *,
    student_id: str,
    signals: List[Dict[str, Any]],
    source_type: str,
    source_id: str | None = None,
    course_id: str = "",
) -> List[Dict[str, Any]]:
    from sqlalchemy import select

    applied: List[Dict[str, Any]] = []
    unique_signals: Dict[str, Dict[str, Any]] = {}
    for signal in signals or []:
        key = str(signal.get("knowledge_point_id") or signal.get("knowledge_point") or "").strip()
        if not key:
            continue
        unique_signals[key] = signal

    if not unique_signals:
        return applied

    async with AsyncSessionLocal() as session:
        for signal in unique_signals.values():
            knowledge_point_id = await _resolve_knowledge_point_id(
                session,
                str(signal.get("knowledge_point") or ""),
                signal.get("knowledge_point_id"),
            )
            if not knowledge_point_id:
                continue

            # 按 (student_id, knowledge_point_id, course_id) 三元组查找
            # 不同课程的同名知识点独立跟踪，避免跨课程污染
            course_filter = [
                MasteryRecord.student_id == student_id,
                MasteryRecord.knowledge_point_id == knowledge_point_id,
            ]
            if course_id:
                course_filter.append(MasteryRecord.course_id == course_id)
            else:
                # 无 course_id 时兼容旧数据：优先找无课程的记录
                course_filter.append(MasteryRecord.course_id == "")

            result = await session.execute(
                select(MasteryRecord).where(*course_filter)
            )
            record = result.scalar_one_or_none()
            if not record:
                record = MasteryRecord(
                    student_id=student_id,
                    knowledge_point_id=knowledge_point_id,
                    course_id=course_id,
                    ability=0.0,
                    difficulty=float(signal.get("difficulty", 0.5) or 0.5),
                    mastery_level=0.5,
                )
                session.add(record)
                await session.flush()

            target_ratio = _clamp(float(signal.get("target_score_ratio", 0.5) or 0.5), 0.02, 0.98)
            target_ability = _logit(target_ratio)
            confidence = _clamp(float(signal.get("confidence", 0.5) or 0.5), 0.05, 0.98)
            alpha = _clamp(0.18 + confidence * 0.42, 0.12, 0.78)

            ability_before = float(record.ability or 0.0)
            mastery_before = float(record.mastery_level or calculate_mastery_level(ability_before))
            ability_after = ability_before * (1 - alpha) + target_ability * alpha
            mastery_after = calculate_mastery_level(ability_after)

            record.ability = ability_after
            record.difficulty = float(signal.get("difficulty", record.difficulty or 0.5) or 0.5)
            record.total_responses = int(record.total_responses or 0) + 1
            record.mastery_level = mastery_after
            record.updated_at = datetime.utcnow()

            snapshot = MasteryRecordSnapshot(
                student_id=student_id,
                knowledge_point_id=knowledge_point_id,
                source_type=source_type,
                source_id=source_id,
                target_score_ratio=target_ratio,
                confidence=confidence,
                ability_before=ability_before,
                ability_after=ability_after,
                mastery_level_before=mastery_before,
                mastery_level_after=mastery_after,
                meta_data=signal.get("meta_data") or {},
            )
            session.add(snapshot)

            applied.append(
                {
                    "knowledge_point_id": knowledge_point_id,
                    "mastery_before": round(mastery_before, 4),
                    "mastery_after": round(mastery_after, 4),
                    "confidence": confidence,
                }
            )

        await session.commit()

    return applied


async def list_mastery_predictions_for_student(
    student_id: str,
    *,
    min_mastery: float | None = None,
    max_mastery: float | None = None,
    course_id: str | None = None,
    limit: int = 50,
) -> List[Dict[str, Any]]:
    from sqlalchemy import text

    clauses = ["mr.student_id = :student_id"]
    params: Dict[str, Any] = {"student_id": student_id, "limit": limit}
    if min_mastery is not None:
        clauses.append("mr.mastery_level >= :min_mastery")
        params["min_mastery"] = min_mastery
    if max_mastery is not None:
        clauses.append("mr.mastery_level <= :max_mastery")
        params["max_mastery"] = max_mastery
    if course_id:
        clauses.append("mr.course_id = :course_id")
        params["course_id"] = course_id

    query = text(
        f"""
        SELECT
            mr.knowledge_point_id,
            COALESCE(kp.name, mr.knowledge_point_id) AS knowledge_point,
            mr.ability,
            mr.difficulty,
            mr.discrimination,
            mr.mastery_level,
            mr.total_responses,
            mr.updated_at
        FROM mastery_records mr
        LEFT JOIN knowledge_points kp ON kp.point_id = mr.knowledge_point_id
        WHERE {' AND '.join(clauses)}
        ORDER BY mr.mastery_level ASC, mr.updated_at DESC
        LIMIT :limit
        """
    )

    try:
        async with AsyncSessionLocal() as session:
            result = await session.execute(query, params)
            rows = result.fetchall()
            knowledge_point_ids = [str(row.knowledge_point_id) for row in rows]
            snapshot_map: Dict[str, List[Any]] = {}
            if knowledge_point_ids:
                snapshot_result = await session.execute(
                    select(MasteryRecordSnapshot)
                    .where(
                        MasteryRecordSnapshot.student_id == student_id,
                        MasteryRecordSnapshot.knowledge_point_id.in_(knowledge_point_ids),
                    )
                    .order_by(MasteryRecordSnapshot.created_at.desc())
                )
                for snapshot in snapshot_result.scalars().all():
                    bucket = snapshot_map.setdefault(str(snapshot.knowledge_point_id), [])
                    if len(bucket) < 3:
                        bucket.append(snapshot)
    except Exception:
        return []

    return [
        _serialize_mastery_prediction(
            row,
            snapshots=snapshot_map.get(str(row.knowledge_point_id), []),
        )
        for row in rows
    ]


async def list_mastery_history_for_student(
    student_id: str,
    *,
    knowledge_point_id: str | None = None,
    source_type: str | None = None,
    limit: int = 200,
) -> List[Dict[str, Any]]:
    from sqlalchemy import text

    clauses = ["mrs.student_id = :student_id"]
    params: Dict[str, Any] = {"student_id": student_id, "limit": limit}
    if knowledge_point_id:
        clauses.append("mrs.knowledge_point_id = :knowledge_point_id")
        params["knowledge_point_id"] = knowledge_point_id
    if source_type:
        clauses.append("mrs.source_type = :source_type")
        params["source_type"] = source_type

    query = text(
        f"""
        SELECT
            mrs.knowledge_point_id,
            COALESCE(kp.name, mrs.knowledge_point_id) AS knowledge_point,
            mrs.source_type,
            mrs.source_id,
            mrs.target_score_ratio,
            mrs.confidence,
            mrs.mastery_level_before,
            mrs.mastery_level_after,
            mrs.created_at
        FROM mastery_record_snapshots mrs
        LEFT JOIN knowledge_points kp ON kp.point_id = mrs.knowledge_point_id
        WHERE {' AND '.join(clauses)}
        ORDER BY mrs.created_at DESC
        LIMIT :limit
        """
    )

    try:
        async with AsyncSessionLocal() as session:
            result = await session.execute(query, params)
            rows = result.fetchall()
    except Exception:
        return []

    return [
        {
            "knowledge_point_id": str(row.knowledge_point_id),
            "knowledge_point": row.knowledge_point,
            "source_type": row.source_type,
            "source_id": row.source_id,
            "target_score_ratio": round(float(row.target_score_ratio or 0), 4),
            "confidence": round(float(row.confidence or 0), 4),
            "mastery_level_before": round(float(row.mastery_level_before or 0), 4),
            "mastery_level_after": round(float(row.mastery_level_after or 0), 4),
            "current_mastery_percent": round(float(row.mastery_level_after or 0) * 100, 1),
            "created_at": row.created_at.isoformat() if row.created_at else "",
        }
        for row in rows
    ]


# Pydantic Models
class MasteryEvaluateRequest(BaseModel):
    student_id: str
    knowledge_point_id: str
    correct: bool
    difficulty: float = 0.5
    response_time: Optional[float] = None


class BatchEvaluateRequest(BaseModel):
    student_id: str
    knowledge_point_ids: List[str]


@router.post("/mastery", response_model=ResponseModel)
async def evaluate_mastery(request: MasteryEvaluateRequest):
    """评估知识点掌握度 - 基于IRT算法，存储到PostgreSQL"""
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select
        
        # 查找现有记录
        result = await session.execute(
            select(MasteryRecord).where(
                MasteryRecord.student_id == request.student_id,
                MasteryRecord.knowledge_point_id == request.knowledge_point_id
            )
        )
        record = result.scalar_one_or_none()
        
        if not record:
            # 创建新记录
            record = MasteryRecord(
                student_id=request.student_id,
                knowledge_point_id=request.knowledge_point_id,
                ability=0.0,
                difficulty=request.difficulty
            )
            session.add(record)
        
        # 更新IRT参数
        irt = IRTParameters(ability=record.ability, difficulty=record.difficulty)
        old_ability = irt.ability
        irt.update_ability(request.correct, request.difficulty)
        
        # 更新记录
        record.ability = irt.ability
        record.difficulty = request.difficulty
        record.discrimination = irt.discrimination
        record.guessing = irt.guessing
        record.total_responses = (record.total_responses or 0) + 1
        record.mastery_level = calculate_mastery_level(irt.ability)
        
        await session.commit()
        await session.refresh(record)
        
        # 计算掌握度和置信度
        mastery_level = calculate_mastery_level(irt.ability)
        confidence = calculate_confidence(record.total_responses, 1.0)
        
        return ResponseModel(
            code=200,
            message="success",
            data={
                "student_id": request.student_id,
                "knowledge_point_id": request.knowledge_point_id,
                "mastery_level": round(mastery_level, 3),
                "confidence": confidence,
                "ability": round(irt.ability, 3),
                "irt_params": irt.to_dict(),
                "total_responses": record.total_responses,
                "last_updated": record.updated_at.isoformat() if record.updated_at else None
            }
        )


@router.post("/mastery/batch", response_model=ResponseModel)
async def batch_evaluate_mastery(request: BatchEvaluateRequest):
    """批量评估多个知识点的掌握度"""
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select
        
        evaluations = []
        
        for kp_id in request.knowledge_point_ids:
            result = await session.execute(
                select(MasteryRecord).where(
                    MasteryRecord.student_id == request.student_id,
                    MasteryRecord.knowledge_point_id == kp_id
                )
            )
            record = result.scalar_one_or_none()
            
            if record:
                mastery = record.mastery_level or 0.5
                confidence = calculate_confidence(record.total_responses or 0, 1.0)
            else:
                mastery = 0.5
                confidence = 0.0
            
            evaluations.append({
                "knowledge_point_id": kp_id,
                "mastery_level": round(mastery, 3),
                "confidence": confidence,
                "ability": round(record.ability if record else 0.0, 3)
            })
        
        avg_mastery = sum(e["mastery_level"] for e in evaluations) / len(evaluations) if evaluations else 0
        
        return ResponseModel(
            code=200,
            message="success",
            data={
                "student_id": request.student_id,
                "evaluations": evaluations,
                "total_points": len(evaluations),
                "average_mastery": round(avg_mastery, 3)
            }
        )


@router.get("/mastery/history/{student_id}", response_model=ResponseModel)
async def get_mastery_history(
    student_id: str,
    knowledge_point_id: str = Query(None),
    source_type: str = Query(None),
    limit: int = Query(200, ge=1, le=1000),
):
    items = await list_mastery_history_for_student(
        student_id,
        knowledge_point_id=knowledge_point_id,
        source_type=source_type,
        limit=limit,
    )
    return ResponseModel(
        code=200,
        message="success",
        data={
            "student_id": student_id,
            "knowledge_point_id": knowledge_point_id,
            "source_type": source_type,
            "items": items,
            "total": len(items),
        },
    )


@router.get("/weakness/{student_id}", response_model=ResponseModel)
async def get_weaknesses(student_id: str, course_id: str = Query(None), top_k: int = Query(10)):
    """获取学生薄弱知识点"""
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select
        q = select(MasteryRecord).where(
            MasteryRecord.student_id == student_id
        )
        if course_id:
            q = q.where(MasteryRecord.course_id == course_id)
        q = q.order_by(MasteryRecord.mastery_level.asc())
        result = await session.execute(q)
        records = result.scalars().all()
        
        weaknesses = []
        for r in records[:top_k]:
            if r.mastery_level and r.mastery_level < 0.6:
                weaknesses.append({
                    "knowledge_point_id": r.knowledge_point_id,
                    "mastery_level": round(r.mastery_level, 3),
                    "ability": round(r.ability, 3),
                    "priority": int((0.6 - r.mastery_level) * 100)
                })
        
        return ResponseModel(
            code=200,
            message="success",
            data={"weaknesses": weaknesses}
        )


@router.get("/strength/{student_id}", response_model=ResponseModel)
async def get_strengths(student_id: str, course_id: str = Query(None), top_k: int = Query(10)):
    """获取学生强项知识点"""
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select
        q = select(MasteryRecord).where(
            MasteryRecord.student_id == student_id,
            MasteryRecord.mastery_level >= 0.7
        )
        if course_id:
            q = q.where(MasteryRecord.course_id == course_id)
        q = q.order_by(MasteryRecord.mastery_level.desc())
        result = await session.execute(q)
        records = result.scalars().all()
        
        strengths = []
        for r in records[:top_k]:
            strengths.append({
                "knowledge_point_id": r.knowledge_point_id,
                "mastery_level": round(r.mastery_level, 3),
                "ability": round(r.ability, 3)
            })
        
        return ResponseModel(
            code=200,
            message="success",
            data={"strengths": strengths}
        )


@router.get("/summary/{student_id}", response_model=ResponseModel)
async def get_evaluation_summary(student_id: str, course_id: str = Query(None)):
    """获取学生评估摘要，含真实时序趋势计算"""
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select, func

        # ── 1. 当前整体掌握度 ──────────────────────────────────────────
        mastery_row = await session.execute(
            select(func.avg(MasteryRecord.mastery_level), func.count(MasteryRecord.id))
            .where(MasteryRecord.student_id == student_id)
        )
        row = mastery_row.one()
        avg_mastery = row[0] or 0.0
        total_points = row[1] or 0

        mastery_percent = round(avg_mastery * 100)

        # ── 2. 真实趋势：对比最近两次评估记录的分数差 ──────────────────
        history_rows = await session.execute(
            select(EvaluationHistory.score, EvaluationHistory.created_at)
            .where(EvaluationHistory.student_id == student_id)
            .order_by(EvaluationHistory.created_at.desc())
            .limit(10)
        )
        history_records = history_rows.all()  # [(score, created_at), ...]

        # 计算进步值：最新两次记录之差
        change_value = 0
        trend = "stable"
        if len(history_records) >= 2:
            latest_score = history_records[0][0] or 0
            prev_score   = history_records[1][0] or 0
            change_value = latest_score - prev_score
            trend = "up" if change_value > 0 else ("down" if change_value < 0 else "stable")
        elif len(history_records) == 1:
            # 只有一次记录，无历史对比基准，进步值为 0
            change_value = 0
            trend = "stable"

        # 格式化 change 字符串（保留符号，无小数）
        change_str = f"+{int(change_value)}" if change_value > 0 else str(int(change_value))

        # ── 3. 进步百分比（相对上次的百分点差 / 100，缩放到 0-100 范围）
        # 直接用最近评估分数作为 progress；若无记录则等于 mastery
        progress_percent = (history_records[0][0] or mastery_percent) if history_records else mastery_percent

        # ── 4. 综合评级 ────────────────────────────────────────────────
        if avg_mastery >= 0.9:
            grade = "A+"
        elif avg_mastery >= 0.8:
            grade = "A"
        elif avg_mastery >= 0.75:
            grade = "A-"
        elif avg_mastery >= 0.7:
            grade = "B+"
        elif avg_mastery >= 0.6:
            grade = "B"
        elif avg_mastery >= 0.5:
            grade = "C"
        else:
            grade = "D"

        return ResponseModel(
            code=200,
            message="success",
            data={
                "student_id": student_id,
                "mastery": mastery_percent,
                "progress": int(progress_percent),
                "grade": grade,
                "trend": trend,
                "change": change_str,
                "total_knowledge_points": total_points,
                "has_real_data": total_points > 0 or len(history_records) > 0,
            }
        )


@router.get("/history/{student_id}", response_model=ResponseModel)
async def get_evaluation_history(
    student_id: str,
    course_id: str = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100)
):
    """获取评估历史"""
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select, func
        
        # Count total
        count_result = await session.execute(
            select(func.count(EvaluationHistory.id)).where(EvaluationHistory.student_id == student_id)
        )
        total = count_result.scalar() or 0
        
        # Get paginated results
        result = await session.execute(
            select(EvaluationHistory).where(
                EvaluationHistory.student_id == student_id
            ).order_by(EvaluationHistory.created_at.desc())
            .offset((page - 1) * page_size).limit(page_size)
        )
        records = result.scalars().all()
        
        items = [{
            "id": str(r.id),
            "date": r.created_at.strftime("%Y-%m-%d") if r.created_at else "",
            "type": r.evaluation_type or "综合测试",
            "score": f"{r.score}分" if r.score else "0分",
            "scoreClass": r.score_class or "medium",
            "knowledge_points": r.knowledge_points or []
        } for r in records]
        
        return ResponseModel(
            code=200,
            message="success",
            data={
                "items": items,
                "total": total,
                "page": page,
                "page_size": page_size
            }
        )


@router.post("/assess", response_model=ResponseModel)
async def assess_student(request: Dict):
    """创建新的评估记录"""
    student_id = request.get("student_id", "default")
    assessment_type = request.get("type", "综合测试")
    score = request.get("score", 0)
    knowledge_points = request.get("knowledge_points", [])
    
    # 计算分数等级
    if score >= 90:
        score_class = "excellent"
    elif score >= 80:
        score_class = "good"
    elif score >= 60:
        score_class = "medium"
    else:
        score_class = "poor"
    
    async with AsyncSessionLocal() as session:
        record = EvaluationHistory(
            student_id=student_id,
            evaluation_type=assessment_type,
            score=score,
            score_class=score_class,
            knowledge_points=knowledge_points
        )
        session.add(record)
        await session.commit()
        await session.refresh(record)

    if knowledge_points:
        await apply_mastery_signals(
            student_id=student_id,
            signals=[
                {
                    "knowledge_point": str(knowledge_point),
                    "target_score_ratio": _clamp(float(score or 0) / 100, 0.05, 0.98),
                    "confidence": 0.58,
                    "difficulty": 0.45 if score >= 80 else 0.55 if score >= 60 else 0.68,
                    "meta_data": {
                        "evaluation_type": assessment_type,
                        "score": score,
                    },
                }
                for knowledge_point in knowledge_points
                if str(knowledge_point or "").strip()
            ],
            source_type="evaluation_assess",
            source_id=str(record.id),
        )

    return ResponseModel(
        code=200,
        message="success",
        data={
            "id": str(record.id),
            "date": record.created_at.strftime("%Y-%m-%d") if record.created_at else "",
            "type": assessment_type,
            "score": f"{score}分",
            "scoreClass": score_class
        }
    )


@router.get("/statistics/{student_id}", response_model=ResponseModel)
async def get_statistics(student_id: str, course_id: str = Query(None)):
    """获取整体掌握度统计"""
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select, func
        result = await session.execute(
            select(MasteryRecord).where(MasteryRecord.student_id == student_id)
        )
        records = result.scalars().all()
        
        if not records:
            return ResponseModel(
                code=200,
                message="success",
                data={
                    "total_points": 0,
                    "mastered_points": 0,
                    "average_mastery": 0,
                    "by_level": {"beginner": 0, "intermediate": 0, "advanced": 0}
                }
            )
        
        masteries = [r.mastery_level for r in records if r.mastery_level]
        avg_mastery = sum(masteries) / len(masteries) if masteries else 0
        
        beginner = sum(1 for m in masteries if m < 0.4)
        intermediate = sum(1 for m in masteries if 0.4 <= m < 0.7)
        advanced = sum(1 for m in masteries if m >= 0.7)
        
        return ResponseModel(
            code=200,
            message="success",
            data={
                "total_points": len(records),
                "mastered_points": advanced,
                "average_mastery": round(avg_mastery, 3),
                "by_level": {"beginner": beginner, "intermediate": intermediate, "advanced": advanced}
            }
        )
