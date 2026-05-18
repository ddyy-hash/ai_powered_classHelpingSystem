"""
文本分词与语义边界检测工具。

默认使用 `o200k_base` 编码，该编码适用于当前主流 OpenAI 模型。
"""

import logging
import re
from typing import List, Optional, Tuple

import tiktoken


def count_tokens(text: str) -> int:
    """
    使用 `o200k_base` 编码统计文本 token 数量。

    参数：
        text: 待分词文本

    返回：
        文本对应的 token 数量

    异常：
        ValueError: 当输入不是字符串时抛出
    """
    if not isinstance(text, str):
        raise ValueError("Input parameter must be a string")

    # 初始化 o200k_base 分词器
    encoding = tiktoken.get_encoding("o200k_base")

    # 统计 token 数量
    tokens = encoding.encode(text)
    return len(tokens)


def find_soft_boundary(text: str, target_pos: int, max_shift: int) -> Optional[int]:
    """
    在文本中查找距离目标位置最近的语义边界，用于软切分。

    优先级从高到低如下：
    1. 章节边界，例如标题
    2. 段落边界，例如双换行、代码块结束
    3. 句子边界，例如句号、问号、感叹号
    4. 短语边界，例如逗号、冒号、分号
    5. 单词边界，例如空格，作为兜底方案

    参数：
        text: 原始文本
        target_pos: 目标字符位置
        max_shift: 允许偏移的最大字符数

    返回：
        语义边界所在字符位置；未找到时返回 `None`
    """
    if not isinstance(text, str) or len(text) == 0:
        return None

    if target_pos < 0 or target_pos > len(text):
        return None

    if max_shift < 0:
        return None

    # 定义搜索范围
    start_pos = max(0, target_pos - max_shift)
    end_pos = min(len(text), target_pos + max_shift)

    # 定义边界层级与权重，权重越小表示边界质量越高
    boundary_types = {
        "section": {"weight": 1, "candidates": []},
        "paragraph": {"weight": 2, "candidates": []},
        "sentence": {"weight": 3, "candidates": []},
        "phrase": {"weight": 4, "candidates": []},
        "word": {"weight": 5, "candidates": []},
    }

    # 1. 章节边界（优先级最高）
    # HTML 标题
    for match in re.finditer(r"</h[1-6]>\s*(?=\n|$)", text, re.IGNORECASE):
        pos = match.end()
        if start_pos <= pos <= end_pos:
            boundary_types["section"]["candidates"].append(pos)

    # Markdown 标题
    for match in re.finditer(r"(?:^|\n)(#{1,6})\s+.*?(?=\n|$)", text):
        pos = match.end()
        if start_pos <= pos <= end_pos:
            boundary_types["section"]["candidates"].append(pos)

    # 普通文本标题
    section_pattern = (
        r"(?:^|\n)(?:Глава|Параграф|Часть|Chapter|Section|Раздел|Урок|Тема)" r"\s+.*?(?=\n|$)"
    )
    for match in re.finditer(section_pattern, text, re.IGNORECASE | re.MULTILINE):
        pos = match.end()
        if start_pos <= pos <= end_pos:
            boundary_types["section"]["candidates"].append(pos)

    # 2. 段落边界
    # 双换行
    for match in re.finditer(r"\n\n+", text):
        pos = match.end()
        if start_pos <= pos <= end_pos:
            boundary_types["paragraph"]["candidates"].append(pos)

    # 代码块结束
    for match in re.finditer(r"(?:^|\n)```\s*(?=\n|$)", text):
        pos = match.end()
        if start_pos <= pos <= end_pos:
            boundary_types["paragraph"]["candidates"].append(pos)

    # 公式块结束
    for match in re.finditer(r"(?:^|\n)\$\$\s*(?=\n|$)", text):
        pos = match.end()
        if start_pos <= pos <= end_pos:
            boundary_types["paragraph"]["candidates"].append(pos)

    # HTML/Markdown 链接结束位置
    for match in re.finditer(r"</a>|\]\([^)]+\)", text):
        pos = match.end()
        if start_pos <= pos <= end_pos:
            boundary_types["paragraph"]["candidates"].append(pos)

    # 3. 句子边界
    # 句末位置
    for match in re.finditer(r"[.!?]\s+", text):
        pos = match.end()
        if start_pos <= pos <= end_pos:
            # 排除缩写带来的误判
            before_pos = match.start()
            if before_pos > 0:
                # 使用简单规则识别常见缩写
                word_before = text[max(0, before_pos - 10) : before_pos].strip()
                if not word_before.endswith(
                    (
                        "Dr",
                        "Mr",
                        "Mrs",
                        "Ms",
                        "Prof",
                        "St",
                        "vs",
                        "etc",
                        "т.д",
                        "т.п",
                        "и.д",
                        "и.п",
                    )
                ):
                    boundary_types["sentence"]["candidates"].append(pos)

    # 分号后也可视为句子边界
    for match in re.finditer(r";\s+", text):
        pos = match.end()
        if start_pos <= pos <= end_pos:
            boundary_types["sentence"]["candidates"].append(pos)

    # 4. 短语边界
    # 逗号
    for match in re.finditer(r",\s+", text):
        pos = match.end()
        if start_pos <= pos <= end_pos:
            boundary_types["phrase"]["candidates"].append(pos)

    # 冒号
    for match in re.finditer(r":\s+", text):
        pos = match.end()
        if start_pos <= pos <= end_pos:
            boundary_types["phrase"]["candidates"].append(pos)

    # 破折号或连接短横线
    for match in re.finditer(r"\s+[—–-]\s+", text):
        pos = match.end()
        if start_pos <= pos <= end_pos:
            boundary_types["phrase"]["candidates"].append(pos)

    # 5. 单词边界，作为最终兜底方案
    for match in re.finditer(r"\s+", text):
        pos = match.end()
        if start_pos <= pos <= end_pos:
            boundary_types["word"]["candidates"].append(pos)

    # 综合优先级与距离，选择最优边界
    best_boundary = None
    best_score = float("inf")

    for boundary_type, data in boundary_types.items():
        weight = data["weight"]
        candidates = data["candidates"]

        # 去重
        candidates = list(set(candidates))

        for pos in candidates:
            # 分数 = 权重 * 距离，分数越小越优
            distance = abs(pos - target_pos)
            score = weight * distance

            # 轻微偏向目标位置之后的边界，减少截断正文内容的概率
            if pos > target_pos:
                score *= 0.9

            if score < best_score:
                best_score = score
                best_boundary = pos

    return best_boundary


