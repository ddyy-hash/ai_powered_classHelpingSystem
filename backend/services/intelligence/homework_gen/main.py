"""作业生成服务 - 结合知识库内容，大模型生成 PDF 作业文件"""

import io
import uuid
import json
import shutil
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, HTTPException, Query, UploadFile, File, Form
from fastapi.responses import StreamingResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy import Column, String, Integer, DateTime, Text, JSON
from sqlalchemy.dialects.postgresql import UUID
from common.database.postgresql import Base, AsyncSessionLocal
from common.models.response import ResponseModel
from common.core.config import settings
from minio import Minio
from minio.error import S3Error
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.fonts import addMapping
from reportlab.pdfbase.pdfmetrics import registerFontFamily
import sys

router = APIRouter(prefix="/homework-gen", tags=["Homework Generator"])

BUCKET_HOMEWORK = "homework-files"
BUCKET_GENERATED = "generated-homework"

chinese_font_registered = False
cjk_fallback_font_name = "Helvetica"
bold_fallback_font_name = "Helvetica-Bold"

# 注册中文字体（系统字体，优先于内置 CJK 字体）
try:
    # 尝试使用系统中文字体
    import os
    font_paths = [
        # Windows
        "C:/Windows/Fonts/simsun.ttc",
        "C:/Windows/Fonts/msyh.ttc",
        "C:/Windows/Fonts/simhei.ttf",
        # Linux
        "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
        "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf",
        # macOS
        "/System/Library/Fonts/PingFang.ttc",
        "/Library/Fonts/Arial Unicode.ttf",
        "/Library/Fonts/STHeiti Light.ttc",
        "/Library/Fonts/Hiragino Sans GB.ttc",
    ]

    for font_path in font_paths:
        if os.path.exists(font_path):
            try:
                # 注册为常规字体，使用较大索引尝试
                font_name = 'ChineseFont'
                pdfmetrics.registerFont(TTFont(font_name, font_path))
                bold_font_name = font_name
                # 如果是 TTC 文件，尝试注册其他样式
                if font_path.endswith('.ttc'):
                    try:
                        pdfmetrics.registerFont(TTFont('ChineseFontBold', font_path, 1))
                        bold_font_name = 'ChineseFontBold'
                    except Exception:
                        # TTC index-1 不存在（如 simsun.ttc 只有一个字面），降级用普通字体充当加粗
                        bold_font_name = font_name
                # 设置字体族
                addMapping('ChineseFont', 0, 0, 'ChineseFont')  # normal
                addMapping('ChineseFont', 0, 1, bold_font_name)  # bold
                addMapping('ChineseFont', 1, 0, 'ChineseFont')  # italic
                addMapping('ChineseFont', 1, 1, bold_font_name)  # bold-italic
                chinese_font_registered = True
                print(f"成功注册中文字体: {font_path}")
                break
            except Exception as e:
                print(f"字体 {font_path} 注册失败: {e}")
                continue

    if not chinese_font_registered:
        print("警告：未找到中文字体，PDF 中文可能显示为方框")
except Exception as e:
    print(f"字体注册失败: {e}")

# 系统字体不可用时，再尝试 ReportLab 内置 CJK 字体
if not chinese_font_registered:
    try:
        from reportlab.pdfbase.cidfonts import UnicodeCIDFont

        cid_font_candidates = ["STSong-Light"]
        if sys.platform == "darwin":
            cid_font_candidates.append("HeiseiKakuGo-W5")

        for cid_font_name in cid_font_candidates:
            try:
                pdfmetrics.registerFont(UnicodeCIDFont(cid_font_name))
                cjk_fallback_font_name = cid_font_name
                bold_fallback_font_name = cid_font_name
                print(f"成功注册 ReportLab 内置 CJK 字体: {cid_font_name}")
                break
            except Exception:
                continue
    except Exception:
        pass


# ==================== SQLAlchemy Model ====================
class GeneratedHomework(Base):
    __tablename__ = "generated_homework"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    homework_id = Column(String(100), unique=True, index=True, nullable=False)
    title = Column(String(500), nullable=False)
    course = Column(String(100))
    course_id = Column(String(100))
    source_type = Column(String(50), default="knowledge_base")  # knowledge_base | document
    source_doc_id = Column(String(100))
    file_url = Column(Text)
    file_size = Column(Integer, default=0)
    file_key = Column(String(500))  # MinIO object key
    question_count = Column(Integer, default=0)
    difficulty = Column(String(20))
    status = Column(String(50), default="pending")
    created_by = Column(String(100))
    generation_params = Column("generation_params", JSON, default=dict)  # 保存生成参数
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow)


# ==================== PDF 模板模型 ====================
class PDFTemplate(Base):
    """PDF 作业模板，用于自定义模式"""
    __tablename__ = "pdf_homework_templates"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    template_id = Column(String(100), unique=True, index=True, nullable=False)
    name = Column(String(200), nullable=False, comment="模板名称")
    file_name = Column(String(500), nullable=False, comment="原始文件名")
    file_url = Column(Text, comment="文件访问 URL")
    file_key = Column(String(500), comment="MinIO object key")
    file_size = Column(Integer, default=0, comment="文件大小（字节）")
    # 解析后的模板结构
    template_structure = Column(JSON, default=dict, comment="模板结构 JSON（题型分布、难度等）")
    # 模板内容摘要（用于 AI 生成）
    content_summary = Column(Text, comment="AI 分析后的内容摘要")
    # 分析状态
    status = Column(String(50), default="pending", comment="pending/parsing/completed/failed")
    parse_error = Column(Text, comment="解析失败时的错误信息")
    # 元信息
    created_by = Column(String(100), comment="创建者")
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow)


# ==================== Pydantic Models ====================
class HomeworkGenRequest(BaseModel):
    title: Optional[str] = Field(None, description="作业标题，默认自动生成")
    question_count: int = Field(5, ge=1, le=60, description="题目数量")
    question_types: List[str] = Field(
        ["choice"], description="题型：choice(选择), blank(填空), short_answer(简答), coding(编程)"
    )
    difficulty: str = Field("medium", description="难度: easy / medium / hard / mixed")
    include_answers: bool = Field(True, description="是否包含参考答案")
    knowledge_point_ids: Optional[List[str]] = Field(None, description="指定知识点 ID 列表，不填则使用全部知识库内容")
    created_by: Optional[str] = Field(None, description="创建者 ID")


class HomeworkGenResponse(BaseModel):
    homework_id: str
    title: str
    course: str
    question_count: int
    file_url: Optional[str]
    file_size: int
    status: str
    preview_questions: Optional[List[Dict]] = None


# ==================== MinIO Client ====================
def get_minio_client() -> Minio:
    return Minio(
        settings.MINIO_ENDPOINT,
        access_key=settings.MINIO_ACCESS_KEY,
        secret_key=settings.MINIO_SECRET_KEY,
        secure=settings.MINIO_SECURE
    )


def ensure_bucket(client: Minio, bucket: str) -> None:
    if not client.bucket_exists(bucket):
        client.make_bucket(bucket)


