"""PDF批量导入题库功能。

负责扫描PDF目录、解析题目、验证格式并批量导入题库。
优化：并发处理、解析缓存、错误重试。
"""

import os
import re
import json
import hashlib
import shutil
import logging
import asyncio
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any, Optional, Tuple

import redis.asyncio as aioredis
from common.core.config import settings
from common.database.postgresql import AsyncSessionLocal
from services.intelligence.question_bank.db_models import QuestionBank
from services.intelligence.question_bank.models import ImportResult, ImportFileResult

logger = logging.getLogger(__name__)

# Redis缓存key前缀
PDF_PARSE_CACHE_PREFIX = "pdf:parse_cache:"
PDF_PARSE_CACHE_TTL = 7 * 24 * 3600  # 7天TTL（秒）

# 默认并发数
DEFAULT_MAX_CONCURRENT = 5

# 题库PDF目录配置（若未在settings中配置则用默认值）
QUESTION_BANK_408_DIR = getattr(settings, "QUESTION_BANK_408_DIR", "data/pdf_input/408/pending")
QUESTION_BANK_408_PROCESSED_DIR = getattr(settings, "QUESTION_BANK_408_PROCESSED_DIR", "data/pdf_input/408/processed")


async def _calculate_file_md5(file_path: Path) -> str:
    """计算文件的MD5值。"""
    md5_hash = hashlib.md5()
    try:
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                md5_hash.update(chunk)
        return md5_hash.hexdigest()
    except Exception as e:
        logger.warning(f"计算文件MD5失败: {file_path}, 错误: {e}")
        return ""


async def _get_parse_cache(file_md5: str) -> Optional[Dict[str, Any]]:
    """从Redis获取PDF解析缓存。"""
    try:
        redis_client = aioredis.from_url(
            settings.get_redis_url(),
            decode_responses=True,
            socket_connect_timeout=3,
            socket_timeout=3
        )
        key = f"{PDF_PARSE_CACHE_PREFIX}{file_md5}"
        cached = await redis_client.get(key)
        await redis_client.close()
        if cached:
            logger.debug(f"PDF解析缓存命中: {file_md5[:8]}...")
            return json.loads(cached)
        return None
    except Exception as e:
        logger.warning(f"获取PDF解析缓存失败: {e}")
        return None


async def _set_parse_cache(file_md5: str, result: Dict[str, Any]) -> None:
    """将PDF解析结果保存到Redis缓存。"""
    try:
        redis_client = aioredis.from_url(
            settings.get_redis_url(),
            decode_responses=True,
            socket_connect_timeout=3,
            socket_timeout=3
        )
        key = f"{PDF_PARSE_CACHE_PREFIX}{file_md5}"
        await redis_client.setex(
            key,
            PDF_PARSE_CACHE_TTL,
            json.dumps(result, ensure_ascii=False)
        )
        await redis_client.close()
        logger.debug(f"PDF解析缓存已设置: {file_md5[:8]}..., TTL={PDF_PARSE_CACHE_TTL}s")
    except Exception as e:
        logger.warning(f"设置PDF解析缓存失败: {e}")


def scan_pdf_directory(directory: Optional[str] = None) -> List[Path]:
    """扫描目录下所有PDF文件。

    Args:
        directory: PDF目录路径，默认使用 QUESTION_BANK_408_DIR

    Returns:
        PDF文件路径列表
    """
    pdf_dir = Path(directory or QUESTION_BANK_408_DIR)
    if not pdf_dir.exists():
        logger.warning(f"PDF目录不存在: {pdf_dir}")
        return []

    pdf_files = sorted(pdf_dir.glob("*.pdf"))
    logger.info(f"扫描到 {len(pdf_files)} 个PDF文件")
    return pdf_files


