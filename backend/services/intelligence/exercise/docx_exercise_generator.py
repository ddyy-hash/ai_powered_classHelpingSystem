"""
增量练习生成服务 - 端到端实现

功能流程：
1. 从docx批注文件提取错误信息
2. 从错误信息推断薄弱点
3. 根据薄弱点生成个性化练习
4. 支持LLM生成和模板兜底
"""

from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import datetime
import uuid
import json
import random
import io
import asyncio

from services.intelligence.exercise.recommendations import build_recommendations_for_student
from services.intelligence.exercise.worksheet_builder import build_remedial_package
from services.intelligence.learning_diagnosis.main import build_portrait_snapshot
from services.intelligence.student_state.main import infer_knowledge_point, JAVA_KNOWLEDGE_POINT_RULES, INTRO_CS_KNOWLEDGE_POINT_RULES

router = APIRouter(prefix="/exercise-from-docx", tags=["Exercise Generator from DOCX"])

# SQLAlchemy - 从 exercise.main 导入已有的 Exercise 模型，避免重复定义
from services.intelligence.exercise.main import Exercise
from common.database.postgresql import AsyncSessionLocal


# ============================================================
# 支持的课程类型配置
# ============================================================
SUPPORTED_COURSES = [
    "计算机科学与技术专业导论",
    "面向对象程序设计（Java）",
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
# Pydantic 请求模型
# ============================================================
class GenerateFromDocxRequest(BaseModel):
    student_id: str
    course_name: str = "面向对象程序设计（Java）"
    difficulty: str = "medium"
    count: int = 5
    exercise_type: Optional[str] = None


class ExerciseWorksheetFromDocxRequest(BaseModel):
    student_id: str
    count: int = 4
    course_name: Optional[str] = "面向对象程序设计（Java）"


class ExerciseSubmit(BaseModel):
    student_id: str
    answer: str


# ============================================================
# DOCX批注提取函数
# ============================================================
def extract_comments_from_docx(content: bytes) -> List[Dict[str, Any]]:
    """
    从docx文件中提取批注信息

    返回格式:
    [
        {
            "paragraph": "原始段落文本",
            "comment": "批注内容",
            "knowledge_point": "推断的知识点",
        },
        ...
    ]
    """
    import zipfile
    from xml.etree import ElementTree as ET

    records = []

    try:
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            # 检查是否有comments.xml
            if "word/comments.xml" not in zf.namelist():
                return []

            ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}

            # 读取comments.xml
            comments_root = ET.fromstring(zf.read("word/comments.xml"))
            comments = {}
            for comment in comments_root.findall("w:comment", ns):
                cid = comment.attrib.get(f"{{{ns['w']}}}id")
                comment_text = "".join(t.text or "" for t in comment.findall(".//w:t", ns))
                comments[cid] = comment_text

            # 读取document.xml
            doc_root = ET.fromstring(zf.read("word/document.xml"))

            # 遍历段落，查找带有批注的段落
            for para in doc_root.findall(".//w:p", ns):
                # 获取段落文本
                paragraph = "".join(t.text or "" for t in para.findall(".//w:t", ns)).strip()
                if not paragraph:
                    continue

                # 查找批注范围
                comment_starts = para.findall("w:commentRangeStart", ns)
                if not comment_starts:
                    continue

                for start_elem in comment_starts:
                    cid = start_elem.attrib.get(f"{{{ns['w']}}}id")
                    comment_text = comments.get(cid, "")

                    if not comment_text:
                        continue

                    # 推断知识点
                    issue_info = {"reason": comment_text, "description": paragraph}
                    knowledge_point = infer_knowledge_point(issue_info, None)

                    records.append({
                        "paragraph": paragraph,
                        "comment": comment_text,
                        "knowledge_point": knowledge_point,
                    })
    except Exception as e:
        print(f"提取批注失败: {e}")

    return records