# ==================== 知识库内容获取 ====================
async def fetch_knowledge_content(course_id: str, point_ids: Optional[List[str]] = None) -> str:
    """
    从知识库获取内容文本，用于喂给大模型生成作业。

    修复（2026-04-03）：
    1. 不再依赖 course_id 查询，直接从知识库获取所有可用内容。
    2. RAGDocument 使用正确的列名（content, doc_metadata），之前 doc_title 访问错误导致异常被吞。
    3. 优先获取 RAG 文档内容（长文本），而非短知识点描述。
    """
    _ensure_lazy_refs()  # 确保模型引用已加载

    content_parts = []
    async with AsyncSessionLocal() as session:
        try:
            from sqlalchemy import select

            # 1. 获取 RAG 文档片段（长文本，内容丰富）- 获取所有文档
            try:
                result2 = await session.execute(
                    select(RAGDocument)  # 获取所有文档片段，不限制数量
                )
                docs = list(result2.scalars().all())

                if docs:
                    content_parts.append("【文档资料内容】")
                    for doc in docs:
                        # 正确访问 content 字段（不是 chunk_text）
                        chunk_text = doc.content[:1000] if doc.content else ""
                        # 从 doc_metadata 中获取标题
                        title = ""
                        if doc.doc_metadata and isinstance(doc.doc_metadata, dict):
                            title = doc.doc_metadata.get("title", "")
                        if chunk_text:
                            content_parts.append(f"\n[文档] {title}\n{chunk_text}")
            except Exception as e:
                content_parts.append(f"\n[RAG文档获取异常: {str(e)[:100]}]")

            # 2. 获取知识点（作为补充，知识点描述较短）
            points = []
            try:
                if point_ids:
                    result = await session.execute(
                        select(KnowledgePoint).where(KnowledgePoint.point_id.in_(point_ids))
                    )
                    points = list(result.scalars().all())
                else:
                    result = await session.execute(
                        select(KnowledgePoint).order_by(KnowledgePoint.course_id)
                    )
                    points = list(result.scalars().all())
            except Exception as e:
                content_parts.append(f"\n[知识点获取异常: {str(e)[:100]}]")

            if points:
                content_parts.append("\n\n【课程知识点】")
                from collections import defaultdict
                by_course = defaultdict(list)
                for p in points[:100]:
                    by_course[p.course_id].append(p)

                for cid, pts in by_course.items():
                    content_parts.append(f"\n## {cid} 课程知识点：")
                    for p in pts:
                        name = p.name or ""
                        desc = p.description or ""
                        code = p.code or ""
                        if name or desc:
                            content_parts.append(f"· {code} {name}: {desc[:300]}")

        except Exception as e:
            content_parts.append(f"\n[整体异常: {str(e)[:200]}]")

    result_text = "\n".join(content_parts)
    if not result_text.strip():
        result_text = "通用学科知识内容，请根据常见知识生成合适的作业题目。"

    return result_text


# 延迟导入（表可能不存在）
KnowledgePoint = None
RAGDocument = None


def _ensure_lazy_refs():
    global KnowledgePoint, RAGDocument
    if KnowledgePoint is None:
        try:
            from sqlalchemy import select
            from services.knowledge.points.main import KnowledgePoint as KP
            KnowledgePoint = KP
        except Exception:
            class _DummyKP:
                point_id = ""
                course_id = ""
                name = ""
                description = ""
                code = ""
            KnowledgePoint = _DummyKP

    if RAGDocument is None:
        try:
            from services.knowledge.rag.main import RAGDocument as RD
            RAGDocument = RD
        except Exception:
            class _DummyRD:
                course_id = ""
                content = ""
                doc_title = ""
            RAGDocument = _DummyRD


# ==================== PDF 生成 ====================
def generate_homework_pdf(
    title: str,
    course: str,
    questions: List[Dict],
    difficulty: str,
    include_answers: bool = True,
    created_by: Optional[str] = None,
    homework_id: str = ""
) -> bytes:
    """生成作业 PDF 文件"""
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import cm
        from reportlab.platypus import (
            SimpleDocTemplate, Paragraph, Spacer, PageBreak,
            Table, TableStyle, HRFlowable
        )
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT
    except ImportError:
        raise ImportError("请安装 reportlab: pip install reportlab")

    buffer = io.BytesIO()

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=2*cm, leftMargin=2*cm,
        topMargin=2*cm, bottomMargin=2*cm
    )

    styles = getSampleStyleSheet()

    # 使用中文字体
    # 优先使用注册的字体，其次使用 ReportLab 内置的 CJK 字体
    font_name = 'ChineseFont' if chinese_font_registered else cjk_fallback_font_name
    # 直接使用模块级 bold_font_name（注册阶段已正确赋值并通过 addMapping 绑定）
    # 若 chinese_font_registered 为 False，使用 CJK 兜底字体（不区分粗体）
    if not chinese_font_registered:
        bold_font_name = bold_fallback_font_name
    # bold_font_name 已由注册阶段正确设置（ChineseFontBold 或 ChineseFont 降级）
    # 最后做一次 pdfmetrics 验证，确保字体名真实可用
    try:
        from reportlab.pdfbase import pdfmetrics as _pm
        _pm.getFont(bold_font_name)
    except KeyError:
        bold_font_name = font_name

    # 样式定义
    title_style = ParagraphStyle('Hometitle', parent=styles['Title'],
        fontSize=20, spaceAfter=16, alignment=TA_CENTER,
        textColor=colors.HexColor('#1a1a2e'), leading=26,
        fontName=font_name)
    subtitle_style = ParagraphStyle('Subtitle', parent=styles['Normal'],
        fontSize=11, spaceAfter=6, alignment=TA_CENTER,
        textColor=colors.HexColor('#666666'),
        fontName=font_name)
    section_style = ParagraphStyle('Section', parent=styles['Normal'],
        fontSize=12, spaceAfter=8, spaceBefore=16,
        textColor=colors.HexColor('#1a1a2e'),
        fontName=bold_font_name)
    q_style = ParagraphStyle('Question', parent=styles['Normal'],
        fontSize=11, spaceAfter=6, leading=18,
        textColor=colors.HexColor('#1a1a1a'),
        fontName=font_name)
    opt_style = ParagraphStyle('Option', parent=styles['Normal'],
        fontSize=10, spaceAfter=3, leftIndent=24, leading=15,
        textColor=colors.HexColor('#333333'),
        fontName=font_name)
    ans_label_style = ParagraphStyle('AnsLabel', parent=styles['Normal'],
        fontSize=11, spaceAfter=4, spaceBefore=10,
        textColor=colors.HexColor('#0070C0'),
        fontName=bold_font_name)
    ans_style = ParagraphStyle('Answer', parent=styles['Normal'],
        fontSize=10, spaceAfter=6, leftIndent=24, leading=15,
        textColor=colors.HexColor('#333333'),
        fontName=font_name)
    code_style = ParagraphStyle('CodeBlock', parent=styles['Normal'],
        fontSize=9, spaceAfter=8, leftIndent=24, leading=14,
        textColor=colors.HexColor('#1a1a1a'),
        fontName='Courier')
    footer_style = ParagraphStyle('Footer', parent=styles['Normal'],
        fontSize=9, alignment=TA_CENTER,
        textColor=colors.HexColor('#999999'),
        fontName=font_name)

    difficulty_labels = {"easy": "基础", "medium": "中等", "hard": "拓展", "mixed": "综合"}
    diff_text = difficulty_labels.get(difficulty, difficulty)

    elements = []

    # 封面标题
    elements.append(Spacer(1, 0.5*cm))
    elements.append(Paragraph(title, title_style))
    elements.append(Paragraph(f"课程：{course}　　难度：{diff_text}　　题数：{len(questions)}", subtitle_style))

    if created_by:
        elements.append(Paragraph(f"出题人：{created_by}", subtitle_style))

    elements.append(Spacer(1, 0.3*cm))
    elements.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#e0e0e0')))
    elements.append(Spacer(1, 0.3*cm))

    # 注意事项（必须指定中文字体；继承 Normal 会得到 Helvetica，中文会显示为灰色方框）
    notice_style = ParagraphStyle('Notice', parent=styles['Normal'],
        fontSize=9, spaceAfter=12, leading=14,
        textColor=colors.HexColor('#888888'),
        fontName=font_name)
    elements.append(Paragraph(
        "【注意事项】请认真阅读题目，独立完成。简答题和编程题请写出完整过程或代码。",
        notice_style))
    elements.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#e0e0e0')))
    elements.append(Spacer(1, 0.5*cm))

    # 按题型分组
    type_order = ["choice", "blank", "short_answer", "coding"]
    type_names = {
        "choice": "一、选择题",
        "blank": "二、填空题",
        "short_answer": "三、简答题",
        "coding": "四、编程题"
    }

    grouped: Dict[str, List] = {t: [] for t in type_order if t in [q.get("type") for q in questions]}
    for q in questions:
        t = q.get("type", "choice")
        grouped[t].append(q)

    answer_elements = []
    q_number = 1

    for qtype in type_order:
        qs = grouped.get(qtype, [])
        if not qs:
            continue

        elements.append(Paragraph(type_names.get(qtype, qtype), section_style))

        for qi, q in enumerate(qs):
            question_text = q.get("question", "")
            options = q.get("options", [])
            answer = q.get("answer", "")
            explanation = q.get("explanation", "")
            knowledge = q.get("knowledge_point", "")

            # 题目
            if qtype == "choice":
                q_text = f"<b>{q_number}.</b> {question_text}"
                elements.append(Paragraph(q_text, q_style))
                for oi, opt in enumerate(options):
                    label = chr(65 + oi)  # A, B, C, D
                    elements.append(Paragraph(f"　{label}. {opt}", opt_style))
            elif qtype == "blank":
                q_text = f"<b>{q_number}.</b> {question_text}"
                elements.append(Paragraph(q_text, q_style))
                elements.append(Paragraph("　________________________", opt_style))
            else:
                q_text = f"<b>{q_number}.</b> {question_text}"
                elements.append(Paragraph(q_text, q_style))
                if qtype == "coding":
                    elements.append(Paragraph("　", q_style))
                    for _ in range(3):
                        elements.append(Paragraph("_" * 60, opt_style))

            if knowledge:
                elements.append(Paragraph(
                    f"<font color='#888888' size='9'>【知识点】{knowledge}</font>",
                    opt_style))

            elements.append(Spacer(1, 0.2*cm))

            # 收集答案
            if include_answers and answer:
                answer_elements.append({
                    "number": q_number,
                    "type": qtype,
                    "answer": answer,
                    "explanation": explanation
                })

            q_number += 1

        elements.append(Spacer(1, 0.3*cm))

    # ===== 答案区 =====
    if include_answers and answer_elements:
        elements.append(PageBreak())
        elements.append(Paragraph("参考答案", title_style))
        elements.append(Spacer(1, 0.3*cm))
        elements.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor('#e0e0e0')))
        elements.append(Spacer(1, 0.3*cm))

        ans_sec_style = ParagraphStyle('AnsSection', parent=styles['Normal'],
            fontSize=12, spaceAfter=6, spaceBefore=12,
            textColor=colors.HexColor('#1a1a2e'), fontName='Helvetica-Bold')

        for ae in answer_elements:
            num = ae["number"]
            ans = ae["answer"]
            exp = ae.get("explanation", "")
            t = ae["type"]
            tname = {"choice": "选择", "blank": "填空", "short_answer": "简答", "coding": "编程"}.get(t, t)

            elements.append(Paragraph(f"{num}. [{tname}] ", ans_style))

            # 编程题：代码块用等宽字体逐行渲染
            if t == "coding" and ans:
                lines = ans.split('\n')
                in_code = False
                code_lines = []
                for line in lines:
                    stripped = line.strip()
                    if stripped.startswith('```'):
                        if in_code:
                            # 输出累积的代码行
                            for cl in code_lines:
                                elements.append(Paragraph(cl, code_style))
                            code_lines = []
                            in_code = False
                        else:
                            in_code = True
                        continue
                    if in_code:
                        code_lines.append(line)
                    else:
                        elements.append(Paragraph(line, ans_style))
                if in_code and code_lines:
                    for cl in code_lines:
                        elements.append(Paragraph(cl, code_style))
            else:
                elements.append(Paragraph(ans, ans_style))

            if exp:
                elements.append(Paragraph(
                    f"<font color='#0070C0'>解析：{exp}</font>",
                    ans_style))
            elements.append(Spacer(1, 0.15*cm))

    # 页脚
    elements.append(Spacer(1, 1*cm))
    elements.append(Paragraph(
        f"— AI 作业生成平台 · {datetime.now().strftime('%Y-%m-%d')} —",
        footer_style))

    doc.build(elements)
    return buffer.getvalue()