def _build_token_char_mapping(tokens: List[int], encoding) -> dict:
    """
    建立 token 索引到字符位置的映射表。

    参数：
        tokens: token ID 列表
        encoding: `tiktoken` 编码器对象

    返回：
        token 索引到字符位置的映射字典
    """
    token_to_char = {0: 0}

    for i in range(1, len(tokens) + 1):
        # 通过解码前缀计算字符位置
        # 这种方式比逐个 token 单独解码更准确
        prefix = encoding.decode(tokens[:i])
        token_to_char[i] = len(prefix)

    return token_to_char


def _get_text_at_boundary(decoded_text: str, char_pos: int) -> tuple:
    """
    按指定字符位置拆分已解码文本。

    参数：
        decoded_text: 已解码文本
        char_pos: 拆分位置对应的字符索引

    返回：
        `(text_before, text_after)` 元组
    """
    return decoded_text[:char_pos], decoded_text[char_pos:]


def find_boundary_candidates(
    decoded_text: str, target_char_pos: int, max_char_shift: int
) -> List[Tuple[int, str]]:
    """
    按优先级查找候选边界位置。

    关键变化：边界优先落在标题之前，而不是标题之后。
    这里通过前瞻表达式 `(?=...)` 定位模式出现前的位置。

    优先级说明：
        1: 标题前边界，质量最高
        2: 小标题前边界或段落后边界
        3: 句子后边界
        4: 行结束边界
        5: 短语后边界
        6: 单词之间的边界，作为兜底方案

    参数：
        decoded_text: 已解码的文本
        target_char_pos: 目标字符位置
        max_char_shift: 相对目标位置允许偏移的最大字符数

    返回：
        候选边界列表，元素格式为 `(position, boundary_type)`，
        并按分数 `(priority * 1000 + distance)` 排序。
    """
    candidates = []

    start_pos = max(0, target_char_pos - max_char_shift)
    end_pos = min(len(decoded_text), target_char_pos + max_char_shift)

    # 优先级 1：标题前边界，通常最稳定
    # 使用前瞻 `(?=...)` 定位标题出现之前的位置

    # HTML 标题前
    for match in re.finditer(r"(?:^|\n)(?=<h[1-6][^>]*>)", decoded_text):
        pos = match.end()  # Position after \n and before <h1>
        if start_pos <= pos <= end_pos:
            candidates.append((pos, 1, "html_header"))

    # Markdown 标题前
    for match in re.finditer(r"(?:^|\n)(?=#{1,6}\s+)", decoded_text):
        pos = match.end()  # Position after \n and before #
        if start_pos <= pos <= end_pos:
            candidates.append((pos, 1, "markdown_header"))

    # 普通文本标题前，兼容俄文与英文标题关键词
    pattern = r"(?:^|\n)(?=(?:Глава|Параграф|Часть|Chapter|Section|Раздел|Урок|Тема)\s+)"
    for match in re.finditer(pattern, decoded_text, re.IGNORECASE):
        pos = match.end()
        if start_pos <= pos <= end_pos:
            candidates.append((pos, 1, "text_header"))

    # 优先级 2：小标题前边界与段落后边界
    # H2-H4 小标题前
    for match in re.finditer(r"(?:^|\n)(?=#{2,4}\s+)", decoded_text):
        pos = match.end()
        if start_pos <= pos <= end_pos:
            candidates.append((pos, 2, "subheader"))

    # 双换行之后，视为段落结束
    for match in re.finditer(r"\n\n+", decoded_text):
        pos = match.end()
        if start_pos <= pos <= end_pos:
            candidates.append((pos, 2, "paragraph"))

    # 代码块结束之后
    for match in re.finditer(r"```\s*\n", decoded_text):
        pos = match.end()
        if start_pos <= pos <= end_pos:
            candidates.append((pos, 2, "code_block_end"))

    # 优先级 3：句子结束之后
    for match in re.finditer(r"[.!?]\s+", decoded_text):
        pos = match.end()
        if start_pos <= pos <= end_pos:
            # 排除缩写误判
            before = decoded_text[max(0, match.start() - 10) : match.start()]
            if not before.endswith(
                ("Dr", "Mr", "Mrs", "Ms", "Prof", "St", "vs", "etc", "т.д", "т.п", "и.д", "и.п")
            ):
                candidates.append((pos, 3, "sentence"))

    # 优先级 4：单行换行之后
    for match in re.finditer(r"\n", decoded_text):
        pos = match.end()
        if start_pos <= pos <= end_pos:
            candidates.append((pos, 4, "line"))

    # 优先级 5：短语结束之后，例如逗号、分号、冒号
    for match in re.finditer(r"[,;:]\s+", decoded_text):
        pos = match.end()
        if start_pos <= pos <= end_pos:
            candidates.append((pos, 5, "phrase"))

    # 优先级 6：单词之间，作为兜底边界
    for match in re.finditer(r"\s+", decoded_text):
        pos = match.end()
        if start_pos <= pos <= end_pos:
            candidates.append((pos, 6, "word"))

    # 按分数排序，公式为 `priority * 1000 + distance`
    scored_candidates = []
    for pos, priority, boundary_type in candidates:
        distance = abs(pos - target_char_pos)
        score = priority * 1000 + distance  # 优先级影响大于距离
        scored_candidates.append((score, pos, boundary_type))

    scored_candidates.sort()

    # 仅返回前 50 个候选，避免后续检查过多
    return [(pos, boundary_type) for _, pos, boundary_type in scored_candidates[:50]]


