"""
靶向性增量练习生成服务 - 基于LLM的真实练习生成

本服务专注于为学生生成针对其薄弱点的个性化练习题，
目前支持的课程类型：
1. 计算机科学与技术专业导论
2. 面向对象程序设计（Java）
"""

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import datetime
import asyncio
import uuid
import json
import re
import random

from services.data.course.main import resolve_course_name as _resolve_course_name
from services.intelligence.exercise.recommendations import build_recommendations_for_student
from services.intelligence.exercise.personalization import (
    build_personalization_snapshot,
    extract_weak_point_names,
    merge_personalization_weak_points,
)
from services.intelligence.exercise.worksheet_builder import build_remedial_package
from services.intelligence.evaluate.main import list_mastery_predictions_for_student
from services.intelligence.learning_diagnosis.main import build_portrait_snapshot
from services.intelligence.teaching_loop.lite_rankers import apply_blueprint_score
from services.data.homework_review.review_result import serialize_review_record

router = APIRouter(prefix="/exercise", tags=["Exercise Generator"])

# SQLAlchemy
from sqlalchemy import Column, String, Integer, DateTime, Text, Float, JSON, case, func, select
from sqlalchemy.dialects.postgresql import UUID
from common.database.postgresql import Base, AsyncSessionLocal

# 导出 Exercise 模型供其他模块使用
__all__ = ["Exercise"]

# ============================================================
# LLM 模型配置（保留新平台快速熔断优化）
# ============================================================
FAST_EXERCISE_MODEL = "kimi-k2.5-flash"
FAST_EXERCISE_MAX_TOKENS = 768
FAST_EXERCISE_TIMEOUT_SECONDS = 8.0
FAST_EXERCISE_MODEL_UNAVAILABLE = False  # 全局熔断标志

# ============================================================
# 支持的课程类型配置
# ============================================================
SUPPORTED_COURSES = [
    "计算机科学与技术专业导论",
    "面向对象程序设计（Java）",
    "OOP-Java",
    "intro-cs",
]

# 课程对应的知识点配置
COURSE_KNOWLEDGE_POINTS = {
    "计算机科学与技术专业导论": {
        "课程特点": "大一新生专业入门课程，涉及计算机基础知识、程序设计概念、算法思维等",
        "知识点列表": [
            "计算机基础知识", "程序设计基础", "算法概念", "数据结构基础",
            "软件工程概念", "计算机网络基础", "数据库基础", "操作系统概念",
            "信息技术发展", "编程规范", "问题求解方法", "计算机历史",
            "二进制与编码", "算法复杂度", "流程图", "伪代码"
        ],
        "题目类型": ["选择题", "填空题", "简答题", "判断题"],
        "难度分布": {"easy": "基础概念题", "medium": "理解应用题", "hard": "综合分析题"}
    },
    "面向对象程序设计（Java）": {
        "课程特点": "Java语言面向对象编程核心概念和实践",
        "知识点列表": [
            "类与对象", "封装", "继承", "多态", "抽象类", "接口",
            "构造方法", "this关键字", "static关键字", "final关键字",
            "异常处理", "集合框架", "泛型", "IO流",
            "线程基础", "Swing GUI", "设计模式基础", "Java反射",
            "包与访问修饰符", "toString方法", "equals方法", "hashCode方法",
            "内部类", "lambda表达式", "Stream API", "注解",
            "JDBC数据库连接", "Java注解", "枚举类型", "可变参数"
        ],
        "题目类型": ["选择题", "编程题", "填空题", "简答题", "代码分析题"],
        "难度分布": {"easy": "基础语法题", "medium": "概念理解题", "hard": "综合设计题"}
    }
}


# ============================================================
# 练习题数据库模型
# ============================================================
class Exercise(Base):
    __tablename__ = "exercises"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    exercise_id = Column(String(100), unique=True, index=True)
    student_id = Column(String(100), index=True)
    course_name = Column(String(200), default="")   # 所属课程
    question = Column(Text, nullable=False)
    options = Column(JSON)
    answer = Column(Text)                           # Text：编程题答案可能超过50字符
    explanation = Column(Text)
    knowledge_points = Column(JSON)
    exercise_type = Column(String(50))
    difficulty = Column(String(20))
    is_submitted = Column(Integer, default=0)
    submitted_answer = Column(Text)                 # Text：同上
    is_correct = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
    submitted_at = Column(DateTime, nullable=True)
    generated_by = Column(String(20), default="llm")  # llm 或 template


# ============================================================
# Pydantic 请求模型
# ============================================================
class ExerciseGenerateRequest(BaseModel):
    student_id: str
    weak_points: List[str]          # 薄弱知识点ID列表
    difficulty: str = "medium"      # easy, medium, hard
    count: int = 5
    exercise_type: Optional[str] = None  # choice, blank, coding, short_answer
    course_name: Optional[str] = None   # 指定课程名称


class ExerciseGenerateRequestSimple(BaseModel):
    """简化版练习生成请求"""
    student_id: str
    knowledge_point_id: str = "Java基础"
    difficulty: str = "medium"
    count: int = 1
    course_name: Optional[str] = "面向对象程序设计（Java）"


class ExerciseWorksheetRequest(BaseModel):
    """补救练习包请求"""
    student_id: str
    count: int = 4
    course_name: Optional[str] = None


class ExerciseSubmit(BaseModel):
    student_id: str
    answer: str


# ============================================================
# 辅助函数
# ============================================================
async def get_review_results_for_student(student_id: str) -> List[Dict]:
    """获取学生的历史批改记录"""
    from sqlalchemy import select
    from services.data.homework_review.main import HomeworkReview

    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(HomeworkReview)
            .where(HomeworkReview.student_id == student_id)
            .order_by(HomeworkReview.created_at.desc())
            .limit(30)
        )
        records = result.scalars().all()

    return [serialize_review_record(record) for record in records]


async def get_exercise_history_summary(student_id: str, course_name: Optional[str] = None) -> Dict[str, Any]:
    filters = [Exercise.student_id == student_id]
    if course_name:
        filters.append(Exercise.course_name == course_name)

    async with AsyncSessionLocal() as session:
        totals_result = await session.execute(
            select(
                func.count(Exercise.id),
                func.coalesce(func.sum(case((Exercise.is_submitted == 1, 1), else_=0)), 0),
                func.coalesce(func.sum(case((Exercise.is_correct == 1, 1), else_=0)), 0),
                func.max(Exercise.created_at),
            ).where(*filters)
        )
        generated_total, submitted_total, correct_total, latest_generated_at = totals_result.one()

    return {
        "generated_total": int(generated_total or 0),
        "submitted_total": int(submitted_total or 0),
        "correct_total": int(correct_total or 0),
        "latest_generated_at": latest_generated_at.isoformat() if latest_generated_at else None,
    }


def infer_course_from_filename(filename: str) -> Optional[str]:
    """根据文件名推断课程类型"""
    filename_lower = filename.lower() if filename else ""

    if any(keyword in filename_lower for keyword in ["oop", "java", "面向对象", "oop_java"]):
        return "面向对象程序设计（Java）"

    if any(keyword in filename_lower for keyword in ["intro", "导论", "专业导论", "cs_intro", "计算机科学"]):
        return "计算机科学与技术专业导论"

    return None