# ==================== AI 生成作业题目 ====================
async def generate_questions_with_ai(
    course_id: str,
    count: int,
    question_types: List[str],
    difficulty: str,
    knowledge_content: str
) -> List[Dict]:
    """
    调用大模型（Kimi）生成作业题目。
    结合知识库内容生成针对性作业。
    """
    from common.integration.kimi import kimi_client

    difficulty_desc = {
        "easy": "基础知识为主，侧重概念辨析",
        "medium": "中等难度，综合性题目",
        "hard": "高难度，拓展性题目",
        "mixed": "难易混合"
    }.get(difficulty, "中等难度")

    type_prompts = {
        "choice": "选择题（4个选项，单选）",
        "blank": "填空题",
        "short_answer": "简答题（3-5句话）",
        "coding": "编程题（Python/Java）"
    }

    types_desc = "、".join([type_prompts.get(t, t) for t in question_types])

    system_prompt = (
        "你是一位专业的课程教师，擅长根据知识库内容设计高质量作业题目。\n"
        "你的职责是严格根据提供的知识内容生成作业题目，不要编造超出知识库范围的内容。\n"
        "请严格按照以下 JSON 格式输出，不要包含任何其他文字：\n"
        "{\n"
        '  "questions": [\n'
        '    {\n'
        '      "type": "<choice|blank|short_answer|coding>",\n'
        '      "question": "<题目内容>",\n'
        '      "options": ["<A选项>", "<B选项>", "<C选项>", "<D选项>"],  // 仅选择题需要\n'
        '      "answer": "<参考答案>",\n'
        '      "explanation": "<答案解析，可选>",\n'
        '      "difficulty": "<easy|medium|hard>",\n'
        '      "knowledge_point": "<对应知识点名称>\n'
        '    }\n'
        '  ]\n'
        "}"
    )

    # 控制每种题型的数量
    per_type = max(1, count // len(question_types))
    type_count_str = "\n".join([
        f"- {type_prompts.get(t, t)}: 约 {per_type} 道"
        for t in question_types
    ])

    user_prompt = f"""请根据以下知识库内容，设计 {count} 道作业题。
难度要求：{difficulty_desc}
题型分布（总数约 {count} 道）：
{type_count_str}

---
知识库内容：
{knowledge_content[:8000]}
---

请确保：
1. 题目内容真实来源于上述知识库，不要编造
2. 选择题答案唯一，选项有区分度
3. 编程题给出清晰的输入输出示例
4. 每道题标注对应知识点
5. 答案准确，解析清晰
"""

    try:
        # kimi-k2.5 强制要求 temperature=1.0 和 top_p=0.95
        result = await kimi_client.chat(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=1.0,
            max_tokens=16384  # 增大至16K，防止复杂作业输出被截断
        )

        # 检查返回结果
        if result.get("error"):
            import logging
            logging.error(f"Kimi API 调用失败: {result.get('error')}, detail: {result.get('detail')}")
            return []

        raw_content = ""
        if "choices" in result and len(result["choices"]) > 0:
            raw_content = result["choices"][0]["message"]["content"]
        elif "content" in result:
            raw_content = result["content"]

        if not raw_content:
            import logging
            logging.error("Kimi API 返回内容为空")
            return []

        # 提取 JSON
        json_str = raw_content.strip()
        if json_str.startswith("```"):
            lines = json_str.split("\n")
            json_str = "\n".join(lines[1:-1] if lines[-1] == "```" else lines[1:])

        parsed = json.loads(json_str)
        questions = parsed.get("questions", [])
        return questions[:count]

    except json.JSONDecodeError as e:
        import logging
        logging.error(f"JSON 解析失败: {e}, 原始内容: {raw_content[:500] if raw_content else 'empty'}")
        return []
    except Exception as e:
        import logging
        import traceback
        logging.error(f"AI 生成题目异常: {e}")
        traceback.print_exc()
        return []


# ==================== 本地存储回退 ====================
def _backend_root() -> "Path":
    from pathlib import Path
    return Path(__file__).resolve().parents[3]


def local_generated_homework_root() -> "Path":
    from pathlib import Path
    p = _backend_root() / "local_storage" / "generated_homework"
    p.mkdir(parents=True, exist_ok=True)
    return p


def save_generated_homework_local(object_key: str, content: bytes) -> str:
    from pathlib import Path
    safe = object_key.replace("\\", "/").strip("/")
    path = local_generated_homework_root() / safe
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)
    return f"local://{safe}"


