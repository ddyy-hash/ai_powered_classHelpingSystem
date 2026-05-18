"""
docx_exercise_generator_v2.py - 批量作业生成服务

核心功能：将docx批注一次性传入Kimi，Kimi一次性生成完整作业
"""

from fastapi import APIRouter, UploadFile, File, Form
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import datetime
import json
import asyncio
import time
import io
import hashlib

router = APIRouter(prefix="/exercise-from-docx", tags=["Exercise Generator from DOCX"])

COURSE_KNOWLEDGE_POINTS = {
    "计算机科学与技术专业导论": {
        "知识点列表": ["计算机基础知识", "程序设计基础", "算法概念", "数据结构基础"],
        "难度分布": {"easy": "基础概念题", "medium": "理解应用题", "hard": "综合分析题"}
    },
    "面向对象程序设计（Java）": {
        "知识点列表": ["类与对象", "封装", "继承", "多态", "抽象类", "接口",
                      "构造方法", "this关键字", "static关键字", "异常处理", "集合框架"],
        "难度分布": {"easy": "基础语法题", "medium": "概念理解题", "hard": "综合设计题"}
    }
}

HOMEWORK_BATCH_SYSTEM_PROMPT = """你是一位专业的编程教师，根据学生的作业批注，生成针对性的复习作业。
你的职责：
1. 分析所有批注中的错误类型和知识点
2. 根据错误分布设计合理的题目组合
3. 生成的题目要与批注指出的问题直接对应
4. 严格按JSON格式输出，不要包含任何额外解释
5. 【关键】题干中不能包含选项A/B/C/D，每个选项必须有实质内容"""


def _validate_batch_options(questions: List[Dict]) -> List[Dict]:
    """
    校验并修复批量题目的选项格式问题
    """
    import re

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
        """
        清理题干：移除所有选项内容
        处理以下情况：
        1. 选项单独成行
        2. 选项与题干在同一行
        3. 题干末尾跟着选项列表（如 "...？ A. A B. B C. C D. D"）
        4. 题干末尾跟着 "A. A" 这样的重复模式
        """
        if not question_text:
            return question_text

        lines = question_text.split('\n')
        cleaned_lines = []

        for line in lines:
            stripped = line.strip()

            # 检测是否是选项行（以 A./B./C./D. 开头）
            if re.match(r'^[A-D]\.\s', stripped):
                # 移除整行（这是选项）
                continue

            cleaned_lines.append(line)

        question_text = '\n'.join(cleaned_lines)

        # 移除开头和中间的重复前缀
        question_text = re.sub(r'^\s*[A-D]\.\s*[A-D]\.\s*', '', question_text)
        question_text = re.sub(r'\s+[A-D]\.\s*[A-D]\.\s*', ' ', question_text)

        # 关键修复：移除末尾的选项列表模式
        # 模式1: "...？ A. A B. B C. C D. D" 或 "...？ A. A B. B C. C D. D。选项..."
        # 模式2: 末尾的 "A. xxx B. xxx C. xxx D. xxx" 模式
        # 模式3: 末尾的 "A. A" 重复模式

        # 移除末尾的 A. B. C. D. 序列
        question_text = re.sub(
            r'\s*[A-D]\.\s*[A-D]\.\s*[A-D]\.\s*[A-D]\.\s*(\S+\s*){0,3}\s*$',
            '',
            question_text
        )

        # 移除末尾的 "A. A" 或 "A. B" 等重复选项开头模式
        question_text = re.sub(
            r'\s+[A-D]\.\s*[A-D]\.\s*[A-Z][a-z]?\s*$',
            '',
            question_text
        )

        # 移除末尾的 "A. A" 模式（单选项重复）
        question_text = re.sub(
            r'\s+[A-D]\.\s*[A-D]\.\s*$',
            '',
            question_text
        )

        # 最后清理：去除末尾的标点和空白
        question_text = re.sub(r'[\s，。、.;;:,]+$', '', question_text)

        return question_text.strip()

    fixed_questions = []
    for q in questions:
        if q.get("type") != "choice":
            fixed_questions.append(q)
            continue

        # 清理题干
        if "question" in q:
            q["question"] = clean_question(q["question"])

        # 修复选项
        options = q.get("options", [])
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
            q["options"] = fixed_options

        # 计算难度评分
        from services.intelligence.exercise.difficulty_scorer import evaluate_difficulty
        difficulty_result = evaluate_difficulty(
            question_text=q.get("question", ""),
            options=q.get("options"),
            question_type=q.get("type", "choice")
        )
        q["difficulty_score"] = difficulty_result

        fixed_questions.append(q)

    return fixed_questions