def get_course_config(course_name: Optional[str]) -> Dict[str, Any]:
    """获取课程配置信息"""
    if not course_name:
        # 无课程名时返回通用空配置，不强制默认 Java
        return {"知识点列表": [], "题目类型": ["选择题"], "难度分布": {}}

    if course_name in COURSE_KNOWLEDGE_POINTS:
        return COURSE_KNOWLEDGE_POINTS[course_name]

    course_name_lower = course_name.lower()
    for course, config in COURSE_KNOWLEDGE_POINTS.items():
        if course_name_lower in course.lower() or any(
            kw in course_name_lower for kw in ["oop", "java", "intro", "导论"]
        ):
            return config

    return COURSE_KNOWLEDGE_POINTS.get(course_name, {"知识点列表": [], "题目类型": ["选择题"], "难度分布": {}})


def normalize_knowledge_point(kp: str, course_name: Optional[str] = None) -> str:
    """标准化知识点名称"""
    course = course_name or ""
    if kp in COURSE_KNOWLEDGE_POINTS.get(course, {}).get("知识点列表", []):
        return kp

    if course_name == "计算机科学与技术专业导论":
        mapping = {
            "循环": "循环控制", "for": "循环控制", "while": "循环控制",
            "条件": "条件判断", "if": "条件判断",
            "变量": "编程规范", "命名": "编程规范",
            "函数": "程序设计基础", "方法": "程序设计基础",
            "数组": "数据结构基础", "列表": "数据结构基础",
        }
    else:  # Java课程（默认）
        mapping = {
            "class": "类与对象", "object": "类与对象",
            "extends": "继承", "inheritance": "继承",
            "interface": "接口", "implements": "接口",
            "abstract": "抽象类",
            "polymorphism": "多态", "多态": "多态",
            "encapsulation": "封装", "封装": "封装",
            "exception": "异常处理", "try": "异常处理", "catch": "异常处理",
            "thread": "线程基础", "线程": "线程基础",
            "collection": "集合框架", "list": "集合框架", "map": "集合框架",
            "io": "IO流",
            "generic": "泛型", "泛型": "泛型",
            "lambda": "lambda表达式",
            "constructor": "构造方法", "构造": "构造方法",
            "this": "this关键字", "static": "static关键字",
            "final": "final关键字", "package": "包与访问修饰符",
            "private": "封装", "public": "封装", "protected": "封装",
        }

    kp_lower = kp.lower()
    for keyword, standard_kp in mapping.items():
        if keyword.lower() in kp_lower:
            return standard_kp

    return kp


def _validate_question_format(exercise_data: Dict) -> Dict:
    """
    校验并修复题目格式问题：
    1. 去除题干中的选项内容
    2. 修复"A. A. xxx"双字母问题
    3. 确保选项有效（非占位符）
    """
    if not exercise_data:
        return exercise_data

    placeholder_patterns = [
        r'^a{1,3}$', r'^b{1,3}$', r'^c{1,3}$', r'^d{1,3}$',
        r'^A{1,3}$', r'^B{1,3}$', r'^C{1,3}$', r'^D{1,3}$',
    ]

    def is_placeholder(text: str) -> bool:
        text = text.strip().upper()
        return any(re.match(p, text) for p in placeholder_patterns)

    def fix_option(option: str, prefix: str) -> str:
        option = option.strip()
        match = re.match(r'^([A-D])\.\s*(.+)$', option, re.IGNORECASE)
        if match:
            content = match.group(2).strip()
            if re.match(r'^[A-D]\.\s', content, re.IGNORECASE):
                content = re.sub(r'^[A-D]\.\s*', '', content, flags=re.IGNORECASE)
            return f"{prefix}. {content}"
        return option

    def clean_question(question_text: str) -> str:
        if not question_text:
            return question_text
        lines = question_text.split('\n')
        cleaned_lines = [
            line for line in lines
            if not re.match(r'^[A-D]\.\s', line.strip())
        ]
        question_text = '\n'.join(cleaned_lines)
        question_text = re.sub(r'^\s*[A-D]\.\s*[A-D]\.\s*', '', question_text)
        question_text = re.sub(r'\s+[A-D]\.\s*[A-D]\.\s*', ' ', question_text)
        question_text = re.sub(
            r'\s*[A-D]\.\s*[A-D]\.\s*[A-D]\.\s*[A-D]\.\s*(\S+\s*){0,3}\s*$',
            '', question_text
        )
        question_text = re.sub(r'\s+[A-D]\.\s*[A-D]\.\s*[A-Z][a-z]?\s*$', '', question_text)
        question_text = re.sub(r'\s+[A-D]\.\s*[A-D]\.\s*$', '', question_text)
        question_text = re.sub(r'[\s，。、.;;:,]+$', '', question_text)
        return question_text.strip()

    question = exercise_data.get("question", "")
    if question:
        exercise_data["question"] = clean_question(question)

    options = exercise_data.get("options", [])
    if isinstance(options, list):
        prefixes = ["A", "B", "C", "D"]
        fixed_options = []
        for i, opt in enumerate(options):
            if not isinstance(opt, str):
                opt = str(opt)
            if is_placeholder(opt):
                opt = f"{prefixes[i]}. 选项内容{i+1}"
            opt = fix_option(opt, prefixes[i])
            if not re.match(r'^[A-D]\.\s', opt, re.IGNORECASE):
                opt = f"{prefixes[i]}. {opt}"
            fixed_options.append(opt)
        exercise_data["options"] = fixed_options

    return exercise_data


