"""
增量式个性化训练服务

流程：
1. 读取学生画像（mastery_records + homework_review弱点）
2. 按知识图谱掌握度排序，确定本次训练目标知识点
3. 按知识点检索题库（judge/blank/short_answer精确匹配）
4. 若题库匹配度不足（match_ratio < BANK_THRESHOLD），调用LLM补充生成并缓存
5. 组装训练包：10判断 + 5填空 + 2简答
6. 答案隐藏返回，批改时由 /drill/grade 实时评分并更新知识图谱掌握度
"""

from __future__ import annotations

import asyncio
import json
import re
import uuid
from datetime import datetime
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import String, Text, func, select

from common.database.postgresql import AsyncSessionLocal

router = APIRouter(prefix="/exercise", tags=["Incremental Drill"])

# ── 阈值配置 ───────────────────────────────────────────────────────
BANK_MATCH_THRESHOLD = 0.6   # 题库匹配率低于此值触发 LLM 补充
DRILL_TEMPLATE = {"judge": 10, "blank": 5, "short_answer": 2}
BANK_POOL_STUDENT = "bank_pool"   # 题库共享池的 student_id 占位
LLM_MODEL   = "kimi-k2.5-flash"
LLM_TIMEOUT = 25.0
LLM_MAX_TOKENS = 2048

# ── 请求 / 响应 ────────────────────────────────────────────────────
class DrillRequest(BaseModel):
    student_id: str
    course_name: Optional[str] = "面向对象程序设计（Java）"
    force_generate: bool = False
    max_knowledge_points: int = 4
    difficulty_override: Optional[str] = None  # easy/medium/hard，None=自适应

class GradeRequest(BaseModel):
    exercise_id: str
    student_id: str
    submitted_answer: str

# ── 工具 ───────────────────────────────────────────────────────────
def _type_label(t: str) -> str:
    return {"judge": "判断题", "blank": "填空题", "short_answer": "简答题"}.get(t, t)

def _normalize_kp(name: str) -> str:
    return name.strip().replace(" ", "").replace("\u3000", "")

def _infer_difficulty(mastery: float) -> str:
    if mastery < 0.35: return "easy"
    if mastery < 0.65: return "medium"
    return "hard"

# ── 获取学生薄弱知识点 ─────────────────────────────────────────────
async def _get_weak_knowledge_points(student_id: str, course_name: str, top_n: int = 6) -> list[dict]:
    from services.intelligence.evaluate.main import MasteryRecord
    from services.knowledge.points.main import KnowledgePoint

    results: list[dict] = []

    async with AsyncSessionLocal() as session:
        rows = await session.execute(
            select(MasteryRecord, KnowledgePoint)
            .join(KnowledgePoint, KnowledgePoint.point_id == MasteryRecord.knowledge_point_id, isouter=True)
            .where(MasteryRecord.student_id == student_id)
            .where(MasteryRecord.mastery_level < 0.65)
            .order_by(MasteryRecord.mastery_level.asc())
            .limit(top_n)
        )
        for mr, kp in rows.fetchall():
            name = (kp.name if kp else None) or mr.knowledge_point_id
            results.append({"name": name, "mastery_level": mr.mastery_level, "source": "mastery_record"})

    # homework_review 薄弱补充
    try:
        from services.data.homework_review.main import HomeworkReview
        from services.intelligence.learning_diagnosis.main import build_portrait_snapshot
        from services.data.homework_review.review_result import serialize_review_record

        async with AsyncSessionLocal() as session:
            hw_rows = await session.execute(
                select(HomeworkReview)
                .where(HomeworkReview.student_id == student_id)
                .order_by(HomeworkReview.created_at.desc())
                .limit(20)
            )
            reviews = [serialize_review_record(r) for r in hw_rows.scalars().all()]

        if reviews:
            snapshot = build_portrait_snapshot(student_id, reviews)
            existing_names = {_normalize_kp(r["name"]) for r in results}
            for wp in snapshot.get("weak_points", [])[:top_n]:
                kp_name = wp.get("knowledge_point") or wp.get("name", "")
                if kp_name and _normalize_kp(kp_name) not in existing_names:
                    results.append({"name": kp_name, "mastery_level": wp.get("mastery_level", 0.3), "source": "homework_review"})
                    existing_names.add(_normalize_kp(kp_name))
    except Exception:
        pass

    # 无数据时用课程默认
    if not results:
        defaults = ["IO流", "类与对象", "集合框架", "多线程基础", "继承与多态", "接口与抽象类"]
        for kp in defaults[:top_n]:
            results.append({"name": kp, "mastery_level": 0.3, "source": "default"})

    # 去重、按掌握度升序、取 top_n
    seen: set[str] = set()
    deduped: list[dict] = []
    for item in sorted(results, key=lambda x: x["mastery_level"]):
        n = _normalize_kp(item["name"])
        if n not in seen:
            seen.add(n)
            deduped.append(item)
        if len(deduped) >= top_n:
            break
    return deduped

