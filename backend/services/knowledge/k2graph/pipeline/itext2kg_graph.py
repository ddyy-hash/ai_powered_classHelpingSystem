#!/usr/bin/env python3
"""
从教学文本分片增量构建知识图谱。

该工具会顺序处理 `staging` 目录中的切片，
通过 `previous_response_id` 维持上下文，把切片发送给 LLM，
并结合预先抽取好的 `ConceptDictionary` 构建 `LearningChunkGraph`。
"""

from dotenv import load_dotenv

# 从 `.env` 文件加载环境变量
load_dotenv()

import json
import logging
import re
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

setup_console_encoding()

# 常量定义
CONFIG_PATH = Path(__file__).parent / "config.toml"
PROMPTS_DIR = Path(__file__).parent / "prompts"
SCHEMAS_DIR = Path(__file__).parent / "schemas"
STAGING_DIR = Path(__file__).parent.parent / "data" / "staging"
OUTPUT_DIR = Path(__file__).parent.parent / "data" / "out"
LOGS_DIR = Path(__file__).parent.parent / "logs"

GRAPH_EXTRACTION_PROMPT_FILE = "itext2kg_graph_extraction_general.md"
MAX_REPAIR_ATTEMPTS = 1
DEFAULT_DIFFICULTY = 3  # Default difficulty for Chunk nodes if not provided