# ============================================================
# LLM 练习生成（保留新平台 asyncio.wait_for 超时 + 熔断机制）
# ============================================================
async def generate_exercise_with_llm(
    knowledge_point: str,
    difficulty: str,
    exercise_type: str,
    course_name: Optional[str] = None
) -> Dict[str, Any]:
    """
    使用LLM生成个性化练习题（含课程上下文、难度评分、格式校验）
    """
    global FAST_EXERCISE_MODEL_UNAVAILABLE
    from common.integration.kimi import get_kimi_response

    # 熔断：模型不可用时直接降级
    if FAST_EXERCISE_MODEL_UNAVAILABLE:
        return get_template_exercise(knowledge_point, difficulty, exercise_type, course_name)

    # 获取课程配置
    course_config = get_course_config(course_name)
    difficulty_desc = course_config.get("难度分布", {}).get(difficulty, "中等难度题目")
    course_context = f"课程名称：{_resolve_course_name(course_name) if course_name else '通用'}\n"
    exercise_types_desc = "、".join(course_config.get("题目类型", ["选择题"]))

    if difficulty == "easy":
        difficulty_requirement = "题目应考察基础概念和简单应用，学生能直接回忆相关知识点即可作答"
        bloom_level = "记忆/理解"
    elif difficulty == "medium":
        difficulty_requirement = "题目应考察理解与应用，需要学生进行分析、计算或简单应用"
        bloom_level = "应用/分析"
    else:
        difficulty_requirement = "题目应考察综合分析与设计，需要学生进行复杂推理、代码设计或问题解决"
        bloom_level = "评价/创造"

    prompt = f"""你是一位专业的编程教师，请根据以下信息生成一道高质量的练习题。

{course_context}知识点：{knowledge_point}
难度级别：{difficulty} - {difficulty_desc}
Bloom认知层次：{bloom_level}
题目类型：{exercise_type}
可选题型：{exercise_types_desc}

请严格按照以下JSON格式返回，不要包含任何其他内容：
{{
    "question": "题目内容（注意：题干中不要出现选项A/B/C/D，只描述问题即可）",
    "options": ["A. 选项内容", "B. 选项内容", "C. 选项内容", "D. 选项内容"],
    "answer": "正确答案（A/B/C/D 或具体答案内容）",
    "explanation": "详细解析，说明为什么选择这个答案",
    "knowledge_points": ["相关知识点1", "相关知识点2"],
    "difficulty": "{difficulty}",
    "bloom_level": "{bloom_level}"
}}

重要约束：
1. 【关键】题干中不能包含选项A/B/C/D，只描述问题本身
2. 每个选项必须是完整的、有实质内容的句子
3. 选项不能使用占位符（如aa/bb/cc/dd）或无意义内容
4. 选择题的选项应具有迷惑性但不能有歧义
5. 编程题需要包含清晰的输入输出要求和示例
6. 解析应详细解释解题思路和相关概念
7. 答案必须准确且唯一
8. 确保题目适合{difficulty_requirement}"""

    system_prompt = """你是一个专业的教育AI助手，擅长生成高质量的编程和计算机基础练习题。
请严格按照JSON格式返回，不要包含任何解释或额外内容。
确保生成的题目专业、准确、有教学价值。"""

    try:
        result = await asyncio.wait_for(
            get_kimi_response(
                prompt=prompt,
                system_prompt=system_prompt,
                model=FAST_EXERCISE_MODEL,
                max_tokens=FAST_EXERCISE_MAX_TOKENS,
                temperature=1.0,
                top_p=0.95,
            ),
            timeout=FAST_EXERCISE_TIMEOUT_SECONDS,
        )

        # 熔断检测 — 直接进入三级降级
        if isinstance(result, str) and (
            "Not found the model" in result
            or "Permission denied" in result
            or "API error: 404" in result
        ):
            FAST_EXERCISE_MODEL_UNAVAILABLE = True
            pdf_ex = await get_pdf_template_exercise(knowledge_point, difficulty, exercise_type, course_name)
            return pdf_ex if pdf_ex else get_template_exercise(knowledge_point, difficulty, exercise_type, course_name)

        # 提取 JSON
        if result.startswith("```json"):
            result = result.split("```json")[1].split("```")[0].strip()
        elif result.startswith("```"):
            result = result.split("```")[1].split("```")[0].strip()

        exercise_data = json.loads(result)

        # 格式校验与修复
        exercise_data = _validate_question_format(exercise_data)

        if not exercise_data.get("question"):
            raise ValueError("LLM返回格式错误：缺少question字段")

        # CLRSA 难度评分
        from services.intelligence.exercise.difficulty_scorer import (
            get_difficulty_scorer,
            COURSE_WEIGHT_PRESETS
        )
        weights = COURSE_WEIGHT_PRESETS.get(course_name) if course_name else None
        scorer = get_difficulty_scorer(weights)
        score = scorer.evaluate(
            question_text=exercise_data.get("question", ""),
            options=exercise_data.get("options"),
            question_type=exercise_type,
            course_type=course_name
        )

        difficulty_result = {
            "level": score.level,
            "total_score": score.total_score,
            "dimensions": {
                "C_concept":   {"score": score.concept_score,   "raw": score.concept_raw},
                "L_length":    {"score": score.length_score,    "raw": score.length_raw},
                "R_reasoning": {"score": score.reasoning_score, "raw": score.reasoning_raw},
                "S_structure": {"score": score.structure_score, "raw": score.structure_raw},
                "A_ambiguity": {"score": score.ambiguity_score, "raw": score.ambiguity_raw},
            },
            "level_description": scorer.get_level_description(score.level),
            "details": score.details,
            "weights_used": weights or COURSE_WEIGHT_PRESETS.get("面向对象程序设计（Java）", {}),
        }

        return {
            "question": exercise_data.get("question", ""),
            "options": exercise_data.get("options"),
            "answer": exercise_data.get("answer", ""),
            "explanation": exercise_data.get("explanation", ""),
            "knowledge_points": exercise_data.get("knowledge_points", [knowledge_point]),
            "difficulty": exercise_data.get("difficulty", difficulty),
            "bloom_level": exercise_data.get("bloom_level", bloom_level),
            "difficulty_score": difficulty_result,
            "generated_by": "llm",
        }

    except (asyncio.TimeoutError, json.JSONDecodeError):
        pdf_ex = await get_pdf_template_exercise(knowledge_point, difficulty, exercise_type, course_name)
        return pdf_ex if pdf_ex else get_template_exercise(knowledge_point, difficulty, exercise_type, course_name)
    except Exception:
        pdf_ex = await get_pdf_template_exercise(knowledge_point, difficulty, exercise_type, course_name)
        return pdf_ex if pdf_ex else get_template_exercise(knowledge_point, difficulty, exercise_type, course_name)


# ============================================================
# PDF 模板题库兜底（第二级：优先于硬编码模板）
# ============================================================
async def get_pdf_template_exercise(
    knowledge_point: str,
    difficulty: str,
    exercise_type: str,
    course_name: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    """
    从教师上传并已解析的 PDF 模板中按知识点匹配抽题。
    匹配逻辑：template_structure.knowledge_points 或 knowledge_domains 含有目标知识点（模糊匹配）。
    返回 None 表示无匹配，调用方应继续降级到硬编码模板。
    """
    try:
        from sqlalchemy import select
        from services.intelligence.homework_gen.main import PDFTemplate

        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(PDFTemplate).where(PDFTemplate.status == "completed")
            )
            templates = result.scalars().all()

        if not templates:
            return None

        kp = normalize_knowledge_point(knowledge_point, course_name)
        candidates: List[Dict[str, Any]] = []

        for tmpl in templates:
            structure = tmpl.template_structure or {}
            # 支持两种字段名（兼容旧格式）
            kp_list = structure.get("knowledge_points", structure.get("knowledge_domains", []))
            # 模糊匹配：知识点互相包含即命中
            matched = any(
                kp in kp_item or kp_item in kp or kp_item == kp
                for kp_item in kp_list
            )
            if not matched:
                continue

            questions = structure.get("questions", [])
            for q in questions:
                q_type = q.get("type", "choice")
                # 题型匹配：精确 > 同大类（短答/填空视为同类）
                type_ok = (
                    q_type == exercise_type
                    or (exercise_type == "blank" and q_type in ("blank", "short_answer"))
                    or (exercise_type == "short_answer" and q_type in ("blank", "short_answer"))
                )
                if not type_ok:
                    continue

                # 难度匹配（若模板题有难度标注则过滤，否则不限）
                q_diff = q.get("difficulty", "")
                if q_diff and q_diff != difficulty:
                    continue

                candidates.append({
                    "question":      q.get("question", ""),
                    "type":          q_type,
                    "options":       q.get("options"),
                    "answer":        q.get("answer", ""),
                    "explanation":   q.get("explanation", f"来源模板：{tmpl.name}"),
                    "knowledge_point": q.get("knowledge_point", kp),
                    "difficulty":    q.get("difficulty", difficulty),
                    "source_template": tmpl.name,
                    "template_id":   tmpl.template_id,
                })

        if not candidates:
            # 放宽难度限制再试一次
            for tmpl in templates:
                structure = tmpl.template_structure or {}
                kp_list = structure.get("knowledge_points", structure.get("knowledge_domains", []))
                if not any(kp in k or k in kp for k in kp_list):
                    continue
                for q in structure.get("questions", []):
                    if q.get("type", "choice") == exercise_type or exercise_type == "choice":
                        candidates.append({
                            "question":      q.get("question", ""),
                            "type":          q.get("type", "choice"),
                            "options":       q.get("options"),
                            "answer":        q.get("answer", ""),
                            "explanation":   q.get("explanation", f"来源模板：{tmpl.name}"),
                            "knowledge_point": q.get("knowledge_point", kp),
                            "difficulty":    difficulty,
                            "source_template": tmpl.name,
                            "template_id":   tmpl.template_id,
                        })

        if not candidates:
            return None

        chosen = random.choice(candidates)
        return {
            "question":        chosen["question"],
            "options":         chosen["options"],
            "answer":          chosen["answer"],
            "explanation":     chosen["explanation"],
            "knowledge_points": [chosen["knowledge_point"]],
            "difficulty":      chosen["difficulty"],
            "generated_by":    "pdf_template",
            "source_template": chosen["source_template"],
            "template_id":     chosen["template_id"],
        }

    except Exception as e:
        # 任何异常都静默处理，继续降级
        return None


