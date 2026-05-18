"""题库管理 API 路由。

提供题库导入、统计、查询、轮换、抽取等 RESTful 接口。
已从 serve1 迁移并适配主平台 SQLAlchemy 风格。
"""

import logging
from typing import Optional, List, Dict, Any
from datetime import datetime

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, func, and_, delete as sql_delete, text
from sqlalchemy.ext.asyncio import AsyncSession

from common.database.postgresql import AsyncSessionLocal
from common.models.response import ResponseModel
from common.core.config import settings

from services.intelligence.question_bank.db_models import QuestionBank
from services.intelligence.question_bank.importer import (
    batch_import_pdfs,
    scan_pdf_directory,
)
from services.intelligence.question_bank.rotator import (
    get_daily_rotation,
    assign_rotation_groups,
    check_rotation_needed,
)
from services.intelligence.question_bank.extractor import (
    extract_questions,
    get_available_count,
)
from services.intelligence.question_bank.models import (
    ImportResult,
    RotationStatus,
    ExtractRequest,
    ExtractResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/question-bank", tags=["Question Bank"])


# ========== Request Models ==========

class BatchImportRequest(BaseModel):
    """批量导入请求。"""
    move_processed: bool = Field(default=True, description="是否移动已处理文件")


class ManualRotateRequest(BaseModel):
    """手动轮换请求。"""
    force_refresh: bool = Field(default=False, description="强制刷新轮换")
    type_distribution: Optional[Dict[str, int]] = Field(
        default=None,
        description="题型分布配置",
    )


class AssignGroupsRequest(BaseModel):
    """分配轮换组请求。"""
    pass


class ExtractQuery(BaseModel):
    """抽取题目查询。"""
    question_type: Optional[str] = None
    difficulty: Optional[str] = None
    knowledge_points: Optional[List[str]] = None
    count: int = Field(default=10, ge=1, le=100)
    exclude_used_today: bool = True
    type_distribution: Optional[Dict[str, int]] = None


# ========== API Endpoints ==========

@router.post("/import", response_model=Dict)
async def batch_import_pdf(request: BatchImportRequest = BatchImportRequest()):
    """批量导入PDF题库。

    扫描配置的PDF输入目录，解析所有PDF文件并导入题目到题库。
    导入成功后自动将PDF移动到processed目录。
    """
    try:
        pdf_files = scan_pdf_directory()
        if not pdf_files:
            return ResponseModel.success(
                data={"message": "未找到待导入的PDF文件", "total_files": 0},
                message="导入完成，无待处理文件",
            )

        result = await batch_import_pdfs(move_processed=request.move_processed)

        return ResponseModel.success(
            data=result.model_dump(),
            message=f"导入完成: 成功{result.success_count}个, 失败{result.failed_count}个, "
                    f"共导入{result.imported_questions}道题目",
        )

    except Exception as e:
        logger.error(f"批量导入失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"批量导入失败: {str(e)}")


@router.get("/stats")
async def get_question_bank_stats():
    """获取题库统计信息。

    返回题库总量、按题型/难度/轮换组的分布、平均质量评分等统计信息。
    """
    try:
        async with AsyncSessionLocal() as session:
            total_stmt = select(func.count(QuestionBank.id))
            total_result = await session.execute(total_stmt)
            total_count = total_result.scalar() or 0

            type_stmt = (
                select(QuestionBank.question_type, func.count(QuestionBank.id))
                .group_by(QuestionBank.question_type)
            )
            type_result = await session.execute(type_stmt)
            by_type = dict(type_result.all())

            diff_stmt = (
                select(QuestionBank.difficulty, func.count(QuestionBank.id))
                .group_by(QuestionBank.difficulty)
            )
            diff_result = await session.execute(diff_stmt)
            by_difficulty = dict(diff_result.all())

            group_stmt = (
                select(QuestionBank.rotation_group, func.count(QuestionBank.id))
                .where(QuestionBank.rotation_group.isnot(None))
                .group_by(QuestionBank.rotation_group)
            )
            group_result = await session.execute(group_stmt)
            by_rotation_group = dict(group_result.all())

            avg_quality_stmt = select(func.avg(QuestionBank.quality_score))
            avg_quality_result = await session.execute(avg_quality_stmt)
            avg_quality = avg_quality_result.scalar()

            avg_usage_stmt = select(func.avg(QuestionBank.usage_count))
            avg_usage_result = await session.execute(avg_usage_stmt)
            avg_usage = avg_usage_result.scalar() or 0.0

            never_used_stmt = select(func.count(QuestionBank.id)).where(
                QuestionBank.usage_count == 0
            )
            never_used_result = await session.execute(never_used_stmt)
            never_used_count = never_used_result.scalar() or 0

            stats = {
                "total_count": total_count,
                "by_type": {str(k): v for k, v in by_type.items()},
                "by_difficulty": {str(k): v for k, v in by_difficulty.items()},
                "by_rotation_group": {str(k): v for k, v in by_rotation_group.items()},
                "avg_quality_score": round(float(avg_quality), 3) if avg_quality else None,
                "avg_usage_count": round(float(avg_usage), 2),
                "never_used_count": never_used_count,
            }

            return ResponseModel.success(data=stats, message="统计信息查询成功")

    except Exception as e:
        logger.error(f"统计信息查询失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"统计信息查询失败: {str(e)}")


@router.get("", response_model=Dict)
async def list_questions(
    question_type: Optional[str] = Query(None, description="题型过滤"),
    difficulty: Optional[str] = Query(None, description="难度过滤"),
    knowledge_point: Optional[str] = Query(None, description="知识点过滤"),
    source_file: Optional[str] = Query(None, description="来源文件过滤"),
    rotation_group: Optional[int] = Query(None, description="轮换组过滤"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页数量"),
):
    """查询题库列表。

    支持分页和多种过滤条件。
    """
    try:
        async with AsyncSessionLocal() as session:
            conditions = []

            if question_type:
                conditions.append(QuestionBank.question_type == question_type)

            if difficulty:
                conditions.append(QuestionBank.difficulty == difficulty)

            if source_file:
                conditions.append(QuestionBank.source_file == source_file)

            if rotation_group:
                conditions.append(QuestionBank.rotation_group == rotation_group)

            if knowledge_point:
                conditions.append(
                    text("knowledge_points @> :kp").bindparams(
                        kp=f'["{knowledge_point}"]'
                    )
                )

            count_stmt = select(func.count(QuestionBank.id))
            if conditions:
                count_stmt = count_stmt.where(and_(*conditions))
            count_result = await session.execute(count_stmt)
            total_count = count_result.scalar() or 0

            stmt = select(QuestionBank).order_by(QuestionBank.created_at.desc())
            if conditions:
                stmt = stmt.where(and_(*conditions))

            offset = (page - 1) * page_size
            stmt = stmt.offset(offset).limit(page_size)
            result = await session.execute(stmt)
            questions = result.scalars().all()

            items = []
            for q in questions:
                items.append({
                    "id": q.id,
                    "question_text": q.question_text[:200] + "..." if len(q.question_text) > 200 else q.question_text,
                    "question_type": q.question_type,
                    "difficulty": q.difficulty,
                    "knowledge_points": q.knowledge_points,
                    "answer": q.answer,
                    "source": q.source,
                    "source_file": q.source_file,
                    "usage_count": q.usage_count,
                    "last_used_date": q.last_used_date.isoformat() if q.last_used_date else None,
                    "created_at": q.created_at.isoformat() if q.created_at else None,
                })

            return ResponseModel.success(
                data={
                    "items": items,
                    "total": total_count,
                    "page": page,
                    "page_size": page_size,
                    "total_pages": (total_count + page_size - 1) // page_size,
                },
                message="查询成功",
            )

    except Exception as e:
        logger.error(f"题库查询失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"题库查询失败: {str(e)}")


@router.get("/rotation/status", response_model=Dict)
async def get_rotation_status():
    """查询轮换状态。

    返回当前轮换组、今日已使用题目数、是否需要轮换等信息。
    """
    try:
        status = await check_rotation_needed()
        return ResponseModel.success(
            data=status,
            message="轮换状态查询成功",
        )
    except Exception as e:
        logger.error(f"轮换状态查询失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"轮换状态查询失败: {str(e)}")


@router.get("/{question_id}", response_model=Dict)
async def get_question(question_id: str):
    """获取单道题目详情。"""
    try:
        async with AsyncSessionLocal() as session:
            stmt = select(QuestionBank).where(QuestionBank.id == question_id)
            result = await session.execute(stmt)
            question = result.scalar_one_or_none()

            if not question:
                raise HTTPException(status_code=404, detail="题目不存在")

            return ResponseModel.success(
                data={
                    "id": question.id,
                    "question_text": question.question_text,
                    "question_type": question.question_type,
                    "difficulty": question.difficulty,
                    "knowledge_points": question.knowledge_points,
                    "options": question.options,
                    "answer": question.answer,
                    "explanation": question.explanation,
                    "source": question.source,
                    "source_file": question.source_file,
                    "is_ai_generated": question.is_ai_generated,
                    "rotation_group": question.rotation_group,
                    "last_used_date": question.last_used_date.isoformat() if question.last_used_date else None,
                    "usage_count": question.usage_count,
                    "quality_score": question.quality_score,
                    "created_at": question.created_at.isoformat() if question.created_at else None,
                    "updated_at": question.updated_at.isoformat() if question.updated_at else None,
                },
                message="查询成功",
            )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"题目查询失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"题目查询失败: {str(e)}")


@router.post("/rotate", response_model=Dict)
async def manual_rotate(request: ManualRotateRequest = ManualRotateRequest()):
    """手动触发轮换。

    从题库中按题型分布要求抽取今日轮换的题目，并更新使用记录。
    """
    try:
        questions = await get_daily_rotation(
            force_refresh=request.force_refresh,
            type_distribution=request.type_distribution,
        )

        return ResponseModel.success(
            data={
                "rotation_date": datetime.utcnow().date().isoformat(),
                "question_count": len(questions),
                "questions": questions,
            },
            message=f"轮换成功，获取{len(questions)}道题目",
        )

    except Exception as e:
        logger.error(f"轮换失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"轮换失败: {str(e)}")


@router.post("/rotate/assign-groups", response_model=Dict)
async def assign_groups(request: AssignGroupsRequest = AssignGroupsRequest()):
    """分配轮换组。

    将题库分为4个轮换组，每组约100题。
    """
    try:
        result = await assign_rotation_groups()

        if not result.get("success"):
            return ResponseModel.success(
                data=result,
                message=result.get("message", "分组失败"),
            )

        return ResponseModel.success(
            data=result,
            message="轮换组分配成功",
        )

    except Exception as e:
        logger.error(f"轮换组分配失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"轮换组分配失败: {str(e)}")


@router.post("/extract", response_model=Dict)
async def extract_questions_api(request: ExtractQuery):
    """抽取题目。

    按条件从题库中抽取题目，支持知识点、难度、题型分布等条件。
    """
    try:
        questions = await extract_questions(
            question_type=request.question_type,
            difficulty=request.difficulty,
            knowledge_points=request.knowledge_points,
            count=request.count,
            exclude_used_today=request.exclude_used_today,
            type_distribution=request.type_distribution,
        )

        available_count = await get_available_count(
            question_type=request.question_type,
            difficulty=request.difficulty,
            knowledge_points=request.knowledge_points,
            exclude_used_today=request.exclude_used_today,
        )

        return ResponseModel.success(
            data={
                "questions": questions,
                "extracted_count": len(questions),
                "total_available": available_count,
                "request": {
                    "question_type": request.question_type,
                    "difficulty": request.difficulty,
                    "knowledge_points": request.knowledge_points,
                    "count": request.count,
                },
            },
            message=f"成功抽取{len(questions)}道题目",
        )

    except Exception as e:
        logger.error(f"题目抽取失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"题目抽取失败: {str(e)}")


@router.delete("/{question_id}", response_model=Dict)
async def delete_question(question_id: str):
    """删除题目。

    从题库中删除指定题目。
    """
    try:
        async with AsyncSessionLocal() as session:
            stmt = select(QuestionBank).where(QuestionBank.id == question_id)
            result = await session.execute(stmt)
            question = result.scalar_one_or_none()

            if not question:
                raise HTTPException(status_code=404, detail="题目不存在")

            delete_stmt = sql_delete(QuestionBank).where(QuestionBank.id == question_id)
            await session.execute(delete_stmt)
            await session.commit()

            return ResponseModel.success(
                data={"id": question_id},
                message="题目删除成功",
            )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"题目删除失败: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"题目删除失败: {str(e)}")