def read_generated_homework_local(object_key: str) -> Optional[bytes]:
    from pathlib import Path
    if not object_key:
        return None
    path = local_generated_homework_root() / object_key.replace("\\", "/").strip("/")
    if not path.is_file():
        return None
    return path.read_bytes()


# ==================== DOCX批注解析 ====================
def extract_comments_from_docx(content: bytes) -> List[Dict[str, str]]:
    """
    从docx文件中提取批注信息
    返回: [{"paragraph": "原段落", "comment": "批注内容"}, ...]
    """
    import zipfile
    from xml.etree import ElementTree as ET

    records = []
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            if "word/comments.xml" not in zf.namelist():
                return []

            ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}

            # 读取批注
            comments_root = ET.fromstring(zf.read("word/comments.xml"))
            comments = {}
            for comment in comments_root.findall("w:comment", ns):
                cid = comment.attrib.get(f"{{{ns['w']}}}id")
                comment_text = "".join(t.text or "" for t in comment.findall(".//w:t", ns))
                comments[cid] = comment_text

            # 读取文档内容
            doc_root = ET.fromstring(zf.read("word/document.xml"))
            for para in doc_root.findall(".//w:p", ns):
                paragraph = "".join(t.text or "" for t in para.findall(".//w:t", ns)).strip()
                if not paragraph:
                    continue

                comment_starts = para.findall("w:commentRangeStart", ns)
                if not comment_starts:
                    continue

                for start_elem in comment_starts:
                    cid = start_elem.attrib.get(f"{{{ns['w']}}}id")
                    comment_text = comments.get(cid, "")
                    if comment_text:
                        records.append({
                            "paragraph": paragraph[:200],
                            "comment": comment_text
                        })
    except Exception as e:
        print(f"提取批注失败: {e}")

    return records


# ==================== DOCX批注生成作业 ====================
async def generate_homework_from_comments_with_ai(
    comments: List[Dict[str, str]],
    count: int,
    question_types: List[str],
    difficulty: str
) -> List[Dict]:
    """
    基于批注内容，调用大模型（Kimi）生成作业题目。
    一次性传入所有批注，生成完整的作业PDF。
    """
    from common.integration.kimi import kimi_client

    difficulty_desc = {
        "easy": "基础知识为主，侧重概念辨析",
        "medium": "中等难度，综合性题目",
        "hard": "高难度，拓展性题目",
        "mixed": "难易混合"
    }.get(difficulty, "中等难度")

    type_prompts = {
        "choice": "选择题（4个选项，单选）",
        "blank": "填空题",
        "coding": "编程题"
    }

    # 构建批注内容摘要
    comments_summary = "\n".join([
        f"- 原题: {c.get('paragraph', '')[:100]}\n  批注: {c.get('comment', '')}"
        for c in comments
    ])

    system_prompt = (
        "你是一位专业的课程教师，擅长根据作业批注设计高质量的补救练习。\n"
        "请严格按照以下 JSON 格式输出，不要包含任何其他文字：\n"
        "{\n"
        '  "questions": [\n'
        '    {\n'
        '      "type": "<choice|blank|coding>",\n'
        '      "question": "<题目内容>",\n'
        '      "options": ["<A选项>", "<B选项>", "<C选项>", "<D选项>"],  // 仅选择题需要\n'
        '      "answer": "<参考答案>",\n'
        '      "explanation": "<答案解析>",\n'
        '      "difficulty": "<easy|medium|hard>",\n'
        '      "knowledge_point": "<对应知识点>"\n'
        '    }\n'
        '  ]\n'
        "}"
    )

    per_type = max(1, count // len(question_types))
    type_count_str = "\n".join([
        f"- {type_prompts.get(t, t)}: 约 {per_type} 道"
        for t in question_types
    ])

    user_prompt = f"""请根据以下作业批注内容，设计 {count} 道补救练习题。

学生作业中存在的问题（批注）：
{comments_summary}

难度要求：{difficulty_desc}
题型分布（总数约 {count} 道）：
{type_count_str}

请确保：
1. 题目针对学生常犯的错误设计
2. 选择题答案唯一，选项有区分度
3. 编程题给出清晰的输入输出示例
4. 每道题标注对应知识点
5. 答案准确，解析清晰
"""

    try:
        result = await kimi_client.chat(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=1.0,
            max_tokens=16384,
            thinking={"type": "disabled"}  # 关闭推理
        )

        if result.get("error"):
            import logging
            logging.error(f"Kimi API 调用失败: {result.get('error')}")
            return []

        raw_content = ""
        if "choices" in result and len(result["choices"]) > 0:
            raw_content = result["choices"][0]["message"]["content"]
        elif "content" in result:
            raw_content = result["content"]

        if not raw_content:
            import logging
            logging.error("Kimi API 返回内容为空")
            return []

        json_str = raw_content.strip()
        if json_str.startswith("```"):
            lines = json_str.split("\n")
            json_str = "\n".join(lines[1:-1] if lines[-1] == "```" else lines[1:])

        parsed = json.loads(json_str)
        questions = parsed.get("questions", [])
        return questions[:count]

    except json.JSONDecodeError as e:
        import logging
        logging.error(f"JSON 解析失败: {e}")
        return []
    except Exception as e:
        import logging
        import traceback
        logging.error(f"AI 生成题目异常: {e}")
        traceback.print_exc()
        return []


# ==================== API 端点 ====================

@router.post("/generate-from-docx", response_model=ResponseModel)
async def generate_homework_from_docx(
    course: str = Form("作业批注"),
    question_count: int = Form(10),
    question_types: str = Form("choice,blank"),
    difficulty: str = Form("medium"),
    file: UploadFile = File(...)
):
    """
    从DOCX批注生成作业练习PDF
    
    流程：
    1. 解析DOCX批注
    2. 一次性传入Kimi生成作业题目（关闭推理）
    3. 生成PDF文件
    """
    import logging
    logger = logging.getLogger(__name__)

    try:
        # 1. 读取文件内容
        content = await file.read()

        # 2. 解析批注
        comments = extract_comments_from_docx(content)
        if not comments:
            return ResponseModel(
                code=400,
                message="未从文件中提取到批注信息，请确保文件包含批注",
                data=None
            )

        # 3. 解析题型
        types_list = [t.strip() for t in question_types.split(",") if t.strip()]

        # 4. 调用AI生成题目（关闭推理）
        questions = await generate_homework_from_comments_with_ai(
            comments=comments,
            count=question_count,
            question_types=types_list,
            difficulty=difficulty
        )

        if not questions:
            return ResponseModel(
                code=400,
                message="AI 生成题目失败，请稍后重试",
                data=None
            )

        # 5. 生成PDF
        homework_id = f"hw_{datetime.now().strftime('%Y%m%d%H%M%S')}_{uuid.uuid4().hex[:6]}"
        title = f"{course}练习"

        pdf_bytes = generate_homework_pdf(
            title=title,
            course=course,
            questions=questions,
            difficulty=difficulty,
            include_answers=True,
            homework_id=homework_id
        )

        # 6. 保存
        object_name = f"generated/docx/{homework_id}/{title}.pdf"
        file_url = None

        try:
            client = get_minio_client()
            ensure_bucket(client, BUCKET_GENERATED)
            client.put_object(
                BUCKET_GENERATED, object_name,
                io.BytesIO(pdf_bytes),
                length=len(pdf_bytes),
                content_type="application/pdf"
            )
            file_url = f"http://{settings.MINIO_ENDPOINT}/{BUCKET_GENERATED}/{object_name}"
        except Exception as e:
            logger.warning(f"MinIO 上传失败: {e}，改用本地存储")
            file_url = save_generated_homework_local(object_name, pdf_bytes)

        # 7. 保存记录
        async with AsyncSessionLocal() as session:
            gh = GeneratedHomework(
                homework_id=homework_id,
                title=title,
                course=course,
                course_id="docx_comments",
                source_type="document",
                file_url=file_url,
                file_size=len(pdf_bytes),
                file_key=object_name,
                question_count=len(questions),
                difficulty=difficulty,
                status="completed",
                created_by="system"
            )
            session.add(gh)
            await session.commit()

        return ResponseModel(
            code=200,
            message="success",
            data={
                "homework_id": homework_id,
                "title": title,
                "course": course,
                "file_url": file_url,
                "file_size": len(pdf_bytes),
                "question_count": len(questions),
                "difficulty": difficulty,
                "extracted_comments": len(comments)
            }
        )

    except Exception as e:
        import traceback
        logger.error(f"生成作业异常: {e}\n{traceback.format_exc()}")
        return ResponseModel(
            code=500,
            message=f"生成作业失败: {str(e)}",
            data=None
        )


@router.post("/generate", response_model=ResponseModel)
async def generate_homework(request: HomeworkGenRequest):
    """
    生成作业：结合知识库内容调用大模型生成作业题目，输出 PDF 文件。
    
    不再依赖 course_id，直接从知识库获取所有可用内容。
    """
    _ensure_lazy_refs()

    import logging
    logger = logging.getLogger(__name__)

    try:
        # 1. 标题
        title = request.title or "知识库作业练习"

        # 2. 获取知识库内容（不再依赖 course_id）
        knowledge_content = await fetch_knowledge_content(
            course_id="",  # 不再使用 course_id 查询
            point_ids=request.knowledge_point_ids
        )

        # 检查知识库内容是否充足
        if "知识库内容不足" in knowledge_content:
            return ResponseModel(
                code=400,
                message="知识库内容不足，请先上传相关课程资料到知识库，再尝试生成作业",
                data=None
            )

        # 3. 调用 AI 生成题目
        questions = await generate_questions_with_ai(
            course_id="知识库",  # 仅用于日志显示
            count=request.question_count,
            question_types=request.question_types,
            difficulty=request.difficulty,
            knowledge_content=knowledge_content
        )

        if not questions:
            return ResponseModel(
                code=400,
                message="AI 生成题目失败，请检查知识库是否有足够的知识内容，或稍后重试",
                data=None
            )

        # 4. 生成 PDF
        homework_id = f"hw_{datetime.now().strftime('%Y%m%d%H%M%S')}_{uuid.uuid4().hex[:6]}"
        filename = f"{title}.pdf"

        pdf_bytes = generate_homework_pdf(
            title=title,
            course="知识库",
            questions=questions,
            difficulty=request.difficulty,
            include_answers=request.include_answers,
            created_by=request.created_by,
            homework_id=homework_id
        )

        # 5. 上传 MinIO，失败时回退到本地存储
        object_name = f"generated/knowledge/{homework_id}/{filename}"
        file_url = None

        try:
            client = get_minio_client()
            ensure_bucket(client, BUCKET_GENERATED)
            client.put_object(
                BUCKET_GENERATED, object_name,
                io.BytesIO(pdf_bytes),
                length=len(pdf_bytes),
                content_type="application/pdf"
            )
            file_url = f"http://{settings.MINIO_ENDPOINT}/{BUCKET_GENERATED}/{object_name}"
        except Exception as e:
            logger.warning(f"MinIO 上传失败: {e}，改用本地存储")
            file_url = save_generated_homework_local(object_name, pdf_bytes)

        # 6. 保存记录
        async with AsyncSessionLocal() as session:
            gh = GeneratedHomework(
                homework_id=homework_id,
                title=title,
                course="知识库",  # 不再依赖 request.course_id
                course_id="knowledge_base",  # 统一使用 knowledge_base
                source_type="knowledge_base",
                file_url=file_url,
                file_size=len(pdf_bytes),
                file_key=object_name,
                question_count=len(questions),
                difficulty=request.difficulty,
                status="completed",
                created_by=request.created_by,
                generation_params={
                    "question_count": request.question_count,
                    "question_types": request.question_types,
                    "include_answers": request.include_answers,
                    "knowledge_point_ids": request.knowledge_point_ids
                }
            )
            session.add(gh)
            await session.commit()

        return ResponseModel(
            code=200,
            message="作业生成成功",
            data={
                "homework_id": homework_id,
                "title": title,
                "course": "知识库",
                "question_count": len(questions),
                "file_url": file_url,
                "file_size": len(pdf_bytes),
                "status": "completed",
                "preview_questions": questions[:3]
            }
        )

    except ImportError as e:
        raise HTTPException(status_code=500, detail=f"缺少依赖: {str(e)}")
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"生成失败: {str(e)}")


