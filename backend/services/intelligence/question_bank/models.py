"""题库服务数据模型。"""

from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class ImportResult(BaseModel):
    """PDF导入结果。"""

    total_files: int = 0
    success_count: int = 0
    failed_count: int = 0
    imported_questions: int = 0
    failed_files: List[str] = []
    details: List[Dict[str, Any]] = []


class ImportFileResult(BaseModel):
    """单个文件导入结果。"""

    filename: str
    success: bool
    question_count: int = 0
    error: Optional[str] = None


class RotationStatus(BaseModel):
    """轮换状态。"""

    rotation_needed: bool = False
    current_group: Optional[int] = None
    total_questions: int = 0
    last_rotation_date: Optional[str] = None
    daily_rotation_size: int = 100


class ExtractRequest(BaseModel):
    """题目抽取请求。"""

    question_type: Optional[str] = None
    difficulty: Optional[str] = None
    knowledge_points: Optional[List[str]] = None
    count: int = 10
    exclude_used_today: bool = True


class ExtractResponse(BaseModel):
    """题目抽取响应。"""

    questions: List[Dict[str, Any]] = []
    total_available: int = 0
    extracted_count: int = 0
