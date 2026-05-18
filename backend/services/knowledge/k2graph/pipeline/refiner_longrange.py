#!/usr/bin/env python
"""
为知识图谱补充长距离连接的工具。

该模块用于寻找在初次处理时未出现在同一上下文中的潜在关联节点，
先通过语义相似度筛选候选，再借助 LLM 判断应补充的连接类型。
"""

from dotenv import load_dotenv

# 从 `.env` 文件加载环境变量
load_dotenv()

import json
import logging
import shutil
import sys
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import openai

# 将项目根目录加入 `PYTHONPATH`，保证导入路径正确
sys.path.insert(0, str(Path(__file__).parent.parent))

import faiss
import numpy as np

from src.utils.config import load_config

# 为 Windows 控制台设置 UTF-8 编码
from src.utils.console_encoding import setup_console_encoding
from src.utils.exit_codes import (
    EXIT_API_LIMIT_ERROR,
    EXIT_CONFIG_ERROR,
    EXIT_INPUT_ERROR,
    EXIT_IO_ERROR,
    EXIT_RUNTIME_ERROR,
    EXIT_SUCCESS,
)
from src.utils.llm_client import OpenAIClient
from src.utils.llm_embeddings import get_embeddings
from src.utils.validation import validate_graph_invariants, validate_json

setup_console_encoding()

# 初始化基础日志配置
logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(levelname)-8s | %(message)s",
    datefmt="%H:%M:%S",
)

# 抑制 OpenAI SDK 的 HTTP 请求日志，仅保留警告及以上级别
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("openai").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

logger = logging.getLogger("refiner")


def extract_source_slug(node_id: str) -> str:
    """
    从节点 ID 中提取来源文档标识。

    节点 ID 常见格式：
    - `Chunk`: `{slug}:c:{position}`
    - `Assessment`: `{slug}:q:{position}:{index}`
    - `Concept`: `{slug}:p:{concept_name}`

    返回：
        来源标识，例如 `java101`、`cs_intro`
    """
    parts = node_id.split(":")
    if len(parts) >= 2:
        return parts[0]
    return "unknown"


def extract_global_position(node_id: str) -> int:
    """
    从 `Chunk` 或 `Assessment` 节点 ID 中提取全局位置。

    说明：
        该函数只会处理通过前置过滤的节点，因此输入只应包含
        `Chunk` 与 `Assessment` 两类节点。
        `Concept` 节点不会进入这里。

    ID 格式：
    - `Chunk`: `{slug}:c:{position}`
    - `Assessment`: `{slug}:q:{position}:{index}`

    参数：
        node_id: 节点标识，必须是 `Chunk` 或 `Assessment`

    返回：
        以 token 为单位的全局位置

    异常：
        ValueError: 当 ID 格式异常时抛出，这通常意味着程序存在缺陷
    """
    parts = node_id.split(":")

    if len(parts) >= 3 and parts[1] in ["c", "q"]:
        try:
            return int(parts[2])
        except ValueError as e:
            raise ValueError(f"Cannot parse position from ID: {node_id}") from e

    raise ValueError(f"Unexpected node ID format: {node_id}")


def setup_json_logging(config: Dict) -> logging.Logger:
    """
    为长距离连接补充流程配置 JSON Lines 日志。

    参数：
        config: `refiner` 配置段

    返回：
        配置完成的日志实例
    """
    import json
    import logging
    from datetime import datetime, timezone

    # 创建日志目录
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)

    # 生成日志文件名
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    log_file = log_dir / f"refiner_longrange_{timestamp}.log"

    # 定义 JSON Lines 专用格式化器
    class JSONLineFormatter(logging.Formatter):
        def format(self, record):
            log_data = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "level": record.levelname,
                "event": getattr(record, "event", "log"),
            }

            # 从日志记录对象中补充额外字段
            for key in [
                "slice_id",
                "node_id",
                "concept_id",
                "action",
                "source",
                "target",
                "type",
                "weight",
                "conditions",
                "pairs_count",
                "tokens_used",
                "duration_ms",
                "edges_added",
                "error",
            ]:
                if hasattr(record, key):
                    log_data[key] = getattr(record, key)

            # 如果存在普通消息内容，也一并写入
            if record.getMessage():
                log_data["message"] = record.getMessage()

            # `DEBUG` 级别下记录更多调试信息
            if record.levelname == "DEBUG":
                for key in [
                    "prompt",
                    "response",
                    "raw_response",
                    "new_aliases",
                    "old_len",
                    "new_len",
                    "similarity",
                ]:
                    if hasattr(record, key):
                        log_data[key] = getattr(record, key)

            return json.dumps(log_data, ensure_ascii=False)

    # 创建专用 logger
    logger = logging.getLogger("refiner")
    logger.setLevel(
        logging.DEBUG if config.get("log_level", "info").lower() == "debug" else logging.INFO
    )

    # 清理已有 handler，避免重复输出
    logger.handlers = []

    # 文件 handler，输出 JSON Lines
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setFormatter(JSONLineFormatter())
    logger.addHandler(file_handler)

    # 如需启用控制台 handler，可改为普通文本格式输出
    # console_handler = logging.StreamHandler()
    # console_handler.setFormatter(logging.Formatter(
    #    '[%(asctime)s] %(levelname)-8s | %(message)s',
    # datefmt='%H:%M:%S'
    # ))
    # console_handler.setLevel(logging.INFO)  # 控制台仅输出重要信息
    # logger.addHandler(console_handler)

    # 记录任务启动信息
    logger.info(
        "Refiner started",
        extra={
            "event": "refiner_longrange_start",
            "config": {
                "model": config["model"],
                "tpm_limit": config["tpm_limit"],
                "sim_threshold": config["sim_threshold"],
                "max_pairs_per_node": config["max_pairs_per_node"],
            },
        },
    )

    return logger


def log_edge_operation(logger: logging.Logger, operation: str, edge: Dict, **kwargs):
    """
    以结构化格式记录边操作。

    参数：
        logger: 日志实例
        operation: 操作类型，例如 `added`、`updated`、`replaced`、`removed`
        edge: 边数据
        **kwargs: 额外日志字段
    """
    extra = {
        "event": f"edge_{operation}",
        "source": edge.get("source"),
        "target": edge.get("target"),
        "type": edge.get("type"),
        "weight": edge.get("weight"),
    }
    extra.update(kwargs)

    message = f"Edge {operation}: {edge.get('source')} -> {edge.get('target')} ({edge.get('type')})"

    if operation in ["updated", "replaced"]:
        logger.info(message, extra=extra)
    else:
        logger.debug(message, extra=extra)


