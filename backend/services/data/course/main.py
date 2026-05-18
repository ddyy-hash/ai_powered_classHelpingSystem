"""
课程管理服务

提供课程的统一注册、查询和全局 course_id 规范。
所有其他服务（RAG、exercises、knowledge_points、portrait、warning）
均以本服务的 course_id 为外键，避免自由文本散落。
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Depends
from pydantic import BaseModel
from sqlalchemy import Column, String, Text, DateTime, Boolean, Integer, select, func
from sqlalchemy.dialects.postgresql import UUID

from common.database.postgresql import Base, AsyncSessionLocal
from common.models.response import ResponseModel

router = APIRouter(prefix="/courses", tags=["Course Management"])


# ── 数据模型 ───────────────────────────────────────────────────────
class Course(Base):
    __tablename__ = "courses"

    id          = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    course_id   = Column(String(100), unique=True, nullable=False, index=True)  # slug: "java-oop"
    name        = Column(String(255), nullable=False)                            # 面向对象程序设计（Java）
    short_name  = Column(String(100), default="")                                # Java OOP
    description = Column(Text, default="")
    subject     = Column(String(100), default="")                                # 计算机科学
    semester    = Column(String(50), default="")                                 # 2024-春
    teacher     = Column(String(100), default="")
    sort_order  = Column(Integer, default=0)
    is_active   = Column(Boolean, default=True)
    created_at  = Column(DateTime, default=datetime.utcnow)
    updated_at  = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


# ── Pydantic ───────────────────────────────────────────────────────
class CourseCreate(BaseModel):
    course_id:   str
    name:        str
    short_name:  str = ""
    description: str = ""
    subject:     str = ""
    semester:    str = ""
    teacher:     str = ""
    sort_order:  int = 0
    is_active:   bool = True


class CourseUpdate(BaseModel):
    name:        Optional[str] = None
    short_name:  Optional[str] = None
    description: Optional[str] = None
    subject:     Optional[str] = None
    semester:    Optional[str] = None
    teacher:     Optional[str] = None
    sort_order:  Optional[int] = None
    is_active:   Optional[bool] = None


# ── 内置课程种子数据 ────────────────────────────────────────────────
SEED_COURSES = [
    {
        "course_id":   "java-oop",
        "name":        "面向对象程序设计（Java）",
        "short_name":  "Java OOP",
        "description": "Java语言面向对象核心概念：类与对象、封装继承多态、集合框架、IO流、多线程等",
        "subject":     "计算机科学",
        "sort_order":  1,
    },
    {
        "course_id":   "intro-cs",
        "name":        "计算机科学与技术专业导论",
        "short_name":  "专业导论",
        "description": "大一新生专业入门：计算机基础、程序设计概念、算法思维、信息技术发展",
        "subject":     "计算机科学",
        "sort_order":  2,
    },
    {
        "course_id":   "data-structures",
        "name":        "数据结构",
        "short_name":  "数据结构",
        "description": "线性表、树、图等数据结构及其算法",
        "subject":     "计算机科学",
        "sort_order":  3,
    },
]


async def init_courses_db():
    """建表并插入种子数据"""
    async with AsyncSessionLocal() as session:
        # DDL
        await session.execute(__import__("sqlalchemy", fromlist=["text"]).text("""
            CREATE TABLE IF NOT EXISTS courses (
                id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
                course_id   VARCHAR(100) UNIQUE NOT NULL,
                name        VARCHAR(255) NOT NULL,
                short_name  VARCHAR(100) DEFAULT '',
                description TEXT DEFAULT '',
                subject     VARCHAR(100) DEFAULT '',
                semester    VARCHAR(50) DEFAULT '',
                teacher     VARCHAR(100) DEFAULT '',
                sort_order  INTEGER DEFAULT 0,
                is_active   BOOLEAN DEFAULT TRUE,
                created_at  TIMESTAMP DEFAULT NOW(),
                updated_at  TIMESTAMP DEFAULT NOW()
            );
        """))
        await session.commit()

        # 种子数据
        for seed in SEED_COURSES:
            existing = await session.execute(
                select(Course).where(Course.course_id == seed["course_id"])
            )
            if existing.scalar_one_or_none():
                continue
            session.add(Course(**seed))
        await session.commit()


# ── API ────────────────────────────────────────────────────────────
@router.get("", response_model=ResponseModel)
async def list_courses(
    active_only: bool = Query(True, description="只返回启用课程"),
    subject: Optional[str] = Query(None),
):
    """列出所有课程（全局课程选择器数据源）"""
    async with AsyncSessionLocal() as session:
        q = select(Course)
        if active_only:
            q = q.where(Course.is_active == True)
        if subject:
            q = q.where(Course.subject == subject)
        q = q.order_by(Course.sort_order, Course.name)
        rows = await session.execute(q)
        courses = rows.scalars().all()

    return ResponseModel(
        code=200,
        message="success",
        data=[{
            "course_id":   c.course_id,
            "name":        c.name,
            "short_name":  c.short_name or c.name,
            "description": c.description,
            "subject":     c.subject,
            "semester":    c.semester,
            "teacher":     c.teacher,
            "sort_order":  c.sort_order,
            "is_active":   c.is_active,
        } for c in courses],
    )


@router.get("/{course_id}", response_model=ResponseModel)
async def get_course(course_id: str):
    async with AsyncSessionLocal() as session:
        row = await session.execute(
            select(Course).where(Course.course_id == course_id)
        )
        c = row.scalar_one_or_none()
        if not c:
            raise HTTPException(status_code=404, detail=f"课程 {course_id} 不存在")
        return ResponseModel(code=200, message="success", data={
            "course_id":   c.course_id,
            "name":        c.name,
            "short_name":  c.short_name or c.name,
            "description": c.description,
            "subject":     c.subject,
            "semester":    c.semester,
            "teacher":     c.teacher,
            "is_active":   c.is_active,
        })


@router.post("", response_model=ResponseModel)
async def create_course(data: CourseCreate):
    async with AsyncSessionLocal() as session:
        existing = await session.execute(
            select(Course).where(Course.course_id == data.course_id)
        )
        if existing.scalar_one_or_none():
            raise HTTPException(status_code=409, detail=f"课程 ID {data.course_id} 已存在")
        c = Course(**data.model_dump())
        session.add(c)
        await session.commit()
        return ResponseModel(code=200, message="课程已创建", data={"course_id": c.course_id})


@router.put("/{course_id}", response_model=ResponseModel)
async def update_course(course_id: str, data: CourseUpdate):
    async with AsyncSessionLocal() as session:
        row = await session.execute(
            select(Course).where(Course.course_id == course_id)
        )
        c = row.scalar_one_or_none()
        if not c:
            raise HTTPException(status_code=404, detail="课程不存在")
        for k, v in data.model_dump(exclude_none=True).items():
            setattr(c, k, v)
        c.updated_at = datetime.utcnow()
        await session.commit()
        return ResponseModel(code=200, message="更新成功", data={"course_id": course_id})


@router.delete("/{course_id}", response_model=ResponseModel)
async def deactivate_course(course_id: str):
    """软删除：设为 is_active=False"""
    async with AsyncSessionLocal() as session:
        row = await session.execute(
            select(Course).where(Course.course_id == course_id)
        )
        c = row.scalar_one_or_none()
        if not c:
            raise HTTPException(status_code=404, detail="课程不存在")
        c.is_active = False
        c.updated_at = datetime.utcnow()
        await session.commit()
        return ResponseModel(code=200, message="课程已停用", data={})


# ── 全局 course_id 解析工具（供其他服务 import） ───────────────────

# slug → 中文全名（前端 selectedId → 后端 course_name）
_SLUG_TO_NAME: dict[str, str] = {
    "java-oop":       "面向对象程序设计（Java）",
    "intro-cs":       "计算机科学与技术专业导论",
    "data-structures": "数据结构",
}

# slug → RAG course_id（前端 selectedId → RAG 文档检索用的 course_id）
_SLUG_TO_RAG_COURSE_ID: dict[str, str] = {
    "java-oop":        "java_oop_assignment",
    "intro-cs":        "computer_science_intro_assignment",
    "data-structures": "data_structures_assignment",
}

# 中文全名 → slug
_NAME_TO_SLUG: dict[str, str] = {v: k for k, v in _SLUG_TO_NAME.items()}


def resolve_course_name(course_id_or_name: str) -> str:
    """将 slug 或任意课程标识统一解析为中文全名。
    已经是中文全名的直接返回；slug 做映射；否则原样返回。
    """
    if not course_id_or_name:
        return ""
    # 已是中文全名
    if any(c > "一" for c in course_id_or_name):
        return course_id_or_name
    # slug 映射
    return _SLUG_TO_NAME.get(course_id_or_name, course_id_or_name)


def resolve_rag_course_id(course_id_or_name: str) -> str:
    """将 slug 或中文全名解析为 RAG 文档检索用的 course_id。"""
    if not course_id_or_name:
        return "default"
    # 先尝试 slug 直接映射
    if course_id_or_name in _SLUG_TO_RAG_COURSE_ID:
        return _SLUG_TO_RAG_COURSE_ID[course_id_or_name]
    # 中文全名 → slug → RAG course_id
    slug = _NAME_TO_SLUG.get(course_id_or_name, "")
    return _SLUG_TO_RAG_COURSE_ID.get(slug, course_id_or_name)


async def resolve_course_name_from_db(course_id: str) -> str:
    """从 DB 动态解析 slug → name（兜底静态映射）。"""
    if not course_id:
        return ""
    # 先查静态映射（快）
    if name := _SLUG_TO_NAME.get(course_id):
        return name
    # 再查 DB（慢，作为兜底）
    try:
        async with AsyncSessionLocal() as session:
            row = await session.execute(
                select(Course).where(Course.course_id == course_id)
            )
            c = row.scalar_one_or_none()
            if c:
                _SLUG_TO_NAME[course_id] = c.name  # 缓存
                return c.name
    except Exception:
        pass
    return course_id  # 最终兜底：原样返回