def find_safe_token_boundary(
    text: str, tokens: List[int], encoding, target_token_pos: int, max_shift_tokens: int
) -> Tuple[int, str]:
    """
    在 token 级别寻找安全切分边界，并优先检查高质量候选位置。

    关键优化点：
    - 只对工作区间解码一次并建立映射
    - 使用 `find_boundary_candidates()` 优先筛选候选位置，而不是遍历所有位置
    - 优先选择标题前的边界

    参数：
        text: 原始文本，当前未直接使用，仅为兼容旧接口保留
        tokens: token 列表
        encoding: `tiktoken` 编码器对象
        target_token_pos: 目标 token 位置
        max_shift_tokens: 允许偏移的最大 token 数

    返回：
        `(安全切分位置, 边界类型)` 元组
    """
    # 处理边界情况
    if len(tokens) == 0:
        return 0, "empty"

    # 目标位置小于 0 时，优先回退到文本起点
    if target_token_pos < 0:
        # 若目标位置虽为负数，但仍落在可回退范围内，则在起点附近继续搜索
        if target_token_pos + max_shift_tokens >= 0:
            # 在文本起点附近的合法范围内搜索
            original_target = target_token_pos
            target_token_pos = 0
        else:
            # 目标位置离起点过远，直接切在起点
            return 0, "edge"
    else:
        original_target = target_token_pos

    if target_token_pos > len(tokens):
        target_token_pos = len(tokens)
        original_target = target_token_pos

    # 计算允许搜索的 token 范围
    start_pos = max(0, target_token_pos - max_shift_tokens)
    end_pos = min(len(tokens), target_token_pos + max_shift_tokens)

    # 优化：仅对工作区间解码一次
    working_tokens = tokens[start_pos : end_pos + 1]
    decoded_text = encoding.decode(working_tokens)

    # 为解码后的文本建立 token 索引到字符索引的映射
    token_to_char = {}
    for i in range(len(working_tokens) + 1):
        # 将每个 token 边界映射到对应字符位置
        if i == 0:
            token_to_char[0] = 0
        elif i == len(working_tokens):
            token_to_char[i] = len(decoded_text)
        else:
            # 通过解码前缀计算当前位置对应的字符索引
            prefix = encoding.decode(working_tokens[:i])
            token_to_char[i] = len(prefix)

    # 建立反向映射：字符位置到最近的局部 token 位置
    char_to_token = {}
    for local_token, char_pos in token_to_char.items():
        char_to_token[char_pos] = local_token

    # 计算目标 token 在解码文本中的字符位置
    target_local_token = target_token_pos - start_pos
    if target_local_token in token_to_char:
        target_char_pos = token_to_char[target_local_token]
    else:
        target_char_pos = len(decoded_text) // 2

    # 获取高质量候选边界
    max_char_shift = max_shift_tokens * 4  # 近似按每个 token 约 4 个字符估算
    candidates = find_boundary_candidates(decoded_text, target_char_pos, max_char_shift)

    best_pos = target_token_pos
    best_score = float("inf")
    best_type = "none"

    # 如果已经筛出候选边界，则优先检查这些位置
    if candidates:
        # 排序后便于按字符位置查找最近的 token 边界
        sorted_char_positions = sorted(char_to_token.keys())

        for char_pos, boundary_type in candidates:
            # 为当前字符位置寻找最近的 token 边界
            local_token = None

            # 优先使用精确匹配
            if char_pos in char_to_token:
                local_token = char_to_token[char_pos]
            else:
                # 否则回退到最近的 token 边界
                for i, cp in enumerate(sorted_char_positions):
                    if cp >= char_pos:
                        # 比较前后两个候选边界，取更接近当前位置的那个
                        if i > 0 and (cp - char_pos) > (char_pos - sorted_char_positions[i - 1]):
                            local_token = char_to_token[sorted_char_positions[i - 1]]
                        else:
                            local_token = char_to_token[cp]
                        break
                if local_token is None and sorted_char_positions:
                    local_token = char_to_token[sorted_char_positions[-1]]

            if local_token is None:
                continue

            global_pos = start_pos + local_token

            # 保证候选位置仍在允许的搜索范围内
            if abs(global_pos - original_target) > max_shift_tokens:
                continue

            # 从缓存文本中取出切分点前后的内容
            actual_char_pos = token_to_char[local_token]
            text_before = decoded_text[:actual_char_pos]
            text_after = decoded_text[actual_char_pos:]

            # 使用缓存文本判断该位置是否安全
            if is_safe_cut_position(
                text=None,
                tokens=None,
                encoding=None,
                pos=global_pos,
                text_before=text_before,
                text_after=text_after,
            ):
                # 根据边界类型优先级计算得分
                priority = {
                    "html_header": 1,
                    "markdown_header": 1,
                    "text_header": 1,
                    "subheader": 2,
                    "paragraph": 2,
                    "code_block_end": 2,
                    "sentence": 3,
                    "line": 4,
                    "phrase": 5,
                    "word": 6,
                }.get(boundary_type, 7)

                distance = abs(global_pos - target_token_pos)
                score = priority * 1000 + distance

                if score < best_score:
                    best_score = score
                    best_pos = global_pos
                    best_type = boundary_type

    # 若未找到合适候选，则回退到遍历所有位置的原始策略
    if best_type == "none":
        for local_pos in range(len(working_tokens) + 1):
            global_pos = start_pos + local_pos

            # 保证与原始目标位置的偏移仍在允许范围内
            if abs(global_pos - original_target) > max_shift_tokens:
                continue

            # 从缓存文本中取出切分点前后的内容
            char_pos = token_to_char[local_pos]
            text_before = decoded_text[:char_pos]
            text_after = decoded_text[char_pos:]

            # 使用缓存文本判断该位置是否安全
            if is_safe_cut_position(
                text=None,
                tokens=None,
                encoding=None,
                pos=global_pos,
                text_before=text_before,
                text_after=text_after,
            ):
                # 使用缓存文本评估该边界质量
                score = evaluate_boundary_quality(
                    text=None,
                    tokens=None,
                    encoding=None,
                    pos=global_pos,
                    text_before=text_before,
                    text_after=text_after,
                )

                # 加入与目标位置的距离惩罚
                distance_penalty = abs(global_pos - target_token_pos)
                total_score = score + distance_penalty * 0.1

                if total_score < best_score:
                    best_score = total_score
                    best_pos = global_pos
                    best_type = "fallback"

    return best_pos, best_type