def validate_refiner_longrange_config(config: Dict) -> None:
    """
    校验长距离连接补充模块的配置参数。

    参数：
        config: 配置中的 `[refiner]` 段

    异常：
        ValueError: 当参数不合法时抛出
    """
    # 检查必填参数
    required = [
        "embedding_model",
        "sim_threshold",
        "max_pairs_per_node",
        "model",
        "api_key",
        "tpm_limit",
        "max_completion",
        "faiss_M",
        "faiss_metric",
    ]

    for param in required:
        if param not in config:
            raise ValueError(f"Missing required parameter: {param}")

    # 检查 `api_key`
    if not config["api_key"].strip():
        raise ValueError("api_key cannot be empty")

    # 检查取值范围
    if not 0 <= config["sim_threshold"] <= 1:
        raise ValueError(f"sim_threshold must be in [0,1], got {config['sim_threshold']}")

    if config["max_pairs_per_node"] <= 0:
        raise ValueError(f"max_pairs_per_node must be > 0, got {config['max_pairs_per_node']}")

    # 检查 FAISS 参数
    if config["faiss_M"] <= 0:
        raise ValueError(f"faiss_M must be > 0, got {config['faiss_M']}")

    if config["faiss_metric"] not in ["INNER_PRODUCT", "L2"]:
        raise ValueError(f"faiss_metric must be INNER_PRODUCT or L2, got {config['faiss_metric']}")

    # 对 `o*` 模型补充校验推理参数
    if config.get("model", "").startswith("o"):
        if config.get("reasoning_effort") not in ["low", "medium", "high", None]:
            raise ValueError(
                f"reasoning_effort must be low/medium/high, got {config.get('reasoning_effort')}"
            )

        if config.get("reasoning_summary") not in ["auto", "concise", "detailed", None]:
            raise ValueError(
                f"reasoning_summary must be auto/concise/detailed, "
                f"got {config.get('reasoning_summary')}"
            )


def load_and_validate_graph(input_path: Path) -> Dict:
    """
    读取并校验图数据。

    参数：
        input_path: 图文件路径

    返回：
        已加载并校验通过的图对象

    异常：
        Exception: 读取失败或校验失败时抛出
    """
    if not input_path.exists():
        raise FileNotFoundError(f"Input file not found: {input_path}")

    with open(input_path, encoding="utf-8") as f:
        graph_data = json.load(f)

    # 校验图结构
    if "nodes" in graph_data and "edges" in graph_data:
        # 保留完整结构，包括可选的 `_meta`
        graph = graph_data
    else:
        raise ValueError("Invalid graph structure: missing nodes or edges")

    # 按模式只校验 `nodes` 与 `edges`
    validate_json({"nodes": graph["nodes"], "edges": graph["edges"]}, "LearningChunkGraph")

    return graph


def extract_target_nodes(graph: Dict) -> List[Dict]:
    """
    提取类型为 `Chunk` 与 `Assessment` 的目标节点。

    参数：
        graph: 知识图谱

    返回：
        目标节点列表
    """
    target_types = {"Chunk", "Assessment"}
    return [node for node in graph.get("nodes", []) if node.get("type") in target_types]


def build_edges_index(graph: Dict) -> Dict[str, Dict[str, List[Dict]]]:
    """
    为已有边构建快速索引。

    参数：
        graph: 知识图谱

    返回：
        结构形如 `{source_id: {target_id: [edges]}}` 的索引字典
    """
    edges_index = {}

    for edge in graph.get("edges", []):
        source = edge["source"]
        target = edge["target"]

        if source not in edges_index:
            edges_index[source] = {}

        if target not in edges_index[source]:
            edges_index[source][target] = []

        edges_index[source][target].append(edge)

    return edges_index


def get_node_embeddings(
    nodes: List[Dict], config: Dict, logger: logging.Logger
) -> Dict[str, np.ndarray]:
    """
    为全部节点获取向量表示。

    参数：
        nodes: 节点列表，只包含 `Chunk` 与 `Assessment`
        config: 长距离连接补充模块配置
        logger: 日志实例

    返回：
        结构形如 `{node_id: embedding_vector}` 的字典
    """
    logger.info(f"Getting embeddings for {len(nodes)} nodes")

    # 按节点顺序提取文本
    texts = []
    node_ids = []

    for node in nodes:
        if node.get("text", "").strip():
            texts.append(node["text"])
            node_ids.append(node["id"])
        else:
            logger.warning(f"Node {node['id']} has empty text, skipping")

    if not texts:
        logger.error("No texts to get embeddings for")
        return {}

    try:
        # 分批请求向量
        embeddings = get_embeddings(texts, config)

        # 构建便于快速访问的字典
        embeddings_dict = {}
        for i, node_id in enumerate(node_ids):
            embeddings_dict[node_id] = embeddings[i]

        logger.info(f"Successfully obtained embeddings for {len(embeddings_dict)} nodes")
        return embeddings_dict

    except Exception as e:
        logger.error(f"Failed to get embeddings: {e}")
        raise


def build_similarity_index(
    embeddings_dict: Dict[str, np.ndarray],
    nodes: List[Dict],
    config: Dict,
    logger: logging.Logger,
) -> Tuple[faiss.Index, List[str]]:
    """
    构建用于相似节点检索的 FAISS 索引。

    参数：
        embeddings_dict: 结构形如 `{node_id: embedding}` 的字典
        nodes: 按 `local_start` 升序排列的节点列表
        config: 长距离连接补充模块配置
        logger: 日志实例

    返回：
        `(faiss_index, node_ids_list)`，其中后者表示向量加入索引时的节点顺序
    """
    # 按全局位置排序，保证结果可复现
    sorted_nodes = sorted(nodes, key=lambda n: (extract_global_position(n["id"]), n["id"]))

    # 按排序后的顺序收集向量
    embeddings_list = []
    node_ids_list = []

    for node in sorted_nodes:
        if node["id"] in embeddings_dict:
            embeddings_list.append(embeddings_dict[node["id"]])
            node_ids_list.append(node["id"])

    if not embeddings_list:
        raise ValueError("No embeddings to build index")

    # 转换为 `numpy` 矩阵
    embeddings_matrix = np.array(embeddings_list, dtype=np.float32)
    dim = embeddings_matrix.shape[1]  # Should be 1536

    logger.info(
        f"Building FAISS index: dim={dim}, M={config['faiss_M']}, metric={config['faiss_metric']}"
    )

    # 创建 HNSW 索引
    if config["faiss_metric"] == "INNER_PRODUCT":
        metric = faiss.METRIC_INNER_PRODUCT
    else:
        # 为未来扩展其他距离度量预留分支
        metric = faiss.METRIC_L2

    index = faiss.IndexHNSWFlat(dim, config["faiss_M"], metric)
    index.hnsw.efConstruction = config.get("faiss_efC", 200)

    # 写入向量
    index.add(embeddings_matrix)

    logger.info(f"FAISS index built with {index.ntotal} vectors")
    return index, node_ids_list


