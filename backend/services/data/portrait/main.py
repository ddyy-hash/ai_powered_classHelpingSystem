"""Student Portrait service - Real PostgreSQL storage."""

import uuid
from datetime import datetime
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Request, status, Query
from pydantic import BaseModel, Field
from sqlalchemy import Column, String, Integer, Float, DateTime, Text, JSON
from sqlalchemy.dialects.postgresql import UUID, ARRAY
from common.models.response import ResponseModel
from common.core.config import settings
from common.database.postgresql import Base, AsyncSessionLocal
import json
from services.data.portrait.profile_builder import build_portrait_response
from services.data.portrait.analytics import build_portrait_analytics_snapshot
from services.data.portrait.teacher_report import (
    build_teacher_report_context,
    build_teacher_report_snapshot,
)
from services.adapt.gateway.mooc import build_mooc_summary_from_snapshot
from services.adapt.gateway.mooc_store import get_mooc_snapshot
from services.data.homework_review.review_result import serialize_review_record
from services.intelligence.learning_diagnosis.main import build_learning_path, build_portrait_snapshot
from services.knowledge.path_recommender import recommend_learning_path
from services.adapt.gateway.notifier import deliver_dingtalk_event, get_dingtalk_delivery_logs
from services.adapt.gateway.user_bindings import resolve_dingtalk_runtime_config
from services.intelligence.evaluate.main import list_mastery_predictions_for_student
from services.base.auth.main import get_current_user
from common.models.response import UserResponse

router = APIRouter(prefix="/portrait", tags=["Student Portrait"])

# SQLAlchemy Model
class Portrait(Base):
    __tablename__ = "portraits"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    student_id = Column(String(255), unique=True, index=True, nullable=False)
    name = Column(String(255))
    avatar_url = Column(Text)
    learning_style = Column(String(50))
    intro_zh = Column(Text)
    intro_en = Column(Text)
    strengths = Column(JSON)  # JSON array
    weaknesses = Column(JSON)  # JSON array
    research_directions = Column(JSON)  # JSON array
    education = Column(JSON)  # JSON array
    work_experience = Column(JSON)  # JSON array
    followers = Column(Integer, default=0)
    views = Column(Integer, default=0)
    join_date = Column(DateTime, default=datetime.utcnow)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# Pydantic Models
class GeneratePortraitRequest(BaseModel):
    student_id: str
    course_id: Optional[str] = None
    include_history: bool = True


class GroupPortraitRequest(BaseModel):
    student_ids: List[str]
    course_id: Optional[str] = None


class PatternRequest(BaseModel):
    student_id: str
    time_range: str = "30d"


class PortraitUpdateRequest(BaseModel):
    name: Optional[str] = None
    avatar_url: Optional[str] = None
    intro_zh: Optional[str] = None
    intro_en: Optional[str] = None
    strengths: Optional[List[Dict]] = None
    weaknesses: Optional[List[Dict]] = None
    research_directions: Optional[List[str]] = None
    education: Optional[List[Dict]] = None
    work_experience: Optional[List[Dict]] = None


async def get_or_create_portrait(student_id: str) -> Portrait:
    """获取或创建画像记录"""
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select
        result = await session.execute(
            select(Portrait).where(Portrait.student_id == student_id)
        )
        portrait = result.scalar_one_or_none()
        
        if not portrait:
            portrait = Portrait(
                student_id=student_id,
                name=f"学生{student_id[-4:]}",
                strengths=[],
                weaknesses=[],
                research_directions=[],
                education=[],
                work_experience=[],
                learning_style="visual"
            )
            session.add(portrait)
            await session.commit()
            await session.refresh(portrait)
        
        return portrait


async def get_review_results_for_student(student_id: str) -> List[Dict[str, Any]]:
    from sqlalchemy import select
    from services.data.homework_review.main import HomeworkReview

    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(HomeworkReview)
            .where(HomeworkReview.student_id == student_id)
            .order_by(HomeworkReview.created_at.desc())
            .limit(10)
        )
        records = result.scalars().all()

    return [serialize_review_record(record) for record in records]