def find_safe_token_boundary_with_fallback(
    text: str,
    tokens: List[int],
    encoding,
    target_token_pos: int,
    max_shift_tokens: int,
    max_tokens: int,
) -> int:
    """
    为大块文本查找安全边界，并在常规搜索失败时启用扩展回退策略。

    如果常规范围内找不到安全边界，则把搜索范围扩展到窗口大小的 30%。
    该函数只返回位置，便于兼容 `slice_text_with_window` 的旧调用方式。

    参数：
        text: 原始文本，当前未直接使用，仅为兼容旧接口保留
        tokens: token 列表
        encoding: `tiktoken` 编码器对象
        target_token_pos: 目标 token 位置
        max_shift_tokens: 常规搜索允许的最大偏移
        max_tokens: 当前窗口大小，用于计算扩展搜索范围

    返回：
        安全切分位置对应的 token 索引
    """
    # 先执行常规范围内的搜索
    best_pos, best_type = find_safe_token_boundary(
        text, tokens, encoding, target_token_pos, max_shift_tokens
    )

    # 若找到可用边界，则记录日志并直接返回
    if best_type not in ("none", "empty", "edge"):
        shift = best_pos - target_token_pos
        if shift != 0:
            logging.info(f"Soft boundary found: shift {shift:+d} tokens")
            if logging.getLogger().isEnabledFor(logging.DEBUG):
                logging.debug(f"Boundary type: {best_type}")
        return best_pos

    # 再次确认当前位置是否确实安全
    if best_pos != target_token_pos and best_pos > 0 and best_pos < len(tokens):
        text_before = encoding.decode(tokens[:best_pos])
        text_after = encoding.decode(tokens[best_pos:])

        if is_safe_cut_position(
            text=None,
            tokens=None,
            encoding=None,
            pos=best_pos,
            text_before=text_before,
            text_after=text_after,
        ):
            return best_pos

    # 回退策略：扩大搜索范围
    logging.warning(f"No safe boundary found at position {target_token_pos}, expanding search")

    # 最多扩展到窗口大小的 30%
    extended_shift = int(max_tokens * 0.3)

    # 优先向后搜索，尽量避免截断正在展开的内容
    for offset in range(max_shift_tokens + 1, extended_shift, 10):
        test_pos = min(len(tokens), target_token_pos + offset)
        if test_pos < len(tokens):
            text_before = encoding.decode(tokens[:test_pos])
            text_after = encoding.decode(tokens[test_pos:])

            if is_safe_cut_position(
                text=None,
                tokens=None,
                encoding=None,
                pos=test_pos,
                text_before=text_before,
                text_after=text_after,
            ):
                logging.info(
                    f"Extended boundary found: shift {test_pos - target_token_pos:+d} tokens"
                )
                return test_pos

    # 若向后搜索失败，再尝试向前搜索
    for offset in range(max_shift_tokens + 1, extended_shift, 10):
        test_pos = max(0, target_token_pos - offset)
        if test_pos > 0:
            text_before = encoding.decode(tokens[:test_pos])
            text_after = encoding.decode(tokens[test_pos:])

            if is_safe_cut_position(
                text=None,
                tokens=None,
                encoding=None,
                pos=test_pos,
                text_before=text_before,
                text_after=text_after,
            ):
                logging.info(
                    f"Extended boundary found: shift {test_pos - target_token_pos:+d} tokens"
                )
                return test_pos

    # 最终兜底：直接切在常规搜索区间的末尾
    fallback_pos = min(len(tokens), target_token_pos + max_shift_tokens)
    logging.warning(f"Forcing boundary at position {fallback_pos} (no safe position found)")
    return fallback_pos