async def batch_import_pdfs(
    directory: Optional[str] = None,
    move_processed: bool = True,
    max_concurrent: int = DEFAULT_MAX_CONCURRENT,
) -> ImportResult:
    """批量解析PDF并导入题库。

    优化：
    1. 异步批量解析（并发处理多个PDF，最多max_concurrent个）
    2. 解析结果缓存（相同PDF不重复解析，基于文件MD5）
    3. 错误重试（单个PDF失败不影响整体，重试2次）
    4. 返回详细统计

    Args:
        directory: PDF目录路径
        move_processed: 是否移动已处理文件到processed目录
        max_concurrent: 最大并发数，默认5

    Returns:
        导入结果统计
    """
    pdf_files = scan_pdf_directory(directory)
    if not pdf_files:
        return ImportResult(total_files=0, failed_files=["未找到PDF文件"])

    result = ImportResult(total_files=len(pdf_files))
    processed_dir = Path(QUESTION_BANK_408_PROCESSED_DIR)
    processed_dir.mkdir(parents=True, exist_ok=True)

    semaphore = asyncio.Semaphore(max_concurrent)

    async def process_single_with_semaphore(pdf_path: Path):
        async with semaphore:
            return await _import_with_retry_and_cache(pdf_path, move_processed, processed_dir)

    tasks = [process_single_with_semaphore(pdf_path) for pdf_path in pdf_files]
    file_results = await asyncio.gather(*tasks, return_exceptions=True)

    for file_result in file_results:
        if isinstance(file_result, Exception):
            result.failed_count += 1
            result.failed_files.append("unknown")
            result.details.append({
                "filename": "unknown",
                "success": False,
                "question_count": 0,
                "error": str(file_result),
            })
            logger.error(f"PDF处理异常: {file_result}", exc_info=True)
        elif isinstance(file_result, ImportFileResult):
            result.details.append(file_result.model_dump())
            if file_result.success:
                result.success_count += 1
                result.imported_questions += file_result.question_count
            else:
                result.failed_count += 1
                result.failed_files.append(file_result.filename)
                logger.error(f"导入失败: {file_result.filename} - {file_result.error}")

    logger.info(
        f"批量导入完成: 总文件={result.total_files}, "
        f"成功={result.success_count}, 失败={result.failed_count}, "
        f"导入题目={result.imported_questions}"
    )
    return result


async def _import_with_retry_and_cache(
    pdf_path: Path,
    move_processed: bool,
    processed_dir: Path,
    max_retries: int = 2,
) -> ImportFileResult:
    """带缓存和重试的单个PDF导入。"""
    file_md5 = await _calculate_file_md5(pdf_path)

    if file_md5:
        cached_result = await _get_parse_cache(file_md5)
        if cached_result:
            logger.info(f"使用缓存结果: {pdf_path.name} (MD5: {file_md5[:8]}...)")
            if move_processed and pdf_path.exists():
                dest = processed_dir / pdf_path.name
                shutil.move(str(pdf_path), str(dest))
                logger.info(f"已移动文件（缓存命中）: {pdf_path.name} -> {dest}")
            return ImportFileResult(
                filename=pdf_path.name,
                success=True,
                question_count=cached_result.get("question_count", 0),
            )

    last_error = None
    for attempt in range(max_retries + 1):
        try:
            file_result = await import_single_pdf(pdf_path)
            if file_result.success and file_md5:
                await _set_parse_cache(file_md5, {
                    "question_count": file_result.question_count,
                    "filename": pdf_path.name,
                })
            if file_result.success and move_processed and pdf_path.exists():
                dest = processed_dir / pdf_path.name
                shutil.move(str(pdf_path), str(dest))
                logger.info(f"已移动文件: {pdf_path.name} -> {dest}")
            return file_result
        except Exception as e:
            last_error = e
            logger.warning(
                f"PDF导入第{attempt + 1}次尝试失败: {pdf_path.name}, 错误: {e}"
            )
            if attempt < max_retries:
                wait_time = 2 ** attempt
                logger.info(f"等待{wait_time}秒后重试: {pdf_path.name}")
                await asyncio.sleep(wait_time)

    error_msg = str(last_error) if last_error else "未知错误"
    logger.error(f"PDF导入最终失败（已重试{max_retries + 1}次）: {pdf_path.name} - {error_msg}")
    return ImportFileResult(
        filename=pdf_path.name,
        success=False,
        error=error_msg,
    )