# ── 题库检索（bank_pool 共享池 + 学生个人题库，排除已做过） ────────
async def _fetch_from_bank(
    kp_names: list[str],
    ex_type: str,        # "judge" / "blank" / "short_answer"
    need: int,
    exclude_ids: set[str],
    student_id: str,
) -> list[dict]:
    from services.intelligence.exercise.main import Exercise

    async with AsyncSessionLocal() as session:
        # 已提交过的题（不重复练）
        done_rows = await session.execute(
            select(Exercise.exercise_id)
            .where(Exercise.student_id == student_id)
            .where(Exercise.is_submitted == 1)
        )
        done_ids = {r[0] for r in done_rows.fetchall()} | exclude_ids

        candidates: list[dict] = []
        for kp in kp_names:
            kp_norm = _normalize_kp(kp)
            # 查共享池 + 同学生的历史未做题
            rows = await session.execute(
                select(Exercise)
                .where(Exercise.exercise_type == ex_type)
                .where(
                    func.cast(Exercise.knowledge_points, Text).ilike(f"%{kp_norm}%")
                )
                .where(Exercise.exercise_id.notin_(done_ids))
                .limit(need * 4)
            )
            for ex in rows.scalars().all():
                candidates.append({
                    "exercise_id":      ex.exercise_id,
                    "question":         ex.question,
                    "options":          ex.options,
                    "answer":           ex.answer,
                    "explanation":      ex.explanation,
                    "knowledge_points": ex.knowledge_points or [kp],
                    "exercise_type":    ex_type,
                    "difficulty":       ex.difficulty or "medium",
                    "generated_by":     ex.generated_by or "template",
                    "from_bank":        True,
                })
            if len(candidates) >= need:
                break
    return candidates[:need]