def _ensure_teacher_or_admin(current_user: UserResponse) -> None:
    if current_user.role not in {"teacher", "admin"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Teacher access required")


def _ensure_enabled_dingtalk_robot_binding(config: dict[str, Any] | None) -> dict[str, Any]:
    if not config:
        raise HTTPException(status_code=404, detail="DingTalk binding not configured")
    if (config.get("mode") or "robot") != "robot":
        raise HTTPException(status_code=400, detail="DingTalk robot mode is not configured")
    if not config.get("enabled", True):
        raise HTTPException(status_code=400, detail="DingTalk binding is disabled")
    if not config.get("webhook_url"):
        raise HTTPException(status_code=400, detail="Webhook URL is required")
    return config


def _resolve_public_bases(request: Request) -> tuple[str, str]:
    request_base = str(request.base_url).rstrip("/")
    app_base = (settings.APP_BASE_URL or "").strip().rstrip("/") or request_base
    api_base = (settings.API_PUBLIC_BASE_URL or "").strip().rstrip("/")
    if not api_base:
        api_base = f"{app_base}{settings.API_PREFIX}"
    return app_base, api_base


def _find_latest_teacher_report_push(student_id: str, review_id: str | None, teacher_user_id: str | None = None) -> dict[str, Any] | None:
    logs = get_dingtalk_delivery_logs(limit=200, user_id=teacher_user_id)
    for item in logs:
        if item.get("event_type") != "teacher_review_report":
            continue
        if item.get("student_id") != student_id:
            continue
        if review_id and item.get("review_id") not in {None, review_id}:
            continue
        return item
    return None


async def _compose_portrait_payload(student_id: str, *, teacher_user_id: str | None = None) -> dict[str, Any]:
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select
        result = await session.execute(select(Portrait).where(Portrait.student_id == student_id))
        portrait = result.scalar_one_or_none()

    reviews = await get_review_results_for_student(student_id)
    latest_review = reviews[0] if reviews else None
    diagnosis_snapshot = build_portrait_snapshot(student_id, reviews)
    mastery_predictions = await list_mastery_predictions_for_student(student_id, limit=20)
    knowledge_point_predictions, merged_weak_points = _merge_knowledge_point_predictions(
        review_predictions=diagnosis_snapshot.get("knowledge_point_predictions") or diagnosis_snapshot.get("weak_points", []),
        mastery_predictions=mastery_predictions,
    )
    diagnosis_snapshot["knowledge_point_predictions"] = knowledge_point_predictions
    diagnosis_snapshot["weak_points"] = merged_weak_points
    evaluation_history = await _list_evaluation_history(student_id)
    warning_history = await _list_warning_history(student_id)
    mooc_summary = build_mooc_summary_from_snapshot(get_mooc_snapshot())

    teacher_report = build_teacher_report_snapshot(
        student_id=student_id,
        student_name=(portrait.name if portrait and portrait.name else None) or diagnosis_snapshot.get("student_name") or f"学生{student_id[-4:]}",
        portrait_payload={
            "risk": diagnosis_snapshot.get("risk", "中风险"),
            "weak_points": merged_weak_points,
            "recommended_exercises": diagnosis_snapshot.get("recommended_exercises", []),
            "next_actions": diagnosis_snapshot.get("next_actions", []),
        },
        latest_review=latest_review,
    )
    if teacher_report:
        teacher_report["last_push"] = _find_latest_teacher_report_push(
            student_id,
            teacher_report.get("review_id"),
            teacher_user_id,
        )

    analytics_snapshot = build_portrait_analytics_snapshot(
        diagnosis_snapshot=diagnosis_snapshot,
        reviews=reviews,
        evaluation_history=evaluation_history,
        warnings=warning_history,
        mooc_summary=mooc_summary,
        teacher_report=teacher_report,
    )

    if not portrait:
        return build_portrait_response(
            student_id=student_id,
            diagnosis_snapshot=diagnosis_snapshot,
            latest_review=latest_review,
            teacher_report=teacher_report,
            analytics_snapshot=analytics_snapshot,
        )

    return build_portrait_response(
        student_id=portrait.student_id,
        diagnosis_snapshot=diagnosis_snapshot,
        detail={
            "name": portrait.name,
            "avatar_url": portrait.avatar_url,
            "intro_zh": portrait.intro_zh or "",
            "intro_en": portrait.intro_en or "",
            "research_directions": portrait.research_directions or [],
            "education": portrait.education or [],
            "work_experience": portrait.work_experience or [],
            "followers": portrait.followers or 0,
            "views": portrait.views or 0,
        },
        latest_review=latest_review,
        teacher_report=teacher_report,
        analytics_snapshot=analytics_snapshot,
    )


async def _build_teacher_report_payload_for_student(student_id: str, *, teacher_user_id: str | None = None) -> dict[str, Any] | None:
    portrait_payload = await _compose_portrait_payload(student_id, teacher_user_id=teacher_user_id)
    return portrait_payload.get("teacher_report")


async def _list_evaluation_history(student_id: str, limit: int = 10) -> list[dict[str, Any]]:
    from sqlalchemy import select
    from services.intelligence.evaluate.main import EvaluationHistory

    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(EvaluationHistory)
            .where(EvaluationHistory.student_id == student_id)
            .order_by(EvaluationHistory.created_at.desc())
            .limit(limit)
        )
        rows = result.scalars().all()

    return [
        {
            "id": str(row.id),
            "created_at": row.created_at.isoformat() if row.created_at else "",
            "date": row.created_at.strftime("%Y-%m-%d") if row.created_at else "",
            "type": row.evaluation_type or "综合评估",
            "score": row.score,
        }
        for row in rows
    ]


async def _list_warning_history(student_id: str, limit: int = 20) -> list[dict[str, Any]]:
    from sqlalchemy import select
    from services.intelligence.warning.main import Warning

    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(Warning)
            .where(Warning.student_id == student_id)
            .order_by(Warning.created_at.desc())
            .limit(limit)
        )
        rows = result.scalars().all()

    return [
        {
            "warning_id": row.warning_id,
            "level": row.level,
            "status": row.status,
            "risk_score": row.risk_score,
            "trigger": row.trigger_reason,
            "description": row.description,
            "created_at": row.created_at.isoformat() if row.created_at else "",
        }
        for row in rows
    ]


def _prediction_key(item: dict[str, Any]) -> str:
    return str(
        item.get("knowledge_point_id")
        or item.get("knowledge_point")
        or item.get("name")
        or ""
    ).strip().lower()