@dataclass
class ProcessingStats:
    """图构建处理统计。"""

    total_slices: int = 0
    processed_slices: int = 0
    failed_slices: int = 0
    total_nodes: int = 0
    total_edges: int = 0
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
    """负责处理切片并构建知识图谱的主类。"""

    def __init__(self, config: Dict[str, Any]):
        """
        初始化处理器。

        参数：
            config: 从 `config.toml` 读取的配置
        """
        self.config = config["itext2kg_graph"]
        self.full_config = config  # 保留完整配置，供读取 `slicer` 参数等场景使用
        self.llm_client = OpenAIClient(self.config)
        self.logger = self._setup_logger()
        self.stats = ProcessingStats()

        # 初始化质量问题跟踪，用于后续去重统计
        self.quality_issues = {"duplicate_concepts_removed": 0, "anomalous_duplicates": []}

        # 加载 `ConceptDictionary`
        self.concept_dict = self._load_concept_dictionary()

        # 初始化图结构
        self.graph_nodes: List[Dict] = []  # 全部节点
        self.graph_edges: List[Dict] = []  # 全部边
        self.node_ids: Dict[str, int] = {}  # `{node_id: index}`，用于重复检测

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
        logger = logging.getLogger("itext2kg_graph")
        logger.setLevel(getattr(logging, self.config["log_level"].upper()))

        # 文件 handler
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        log_file = LOGS_DIR / f"itext2kg_graph_{timestamp}.log"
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

    def _load_concept_dictionary(self) -> Dict[str, Any]:
        """从输出目录加载 `ConceptDictionary`。"""
        concept_dict_path = OUTPUT_DIR / "ConceptDictionary.json"

        if not concept_dict_path.exists():
            self.logger.error(f"ConceptDictionary not found: {concept_dict_path}")
            print(f"ERROR: ConceptDictionary.json not found at {concept_dict_path}")
            print("Please run itext2kg_concepts.py first to extract concepts.")
            sys.exit(EXIT_INPUT_ERROR)

        try:
            with open(concept_dict_path, encoding="utf-8") as f:
                concept_dict = json.load(f)

            # 校验基础结构
            if "concepts" not in concept_dict:
                self.logger.error("Invalid ConceptDictionary structure: missing 'concepts' field")
                sys.exit(EXIT_INPUT_ERROR)

            self.logger.info(
                f"Loaded {len(concept_dict['concepts'])} concepts from ConceptDictionary"
            )
            print(f"Loaded {len(concept_dict['concepts'])} concepts from ConceptDictionary.json")

            return concept_dict

        except json.JSONDecodeError as e:
            self.logger.error(f"Failed to parse ConceptDictionary.json: {e}")
            sys.exit(EXIT_INPUT_ERROR)
        except Exception as e:
            self.logger.error(f"Failed to load ConceptDictionary: {e}")
            sys.exit(EXIT_IO_ERROR)

    def _load_extraction_prompt(self) -> str:
        """加载提示词模板，并替换其中的 schema 占位符。"""
        prompt_file = PROMPTS_DIR / GRAPH_EXTRACTION_PROMPT_FILE

        if not prompt_file.exists():
            self.logger.error(f"Graph extraction prompt not found: {prompt_file}")
            sys.exit(EXIT_CONFIG_ERROR)

        try:
            with open(prompt_file, encoding="utf-8") as f:
                prompt_template = f.read()

            # 加载 `LearningChunkGraph` 的 schema
            schema_file = SCHEMAS_DIR / "LearningChunkGraph.schema.json"
            with open(schema_file, encoding="utf-8") as f:
                learning_chunk_schema = f.read()

            # 将 schema 内容替换到提示词模板中
            prompt = prompt_template.replace("{learning_chunk_graph_schema}", learning_chunk_schema)

            return prompt

        except Exception as e:
            self.logger.error(f"Failed to load extraction prompt: {e}")
            sys.exit(EXIT_CONFIG_ERROR)

    def _load_slice(self, slice_file: Path) -> SliceData:
        """
        从文件中加载单个切片。

        参数：
            slice_file: 切片 JSON 文件路径

        返回：
            `SliceData` 对象
        """
        try:
            with open(slice_file, encoding="utf-8") as f:
                data = json.load(f)

            return SliceData(
                id=data["id"],
                order=data["order"],
                source_file=data["source_file"],
                slug=data["slug"],
                text=data["text"],
                slice_token_start=data["slice_token_start"],
                slice_token_end=data["slice_token_end"],
            )
        except Exception as e:
            self.logger.error(f"Failed to load slice {slice_file}: {e}")
            raise

    def _format_slice_input(self, slice_data: SliceData) -> str:
        """
        将切片数据与 `ConceptDictionary` 一起整理成 LLM 输入。

        参数：
            slice_data: 切片数据

        返回：
            同时包含 `ConceptDictionary` 与 `Slice` 的 JSON 字符串
        """
        input_obj = {
            "ConceptDictionary": self.concept_dict,  # 完整概念词典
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

        return json.dumps(input_obj, ensure_ascii=False)

    def validate_node_positions(
        self, nodes: List[Dict], slice_token_start: int
    ) -> Optional[List[Dict]]:
        """
        已废弃：在 ID 后处理完成后，不再需要额外校验位置。

        该方法仅为兼容旧逻辑保留，始终直接返回原始节点列表。

        参数：
            nodes: 待校验的节点列表
            slice_token_start: 当前切片起始 token 位置

        返回：
            原始节点列表，不执行实际校验
        """
        # 由于后处理中会修正 ID，这里不再做位置校验
        return nodes

    def _validate_node_positions_legacy(
        self, nodes: List[Dict], slice_token_start: int
    ) -> Optional[List[Dict]]:
        """
        历史版本的位置校验方法，仅保留作参考，不再实际使用。

        这里保存的是早期针对 `node_position` 计算的校验逻辑。
        """
        issues = []

        for node in nodes:
            if node.get("type") in ["Chunk", "Assessment"]:
                # 检查必需字段是否存在
                if "node_offset" not in node or "node_position" not in node:
                    issues.append(
                        {
                            "type": "missing_fields",
                            "node_id": node.get("id", "unknown"),
                            "error": "Missing node_offset or node_position",
                        }
                    )
                    continue

                node_offset = node.get("node_offset", 0)
                node_position = node.get("node_position", 0)
                node_id = node.get("id", "")

                # 检查 1：数值计算是否一致
                expected_position = slice_token_start + node_offset
                if node_position != expected_position:
                    issues.append(
                        {
                            "type": "math_error",
                            "node_id": node_id,
                            "stated_offset": node_offset,
                            "stated_position": node_position,
                            "expected_position": expected_position,
                            "error": f"Math error: {slice_token_start} + {node_offset} should be {expected_position}, not {node_position}",
                        }
                    )

                # 检查 2：位置必须不早于切片起点
                if node_position < slice_token_start:
                    issues.append(
                        {
                            "type": "invalid_position",
                            "node_id": node_id,
                            "node_position": node_position,
                            "error": f"Position {node_position} is before slice start {slice_token_start}",
                        }
                    )

                # 检查 3：ID 中的位置是否与声明位置一致
                id_parts = node_id.split(":")
                if node["type"] == "Chunk" and len(id_parts) >= 3:
                    try:
                        id_position = int(id_parts[-1])
                        if id_position != node_position:
                            issues.append(
                                {
                                    "type": "id_mismatch",
                                    "node_id": node_id,
                                    "id_position": id_position,
                                    "stated_position": node_position,
                                    "error": f"ID contains {id_position} but node_position is {node_position}",
                                }
                            )
                    except ValueError:
                        pass  # ID 格式问题在其他位置处理
                elif node["type"] == "Assessment" and len(id_parts) >= 4:
                    try:
                        id_position = int(id_parts[-2])
                        if id_position != node_position:
                            issues.append(
                                {
                                    "type": "id_mismatch",
                                    "node_id": node_id,
                                    "id_position": id_position,
                                    "stated_position": node_position,
                                    "error": f"ID contains {id_position} but node_position is {node_position}",
                                }
                            )
                    except ValueError:
                        pass

        if issues:
            self.logger.error(f"Found {len(issues)} node position validation issues:")
            for issue in issues:
                self.logger.error(f"  [{issue['type']}] {issue['error']}")
            return None  # Signal need for repair

        # 在 DEBUG 级别记录校验成功
        validated_count = len([n for n in nodes if n.get("type") in ["Chunk", "Assessment"]])
        if validated_count > 0:
            self.logger.debug(f"Validated {validated_count} nodes successfully")

        return nodes  # 校验通过

    def _process_llm_response(
        self, response_text: str, slice_id: str
    ) -> Tuple[bool, Optional[Dict]]:
        """
        解析并校验 LLM 响应，同时修正常见的 HTML 属性格式问题。

        参数：
            response_text: LLM 返回的原始文本
            slice_id: 当前切片 ID，用于日志定位

        返回：
            `(success, parsed_data)` 元组
        """
        try:
            # 若返回被 Markdown 代码块包裹，则先去掉包裹
            cleaned = response_text.strip()
            if cleaned.startswith("```"):
                lines = cleaned.split("\n")
                # 去掉第一行，例如 ```json
                if len(lines) > 1:
                    lines = lines[1:]
                # 若最后一行是结束围栏，也一并去掉
                if lines and lines[-1].startswith("```"):
                    lines = lines[:-1]
                cleaned = "\n".join(lines)

            # 清理 HTML 属性格式，修正常见 LLM 生成问题
            attributes = [
                "href",
                "src",
                "target",
                "action",
                "name",
                "frameborder",
                "width",
                "height",
                "align",
            ]
            for attr in attributes:
                # 修复形如 href='\"url\"' 的写法
                cleaned = re.sub(f'{attr}=[\'"]\\\\"([^"]*)\\\\"[\'"]', f'{attr}="\\1"', cleaned)
                # 修复形如 src="'url'" 的写法
                cleaned = re.sub(f"{attr}=\"'([^']*)'\"", f'{attr}="\\1"', cleaned)

            # 解析 JSON
            parsed = json.loads(cleaned)

            # 检查必要结构
            if "chunk_graph_patch" not in parsed:
                self.logger.error(f"Missing 'chunk_graph_patch' in response for {slice_id}")
                return False, None

            patch = parsed["chunk_graph_patch"]
            if "nodes" not in patch or "edges" not in patch:
                self.logger.error(f"Invalid patch structure for {slice_id}: missing nodes or edges")
                return False, None

            # 做基础结构校验
            if not isinstance(patch["nodes"], list) or not isinstance(patch["edges"], list):
                self.logger.error(
                    f"Invalid patch types for {slice_id}: nodes and edges must be lists"
                )
                return False, None

            return True, parsed

        except json.JSONDecodeError as e:
            self.logger.error(f"JSON decode error for {slice_id}: {e}")
            self.logger.debug(f"Failed to parse response: {response_text[:500]}...")
            return False, None
        except Exception as e:
            self.logger.error(f"Unexpected error processing response for {slice_id}: {e}")
            return False, None

    def _process_chunk_nodes(self, new_nodes: List[Dict]) -> List[Dict]:
        """
        处理 `Chunk` 与 `Assessment` 节点，并执行重复检查。

        对 `Concept` 节点，先直接加入，后续再交由专门的去重流程处理。

        参数：
            new_nodes: LLM 返回的节点列表

        返回：
            需要写入图中的节点列表
        """
        nodes_to_add = []

        for node in new_nodes:
            node_id = node.get("id", "")
            node_type = node.get("type", "")

            if node_type in ["Chunk", "Assessment"]:
                if node_id in self.node_ids:
                    # 节点已存在
                    existing_idx = self.node_ids[node_id]
                    existing_node = self.graph_nodes[existing_idx]

                    if node_type == "Chunk":
                        # 对 `Chunk` 节点优先保留文本更长的版本
                        existing_text = existing_node.get("text", "")
                        new_text = node.get("text", "")
                        if len(new_text) > len(existing_text):
                            self.graph_nodes[existing_idx] = node
                            self.logger.debug(f"Updated Chunk {node_id} with longer text")
                        else:
                            self.logger.debug(f"Skipping shorter duplicate Chunk {node_id}")
                    elif node_type == "Assessment":
                        # 对 `Assessment` 节点直接忽略重复项
                        self.logger.warning(f"Duplicate Assessment ID: {node_id}, skipping")
                else:
                    # 新节点，直接加入
                    # 若 `Chunk` 缺少难度字段，则补默认值
                    if node_type == "Chunk" and "difficulty" not in node:
                        self.logger.warning(
                            f"Chunk {node_id} missing difficulty, setting to {DEFAULT_DIFFICULTY}"
                        )
                        node["difficulty"] = DEFAULT_DIFFICULTY

                    nodes_to_add.append(node)
                    self.node_ids[node_id] = len(self.graph_nodes) + len(nodes_to_add) - 1

            elif node_type == "Concept":
                # `Concept` 节点始终以 `ConceptDictionary` 中的定义为准
                concept_id = node.get("id", "")
                concept_from_dict = None

                for concept in self.concept_dict["concepts"]:
                    if concept["concept_id"] == concept_id:
                        concept_from_dict = concept
                        break

                if concept_from_dict:
                    # 基于概念词典构造标准化的 `Concept` 节点
                    concept_node = {
                        "id": concept_id,
                        "type": "Concept",
                        "text": node.get(
                            "text", concept_from_dict["term"]["primary"]
                        ),  # 优先使用 LLM 返回文本，否则回退到主术语
                        "node_offset": node.get(
                            "node_offset", 0
                        ),  # 优先使用 LLM 返回值，否则默认为 0
                        "definition": concept_from_dict[
                            "definition"
                        ],  # 定义始终取自 `ConceptDictionary`
                    }
                    nodes_to_add.append(concept_node)
                    self.logger.debug(
                        f"Added Concept node {concept_id} with definition from dictionary"
                    )
                else:
                    self.logger.warning(
                        f"Concept {concept_id} not found in ConceptDictionary, skipping"
                    )
            else:
                # 未知节点类型
                self.logger.warning(f"Unknown node type: {node_type}")

        return nodes_to_add

    def _validate_edges(self, edges: List[Dict]) -> List[Dict]:
        """
        校验边数据，同时检查节点存在性并过滤重复边。

        参数：
            edges: 待校验的边列表

        返回：
            校验通过的边列表
        """
        valid_edges = []
        existing_edge_keys = set()

        # 构建已有边键集合
        for edge in self.graph_edges:
            key = (edge["source"], edge["target"], edge["type"])
            existing_edge_keys.add(key)

        for edge in edges:
            source = edge.get("source", "")
            target = edge.get("target", "")
            edge_type = edge.get("type", "")

            # 检查 `PREREQUISITE` 自环
            if edge_type == "PREREQUISITE" and source == target:
                self.logger.warning(f"Dropping PREREQUISITE self-loop: {source}")
                continue

            # 检查权重范围
            if "weight" in edge:
                weight = edge.get("weight", 0.5)
                if not (0 <= weight <= 1):
                    self.logger.warning(f"Invalid edge weight {weight}, setting to 0.5")
                    edge["weight"] = 0.5

            # 检查节点是否存在于图数据或概念词典中
            source_exists = source in self.node_ids or any(
                c["concept_id"] == source for c in self.concept_dict["concepts"]
            )
            target_exists = target in self.node_ids or any(
                c["concept_id"] == target for c in self.concept_dict["concepts"]
            )

            if not source_exists:
                self.logger.warning(f"Edge source not found: {source}")
                continue
            if not target_exists:
                self.logger.warning(f"Edge target not found: {target}")
                continue

            # 过滤重复边
            edge_key = (source, target, edge_type)
            if edge_key in existing_edge_keys:
                self.logger.info(f"Duplicate edge filtered: {source} -> {target} ({edge_type})")
                continue

            valid_edges.append(edge)
            existing_edge_keys.add(edge_key)

        return valid_edges

    def _add_mentions_edges(self, chunk_nodes: List[Dict]) -> int:
        """
        基于文本匹配自动补充 `Chunk -> Concept` 的 `MENTIONS` 边。

        边权重来自配置，同时会给自动补边写入标记。

        参数：
            chunk_nodes: `Chunk` 节点列表

        返回：
            新增的 `MENTIONS` 边数量
        """
        added_count = 0

        # 从配置读取权重，未配置时使用默认值
        mentions_weight = self.config.get("auto_mentions_weight", 0.35)

        # 收集当前所有 `MENTIONS` 边，包括 LLM 已返回的边
        existing_mentions = set()
        for edge in self.graph_edges:
            if edge["type"] == "MENTIONS":
                existing_mentions.add((edge["source"], edge["target"]))

        for chunk in chunk_nodes:
            if chunk.get("type") != "Chunk":
                continue

            chunk_id = chunk["id"]
            chunk_text = chunk.get("text", "").lower()  # Case-insensitive

            for concept in self.concept_dict["concepts"]:
                concept_id = concept["concept_id"]

                # 如果 `MENTIONS` 边已经存在，则跳过
                if (chunk_id, concept_id) in existing_mentions:
                    continue

                found = False

                # 先检索主术语
                primary = concept["term"]["primary"]
                pattern = r"\b" + re.escape(primary.lower()) + r"\b"
                if re.search(pattern, chunk_text):
                    found = True

                # 若主术语未命中，则继续检索别名
                if not found:
                    for alias in concept["term"].get("aliases", []):
                        pattern = r"\b" + re.escape(alias.lower()) + r"\b"
                        if re.search(pattern, chunk_text):
                            found = True
                            break

                # 匹配到概念后补充 `MENTIONS` 边
                if found:
                    edge = {
                        "source": chunk_id,
                        "target": concept_id,
                        "type": "MENTIONS",
                        "weight": mentions_weight,
                        "conditions": "auto_generated",
                    }
                    self.graph_edges.append(edge)
                    existing_mentions.add((chunk_id, concept_id))
                    added_count += 1
                    self.logger.debug(
                        f"Added automatic MENTIONS: {chunk_id} -> {concept_id} "
                        f"(weight={mentions_weight})"
                    )

        return added_count

    def _assign_final_ids(self, patch: Dict, slice_data: SliceData) -> None:
        """
        将临时 ID 替换为基于最终位置的正式 ID。

        必须在任何校验或后续处理之前执行。

        参数：
            patch: LLM 返回的图补丁，其中仍包含临时 ID
            slice_data: 当前切片数据，含 `slice_token_start`
        """
        # 为后续更新建立 ID 映射
        id_mapping = {}

        # 先处理节点
        for node in patch.get("nodes", []):
            old_id = node.get("id", "")
            node_type = node.get("type", "")

            # 检查必需的 `node_offset` 字段
            if "node_offset" not in node:
                self.logger.warning(f"Node {old_id} missing required node_offset field")
                continue

            node_offset = node["node_offset"]

            if node_type == "Chunk" and old_id.startswith("chunk_"):
                # 计算最终位置
                final_position = slice_data.slice_token_start + node_offset
                new_id = f"{slice_data.slug}:c:{final_position}"

                # 更新节点 ID
                node["id"] = new_id
                id_mapping[old_id] = new_id
                self.logger.debug(f"Replaced chunk ID: {old_id} -> {new_id}")

            elif node_type == "Assessment" and old_id.startswith("assessment_"):
                # 计算最终位置
                final_position = slice_data.slice_token_start + node_offset

                # 从临时 ID 中提取题目索引，例如 `assessment_1 -> 1`
                try:
                    index = old_id.split("_")[-1] if "_" in old_id else "0"
                except Exception:
                    index = "0"
                    self.logger.warning(f"Could not extract index from {old_id}, using 0")

                new_id = f"{slice_data.slug}:q:{final_position}:{index}"

                # 更新节点 ID
                node["id"] = new_id
                id_mapping[old_id] = new_id
                self.logger.debug(f"Replaced assessment ID: {old_id} -> {new_id}")

            # `Concept` 节点沿用 `ConceptDictionary` 中的 ID，不做修改

        # 再更新边中引用到的节点 ID
        for edge in patch.get("edges", []):
            if edge.get("source") in id_mapping:
                old_source = edge["source"]
                edge["source"] = id_mapping[old_source]
                self.logger.debug(f"Updated edge source: {old_source} -> {edge['source']}")

            if edge.get("target") in id_mapping:
                old_target = edge["target"]
                edge["target"] = id_mapping[old_target]
                self.logger.debug(f"Updated edge target: {old_target} -> {edge['target']}")

        self.logger.info(
            f"Post-processing: replaced {len(id_mapping)} temporary IDs with final position-based IDs"
        )

    def _deduplicate_patch_nodes(self, graph: Dict, patch: Dict, slice_id: str) -> Dict:
        """
        在合并前去掉补丁中的重复节点。

        规则：
        - 重复的 `Concept` 节点静默移除，这是预期行为
        - 重复的 `Chunk` 或 `Assessment` 节点会记录 `WARNING`
        - 保留首次出现的节点，移除后续重复项
        - 同时累积统计信息，供元数据使用

        参数：
            graph: 当前图状态
            patch: 待去重的新补丁
            slice_id: 当前切片标识，用于日志记录

        返回：
            去重后的补丁对象
        """
        # 收集图中已有的节点 ID
        existing_ids = set()
        for node in self.graph_nodes:
            existing_ids.add(node.get("id", ""))

        # 处理补丁中的节点
        deduplicated_nodes = []
        concepts_removed = 0
        anomalous_duplicates = []

        for node in patch.get("nodes", []):
            node_id = node.get("id", "")
            node_type = node.get("type", "")

            if node_id in existing_ids:
                # 发现重复节点
                if node_type == "Concept":
                    # `Concept` 节点重复属于预期情况，直接静默移除
                    concepts_removed += 1
                    self.logger.debug(f"Removed duplicate Concept node: {node_id}")
                else:
                    # `Chunk` 或 `Assessment` 重复属于异常，需要记录警告
                    self.logger.warning(
                        f"Unexpected duplicate {node_type} node: {node_id} in slice {slice_id}"
                    )
                    anomalous_duplicates.append(
                        {"node_id": node_id, "node_type": node_type, "slice_id": slice_id}
                    )
            else:
                # 非重复节点，保留
                deduplicated_nodes.append(node)
                existing_ids.add(node_id)  # Add to set for checking within patch

        # 更新统计信息
        self.quality_issues["duplicate_concepts_removed"] += concepts_removed
        self.quality_issues["anomalous_duplicates"].extend(anomalous_duplicates)

        # 返回修改后的补丁
        return {**patch, "nodes": deduplicated_nodes}

    def _add_to_graph(self, patch: Dict, slice_data: SliceData) -> None:
        """
        对补丁执行完整处理后合并进图结构。

        参数：
            patch: LLM 返回的图补丁
            slice_data: 当前切片数据
        """
        # 先去重，再执行合并
        patch = self._deduplicate_patch_nodes({"nodes": self.graph_nodes}, patch, slice_data.id)

        # 处理节点，内部已带重复处理逻辑
        new_nodes = patch.get("nodes", [])

        # 处理节点，尤其是 `Chunk` 与 `Assessment` 的重复情况
        nodes_to_add = self._process_chunk_nodes(new_nodes)
        self.graph_nodes.extend(nodes_to_add)

        # 更新统计
        self.stats.total_nodes = len(self.graph_nodes)

        # 校验并处理边
        new_edges = patch.get("edges", [])
        valid_edges = self._validate_edges(new_edges)
        self.graph_edges.extend(valid_edges)

        # 更新统计
        self.stats.total_edges = len(self.graph_edges)

        # 为全部 `Chunk` 自动补充 `MENTIONS` 边
        # 既覆盖新切片中的节点，也覆盖之前漏掉的提及关系
        all_chunk_nodes = [n for n in self.graph_nodes if n.get("type") == "Chunk"]
        mentions_added = self._add_mentions_edges(all_chunk_nodes)

        if mentions_added > 0:
            self.logger.info(f"Added {mentions_added} automatic MENTIONS edges")
            self.stats.total_edges = len(self.graph_edges)

    def _validate_graph_intermediate(self) -> bool:
        """
        在每个切片处理后校验图不变量，允许 `Concept` 重复存在。

        返回：
            若校验通过则返回 `True`，否则返回 `False`
        """
        # 检查 `Chunk` 和 `Assessment` 的 ID 唯一性，`Concept` 不在此限制内
        chunk_assessment_ids = set()

        for node in self.graph_nodes:
            if node.get("type") in ["Chunk", "Assessment"]:
                node_id = node.get("id", "")
                if node_id in chunk_assessment_ids:
                    self.logger.error(f"Duplicate {node['type']} ID found: {node_id}")
                    return False
                chunk_assessment_ids.add(node_id)

        # 如有需要，可继续在这里补充更多不变量检查
        return True

    def _validate_node_uniqueness(self, graph: Dict) -> Tuple[bool, List]:
        """
        校验图中所有节点 ID 是否唯一。

        参数：
            graph: 含节点列表的图字典

        返回：
            `(is_valid, list_of_duplicates)` 元组
        """
        node_ids = {}
        duplicates = []

        # 检查全部节点
        for node in graph.get("nodes", []):
            node_id = node.get("id", "")
            node_type = node.get("type", "")

            if node_id in node_ids:
                # 发现重复节点
                duplicates.append(
                    {"id": node_id, "type": node_type, "first_occurrence_type": node_ids[node_id]}
                )
            else:
                node_ids[node_id] = node_type

        is_valid = len(duplicates) == 0
        return is_valid, duplicates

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
            "error": error,
            "repair_response": repair_response,
        }

        try:
            bad_response_file.write_text(
                json.dumps(bad_data, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            self.logger.debug(f"Saved bad response to {bad_response_file}")
        except Exception as e:
            self.logger.error(f"Failed to save bad response: {e}")

    def _save_temp_dumps(self, reason: str) -> None:
        """
        在严重错误场景下保存临时转储。

        参数：
            reason: 保存原因，例如 `validation_failed`、`io_error`
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        # 保存当前图状态
        graph_path = LOGS_DIR / f"LearningChunkGraph_temp_{reason}_{timestamp}.json"
        graph_data = {"nodes": self.graph_nodes, "edges": self.graph_edges}

        try:
            graph_path.write_text(
                json.dumps(graph_data, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            self.logger.info(f"Saved temporary graph to: {graph_path}")
        except Exception as e:
            self.logger.error(f"Failed to save temporary graph: {e}")

        # 保存处理统计
        stats_path = LOGS_DIR / f"processing_stats_{reason}_{timestamp}.json"
        stats_data = {
            "timestamp": datetime.now().isoformat(),
            "reason": reason,
            "stats": {
                "total_slices": self.stats.total_slices,
                "processed_slices": self.stats.processed_slices,
                "failed_slices": self.stats.failed_slices,
                "total_nodes": self.stats.total_nodes,
                "total_edges": self.stats.total_edges,
                "total_tokens_used": self.stats.total_tokens_used,
                "processing_time": str(datetime.now() - self.stats.start_time),
            },
        }

        try:
            stats_path.write_text(
                json.dumps(stats_data, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            self.logger.info(f"Saved processing stats to: {stats_path}")
        except Exception as e:
            self.logger.error(f"Failed to save processing stats: {e}")

    def _process_single_slice(self, slice_file: Path) -> bool:
        """
        处理单个切片，并对超时与 JSON 错误执行重试。

        参数：
            slice_file: 切片文件路径

        返回：
            成功时返回 `True`，出现关键错误时返回 `False`
        """
        # 加载切片数据
        try:
            slice_data = self._load_slice(slice_file)
        except Exception as e:
            self.logger.error(f"Failed to load slice {slice_file}: {e}")
            return False

        slice_id = slice_data.id
        slice_token_start = slice_data.slice_token_start
        slice_order = slice_data.order

        # 记录处理开始
        self.logger.info(
            json.dumps(
                {
                    "timestamp": datetime.now().isoformat(),
                    "level": "INFO",
                    "event": "slice_start",
                    "slice_id": slice_id,
                    "order": slice_order,
                    "slice_token_start": slice_token_start,
                    "total": self.stats.total_slices,
                }
            )
        )

        # 使用完整 `ConceptDictionary` 组装输入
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
                            "Focus on essential nodes and edges only."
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
                self.stats.total_tokens_used += usage.total_tokens

                # 记录 LLM 响应
                self.logger.debug(
                    json.dumps(
                        {
                            "timestamp": datetime.now().isoformat(),
                            "level": "DEBUG",
                            "event": "llm_response",
                            "slice_id": slice_id,
                            "response_id": response_id,
                            "usage": {
                                "input_tokens": usage.input_tokens,
                                "output_tokens": usage.output_tokens,
                                "reasoning_tokens": usage.reasoning_tokens,
                                "total_tokens": usage.total_tokens,
                            },
                        }
                    )
                )

                # 尝试解析 JSON
                success, parsed = self._process_llm_response(response_text, slice_id)

                if not success:
                    last_error_type = "json"
                    if attempt == max_retries:
                        # 严重错误：缺失当前切片结果时，图构建无法继续
                        self._save_bad_response(
                            slice_id,
                            response_text,
                            f"JSON validation failed after {max_retries} retries",
                        )
                        current_time = datetime.now().strftime("%H:%M:%S")
                        print(
                            f"[{current_time}] ERROR    | ❌ "
                            f"{slice_order:03d}/{self.stats.total_slices:03d} | "
                            f"{slice_id} | JSON validation failed after "
                            f"{max_retries} retries"
                        )
                        print(
                            f"[{current_time}] FAILED   | ❌ Cannot continue without slice "
                            f"{slice_id}"
                        )
                        self.logger.error(
                            f"JSON validation failed for slice {slice_id} after "
                            f"{max_retries} retries"
                        )
                        self._save_temp_dumps(f"critical_slice_failure_{slice_id}")
                        return False  # Will lead to EXIT_RUNTIME_ERROR
                    continue  # 进入下一次重试

                # 成功后确认响应
                self.llm_client.confirm_response()

                # JSON 合法后，执行后处理修正 ID
                if parsed and "chunk_graph_patch" in parsed:
                    patch = parsed["chunk_graph_patch"]

                    # 将临时 ID 替换为最终位置 ID
                    self._assign_final_ids(patch, slice_data)

                    # 位置修正已在 ID 后处理中完成，此处直接合并
                    self._add_to_graph(patch, slice_data)

                    # 执行中间校验
                    if not self._validate_graph_intermediate():
                        self.logger.error(f"Intermediate validation failed after {slice_id}")
                        self._save_temp_dumps(f"validation_error_{slice_id}")
                        return False

                    # 只有成功时才更新 `previous_response_id`
                    self.previous_response_id = response_id

                    # 记录成功信息
                    elapsed = int(time.time() - start_time)
                    current_time = datetime.now().strftime("%H:%M:%S")
                    print(
                        f"[{current_time}] SLICE    | ✅ "
                        f"{slice_order:03d}/{self.stats.total_slices} | "
                        f"tokens_used={self._format_tokens(self.stats.total_tokens_used)} | "
                        f"{elapsed}s | nodes={self.stats.total_nodes} | "
                        f"edges={self.stats.total_edges}"
                    )

                    self.logger.info(
                        json.dumps(
                            {
                                "timestamp": datetime.now().isoformat(),
                                "level": "INFO",
                                "event": "slice_complete",
                                "slice_id": slice_id,
                                "nodes_added": len(patch.get("nodes", [])),
                                "edges_added": len(patch.get("edges", [])),
                                "total_nodes": self.stats.total_nodes,
                                "total_edges": self.stats.total_edges,
                            }
                        )
                    )

                    return True

                return False

            except TimeoutError as e:
                last_error_type = "timeout"
                current_time = datetime.now().strftime("%H:%M:%S")
                if attempt == max_retries:
                    # 严重错误：缺失当前切片结果时，图构建无法继续
                    print(
                        f"[{current_time}] ERROR    | ❌ "
                        f"{slice_order:03d}/{self.stats.total_slices:03d} | "
                        f"{slice_id} | Timeout after {max_retries} retries"
                    )
                    print(
                        f"[{current_time}] FAILED   | ❌ Cannot continue without slice {slice_id}"
                    )
                    self.logger.error(
                        f"Timeout processing slice {slice_id} after {max_retries} retries: {e}"
                    )
                    self._save_temp_dumps(f"timeout_failure_{slice_id}")
                    return False  # Will lead to EXIT_RUNTIME_ERROR
                # 重试前等待，按 30s、60s、90s 递增
                wait_time = 30 * (attempt + 1)
                print(
                    f"[{current_time}] REPAIR   | ⏳ Timeout occurred, waiting {wait_time}s "
                    f"before retry..."
                )
                time.sleep(wait_time)

            except (openai.RateLimitError, openai.APIError) as e:
                # 这类错误由 `llm_client` 内部自行控制重试
                self.logger.error(f"API error processing slice {slice_id}: {e}")
                raise  # 继续向上抛出

            except Exception as e:
                # 非预期错误视为关键问题
                current_time = datetime.now().strftime("%H:%M:%S")
                self.logger.error(f"Unexpected error processing slice {slice_id}: {e}")
                print(
                    f"[{current_time}] ERROR    | ❌ "
                    f"{slice_order:03d}/{self.stats.total_slices:03d} | "
                    f"{slice_id} | Unexpected error: {type(e).__name__}"
                )
                print(f"[{current_time}] FAILED   | ❌ Cannot continue without slice {slice_id}")
                self._save_temp_dumps(f"unexpected_error_{slice_id}")
                return False  # Will lead to EXIT_RUNTIME_ERROR

        # 理论上不应执行到这里
        return False

    def run(self) -> int:
        """
        主处理循环。

        返回：
            退出码
        """
        # 读取全部切片文件
        slice_files = sorted(STAGING_DIR.glob("*.slice.json"))
        if not slice_files:
            self.logger.error("No slice files found in staging directory")
            print(f"ERROR: No slice files found in {STAGING_DIR}")
            return EXIT_INPUT_ERROR

        self.stats.total_slices = len(slice_files)

        # 先从第一片和最后一片推断总 token 数与来源标识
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

        # 输出开始信息
        model = self.config["model"]
        tpm_limit = self.config["tpm_limit"]
        timestamp = datetime.now().strftime("%H:%M:%S")
        print(
            f"[{timestamp}] START    | {self.stats.total_slices} slices | "
            f"model={model} | tpm={tpm_limit // 1000}k"
        )

        # 逐个处理切片
        for slice_file in slice_files:
            success = self._process_single_slice(slice_file)

            if success:
                self.stats.processed_slices += 1
            else:
                self.stats.failed_slices += 1
                # 错误信息已在 `_process_single_slice` 中输出
                # 缺失切片时，图构建不能继续
                return EXIT_RUNTIME_ERROR

        # 检查是否至少成功处理了一个切片
        if self.stats.processed_slices == 0:
            timestamp = datetime.now().strftime("%H:%M:%S")
            print(f"[{timestamp}] FAILED   | ❌ All slices failed processing")
            return EXIT_RUNTIME_ERROR

        # 保存前先检查节点唯一性
        graph_data = {"nodes": self.graph_nodes, "edges": self.graph_edges}
        is_unique, duplicates = self._validate_node_uniqueness(graph_data)
        if not is_unique:
            self.logger.error(f"Graph contains duplicate node IDs: {duplicates}")
            # 继续执行，但把问题写入元数据

        # 保存结果
        output_path = OUTPUT_DIR / "LearningChunkGraph_raw.json"
        try:
            # 统计图数据规模
            graph_stats = {
                "total_nodes": len(self.graph_nodes),
                "chunks": len([n for n in self.graph_nodes if n.get("type") == "Chunk"]),
                "concepts": len([n for n in self.graph_nodes if n.get("type") == "Concept"]),
                "assessments": len([n for n in self.graph_nodes if n.get("type") == "Assessment"]),
                "total_edges": len(self.graph_edges),
                "edge_types": {},
            }

            # 统计边类型分布
            for edge in self.graph_edges:
                edge_type = edge.get("type", "UNKNOWN")
                graph_stats["edge_types"][edge_type] = (
                    graph_stats["edge_types"].get(edge_type, 0) + 1
                )

            # 安全读取配置值
            config = self.config.copy()
            slicer_config = self.full_config.get("slicer", {})

            # 获取 `ConceptDictionary` 中的概念数量
            concepts_count = len(self.concept_dict.get("concepts", []))

            # 收集元数据
            end_time = datetime.now()
            duration_minutes = (end_time - self.stats.start_time).total_seconds() / 60

            metadata = {
                "_meta": {
                    "itext2kg_graph": {
                        "generated_at": end_time.strftime("%Y-%m-%d %H:%M:%S"),
                        "config": {
                            "model": config.get("model"),
                            "temperature": config.get("temperature"),
                            "max_output_tokens": config.get("max_completion"),
                            "reasoning_effort": config.get("reasoning_effort"),
                            "overlap": slicer_config.get("overlap", 0),
                            "slice_size": slicer_config.get("max_tokens", 5000),
                            "auto_mentions_weight": config.get("auto_mentions_weight", 0.35),
                        },
                        "source": {
                            "total_slices": self.stats.total_slices,
                            "processed_slices": self.stats.processed_slices,
                            "total_tokens": self.total_source_tokens,
                            "slug": self.source_slug,
                            "concepts_used": concepts_count,
                        },
                        "api_usage": {
                            "total_requests": self.api_usage["total_requests"],
                            "total_input_tokens": self.api_usage["total_input_tokens"],
                            "total_output_tokens": self.api_usage["total_output_tokens"],
                            "total_tokens": self.api_usage["total_input_tokens"]
                            + self.api_usage["total_output_tokens"],
                        },
                        "graph_stats": graph_stats,
                        "processing_time": {
                            "start": self.stats.start_time.strftime("%Y-%m-%d %H:%M:%S"),
                            "end": end_time.strftime("%Y-%m-%d %H:%M:%S"),
                            "duration_minutes": round(duration_minutes, 2),
                        },
                        "quality_issues": {
                            "duplicate_concepts_removed": self.quality_issues[
                                "duplicate_concepts_removed"
                            ],
                            "anomalous_duplicates": self.quality_issues["anomalous_duplicates"],
                            "graph_has_duplicates": not is_unique,
                            "remaining_duplicates": duplicates if not is_unique else [],
                        },
                    }
                }
            }

            # 将元数据与图数据合并
            output_data = {**metadata, "nodes": self.graph_nodes, "edges": self.graph_edges}

            # 保存前做基础结构校验
            if not self.graph_nodes:
                self.logger.warning("No nodes in final graph")
            if not self.graph_edges:
                self.logger.warning("No edges in final graph")

            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(output_data, f, ensure_ascii=False, indent=2)

            timestamp = datetime.now().strftime("%H:%M:%S")
            print(f"[{timestamp}] SUCCESS  | ✅ Results saved to /data/out/")
            print("                    | - LearningChunkGraph_raw.json")
            print(f"                    | - Nodes: {len(self.graph_nodes)}")
            print(f"                    | - Edges: {len(self.graph_edges)}")

        except Exception as e:
            self.logger.error(f"Failed to save results: {e}")
            self._save_temp_dumps("io_error")
            return EXIT_IO_ERROR

        # 输出完成信息
        elapsed = int(time.time() - self.stats.start_time.timestamp())
        elapsed_str = f"{elapsed // 60}m {elapsed % 60}s"
        timestamp = datetime.now().strftime("%H:%M:%S")
        print(
            f"[{timestamp}] END      | Done | slices={self.stats.total_slices} | time={elapsed_str}"
        )

        # 记录最终统计
        self.logger.info(
            json.dumps(
                {
                    "timestamp": datetime.now().isoformat(),
                    "level": "INFO",
                    "event": "processing_complete",
                    "stats": {
                        "total_slices": self.stats.total_slices,
                        "processed_slices": self.stats.processed_slices,
                        "failed_slices": self.stats.failed_slices,
                        "total_nodes": self.stats.total_nodes,
                        "total_edges": self.stats.total_edges,
                        "total_tokens_used": self.stats.total_tokens_used,
                        "processing_time": elapsed_str,
                    },
                }
            )
        )

        return EXIT_SUCCESS


def main():
    """程序主入口。"""
    try:
        # 读取配置
        config = load_config(CONFIG_PATH)

        # 创建处理器并执行
        processor = SliceProcessor(config)
        exit_code = processor.run()

        sys.exit(exit_code)

    except KeyboardInterrupt:
        print("\n[INTERRUPT] Processing stopped by user")
        sys.exit(EXIT_RUNTIME_ERROR)
    except Exception as e:
        print("[FATAL] Unexpected error: " + str(e))
        sys.exit(EXIT_RUNTIME_ERROR)


if __name__ == "__main__":
    main()