# ── LLM 批量生成 ────────────────────────────────────────────────────
async def _llm_generate_batch(
    kp_name: str,
    course_name: str,
    difficulty: str,
    counts: dict,   # {"judge": N, "blank": N, "short_answer": N}
) -> list[dict]:
    from common.integration.kimi import get_kimi_response

    total = sum(counts.values())
    if total == 0:
        return []

    judge_n  = counts.get("judge", 0)
    blank_n  = counts.get("blank", 0)
    sa_n     = counts.get("short_answer", 0)

    difficulty_desc = {"easy": "基础概念（直接回忆）", "medium": "理解应用", "hard": "综合分析"}.get(difficulty, "理解应用")

    prompt = f"""你是Java课程专业教师，请针对知识点「{kp_name}」生成题目。
课程：{course_name}，难度：{difficulty}（{difficulty_desc}）

按以下数量生成，严格用JSON数组输出（不要markdown代码块）：
- 判断题（type=judge）：{judge_n} 道
- 填空题（type=blank）：{blank_n} 道
- 简答题（type=short_answer）：{sa_n} 道

JSON格式：
[
  {{"type":"judge","question":"陈述句，学生判断对错（不要在题干写"判断"两字）","answer":"正确","explanation":"解析说明原因"}}
  ,{{"type":"blank","question":"填空题题干，___处填写答案","answer":"填空答案（1-10个字/字符）","explanation":"解析"}}
  ,{{"type":"short_answer","question":"请简述...（40字内）","answer":"参考答案（80字以内）","explanation":"评分要点"}}
]

规则：
1. 判断题answer只能是"正确"或"错误"，至少{max(1,judge_n//2)}道answer为"错误"（增加区分度）
2. 填空题每题只有一个空（___），答案简洁
3. 简答题考查核心概念，答案包含2-3个要点
4. 全部题目必须直接考查「{kp_name}」，不得考查无关知识点
5. 共输出 {total} 道题，每种类型恰好 judge={judge_n} blank={blank_n} short_answer={sa_n}"""

    system = "你是专业Java教师，只输出合法JSON数组，不含任何解释或markdown。"

    try:
        raw = await asyncio.wait_for(
            get_kimi_response(
                prompt=prompt,
                system_prompt=system,
                model=LLM_MODEL,
                max_tokens=LLM_MAX_TOKENS,
                temperature=0.85,
            ),
            timeout=LLM_TIMEOUT,
        )
        raw = re.sub(r"```json\s*|\s*```", "", raw).strip()
        items = json.loads(raw)
        if not isinstance(items, list):
            return []

        results = []
        for item in items:
            t = item.get("type", "judge")
            if t not in ("judge", "blank", "short_answer"):
                continue
            q = item.get("question", "").strip()
            a = item.get("answer", "").strip()
            if not q or not a:
                continue
            results.append({
                "exercise_id":      f"drill_{uuid.uuid4().hex[:14]}",
                "question":         q,
                "options":          item.get("options"),
                "answer":           a,
                "explanation":      item.get("explanation", ""),
                "knowledge_points": [kp_name],
                "exercise_type":    t,
                "difficulty":       difficulty,
                "generated_by":     "llm",
                "from_bank":        False,
            })
        return results
    except Exception:
        return []

# ── 缓存新题到共享题库（student_id=bank_pool） ────────────────────
async def _cache_to_bank(items: list[dict], course_name: str) -> None:
    from services.intelligence.exercise.main import Exercise

    if not items:
        return

    async with AsyncSessionLocal() as session:
        for item in items:
            if item.get("from_bank"):
                continue
            ex = Exercise(
                exercise_id=item["exercise_id"],
                student_id=BANK_POOL_STUDENT,    # 共享池
                course_name=course_name,
                question=item["question"],
                options=item.get("options"),
                answer=item.get("answer", ""),
                explanation=item.get("explanation", ""),
                knowledge_points=item.get("knowledge_points", []),
                exercise_type=item["exercise_type"],
                difficulty=item.get("difficulty", "medium"),
                is_submitted=0,
                generated_by="llm",
                created_at=datetime.utcnow(),
            )
            session.add(ex)
        try:
            await session.commit()
        except Exception:
            await session.rollback()