def generate_candidate_pairs(
    nodes: List[Dict],
    embeddings_dict: Dict[str, np.ndarray],
    index: faiss.Index,
    node_ids_list: List[str],
    edges_index: Dict,
    config: Dict,
    logger: logging.Logger,
    pass_direction: str = "forward",  # 遍历方向参数
) -> List[Dict]:
    """
    生成待分析的候选节点对。

    参数：
        nodes: 全部节点列表
        embeddings_dict: 向量字典
        index: FAISS 索引
        node_ids_list: 索引内节点 ID 顺序表
        edges_index: 已有边索引
        config: 配置字典
        logger: 日志实例

    返回：
        供后续分析使用的候选对信息列表
    """
    # 建立按 ID 快速访问节点的索引
    nodes_by_id = {node["id"]: node for node in nodes}

    # 检索参数
    k_neighbors = min(
        config["max_pairs_per_node"] + 1, len(nodes)
    )  # 需要额外 +1，因为检索结果里会包含节点自身
    sim_threshold = config["sim_threshold"]

    # 反向遍历时允许使用单独阈值
    if pass_direction == "backward":
        sim_threshold = config.get("backward_sim_threshold", sim_threshold)

    candidate_pairs = []
    processed_pairs = set()  # 避免重复处理 `(A, B)` 与 `(B, A)`

    logger.info(f"Searching for candidates: k={k_neighbors - 1}, threshold={sim_threshold}")

    # 逐个节点检索候选邻居
    for i, node_id_a in enumerate(node_ids_list):
        node_a = nodes_by_id[node_id_a]
        embedding_a = embeddings_dict[node_id_a]

        # 检索最近邻
        query = np.array([embedding_a], dtype=np.float32)
        similarities, indices = index.search(query, k_neighbors)

        candidates_for_a = []

        for _j, (sim, idx) in enumerate(zip(similarities[0], indices[0])):
            if idx == i:  # 跳过节点自身
                continue

            if sim < sim_threshold:  # 按阈值过滤
                continue

            node_id_b = node_ids_list[idx]
            node_b = nodes_by_id[node_id_b]

            # 检查两个节点是否来自同一来源文档
            slug_a = extract_source_slug(node_id_a)
            slug_b = extract_source_slug(node_id_b)
            same_source = slug_a == slug_b

            # 根据遍历方向检查全局位置顺序
            # 跨文档节点对不做位置顺序限制
            if same_source:
                position_a = extract_global_position(node_id_a)
                position_b = extract_global_position(node_id_b)

                if pass_direction == "forward":
                    if position_a >= position_b:
                        continue  # 同一文档中，若 A 不在 B 之前则跳过
                elif pass_direction == "backward":
                    if position_a <= position_b:
                        continue  # 同一文档中，若 A 不在 B 之后则跳过
                else:
                    raise ValueError(f"Invalid pass_direction: {pass_direction}")
            # 跨文档节点对允许任意顺序

            # 确保同一节点对只处理一次
            pair_key = (node_id_a, node_id_b)
            if pair_key in processed_pairs:
                continue
            processed_pairs.add(pair_key)

            # 收集两个节点之间已有的边
            existing_edges = []

            # A -> B
            if node_id_a in edges_index and node_id_b in edges_index[node_id_a]:
                for edge in edges_index[node_id_a][node_id_b]:
                    existing_edges.append(edge)

            # B -> A
            if node_id_b in edges_index and node_id_a in edges_index[node_id_b]:
                for edge in edges_index[node_id_b][node_id_a]:
                    existing_edges.append(edge)

            candidates_for_a.append(
                {
                    "node_id": node_id_b,
                    "text": node_b["text"],
                    "similarity": float(sim),
                    "existing_edges": existing_edges,
                }
            )

        # 按相似度降序排序，并截取前 K 个候选
        candidates_for_a.sort(key=lambda x: x["similarity"], reverse=True)
        candidates_for_a = candidates_for_a[: config["max_pairs_per_node"]]

        if candidates_for_a:
            candidate_pairs.append(
                {
                    "source_node": {"id": node_id_a, "text": node_a["text"]},
                    "candidates": candidates_for_a,
                }
            )

        # 进度日志
        if (i + 1) % 10 == 0:
            logger.debug(f"Processed {i + 1}/{len(node_ids_list)} nodes")

    logger.info(
        f"Generated {len(candidate_pairs)} nodes with candidates, "
        f"total {sum(len(p['candidates']) for p in candidate_pairs)} pairs"
    )

    return candidate_pairs


def load_refiner_longrange_prompt(config: Dict, pass_direction: str = "forward") -> str:
    """
    根据遍历方向加载对应的提示词模板。

    参数：
        config: 长距离连接补充模块配置，当前仅为兼容保留
        pass_direction: 遍历方向，可选 `forward` 或 `backward`

    返回：
        未做变量替换的原始提示词文本

    异常：
        FileNotFoundError: 提示词文件不存在时抛出
    """
    # 按方向选择提示词文件
    if pass_direction == "forward":
        prompt_file = "refiner_longrange_fw_general.md"
    elif pass_direction == "backward":
        prompt_file = "refiner_longrange_bw_general.md"
    else:
        raise ValueError(f"Invalid pass_direction: {pass_direction}")

    prompt_path = Path(__file__).parent / "prompts" / prompt_file

    if not prompt_path.exists():
        raise FileNotFoundError(f"Prompt file not found: {prompt_path}")

    # 直接加载提示词，不做额外替换
    with open(prompt_path, encoding="utf-8") as f:
        prompt = f.read()

    return prompt