def is_safe_cut_position(
    text: Optional[str] = None,
    tokens: Optional[List[int]] = None,
    encoding=None,
    pos: Optional[int] = None,
    text_before: Optional[str] = None,
    text_after: Optional[str] = None,
) -> bool:
    """
    判断给定 token 位置是否适合作为切分点。

    如果已经提供 `text_before` 和 `text_after`，则直接使用缓存文本。
    否则回退到旧模式，从 token 序列中现场解码。

    参数：
        text: 原始文本，当前未直接使用
        tokens: token 列表
        encoding: `tiktoken` 编码器对象
        pos: token 位置
        text_before: 边界前的预解码文本
        text_after: 边界后的预解码文本

    返回：
        若该位置安全可切分则返回 `True`
    """
    # 使用缓存文本模式
    if text_before is not None and text_after is not None:
        # 直接使用调用方提供的缓存文本
        pass
    # 兼容旧模式：从 token 现场解码
    elif tokens is not None and encoding is not None and pos is not None:
        if pos <= 0 or pos >= len(tokens):
            return pos == 0 or pos == len(tokens)

        # 现场解码切分点前后的文本
        text_before = encoding.decode(tokens[:pos])
        text_after = encoding.decode(tokens[pos:])
    else:
        raise ValueError("Either provide text_before/text_after or tokens/encoding/pos")

    # 结构完整性检查
    checks = [
        # 不要切在单词中间
        not (text_before and text_after and text_before[-1].isalnum() and text_after[0].isalnum()),
        # 不要切在 URL 中间
        not is_inside_url(text_before, text_after),
        # 不要切在 Markdown 链接中间
        not is_inside_markdown_link(text_before, text_after),
        # 不要切在 HTML 标签中间
        not is_inside_html_tag(text_before, text_after),
        # 不要切在公式中间
        not is_inside_formula(text_before, text_after),
        # 不要切在代码块中间
        not is_inside_code_block(text_before, text_after),
        # 不要切在列表结构中间，最多考虑两层嵌套
        not is_inside_list(text_before, text_after),
        # 不要切在表格结构中间
        not is_inside_table(text_before, text_after),
    ]

    return all(checks)