# ============================================================
# 模板兜底（双课程完整模板库）
# ============================================================
def get_template_exercise(
    knowledge_point: str,
    difficulty: str,
    exercise_type: str,
    course_name: Optional[str] = None
) -> Dict[str, Any]:
    """使用模板生成练习题（LLM 失败时的兜底方案）"""
    kp = normalize_knowledge_point(knowledge_point, course_name)
    # 按实际传入的课程名选模板，不用默认 Java 覆盖导论课
    templates = _get_templates_for_knowledge_point(kp, course_name or "")
    template_list = templates.get(exercise_type, templates.get("choice", []))
    if not template_list:
        template_list = list(templates.values())[0] if templates else []

    template = random.choice(template_list) if template_list else {
        "question": f"关于{kp}，下列说法正确的是？",
        "options": [
            f"A. {kp}是最重要的概念",
            f"B. {kp}需要深入理解",
            f"C. {kp}在实际应用中很广泛",
            "D. 以上都是"
        ],
        "answer": "D",
        "explanation": f"{kp}是编程中的重要概念，需要深入理解并灵活应用。"
    }

    def _replace(s: str) -> str:
        return s.replace("{knowledge_point}", kp) if isinstance(s, str) else s

    raw_options = template.get("options") or []
    return {
        "question":         _replace(template.get("question", f"关于{kp}，下列说法正确的是？")),
        "options":          [_replace(opt) for opt in raw_options],
        "answer":           template.get("answer", "D"),
        "explanation":      _replace(template.get("explanation", f"{kp}是相关的重要概念。")),
        "knowledge_points": [kp],
        "difficulty":       difficulty,
        "generated_by":     "template",
    }