def analyze_candidate_pairs(
    candidate_pairs: List[Dict],
    graph: Dict,
    config: Dict,
    logger: logging.Logger,
    pass_direction: str = "forward",  # 遍历方向参数
) -> Tuple[List[Dict], Dict]:  # 同时返回 API 使用情况
    """
    通过 LLM 分析候选节点对，判断应补充的连接类型。

    参数：
        candidate_pairs: 待分析的候选节点对列表
        graph: 原始图数据，用于补充上下文
        config: 长距离连接补充模块配置
        logger: 日志实例
        pass_direction: 遍历方向，可选 `forward` 或 `backward`

    返回：
        `(新边或更新边列表, api_usage 字典)` 元组
    """
    # 按遍历方向加载提示词
    try:
        prompt = load_refiner_longrange_prompt(config, pass_direction)
        logger.info(f"Loaded refiner prompt for {pass_direction} pass")
    except FileNotFoundError as e:
        logger.error(f"Failed to load prompt: {e}")
        raise

    # 初始化 LLM 客户端，直接传入完整配置即可
    # `OpenAIClient` 会依据 `is_reasoning` 自行选择需要的参数
    llm_client = OpenAIClient(config)

    all_new_edges = []
    previous_response_id = None

    # 初始化 API 用量统计
    api_usage = {"requests": 0, "input_tokens": 0, "output_tokens": 0, "total_tokens": 0}

    # 终端输出：启动信息
    from datetime import datetime, timedelta, timezone

    start_time = time.time()
    utc3_tz = timezone(timedelta(hours=3))
    start_timestamp = datetime.now(utc3_tz).strftime("%H:%M:%S")

    print(
        f"[{start_timestamp}] START    | {len(candidate_pairs)} nodes | "
        f"model={config['model']} | tpm={config['tpm_limit'] // 1000}k"
    )

    logger.info(f"Starting LLM analysis of {len(candidate_pairs)} nodes")

    # 逐个节点顺序处理
    for i, pair_data in enumerate(candidate_pairs):
        source_node = pair_data["source_node"]
        candidates = pair_data["candidates"]

        # 组织发送给 LLM 的输入
        input_data = {"source_node": source_node, "candidates": candidates}

        logger.debug(
            f"Processing node {i + 1}/{len(candidate_pairs)}: {source_node['id']} "
            f"with {len(candidates)} candidates"
        )

        request_start = time.time()

        # 从配置读取最大重试次数
        max_retries = config.get("max_retries", 3)
        last_error_type = None
        edges_response = None

        # 对可恢复错误执行重试
        for attempt in range(max_retries + 1):  # 0, 1, 2, 3 = 首次请求 + 3 次重试
            try:
                if attempt == 0:
                    # 首次尝试：正常请求
                    # 仅在 DEBUG 模式下记录提示词
                    if logger.isEnabledFor(logging.DEBUG):
                        logger.debug(
                            "LLM request",
                            extra={
                                "event": "llm_request",
                                "node_id": source_node["id"],
                                "prompt": prompt[:1000] + "..." if len(prompt) > 1000 else prompt,
                                "input_data": json.dumps(input_data, ensure_ascii=False)[:1000]
                                + "...",
                            },
                        )

                    response_text, response_id, usage = llm_client.create_response(
                        instructions=prompt,
                        input_data=json.dumps(input_data, ensure_ascii=False, indent=2),
                        previous_response_id=previous_response_id,
                    )
                else:
                    # 重试阶段走修复请求
                    node_timestamp = datetime.now(utc3_tz).strftime("%H:%M:%S")
                    pass_prefix = "F" if pass_direction == "forward" else "B"
                    print(
                        f"[{node_timestamp}] REPAIR   | 🔧 {pass_prefix}{i + 1:03d} Attempt {attempt}/{max_retries} "
                        f"after {last_error_type}..."
                    )

                    # 根据错误类型补充提示
                    repair_hint = ""
                    if last_error_type == "json":
                        repair_hint = "\n\nPLEASE RETURN ONLY VALID JSON ARRAY, NO OTHER TEXT."
                    elif last_error_type == "timeout":
                        repair_hint = "\n\nBE CONCISE. Focus on important edges."

                    response_text, response_id, usage = llm_client.repair_response(
                        instructions=prompt + repair_hint,
                        input_data=json.dumps(input_data, ensure_ascii=False, indent=2),
                        # `repair` 会自动使用 `last_confirmed_response_id`
                    )

                # 更新 API 用量统计
                api_usage["requests"] += 1
                api_usage["input_tokens"] += usage.input_tokens
                api_usage["output_tokens"] += usage.output_tokens

                # 在 DEBUG 模式下记录响应内容
                if logger.isEnabledFor(logging.DEBUG):
                    logger.debug(
                        "LLM response",
                        extra={
                            "event": "llm_response",
                            "node_id": source_node["id"],
                            "response": (
                                response_text[:1000] + "..."
                                if len(response_text) > 1000
                                else response_text
                            ),
                            "usage": usage,
                        },
                    )

                # 解析响应
                try:
                    edges_response = json.loads(response_text)
                    # 确认本次响应有效
                    llm_client.confirm_response()
                    # 更新 `previous_response_id`，保持响应链连续
                    previous_response_id = response_id
                    break  # 成功，退出重试循环
                except json.JSONDecodeError as e:
                    last_error_type = "json"
                    if attempt == max_retries:
                        logger.error(
                            f"Failed to parse JSON for node {source_node['id']} "
                            f"after {max_retries} retries: {e}"
                        )
                        # 保存异常响应内容，便于排查
                        bad_response_path = Path(f"logs/{source_node['id']}_bad.json")
                        bad_response_path.parent.mkdir(exist_ok=True)

                        with open(bad_response_path, "w", encoding="utf-8") as f:
                            json.dump(
                                {
                                    "node_id": source_node["id"],
                                    "response": response_text,
                                    "error": str(e),
                                    "attempts": max_retries + 1,
                                },
                                f,
                                ensure_ascii=False,
                                indent=2,
                            )

                        logger.error(f"CRITICAL: Saved bad response to {bad_response_path}")
                        node_timestamp = datetime.now(utc3_tz).strftime("%H:%M:%S")
                        pass_prefix = "F" if pass_direction == "forward" else "B"
                        print(
                            f"[{node_timestamp}] ERROR    | ❌ {pass_prefix}{i + 1:03d} | "
                            f"JSON parsing failed after {max_retries} retries"
                        )
                        print(
                            f"[{node_timestamp}] FAILED   | ❌ Cannot continue refiner processing - "
                            f"incomplete analysis would miss critical relationships"
                        )
                        # 返回当前已得到的结果并终止处理
                        return all_new_edges, api_usage
                    # 否则继续下一次重试

            except TimeoutError as e:
                last_error_type = "timeout"
                if attempt == max_retries:
                    logger.error(
                        f"CRITICAL: Timeout for node {source_node['id']} after {max_retries} retries: {e}"
                    )
                    node_timestamp = datetime.now(utc3_tz).strftime("%H:%M:%S")
                    pass_prefix = "F" if pass_direction == "forward" else "B"
                    print(
                        f"[{node_timestamp}] ERROR    | ❌ {pass_prefix}{i + 1:03d} | "
                        f"Timeout after {max_retries} retries - cannot continue"
                    )
                    print(
                        f"[{node_timestamp}] FAILED   | ❌ Cannot continue refiner processing - "
                        f"incomplete analysis would miss critical relationships"
                    )
                    # 返回当前已得到的结果并终止处理
                    return all_new_edges, api_usage
                # 重试前等待，按 30s、60s、90s 递增
                wait_time = 30 * (attempt + 1)
                node_timestamp = datetime.now(utc3_tz).strftime("%H:%M:%S")
                print(
                    f"[{node_timestamp}] REPAIR   | ⏳ Timeout occurred, waiting {wait_time}s "
                    f"before retry..."
                )
                time.sleep(wait_time)

            except (openai.RateLimitError, openai.APIError) as e:
                # 这类错误由 `llm_client` 内部自行控制重试节奏
                logger.error(f"API error processing node {source_node['id']}: {e}")
                node_timestamp = datetime.now(utc3_tz).strftime("%H:%M:%S")
                print(f"[{node_timestamp}] ERROR    | ⚠️ {type(e).__name__} | will retry...")
                raise  # 继续向上抛，由 `llm_client` 处理

            except Exception as e:
                # 非预期错误视为严重问题，直接终止
                logger.error(f"CRITICAL: Unexpected error processing node {source_node['id']}: {e}")
                node_timestamp = datetime.now(utc3_tz).strftime("%H:%M:%S")
                pass_prefix = "F" if pass_direction == "forward" else "B"
                print(
                    f"[{node_timestamp}] ERROR    | ❌ {pass_prefix}{i + 1:03d} | "
                    f"Unexpected error: {type(e).__name__}"
                )
                print(
                    f"[{node_timestamp}] FAILED   | ❌ Cannot continue refiner processing - "
                    f"unexpected error indicates critical problem"
                )
                # 返回当前已得到的结果并终止处理
                return all_new_edges, api_usage

        # 若成功拿到有效响应，则继续处理
        if edges_response is not None:
            # 校验并处理响应中的边
            valid_edges = validate_llm_edges(
                edges_response, source_node["id"], candidates, graph, logger
            )

            all_new_edges.extend(valid_edges)

            # 记录进度信息
            added_count = len([e for e in valid_edges if e.get("type")])
            request_time_ms = int((time.time() - request_start) * 1000)

            # 终端输出：节点级进度
            node_timestamp = datetime.now(utc3_tz).strftime("%H:%M:%S")
            tokens_used = usage.total_tokens if usage else 0
            pass_prefix = "F" if pass_direction == "forward" else "B"

            print(
                f"[{node_timestamp}] NODE     | ✅ "
                f"{pass_prefix}{i + 1:03d}/{len(candidate_pairs):03d} | "
                f"pairs={len(candidates)} | tokens={tokens_used} | {request_time_ms}ms | "
                f"edges_added={added_count}"
            )

            logger.info(
                f"[{i + 1}/{len(candidate_pairs)}] Node {source_node['id']}: "
                f"{added_count} new edges from {len(candidates)} candidates"
            )

    # 终端输出：结束信息
    end_time = time.time()
    elapsed = int(end_time - start_time)
    minutes = elapsed // 60
    seconds = elapsed % 60

    end_timestamp = datetime.now(utc3_tz).strftime("%H:%M:%S")
    total_added = len([e for e in all_new_edges if e.get("type")])

    print(
        f"[{end_timestamp}] END      | Done | nodes={len(candidate_pairs)} | "
        f"edges_added={total_added} | time={minutes}m {seconds}s"
    )

    # 计算总 token 数
    api_usage["total_tokens"] = api_usage["input_tokens"] + api_usage["output_tokens"]

    logger.info(f"LLM analysis complete: {len(all_new_edges)} total edges to process")
    return all_new_edges, api_usage