def is_inside_url(text_before: str, text_after: str) -> bool:
    """判断当前位置是否落在 URL 内部。"""
    # 在前文中查找 URL 起始位置
    url_pattern = r"https?://[^\s\)>\]]*$"
    if re.search(url_pattern, text_before):
        # 若后文还能继续匹配 URL，则说明当前位置在 URL 中间
        if text_after and re.match(r"^[^\s\)>\]]+", text_after):
            return True
    return False


def is_inside_markdown_link(text_before: str, text_after: str) -> bool:
    """判断当前位置是否位于 Markdown 链接结构内部。"""
    # 检查 `[text](url)` 结构
    # 统计未闭合的方括号与圆括号
    open_square = text_before.count("[") - text_before.count("]")
    open_round = text_before.count("(") - text_before.count(")")

    # 前文存在未闭合 `[` 时，说明位于 `[text]` 部分内部
    if open_square > 0:
        return True

    # 若前文刚结束 `]`，后文立刻开始 `(`，则处在链接连接处
    if text_before.endswith("]") and text_after.startswith("("):
        return True

    # 若已进入 `](url)` 中的 URL 部分
    if "](h" in text_before[-10:] or (text_before.endswith("](") and open_round > 0):
        return True

    # 检查是否切在 `](` 的过渡位置
    if text_before.endswith("]") and text_after and text_after[0] == "(":
        return True

    return False


