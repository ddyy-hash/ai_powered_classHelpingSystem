"""题库ORM模型（适配主平台SQLAlchemy风格）。

将 serve1 的 SQLModel 风格转换为主平台 SQLAlchemy + Base 风格。
"""

import uuid
from datetime import datetime
from typing import Optional, List, Any

from sqlalchemy import Column, String, Integer, DateTime, Text, Boolean, Float, Index
from sqlalchemy.dialects.postgresql import UUID, JSONB

from common.database.postgresql import Base


class QuestionBank(Base):
    """题库数据库表模型。"""

    __tablename__ = "question_bank"

    id = Column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    question_text = Column(Text, nullable=False)
    question_type = Column(String(20), nullable=False, default="choice")
    difficulty = Column(String(20), nullable=False, default="medium")
    knowledge_points = Column(JSONB, nullable=True)
    options = Column(JSONB, nullable=True)
    answer = Column(Text, nullable=False, default="")
    explanation = Column(Text, nullable=True, default="")
    source = Column(String(50), nullable=True, default="pdf_import")
    source_file = Column(String(500), nullable=True)
    is_ai_generated = Column(Boolean, nullable=False, server_default="false", default=False)
    rotation_group = Column(Integer, nullable=True)
    last_used_date = Column(DateTime, nullable=True)
    usage_count = Column(Integer, nullable=False, server_default="0", default=0)
    quality_score = Column(Float, nullable=True)
    created_at = Column(DateTime, nullable=False, default=datetime.utcnow, server_default="now()")
    updated_at = Column(DateTime, nullable=False, default=datetime.utcnow, server_default="now()")

    __table_args__ = (
        Index("idx_question_type", "question_type"),
        Index("idx_difficulty", "difficulty"),
        Index("idx_rotation_group", "rotation_group"),
        Index("idx_knowledge_points", "knowledge_points", postgresql_using="gin"),
        Index("idx_last_used_date", "last_used_date"),
    )