# ── 主流程：构建训练包 ─────────────────────────────────────────────
async def build_drill_session(
    student_id: str,
    course_name: str,
    force_generate: bool = False,
    max_kp: int = 4,
    difficulty_override: Optional[str] = None,
) -> dict:
    weak_kps = await _get_weak_knowledge_points(student_id, course_name, top_n=max_kp * 2)
    target_kps = weak_kps[:max_kp]

    all_exercises: list[dict] = []
    exclude_ids: set[str] = set()

    for ex_type, total_need in DRILL_TEMPLATE.items():
        kp_count  = len(target_kps)
        per_kp    = max(1, total_need // kp_count)
        remainder = total_need - per_kp * kp_count

        for i, kp_info in enumerate(target_kps):
            kp_name = kp_info["name"]
            need    = per_kp + (1 if i < remainder else 0)
            diff    = difficulty_override or _infer_difficulty(kp_info["mastery_level"])

            # 1. 先检索题库
            bank_items: list[dict] = []
            if not force_generate:
                bank_items = await _fetch_from_bank([kp_name], ex_type, need, exclude_ids, student_id)

            match_ratio = len(bank_items) / need if need > 0 else 1.0
            still_need  = need - len(bank_items)

            # 2. 题库不足 → LLM 补充
            llm_items: list[dict] = []
            if still_need > 0 and (match_ratio < BANK_MATCH_THRESHOLD or force_generate):
                llm_items = await _llm_generate_batch(kp_name, course_name, diff, {ex_type: still_need})
                await _cache_to_bank(llm_items, course_name)

            combined = (bank_items + llm_items)[:need]
            for item in combined:
                exclude_ids.add(item["exercise_id"])
                all_exercises.append({
                    "exercise_id":      item["exercise_id"],
                    "type":             item["exercise_type"],
                    "type_label":       _type_label(item["exercise_type"]),
                    "question":         item["question"],
                    "options":          item.get("options"),
                    "knowledge_points": item.get("knowledge_points", [kp_name]),
                    "difficulty":       item.get("difficulty", diff),
                    "from_bank":        item.get("from_bank", False),
                    "generated_by":     item.get("generated_by", "llm"),
                })

    # 排序：判断 → 填空 → 简答
    _order = {"judge": 0, "blank": 1, "short_answer": 2}
    all_exercises.sort(key=lambda x: _order.get(x["type"], 9))
    for idx, ex in enumerate(all_exercises, 1):
        ex["seq"] = idx

    by_type: dict[str, int] = {}
    for ex in all_exercises:
        lbl = ex["type_label"]
        by_type[lbl] = by_type.get(lbl, 0) + 1

    return {
        "student_id":              student_id,
        "course_name":             course_name,
        "target_knowledge_points": [k["name"] for k in target_kps],
        "mastery_context": [{
            "name":          k["name"],
            "mastery_level": round(k["mastery_level"], 3),
            "difficulty":    _infer_difficulty(k["mastery_level"]),
            "source":        k["source"],
        } for k in target_kps],
        "exercises":    all_exercises,
        "total":        len(all_exercises),
        "by_type":      by_type,
        "generated_at": datetime.utcnow().isoformat(),
    }

# ── 智能批改 ───────────────────────────────────────────────────────
async def grade_drill_answer(exercise_id: str, student_id: str, submitted_answer: str) -> dict:
    from services.intelligence.exercise.main import Exercise
    from common.integration.kimi import get_kimi_response

    async with AsyncSessionLocal() as session:
        row = await session.execute(
            select(Exercise).where(Exercise.exercise_id == exercise_id).limit(1)
        )
        ex = row.scalar_one_or_none()
        if not ex:
            return {"error": "exercise_not_found"}

        ref_answer  = ex.answer or ""
        ex_type     = ex.exercise_type
        question    = ex.question
        kps         = ex.knowledge_points or []
        explanation = ex.explanation or ""

        ex.is_submitted     = 1
        ex.submitted_answer = submitted_answer
        ex.submitted_at     = datetime.utcnow()
        await session.flush()

        is_correct = False
        score      = 0.0
        feedback   = ""
        llm_used   = False

        if ex_type == "judge":
            _map = {"true": "正确", "false": "错误", "对": "正确", "错": "错误",
                    "t": "正确", "f": "错误", "yes": "正确", "no": "错误",
                    "1": "正确", "0": "错误"}
            ref_n = _map.get(ref_answer.strip().lower(), ref_answer.strip())
            sub_n = _map.get(submitted_answer.strip().lower(), submitted_answer.strip())
            is_correct = ref_n == sub_n
            score      = 1.0 if is_correct else 0.0
            feedback   = f"{'✓ 正确' if is_correct else '✗ 错误'}。正确答案：{ref_answer}。{explanation}"

        elif ex_type == "blank":
            ref_c = re.sub(r"\s+", "", ref_answer).lower()
            sub_c = re.sub(r"\s+", "", submitted_answer).lower()
            is_correct = ref_c == sub_c
            score      = 1.0 if is_correct else 0.0
            feedback   = f"{'✓ 正确' if is_correct else '✗ 错误'}。参考答案：{ref_answer}。{explanation}"

        elif ex_type == "short_answer":
            llm_used = True
            grade_prompt = f"""请评阅以下简答题答案：

题目：{question}
参考答案：{ref_answer}
学生回答：{submitted_answer}

输出格式（合法JSON，不含代码块）：
{{"score":0.0到1.0,"is_correct":true/false,"feedback":"一句话反馈（60字内）","key_points_hit":["命中要点"]}}"""
            try:
                raw = await asyncio.wait_for(
                    get_kimi_response(
                        prompt=grade_prompt,
                        system_prompt="你是编程课助教，只输出合法JSON。",
                        model=LLM_MODEL,
                        max_tokens=400,
                        temperature=0.2,
                    ),
                    timeout=12.0,
                )
                raw  = re.sub(r"```json\s*|\s*```", "", raw).strip()
                data = json.loads(raw)
                score      = float(data.get("score", 0.5))
                is_correct = data.get("is_correct", score >= 0.6)
                feedback   = data.get("feedback", "")
            except Exception:
                # 降级：关键词覆盖率
                ref_words = set(re.findall(r"[\u4e00-\u9fa5a-zA-Z0-9]+", ref_answer.lower()))
                sub_words = set(re.findall(r"[\u4e00-\u9fa5a-zA-Z0-9]+", submitted_answer.lower()))
                hit   = len(ref_words & sub_words) / max(len(ref_words), 1)
                score = round(min(hit, 1.0), 2)
                is_correct = score >= 0.6
                feedback   = f"参考答案：{ref_answer}。关键词匹配得分：{int(score*100)}%"

        ex.is_correct = 1 if is_correct else 0
        await session.commit()

    # 触发 IRT mastery 更新（知识图谱点亮）
    try:
        from services.intelligence.evaluate.main import apply_mastery_signals
        for kp in kps:
            await apply_mastery_signals(
                student_id=student_id,
                knowledge_point=kp,
                is_correct=is_correct,
                score_ratio=score,
                source_type="incremental_drill",
                source_id=exercise_id,
            )
    except Exception:
        pass

    return {
        "exercise_id":      exercise_id,
        "is_correct":       is_correct,
        "score":            round(score, 2),
        "feedback":         feedback,
        "reference_answer": ref_answer,
        "explanation":      explanation,
        "llm_graded":       llm_used,
        "graded_at":        datetime.utcnow().isoformat(),
    }

# ── API 端点 ───────────────────────────────────────────────────────
@router.post("/drill/session")
async def create_drill_session(req: DrillRequest):
    """生成个性化增量训练包（10判断+5填空+2简答，联动学生画像+知识图谱）"""
    try:
        result = await build_drill_session(
            student_id=req.student_id,
            course_name=req.course_name or "面向对象程序设计（Java）",
            force_generate=req.force_generate,
            max_kp=req.max_knowledge_points,
            difficulty_override=req.difficulty_override,
        )
        return {"code": 200, "message": "success", "data": result}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/drill/grade")
async def grade_drill(req: GradeRequest):
    """智能批改（判断/填空精确匹配，简答LLM评分，同步更新知识图谱掌握度）"""
    try:
        result = await grade_drill_answer(req.exercise_id, req.student_id, req.submitted_answer)
        if "error" in result:
            raise HTTPException(status_code=404, detail=result["error"])
        return {"code": 200, "message": "success", "data": result}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/drill/status/{student_id}")
async def get_drill_status(student_id: str):
    """查看学生薄弱知识点状态（增量训练进度看板）"""
    try:
        weak_kps = await _get_weak_knowledge_points(student_id, "", top_n=10)
        return {
            "code": 200, "message": "success",
            "data": {"student_id": student_id, "weak_knowledge_points": weak_kps, "total_weak": len(weak_kps)},
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
