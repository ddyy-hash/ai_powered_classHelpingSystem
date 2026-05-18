#!/usr/bin/env python3
"""
从教学文本分片增量抽取概念词典。

该工具会顺序处理 `staging` 目录中的切片，
通过 `previous_response_id` 维持上下文，把切片发送给 LLM，
并只增量构建 `ConceptDictionary`，不负责图结构生成。
"""

from dotenv import load_dotenv

# 从 `.env` 文件加载环境变量
load_dotenv()

import json
import logging
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import openai

# 将项目根目录加入 `PYTHONPATH`，保证导入路径正确
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.utils.config import load_config

# 为 Windows 控制台设置 UTF-8 编码
from src.utils.console_encoding import setup_console_encoding
from src.utils.exit_codes import (
    EXIT_CONFIG_ERROR,
    EXIT_INPUT_ERROR,
    EXIT_IO_ERROR,
    EXIT_RUNTIME_ERROR,
    EXIT_SUCCESS,
)
from src.utils.llm_client import OpenAIClient
from src.utils.validation import (
    ValidationError,
    validate_concept_dictionary_invariants,
    validate_json,
)

setup_console_encoding()

# 常量定义
CONFIG_PATH = Path(__file__).parent / "config.toml"
PROMPTS_DIR = Path(__file__).parent / "prompts"
SCHEMAS_DIR = Path(__file__).parent / "schemas"
STAGING_DIR = Path(__file__).parent.parent / "data" / "staging"
OUTPUT_DIR = Path(__file__).parent.parent / "data" / "out"
LOGS_DIR = Path(__file__).parent.parent / "logs"

EXTRACTION_PROMPT_FILE = "itext2kg_concepts_extraction_general.md"
MAX_REPAIR_ATTEMPTS = 1


@dataclass
class ProcessingStats:
    """切片处理统计。"""

    total_slices: int = 0
    processed_slices: int = 0
    total_concepts: int = 0
    total_tokens_used: int = 0
    start_time: datetime = field(default_factory=lambda: datetime.now())


@dataclass
class SliceData:
    """单个切片的数据结构。"""

    id: str
    order: int
    source_file: str
    slug: str
    text: str
    slice_token_start: int
    slice_token_end: int