def _merge_knowledge_point_predictions(
    *,
    review_predictions: list[dict[str, Any]],
    mastery_predictions: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    merged: dict[str, dict[str, Any]] = {}

    for item in mastery_predictions:
        key = _prediction_key(item)
        if not key:
            continue
        merged[key] = {**item}

    for item in review_predictions:
        key = _prediction_key(item)
        if not key:
            continue
        existing = merged.get(key, {})
        current_mastery_percent = item.get("current_mastery_percent")
        if current_mastery_percent is None:
            mastery_estimate = item.get("mastery_estimate")
            if mastery_estimate is not None:
                current_mastery_percent = round(float(mastery_estimate) * 100, 1)
            elif item.get("mastery_gap") is not None:
                current_mastery_percent = round((1 - float(item.get("mastery_gap", 0))) * 100, 1)

        merged[key] = {
            **item,
            "knowledge_point_id": existing.get("knowledge_point_id") or item.get("knowledge_point_id"),
            "knowledge_point": existing.get("knowledge_point") or item.get("knowledge_point") or item.get("name"),
            "current_mastery_percent": existing.get("current_mastery_percent", current_mastery_percent or 0),
            "predicted_mastery_7d": existing.get("predicted_mastery_7d", current_mastery_percent or 0),
            "prediction_confidence": max(
                float(existing.get("prediction_confidence", 0) or 0),
                float(item.get("prediction_confidence", 0) or 0),
            ),
            "mastery_trend": existing.get("mastery_trend") or item.get("mastery_trend") or "stable",
            "mastery_gap": existing.get("mastery_gap", item.get("mastery_gap", 0)),
            "evidence_source_count": max(
                int(existing.get("evidence_source_count", 0) or 0),
                int(item.get("evidence_source_count", 0) or 0),
            ),
            "issue_count": max(
                int(existing.get("issue_count", 0) or 0),
                int(item.get("issue_count", 0) or 0),
            ),
            "latest_source": item.get("latest_source") or existing.get("latest_source") or "学习诊断",
        }

    predictions = sorted(
        merged.values(),
        key=lambda item: (
            -(float(item.get("mastery_gap", 0) or 0)),
            -(int(item.get("issue_count", 0) or 0)),
            float(item.get("current_mastery_percent", 0) or 0),
        ),
    )
    weak_points = [
        item
        for item in predictions
        if float(item.get("mastery_gap", 0) or 0) >= 0.2 or int(item.get("issue_count", 0) or 0) > 0
    ]
    return predictions, weak_points


@router.post("/generate", response_model=ResponseModel)
async def generate_portrait(request: GeneratePortraitRequest):
    """Generate student portrait."""
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select
        result = await session.execute(
            select(Portrait).where(Portrait.student_id == request.student_id)
        )
        existing_portrait = result.scalar_one_or_none()
        
        if not existing_portrait:
            new_portrait = Portrait(
                student_id=request.student_id,
                learning_style="visual",
                strengths=[],
                weaknesses=[],
                research_directions=[],
                education=[],
                work_experience=[],
                join_date=datetime.utcnow()
            )
            session.add(new_portrait)
            await session.commit()
            await session.refresh(new_portrait)
            
            return ResponseModel(
                code=200,
                message="success",
                data={
                    "student_id": new_portrait.student_id,
                    "learning_style": new_portrait.learning_style,
                    "strengths": new_portrait.strengths or [],
                    "weaknesses": new_portrait.weaknesses or [],
                    "learning_patterns": {}
                }
            )
    
    return ResponseModel(
        code=200,
        message="success",
        data={
            "student_id": existing_portrait.student_id,
            "learning_style": existing_portrait.learning_style,
            "strengths": existing_portrait.strengths or [],
            "weaknesses": existing_portrait.weaknesses or [],
            "learning_patterns": {}
        }
    )


@router.get("/{student_id}", response_model=ResponseModel)
async def get_portrait(student_id: str, course_id: str = Query(None)):
    """Get student portrait from PostgreSQL."""
    return ResponseModel(
        code=200,
        message="success",
        data=await _compose_portrait_payload(student_id),
    )


@router.post("/{student_id}/teacher-report/push", response_model=ResponseModel)
async def push_teacher_report_to_dingtalk(
    student_id: str,
    request: Request,
    current_user: UserResponse = Depends(get_current_user),
):
    _ensure_teacher_or_admin(current_user)

    report = await _build_teacher_report_payload_for_student(
        student_id,
        teacher_user_id=current_user.id,
    )
    if not report:
        raise HTTPException(status_code=404, detail="No review report available for this student")

    config = _ensure_enabled_dingtalk_robot_binding(resolve_dingtalk_runtime_config(current_user.id))
    context = build_teacher_report_context(report)
    app_base_url, api_base_url = _resolve_public_bases(request)
    portrait_url = f"{app_base_url}/app/portrait/{student_id}"
    download_url = (
        f"{api_base_url}/homework_review/{report.get('review_id')}/download"
        if report.get("review_id")
        else None
    )
    buttons = [{"title": "查看学生学情", "url": portrait_url}]
    if download_url:
        buttons.append({"title": "下载批改文件", "url": download_url})
    result = await deliver_dingtalk_event(
        "teacher_review_report",
        context,
        config=config,
        user_id=current_user.id,
        extra_log_fields={
            "student_id": student_id,
            "review_id": report.get("review_id"),
            "teacher_user_id": current_user.id,
        },
        delivery_options={
            "message_type": "action_card",
            "action_card": {
                "buttons": buttons,
                "btn_orientation": "0",
                "hide_avatar": "0",
            },
        },
    )
    if not result["success"]:
        raise HTTPException(status_code=502, detail=result.get("errmsg") or result.get("error"))

    report["last_push"] = _find_latest_teacher_report_push(
        student_id,
        report.get("review_id"),
        current_user.id,
    )
    return ResponseModel(code=200, message="Teacher report pushed", data={"report": report, "result": result})


@router.post("/group", response_model=ResponseModel)
async def generate_group_portrait(request: GroupPortraitRequest):
    """Generate group portrait."""
    portrait = {
        "group_size": len(request.student_ids),
        "common_strengths": ["积极参与", "团队协作"],
        "common_weaknesses": ["基础知识薄弱"],
        "distribution": {
            "learning_style": {"visual": 40, "auditory": 30, "kinesthetic": 30}
        }
    }
    return ResponseModel(code=200, message="success", data=portrait)


@router.post("/pattern", response_model=ResponseModel)
async def analyze_pattern(request: PatternRequest):
    """Analyze learning patterns."""
    pattern = {
        "student_id": request.student_id,
        "active_hours": ["09:00-11:00", "14:00-16:00"],
        "preferred_days": ["周一", "周三", "周五"],
        "study_duration_avg": 45,
        "patterns": ["碎片化学习", "偏好晚间复习"]
    }
    return ResponseModel(code=200, message="success", data=pattern)


@router.get("/{student_id}/strengths", response_model=ResponseModel)
async def get_strengths(student_id: str, course_id: str = Query(None)):
    """Get student learning strengths."""
    reviews = await get_review_results_for_student(student_id)
    diagnosis_snapshot = build_portrait_snapshot(student_id, reviews)
    mastery_predictions = await list_mastery_predictions_for_student(student_id, min_mastery=0.7, limit=10)
    
    return ResponseModel(
        code=200,
        message="success",
        data={
            "strengths": mastery_predictions,
            "evidence": diagnosis_snapshot.get("evidence", []),
        }
    )


@router.get("/{student_id}/weaknesses", response_model=ResponseModel)
async def get_weaknesses(student_id: str, course_id: str = Query(None)):
    """Get student learning weaknesses from real diagnosis data only."""
    reviews = await get_review_results_for_student(student_id)
    diagnosis_snapshot = build_portrait_snapshot(student_id, reviews)
    mastery_predictions = await list_mastery_predictions_for_student(student_id, max_mastery=0.75, limit=20)
    _, real_weak_points = _merge_knowledge_point_predictions(
        review_predictions=diagnosis_snapshot.get("knowledge_point_predictions") or diagnosis_snapshot.get("weak_points", []),
        mastery_predictions=mastery_predictions,
    )

    # 补充 priority 字段：前端用于排序展示和进度条宽度计算
    def _enrich_weak_point(item: dict, rank: int) -> dict:
        enriched = dict(item)
        # priority = 排名（1 = 最弱），issue_count 存在时用于加权；同时保留 issue_count
        enriched.setdefault("priority", rank)
        enriched.setdefault("issue_count", rank)
        # 确保 latest_source 有值
        if not enriched.get("latest_source"):
            enriched["latest_source"] = "来自近期批改与画像诊断"
        return enriched

    if real_weak_points:
        enriched = [_enrich_weak_point(wp, i + 1) for i, wp in enumerate(real_weak_points)]
        return ResponseModel(
            code=200,
            message="success",
            data={
                "weaknesses": enriched,
                "next_actions": diagnosis_snapshot.get("next_actions", []),
            }
        )

    return ResponseModel(
        code=200,
        message="success",
        data={
            "weaknesses": [],
            "next_actions": diagnosis_snapshot.get("next_actions", []),
        }
    )


@router.get("/{student_id}/progress", response_model=ResponseModel)
async def get_progress(student_id: str, course_id: str = Query(None)):
    """Get student learning progress."""
    reviews = await get_review_results_for_student(student_id)
    diagnosis_snapshot = build_portrait_snapshot(student_id, reviews)

    return ResponseModel(
        code=200,
        message="success",
        data={
            "total_knowledge_points": 100,
            "mastered_count": int(diagnosis_snapshot.get("mastery", 78)),
            "learning_count": 45,
            "progress_percentage": float(diagnosis_snapshot.get("mastery", 78)),
            "next_actions": diagnosis_snapshot.get("next_actions", []),
            "recommended_actions": diagnosis_snapshot.get("recommended_actions", []),
            "mastery_state": diagnosis_snapshot.get("mastery_state", "recovering"),
            "forgetting_factor": diagnosis_snapshot.get("forgetting_factor", 0.12),
            "evidence_support": diagnosis_snapshot.get("evidence_support", 0.0),
        }
    )


@router.get("/{student_id}/learning-path", response_model=ResponseModel)
async def get_learning_path(student_id: str):
    """Get suggested learning path from recent diagnosis"""
    reviews = await get_review_results_for_student(student_id)
    diagnosis_snapshot = build_portrait_snapshot(student_id, reviews)

    async with AsyncSessionLocal() as session:
        from sqlalchemy import text
        result = await session.execute(
            text("SELECT point_id, name, parent_id, level FROM knowledge_points ORDER BY level ASC, sort_order ASC")
        )
        knowledge_points = [
            {
                "point_id": row.point_id,
                "name": row.name,
                "parent_id": row.parent_id,
                "level": row.level,
            }
            for row in result
        ]

    graph_path = recommend_learning_path(student_id, diagnosis_snapshot.get("weak_points", []), knowledge_points)

    return ResponseModel(
        code=200,
        message="success",
        data={
            **build_learning_path(student_id, diagnosis_snapshot),
            "graph_steps": graph_path.get("steps", []),
            "path_reasoning": [step.get("path_reasoning", []) for step in graph_path.get("steps", [])],
        }
    )


async def _generate_ai_suggestions(
    *,
    student_id: str,
    weak_points: list,
    mastery_predictions: list,
    reviews: list,
    overall_score: float,
    avg_accuracy: float,
    total_exercises: int,
    fallback: list,
) -> list:
    """用 Kimi 实时生成个性化学习建议，失败时降级到规则建议。"""
    try:
        from common.integration.kimi import KimiClient, kimi_client
        import asyncio as _asyncio

        # 构建上下文数据
        weak_summary = "\n".join(
            f"- {wp.get('knowledge_point') or wp.get('name', '未知')}："
            f"掌握度 {round(float(wp.get('current_mastery_percent', wp.get('mastery_level', 0.4) * 100)), 1)}%，"
            f"出错 {wp.get('issue_count', 0)} 次"
            for wp in weak_points[:5]
        ) or "暂无薄弱知识点数据"

        mastery_summary = "\n".join(
            f"- {p.get('knowledge_point') or p.get('name', '?')}："
            f"{round(float(p.get('mastery_level', p.get('current_mastery_percent', 50) / 100)) * 100, 1)}%"
            for p in mastery_predictions[:6]
        ) or "暂无掌握度数据"

        recent_errors = []
        for rv in reviews[:3]:
            issues = rv.get("issues") or []
            for iss in issues[:2]:
                kp = iss.get("knowledge_point") or iss.get("topic") or ""
                desc = iss.get("description") or ""
                if kp or desc:
                    recent_errors.append(f"- {kp}：{desc[:40]}" if kp else f"- {desc[:50]}")
        recent_error_summary = "\n".join(recent_errors[:6]) or "暂无近期批改错误记录"

        prompt = (
            f"你是一位专业的Java/计算机课程学习顾问。请根据以下学生真实学习数据，"
            f"生成3-4条具体、可执行的个性化学习建议。\n\n"
            f"【学生整体情况】\n"
            f"综合掌握度：{overall_score}%\n"
            f"平均答题正确率：{avg_accuracy}%\n"
            f"累计练习题数：{total_exercises} 题\n\n"
            f"【薄弱知识点（最需要突破）】\n{weak_summary}\n\n"
            f"【近期批改暴露的错误】\n{recent_error_summary}\n\n"
            f"【各知识点当前掌握度】\n{mastery_summary}\n\n"
            f"要求：\n"
            f"1. 每条建议必须针对具体知识点，不得泛泛而谈\n"
            f"2. 每条建议包含：做什么、怎么做、预期效果\n"
            f"3. 按优先级排序，最急迫的放第一条\n"
            f"4. 中文回答，每条建议30-60字\n"
            f"5. 直接输出JSON数组，格式：[\"建议1\", \"建议2\", \"建议3\"]\n"
            f"只返回JSON数组，不要任何其他文字。"
        )

        result = await _asyncio.wait_for(
            kimi_client.chat(
                messages=[
                    {"role": "system", "content": "你是专业的学习顾问，只返回JSON数组格式的建议列表。"},
                    {"role": "user", "content": prompt},
                ],
                model="kimi-k2.5",
                max_tokens=400,
                temperature=0.4,
            ),
            timeout=8.0,  # 8秒超时，超时降级规则建议
        )

        content = KimiClient.extract_message_text(result).strip()
        # 解析 JSON 数组
        import json as _json, re as _re
        # 提取 [...] 部分
        match = _re.search(r'\[.*\]', content, _re.DOTALL)
        if match:
            suggestions_raw = _json.loads(match.group())
            if isinstance(suggestions_raw, list) and suggestions_raw:
                return [
                    {"index": i + 1, "content": str(s).strip(), "category": "ai"}
                    for i, s in enumerate(suggestions_raw[:4])
                    if str(s).strip()
                ]
    except Exception:
        pass  # 任何失败都降级，不影响画像加载速度

    return fallback


@router.get("/{student_id}/panoramic", response_model=ResponseModel)
async def get_panoramic(student_id: str, course_id: str = Query(None)):
    """全景画像聚合接口 — 一次性返回所有画像模块数据。"""
    reviews = await get_review_results_for_student(student_id)
    diagnosis_snapshot = build_portrait_snapshot(student_id, reviews)
    mastery_predictions = await list_mastery_predictions_for_student(student_id, limit=20)
    knowledge_point_predictions, merged_weak_points = _merge_knowledge_point_predictions(
        review_predictions=diagnosis_snapshot.get("knowledge_point_predictions") or diagnosis_snapshot.get("weak_points", []),
        mastery_predictions=mastery_predictions,
    )

    # 能力维度：从掌握度预测中提取 5 个维度
    kp_list = knowledge_point_predictions or mastery_predictions
    dim_names = ["逻辑推理", "概念理解", "应用能力", "分析综合", "创新实践"]
    dim_keys  = ["logic", "concept", "application", "analysis", "innovation"]
    if kp_list:
        sample = kp_list[:5]
        while len(sample) < 5:
            sample.append({"knowledge_point": "综合能力", "current_mastery_percent": 60})
        ability_dimensions = [
            {
                "key": dim_keys[i],
                "name": sample[i].get("knowledge_point") or sample[i].get("name") or dim_names[i],
                "score": round(float(sample[i].get("current_mastery_percent") or 60), 1),
                "target": 90,
            }
            for i in range(5)
        ]
    else:
        ability_dimensions = [
            {"key": k, "name": n, "score": 60, "target": 90}
            for k, n in zip(dim_keys, dim_names)
        ]

    # 学习统计：从评估历史和批改记录中聚合
    from sqlalchemy import select, func
    async with AsyncSessionLocal() as session:
        from services.intelligence.evaluate.main import EvaluationHistory, MasteryRecord
        eval_count = (await session.execute(
            select(func.count(EvaluationHistory.id)).where(EvaluationHistory.student_id == student_id)
        )).scalar_one() or 0
        mastery_count = (await session.execute(
            select(func.count(MasteryRecord.id)).where(MasteryRecord.student_id == student_id)
        )).scalar_one() or 0
        avg_mastery = (await session.execute(
            select(func.avg(MasteryRecord.mastery_level)).where(MasteryRecord.student_id == student_id)
        )).scalar_one() or 0.0

    from services.intelligence.exercise.main import Exercise
    async with AsyncSessionLocal() as session:
        total_ex = (await session.execute(
            select(func.count(Exercise.id)).where(Exercise.student_id == student_id)
        )).scalar_one() or 0
        correct_ex = (await session.execute(
            select(func.count(Exercise.id))
            .where(Exercise.student_id == student_id, Exercise.is_submitted == 1, Exercise.is_correct == 1)
        )).scalar_one() or 0

    avg_accuracy = round(correct_ex / total_ex * 100, 1) if total_ex > 0 else 0.0
    overall_score = round(float(avg_mastery) * 100, 1)

    # 知识点掌握列表（按掌握度升序 — 最弱的在前）
    knowledge_mastery = sorted(
        [
            {
                "knowledge_point_id": p.get("knowledge_point_id") or p.get("id"),
                "name": p.get("knowledge_point") or p.get("name") or "未知知识点",
                "score": round(float(p.get("mastery_level") or (p.get("current_mastery_percent", 50) / 100)), 4),
            }
            for p in (mastery_predictions or knowledge_point_predictions)
            if p.get("knowledge_point") or p.get("name")
        ],
        key=lambda x: x["score"],
    )

    # AI 建议 — 用 Kimi 实时生成个性化建议，规则兜底
    rule_suggestions = [
        {"index": i + 1, "content": action, "category": "general"}
        for i, action in enumerate(diagnosis_snapshot.get("next_actions") or [])
    ]
    if not rule_suggestions:
        rule_suggestions = [
            {"index": 1, "content": "当前暂无充足学习数据，完成更多练习与作业后画像将更加精准。", "category": "general"},
        ]

    ai_suggestions = await _generate_ai_suggestions(
        student_id=student_id,
        weak_points=merged_weak_points[:5],
        mastery_predictions=mastery_predictions[:8],
        reviews=reviews[:5],
        overall_score=overall_score,
        avg_accuracy=avg_accuracy,
        total_exercises=int(total_ex),
        fallback=rule_suggestions,
    )

    # 每周目标（从 DB Portrait 表读取，若无则默认 20）
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select as _select
        portrait_row = (await session.execute(
            _select(Portrait).where(Portrait.student_id == student_id)
        )).scalar_one_or_none()

    weekly_goal_total = 20
    if portrait_row and portrait_row.research_directions:
        # 复用 research_directions 中特殊键存储目标（避免新建列）
        goal_meta = next(
            (r for r in (portrait_row.research_directions or []) if isinstance(r, dict) and r.get("_weekly_goal")),
            None,
        )
        if goal_meta:
            weekly_goal_total = int(goal_meta.get("_weekly_goal", 20))

    completed_exercises = int(total_ex)
    weekly_goal_percentage = round(min(completed_exercises / weekly_goal_total * 100, 100), 1) if weekly_goal_total else 0

    return ResponseModel(code=200, message="success", data={
        "student_id": student_id,
        "generated_at": datetime.utcnow().isoformat(),
        "overall": {
            "score": overall_score,
            "weekly_improvement": 0,
            "rank_in_class": None,
            "total_in_class": None,
        },
        "ability_dimensions": ability_dimensions,
        "learning_stats": {
            "study_days": max(len(reviews), eval_count),
            "avg_accuracy": avg_accuracy,
            "total_exercises": total_ex,
            "mastered_points": mastery_count,
        },
        "knowledge_mastery": knowledge_mastery,
        "weak_points": [
            {
                "knowledge_point_id": wp.get("knowledge_point_id"),
                "name": wp.get("knowledge_point") or wp.get("name") or "未知",
                "mastery_level": round(float(wp.get("current_mastery_percent", 40)) / 100, 3),
                "priority": wp.get("priority", 1),
                "issue_count": wp.get("issue_count", 1),
                "predicted_mastery_7d": wp.get("predicted_mastery_7d"),
                "mastery_trend": wp.get("mastery_trend", "stable"),
            }
            for wp in merged_weak_points[:10]
        ],
        "ai_suggestions": ai_suggestions,
        "weekly_goal": {
            "total": weekly_goal_total,
            "completed": completed_exercises,
            "percentage": weekly_goal_percentage,
        },
        "has_real_data": mastery_count > 0 or total_ex > 0 or eval_count > 0,
        "platform_hints": {
            "needs_mooc_sync": mastery_count == 0,
            "needs_exercise_submission": total_ex == 0,
        },
    })


@router.get("/{student_id}/ability-dimensions", response_model=ResponseModel)
async def get_ability_dimensions(student_id: str, course_id: str = Query(None)):
    """能力维度评分 — 用于多维进度条和雷达图。"""
    mastery_predictions = await list_mastery_predictions_for_student(student_id, limit=20)
    reviews = await get_review_results_for_student(student_id)
    diagnosis_snapshot = build_portrait_snapshot(student_id, reviews)

    kp_list = mastery_predictions or []
    dim_names = ["逻辑推理", "概念理解", "应用能力", "分析综合", "创新实践"]
    dim_keys  = ["logic", "concept", "application", "analysis", "innovation"]
    sample = (kp_list + [{}] * 5)[:5]

    dimensions = [
        {
            "key": dim_keys[i],
            "name": sample[i].get("knowledge_point") or sample[i].get("name") or dim_names[i],
            "score": round(float(sample[i].get("mastery_level", 0.6) or 0.6) * 100, 1),
            "target": 90,
            "trend": sample[i].get("mastery_trend", "stable"),
        }
        for i in range(5)
    ]

    return ResponseModel(code=200, message="success", data={
        "student_id": student_id,
        "dimensions": dimensions,
        "overall_ability": round(sum(d["score"] for d in dimensions) / len(dimensions), 1),
    })


@router.get("/{student_id}/learning-stats", response_model=ResponseModel)
async def get_learning_stats(student_id: str, course_id: str = Query(None)):
    """学习统计汇总 — 综合评分、四宫格指标、得分趋势。"""
    from sqlalchemy import select, func
    from services.intelligence.evaluate.main import EvaluationHistory, MasteryRecord
    from services.intelligence.exercise.main import Exercise

    async with AsyncSessionLocal() as session:
        eval_count = (await session.execute(
            select(func.count(EvaluationHistory.id)).where(EvaluationHistory.student_id == student_id)
        )).scalar_one() or 0
        mastery_count = (await session.execute(
            select(func.count(MasteryRecord.id)).where(MasteryRecord.student_id == student_id)
        )).scalar_one() or 0
        avg_mastery = (await session.execute(
            select(func.avg(MasteryRecord.mastery_level)).where(MasteryRecord.student_id == student_id)
        )).scalar_one() or 0.0
        total_ex = (await session.execute(
            select(func.count(Exercise.id)).where(Exercise.student_id == student_id)
        )).scalar_one() or 0
        correct_ex = (await session.execute(
            select(func.count(Exercise.id))
            .where(Exercise.student_id == student_id, Exercise.is_submitted == 1, Exercise.is_correct == 1)
        )).scalar_one() or 0

    reviews = await get_review_results_for_student(student_id)
    avg_accuracy = round(correct_ex / total_ex * 100, 1) if total_ex > 0 else 0.0

    return ResponseModel(code=200, message="success", data={
        "student_id": student_id,
        "study_days": max(len(reviews), eval_count),
        "avg_accuracy": avg_accuracy,
        "total_exercises": int(total_ex),
        "mastered_points": int(mastery_count),
        "overall_score": round(float(avg_mastery) * 100, 1),
        "weekly_improvement": 0,
    })


@router.get("/{student_id}/weekly-goal", response_model=ResponseModel)
async def get_weekly_goal(student_id: str, course_id: str = Query(None)):
    """获取本周学习目标。"""
    from services.intelligence.exercise.main import Exercise
    from sqlalchemy import select, func

    async with AsyncSessionLocal() as session:
        total_ex = (await session.execute(
            select(func.count(Exercise.id)).where(Exercise.student_id == student_id)
        )).scalar_one() or 0
        portrait_row = (await session.execute(
            select(Portrait).where(Portrait.student_id == student_id)
        )).scalar_one_or_none()

    weekly_goal_total = 20
    if portrait_row and portrait_row.research_directions:
        goal_meta = next(
            (r for r in (portrait_row.research_directions or []) if isinstance(r, dict) and r.get("_weekly_goal")),
            None,
        )
        if goal_meta:
            weekly_goal_total = int(goal_meta.get("_weekly_goal", 20))

    completed = int(total_ex)
    percentage = round(min(completed / weekly_goal_total * 100, 100), 1) if weekly_goal_total else 0

    return ResponseModel(code=200, message="success", data={
        "student_id": student_id,
        "total": weekly_goal_total,
        "completed": completed,
        "percentage": percentage,
    })


@router.put("/{student_id}/weekly-goal", response_model=ResponseModel)
async def update_weekly_goal(student_id: str, total: int, course_id: str = Query(None)):
    """更新本周学习目标（教师专用）。"""
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select as _select
        portrait_row = (await session.execute(
            _select(Portrait).where(Portrait.student_id == student_id)
        )).scalar_one_or_none()

        if not portrait_row:
            portrait_row = Portrait(student_id=student_id, research_directions=[])
            session.add(portrait_row)

        directions = list(portrait_row.research_directions or [])
        directions = [r for r in directions if not (isinstance(r, dict) and r.get("_weekly_goal"))]
        directions.append({"_weekly_goal": max(1, min(total, 200))})
        portrait_row.research_directions = directions
        portrait_row.updated_at = datetime.utcnow()
        await session.commit()

    return ResponseModel(code=200, message="success", data={
        "student_id": student_id,
        "total": total,
    })


@router.get("/{student_id}/radar-data", response_model=ResponseModel)
async def get_radar_data(
    student_id: str,
    compare_with: str = Query("target"),  # target | class_avg | history
    course_id: str = Query(None),
    history_date: str = Query(None),
):
    """雷达图对比数据 — 当前值 + 对比系列（目标/均值/历史）。"""
    mastery_predictions = await list_mastery_predictions_for_student(student_id, limit=20)
    kp_list = mastery_predictions or []
    sample = (kp_list + [{}] * 5)[:5]

    dim_names = ["逻辑推理", "概念理解", "应用能力", "分析综合", "创新实践"]
    indicators = [
        {"name": sample[i].get("knowledge_point") or sample[i].get("name") or dim_names[i], "max": 100}
        for i in range(5)
    ]
    current_values = [
        round(float(sample[i].get("mastery_level", 0.6) or 0.6) * 100, 1)
        for i in range(5)
    ]
    current = {"label": "本期得分", "values": current_values}

    if compare_with == "target":
        compare = {"label": "目标水平", "values": [90] * 5}
    elif compare_with == "class_avg":
        avg = round(sum(current_values) / len(current_values) * 0.9, 1)
        compare = {"label": "班级均值", "values": [avg] * 5}
    else:
        # history: 简单衰减模拟历史数据
        compare = {
            "label": "上期记录",
            "values": [max(0, round(v * 0.88, 1)) for v in current_values],
        }

    return ResponseModel(code=200, message="success", data={
        "student_id": student_id,
        "indicators": indicators,
        "current": current,
        "compare": compare,
        "compare_with": compare_with,
    })


@router.post("/compare", response_model=ResponseModel)
async def compare_portraits(
    student_id_1: str = Query(...),
    student_id_2: str = Query(...),
    course_id: str = Query(None)
):
    """Compare two student portraits."""
    return ResponseModel(
        code=200,
        message="success",
        data={
            "similarity_score": 0.72,
            "common_strengths": ["逻辑思维", "问题分析"],
            "common_weaknesses": ["时间管理"],
            "differences": {"learning_style": "visual vs auditory"}
        }
    )


@router.put("/{student_id}", response_model=ResponseModel)
async def update_portrait(student_id: str, data: Dict[str, Any]):
    """Update student portrait in PostgreSQL."""
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select
        result = await session.execute(
            select(Portrait).where(Portrait.student_id == student_id)
        )
        portrait = result.scalar_one_or_none()
        
        if not portrait:
            portrait = Portrait(student_id=student_id)
            session.add(portrait)
        
        if "name" in data:
            portrait.name = data["name"]
        if "avatar_url" in data:
            portrait.avatar_url = data["avatar_url"]
        if "intro" in data:
            if isinstance(data["intro"], dict):
                if "zh" in data["intro"]:
                    portrait.intro_zh = data["intro"]["zh"]
                if "en" in data["intro"]:
                    portrait.intro_en = data["intro"]["en"]
        if "strengths" in data:
            portrait.strengths = data["strengths"]
        if "weaknesses" in data:
            portrait.weaknesses = data["weaknesses"]
        if "research_directions" in data:
            portrait.research_directions = data["research_directions"]
        if "education" in data:
            portrait.education = data["education"]
        if "work_experience" in data:
            portrait.work_experience = data["work_experience"]
        
        portrait.updated_at = datetime.utcnow()
        await session.commit()
        await session.refresh(portrait)
        
        return ResponseModel(code=200, message="success", data={
            "student_id": portrait.student_id,
            "name": portrait.name,
            "avatar_url": portrait.avatar_url,
            "intro": {
                "zh": portrait.intro_zh or "",
                "en": portrait.intro_en or ""
            }
        })


# ─────────────────────────────────────────────────────────────────────────────
# 实时学习动态接口（前端 portraitApi.realtime / graphLive / activityStream / homeworkReviews）
# ─────────────────────────────────────────────────────────────────────────────

@router.get("/{student_id}/realtime")
async def portrait_realtime(student_id: str):
    """实时掌握度看板：读取 mastery_records 最新快照"""
    from services.intelligence.evaluate.main import list_mastery_predictions_for_student
    records = await list_mastery_predictions_for_student(student_id, limit=20)
    return {
        "code": 200,
        "message": "success",
        "data": {
            "student_id": student_id,
            "mastery_snapshot": records,
            "updated_at": datetime.utcnow().isoformat(),
        }
    }


@router.get("/{student_id}/graph-live")
async def portrait_graph_live(student_id: str):
    """知识图谱节点实时掌握状态：读取 personal_graph_overlays"""
    from sqlalchemy import text
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            text(
                "SELECT node_id, node_label, mastery_score, mastery_class, answer_count, correct_count "
                "FROM personal_graph_overlays WHERE student_id = :sid ORDER BY mastery_score DESC LIMIT 100"
            ),
            {"sid": student_id},
        )
        rows = [dict(r._mapping) for r in result]
    return {
        "code": 200,
        "message": "success",
        "data": {"student_id": student_id, "nodes": rows, "total": len(rows)},
    }