async def import_single_pdf(pdf_path: Path) -> ImportFileResult:
    """导入单个PDF文件。

    流程: PDF解析 -> LayoutAnalyzer解析 -> 提取题目 -> 验证格式 -> 批量插入

    Args:
        pdf_path: PDF文件路径

    Returns:
        单个文件导入结果
    """
    try:
        from services.intelligence.parse.layout_analyzer import LayoutAnalyzer

        analyzer = LayoutAnalyzer()
        layout_result = await analyzer.analyze_pdf(str(pdf_path))

        if not layout_result.all_text.strip():
            return ImportFileResult(
                filename=pdf_path.name,
                success=False,
                error="PDF内容为空或无法解析",
            )

        questions = _extract_questions_from_layout(layout_result, pdf_path.name)

        if not questions:
            return ImportFileResult(
                filename=pdf_path.name,
                success=False,
                error="未识别到有效题目",
            )

        imported_count = await _batch_insert_questions(questions)

        logger.info(f"成功导入 {pdf_path.name}: {imported_count} 道题目")
        return ImportFileResult(
            filename=pdf_path.name,
            success=True,
            question_count=imported_count,
        )

    except Exception as e:
        logger.error(f"导入PDF失败: {pdf_path.name} - {e}", exc_info=True)
        return ImportFileResult(
            filename=pdf_path.name,
            success=False,
            error=str(e),
        )


def _extract_questions_from_layout(layout_result: Any, source_file: str) -> List[Dict[str, Any]]:
    """从排版分析结果中提取题目。"""
    from typing import Any
    questions = []
    text = layout_result.all_text

    question_pattern = re.compile(
        r'(?:^|\n)\s*(?:(?:第\s*)?\d+[\s.、.．]|【\d+】|[\(（]\d+[\)）]|(?:第[一二三四五六七八九十]+[题、])|【(?!第))\s*',
        re.MULTILINE,
    )

    matches = list(question_pattern.finditer(text))
    if not matches:
        blocks = re.split(r'\n\s*\n', text)
        for block in blocks:
            block = block.strip()
            if len(block) > 20 and _looks_like_question(block):
                q = _parse_question_block(block, source_file)
                if q:
                    questions.append(q)
    else:
        for i, match in enumerate(matches):
            start = match.end()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            block = text[start:end].strip()
            if block and len(block) > 10:
                q = _parse_question_block(block, source_file)
                if q:
                    questions.append(q)

    return questions


def _looks_like_question(block: str) -> bool:
    """判断文本块是否像题目。"""
    if re.search(r'[A-D][.、．\s]', block):
        return True
    if re.search(r'答案[：:]|参考答案[：:]|正确答案[：:]', block):
        return True
    if re.search(r'^\d+[.、、]', block, re.MULTILINE):
        return True
    return False


def _parse_question_block(block: str, source_file: str) -> Optional[Dict[str, Any]]:
    """解析单个题目块，提取结构化信息。"""
    block = block.strip()
    if not block or len(block) < 10:
        return None

    question_type = _detect_question_type(block)
    difficulty = _detect_difficulty(block)

    options = None
    answer = ""

    if question_type == "choice":
        options, answer = _extract_options_and_answer(block)

    knowledge_points = _extract_knowledge_points(block)
    question_text = _clean_question_text(block)

    return {
        "question_text": question_text,
        "question_type": question_type,
        "difficulty": difficulty,
        "knowledge_points": knowledge_points,
        "options": options,
        "answer": answer,
        "explanation": "",
        "source": "pdf_import",
        "source_file": source_file,
        "is_ai_generated": False,
    }


def _detect_question_type(block: str) -> str:
    """检测题目类型。"""
    if re.search(r'[A-D][.、．\s]', block):
        return "choice"
    if re.search(r'答案[：:]\s*[A-D]', block):
        return "choice"
    if re.search(r'^填空题|填空题[：:]', block, re.MULTILINE):
        return "blank"
    if re.search(r'_{3,}', block):
        return "blank"
    if re.search(r'^简答题|^论述题|^计算题|^分析题', block, re.MULTILINE):
        return "short"
    first_lines = '\n'.join(block.split('\n')[:3])
    if any(kw in first_lines for kw in ["简答", "说明", "分析", "论述", "解答", "计算"]):
        return "short"
    if len(block) < 150 and any(kw in block for kw in ["正确", "错误", "对", "错", "是", "否"]):
        return "judge"
    return "choice"