def is_inside_html_tag(text_before: str, text_after: str) -> bool:
    """判断当前位置是否位于 HTML 标签内部。"""
    # 检查是否存在未闭合的 `<`
    last_open = text_before.rfind("<")
    last_close = text_before.rfind(">")

    # 最后一个 `<` 出现在最后一个 `>` 之后，说明仍在标签内部
    return last_open > last_close


def is_inside_formula(text_before: str, text_after: str) -> bool:
    """判断当前位置是否位于数学公式内部。"""
    # 检查 `$...$` 与 `$$...$$` 结构
    # 统计切分点前方 `$` 的数量
    dollar_count = text_before.count("$")

    # 若数量为奇数，说明公式尚未闭合
    return dollar_count % 2 == 1


def is_inside_code_block(text_before: str, text_after: str) -> bool:
    """判断当前位置是否位于代码块内部。"""
    # 统计三反引号数量
    triple_quotes = text_before.count("```")

    # 若数量为奇数，说明代码块尚未闭合
    return triple_quotes % 2 == 1


def is_inside_list(text_before: str, text_after: str) -> bool:
    """
    判断当前位置是否位于列表结构内部，最多考虑两层嵌套。

    支持识别编号列表 `1.`、`2.`、`a.` 等形式，
    也支持识别项目符号列表 `-`、`*`、`+`、`•`，
    并兼容带缩进的嵌套项。

    参数：
        text_before: 边界前的文本
        text_after: 边界后的文本

    返回：
        若边界位于列表结构内部则返回 `True`
    """
    if not text_before or not text_after:
        return False

    # 取切分点前最近几行文本
    lines_before = text_before.split("\n")[-3:]

    # 检查编号列表
    # 一级示例："1. "、"2. "
    # 二级示例："  1. "、"  a. "
    numbered_patterns = [
        r"^\d+\.\s+",  # 一级编号
        r"^  \d+\.\s+",  # 二级编号，空格缩进
        r"^  [a-z]\.\s+",  # 二级字母编号，空格缩进
        r"^\t\d+\.\s+",  # 二级编号，Tab 缩进
        r"^\t[a-z]\.\s+",  # 二级字母编号，Tab 缩进
    ]

    # 检查项目符号列表
    # 一级示例：" - "、" * "、" + "
    # 二级示例："  - "、"  * "
    bullet_patterns = [
        r"^[-*+]\s+",  # 一级项目符号
        r"^  [-*+]\s+",  # 二级项目符号，空格缩进
        r"^\t[-*+]\s+",  # 二级项目符号，Tab 缩进
        r"^•\s+",  # 一级圆点项目符号
        r"^  •\s+",  # 二级圆点项目符号
    ]

    all_patterns = numbered_patterns + bullet_patterns

    # 检查最近几行中是否存在列表项
    for line in lines_before:
        for pattern in all_patterns:
            if re.match(pattern, line):
                # 若前文已落在列表项之后，再检查后文是否仍在延续同一列表
                lines_after = text_after.split("\n")
                if lines_after:
                    first_line_after = lines_after[0]
                    for next_pattern in all_patterns:
                        if re.match(next_pattern, first_line_after):
                            return True  # 切分点落在两个列表项之间

    return False