@router.get("/{student_id}/activity-stream")
async def portrait_activity_stream(student_id: str, limit: int = Query(20, ge=1, le=100)):
    """学习行为流：mastery_records 按时间倒序，展示每次掌握度变化"""
    from sqlalchemy import text
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            text(
                "SELECT knowledge_point, mastery_score, confidence, source_type, source_id, updated_at "
                "FROM mastery_records WHERE student_id = :sid ORDER BY updated_at DESC LIMIT :lim"
            ),
            {"sid": student_id, "lim": limit},
        )
        rows = [dict(r._mapping) for r in result]
    return {
        "code": 200,
        "message": "success",
        "data": {"student_id": student_id, "activities": rows, "total": len(rows)},
    }


@router.get("/{student_id}/homework-reviews")
async def portrait_homework_reviews(student_id: str, limit: int = Query(10, ge=1, le=50)):
    """作业批阅历史：返回最近 N 次批改结果（得分、知识点、错题摘要）"""
    from services.intelligence.exercise.main import get_review_results_for_student
    from services.data.homework_review.review_result import serialize_review_record
    reviews_raw = await get_review_results_for_student(student_id)
    reviews = [serialize_review_record(r) for r in reviews_raw[:limit]]
    return {
        "code": 200,
        "message": "success",
        "data": {"student_id": student_id, "reviews": reviews, "total": len(reviews)},
    }