def _get_templates_for_knowledge_point(kp: str, course_name: str) -> Dict[str, List[Dict]]:
    """根据知识点获取对应的题目模板"""

    java_templates = {
        "类与对象": {
            "choice": [
                {
                    "question": "下列关于类和对象的说法，错误的是：",
                    "options": [
                        "A. 类是对象的抽象，对象是类的实例",
                        "B. 类是一组具有相同属性和行为的对象的集合",
                        "C. 一个类只能创建一个对象",
                        "D. 类是Java程序的基本组成单位"
                    ],
                    "answer": "C",
                    "explanation": "一个类可以创建多个对象，这些对象都是该类的实例。"
                },
                {
                    "question": "在Java中，以下哪个关键字用于定义类？",
                    "options": ["A. interface", "B. class", "C. extends", "D. implements"],
                    "answer": "B",
                    "explanation": "class关键字用于定义类，interface用于定义接口。"
                }
            ],
            "coding": [
                {
                    "question": "编写一个Person类，包含姓名（name）和年龄（age）属性，以及构造方法和getter/setter方法。",
                    "answer": "public class Person {\n    private String name;\n    private int age;\n\n    public Person(String name, int age) {\n        this.name = name;\n        this.age = age;\n    }\n\n    public String getName() { return name; }\n    public void setName(String name) { this.name = name; }\n    public int getAge() { return age; }\n    public void setAge(int age) { this.age = age; }\n}",
                    "explanation": "类应包含私有属性、构造方法、getter和setter方法。"
                }
            ]
        },
        "继承": {
            "choice": [
                {
                    "question": "下列关于Java继承的说法，正确的是：",
                    "options": [
                        "A. 子类可以继承父类的所有非private属性和方法",
                        "B. Java支持多重继承",
                        "C. private成员不能被子类访问",
                        "D. 构造方法可以被继承"
                    ],
                    "answer": "C",
                    "explanation": "private成员不能被子类直接访问，构造方法不能被继承，Java不支持多重继承（类）。"
                },
                {
                    "question": "在Java中，使用哪个关键字实现继承？",
                    "options": ["A. implements", "B. extends", "C. inherits", "D. import"],
                    "answer": "B",
                    "explanation": "extends关键字用于实现类的继承。"
                }
            ]
        },
        "多态": {
            "choice": [
                {
                    "question": "Java中实现多态的主要方式不包括：",
                    "options": ["A. 方法重载", "B. 方法重写", "C. 向上转型", "D. 构造方法重载"],
                    "answer": "D",
                    "explanation": "多态主要通过方法重载（编译时多态）和方法重写（运行时多态）实现。"
                },
                {
                    "question": "下列关于向上转型的说法，正确的是：",
                    "options": [
                        "A. 向上转型是安全的，不需要强制类型转换",
                        "B. 向上转型会丢失子类特有的属性和方法",
                        "C. 向上转型后不能调用子类特有的方法",
                        "D. 以上都正确"
                    ],
                    "answer": "D",
                    "explanation": "向上转型将子类对象赋值给父类引用，安全且自动进行，但会丢失子类特有的属性和方法。"
                }
            ]
        },
        "封装": {
            "choice": [
                {
                    "question": "下列关于封装的说法，错误的是：",
                    "options": [
                        "A. 封装可以提高程序的安全性",
                        "B. 封装可以隐藏实现细节",
                        "C. private修饰的属性可以直接被外部访问",
                        "D. 封装通过访问修饰符实现"
                    ],
                    "answer": "C",
                    "explanation": "private修饰的属性不能直接被外部访问，需要通过public方法访问。"
                },
                {
                    "question": "在Java中，哪个访问修饰符表示只能在本类中访问？",
                    "options": ["A. public", "B. protected", "C. default", "D. private"],
                    "answer": "D",
                    "explanation": "private访问修饰符限制成员只能在当前类中访问。"
                }
            ]
        },
        "接口": {
            "choice": [
                {
                    "question": "下列关于接口的说法，正确的是：",
                    "options": [
                        "A. 接口不能包含具体方法实现（Java 7及以前）",
                        "B. 类可以实现多个接口",
                        "C. 接口使用class关键字定义",
                        "D. 接口中的成员变量必须是private"
                    ],
                    "answer": "B",
                    "explanation": "类可以实现多个接口（implements），接口使用interface关键字定义，成员变量默认public static final。"
                },
                {
                    "question": "Java 8之后，接口可以包含：",
                    "options": ["A. 抽象方法", "B. 默认方法", "C. 静态方法", "D. 以上都可以"],
                    "answer": "D",
                    "explanation": "Java 8开始，接口可以包含抽象方法、默认方法（default）和静态方法。"
                }
            ]
        },
        "异常处理": {
            "choice": [
                {
                    "question": "下列关于异常处理的说法，错误的是：",
                    "options": [
                        "A. try块必须与catch块或finally块配合使用",
                        "B. 多个catch块时，子类异常应放在父类异常之前",
                        "C. finally块在任何情况下都会执行",
                        "D. throws关键字用于声明方法可能抛出的异常"
                    ],
                    "answer": "C",
                    "explanation": "finally块不一定会执行，例如在finally之前调用System.exit()或虚拟机崩溃时。"
                },
                {
                    "question": "下列哪个是RuntimeException的子类？",
                    "options": ["A. IOException", "B. SQLException", "C. NullPointerException", "D. ClassNotFoundException"],
                    "answer": "C",
                    "explanation": "NullPointerException是RuntimeException的子类，属于未检查异常。"
                }
            ]
        },
        "集合框架": {
            "choice": [
                {
                    "question": "下列关于ArrayList和LinkedList的说法，正确的是：",
                    "options": [
                        "A. ArrayList的插入和删除效率一定比LinkedList高",
                        "B. LinkedList实现了List接口",
                        "C. ArrayList基于数组实现，随机访问效率高",
                        "D. 以上都正确"
                    ],
                    "answer": "C",
                    "explanation": "ArrayList基于动态数组实现，随机访问效率高；LinkedList基于链表实现，插入删除效率高。"
                },
                {
                    "question": "Map接口的常用实现类不包括：",
                    "options": ["A. HashMap", "B. TreeMap", "C. ArrayList", "D. LinkedHashMap"],
                    "answer": "C",
                    "explanation": "ArrayList是List接口的实现类，不是Map接口的实现类。"
                }
            ]
        },
        "default": {
            "choice": [
                {
                    "question": f"关于{{knowledge_point}}，下列说法正确的是：",
                    "options": [
                        f"A. {{knowledge_point}}是最重要的概念",
                        f"B. {{knowledge_point}}需要深入理解",
                        f"C. {{knowledge_point}}在实际应用中很广泛",
                        f"D. 以上都正确"
                    ],
                    "answer": "D",
                    "explanation": f"{{knowledge_point}}是编程中的重要概念，需要深入理解并灵活应用。"
                },
                {
                    "question": f"下列关于{{knowledge_point}}的说法，错误的是：",
                    "options": [
                        f"A. {{knowledge_point}}有多种实现方式",
                        f"B. {{knowledge_point}}只能用于特定场景",
                        f"C. {{knowledge_point}}需要大量实践",
                        f"D. {{knowledge_point}}是基础技能"
                    ],
                    "answer": "B",
                    "explanation": f"{{knowledge_point}}是通用技能，可以应用于多种场景。"
                }
            ],
            "blank": [
                {
                    "question": f"请回答：{{knowledge_point}}的英文单词是___",
                    "answer": "{knowledge_point}",
                    "explanation": f"{{knowledge_point}}是编程中的基础概念。"
                }
            ],
            "coding": [
                {
                    "question": f"请编写代码实现：创建一个{{knowledge_point}}并输出结果",
                    "answer": "# 参考答案\nresult = None\nprint(result)",
                    "explanation": f"实现{{knowledge_point}}需要理解其基本原理。"
                }
            ]
        }
    }

    intro_templates = {
        "程序设计基础": {
            "choice": [
                {
                    "question": "下列关于程序设计的说法，正确的是：",
                    "options": [
                        "A. 程序设计只需要掌握语法",
                        "B. 算法是程序设计的核心",
                        "C. 程序设计不需要逻辑思维",
                        "D. 程序设计只能用于科学计算"
                    ],
                    "answer": "B",
                    "explanation": "算法是程序设计的核心，决定了程序的效率和正确性。"
                }
            ]
        },
        "算法概念": {
            "choice": [
                {
                    "question": "下列关于算法的说法，错误的是：",
                    "options": [
                        "A. 算法必须有输入和输出",
                        "B. 算法的每一步都必须明确",
                        "C. 算法必须在有限步骤内完成",
                        "D. 同一个问题只能有一种算法"
                    ],
                    "answer": "D",
                    "explanation": "同一个问题可以有多种不同的算法来解决。"
                }
            ]
        },
        "计算机基础知识": {
            "choice": [
                {
                    "question": "下列关于二进制的说法，错误的是：",
                    "options": [
                        "A. 计算机内部使用二进制表示数据",
                        "B. 二进制只有0和1两种数字",
                        "C. 十进制数10对应二进制数1010",
                        "D. 二进制加法规则与十进制相同"
                    ],
                    "answer": "D",
                    "explanation": "二进制加法规则：0+0=0，0+1=1，1+0=1，1+1=10（进位），与十进制不同。"
                }
            ]
        },
        "default": {
            "choice": [
                {
                    "question": f"关于{{knowledge_point}}，下列说法正确的是：",
                    "options": [
                        f"A. {{knowledge_point}}是最重要的概念",
                        f"B. {{knowledge_point}}需要深入理解",
                        f"C. {{knowledge_point}}在实际应用中很广泛",
                        f"D. 以上都正确"
                    ],
                    "answer": "D",
                    "explanation": f"{{knowledge_point}}是计算机科学中的重要概念。"
                }
            ]
        }
    }

    # 按课程选择模板库
    if "导论" in course_name or "intro" in course_name.lower():
        templates = intro_templates
    else:
        templates = java_templates

    # 精确匹配
    for key, template in templates.items():
        if key != "default" and key in kp:
            return template

    return templates.get("default", {"choice": []})


# ============================================================
# API 路由
# ============================================================
@router.post("/generate")
async def generate_exercises(request: ExerciseGenerateRequest):
    """
    基于薄弱点生成个性化练习 - LLM真实生成（asyncio.gather 并发）
    """
    course_name = _resolve_course_name(request.course_name) if request.course_name else ""

    mastery_predictions = await list_mastery_predictions_for_student(request.student_id, limit=20)
    history_summary = await get_exercise_history_summary(request.student_id, course_name)
    personalization = build_personalization_snapshot(
        student_id=request.student_id,
        course_name=course_name,
        weak_points=[{"knowledge_point": kp} for kp in request.weak_points],
        mastery_predictions=mastery_predictions,
        history_summary=history_summary,
        requested_difficulty=request.difficulty,
    )
    effective_difficulty = personalization.get("adaptive_difficulty") or request.difficulty
    target_weak_points = personalization.get("weak_points") or extract_weak_point_names(request.weak_points)

    if not request.exercise_type:
        exercise_types = ["choice", "blank", "coding"]
    else:
        exercise_types = [request.exercise_type]

    async def build_exercise(index: int) -> Dict:
        kp = request.weak_points[index % len(request.weak_points)]
        ex_type = exercise_types[index % len(exercise_types)]
        normalized_kp = normalize_knowledge_point(kp, course_name)

        try:
            exercise = await generate_exercise_with_llm(
                knowledge_point=normalized_kp,
                difficulty=effective_difficulty,
                exercise_type=ex_type,
                course_name=course_name
            )
        except Exception:
            exercise = get_template_exercise(normalized_kp, effective_difficulty, ex_type, course_name)

        exercise_id = f"ex_{datetime.now().timestamp()}_{index}"
        exercise["exercise_id"] = exercise_id
        exercise["type"] = ex_type
        exercise["course_name"] = course_name
        exercise["created_at"] = datetime.now().isoformat()
        return exercise

    # 并发生成所有题目
    exercises = list(await asyncio.gather(*(build_exercise(i) for i in range(request.count))))

    # 批量写库
    async with AsyncSessionLocal() as session:
        for exercise in exercises:
            ex = Exercise(
                exercise_id=exercise["exercise_id"],
                student_id=request.student_id,
                course_name=course_name,
                question=exercise.get("question", ""),
                options=exercise.get("options"),
                answer=exercise.get("answer"),
                explanation=exercise.get("explanation"),
                knowledge_points=exercise.get("knowledge_points"),
                exercise_type=exercise.get("type"),
                difficulty=effective_difficulty,
                generated_by=exercise.get("generated_by", "llm"),
                created_at=datetime.utcnow()
            )
            session.add(ex)
        await session.commit()

    return {
        "code": 200,
        "message": "success",
        "data": {
            "student_id": request.student_id,
            "course_name": course_name,
            "weak_points": target_weak_points,
            "weak_point_details": personalization.get("weak_point_details", []),
            "exercises": exercises,
            "total": len(exercises),
            "generated_by": "llm" if any(e.get("generated_by") == "llm" for e in exercises) else "template",
            "personalization": personalization,
            "difficulty": effective_difficulty,
        }
    }