@router.get("/download/{homework_id}", tags=["Homework Generator"])
async def download_generated_homework(homework_id: str):
    """
    下载生成的作业 PDF 文件。
    支持以下文件位置优先级：
    1. 本地存储 (local://)
    2. MinIO generated-homework 桶
    3. MinIO edu-homework 桶（兼容旧记录）
    """
    import logging
    logger = logging.getLogger(__name__)

    async with AsyncSessionLocal() as session:
        from sqlalchemy import select
        result = await session.execute(
            select(GeneratedHomework).where(GeneratedHomework.homework_id == homework_id)
        )
        gh = result.scalar_one_or_none()

        if not gh or not gh.file_key:
            raise HTTPException(status_code=404, detail="作业文件不存在")

        file_content = None
        error_details = []

        # 1. 优先从本地存储读取
        if gh.file_url and gh.file_url.startswith("local://"):
            file_content = read_generated_homework_local(gh.file_key)
            if file_content:
                logger.info(f"从本地存储读取成功: {homework_id}")
            else:
                error_details.append(f"本地文件不存在: {gh.file_key}")

        # 2. 本地没有则尝试 MinIO generated-homework 桶
        if file_content is None:
            try:
                client = get_minio_client()
                response = client.get_object(BUCKET_GENERATED, gh.file_key)
                file_content = response.read()
                response.close()
                response.release_conn()
                logger.info(f"从 MinIO [{BUCKET_GENERATED}] 读取成功: {homework_id}")
            except Exception as e:
                error_details.append(f"MinIO [{BUCKET_GENERATED}] 读取失败: {e}")
                logger.warning(f"MinIO [{BUCKET_GENERATED}] 读取失败: {homework_id}, error: {e}")

        # 3. 尝试 edu-homework 桶（兼容旧记录或迁移的记录）
        if file_content is None:
            try:
                client = get_minio_client()
                response = client.get_object(settings.MINIO_BUCKET_HOMEWORK, gh.file_key)
                file_content = response.read()
                response.close()
                response.release_conn()
                logger.info(f"从 MinIO [edu-homework] 读取成功: {homework_id}")
            except Exception as e:
                error_details.append(f"MinIO [edu-homework] 读取失败: {e}")
                logger.warning(f"MinIO [edu-homework] 读取失败: {homework_id}, error: {e}")

        if not file_content:
            # 文件未找到，返回友好错误信息，帮助排查
            detail_msg = "文件未上传到存储"
            if error_details:
                detail_msg = f"文件未上传到存储。尝试了以下位置均失败：{'；'.join(error_details)}"
            raise HTTPException(status_code=404, detail=detail_msg)

        if not gh.title:
            raise HTTPException(status_code=404, detail="作业元数据不完整")

        filename = f"{gh.title}.pdf"
        from starlette.responses import Response
        from urllib.parse import quote

        headers = {
            'Content-Disposition': f'attachment; filename="{quote(filename)}"; filename*=UTF-8\'\'{quote(filename)}',
            'Content-Type': 'application/pdf',
        }
        return Response(
            content=file_content,
            media_type='application/pdf',
            headers=headers
        )