exercise_cache: Dict[str, Dict] = {}
exercise_cache_timestamps: Dict[str, float] = {}
_cache_lock = asyncio.Lock()


def make_cache_key(kp: str, diff: str, etype: str) -> str:
    return hashlib.sha256(f"{kp}:{diff}:{etype}".encode()).hexdigest()[:16]


async def cache_get(kp: str, diff: str, etype: str) -> Optional[Dict]:
    key = make_cache_key(kp, diff, etype)
    async with _cache_lock:
        if key in exercise_cache:
            if time.time() - exercise_cache_timestamps[key] < 1800:
                return exercise_cache[key].copy()
            else:
                del exercise_cache[key]
                del exercise_cache_timestamps[key]
    return None


async def cache_set(kp: str, diff: str, etype: str, value: Dict):
    key = make_cache_key(kp, diff, etype)
    async with _cache_lock:
        if len(exercise_cache) >= 500:
            oldest = min(exercise_cache_timestamps, key=exercise_cache_timestamps.get)
            del exercise_cache[oldest]
            del exercise_cache_timestamps[oldest]
        exercise_cache[key] = value.copy()
        exercise_cache_timestamps[key] = time.time()


async def generate_homework_batch_with_kimi(
    comments: List[Dict[str, Any]],
    course_name: str,
    difficulty: str,
    count: int,
    exercise_type: Optional[str] = None
) -> Dict[str, Any]:
    """
    核心函数：将所有批注一次性传入Kimi，一次性生成完整作业
    """
    from common.integration.kimi import get_kimi_response

    course_config = COURSE_KNOWLEDGE_POINTS.get(course_name, {
        "知识点列表": ["类与对象", "封装", "继承", "多态"],
        "难度分布": {"easy": "基础语法题", "medium": "概念理解题", "hard": "综合设计题"}
    })

    comment_blocks = []
    weak_points_summary = {}
    for i, c in enumerate(comments):
        kp = c.get("knowledge_point", "基础概念")
        comment_text = c.get("comment", "")
        para_text = c.get("paragraph", "")[:100]
        comment_blocks.append(f"【批注{i+1}】原文:{para_text} | 批注:{comment_text} | 知识点:{kp}")
        if kp:
            weak_points_summary[kp] = weak_points_summary.get(kp, 0) + 1

    sorted_weak = sorted(weak_points_summary.items(), key=lambda x: x[1], reverse=True)
    weak_points_list = [kp for kp, _ in sorted_weak]

    if exercise_type:
        type_dist = {exercise_type: count}
    else:
        type_dist = {
            "choice": max(1, count // 2),
            "blank": max(1, count // 3),
            "short_answer": max(1, count // 4),
            "coding": max(1, count // 6)
        }
        total = sum(type_dist.values())
        if total != count:
            type_dist["choice"] += (count - total)

    difficulty_mapping = course_config.get("难度分布", {})
    difficulty_desc = difficulty_mapping.get(difficulty, "概念理解题")

    type_info = []
    type_names = {"choice": "选择题", "blank": "填空题", "short_answer": "简答题", "coding": "编程题"}
    for t, num in type_dist.items():
        type_info.append(f"- {type_names.get(t, t)}: {num}道")

    prompt = f"""请根据以下学生作业批注，设计{count}道复习作业。

课程：{course_name}
难度：{difficulty} - {difficulty_desc}
题型分布：
{chr(10).join(type_info)}

重点知识点：{', '.join(weak_points_list[:8]) if weak_points_list else '综合知识点'}

学生作业批注（共{len(comments)}条）：
{''.join(comment_blocks[:20])}

重要约束：
1. 【关键】题干中不能包含选项A/B/C/D，只描述问题本身
2. 每个选项必须是完整的、有实质内容的句子
3. 选项不能使用占位符（如aa/bb/cc/dd）或无意义内容

请严格按JSON格式输出：
{{
    "homework_title": "作业标题",
    "summary": "作业说明（30字内）",
    "questions": [
        {{
            "type": "choice|blank|short_answer|coding",
            "question": "题目内容（题干中不要出现A/B/C/D）",
            "options": ["A. 选项内容", "B. 选项内容", "C. 选项内容", "D. 选项内容"],
            "answer": "答案",
            "explanation": "解析",
            "knowledge_point": "知识点"
        }}
    ]
}}"""

    try:
        result = await asyncio.wait_for(
            get_kimi_response(prompt=prompt, system_prompt=HOMEWORK_BATCH_SYSTEM_PROMPT, max_tokens=16384),
            timeout=120.0
        )

        if not result or result.startswith("Error:"):
            return {"success": False, "error": f"Kimi API返回异常: {result}", "questions": []}

        raw = result.strip()
        if raw.startswith("```json"):
            raw = raw.split("```json")[1].split("```")[0].strip()
        elif raw.startswith("```"):
            raw = raw.split("```")[1].split("```")[0].strip()

        parsed = json.loads(raw)
        homework_title = parsed.get("homework_title", f"{course_name}复习作业")
        summary = parsed.get("summary", "")
        questions = parsed.get("questions", [])

        # 校验并修复选项格式
        questions = _validate_batch_options(questions)

        for q in questions:
            q.setdefault("difficulty", difficulty)
            q.setdefault("generated_by", "kimi_batch")

        return {
            "success": True,
            "homework_title": homework_title,
            "summary": summary,
            "questions": questions,
            "weak_points": weak_points_list,
            "total_count": len(questions)
        }

    except asyncio.TimeoutError:
        return {"success": False, "error": "Kimi API调用超时", "questions": []}
    except json.JSONDecodeError as e:
        return {"success": False, "error": f"JSON解析失败: {e}", "questions": []}
    except Exception as e:
        return {"success": False, "error": f"生成异常: {str(e)}", "questions": []}


def extract_comments_from_docx_fast(content: bytes) -> List[Dict[str, Any]]:
    """从docx提取批注"""
    import zipfile
    from xml.etree import ElementTree as ET

    records = []
    ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

    try:
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            if "word/comments.xml" not in zf.namelist():
                return []

            comments_xml = zf.read("word/comments.xml")
            doc_xml = zf.read("word/document.xml")

        comments = {}
        for event, elem in ET.iterparse(io.BytesIO(comments_xml), events=("end",)):
            if elem.tag == f"{{{ns}}}comment":
                cid = elem.attrib.get(f"{{{ns}}}id")
                texts = elem.iter(f"{{{ns}}}t")
                comment_text = "".join(t.text or "" for t in texts)
                if cid and comment_text:
                    comments[cid] = comment_text
                elem.clear()

        for event, elem in ET.iterparse(io.BytesIO(doc_xml), events=("end",)):
            if elem.tag == f"{{{ns}}}p":
                texts = list(elem.iter(f"{{{ns}}}t"))
                paragraph = "".join(t.text or "" for t in texts)
                comment_starts = elem.findall(f"{{{ns}}}commentRangeStart")
                for start_elem in comment_starts:
                    cid = start_elem.attrib.get(f"{{{ns}}}id")
                    comment_text = comments.get(cid, "")
                    if paragraph.strip() and comment_text.strip():
                        from services.intelligence.student_state.main import infer_knowledge_point
                        knowledge_point = infer_knowledge_point({"reason": comment_text, "description": paragraph}, None)
                        records.append({
                            "paragraph": paragraph,
                            "comment": comment_text,
                            "knowledge_point": knowledge_point,
                        })
                elem.clear()

    except Exception as e:
        print(f"解析DOCX失败: {e}")

    return records


async def generate_single_exercise(kp: str, difficulty: str, exercise_type: str) -> Dict:
    """单题生成（降级方案）"""
    cached = await cache_get(kp, difficulty, exercise_type)
    if cached:
        return {**cached, "cached": True}

    from common.integration.kimi import get_kimi_response

    prompt = f"生成一道{difficulty}难度的{exercise_type}。知识点：{kp}。格式：{{\"question\":\"...\",\"options\":[\"A...\",\"B...\",\"C...\",\"D...\"],\"answer\":\"X\",\"explanation\":\"...\"}}"

    try:
        result = await asyncio.wait_for(
            get_kimi_response(prompt=prompt, system_prompt="你是一个严谨的教育AI。请严格返回JSON格式。", max_tokens=1024),
            timeout=45.0
        )
        if result and not result.startswith("Error:"):
            raw = result.strip()
            if "```json" in raw:
                raw = raw.split("```json")[1].split("```")[0].strip()
            elif "```" in raw:
                raw = raw.split("```")[1].split("```")[0].strip()
            data = json.loads(raw)
            exercise = {
                "question": data.get("question", ""),
                "options": data.get("options"),
                "answer": data.get("answer", ""),
                "explanation": data.get("explanation", ""),
                "knowledge_points": data.get("knowledge_points", [kp]),
                "generated_by": "llm"
            }
            await cache_set(kp, difficulty, exercise_type, exercise)
            return {**exercise, "cached": False}
    except:
        pass

    return {
        "question": f"关于{kp}的说法，正确的是：",
        "options": ["A. 正确", "B. 不正确", "C. 有条件成立", "D. 无法确定"],
        "answer": "A",
        "explanation": f"{kp}是重要概念。",
        "knowledge_points": [kp],
        "generated_by": "template"
    }


async def batch_generate_fallback(requests: List[Dict], trace_id: str) -> List[Dict]:
    """并发单题生成（降级方案）"""
    async def gen_single(req: Dict, idx: int) -> Dict:
        exercise = await generate_single_exercise(
            req["kp"],
            req.get("difficulty", "medium"),
            req.get("type", "choice")
        )
        exercise["exercise_id"] = f"gen_{idx}_{int(time.time())}"
        return exercise

    tasks = [gen_single(req, i) for i, req in enumerate(requests)]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    processed = []
    for i, r in enumerate(results):
        if isinstance(r, Exception):
            processed.append({
                "question": "关于基础概念的说法，正确的是：",
                "options": ["A. 正确", "B. 不正确", "C. 有条件成立", "D. 无法确定"],
                "answer": "A",
                "explanation": "基础概念题。",
                "knowledge_points": ["基础概念"],
                "exercise_id": f"error_{i}_{int(time.time())}"
            })
        else:
            processed.append(r)
    return processed


class BatchGenerateRequest(BaseModel):
    knowledge_points: List[Dict[str, str]]


@router.post("/upload-and-generate")
async def upload_docx_and_generate_homework(
    student_id: str = Form(...),
    course_name: str = Form("面向对象程序设计（Java）"),
    difficulty: str = Form("medium"),
    count: int = Form(5),
    exercise_type: str = Form("choice"),
    file: UploadFile = File(...)
):
    """批量作业生成API - Kimi一次性生成完整作业"""
    trace_id = f"{student_id}_{int(time.time())}"

    content = await file.read()
    comments = extract_comments_from_docx_fast(content)

    if not comments:
        return {"code": 400, "message": "未从文件中提取到批注信息", "data": None}

    # 核心：一次性批量生成
    batch_result = await generate_homework_batch_with_kimi(
        comments=comments,
        course_name=course_name,
        difficulty=difficulty,
        count=count,
        exercise_type=exercise_type if exercise_type != "choice" else None
    )

    exercises = batch_result.get("questions", [])

    if not batch_result.get("success") or not exercises:
        # 降级：并发单题生成
        errors = extract_errors_from_comments(comments)
        weak_points_count = {}
        for error in errors:
            kp = error.get("knowledge_point", "基础概念")
            weak_points_count[kp] = weak_points_count.get(kp, 0) + 1
        sorted_weak = sorted(weak_points_count.items(), key=lambda x: x[1], reverse=True)
        unique_weak = [kp for kp, _ in sorted_weak]

        gen_requests = []
        for i in range(min(count, len(errors))):
            error = errors[i % len(errors)]
            kp = error.get("knowledge_point", unique_weak[i % len(unique_weak)])
            gen_requests.append({"kp": kp, "difficulty": difficulty, "type": exercise_type})

        exercises = await batch_generate_fallback(gen_requests, trace_id)
        for i, (error, exercise) in enumerate(zip(errors[:count], exercises)):
            exercise["type"] = exercise_type
            exercise["course_name"] = course_name
            exercise["created_at"] = datetime.now().isoformat()
            exercise["source_error"] = error.get("error", "")[:200]

        weak_points_list = unique_weak
        generation_mode = "kimi_fallback"
        error_detail = batch_result.get("error", "批量生成未返回题目")
    else:
        for q in exercises:
            q["type"] = q.get("type", exercise_type)
            q["course_name"] = course_name
            q["created_at"] = datetime.now().isoformat()
            q.setdefault("knowledge_point", batch_result.get("weak_points", ["基础概念"])[0] if batch_result.get("weak_points") else "基础概念")

        weak_points_list = batch_result.get("weak_points", [])
        generation_mode = "kimi_batch"
        error_detail = None

    cached_count = sum(1 for e in exercises if e.get("cached"))
    for e in exercises:
        e.pop("cached", None)

    weak_points_detail = []
    kp_counter = {}
    for e in exercises:
        kp = e.get("knowledge_points", [e.get("knowledge_point", "基础概念")])[0]
        kp_counter[kp] = kp_counter.get(kp, 0) + 1
    for kp, cnt in sorted(kp_counter.items(), key=lambda x: x[1], reverse=True):
        weak_points_detail.append({"knowledge_point": kp, "count": cnt})

    response_data = {
        "student_id": student_id,
        "course_name": course_name,
        "filename": file.filename,
        "extracted_comments_count": len(comments),
        "weak_points": weak_points_list,
        "weak_points_detail": weak_points_detail,
        "questions": exercises,
        "total": len(exercises),
        "generation_mode": generation_mode,
        "homework_title": batch_result.get("homework_title", f"{course_name}复习作业"),
        "homework_summary": batch_result.get("summary", "")
    }

    if error_detail:
        response_data["generation_warning"] = error_detail

    return {"code": 200, "message": "success", "data": response_data}


def extract_errors_from_comments(comments: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """从批注中提取错误信息"""
    errors = []
    high_priority = ["错误", "不对", "有问题", "wrong", "error"]
    medium_priority = ["建议", "改进", "优化"]

    for item in comments:
        paragraph = item.get("paragraph", "")
        comment = item.get("comment", "")
        kp = item.get("knowledge_point", "基础概念")

        if not comment or not comment.strip():
            continue

        comment_lower = comment.lower()
        severity = "medium"
        if any(w in comment_lower for w in high_priority):
            severity = "high"
        elif any(w in comment_lower for w in medium_priority):
            severity = "medium"

        errors.append({
            "source": paragraph[:100] if len(paragraph) > 100 else paragraph,
            "error": comment,
            "knowledge_point": kp,
            "severity": severity,
        })

    return errors


@router.post("/batch-generate")
async def batch_generate_exercises(request: BatchGenerateRequest):
    """批量生成练习题接口"""
    trace_id = f"batch_{int(time.time())}"

    batch_result = await generate_homework_batch_with_kimi(
        comments=[{"knowledge_point": item.get("kp", item.get("knowledge_point", "基础概念")),
                  "comment": item.get("comment", ""),
                  "paragraph": item.get("paragraph", "")}
                 for item in request.knowledge_points],
        course_name=request.course_name,
        difficulty=request.knowledge_points[0].get("difficulty", "medium") if request.knowledge_points else "medium",
        count=len(request.knowledge_points),
        exercise_type=None
    )

    if batch_result.get("success") and batch_result.get("questions"):
        exercises = batch_result.get("questions", [])
        for exercise in exercises:
            exercise["type"] = exercise.get("type", "choice")
            exercise["course_name"] = request.course_name
            exercise["created_at"] = datetime.now().isoformat()

        return {"code": 200, "message": "success", "data": {
            "exercises": exercises, "total": len(exercises), "generation_mode": "kimi_batch"
        }}

    requests_list = [
        {"kp": item.get("kp", item.get("knowledge_point", "基础概念")),
         "difficulty": item.get("difficulty", "medium"),
         "type": item.get("type", "choice")}
        for item in request.knowledge_points
    ]

    exercises = await batch_generate_fallback(requests_list, trace_id)

    for exercise in exercises:
        exercise["type"] = "choice"
        exercise["course_name"] = request.course_name
        exercise["created_at"] = datetime.now().isoformat()

    return {"code": 200, "message": "success", "data": {
        "exercises": exercises, "total": len(exercises), "generation_mode": "kimi_fallback"
    }}


@router.get("/courses")
async def get_supported_courses():
    return {"code": 200, "message": "success", "data": {
        "courses": [
            {"name": name, "knowledge_points": config.get("知识点列表", [])}
            for name, config in COURSE_KNOWLEDGE_POINTS.items()
        ]
    }}


@router.get("/cache-stats")
async def get_cache_stats():
    return {"code": 200, "message": "success", "data": {
        "cache_size": len(exercise_cache),
        "max_size": 500,
        "ttl_seconds": 1800
    }}


@router.post("/cache-clear")
async def clear_cache():
    exercise_cache.clear()
    exercise_cache_timestamps.clear()
    return {"code": 200, "message": "cache cleared"}