@router.get("/recommendations/{student_id}")
async def get_recommendations(student_id: str, course_name: Optional[str] = Query(None)):
    """基于薄弱点为学生提供推荐练习"""
    reviews = await get_review_results_for_student(student_id)
    resolved_course = _resolve_course_name(course_name) if course_name else ""
    diagnosis = build_portrait_snapshot(student_id, reviews, resolved_course)
    mastery_predictions = await list_mastery_predictions_for_student(student_id, max_mastery=0.75, limit=10)
    weak_points = merge_personalization_weak_points(
        review_weak_points=diagnosis.get("weak_points", []),
        mastery_predictions=mastery_predictions,
        limit=5,
    )
    if not weak_points:
        course_config = get_course_config(resolved_course)
        default_points = course_config.get("知识点列表") or []
        weak_points = [{"knowledge_point": name} for name in default_points[:5]]

    history_summary = await get_exercise_history_summary(student_id, resolved_course)
    personalization = build_personalization_snapshot(
        student_id=student_id,
        course_name=resolved_course,
        weak_points=weak_points,
        mastery_predictions=mastery_predictions,
        history_summary=history_summary,
    )
    recommendations = build_recommendations_for_student(student_id, weak_points, resolved_course)

    return {
        "code": 200,
        "message": "success",
        "data": {
            "student_id": student_id,
            "course_name": resolved_course,
            "weak_points": extract_weak_point_names(weak_points),
            "weak_point_details": weak_points,
            "recommendations": recommendations,
            "personalization": personalization,
        }
    }


@router.post("/worksheet")
async def generate_remedial_worksheet(request: ExerciseWorksheetRequest):
    """
    为单个学生生成补救练习包（含 LLM 真实生成 + 蓝图评分）
    """
    course_name = _resolve_course_name(request.course_name) if request.course_name else ""
    reviews = await get_review_results_for_student(request.student_id)
    diagnosis = build_portrait_snapshot(request.student_id, reviews, course_name)
    weak_points = diagnosis.get("weak_points", [])
    if not weak_points:
        weak_points = await list_mastery_predictions_for_student(request.student_id, max_mastery=0.75, limit=6)

    if not weak_points:
        return {
            "code": 200,
            "message": "success",
            "data": build_remedial_package(request.student_id, [], [], course_name),
        }

    exercises = []
    for index in range(request.count):
        weak_point = weak_points[index % len(weak_points)]
        kp = weak_point.get("knowledge_point", "基础概念")
        normalized_kp = normalize_knowledge_point(kp, course_name)

        # 按知识点类型决定题型
        if any(k in normalized_kp for k in ["类", "对象", "继承", "多态"]):
            exercise_type = "coding"
        else:
            exercise_type = "choice"

        # 按错误频率决定难度
        difficulty = "medium"
        if weak_point.get("issue_count", 1) > 2:
            difficulty = "easy"
        elif weak_point.get("mastery_gap", 0.3) > 0.5:
            difficulty = "hard"

        try:
            exercise = await generate_exercise_with_llm(
                knowledge_point=normalized_kp,
                difficulty=difficulty,
                exercise_type=exercise_type,
                course_name=course_name
            )
        except Exception:
            exercise = get_template_exercise(normalized_kp, difficulty, exercise_type, course_name)

        blueprint = apply_blueprint_score({
            "knowledge_point": normalized_kp,
            "bloom_level": "apply" if weak_point.get("issue_count", 1) > 1 else "understand",
            "difficulty": difficulty,
            "exercise_type": exercise_type,
            "evidence_source": weak_point.get("latest_source", "近期批改问题"),
        })

        exercise["exercise_id"] = f"pkg_ex_{datetime.now().timestamp()}_{index}"
        exercise["knowledge_point"] = normalized_kp
        exercise["course_name"] = course_name
        exercise["type"] = exercise_type
        exercise["question_blueprint"] = blueprint
        exercise["blueprint_score"] = blueprint["blueprint_score"]
        exercise["recommended_generation_mode"] = blueprint["recommended_generation_mode"]
        exercises.append(exercise)

    return {
        "code": 200,
        "message": "success",
        "data": build_remedial_package(request.student_id, weak_points, exercises, course_name),
    }


@router.post("/generate/simple")
async def generate_exercises_simple(request: ExerciseGenerateRequestSimple):
    """简化版练习生成（纯模板，适合快速预览）"""
    weak_points = [request.knowledge_point_id]
    course_name = _resolve_course_name(request.course_name) if request.course_name else ""
    exercises = []

    for i in range(request.count):
        kp = weak_points[i % len(weak_points)]
        normalized_kp = normalize_knowledge_point(kp, course_name)
        exercise = get_template_exercise(normalized_kp, request.difficulty, "choice", course_name)

        exercise_id = f"ex_{datetime.now().timestamp()}_{i}"
        exercise["exercise_id"] = exercise_id
        exercise["type"] = "choice"
        exercise["course_name"] = course_name
        exercise["created_at"] = datetime.now().isoformat()

        async with AsyncSessionLocal() as session:
            ex = Exercise(
                exercise_id=exercise_id,
                student_id=request.student_id,
                course_name=course_name,
                question=exercise.get("question", ""),
                options=exercise.get("options"),
                answer=exercise.get("answer"),
                explanation=exercise.get("explanation"),
                knowledge_points=exercise.get("knowledge_points"),
                exercise_type="choice",
                difficulty=request.difficulty,
                generated_by="template",
                created_at=datetime.utcnow()
            )
            session.add(ex)
            await session.commit()

        exercises.append(exercise)

    return {
        "code": 200,
        "message": "success",
        "data": {
            "student_id": request.student_id,
            "course_name": course_name,
            "exercises": exercises,
            "total": len(exercises),
            "generated_by": "template"
        }
    }