@router.delete("/{homework_id}", tags=["Homework Generator"])
async def delete_generated_homework(homework_id: str):
    """
    删除已生成的作业。
    """
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select
        result = await session.execute(
            select(GeneratedHomework).where(GeneratedHomework.homework_id == homework_id)
        )
        gh = result.scalar_one_or_none()

        if not gh:
            raise HTTPException(status_code=404, detail="作业不存在")

        # 从 MinIO 删除文件（如果存在）
        if gh.file_key:
            try:
                client = get_minio_client()
                client.remove_object(BUCKET_GENERATED, gh.file_key)
            except Exception as e:
                print(f"删除 MinIO 文件失败: {e}")
            # 同时删除本地文件
            try:
                from pathlib import Path
                local_root = local_generated_homework_root()
                local_path = local_root / gh.file_key.replace("\\", "/").strip("/")
                if local_path.is_file():
                    local_path.unlink()
            except Exception as e:
                print(f"删除本地文件失败: {e}")

        # 从数据库删除记录
        await session.delete(gh)
        await session.commit()

        return ResponseModel(code=200, message="删除成功")


@router.get("/list", response_model=ResponseModel)
async def list_generated_homework(
    course_id: str = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100)
):
    """获取已生成的作业列表"""
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select, func
        query = select(GeneratedHomework)
        count_q = select(func.count(GeneratedHomework.id))

        if course_id:
            query = query.where(GeneratedHomework.course_id == course_id)
            count_q = count_q.where(GeneratedHomework.course_id == course_id)

        total_result = await session.execute(count_q)
        total = total_result.scalar() or 0

        query = query.order_by(GeneratedHomework.created_at.desc())
        query = query.offset((page - 1) * page_size).limit(page_size)

        result = await session.execute(query)
        rows = result.scalars().all()

        items = [{
            "homework_id": r.homework_id,
            "title": r.title,
            "course": r.course,
            "course_id": r.course_id,
            "question_count": r.question_count,
            "difficulty": r.difficulty,
            "file_url": r.file_url,
            "file_size": r.file_size,
            "status": r.status,
            "created_by": r.created_by,
            "created_at": r.created_at.isoformat() if r.created_at else None
        } for r in rows]

        return ResponseModel(
            code=200, message="success",
            data={"items": items, "total": total, "page": page, "page_size": page_size}
        )


@router.get("/courses", response_model=ResponseModel)
async def list_available_courses():
    """
    获取可选的课程/知识库列表（用于前端下拉选择）。
    """
    _ensure_lazy_refs()

    async with AsyncSessionLocal() as session:
        from sqlalchemy import select, func, text
        try:
            # 尝试从知识点表获取课程列表
            result = await session.execute(
                select(KnowledgePoint.course_id, func.count(KnowledgePoint.id).label("count"))
                .group_by(KnowledgePoint.course_id)
                .order_by(func.count(KnowledgePoint.id).desc())
            )
            courses = [{"course_id": r[0], "point_count": r[1]} for r in result.all()]
            return ResponseModel(code=200, message="success", data={"courses": courses})
        except Exception:
            return ResponseModel(code=200, message="success", data={"courses": []})


@router.get("/detail/{homework_id}", response_model=ResponseModel)
async def get_generated_homework_detail(homework_id: str):
    """获取生成作业的详细信息（含预览题目）"""
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select
        result = await session.execute(
            select(GeneratedHomework).where(GeneratedHomework.homework_id == homework_id)
        )
        gh = result.scalar_one_or_none()

        if not gh:
            raise HTTPException(status_code=404, detail="作业不存在")

        return ResponseModel(
            code=200, message="success",
            data={
                "homework_id": gh.homework_id,
                "title": gh.title,
                "course": gh.course,
                "course_id": gh.course_id,
                "question_count": gh.question_count,
                "difficulty": gh.difficulty,
                "file_url": gh.file_url,
                "file_size": gh.file_size,
                "status": gh.status,
                "created_by": gh.created_by,
                "created_at": gh.created_at.isoformat() if gh.created_at else None,
                "generation_params": gh.generation_params
            }
        )


# ==================== PDF 模板管理 API ====================

BUCKET_TEMPLATES = "homework-templates"


def ensure_templates_bucket(client: Minio) -> None:
    """确保模板存储桶存在"""
    if not client.bucket_exists(BUCKET_TEMPLATES):
        client.make_bucket(BUCKET_TEMPLATES)


@router.post("/template/upload", response_model=ResponseModel)
async def upload_pdf_template(
    file: UploadFile = File(...),
    name: str = Form(None, description="模板名称"),
    created_by: str = Form(None)
):
    """
    上传作业模板文件（支持 PDF / DOCX / DOC 格式）。
    上传后调用 /template/parse/{template_id} 进行结构解析。
    """
    import logging
    logger = logging.getLogger(__name__)

    fname_lower = file.filename.lower()
    if not (fname_lower.endswith(".pdf") or fname_lower.endswith(".docx") or fname_lower.endswith(".doc")):
        return ResponseModel(code=400, message="仅支持 PDF / DOCX / DOC 格式文件", data=None)

    # 确定 MIME 类型
    if fname_lower.endswith(".pdf"):
        mime_type = "application/pdf"
    elif fname_lower.endswith(".docx"):
        mime_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    else:
        mime_type = "application/msword"

    template_id = f"tmpl_{datetime.now().strftime('%Y%m%d%H%M%S')}_{uuid.uuid4().hex[:6]}"
    file_name = file.filename
    # 去掉后缀作为默认名称
    stem = file_name.rsplit(".", 1)[0] if "." in file_name else file_name
    template_name = name or stem
    content = await file.read()
    file_size = len(content)

    object_name = f"{template_id}/{file_name}"

    # 上传到 MinIO 或本地
    file_url = None
    try:
        client = get_minio_client()
        ensure_templates_bucket(client)
        client.put_object(
            BUCKET_TEMPLATES, object_name,
            io.BytesIO(content),
            length=file_size,
            content_type=mime_type
        )
        file_url = f"http://{settings.MINIO_ENDPOINT}/{BUCKET_TEMPLATES}/{object_name}"
    except Exception as e:
        logger.warning(f"MinIO 上传失败: {e}，改用本地存储")
        local_root = Path(__file__).parent.parent.parent.parent / "local_storage" / "templates"
        local_root.mkdir(parents=True, exist_ok=True)
        local_path = local_root / template_id
        local_path.mkdir(exist_ok=True)
        local_file = local_path / file_name
        local_file.write_bytes(content)
        file_url = f"local://{BUCKET_TEMPLATES}/{object_name}"

    # 保存到数据库
    async with AsyncSessionLocal() as session:
        tmpl = PDFTemplate(
            template_id=template_id,
            name=template_name,
            file_name=file_name,
            file_url=file_url,
            file_key=object_name,
            file_size=file_size,
            status="pending",
            created_by=created_by
        )
        session.add(tmpl)
        await session.commit()

    return ResponseModel(
        code=200, message="上传成功",
        data={
            "template_id": template_id,
            "name": template_name,
            "file_name": file_name,
            "file_url": file_url,
            "file_type": mime_type,
            "status": "pending"
        }
    )


