"""
题库批量填充脚本
运行方式：cd /root/autodl-tmp/ai-edu/backend && python seed_exercise_bank.py

功能：
- 针对 Java OOP 课程的所有核心知识点
- 每个知识点生成：5 道判断题 + 3 道填空题 + 2 道简答题
- 分 easy/medium/hard 三个难度各生成一批
- 将生成结果缓存到 exercises 表（student_id=bank_pool，可被所有学生共用）
- 跳过已有足量题目的知识点（增量补充，不重复）
- 并发执行（每批 3 个知识点并行，避免限速）
"""

import asyncio
import json
import re
import sys
import uuid
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

BANK_POOL_STUDENT = "bank_pool"

# Java OOP 全量知识点（覆盖课程主干）
JAVA_KPS = [
    "类与对象", "封装", "继承", "多态", "抽象类", "接口",
    "构造方法", "this关键字", "static关键字", "final关键字",
    "方法重载", "方法重写", "访问修饰符", "包与访问修饰符",
    "异常处理", "try-catch-finally", "自定义异常",
    "集合框架", "ArrayList", "HashMap", "LinkedList", "HashSet",
    "泛型编程", "泛型类", "泛型方法",
    "IO流", "文件操作", "字节流与字符流", "序列化",
    "多线程基础", "Thread类", "Runnable接口", "同步与锁",
    "Lambda表达式", "Stream API", "函数式接口",
    "设计模式基础", "单例模式", "工厂模式",
    "toString方法", "equals方法", "hashCode方法",
    "String类", "StringBuilder", "字符串操作",
    "数组", "二维数组", "数组排序",
    "Java注解", "反射机制",
]

# 每个知识点每难度生成的题数
COUNTS_PER_DIFFICULTY = {"judge": 5, "blank": 3, "short_answer": 2}
DIFFICULTIES = ["easy", "medium", "hard"]

LLM_MODEL   = "kimi-k2.5-flash"
LLM_TIMEOUT = 30.0
LLM_MAX_TOKENS = 2048

# 已有足量时跳过的阈值（每难度每题型）
SKIP_THRESHOLD = 3

COURSE = "面向对象程序设计（Java）"


async def count_existing(session, kp_name: str, ex_type: str, difficulty: str) -> int:
    """统计题库中该知识点+题型+难度已有多少题"""
    from sqlalchemy import func, select, Text
    from services.intelligence.exercise.main import Exercise

    result = await session.execute(
        select(func.count())
        .select_from(Exercise)
        .where(Exercise.exercise_type == ex_type)
        .where(Exercise.difficulty == difficulty)
        .where(func.cast(Exercise.knowledge_points, Text).ilike(f"%{kp_name}%"))
    )
    return result.scalar() or 0


async def llm_generate(kp_name: str, difficulty: str, counts: dict) -> list[dict]:
    """调用 LLM 生成一批题目"""
    from common.integration.kimi import get_kimi_response

    judge_n = counts.get("judge", 0)
    blank_n = counts.get("blank", 0)
    sa_n    = counts.get("short_answer", 0)
    total   = judge_n + blank_n + sa_n
    if total == 0:
        return []

    diff_desc = {"easy": "基础概念（直接回忆定义）", "medium": "理解与应用", "hard": "综合分析与代码设计"}.get(difficulty, "中等")

    prompt = f"""你是Java课程资深教师。针对知识点「{kp_name}」，课程《面向对象程序设计（Java）》，
难度：{difficulty}（{diff_desc}），生成以下题目：
- 判断题（type=judge）：{judge_n} 道
- 填空题（type=blank）：{blank_n} 道
- 简答题（type=short_answer）：{sa_n} 道

只输出JSON数组（不含markdown代码块），格式示例：
[
  {{"type":"judge","question":"Java中类可以继承多个父类。","answer":"错误","explanation":"Java不支持多继承，只能单继承，但可以实现多个接口。"}},
  {{"type":"blank","question":"Java中表示空引用的关键字是___。","answer":"null","explanation":"null是Java的字面量，表示空引用。"}},
  {{"type":"short_answer","question":"请简述Java封装的作用。","answer":"封装将数据和方法绑定在类中，通过访问修饰符控制外部访问，提高安全性和可维护性。","explanation":"评分要点：隐藏内部实现、访问控制、数据安全"}}
]

规则：
1. 判断题answer只能是"正确"或"错误"，至少{max(1,judge_n//2)}道为"错误"
2. 填空题每题只有一个空（___），答案1-15字以内
3. 简答题答案包含2-3个关键要点，80字以内
4. 全部题目必须精准考查「{kp_name}」，不考查无关知识
5. 题目不得与其他已知题目重复，尽量覆盖该知识点的不同侧面
6. 共 {total} 道：judge={judge_n} blank={blank_n} short_answer={sa_n}"""

    system = "你是Java教师，只输出合法JSON数组，不含任何解释或markdown。"

    try:
        raw = await asyncio.wait_for(
            get_kimi_response(
                prompt=prompt,
                system_prompt=system,
                model=LLM_MODEL,
                max_tokens=LLM_MAX_TOKENS,
                temperature=0.9,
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
                "exercise_id":      f"bank_{uuid.uuid4().hex[:14]}",
                "question":         q,
                "answer":           a,
                "explanation":      item.get("explanation", ""),
                "options":          item.get("options"),
                "knowledge_points": [kp_name],
                "exercise_type":    t,
                "difficulty":       difficulty,
            })
        return results
    except Exception as e:
        print(f"    LLM error for {kp_name}/{difficulty}: {e}")
        return []