@router.post("/{exercise_id}/submit")
async def submit_exercise(exercise_id: str, submit: ExerciseSubmit):
    """提交练习答案 - 真实判断"""
    exercise = None
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select
        result = await session.execute(
            select(Exercise).where(Exercise.exercise_id == exercise_id)
        )
        ex = result.scalar_one_or_none()
        if ex:
            exercise = {
                "question": ex.question,
                "options": ex.options,
                "answer": ex.answer,
                "explanation": ex.explanation,
                "knowledge_points": ex.knowledge_points,
                "exercise_type": ex.exercise_type,
                "difficulty": ex.difficulty,
                "course_name": ex.course_name,
            }

    if not exercise:
        raise HTTPException(status_code=404, detail="练习题不存在")

    correct_answer = exercise.get("answer", "").strip().upper()
    submitted_answer_text = submit.answer.strip().upper()
    is_correct = (
        correct_answer == submitted_answer_text
        or submit.answer in correct_answer
        or correct_answer in submit.answer
    )
    mastery_change = 0.05 if is_correct else -0.02

    async with AsyncSessionLocal() as session:
        from sqlalchemy import update
        await session.execute(
            update(Exercise)
            .where(Exercise.exercise_id == exercise_id)
            .values(
                is_submitted=1,
                submitted_answer=submit.answer,
                is_correct=1 if is_correct else 0,
                submitted_at=datetime.utcnow()
            )
        )
        await session.commit()

    # 练习作答结果回写 IRT 掌握度模型
    try:
        from services.intelligence.evaluate.main import apply_mastery_signals
        import json as _json
        kp_names = exercise.get("knowledge_points") or []
        if isinstance(kp_names, str):
            try:
                kp_names = _json.loads(kp_names)
            except Exception:
                kp_names = [kp_names]
        if kp_names and submit.student_id:
            target_score = 0.85 if is_correct else 0.35
            signals = [
                {
                    "knowledge_point": kp,
                    "knowledge_point_id": kp,
                    "target_score_ratio": target_score,
                    "confidence": 0.6,
                }
                for kp in kp_names
                if kp and isinstance(kp, str)
            ]
            if signals:
                await apply_mastery_signals(
                    student_id=submit.student_id,
                    signals=signals,
                    source_type="exercise_submit",
                    source_id=exercise_id,
                    course_id=_resolve_course_name(exercise.get("course_name") or ""),
                )
    except Exception:
        pass

    # 用真实答题数据写入图谱叠加层（1次答题 = 1次 attempt，真实对错）
    try:
        from services.knowledge.graphiti.personal import _upsert_overlay
        import json as _json2
        kp_list = exercise.get("knowledge_points") or []
        if isinstance(kp_list, str):
            try:
                kp_list = _json2.loads(kp_list)
            except Exception:
                kp_list = [kp_list]
        if kp_list and submit.student_id:
            for kp in kp_list:
                if kp and isinstance(kp, str):
                    await _upsert_overlay(
                        student_id=submit.student_id,
                        node_id=kp,
                        is_correct=is_correct,           # 真实对错
                        score_ratio=1.0 if is_correct else 0.0,  # 真实得分
                    )
    except Exception:
        pass

    return {
        "code": 200,
        "message": "success",
        "data": {
            "exercise_id": exercise_id,
            "student_id": submit.student_id,
            "course_name": exercise.get("course_name"),
            "submitted_answer": submit.answer,
            "correct": is_correct,
            "correct_answer": exercise.get("answer"),
            "explanation": exercise.get("explanation"),
            "knowledge_points": exercise.get("knowledge_points"),
            "mastery_change": mastery_change,
        }
    }


@router.get("/recommend/{student_id}")
async def recommend_exercises(student_id: str, course_name: Optional[str] = Query(None)):
    """推荐练习 - 基于学习规律与薄弱点"""
    reviews = await get_review_results_for_student(student_id)
    resolved_course = _resolve_course_name(course_name) if course_name else ""
    diagnosis = build_portrait_snapshot(student_id, reviews, resolved_course)
    weak_points_data = diagnosis.get("weak_points", [])

    if weak_points_data:
        recommended_kps = [wp.get("knowledge_point") for wp in weak_points_data[:5]]
    else:
        # 按课程默认推荐入门知识点
        course_config = get_course_config(resolved_course)
        recommended_kps = course_config.get("知识点列表", [])[:5]

    return {
        "code": 200,
        "message": "success",
        "data": {
            "student_id": student_id,
            "course_name": resolved_course,
            "weak_points": recommended_kps,
            "recommendations": [
                {
                    "exercise_id": f"ex_rec_{i}",
                    "knowledge_point": kp,
                    "reason": f"根据薄弱点{kp}推荐",
                    "priority": "high" if i < 2 else "medium"
                }
                for i, kp in enumerate(recommended_kps)
            ],
            "best_time": "今天下午14:00-16:00是最佳学习时段"
        }
    }


# ============================================================
# 答题历史接口
# ============================================================

@router.get("/history/{student_id}/stats")
async def get_exercise_history_stats(student_id: str, course_name: Optional[str] = Query(None)):
    """答题历史统计：总答题数、正确数、正确率、薄弱知识点"""
    filters = [Exercise.student_id == student_id, Exercise.is_submitted == 1]
    if course_name:
        filters.append(Exercise.course_name == course_name)

    async with AsyncSessionLocal() as session:
        totals = await session.execute(
            select(
                func.count(Exercise.id),
                func.coalesce(func.sum(case((Exercise.is_correct == 1, 1), else_=0)), 0),
            ).where(*filters)
        )
        submitted_total, correct_total = totals.one()

        # 获取各知识点错误次数（找出薄弱点）
        wrong_rows = await session.execute(
            select(Exercise.knowledge_points)
            .where(*filters, Exercise.is_correct == 0)
            .order_by(Exercise.submitted_at.desc())
            .limit(200)
        )
        kp_wrong_count: dict = {}
        for (kps,) in wrong_rows:
            try:
                names = json.loads(kps) if isinstance(kps, str) else (kps or [])
            except Exception:
                names = []
            for name in names:
                if name:
                    kp_wrong_count[name] = kp_wrong_count.get(name, 0) + 1

        weak_kps = sorted(kp_wrong_count, key=lambda k: -kp_wrong_count[k])[:5]

    submitted_total = int(submitted_total or 0)
    correct_total   = int(correct_total or 0)
    wrong_total     = submitted_total - correct_total
    accuracy        = round(correct_total / submitted_total, 4) if submitted_total else 0.0

    return {
        "code": 200,
        "message": "success",
        "data": {
            "student_id": student_id,
            "submitted_total": submitted_total,
            "correct_total": correct_total,
            "wrong_total": wrong_total,
            "accuracy_rate": accuracy,
            "weak_knowledge_points": weak_kps,
        }
    }