@router.post("/template/parse/{template_id}", response_model=ResponseModel)
async def parse_pdf_template(
    template_id: str,
    force: bool = Query(False, description="强制重新解析")
):
    """
    解析 PDF 模板结构（题型分布、难度、题量等）。
    使用 Kimi AI 进行模板分析。
    """
    import logging
    logger = logging.getLogger(__name__)

    # 先获取模板信息
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select
        result = await session.execute(
            select(PDFTemplate).where(PDFTemplate.template_id == template_id)
        )
        tmpl = result.scalar_one_or_none()

        if not tmpl:
            return ResponseModel(code=404, message="模板不存在", data=None)

        # 保存需要的数据
        tmpl_name = tmpl.name
        tmpl_file_url = tmpl.file_url
        tmpl_file_key = tmpl.file_key

        # 已解析且不强制重解析
        if tmpl.status == "completed" and not force:
            return ResponseModel(
                code=200, message="解析完成",
                data={
                    "template_id": template_id,
                    "name": tmpl_name,
                    "structure": tmpl.template_structure,
                    "summary": tmpl.content_summary,
                    "status": tmpl.status
                }
            )

        # 更新状态为解析中
        tmpl.status = "parsing"
        await session.commit()

    # 读取文件内容（PDF / DOCX / DOC 通用）
    file_bytes = b""
    try:
        if tmpl_file_url and tmpl_file_url.startswith("local://"):
            local_path = Path(__file__).parent.parent.parent.parent / "local_storage" / "templates" / tmpl_file_key
            file_bytes = local_path.read_bytes()
        else:
            client = get_minio_client()
            response = client.get_object(BUCKET_TEMPLATES, tmpl_file_key)
            file_bytes = response.read()
            response.close()
            response.release_conn()
    except Exception as e:
        logger.warning(f"读取模板文件失败: {e}")

    # 提取可读文本（按文件格式分支处理）
    file_ext = (tmpl_file_key or "").rsplit(".", 1)[-1].lower()
    doc_text = ""

    if file_bytes:
        # ── DOCX / DOC 分支 ──────────────────────────────────────
        if file_ext in ("docx", "doc"):
            # 优先尝试 python-docx（支持 .docx 及部分 .doc 实为 OOXML 的情况）
            try:
                import io as _io
                import docx as _docx
                document = _docx.Document(_io.BytesIO(file_bytes))
                paragraphs = [p.text for p in document.paragraphs if p.text.strip()]
                # 同时提取表格内容（试卷常用表格排版）
                for table in document.tables:
                    for row in table.rows:
                        row_text = " | ".join(
                            cell.text.strip() for cell in row.cells if cell.text.strip()
                        )
                        if row_text:
                            paragraphs.append(row_text)
                doc_text = "\n".join(paragraphs)
                logger.info(f"python-docx 提取成功，字符数: {len(doc_text)}")
            except Exception as e:
                logger.warning(f"python-docx 提取失败: {e}")

            # 若 python-docx 失败或文件为旧版 .doc，用 zipfile+XML 兜底
            if not doc_text.strip():
                try:
                    import zipfile, re as _re, io as _io
                    import xml.etree.ElementTree as ET
                    with zipfile.ZipFile(_io.BytesIO(file_bytes)) as z:
                        with z.open("word/document.xml") as f:
                            tree = ET.parse(f)
                    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
                    texts = [
                        t.text for t in tree.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t")
                        if t.text
                    ]
                    doc_text = "\n".join(texts)
                    logger.info(f"zipfile+XML 提取成功，字符数: {len(doc_text)}")
                except Exception as e:
                    logger.warning(f"zipfile 提取 DOCX/DOC 文本失败: {e}")

        # ── PDF 分支 ─────────────────────────────────────────────
        else:
            # 优先 fitz（PyMuPDF）
            try:
                import fitz
                doc = fitz.open(stream=file_bytes, filetype="pdf")
                pages_text = []
                for page in doc:
                    t = page.get_text("text")
                    if t:
                        pages_text.append(t.strip())
                doc.close()
                doc_text = "\n".join(pages_text)
                logger.info(f"fitz 提取 PDF 成功，字符数: {len(doc_text)}")
            except Exception as e:
                logger.warning(f"fitz 提取 PDF 文本失败: {e}")

            # 降级：pdfplumber
            if not doc_text.strip():
                try:
                    import io as _io, pdfplumber
                    with pdfplumber.open(_io.BytesIO(file_bytes)) as pdf:
                        pages_text = [p.extract_text() or "" for p in pdf.pages]
                    doc_text = "\n".join(t for t in pages_text if t.strip())
                    logger.info(f"pdfplumber 提取 PDF 成功，字符数: {len(doc_text)}")
                except Exception as e:
                    logger.warning(f"pdfplumber 提取 PDF 文本失败: {e}")

            # 再降级：pypdf
            if not doc_text.strip():
                try:
                    import io as _io
                    from pypdf import PdfReader
                    reader = PdfReader(_io.BytesIO(file_bytes))
                    pages_text = []
                    for page in reader.pages:
                        t = page.extract_text()
                        if t:
                            pages_text.append(t.strip())
                    doc_text = "\n".join(pages_text)
                    logger.info(f"pypdf 提取 PDF 成功，字符数: {len(doc_text)}")
                except Exception as e:
                    logger.warning(f"pypdf 提取 PDF 文本失败: {e}")

    # 调用 AI 分析模板结构（两次独立调用：结构分析 + 题目提取）
    try:
        from common.integration.kimi import kimi_client
        import json as _json

        def _extract_json(raw: str) -> dict:
            """从 Kimi 返回中提取 JSON 对象"""
            s = raw.strip()
            if s.startswith("```"):
                lines = s.split("\n")
                s = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
            return _json.loads(s)

        # ── 调用1：结构分析 ──────────────────────────────────────────
        structure_system = """你是一位专业的试卷结构分析专家。请分析试卷内容，提取结构统计信息。

请严格按以下 JSON 格式输出（不要输出多余内容）：
{
  "question_types": [
    {"type": "choice", "label": "选择题", "count": 10, "proportion": 0.5},
    {"type": "blank",  "label": "填空题", "count": 5,  "proportion": 0.25},
    {"type": "coding", "label": "编程题", "count": 2,  "proportion": 0.1}
  ],
  "difficulty_distribution": [
    {"level": "easy",   "label": "基础题", "proportion": 0.3},
    {"level": "medium", "label": "中等题", "proportion": 0.5},
    {"level": "hard",   "label": "难题",   "proportion": 0.2}
  ],
  "total_questions": 20,
  "knowledge_domains": ["继承", "多态", "接口"],
  "knowledge_points":  ["继承", "多态", "封装", "接口", "异常处理"],
  "style": "正式考试",
  "summary": "一份关于Java OOP的期末考试试卷，涵盖继承、多态等核心知识点"
}"""

        r1 = await kimi_client.chat(
            messages=[
                {"role": "system", "content": structure_system},
                {"role": "user",   "content": f"请分析以下试卷内容：\n\n{doc_text[:6000]}"}
            ],
            temperature=1.0,
            max_tokens=4096
        )
        raw1 = (r1.get("choices") or [{}])[0].get("message", {}).get("content", "") \
               or r1.get("content", "")
        parsed_structure = _extract_json(raw1)

        # ── 调用2：题目原文提取 ─────────────────────────────────────
        questions_system = """你是一位试卷题目提取专家。请从试卷原文中逐题提取每道题的完整信息。

重要规则：
- 只提取试卷中明确存在的题目，不要自行编造
- 选项内容保持原文，不要修改
- knowledge_point 字段填写该题考查的核心知识点（一个词或短语）
- difficulty 根据题目复杂度判断：easy / medium / hard
- type 取值：choice（选择题）/ blank（填空题）/ short_answer（简答题）/ coding（编程题）

请严格按以下 JSON 格式输出（数组，不超过 30 道）：
[
  {
    "question":      "题目原文",
    "type":          "choice",
    "options":       ["A. 选项A", "B. 选项B", "C. 选项C", "D. 选项D"],
    "answer":        "C",
    "explanation":   "解析说明（若试卷无解析可留空）",
    "knowledge_point": "继承",
    "difficulty":    "medium"
  }
]"""

        r2 = await kimi_client.chat(
            messages=[
                {"role": "system", "content": questions_system},
                {"role": "user",   "content": f"请提取以下试卷中的所有题目：\n\n{doc_text[:8000]}"}
            ],
            temperature=1.0,
            max_tokens=16384
        )
        raw2 = (r2.get("choices") or [{}])[0].get("message", {}).get("content", "") \
               or r2.get("content", "")

        extracted_questions = []
        try:
            extracted_questions = _extract_json(raw2)
            if not isinstance(extracted_questions, list):
                extracted_questions = []
        except Exception as qe:
            logger.warning(f"题目提取 JSON 解析失败（已忽略）: {qe}")

        # ── 合并两次结果 ────────────────────────────────────────────
        parsed_structure["questions"] = extracted_questions
        parsed_structure.setdefault("knowledge_points", parsed_structure.get("knowledge_domains", []))

        # 更新数据库
        async with AsyncSessionLocal() as session:
            from sqlalchemy import select
            res = await session.execute(
                select(PDFTemplate).where(PDFTemplate.template_id == template_id)
            )
            t = res.scalar_one_or_none()
            if t:
                t.status = "completed"
                t.template_structure = parsed_structure
                t.content_summary = parsed_structure.get("summary", "")
                await session.commit()

        return ResponseModel(
            code=200, message="解析成功",
            data={
                "template_id": template_id,
                "name": tmpl_name,
                "structure": parsed_structure,
                "questions_extracted": len(extracted_questions),
                "summary": parsed_structure.get("summary", ""),
                "status": "completed"
            }
        )

    except Exception as e:
        import traceback
        logger.error(f"AI 解析失败: {e}\n{traceback.format_exc()}")
        async with AsyncSessionLocal() as session:
            from sqlalchemy import select
            res = await session.execute(
                select(PDFTemplate).where(PDFTemplate.template_id == template_id)
            )
            t = res.scalar_one_or_none()
            if t:
                t.status = "failed"
                t.parse_error = str(e)[:500]
                await session.commit()

        return ResponseModel(code=500, message=f"解析失败: {str(e)}", data=None)