class SliceProcessor:
    """负责处理切片并抽取概念的主类。"""

    def __init__(self, config: Dict[str, Any]):
        """
        初始化处理器。

        参数：
            config: 从 `config.toml` 读取的配置
        """
        self.config = config["itext2kg_concepts"]
        self.full_config = config  # 保留完整配置，供读取 `slicer` 参数等场景使用
        self.llm_client = OpenAIClient(self.config)
        self.logger = self._setup_logger()
        self.stats = ProcessingStats()

        # 数据累计器
        self.concept_dictionary: Dict[str, List[Dict]] = {"concepts": []}
        self.concept_id_map: Dict[str, int] = {}  # `concept_id -> index`

        # 增量处理时的上下文追踪
        self.previous_response_id: Optional[str] = None

        # API 用量统计
        self.api_usage = {
            "total_requests": 0,
            "total_input_tokens": 0,
            "total_output_tokens": 0,
        }

        # 加载提示词与 schema
        self.extraction_prompt = self._load_extraction_prompt()

    def _format_tokens(self, tokens: int) -> str:
        """
        将 token 数量格式化为更易读的形式。

        参数：
            tokens: token 数量

        返回：
            形如 `"123"`、`"45.61k"`、`"1.22M"` 的字符串
        """
        if tokens < 1000:
            return str(tokens)
        elif tokens < 1_000_000:
            # 千级，保留两位小数
            return f"{tokens / 1000:.2f}k"
        else:
            # 百万级，保留两位小数
            return f"{tokens / 1_000_000:.2f}M"

    def _setup_logger(self) -> logging.Logger:
        """初始化日志，支持文件与控制台输出。"""
        logger = logging.getLogger("itext2kg_concepts")
        logger.setLevel(getattr(logging, self.config["log_level"].upper()))

        # 文件 handler
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        log_file = LOGS_DIR / f"itext2kg_concepts_{timestamp}.log"
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setFormatter(logging.Formatter("%(message)s"))  # JSON Lines format
        logger.addHandler(file_handler)

        # 控制台 handler，仅输出警告及错误
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.WARNING)
        console_handler.setFormatter(
            logging.Formatter("[%(asctime)s] %(levelname)-8s | %(message)s", datefmt="%H:%M:%S")
        )
        logger.addHandler(console_handler)

        return logger

    def _load_extraction_prompt(self) -> str:
        """加载提示词模板，并替换其中的 schema 占位符。"""
        prompt_path = PROMPTS_DIR / EXTRACTION_PROMPT_FILE
        if not prompt_path.exists():
            raise FileNotFoundError(f"Prompt file not found: {prompt_path}")

        prompt_content = prompt_path.read_text(encoding="utf-8")

        # 加载用于替换的 schema
        concept_schema_path = SCHEMAS_DIR / "ConceptDictionary.schema.json"
        concept_schema = json.loads(concept_schema_path.read_text(encoding="utf-8"))

        # 将 schema 内容替换到提示词模板中
        prompt_content = prompt_content.replace(
            "{concept_dictionary_schema}", json.dumps(concept_schema, indent=2)
        )

        return prompt_content

    def _load_slice(self, slice_file: Path) -> SliceData:
        """
        从文件中加载切片数据。

        参数：
            slice_file: 切片文件路径

        返回：
            `SliceData` 对象

        异常：
            `json.JSONDecodeError`: 当文件包含非法 JSON 时抛出
        """
        try:
            data = json.loads(slice_file.read_text(encoding="utf-8"))
            return SliceData(
                id=data["id"],
                order=data["order"],
                source_file=data["source_file"],
                slug=data["slug"],
                text=data["text"],
                slice_token_start=data["slice_token_start"],
                slice_token_end=data["slice_token_end"],
            )
        except (json.JSONDecodeError, KeyError) as e:
            raise ValueError(f"Invalid slice file {slice_file}: {e}") from e

    def _format_slice_input(self, slice_data: SliceData) -> str:
        """
        为 LLM 组装输入数据。

        参数：
            slice_data: 切片数据

        返回：
            同时包含 `ConceptDictionary` 与 `Slice` 的 JSON 字符串
        """
        input_data = {
            "ConceptDictionary": self.concept_dictionary,
            "Slice": {
                "id": slice_data.id,
                "order": slice_data.order,
                "source_file": slice_data.source_file,
                "slug": slice_data.slug,
                "text": slice_data.text,
                "slice_token_start": slice_data.slice_token_start,
                "slice_token_end": slice_data.slice_token_end,
            },
        }

        return json.dumps(input_data, ensure_ascii=False, indent=2)

    def _update_concept_dictionary(self, concepts_added: List[Dict]) -> None:
        """
        以增量方式更新 `ConceptDictionary`。

        参数：
            concepts_added: LLM 响应中新增或更新的概念列表
        """
        for new_concept in concepts_added:
            concept_id = new_concept["concept_id"]

            if concept_id in self.concept_id_map:
                # 概念已存在，只更新别名
                idx = self.concept_id_map[concept_id]
                existing_concept = self.concept_dictionary["concepts"][idx]

                # 提取主术语，用于过滤重复别名
                primary = existing_concept["term"].get("primary", "")
                primary_lower = primary.lower() if primary else None

                # 建立已有别名映射：`lowercase -> original`
                existing_aliases = existing_concept["term"].get("aliases", [])
                # 同时去掉与主术语重复的别名
                existing_lower_map = {}
                for alias in existing_aliases:
                    alias_lower = alias.lower()
                    if alias_lower != primary_lower:  # 若与主术语相同则跳过
                        existing_lower_map[alias_lower] = alias

                # 检查新增别名
                new_aliases = new_concept["term"].get("aliases", [])
                added_aliases = []

                for new_alias in new_aliases:
                    alias_lower = new_alias.lower()
                    # 同时对照已有别名和主术语，避免重复
                    if alias_lower not in existing_lower_map and alias_lower != primary_lower:
                        existing_lower_map[alias_lower] = new_alias
                        added_aliases.append(new_alias)

                if added_aliases:
                    # 更新别名列表，保留原始大小写形式
                    existing_concept["term"]["aliases"] = sorted(existing_lower_map.values())

                    # 记录更新日志
                    self.logger.debug(
                        json.dumps(
                            {
                                "timestamp": datetime.now().isoformat(),
                                "level": "DEBUG",
                                "event": "concept_update",
                                "concept_id": concept_id,
                                "action": "added_aliases",
                                "new_aliases": sorted(added_aliases),
                            }
                        )
                    )
            else:
                # 新概念：去掉大小写不敏感的重复别名，以及与主术语相同的别名
                primary = new_concept.get("term", {}).get("primary", "")
                aliases = new_concept.get("term", {}).get("aliases", [])
                if aliases and primary:
                    # 先把主术语放进 `seen_lower`，避免别名与主术语重复
                    primary_lower = primary.lower()
                    seen_lower = {primary_lower: True}
                    unique_aliases = []
                    for alias in aliases:
                        alias_lower = alias.lower()
                        if alias_lower not in seen_lower:
                            seen_lower[alias_lower] = True
                            unique_aliases.append(alias)
                    new_concept["term"]["aliases"] = unique_aliases
                elif aliases:  # 若没有主术语，则仅对别名做去重
                    seen_lower = {}
                    unique_aliases = []
                    for alias in aliases:
                        alias_lower = alias.lower()
                        if alias_lower not in seen_lower:
                            seen_lower[alias_lower] = True
                            unique_aliases.append(alias)
                    new_concept["term"]["aliases"] = unique_aliases

                # 写入新概念
                self.concept_dictionary["concepts"].append(new_concept)
                self.concept_id_map[concept_id] = len(self.concept_dictionary["concepts"]) - 1
                self.stats.total_concepts += 1

                # 记录新增日志
                self.logger.debug(
                    json.dumps(
                        {
                            "timestamp": datetime.now().isoformat(),
                            "level": "DEBUG",
                            "event": "concept_added",
                            "concept_id": concept_id,
                        }
                    )
                )

    def _process_llm_response(
        self, response_text: str, slice_id: str
    ) -> Tuple[bool, Optional[Dict]]:
        """
        解析并校验 LLM 响应。

        参数：
            response_text: LLM 返回文本
            slice_id: 当前切片 ID

        返回：
            `(success, parsed_data)` 元组
        """
        try:
            # 解析 JSON
            response_data = json.loads(response_text)

            # 检查必要结构
            if "concepts_added" not in response_data:
                raise ValueError("Missing required field 'concepts_added' in response")

            concepts_added = response_data["concepts_added"].get("concepts", [])

            # 做基础 schema 校验，仅检查结构
            validate_json({"concepts": concepts_added}, "ConceptDictionary")

            return True, response_data

        except (json.JSONDecodeError, ValueError, ValidationError) as e:
            self.logger.error(
                json.dumps(
                    {
                        "timestamp": datetime.now().isoformat(),
                        "level": "ERROR",
                        "event": "response_validation_failed",
                        "slice_id": slice_id,
                        "error": str(e),
                    }
                )
            )
            return False, None

    def _apply_concepts(self, response_data: Dict) -> None:
        """
        应用 LLM 响应中的概念结果。

        参数：
            response_data: 已解析的 LLM 响应，内部包含 `concepts_added`
        """
        # 更新 `ConceptDictionary`
        concepts_to_add = response_data["concepts_added"].get("concepts", [])
        self._update_concept_dictionary(concepts_to_add)

    def _save_bad_response(
        self,
        slice_id: str,
        original_response: str,
        error: str,
        repair_response: Optional[str] = None,
    ) -> None:
        """
        保存异常响应，便于后续分析。

        参数：
            slice_id: 切片 ID
            original_response: LLM 首次返回的响应
            error: 错误描述
            repair_response: 修复后响应，如有
        """
        bad_response_file = LOGS_DIR / f"{slice_id}_bad.json"
        bad_data = {
            "slice_id": slice_id,
            "timestamp": datetime.now().isoformat(),
            "original_response": original_response,
            "validation_error": error,
            "repair_response": repair_response,
        }

        bad_response_file.write_text(
            json.dumps(bad_data, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def _save_temp_dumps(self, reason: str) -> None:
        """
        在严重错误场景下保存临时转储。

        参数：
            reason: 保存原因，例如 `validation_failed`、`io_error`
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        # 临时文件路径
        temp_concept_path = LOGS_DIR / f"ConceptDictionary_temp_{reason}_{timestamp}.json"

        # 保存 `ConceptDictionary`
        if self.concept_dictionary and self.concept_dictionary.get("concepts"):
            temp_concept_path.write_text(
                json.dumps(self.concept_dictionary, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            print(
                f"Temporary ConceptDictionary saved to: {temp_concept_path}",
                file=sys.stderr,
            )

        # 保存处理统计
        stats_path = LOGS_DIR / f"processing_stats_{reason}_{timestamp}.json"
        stats_data = {
            "timestamp": datetime.now().isoformat(),
            "reason": reason,
            "stats": {
                "total_slices": self.stats.total_slices,
                "processed_slices": self.stats.processed_slices,
                "total_concepts": self.stats.total_concepts,
                "total_tokens_used": self.stats.total_tokens_used,
                "processing_time": str(datetime.now() - self.stats.start_time),
            },
        }
        stats_path.write_text(
            json.dumps(stats_data, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"Processing stats saved to: {stats_path}", file=sys.stderr)

    def _process_single_slice(self, slice_file: Path) -> bool:
        """
        处理单个切片，并对超时与 JSON 错误执行重试。

        参数：
            slice_file: 切片文件路径

        返回：
            成功时返回 `True`，出现关键错误时返回 `False`
        """
        try:
            # 加载切片
            slice_data = self._load_slice(slice_file)

            # 记录处理开始
            self.logger.info(
                json.dumps(
                    {
                        "timestamp": datetime.now().isoformat(),
                        "level": "INFO",
                        "event": "slice_start",
                        "slice_id": slice_data.id,
                        "order": slice_data.order,
                        "total": self.stats.total_slices,
                    }
                )
            )

            # 组装输入数据
            input_data = self._format_slice_input(slice_data)

            # 从配置读取最大重试次数
            max_retries = self.config.get("max_retries", 3)
            last_error_type = None
            start_time = time.time()

            # 对可恢复错误执行重试
            for attempt in range(max_retries + 1):  # 0, 1, 2, 3 = 首次请求 + 3 次重试
                try:
                    if attempt == 0:
                        # 首次尝试：正常请求
                        # DEBUG 模式下记录提示词
                        if self.config["log_level"].lower() == "debug":
                            self.logger.debug(
                                json.dumps(
                                    {
                                        "timestamp": datetime.now().isoformat(),
                                        "level": "DEBUG",
                                        "event": "llm_request",
                                        "slice_id": slice_data.id,
                                        "prompt": self.extraction_prompt,
                                        "input_data": json.loads(input_data),
                                    }
                                )
                            )

                        response_text, response_id, usage = self.llm_client.create_response(
                            instructions=self.extraction_prompt,
                            input_data=input_data,
                            previous_response_id=self.previous_response_id,
                        )
                    else:
                        # 重试阶段走修复请求
                        current_time = datetime.now().strftime("%H:%M:%S")
                        print(
                            f"[{current_time}] REPAIR   | 🔧 Attempt {attempt}/{max_retries} "
                            f"after {last_error_type}..."
                        )

                        # 根据错误类型补充提示
                        repair_hint = ""
                        if last_error_type == "json":
                            repair_hint = (
                                "\nCRITICAL: Return ONLY a valid JSON object. "
                                "No markdown formatting, no explanations, "
                                "no text outside the JSON structure."
                            )
                        elif last_error_type == "timeout":
                            repair_hint = (
                                "\nIMPORTANT: Be concise to avoid timeout. "
                                "Focus on essential concepts only."
                            )

                        response_text, response_id, usage = self.llm_client.repair_response(
                            instructions=self.extraction_prompt + repair_hint,
                            input_data=input_data,
                            previous_response_id=self.previous_response_id,
                        )

                    # 统计 API 用量
                    self.api_usage["total_requests"] += 1
                    self.api_usage["total_input_tokens"] += usage.input_tokens
                    self.api_usage["total_output_tokens"] += usage.output_tokens

                    # DEBUG 模式下记录响应
                    if self.config["log_level"].lower() == "debug":
                        self.logger.debug(
                            json.dumps(
                                {
                                    "timestamp": datetime.now().isoformat(),
                                    "level": "DEBUG",
                                    "event": "llm_response",
                                    "slice_id": slice_data.id,
                                    "response": response_text,
                                    "response_id": response_id,
                                    "usage": {
                                        "input_tokens": usage.input_tokens,
                                        "output_tokens": usage.output_tokens,
                                        "reasoning_tokens": usage.reasoning_tokens,
                                    },
                                }
                            )
                        )

                    # 校验并解析 JSON
                    success, parsed_data = self._process_llm_response(response_text, slice_data.id)

                    if not success:
                        last_error_type = "json"
                        if attempt == max_retries:
                            # 严重错误：缺失当前切片结果时，增量处理无法继续
                            self._save_bad_response(
                                slice_data.id,
                                response_text,
                                f"JSON validation failed after {max_retries} retries",
                            )
                            current_time = datetime.now().strftime("%H:%M:%S")
                            print(
                                f"[{current_time}] ERROR    | ❌ "
                                f"{slice_data.order:03d}/{self.stats.total_slices:03d} | "
                                f"{slice_data.id} | JSON validation failed after "
                                f"{max_retries} retries"
                            )
                            print(
                                f"[{current_time}] FAILED   | ❌ Cannot continue without slice "
                                f"{slice_data.id} - would break incremental context"
                            )
                            self.logger.error(
                                f"JSON validation failed for slice {slice_data.id} after "
                                f"{max_retries} retries - stopping to preserve incremental context"
                            )
                            self._save_temp_dumps(reason="critical_slice_failure")
                            return False  # Will lead to EXIT_RUNTIME_ERROR
                        continue  # 进入下一次重试

                    # 成功后确认响应
                    self.llm_client.confirm_response()

                    # 应用概念结果
                    self._apply_concepts(parsed_data)

                    # 更新下一轮切片要用的 `previous_response_id`
                    self.previous_response_id = response_id

                    # 更新统计信息
                    self.stats.total_tokens_used += usage.total_tokens
                    duration_sec = round(time.time() - start_time, 0)
                    duration_ms = int((time.time() - start_time) * 1000)

                    # 输出终端进度
                    current_time = datetime.now().strftime("%H:%M:%S")

                    # 格式化 token 统计信息
                    tokens_used = self._format_tokens(self.stats.total_tokens_used)
                    tokens_current = self._format_tokens(usage.total_tokens)
                    tokens_info = f"tokens_used={tokens_used} | tokens_current={tokens_current}"
                    if usage.reasoning_tokens > 0:
                        reasoning = self._format_tokens(usage.reasoning_tokens)
                        tokens_info += f" incl. reasoning={reasoning}"

                    print(
                        f"[{current_time}] SLICE    | ✅ "
                        f"{slice_data.order:03d}/{self.stats.total_slices:03d} | "
                        f"{tokens_info} | {duration_sec}s | "
                        f"concepts={len(self.concept_dictionary['concepts'])}"
                    )

                    # 记录成功信息
                    self.logger.info(
                        json.dumps(
                            {
                                "timestamp": datetime.now().isoformat(),
                                "level": "INFO",
                                "event": "slice_success",
                                "slice_id": slice_data.id,
                                "tokens_used": usage.total_tokens,
                                "duration_ms": duration_ms,
                                "concepts_total": len(self.concept_dictionary["concepts"]),
                            }
                        )
                    )

                    return True

                except TimeoutError as e:
                    last_error_type = "timeout"
                    current_time = datetime.now().strftime("%H:%M:%S")
                    if attempt == max_retries:
                        # 严重错误：缺失当前切片结果时，增量处理无法继续
                        print(
                            f"[{current_time}] ERROR    | ❌ "
                            f"{slice_data.order:03d}/{self.stats.total_slices:03d} | "
                            f"{slice_data.id} | Timeout after {max_retries} retries"
                        )
                        print(
                            f"[{current_time}] FAILED   | ❌ Cannot continue without slice "
                            f"{slice_data.id} - would break incremental context"
                        )
                        self.logger.error(
                            f"Timeout processing slice {slice_data.id} after {max_retries} "
                            f"retries: {e}"
                        )
                        self._save_temp_dumps(reason="timeout_failure")
                        return False  # Will lead to EXIT_RUNTIME_ERROR
                    # 重试前等待，按 30s、60s、90s 递增
                    wait_time = 30 * (attempt + 1)
                    print(
                        f"[{current_time}] REPAIR   | ⏳ Timeout occurred, waiting {wait_time}s "
                        f"before retry..."
                    )
                    time.sleep(wait_time)

                except openai.BadRequestError as e:
                    # 处理内容过滤错误，例如 Kimi 返回高风险拒绝
                    error_str = str(e).lower()
                    if "content_filter" in error_str or "high risk" in error_str or "rejected" in error_str:
                        current_time = datetime.now().strftime("%H:%M:%S")
                        self.logger.warning(
                            f"Content filter rejected slice {slice_data.id}, skipping: {e}"
                        )
                        print(
                            f"[{current_time}] WARNING  | ⚠️  "
                            f"{slice_data.order:03d}/{self.stats.total_slices:03d} | "
                            f"{slice_data.id} | Content filter rejected - skipping slice"
                        )
                        # 返回 `True`，继续处理后续切片
                        # 这样会打断增量上下文，但至少可以继续整体流程
                        return True
                    else:
                        # 其他 `BadRequestError` 继续向上抛出
                        self.logger.error(f"API error processing slice {slice_data.id}: {e}")
                        raise

                except (openai.RateLimitError, openai.APIError) as e:
                    # 这类错误由 `llm_client` 内部自行控制重试
                    self.logger.error(f"API error processing slice {slice_data.id}: {e}")
                    raise  # 继续向上抛出，由外层处理

                except Exception as e:
                    # 非预期错误在增量模式下属于严重问题
                    current_time = datetime.now().strftime("%H:%M:%S")
                    self.logger.error(f"Unexpected error processing slice {slice_data.id}: {e}")
                    print(
                        f"[{current_time}] ERROR    | ❌ "
                        f"{slice_data.order:03d}/{self.stats.total_slices:03d} | "
                        f"{slice_data.id} | Unexpected error: {type(e).__name__}"
                    )
                    print(
                        f"[{current_time}] FAILED   | ❌ Cannot continue without slice "
                        f"{slice_data.id} - would break incremental context"
                    )
                    self._save_temp_dumps(reason="unexpected_error")
                    return False  # 最终会转换为 `EXIT_RUNTIME_ERROR`

            # 理论上不应执行到这里
            return False

        except Exception as e:
            # 通用处理错误
            self.logger.error(
                json.dumps(
                    {
                        "timestamp": datetime.now().isoformat(),
                        "level": "ERROR",
                        "event": "slice_processing_error",
                        "slice_file": str(slice_file),
                        "error": str(e),
                    }
                )
            )
            return False

    def run(self) -> int:
        """
        主处理流程。

        返回：
            程序退出码
        """
        try:
            # 检查切片文件是否存在
            slice_files = sorted(STAGING_DIR.glob("*.slice.json"))
            if not slice_files:
                self.logger.error("No slice files found in staging directory")
                return EXIT_INPUT_ERROR

            self.stats.total_slices = len(slice_files)

            # 先从首尾切片估算总 token 数与来源标识
            self.total_source_tokens = 0
            self.source_slug = "unknown"

            # 读取首尾切片以提取来源标识和总 token 数
            if slice_files:
                try:
                    first_slice_data = json.loads(slice_files[0].read_text(encoding="utf-8"))
                    self.source_slug = first_slice_data.get("slug", "unknown")

                    # 用最后一个切片的结束位置估算总 token 数
                    last_slice_data = json.loads(slice_files[-1].read_text(encoding="utf-8"))
                    self.total_source_tokens = last_slice_data.get("slice_token_end", 0)
                except Exception:
                    pass  # 读取失败时继续使用默认值

            # 输出开始状态
            self._print_start_status()

            # 逐个处理切片
            for slice_file in slice_files:
                try:
                    success = self._process_single_slice(slice_file)
                    if success:
                        self.stats.processed_slices += 1
                    else:
                        # 严重错误：缺失切片时，增量上下文无法继续
                        self.logger.error(
                            f"Critical error processing slice {slice_file.stem} - "
                            f"stopping to preserve incremental context"
                        )
                        current_time = datetime.now().strftime("%H:%M:%S")
                        print(
                            f"[{current_time}] FAILED   | ❌ Processing stopped - "
                            f"incremental context broken"
                        )
                        return EXIT_RUNTIME_ERROR

                    # 记录中间进度
                    if self.stats.processed_slices % 10 == 0 and self.stats.processed_slices > 0:
                        self.logger.info(
                            json.dumps(
                                {
                                    "timestamp": datetime.now().isoformat(),
                                    "level": "INFO",
                                    "event": "progress_checkpoint",
                                    "processed": self.stats.processed_slices,
                                    "total": self.stats.total_slices,
                                }
                            )
                        )

                except KeyboardInterrupt:
                    # 处理用户中断
                    self.logger.warning("Processing interrupted by user")

                    # 保存中间结果
                    if self.stats.processed_slices > 0:
                        self.logger.info(
                            f"Processed {self.stats.processed_slices}/"
                            f"{self.stats.total_slices} slices before interruption"
                        )
                        try:
                            self._save_temp_dumps("interrupted")
                            self.logger.info("Partial results saved to logs directory")
                        except Exception as e:
                            self.logger.error(f"Failed to save partial results: {e}")

                    return EXIT_RUNTIME_ERROR

                except Exception as e:
                    # 处理切片时出现非预期错误
                    self.logger.error(f"Unexpected error processing {slice_file}: {e}")
                    # 继续处理剩余切片

            # 全部处理结束后检查结果
            if self.stats.processed_slices == 0:
                self.logger.error("All slices failed processing")

                # 输出错误状态
                current_time = datetime.now().strftime("%H:%M:%S")
                print(f"[{current_time}] FAILED   | ❌ All slices failed processing")
                print(f"[{current_time}] SAVING   | 💾 Attempting to save empty structures...")

                # 尝试至少保存空结构
                try:
                    self._save_temp_dumps("all_failed")
                    print(
                        f"[{current_time}] INFO     | "
                        "Check /logs/ for temporary files and diagnostics"
                    )
                except Exception as dump_error:
                    current_time = datetime.now().strftime("%H:%M:%S")
                    print(
                        f"[{current_time}] ERROR    | ⚠️ Failed to save temp dumps: {dump_error}",
                        file=sys.stderr,
                    )

                return EXIT_RUNTIME_ERROR

            # 最终校验并保存
            return self._finalize_and_save()

        except Exception as e:
            # 严重错误
            self.logger.error(f"Critical error in run(): {e}")

            # 输出错误状态
            current_time = datetime.now().strftime("%H:%M:%S")
            print(f"[{current_time}] FAILED   | ❌ Critical error: {str(e)[:50]}...")
            print(f"[{current_time}] SAVING   | 💾 Emergency dump of current state...")

            # 最后一次尝试保存数据
            try:
                self._save_temp_dumps("critical_error")
                print(
                    f"[{current_time}] INFO     | Check /logs/ for temporary files and diagnostics"
                )
            except Exception as dump_error:
                current_time = datetime.now().strftime("%H:%M:%S")
                print(
                    f"[{current_time}] ERROR    | ⚠️ Failed to save emergency dumps: {dump_error}",
                    file=sys.stderr,
                )

            return EXIT_RUNTIME_ERROR

    def _print_start_status(self):
        """Output initial status to terminal."""
        current_time = datetime.now().strftime("%H:%M:%S")
        print(
            f"[{current_time}] START    | {self.stats.total_slices} slices | "
            f"model={self.config['model']} | tpm={self.config['tpm_limit'] // 1000}k"
        )

    def _finalize_and_save(self) -> int:
        """
        执行最终校验并保存结果。

        返回：
            退出码
        """
        try:
            # 执行 schema 校验
            validate_json(self.concept_dictionary, "ConceptDictionary")

            # 执行不变量校验
            validate_concept_dictionary_invariants(self.concept_dictionary)

            # 统计概念数据
            concepts_with_aliases = 0
            total_aliases = 0
            for concept in self.concept_dictionary.get("concepts", []):
                aliases = concept.get("term", {}).get("aliases", [])
                if aliases:
                    concepts_with_aliases += 1
                    total_aliases += len(aliases)

            total_concepts = len(self.concept_dictionary.get("concepts", []))
            avg_aliases = round(total_aliases / total_concepts, 2) if total_concepts > 0 else 0

            # 收集元数据
            end_time = datetime.now()
            duration_minutes = (end_time - self.stats.start_time).total_seconds() / 60

            # 安全读取配置值
            config = self.config.copy()
            slicer_config = self.full_config.get("slicer", {})
            metadata = {
                "_meta": {
                    "itext2kg_concepts": {
                        "generated_at": end_time.strftime("%Y-%m-%d %H:%M:%S"),
                        "config": {
                            "model": config.get("model"),
                            "temperature": config.get("temperature"),
                            "max_output_tokens": config.get("max_completion"),
                            "reasoning_effort": config.get("reasoning_effort"),
                            "overlap": slicer_config.get("overlap", 0),
                            "slice_size": slicer_config.get("max_tokens", 5000),
                        },
                        "source": {
                            "total_slices": self.stats.total_slices,
                            "processed_slices": self.stats.processed_slices,
                            "total_tokens": self.total_source_tokens,
                            "slug": self.source_slug if hasattr(self, "source_slug") else "unknown",
                        },
                        "api_usage": {
                            "total_requests": self.api_usage["total_requests"],
                            "total_input_tokens": self.api_usage["total_input_tokens"],
                            "total_output_tokens": self.api_usage["total_output_tokens"],
                            "total_tokens": (
                                self.api_usage["total_input_tokens"]
                                + self.api_usage["total_output_tokens"]
                            ),
                        },
                        "concepts_stats": {
                            "total_concepts": total_concepts,
                            "concepts_with_aliases": concepts_with_aliases,
                            "total_aliases": total_aliases,
                            "avg_aliases_per_concept": avg_aliases,
                        },
                        "processing_time": {
                            "start": self.stats.start_time.strftime("%Y-%m-%d %H:%M:%S"),
                            "end": end_time.strftime("%Y-%m-%d %H:%M:%S"),
                            "duration_minutes": round(duration_minutes, 2),
                        },
                    }
                }
            }

            # 将元数据与概念词典合并
            output_data = {**metadata, **self.concept_dictionary}

            # 保存文件
            concept_path = OUTPUT_DIR / "ConceptDictionary.json"

            concept_path.write_text(
                json.dumps(output_data, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )

            # 输出最终状态
            self._print_end_status()

            # 输出保存结果信息
            current_time = datetime.now().strftime("%H:%M:%S")
            print(f"[{current_time}] SUCCESS  | ✅ Results saved to /data/out/")
            print("                           | - ConceptDictionary.json")

            return EXIT_SUCCESS

        except ValidationError as e:
            self.logger.error(f"Validation failed: {e}")

            # 输出错误状态
            current_time = datetime.now().strftime("%H:%M:%S")
            print(f"[{current_time}] FAILED   | ❌ Validation failed: {str(e)[:50]}...")
            print(f"[{current_time}] SAVING   | 💾 Attempting to save partial results...")

            # 尝试保存临时文件
            try:
                self._save_temp_dumps("validation_failed")
                print(
                    f"[{current_time}] INFO     | Check /logs/ for temporary files and diagnostics"
                )
            except Exception as dump_error:
                current_time = datetime.now().strftime("%H:%M:%S")
                print(
                    f"[{current_time}] ERROR    | ⚠️ Failed to save temp dumps: {dump_error}",
                    file=sys.stderr,
                )

            return EXIT_RUNTIME_ERROR

        except Exception as e:
            self.logger.error(f"Failed to save output files: {e}")

            # 尝试保存临时文件
            try:
                self._save_temp_dumps("io_error")
            except Exception as dump_error:
                current_time = datetime.now().strftime("%H:%M:%S")
                print(
                    f"[{current_time}] ERROR    | ⚠️ Failed to save temp dumps: {dump_error}",
                    file=sys.stderr,
                )

            return EXIT_IO_ERROR

    def _print_end_status(self):
        """向终端输出最终完成状态。"""
        current_time = datetime.now().strftime("%H:%M:%S")
        duration = datetime.now() - self.stats.start_time
        minutes, seconds = divmod(int(duration.total_seconds()), 60)

        print(
            f"[{current_time}] END      | Done | slices={self.stats.processed_slices} | "
            f"time={minutes}m {seconds}s"
        )


def main():
    """程序主入口。"""
    try:
        # 读取配置
        config = load_config(CONFIG_PATH)

        # 校验 `max_context_tokens` 相关参数
        max_context = config["itext2kg_concepts"].get("max_context_tokens", 128000)
        if not isinstance(max_context, int) or max_context < 1000:
            raise ValueError(f"Invalid max_context_tokens: {max_context}. Must be integer >= 1000")

        max_context_test = config["itext2kg_concepts"].get("max_context_tokens_test", 128000)
        if not isinstance(max_context_test, int) or max_context_test < 1000:
            raise ValueError(
                f"Invalid max_context_tokens_test: {max_context_test}. Must be integer >= 1000"
            )

        # 创建处理器并执行
        processor = SliceProcessor(config)
        return processor.run()

    except FileNotFoundError as e:
        print(f"Configuration file not found: {e}")
        return EXIT_CONFIG_ERROR
    except ValueError as e:
        print(f"Configuration error: {e}")
        return EXIT_CONFIG_ERROR
    except Exception as e:
        print(f"Unexpected error: {e}")
        import traceback

        traceback.print_exc()
        return EXIT_CONFIG_ERROR


if __name__ == "__main__":
    sys.exit(main())