def is_inside_table(text_before: str, text_after: str) -> bool:
    """
    判断当前位置是否位于表格结构内部。

    支持识别 Markdown 表格，如 `|---|---|`，
    也支持识别 HTML 表格，如 `<table>...</table>`。

    参数：
        text_before: 边界前的文本
        text_after: 边界后的文本

    返回：
        若边界位于表格结构内部则返回 `True`
    """
    if not text_before or not text_after:
        return False

    # 检查 Markdown 表格
    # 例如形如 `|---|---|` 的分隔行
    lines_before = text_before.split("\n")[-5:]
    lines_after = text_after.split("\n")[:5]

    # Markdown 表格模式
    table_separator = r"^\s*\|[\s\-:]+\|"  # 例如 |---|---| 或 | :--- | :---: |
    table_row = r"^\s*\|.*\|"  # 例如 | cell | cell |

    # 检查切分点前后是否都存在表格结构
    has_table_before = any(
        re.match(table_separator, line) or re.match(table_row, line) for line in lines_before
    )
    has_table_after = any(
        re.match(table_separator, line) or re.match(table_row, line) for line in lines_after
    )

    if has_table_before and has_table_after:
        return True

    # 检查 HTML 表格
    # 若位于 `<table>` 与 `</table>` 之间则不应切分
    html_before = text_before[-200:] if len(text_before) > 200 else text_before
    # 此处不需要使用 html_after

    # 简单判断：若前文中 `<table>` 数量多于 `</table>`，则说明仍在表格内部
    tables_open_before = html_before.count("<table") - html_before.count("</table>")
    if tables_open_before > 0:
        return True

    return False


def evaluate_boundary_quality(
    text: Optional[str] = None,
    tokens: Optional[List[int]] = None,
    encoding=None,
    pos: Optional[int] = None,
    text_before: Optional[str] = None,
    text_after: Optional[str] = None,
) -> float:
    """
    评估边界质量，分数越低表示越适合作为切分点。

    如果已经提供 `text_before` 和 `text_after`，则直接使用缓存文本。
    否则回退到旧模式，从 token 中现场解码。

    参数：
        text: 原始文本，兼容旧模式时保留，当前未直接使用
        tokens: token 列表，兼容旧模式时使用
        encoding: `tiktoken` 编码器对象，兼容旧模式时使用
        pos: token 位置，兼容旧模式时使用
        text_before: 边界前的预解码文本
        text_after: 边界后的预解码文本

    返回：
        边界质量分数，越低越优
    """
    # 使用缓存文本模式
    if text_before is not None and text_after is not None:
        # 从缓存文本中截取边界附近上下文
        context_before = text_before[-50:] if len(text_before) > 50 else text_before
        # 当前评分逻辑未使用 context_after，先保留备用
        # context_after = text_after[:50] if len(text_after) > 50 else text_after
    # 兼容旧模式：从 token 现场解码
    elif tokens is not None and encoding is not None and pos is not None:
        if pos <= 0 or pos >= len(tokens):
            return 0.0  # 文本首尾天然是理想边界

        # 解码边界附近上下文
        context_before = encoding.decode(tokens[max(0, pos - 10) : pos])
        # 当前评分逻辑未使用 context_after
        # context_after = encoding.decode(tokens[pos : min(len(tokens), pos + 10)])
    else:
        raise ValueError("Either provide text_before/text_after or tokens/encoding/pos")

    score = 100.0  # 基础分，后续按边界类型逐步降低

    # 根据不同边界类型调整分数
    # 分数越低表示边界质量越高

    # 标题边界最优
    if re.search(r"</h[1-6]>\s*$", context_before, re.IGNORECASE):
        score = 1.0
    elif re.search(r"\n#{1,6}\s+.*$", context_before):
        score = 1.0
    elif re.search(r"\n(?:Глава|Chapter|Раздел)\s+.*$", context_before, re.IGNORECASE):
        score = 1.0

    # 双换行是较好的段落边界
    elif context_before.endswith("\n\n"):
        score = 5.0

    # 句末边界
    elif re.search(r"[.!?]\s*$", context_before):
        score = 10.0

    # 单换行段落边界
    elif context_before.endswith("\n"):
        score = 15.0

    # 逗号或分号之后的短语边界
    elif re.search(r"[,;]\s*$", context_before):
        score = 20.0

    # 单词之间的空格边界
    elif context_before.endswith(" "):
        score = 50.0

    return score