@router.get("/template/list", response_model=ResponseModel)
async def list_pdf_templates(
    created_by: str = Query(None),
    status: str = Query(None, description="过滤状态: pending/parsing/completed/failed"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100)
):
    """获取 PDF 模板列表"""
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select, func

        query = select(PDFTemplate)
        count_q = select(func.count(PDFTemplate.id))

        if created_by:
            query = query.where(PDFTemplate.created_by == created_by)
            count_q = count_q.where(PDFTemplate.created_by == created_by)
        if status:
            query = query.where(PDFTemplate.status == status)
            count_q = count_q.where(PDFTemplate.status == status)

        total_result = await session.execute(count_q)
        total = total_result.scalar() or 0

        query = query.order_by(PDFTemplate.created_at.desc())
        query = query.offset((page - 1) * page_size).limit(page_size)

        result = await session.execute(query)
        templates = result.scalars().all()

        items = [{
            "template_id": t.template_id,
            "name": t.name,
            "file_name": t.file_name,
            "file_url": t.file_url,
            "file_size": t.file_size,
            "status": t.status,
            "structure": t.template_structure,
            "summary": t.content_summary,
            "created_by": t.created_by,
            "created_at": t.created_at.isoformat() if t.created_at else None
        } for t in templates]

        return ResponseModel(
            code=200, message="success",
            data={"items": items, "total": total, "page": page, "page_size": page_size}
        )


@router.delete("/template/{template_id}", response_model=ResponseModel)
async def delete_pdf_template(template_id: str):
    """删除 PDF 模板"""
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select
        result = await session.execute(
            select(PDFTemplate).where(PDFTemplate.template_id == template_id)
        )
        tmpl = result.scalar_one_or_none()

        if not tmpl:
            return ResponseModel(code=404, message="模板不存在", data=None)

        # 删除文件（优先本地，再 MinIO）
        try:
            local_root = Path(__file__).parent.parent.parent.parent / "local_storage" / "templates"
            import shutil
            local_dir = local_root / tmpl.template_id
            if local_dir.exists():
                shutil.rmtree(local_dir)
        except Exception:
            pass

        if tmpl.file_key:
            try:
                client = get_minio_client()
                client.remove_object(BUCKET_TEMPLATES, tmpl.file_key)
            except Exception:
                pass

        await session.delete(tmpl)
        await session.commit()

        return ResponseModel(code=200, message="删除成功")


class HomeworkGenFromTemplateRequest(BaseModel):
    """基于模板生成作业的请求"""
    template_id: str = Field(..., description="模板 ID")
    title: Optional[str] = Field(None, description="作业标题")
    question_count: int = Field(10, ge=1, le=60, description="题目数量")
    question_types: List[str] = Field(["choice", "blank"], description="题型")
    difficulty: str = Field("medium", description="难度")
    include_answers: bool = Field(True)
    knowledge_point_ids: Optional[List[str]] = Field(None)
    created_by: Optional[str] = Field(None)


@router.post("/generate-from-template", response_model=ResponseModel)
async def generate_homework_from_template(request: HomeworkGenFromTemplateRequest):
    """
    基于 PDF 模板生成作业。
    使用模板的结构分析结果 + AI 生成作业题目。
    """
    import logging
    logger = logging.getLogger(__name__)

    try:
        async with AsyncSessionLocal() as session:
            from sqlalchemy import select
            result = await session.execute(
                select(PDFTemplate).where(PDFTemplate.template_id == request.template_id)
            )
            tmpl = result.scalar_one_or_none()

            if not tmpl:
                return ResponseModel(code=404, message="模板不存在", data=None)

            if tmpl.status != "completed":
                return ResponseModel(
                    code=400,
                    message="模板尚未解析完成，请等待解析完成后再生成",
                    data={"status": tmpl.status}
                )

        title = request.title or f"{tmpl.name}练习"

        # 合并知识库内容和模板摘要
        knowledge_content = await fetch_knowledge_content("", request.knowledge_point_ids)
        if tmpl.content_summary:
            knowledge_content = f"{tmpl.content_summary}\n\n{knowledge_content}"

        questions = await generate_questions_with_ai(
            course_id="模板生成",
            count=request.question_count,
            question_types=request.question_types,
            difficulty=request.difficulty,
            knowledge_content=knowledge_content
        )

        if not questions:
            return ResponseModel(code=400, message="AI 生成题目失败", data=None)

        # 生成 PDF
        homework_id = f"hw_{datetime.now().strftime('%Y%m%d%H%M%S')}_{uuid.uuid4().hex[:6]}"
        pdf_bytes = generate_homework_pdf(
            title=title,
            course=tmpl.name,
            questions=questions,
            difficulty=request.difficulty,
            include_answers=request.include_answers,
            created_by=request.created_by,
            homework_id=homework_id
        )

        # 上传
        object_name = f"generated/template/{homework_id}/{title}.pdf"
        file_url = None
        try:
            client = get_minio_client()
            ensure_bucket(client, BUCKET_GENERATED)
            client.put_object(
                BUCKET_GENERATED, object_name,
                io.BytesIO(pdf_bytes),
                length=len(pdf_bytes),
                content_type="application/pdf"
            )
            file_url = f"http://{settings.MINIO_ENDPOINT}/{BUCKET_GENERATED}/{object_name}"
        except Exception as e:
            logger.warning(f"MinIO 上传失败: {e}，改用本地存储")
            file_url = save_generated_homework_local(object_name, pdf_bytes)

        # 保存记录
        async with AsyncSessionLocal() as session:
            gh = GeneratedHomework(
                homework_id=homework_id,
                title=title,
                course=tmpl.name,
                course_id="template",
                source_type="template",
                source_doc_id=request.template_id,
                file_url=file_url,
                file_size=len(pdf_bytes),
                file_key=object_name,
                question_count=len(questions),
                difficulty=request.difficulty,
                status="completed",
                created_by=request.created_by,
                generation_params={
                    "question_count": request.question_count,
                    "question_types": request.question_types,
                    "difficulty": request.difficulty,
                    "include_answers": request.include_answers,
                    "template_id": request.template_id
                }
            )
            session.add(gh)
            await session.commit()

        return ResponseModel(
            code=200, message="作业生成成功",
            data={
                "homework_id": homework_id,
                "title": title,
                "course": tmpl.name,
                "file_url": file_url,
                "question_count": len(questions),
                "file_size": len(pdf_bytes)
            }
        )

    except Exception as e:
        import traceback
        logger.error(f"基于模板生成失败: {e}\n{traceback.format_exc()}")
        return ResponseModel(code=500, message=f"生成失败: {str(e)}", data=None)