async def save_to_db(items: list[dict]) -> int:
    """保存到 exercises 表，返回实际插入数"""
    from common.database.postgresql import AsyncSessionLocal
    from services.intelligence.exercise.main import Exercise

    if not items:
        return 0

    saved = 0
    async with AsyncSessionLocal() as session:
        for item in items:
            ex = Exercise(
                exercise_id=item["exercise_id"],
                student_id=BANK_POOL_STUDENT,
                course_name=COURSE,
                question=item["question"],
                options=item.get("options"),
                answer=item["answer"],
                explanation=item.get("explanation", ""),
                knowledge_points=item["knowledge_points"],
                exercise_type=item["exercise_type"],
                difficulty=item["difficulty"],
                is_submitted=0,
                generated_by="llm",
                created_at=datetime.utcnow(),
            )
            session.add(ex)
            saved += 1
        try:
            await session.commit()
        except Exception as e:
            await session.rollback()
            print(f"    DB save error: {e}")
            saved = 0
    return saved


async def seed_knowledge_point(kp_name: str) -> dict:
    """为单个知识点填充题库，返回统计"""
    from common.database.postgresql import AsyncSessionLocal

    stats = {"kp": kp_name, "generated": 0, "skipped": 0, "errors": 0}

    async with AsyncSessionLocal() as session:
        for diff in DIFFICULTIES:
            to_generate: dict[str, int] = {}

            for ex_type, target in COUNTS_PER_DIFFICULTY.items():
                existing = await count_existing(session, kp_name, ex_type, diff)
                need = max(0, target - existing)
                if existing >= SKIP_THRESHOLD:
                    stats["skipped"] += existing
                    need = 0
                if need > 0:
                    to_generate[ex_type] = need

            if not to_generate:
                continue

            total_need = sum(to_generate.values())
            print(f"  [{kp_name}] {diff}: 生成 judge={to_generate.get('judge',0)} blank={to_generate.get('blank',0)} sa={to_generate.get('short_answer',0)}")

            items = await llm_generate(kp_name, diff, to_generate)
            if items:
                saved = await save_to_db(items)
                stats["generated"] += saved
                print(f"  [{kp_name}] {diff}: 保存 {saved} 道 ✓")
            else:
                stats["errors"] += 1
                print(f"  [{kp_name}] {diff}: LLM 未返回有效题目 ✗")

            # 限速：每次 LLM 调用后稍等，避免触发 API 限速
            await asyncio.sleep(1.0)

    return stats


async def main():
    print("=" * 60)
    print("题库批量填充脚本 - Java OOP 课程")
    print(f"知识点数量：{len(JAVA_KPS)}")
    print(f"每知识点每难度：{COUNTS_PER_DIFFICULTY}")
    print("=" * 60)

    total_generated = 0
    total_skipped   = 0
    total_errors    = 0

    # 并发处理：每批 3 个知识点并行
    batch_size = 3
    for batch_start in range(0, len(JAVA_KPS), batch_size):
        batch = JAVA_KPS[batch_start:batch_start + batch_size]
        print(f"\n── 批次 {batch_start//batch_size + 1}：{', '.join(batch)} ──")

        tasks = [seed_knowledge_point(kp) for kp in batch]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        for res in results:
            if isinstance(res, Exception):
                print(f"  批次异常：{res}")
                total_errors += 1
            else:
                total_generated += res["generated"]
                total_skipped   += res["skipped"]
                total_errors    += res["errors"]

        # 批次间等待，避免触发 API 限速
        await asyncio.sleep(2.0)

    print("\n" + "=" * 60)
    print(f"完成！共生成并保存：{total_generated} 道题")
    print(f"已跳过（足量）：{total_skipped} 道")
    print(f"失败次数：{total_errors}")
    print("=" * 60)

    # 验证题库数量
    from common.database.postgresql import AsyncSessionLocal
    from sqlalchemy import func, select, Text
    from services.intelligence.exercise.main import Exercise

    async with AsyncSessionLocal() as session:
        for ex_type in ("judge", "blank", "short_answer", "choice"):
            r = await session.execute(
                select(func.count()).select_from(Exercise).where(Exercise.exercise_type == ex_type)
            )
            print(f"  题库 {ex_type}: {r.scalar()} 道")


if __name__ == "__main__":
    asyncio.run(main())