@router.get("/history/{student_id}")
async def get_exercise_history(
    student_id: str,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    only_wrong: bool = Query(False),
    course_name: Optional[str] = Query(None),
):
    """答题历史列表（分页）"""
    filters = [Exercise.student_id == student_id, Exercise.is_submitted == 1]
    if only_wrong:
        filters.append(Exercise.is_correct == 0)
    if course_name:
        filters.append(Exercise.course_name == course_name)

    async with AsyncSessionLocal() as session:
        total_result = await session.execute(
            select(func.count(Exercise.id)).where(*filters)
        )
        total = int(total_result.scalar() or 0)

        rows = await session.execute(
            select(Exercise)
            .where(*filters)
            .order_by(Exercise.submitted_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        records = rows.scalars().all()

    items = []
    for ex in records:
        try:
            kps = json.loads(ex.knowledge_points) if isinstance(ex.knowledge_points, str) else (ex.knowledge_points or [])
        except Exception:
            kps = []
        try:
            opts = json.loads(ex.options) if isinstance(ex.options, str) else (ex.options or [])
        except Exception:
            opts = []
        items.append({
            "exercise_id":      ex.exercise_id,
            "question":         ex.question,
            "options":          opts,
            "answer":           ex.answer,
            "explanation":      ex.explanation,
            "knowledge_points": kps,
            "exercise_type":    ex.exercise_type,
            "difficulty":       ex.difficulty,
            "course_name":      ex.course_name,
            "submitted_answer": ex.submitted_answer,
            "is_correct":       ex.is_correct,
            "submitted_at":     ex.submitted_at.isoformat() if ex.submitted_at else None,
            "created_at":       ex.created_at.isoformat() if ex.created_at else None,
        })

    return {
        "code": 200,
        "message": "success",
        "data": {
            "items": items,
            "total": total,
            "page": page,
            "page_size": page_size,
            "has_more": (page * page_size) < total,
        }
    }


# ============================================================
# 按课程进度接口
# ============================================================

@router.get("/course-progress/{student_id}")
async def get_course_progress(student_id: str, course_name: Optional[str] = Query(None)):
    """返回该学生在某课程中各章知识点的掌握进度"""
    resolved_course = course_name or ""
    course_config   = get_course_config(resolved_course)
    kp_list: list   = course_config.get("知识点列表") or []
    if not kp_list and not course_name:
        return {"code": 400, "message": "请选择具体课程后再查看章节进度", "data": {}}

    # 获取 IRT 掌握度预测（全部，不过滤 max_mastery）
    mastery_preds = await list_mastery_predictions_for_student(student_id, max_mastery=1.0, limit=200)
    mastery_map: dict[str, float] = {}
    for mp in mastery_preds:
        kp_name  = mp.get("knowledge_point") or mp.get("knowledge_point_name") or ""
        mastery  = float(mp.get("current_mastery_percent") or mp.get("mastery_level") or 0)
        if kp_name:
            mastery_map[kp_name] = mastery / 100.0 if mastery > 1.0 else mastery

    # 按每 8 个知识点分一章（简单分组，可按真实章节结构调整）
    CHAPTER_SIZE = 8
    chapters = []
    for ch_idx in range(0, len(kp_list), CHAPTER_SIZE):
        kps_in_ch = kp_list[ch_idx: ch_idx + CHAPTER_SIZE]
        ch_num    = ch_idx // CHAPTER_SIZE + 1
        kp_details = []
        for kp in kps_in_ch:
            m = mastery_map.get(kp, 0.0)
            kp_details.append({"name": kp, "mastery": round(m, 3), "mastered": m >= 0.75})

        mastered_count = sum(1 for k in kp_details if k["mastered"])
        mastery_rate   = mastered_count / len(kp_details) if kp_details else 0.0
        chapters.append({
            "chapter":       ch_num,
            "title":         f"第{ch_num}章",
            "kps":           kps_in_ch,
            "kp_details":    kp_details,
            "total_kps":     len(kps_in_ch),
            "mastered_kps":  mastered_count,
            "mastery_rate":  round(mastery_rate, 3),
            "total_attempts": 0,  # 可接 exercise 表统计，此处省略
        })

    return {
        "code": 200,
        "message": "success",
        "data": {
            "student_id":    student_id,
            "course_name":   resolved_course,
            "chapters":      chapters,
            "total_kps":     len(kp_list),
            "mastered_total": sum(1 for kp in kp_list if mastery_map.get(kp, 0) >= 0.75),
        }
    }


# ============================================================
# 分层题库接口（快速从已有题库中抽题，不调 LLM；无缓存时降级生成）
# ============================================================

@router.post("/generate-tiered")
async def generate_tiered_exercises(request: ExerciseGenerateRequest):
    """分层题库：优先从数据库中查找已有题，不足时 LLM 补充生成"""
    # 解析课程名：slug → 中文全名，确保与 DB 存储格式一致
    resolved_course = _resolve_course_name(request.course_name) if request.course_name else ""
    target_count    = max(1, min(request.count, 20))
    result_exercises = []

    async with AsyncSessionLocal() as session:
        # 从已有题库中按知识点+难度查找未被该学生做过的题
        for kp in (request.weak_points or [])[:5]:
            if len(result_exercises) >= target_count:
                break
            filters = [
                Exercise.difficulty   == request.difficulty,
                Exercise.is_submitted == 0,
                Exercise.knowledge_points.cast(Text).contains(kp),
            ]
            if resolved_course:
                filters.insert(0, Exercise.course_name == resolved_course)
            rows = await session.execute(
                select(Exercise)
                .where(*filters)
                .order_by(func.random())
                .limit(target_count - len(result_exercises))
            )
            for ex in rows.scalars().all():
                try:
                    kps  = json.loads(ex.knowledge_points) if isinstance(ex.knowledge_points, str) else (ex.knowledge_points or [])
                    opts = json.loads(ex.options) if isinstance(ex.options, str) else (ex.options or [])
                except Exception:
                    kps, opts = [], []
                result_exercises.append({
                    "exercise_id":      ex.exercise_id,
                    "question":         ex.question,
                    "options":          opts,
                    "answer":           ex.answer,
                    "explanation":      ex.explanation,
                    "knowledge_points": kps,
                    "exercise_type":    ex.exercise_type,
                    "difficulty":       ex.difficulty,
                    "course_name":      ex.course_name,
                    "source":           "bank",
                })

    # 题库不足时 LLM 补充
    if len(result_exercises) < target_count:
        shortfall = target_count - len(result_exercises)
        try:
            supplement_req = ExerciseGenerateRequest(
                student_id=request.student_id,
                weak_points=request.weak_points,
                difficulty=request.difficulty,
                count=shortfall,
                exercise_type=request.exercise_type or "choice",
                course_name=resolved_course,
            )
            llm_res = await generate_exercises(supplement_req)
            llm_data = llm_res.get("data", {}) if isinstance(llm_res, dict) else {}
            for ex in (llm_data.get("exercises") or []):
                ex["source"] = "llm"
                result_exercises.append(ex)
        except Exception:
            pass

    return {
        "code": 200,
        "message": "success",
        "data": {
            "exercises":     result_exercises[:target_count],
            "source":        "tiered",
            "generated_by":  "bank+llm",
            "bank_count":    sum(1 for e in result_exercises if e.get("source") == "bank"),
            "llm_count":     sum(1 for e in result_exercises if e.get("source") == "llm"),
        }
    }


# NOTE: 此路由必须声明在所有具体路径（/history、/recommend、/course-progress 等）之后，
# 否则 FastAPI 会将字面段如 "history" 匹配为 exercise_id。
@router.get("/{exercise_id}")
async def get_exercise(exercise_id: str):
    """获取练习详情"""
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select
        result = await session.execute(
            select(Exercise).where(Exercise.exercise_id == exercise_id)
        )
        ex = result.scalar_one_or_none()
        if ex:
            return {
                "code": 200,
                "message": "success",
                "data": {
                    "exercise_id": ex.exercise_id,
                    "type": ex.exercise_type,
                    "course_name": ex.course_name,
                    "question": ex.question,
                    "options": ex.options,
                    "answer": ex.answer,
                    "explanation": ex.explanation,
                    "knowledge_points": ex.knowledge_points,
                    "difficulty": ex.difficulty,
                    "is_submitted": ex.is_submitted,
                    "generated_by": ex.generated_by,
                }
            }

    raise HTTPException(status_code=404, detail="练习题不存在")