def validate_llm_edges(
    edges_response: List[Dict],
    source_id: str,
    candidates: List[Dict],
    graph: Dict,
    logger: logging.Logger,
) -> List[Dict]:
    """
    校验 LLM 返回的边数据。

    参数：
        edges_response: LLM 返回的边列表
        source_id: 当前源节点 ID
        candidates: 候选节点列表
        graph: 用于校验节点存在性的图数据
        logger: 日志实例

    返回：
        校验通过的边列表
    """
    # 收集候选节点 ID，便于校验目标是否合法
    candidate_ids = {c["node_id"] for c in candidates}

    # 合法的边类型集合
    valid_edge_types = {
        "PREREQUISITE",
        "ELABORATES",
        "EXAMPLE_OF",
        "HINT_FORWARD",
        "REFER_BACK",
        "PARALLEL",
        "TESTS",
        "REVISION_OF",
        "MENTIONS",
    }

    valid_edges = []

    for edge_data in edges_response:
        # 跳过 `type: null` 的记录
        if edge_data.get("type") is None:
            continue

        source = edge_data.get("source")
        target = edge_data.get("target")
        edge_type = edge_data.get("type")
        weight = edge_data.get("weight", 0.5)
        conditions = edge_data.get("conditions", "")

        # 基础字段校验
        if not all([source, target, edge_type]):
            logger.warning(f"Incomplete edge data: {edge_data}")
            continue

        # 检查源节点是否与当前节点一致
        if source != source_id:
            logger.warning(f"Invalid source: expected {source_id}, got {source}")
            continue

        # 检查目标节点是否在候选集合中
        if target not in candidate_ids:
            logger.warning(f"Target {target} not in candidates")
            continue

        # 检查边类型是否合法
        if edge_type not in valid_edge_types:
            logger.warning(f"Invalid edge type: {edge_type}")
            continue

        # 检查权重是否合法
        try:
            weight = float(weight)
            if not 0 <= weight <= 1:
                logger.warning(f"Weight out of range: {weight}")
                weight = 0.5
        except (ValueError, TypeError):
            logger.warning(f"Invalid weight: {weight}, using 0.5")
            weight = 0.5

        # 检查 `PREREQUISITE` 自环
        if edge_type == "PREREQUISITE" and source == target:
            logger.warning(f"PREREQUISITE self-loop detected: {source}")
            continue

        # 写入校验通过的边
        valid_edges.append(
            {
                "source": source,
                "target": target,
                "type": edge_type,
                "weight": weight,
                "conditions": conditions,
            }
        )

    return valid_edges