def _detect_difficulty(block: str) -> str:
    """检测题目难度。"""
    hard_words = ["分析", "设计", "综合", "比较", "评价", "证明", "推导", "复杂"]
    easy_words = ["判断", "选择", "填空", "基础", "简单"]
    hard_count = sum(1 for w in hard_words if w in block)
    easy_count = sum(1 for w in easy_words if w in block)
    if hard_count > easy_count + 1:
        return "hard"
    elif easy_count > hard_count + 1:
        return "easy"
    return "medium"


def _extract_options_and_answer(block: str) -> Tuple[Optional[List[str]], str]:
    """提取选择题选项和答案。"""
    options = []
    option_pattern = re.compile(r'([A-D])[.、．]\s*([^\n]+)')
    matches = option_pattern.findall(block)
    if matches:
        options = [f"{letter}. {content.strip()}" for letter, content in matches]
        answer = _extract_answer_from_block(block)
        return options, answer
    return None, ""


def _extract_answer_from_block(block: str) -> str:
    """从题目块中提取答案。"""
    answer_patterns = [
        r'答案[：:]\s*([A-D])',
        r'正确答案[：:]\s*([A-D])',
        r'参考答案[：:]\s*([A-D])',
        r'[（(]答案[)）]\s*([A-D])',
    ]
    for pattern in answer_patterns:
        match = re.search(pattern, block)
        if match:
            return match.group(1)
    return ""


def _extract_knowledge_points(block: str) -> List[str]:
    """提取知识点关键词。"""
    knowledge_keywords_map = {
        "数据结构": ["数组", "链表", "栈", "队列", "树", "图", "哈希", "堆"],
        "操作系统": ["进程", "线程", "死锁", "内存管理", "分页", "分段", "调度"],
        "计算机网络": ["TCP", "UDP", "HTTP", "IP", "路由", "DNS", "协议"],
        "计算机组成": ["CPU", "指令", "cache", "总线", "寄存器", "ALU"],
        "算法": ["排序", "查找", "递归", "动态规划", "贪心", "分治"],
        "数据库": ["SQL", "事务", "索引", "范式", "连接"],
    }
    found_kps = []
    for kp, keywords in knowledge_keywords_map.items():
        if any(kw in block for kw in keywords):
            found_kps.append(kp)
    return found_kps if found_kps else ["408计算机基础"]


def _clean_question_text(block: str) -> str:
    """清理题目文本，移除答案和解析部分。"""
    for pattern in [
        r'\n答案[：:].*?$',
        r'\n正确答案[：:].*?$',
        r'\n解析[：:].*?$',
        r'\n参考答案[：:].*?$',
    ]:
        block = re.sub(pattern, '', block, flags=re.MULTILINE | re.DOTALL)
    return block.strip()[:2000]


async def _batch_insert_questions(questions: List[Dict[str, Any]]) -> int:
    """批量插入题目到数据库。"""
    if not questions:
        return 0

    inserted = 0
    for q in questions:
        async with AsyncSessionLocal() as session:
            try:
                from sqlalchemy import select
                stmt = select(QuestionBank).where(
                    QuestionBank.question_text == q["question_text"][:500],
                    QuestionBank.source_file == q.get("source_file"),
                )
                result = await session.execute(stmt)
                existing = result.scalar_one_or_none()
                if existing:
                    logger.debug(f"跳过重复题目: {q['question_text'][:50]}...")
                    continue

                import uuid
                question = QuestionBank(
                    id=str(uuid.uuid4()),
                    question_text=q["question_text"],
                    question_type=q["question_type"],
                    difficulty=q["difficulty"],
                    knowledge_points=q.get("knowledge_points", []),
                    options=q.get("options"),
                    answer=q.get("answer", ""),
                    explanation=q.get("explanation", ""),
                    source=q.get("source", "pdf_import"),
                    source_file=q.get("source_file"),
                    is_ai_generated=q.get("is_ai_generated", False),
                )
                session.add(question)
                await session.commit()
                inserted += 1

            except Exception as e:
                logger.warning(f"插入题目失败: {e}")
                await session.rollback()
                continue

    logger.info(f"批量插入完成: {inserted} 道题目")
    return inserted