def extract_errors_from_comments(comments: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    从批注中提取错误信息

    返回格式:
    [
        {
            "source": "原始段落",
            "error": "错误描述",
            "knowledge_point": "相关知识点",
            "severity": "medium/high",
        },
        ...
    ]
    """
    errors = []

    for item in comments:
        paragraph = item.get("paragraph", "")
        comment = item.get("comment", "")
        kp = item.get("knowledge_point", "基础概念")

        # 过滤掉空批注
        if not comment or not comment.strip():
            continue

        # 推断严重程度
        severity = "medium"
        comment_lower = comment.lower()
        if any(word in comment_lower for word in ["错误", "不对", "有问题", "问题", "wrong", "error"]):
            severity = "high"
        elif any(word in comment_lower for word in ["建议", "可以", "改进", "优化"]):
            severity = "medium"

        errors.append({
            "source": paragraph[:100] if len(paragraph) > 100 else paragraph,
            "error": comment,
            "knowledge_point": kp,
            "severity": severity,
        })

    return errors


# ============================================================
# 练习生成函数
# ============================================================
async def generate_exercise_with_llm(
    knowledge_point: str,
    difficulty: str,
    exercise_type: str,
    course_name: str
) -> Dict[str, Any]:
    """使用LLM生成练习题"""
    from common.integration.kimi import get_kimi_response

    course_config = COURSE_KNOWLEDGE_POINTS.get(course_name, COURSE_KNOWLEDGE_POINTS["面向对象程序设计（Java）"])
    difficulty_desc = course_config.get("难度分布", {}).get(difficulty, "中等难度题目")

    if difficulty == "easy":
        difficulty_requirement = "题目应考察基础概念和简单应用"
        bloom_level = "记忆/理解"
    elif difficulty == "medium":
        difficulty_requirement = "题目应考察理解与应用"
        bloom_level = "应用/分析"
    else:
        difficulty_requirement = "题目应考察综合分析与设计"
        bloom_level = "评价/创造"

    prompt = f"""你是一位专业的编程教师，请根据以下信息生成一道高质量的练习题。

课程：{course_name}
知识点：{knowledge_point}
难度：{difficulty} - {difficulty_desc}
题目类型：{exercise_type}

请严格按照以下JSON格式返回：
{{
    "question": "题目内容（注意：题干中不要出现选项A/B/C/D，只描述问题即可）",
    "options": ["A. 选项内容", "B. 选项内容", "C. 选项内容", "D. 选项内容"],  // 仅选择题需要，每个选项必须有实质内容
    "answer": "正确答案",
    "explanation": "详细解析",
    "knowledge_points": ["相关知识点"],
    "difficulty": "{difficulty}"
}}

重要约束：
1. 【关键】题干中不能包含选项A/B/C/D，只描述问题本身
2. 每个选项必须是完整的、有实质内容的句子
3. 选项不能使用占位符（如aa/bb/cc/dd）或无意义内容
4. 答案必须准确且唯一"""

    system_prompt = "你是一个专业的教育AI助手，擅长生成高质量的编程练习题。请严格按JSON格式返回。"

    try:
        # 设置超时控制（60秒）
        result = await asyncio.wait_for(
            get_kimi_response(prompt=prompt, system_prompt=system_prompt, max_tokens=2048),
            timeout=60.0
        )

        if result.startswith("```json"):
            result = result.split("```json")[1].split("```")[0].strip()
        elif result.startswith("```"):
            result = result.split("```")[1].split("```")[0].strip()

        exercise_data = json.loads(result)

        # 校验并修复选项格式
        exercise_data = _validate_single_question(exercise_data)

        return {
            "question": exercise_data.get("question", ""),
            "options": exercise_data.get("options"),
            "answer": exercise_data.get("answer", ""),
            "explanation": exercise_data.get("explanation", ""),
            "knowledge_points": exercise_data.get("knowledge_points", [knowledge_point]),
            "generated_by": "llm"
        }
    except asyncio.TimeoutError:
        # LLM超时，使用模板
        return get_template_exercise(knowledge_point, difficulty, exercise_type, course_name)
    except Exception as e:
        print(f"LLM生成失败: {e}")
        return get_template_exercise(knowledge_point, difficulty, exercise_type, course_name)


def _validate_single_question(exercise_data: Dict) -> Dict:
    """
    校验并修复单个题目的选项格式问题
    """
    import re

    if exercise_data.get("type") != "choice" and not exercise_data.get("options"):
        return exercise_data

    # 占位符模式
    placeholder_patterns = [
        r'^a{1,3}$', r'^b{1,3}$', r'^c{1,3}$', r'^d{1,3}$',
        r'^A{1,3}$', r'^B{1,3}$', r'^C{1,3}$', r'^D{1,3}$',
    ]

    def is_placeholder(text: str) -> bool:
        text = text.strip().upper()
        for pattern in placeholder_patterns:
            if re.match(pattern, text):
                return True
        return False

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
        """清理题干：移除所有选项内容"""
        if not question_text:
            return question_text

        # 按换行分割，去除选项行
        lines = question_text.split('\n')
        cleaned_lines = []

        for line in lines:
            stripped = line.strip()
            # 移除以选项开头且内容较长的行（这些是选项正文）
            if re.match(r'^[A-D]\.\s', stripped) and len(stripped) > 60:
                continue
            cleaned_lines.append(line)

        question_text = '\n'.join(cleaned_lines)

        # 移除开头和中间的重复前缀
        question_text = re.sub(r'^\s*[A-D]\.\s*[A-D]\.\s*', '', question_text)
        question_text = re.sub(r'\s+[A-D]\.\s*[A-D]\.\s*', ' ', question_text)
        # 移除末尾残留的 A. B. C. D.
        question_text = re.sub(r'\s*[A-D]\.\s*[A-D]\.\s*[A-D]\.\s*[A-D]\.\s*$', '', question_text)

        return question_text.strip()

    # 清理题干中的选项内容
    question = exercise_data.get("question", "")
    if question:
        exercise_data["question"] = clean_question(question)

    # 修复选项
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


def get_template_exercise(
    knowledge_point: str,
    difficulty: str,
    exercise_type: str,
    course_name: str
) -> Dict[str, Any]:
    """使用模板生成练习题（兜底方案）"""

    # Java课程模板库
    templates = {
        "类与对象": {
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
        "继承": {
            "question": "在Java中，使用哪个关键字实现继承？",
            "options": ["A. implements", "B. extends", "C. inherits", "D. import"],
            "answer": "B",
            "explanation": "extends关键字用于实现类的继承。"
        },
        "多态": {
            "question": "下列关于向上转型的说法，正确的是：",
            "options": [
                "A. 向上转型是安全的，不需要强制类型转换",
                "B. 向上转型会丢失子类特有的属性和方法",
                "C. 向上转型后不能调用子类特有的方法",
                "D. 以上都正确"
            ],
            "answer": "D",
            "explanation": "向上转型将子类对象赋值给父类引用，安全且自动进行。"
        },
        "封装": {
            "question": "下列关于封装的说法，错误的是：",
            "options": [
                "A. 封装可以提高程序的安全性",
                "B. 封装可以隐藏实现细节",
                "C. private修饰的属性可以直接被外部访问",
                "D. 封装通过访问修饰符实现"
            ],
            "answer": "C",
            "explanation": "private修饰的属性不能直接被外部访问。"
        },
        "接口": {
            "question": "下列关于接口的说法，正确的是：",
            "options": [
                "A. 接口可以包含具体方法实现",
                "B. 类可以实现多个接口",
                "C. 接口使用class关键字定义",
                "D. 接口中的成员变量必须是private"
            ],
            "answer": "B",
            "explanation": "接口使用interface关键字定义，类可以实现多个接口。"
        },
        "异常处理": {
            "question": "下列关于异常处理的说法，错误的是：",
            "options": [
                "A. try块必须与catch块或finally块配合使用",
                "B. 多个catch块时，子类异常应放在父类异常之前",
                "C. finally块总是会执行",
                "D. throws关键字用于抛出异常"
            ],
            "answer": "C",
            "explanation": "finally块不一定会执行，例如在finally之前调用System.exit()。"
        },
        "集合框架": {
            "question": "下列关于ArrayList的说法，正确的是：",
            "options": [
                "A. ArrayList的插入和删除效率一定比LinkedList高",
                "B. LinkedList实现了List接口",
                "C. ArrayList基于数组实现，查询效率高",
                "D. 以上都正确"
            ],
            "answer": "C",
            "explanation": "ArrayList基于动态数组实现，随机访问效率高。"
        },
        "default": {
            "question": f"关于{knowledge_point}，下列说法正确的是：",
            "options": [
                f"A. {knowledge_point}是最重要的概念",
                f"B. {knowledge_point}需要深入理解",
                f"C. {knowledge_point}在实际应用中很广泛",
                f"D. 以上都正确"
            ],
            "answer": "D",
            "explanation": f"{knowledge_point}是编程中的重要概念。"
        }
    }

    template = templates.get(knowledge_point, templates["default"])

    return {
        "question": template.get("question"),
        "options": template.get("options"),
        "answer": template.get("answer"),
        "explanation": template.get("explanation"),
        "knowledge_points": [knowledge_point],
        "generated_by": "template"
    }


# ============================================================
# API 路由
# ============================================================
@router.post("/upload-and-generate")
async def upload_docx_and_generate_exercises(
    student_id: str = Form(...),
    course_name: str = Form("面向对象程序设计（Java）"),
    difficulty: str = Form("medium"),
    count: int = Form(5),
    exercise_type: str = Form("choice"),
    file: UploadFile = File(...)
):
    """
    上传docx批注文件并生成练习

    流程：
    1. 读取docx文件中的批注
    2. 从批注中提取错误信息
    3. 根据错误推断薄弱点
    4. 生成针对性练习
    """
    # 读取文件内容
    content = await file.read()

    # 提取批注
    comments = extract_comments_from_docx(content)

    if not comments:
        return {
            "code": 400,
            "message": "未从文件中提取到批注信息，请确保文件包含批注",
            "data": None
        }

    # 提取错误信息
    errors = extract_errors_from_comments(comments)

    if not errors:
        return {
            "code": 400,
            "message": "批注内容为空或无法解析",
            "data": None
        }

    # 统计薄弱点
    weak_points_count = {}
    for error in errors:
        kp = error.get("knowledge_point", "基础概念")
        weak_points_count[kp] = weak_points_count.get(kp, 0) + 1

    # 按出现次数排序
    sorted_weak_points = sorted(weak_points_count.items(), key=lambda x: x[1], reverse=True)
    unique_weak_points = [kp for kp, _ in sorted_weak_points]

    # 生成练习
    exercises = []
    for i in range(min(count, len(errors))):
        error = errors[i % len(errors)]
        kp = error.get("knowledge_point", unique_weak_points[i % len(unique_weak_points)])

        try:
            exercise = await generate_exercise_with_llm(
                knowledge_point=kp,
                difficulty=difficulty,
                exercise_type=exercise_type,
                course_name=course_name
            )
        except Exception as e:
            exercise = get_template_exercise(kp, difficulty, exercise_type, course_name)

        exercise_id = f"ex_{datetime.now().timestamp()}_{i}"
        exercise["exercise_id"] = exercise_id
        exercise["type"] = exercise_type
        exercise["course_name"] = course_name
        exercise["created_at"] = datetime.now().isoformat()
        exercise["source_error"] = error.get("error", "")[:200]

        # 保存到数据库
        async with AsyncSessionLocal() as session:
            ex = Exercise(
                exercise_id=exercise_id,
                student_id=student_id,
                course_name=course_name,
                question=exercise.get("question", ""),
                options=exercise.get("options"),
                answer=exercise.get("answer"),
                explanation=exercise.get("explanation"),
                knowledge_points=exercise.get("knowledge_points"),
                exercise_type=exercise_type,
                difficulty=difficulty,
                generated_by=exercise.get("generated_by", "llm"),
                created_at=datetime.utcnow()
            )
            session.add(ex)
            await session.commit()

        exercises.append(exercise)

    return {
        "code": 200,
        "message": "success",
        "data": {
            "student_id": student_id,
            "course_name": course_name,
            "filename": file.filename,
            "extracted_errors_count": len(errors),
            "weak_points": unique_weak_points,
            "weak_points_detail": [
                {"knowledge_point": kp, "count": count}
                for kp, count in sorted_weak_points
            ],
            "exercises": exercises,
            "total": len(exercises),
            "generated_by": "llm" if any(e.get("generated_by") == "llm" for e in exercises) else "template"
        }
    }


@router.post("/generate-worksheet")
async def generate_worksheet_from_docx(request: ExerciseWorksheetFromDocxRequest):
    """
    从已上传的docx生成补救练习包
    需要先调用/upload-and-generate接口
    """
    # 获取最近生成的练习
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select, desc
        result = await session.execute(
            select(Exercise)
            .where(Exercise.student_id == request.student_id)
            .order_by(desc(Exercise.created_at))
            .limit(20)
        )
        recent_exercises = result.scalars().all()

    if not recent_exercises:
        return {
            "code": 400,
            "message": "没有找到练习记录，请先上传docx文件",
            "data": None
        }

    # 提取薄弱点
    weak_points = {}
    for ex in recent_exercises:
        kps = ex.knowledge_points or []
        for kp in kps:
            weak_points[kp] = weak_points.get(kp, 0) + 1

    sorted_wp = sorted(weak_points.items(), key=lambda x: x[1], reverse=True)
    weak_points_list = [
        {
            "knowledge_point": kp,
            "issue_count": count,
            "mastery_gap": 0.3 + (i * 0.1),
            "latest_source": f"练习{i+1}"
        }
        for i, (kp, count) in enumerate(sorted_wp)
    ]

    # 生成练习包
    exercises = []
    for index in range(min(request.count, len(weak_points_list))):
        wp = weak_points_list[index % len(weak_points_list)]
        kp = wp.get("knowledge_point", "基础概念")

        exercise = get_template_exercise(kp, "medium", "choice", request.course_name)
        exercise["exercise_id"] = f"pkg_ex_{datetime.now().timestamp()}_{index}"
        exercise["knowledge_point"] = kp
        exercises.append(exercise)

    package = build_remedial_package(request.student_id, weak_points_list, exercises, request.course_name)

    return {
        "code": 200,
        "message": "success",
        "data": package
    }


@router.get("/courses")
async def get_supported_courses():
    """获取支持的课程列表"""
    return {
        "code": 200,
        "message": "success",
        "data": {
            "supported_courses": SUPPORTED_COURSES,
            "courses": [
                {
                    "name": name,
                    "knowledge_points": config.get("知识点列表", []),
                    "exercise_types": config.get("题目类型", []),
                }
                for name, config in COURSE_KNOWLEDGE_POINTS.items()
            ]
        }
    }


@router.get("/knowledge-points")
async def get_knowledge_points(course_name: str = None):
    """获取课程知识点列表"""
    if course_name and course_name in COURSE_KNOWLEDGE_POINTS:
        config = COURSE_KNOWLEDGE_POINTS[course_name]
        return {
            "code": 200,
            "message": "success",
            "data": {
                "course_name": course_name,
                "knowledge_points": config.get("知识点列表", [])
            }
        }

    return {
        "code": 200,
        "message": "success",
        "data": {
            "courses": [
                {"name": name, "knowledge_points": config.get("知识点列表", [])}
                for name, config in COURSE_KNOWLEDGE_POINTS.items()
            ]
        }
    }


@router.post("/{exercise_id}/submit")
async def submit_exercise(exercise_id: str, submit: ExerciseSubmit):
    """提交练习答案"""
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
                "course_name": ex.course_name
            }

    if not exercise:
        raise HTTPException(status_code=404, detail="练习题不存在")

    # 答案判断
    correct_answer = exercise.get("answer", "").strip().upper()
    submitted = submit.answer.strip().upper()
    is_correct = correct_answer == submitted

    # 更新数据库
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
            "mastery_change": 0.05 if is_correct else -0.02
        }
    }