def update_graph_with_new_edges(graph: Dict, new_edges: List[Dict], logger: logging.Logger) -> Dict:
    """
    按既定规则把新边合并回图结构。

    参数：
        graph: 原始图数据
        new_edges: LLM 生成的新边列表
        logger: 用于记录变更的日志实例

    返回：
        包含 `types_added`、`types_updated`、`types_replaced` 的统计结果
    """
    stats = {
        "added": 0,
        "updated": 0,
        "replaced": 0,
        "self_loops_removed": 0,
        "total_processed": 0,
        "types_added": {},  # 按边类型统计新增数量
        "types_updated": {},  # 按边类型统计更新数量
        "types_replaced": {},  # 按边类型统计替换数量
    }

    # 为已有边建立快速索引
    # 键格式：`(source, target) -> [edge_index, ...]`
    edge_index = {}
    for i, edge in enumerate(graph["edges"]):
        key = (edge["source"], edge["target"])
        if key not in edge_index:
            edge_index[key] = []
        edge_index[key].append(i)

    # 逐条处理新边
    for new_edge in new_edges:
        stats["total_processed"] += 1

        source = new_edge["source"]
        target = new_edge["target"]
        edge_type = new_edge["type"]
        weight = new_edge["weight"]

        key = (source, target)

        # 场景 1：全新边，不存在相同 `(source, target)` 组合
        if key not in edge_index:
            # 直接追加，并写入来源标记
            new_edge["conditions"] = "added_by=refiner_longrange_v1"
            graph["edges"].append(new_edge)
            stats["added"] += 1
            stats["types_added"][edge_type] = stats["types_added"].get(edge_type, 0) + 1

            logger.debug(f"Added new edge: {source} -> {target} ({edge_type}, w={weight:.2f})")
            log_edge_operation(logger, "added", new_edge)
            # 更新索引
            if key not in edge_index:
                edge_index[key] = []
            edge_index[key].append(len(graph["edges"]) - 1)

        else:
            # 已存在相同 `(source, target)` 的边
            existing_indices = edge_index[key]

            # 先查找是否存在相同类型的边
            same_type_idx = None
            for idx in existing_indices:
                if graph["edges"][idx]["type"] == edge_type:
                    same_type_idx = idx
                    break

            if same_type_idx is not None:
                # 场景 2：重复边，即 `(source, target, type)` 全相同
                existing_edge = graph["edges"][same_type_idx]
                old_weight = existing_edge.get("weight", 0.5)

                if weight > old_weight:
                    # 若新边权重大于旧边，则更新权重
                    existing_edge["weight"] = weight
                    stats["updated"] += 1
                    stats["types_updated"][edge_type] = stats["types_updated"].get(edge_type, 0) + 1

                    logger.debug(
                        f"Updated weight: {source} -> {target} ({edge_type}), "
                        f"old={old_weight:.2f}, new={weight:.2f}"
                    )
                    log_edge_operation(logger, "updated", existing_edge, old_weight=old_weight)
                else:
                    logger.debug(
                        f"Kept existing weight: {source} -> {target} ({edge_type}), "
                        f"existing={old_weight:.2f} >= new={weight:.2f}"
                    )

            else:
                # 场景 3：同一 `(source, target)`，但边类型不同，需要考虑替换
                # 先找出已有边中的最大权重
                max_weight = -1

                for idx in existing_indices:
                    edge_weight = graph["edges"][idx].get("weight", 0.5)
                    if edge_weight > max_weight:
                        max_weight = edge_weight

                # 仅当新边权重大于等于旧边最大权重时才替换
                if weight >= max_weight:
                    # 先缓存旧边，便于记录日志
                    removed_edges = []

                    # 删除这两个节点之间的所有旧边
                    # 这里按倒序删除，避免索引错位
                    for idx in sorted(existing_indices, reverse=True):
                        old_edge = graph["edges"].pop(idx)
                        removed_edges.append(old_edge)
                        logger.debug(
                            f"Removed old edge: {source} -> {target} "
                            f"({old_edge['type']}, w={old_edge.get('weight', 0.5):.2f})"
                        )
                    # 加入新边，并写入修复标记
                    new_edge["conditions"] = "fixed_by=refiner_longrange_v1"
                    graph["edges"].append(new_edge)
                    stats["replaced"] += 1

                    # 记录边类型替换情况
                    for old_edge in removed_edges:
                        old_type = old_edge.get("type", "UNKNOWN")
                        replacement_key = f"{old_type}->{edge_type}"
                        stats["types_replaced"][replacement_key] = (
                            stats["types_replaced"].get(replacement_key, 0) + 1
                        )

                    logger.debug(
                        f"Replaced edge type: {source} -> {target}, "
                        f"new type={edge_type}, w={weight:.2f}"
                    )
                    log_edge_operation(
                        logger,
                        "replaced",
                        new_edge,
                        old_types=[e["type"] for e in removed_edges],
                    )

                    # 删除并重建后，需要重新生成索引
                    edge_index = {}
                    for i, edge in enumerate(graph["edges"]):
                        key = (edge["source"], edge["target"])
                        if key not in edge_index:
                            edge_index[key] = []
                        edge_index[key].append(i)
                else:
                    logger.debug(
                        f"Kept existing edge: {source} -> {target}, "
                        f"max existing weight={max_weight:.2f} > new={weight:.2f}"
                    )

    # 最终清理：移除 `PREREQUISITE` 自环
    edges_before = len(graph["edges"])
    graph["edges"] = [
        edge
        for edge in graph["edges"]
        if not (edge["type"] == "PREREQUISITE" and edge["source"] == edge["target"])
    ]

    self_loops_removed = edges_before - len(graph["edges"])
    if self_loops_removed > 0:
        stats["self_loops_removed"] = self_loops_removed
        logger.info(f"Removed {self_loops_removed} PREREQUISITE self-loops")

    # 记录最终统计
    logger.info(
        f"Graph update complete: added={stats['added']}, "
        f"updated={stats['updated']}, replaced={stats['replaced']}, "
        f"self-loops removed={stats['self_loops_removed']}"
    )

    return stats


def add_refiner_meta(
    graph: Dict,
    config: Dict,
    stats_forward: Dict,
    stats_backward: Optional[Dict],
    api_usage_forward: Dict,
    api_usage_backward: Optional[Dict],
    timing_forward: float,
    timing_backward: Optional[float],
) -> None:
    """
    为图结构补充完整的长距离连接统计元数据。

    参数：
        graph: 待更新的图数据
        config: 长距离连接补充模块配置
        stats_forward: 前向遍历统计
        stats_backward: 反向遍历统计；若未启用则为 `None`
        api_usage_forward: 前向遍历 API 用量
        api_usage_backward: 反向遍历 API 用量；若未启用则为 `None`
        timing_forward: 前向遍历耗时，单位为分钟
        timing_backward: 反向遍历耗时，单位为分钟；若未启用则为 `None`
    """
    from datetime import datetime

    # 若不存在 `_meta` 字段，则先初始化
    if "_meta" not in graph:
        graph["_meta"] = {}

    # 汇总总统计信息
    total_stats = {
        "added": stats_forward["added"] + (stats_backward["added"] if stats_backward else 0),
        "updated": stats_forward["updated"] + (stats_backward["updated"] if stats_backward else 0),
        "replaced": stats_forward["replaced"]
        + (stats_backward["replaced"] if stats_backward else 0),
        "self_loops_removed": (
            stats_forward.get("self_loops_removed", 0)
            + (stats_backward.get("self_loops_removed", 0) if stats_backward else 0)
        ),
        "types_added": {},
        "types_updated": {},
        "types_replaced": {},
    }

    # 合并按类型统计的数据
    for type_name, count in stats_forward.get("types_added", {}).items():
        total_stats["types_added"][type_name] = count
    if stats_backward:
        for type_name, count in stats_backward.get("types_added", {}).items():
            total_stats["types_added"][type_name] = (
                total_stats["types_added"].get(type_name, 0) + count
            )

    # 同样合并 `types_updated`
    for type_name, count in stats_forward.get("types_updated", {}).items():
        total_stats["types_updated"][type_name] = count
    if stats_backward:
        for type_name, count in stats_backward.get("types_updated", {}).items():
            total_stats["types_updated"][type_name] = (
                total_stats["types_updated"].get(type_name, 0) + count
            )

    # 同样合并 `types_replaced`
    for replacement, count in stats_forward.get("types_replaced", {}).items():
        total_stats["types_replaced"][replacement] = count
    if stats_backward:
        for replacement, count in stats_backward.get("types_replaced", {}).items():
            total_stats["types_replaced"][replacement] = (
                total_stats["types_replaced"].get(replacement, 0) + count
            )

    # 汇总 API 用量
    api_usage_total = {
        "forward_pass": api_usage_forward,
        "backward_pass": api_usage_backward if api_usage_backward else None,
        "total": {
            "requests": (
                api_usage_forward["requests"]
                + (api_usage_backward["requests"] if api_usage_backward else 0)
            ),
            "input_tokens": (
                api_usage_forward["input_tokens"]
                + (api_usage_backward["input_tokens"] if api_usage_backward else 0)
            ),
            "output_tokens": (
                api_usage_forward["output_tokens"]
                + (api_usage_backward["output_tokens"] if api_usage_backward else 0)
            ),
            "total_tokens": 0,  # 稍后统一计算
        },
    }
    api_usage_total["total"]["total_tokens"] = (
        api_usage_total["total"]["input_tokens"] + api_usage_total["total"]["output_tokens"]
    )

    # 构建最终元数据结构
    graph["_meta"]["refiner_longrange"] = {
        "processed_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "config": {
            "model": config["model"],
            "sim_threshold": config["sim_threshold"],
            "max_pairs_per_node": config["max_pairs_per_node"],
            "enable_backward_pass": config.get("enable_backward_pass", True),
            "backward_sim_threshold": config.get("backward_sim_threshold", 0.85),
        },
        "api_usage": api_usage_total,
        "stats": {
            "forward_pass": {
                "added": stats_forward["added"],
                "updated": stats_forward["updated"],
                "replaced": stats_forward["replaced"],
                "self_loops_removed": stats_forward.get("self_loops_removed", 0),
                "types_added": stats_forward.get("types_added", {}),
                "types_updated": stats_forward.get("types_updated", {}),
                "types_replaced": stats_forward.get("types_replaced", {}),
            },
            "backward_pass": (
                {
                    "added": stats_backward["added"] if stats_backward else 0,
                    "updated": stats_backward["updated"] if stats_backward else 0,
                    "replaced": stats_backward["replaced"] if stats_backward else 0,
                    "self_loops_removed": (
                        stats_backward.get("self_loops_removed", 0) if stats_backward else 0
                    ),
                    "types_added": stats_backward.get("types_added", {}) if stats_backward else {},
                    "types_updated": (
                        stats_backward.get("types_updated", {}) if stats_backward else {}
                    ),
                    "types_replaced": (
                        stats_backward.get("types_replaced", {}) if stats_backward else {}
                    ),
                }
                if stats_backward
                else None
            ),
            "total": total_stats,
        },
        "processing_time": {
            "forward_pass_minutes": timing_forward,
            "backward_pass_minutes": timing_backward if timing_backward else None,
            "total_minutes": timing_forward + (timing_backward if timing_backward else 0),
        },
    }


def save_partial_results(edges_forward=None, edges_backward=None):
    """Save partial results when interrupted."""
    from datetime import datetime
    from pathlib import Path

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    partial_file = Path(f"logs/refiner_partial_{timestamp}.json")

    # 保存当前已获得的边结果，便于中断后排查
    partial_data = {
        "partial": True,
        "timestamp": datetime.now().isoformat(),
        "edges_forward": edges_forward or [],
        "edges_backward": edges_backward or [],
        "total_edges": len(edges_forward or []) + len(edges_backward or []),
    }

    try:
        with open(partial_file, "w", encoding="utf-8") as f:
            json.dump(partial_data, f, ensure_ascii=False, indent=2)
        print(f"[INFO] 已保存部分结果到 {partial_file}")
    except Exception as e:
        print(f"[ERROR] 保存部分结果失败: {e}")


def main():
    """主入口函数。"""
    logger = None  # 先定义变量，便于异常分支复用

    try:
        # 读取配置
        config = load_config()
        refiner_config = config["refiner"]

        # 若启用当前模块，则额外校验 `max_context_tokens` 相关参数
        if refiner_config.get("run", True):
            max_context = refiner_config.get("max_context_tokens", 128000)
            if not isinstance(max_context, int) or max_context < 1000:
                raise ValueError(
                    f"Invalid max_context_tokens: {max_context}. Must be integer >= 1000"
                )

            max_context_test = refiner_config.get("max_context_tokens_test", 128000)
            if not isinstance(max_context_test, int) or max_context_test < 1000:
                raise ValueError(
                    f"Invalid max_context_tokens_test: {max_context_test}. Must be integer >= 1000"
                )

        # 在初始化日志前，先检查 `run` 开关
        if not refiner_config.get("run", True):
            # `run=false` 时仅做简单输出
            print("Refiner longrange is disabled (run=false), copying file without changes")

            input_path = Path("data/out/LearningChunkGraph_dedup.json")
            output_path = Path("data/out/LearningChunkGraph_longrange.json")

            if not input_path.exists():
                print(f"ERROR: Input file not found: {input_path}")
                return EXIT_INPUT_ERROR

            shutil.copy2(input_path, output_path)
            print(f"Copied {input_path} to {output_path}")
            return EXIT_SUCCESS

        # 仅在 `run=true` 时启用 JSON 日志
        logger = setup_json_logging(refiner_config)

        # 校验配置
        try:
            validate_refiner_longrange_config(refiner_config)
        except ValueError as e:
            logger.error(f"Configuration error: {e}")
            return EXIT_CONFIG_ERROR

        # 定义文件路径
        input_path = Path("data/out/LearningChunkGraph_dedup.json")
        output_path = Path("data/out/LearningChunkGraph_longrange.json")

        # 读取并校验图数据
        try:
            graph = load_and_validate_graph(input_path)
            logger.info(
                f"Loaded graph with {len(graph.get('nodes', []))} nodes "
                f"and {len(graph.get('edges', []))} edges",
                extra={
                    "event": "graph_loaded",
                    "nodes_count": len(graph.get("nodes", [])),
                    "edges_count": len(graph.get("edges", [])),
                },
            )
        except FileNotFoundError:
            logger.error(f"Input file not found: {input_path}")
            return EXIT_INPUT_ERROR
        except Exception as e:
            logger.error(f"Failed to load/validate graph: {e}")
            return EXIT_INPUT_ERROR

        # 提取目标节点
        target_nodes = extract_target_nodes(graph)
        logger.info(
            f"Found {len(target_nodes)} Chunk/Assessment nodes",
            extra={"event": "nodes_extracted", "target_nodes_count": len(target_nodes)},
        )

        if not target_nodes:
            logger.warning("No Chunk/Assessment nodes found, saving graph without changes")
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(graph, f, ensure_ascii=False, indent=2)
            return EXIT_SUCCESS

        # 构建边索引
        edges_index = build_edges_index(graph)

        # 生成待分析的候选节点对
        try:
            # 为全部节点获取向量
            embeddings_dict = get_node_embeddings(target_nodes, refiner_config, logger)

            if not embeddings_dict:
                logger.warning("No embeddings obtained, saving graph without changes")
                validate_json(graph, "LearningChunkGraph")

                with open(output_path, "w", encoding="utf-8") as f:
                    json.dump(graph, f, ensure_ascii=False, indent=2)

                logger.info(f"Saved graph to {output_path} (no changes)")
                return EXIT_SUCCESS

            # 构建 FAISS 索引
            faiss_index, node_ids_list = build_similarity_index(
                embeddings_dict, target_nodes, refiner_config, logger
            )

            # ========== 第 1 轮：前向关系 ==========
            import time
            from datetime import datetime, timedelta, timezone

            utc3_tz = timezone(timedelta(hours=3))
            forward_start = time.time()

            timestamp = datetime.now(utc3_tz).strftime("%H:%M:%S")
            print(f"[{timestamp}] FORWARD  | Starting forward pass (early→late relationships)...")
            logger.info("Starting forward pass", extra={"event": "forward_pass_start"})

            # 生成前向遍历候选
            candidate_pairs_forward = generate_candidate_pairs(
                target_nodes,
                embeddings_dict,
                faiss_index,
                node_ids_list,
                edges_index,
                refiner_config,
                logger,
                pass_direction="forward",
            )

            print(f"[{timestamp}] FORWARD  | Found {len(candidate_pairs_forward)} candidate pairs")

            # 分析前向候选
            if candidate_pairs_forward:
                try:
                    new_edges_forward, api_usage_forward = analyze_candidate_pairs(
                        candidate_pairs_forward,
                        graph,
                        refiner_config,
                        logger,
                        pass_direction="forward",
                    )

                    # 应用前向分析结果
                    stats_forward = update_graph_with_new_edges(graph, new_edges_forward, logger)
                except Exception as e:
                    logger.error(f"Forward pass failed: {e}")
                    if "RateLimitError" in str(e):
                        return EXIT_API_LIMIT_ERROR
                    return EXIT_RUNTIME_ERROR
            else:
                new_edges_forward = []
                api_usage_forward = {
                    "requests": 0,
                    "input_tokens": 0,
                    "output_tokens": 0,
                    "total_tokens": 0,
                }
                stats_forward = {
                    "added": 0,
                    "updated": 0,
                    "replaced": 0,
                    "self_loops_removed": 0,
                    "types_added": {},
                    "types_updated": {},
                    "types_replaced": {},
                }

            forward_time = (time.time() - forward_start) / 60  # in minutes

            timestamp = datetime.now(utc3_tz).strftime("%H:%M:%S")
            print(
                f"[{timestamp}] FORWARD  | Complete | added={stats_forward['added']} | "
                f"updated={stats_forward['updated']} | time={forward_time:.1f}m"
            )

            # ========== 第 2 轮：反向关系 ==========
            stats_backward = None
            api_usage_backward = None
            backward_time = None

            if refiner_config.get("enable_backward_pass", True):
                backward_start = time.time()

                timestamp = datetime.now(utc3_tz).strftime("%H:%M:%S")
                print(
                    f"[{timestamp}] BACKWARD | Starting backward pass (late→early relationships)..."
                )
                logger.info("Starting backward pass", extra={"event": "backward_pass_start"})

                # 前向遍历修改后，需要重新构建边索引
                edges_index = build_edges_index(graph)

                # 生成反向遍历候选
                candidate_pairs_backward = generate_candidate_pairs(
                    target_nodes,
                    embeddings_dict,
                    faiss_index,
                    node_ids_list,
                    edges_index,
                    refiner_config,
                    logger,
                    pass_direction="backward",
                )

                print(
                    f"[{timestamp}] BACKWARD | "
                    f"Found {len(candidate_pairs_backward)} candidate pairs"
                )

                # 分析反向候选
                if candidate_pairs_backward:
                    try:
                        new_edges_backward, api_usage_backward = analyze_candidate_pairs(
                            candidate_pairs_backward,
                            graph,
                            refiner_config,
                            logger,
                            pass_direction="backward",
                        )

                        # 应用反向分析结果
                        stats_backward = update_graph_with_new_edges(
                            graph, new_edges_backward, logger
                        )
                    except Exception as e:
                        logger.error(f"Backward pass failed: {e}")
                        if "RateLimitError" in str(e):
                            return EXIT_API_LIMIT_ERROR
                        return EXIT_RUNTIME_ERROR
                else:
                    new_edges_backward = []
                    api_usage_backward = {
                        "requests": 0,
                        "input_tokens": 0,
                        "output_tokens": 0,
                        "total_tokens": 0,
                    }
                    stats_backward = {
                        "added": 0,
                        "updated": 0,
                        "replaced": 0,
                        "self_loops_removed": 0,
                        "types_added": {},
                        "types_updated": {},
                        "types_replaced": {},
                    }

                backward_time = (time.time() - backward_start) / 60

                timestamp = datetime.now(utc3_tz).strftime("%H:%M:%S")
                print(
                    f"[{timestamp}] BACKWARD | Complete | added={stats_backward['added']} | "
                    f"updated={stats_backward['updated']} | time={backward_time:.1f}m"
                )
            else:
                print(f"[{timestamp}] INFO     | Backward pass disabled in config")
                logger.info("Backward pass disabled", extra={"event": "backward_pass_skipped"})

            # ========== 写入元数据 ==========
            add_refiner_meta(
                graph,
                refiner_config,
                stats_forward,
                stats_backward,
                api_usage_forward,
                api_usage_backward,
                forward_time,
                backward_time,
            )

        except Exception as e:
            logger.error(f"Error during candidate generation: {e}")
            return EXIT_RUNTIME_ERROR

        # 最终校验
        try:
            validate_json(graph, "LearningChunkGraph")
            validate_graph_invariants(graph)
        except Exception as e:
            logger.error(f"Graph validation failed: {e}")
            # 保存异常图数据，便于后续分析
            failed_path = Path("data/out/LearningChunkGraph_refiner_failed.json")
            with open(failed_path, "w", encoding="utf-8") as f:
                json.dump(graph, f, ensure_ascii=False, indent=2)
            logger.error(f"Saved failed graph to {failed_path}")
            return EXIT_RUNTIME_ERROR

        # 保存结果
        try:
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(graph, f, ensure_ascii=False, indent=2)
            logger.info(f"Successfully saved refined graph to {output_path}")
        except Exception as e:
            logger.error(f"Failed to save output: {e}")
            return EXIT_IO_ERROR

        # 记录完成信息
        logger.info(
            "Refiner completed successfully",
            extra={
                "event": "refiner_longrange_complete",
                "edges_added": (
                    stats_forward.get("added", 0)
                    + (stats_backward.get("added", 0) if stats_backward else 0)
                ),
                "edges_updated": (
                    stats_forward.get("updated", 0)
                    + (stats_backward.get("updated", 0) if stats_backward else 0)
                ),
                "edges_replaced": (
                    stats_forward.get("replaced", 0)
                    + (stats_backward.get("replaced", 0) if stats_backward else 0)
                ),
            },
        )

        return EXIT_SUCCESS

    except ValueError as e:
        # 配置校验错误
        print(f"Configuration error: {e}")
        return EXIT_CONFIG_ERROR
    except KeyboardInterrupt:
        print("\n[INTERRUPT] Processing stopped by user")
        # 如果已经产生部分结果，则先保存当前进度
        if "new_edges_forward" in locals():
            save_partial_results(
                edges_forward=locals().get("new_edges_forward"),
                edges_backward=locals().get("new_edges_backward"),
            )
        return EXIT_RUNTIME_ERROR
    except Exception as e:
        if logger:
            logger.error(
                f"Unexpected error: {e}",
                exc_info=True,
                extra={"event": "refiner_longrange_error", "error": str(e)},
            )
        else:
            # 如果日志尚未初始化，则直接输出到控制台
            print(f"ERROR: Unexpected error: {e}")
        return EXIT_RUNTIME_ERROR


if __name__ == "__main__":
    sys.exit(main())
