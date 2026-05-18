#!/usr/bin/env python3
"""
用于移除知识图谱中的重复节点。

该工具会清理因切片重叠、切分不准或 `Chunk` 边界不同而产生的
`Chunk` 与 `Assessment` 重复节点，并借助向量与 FAISS 检索相似节点。

用法：
    python -m src.dedup
"""

from dotenv import load_dotenv

# 从 `.env` 文件加载环境变量
load_dotenv()

import csv
import json
import logging
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# 将项目根目录加入 `PYTHONPATH`，保证导入路径正确
sys.path.insert(0, str(Path(__file__).parent.parent))

import faiss
import numpy as np

# 导入项目工具模块
from src.utils.config import load_config

# 为 Windows 控制台设置 UTF-8 编码
from src.utils.console_encoding import setup_console_encoding
from src.utils.exit_codes import (
    EXIT_API_LIMIT_ERROR,
    EXIT_CONFIG_ERROR,
    EXIT_INPUT_ERROR,
    EXIT_RUNTIME_ERROR,
    EXIT_SUCCESS,
)
from src.utils.llm_embeddings import get_embeddings
from src.utils.validation import validate_json

setup_console_encoding()

# 初始化日志配置
logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(levelname)-8s | %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)


class UnionFind:
    """用于聚类重复节点的并查集结构。"""

    def __init__(self):
        self.parent = {}
        self.rank = {}

    def find(self, x: str) -> str:
        """使用路径压缩查找元素的根节点。"""
        if x not in self.parent:
            self.parent[x] = x
            self.rank[x] = 0

        if self.parent[x] != x:
            self.parent[x] = self.find(self.parent[x])
        return self.parent[x]

    def union(self, x: str, y: str):
        """合并两个元素所在的集合。"""
        px, py = self.find(x), self.find(y)
        if px == py:
            return

        # 按秩合并
        if self.rank[px] < self.rank[py]:
            self.parent[px] = py
        elif self.rank[px] > self.rank[py]:
            self.parent[py] = px
        else:
            self.parent[py] = px
            self.rank[px] += 1

    def get_clusters(self) -> Dict[str, List[str]]:
        """获取当前所有聚类结果。"""
        clusters = {}
        for x in self.parent:
            root = self.find(x)
            if root not in clusters:
                clusters[root] = []
            clusters[root].append(x)
        return clusters


def extract_global_position(node_id: str) -> int:
    """
    从 `Chunk` 或 `Assessment` 节点 ID 中提取全局位置。

    说明：
        该函数只会处理通过 `filter_nodes_for_dedup` 过滤后的节点，
        因此输入只应包含 `Chunk` 与 `Assessment` 两类节点。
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

    # 对已过滤节点而言，这里理论上不应发生，说明程序存在缺陷
    raise ValueError(f"Unexpected node ID format in dedup: {node_id}")


def filter_nodes_for_dedup(nodes: List[Dict]) -> List[Dict]:
    """
    为去重流程筛选目标节点。

    只处理类型为 `Chunk` 与 `Assessment`，且文本非空的节点。
    """
    filtered = []
    for node in nodes:
        if node.get("type") in ["Chunk", "Assessment"]:
            text = node.get("text")
            if text is not None and text.strip():
                filtered.append(node)

    logger.info(f"Filtered {len(filtered)} nodes out of {len(nodes)} for deduplication")
    return filtered


def build_faiss_index(embeddings: np.ndarray, config: Dict) -> faiss.IndexHNSWFlat:
    """
    构建用于相似向量快速检索的 FAISS 索引。
    """
    dim = embeddings.shape[1]
    index = faiss.IndexHNSWFlat(
        dim,
        config["faiss_M"],
        faiss.METRIC_INNER_PRODUCT,  # 对归一化向量使用内积度量
    )
    index.hnsw.efConstruction = config["faiss_efC"]
    index.add(embeddings)

    logger.debug(f"Created FAISS index with {embeddings.shape[0]} vectors")
    return index


def find_duplicates(
    nodes: List[Dict], embeddings: np.ndarray, index: faiss.IndexHNSWFlat, config: Dict
) -> List[Tuple[str, str, float]]:
    """
    通过 FAISS 检索重复候选节点。

    返回：
        `(master_id, duplicate_id, similarity)` 元组列表
    """
    duplicates = []
    k_neighbors = min(
        config["k_neighbors"] + 1, len(nodes)
    )  # 额外 +1，因为检索结果里会包含节点自身

    # 一次性为所有节点检索最近邻
    similarities, indices = index.search(embeddings, k_neighbors)

    for i, node in enumerate(nodes):
        node_text_len = len(node["text"])

        for j in range(1, k_neighbors):  # Skip j=0 (the node itself)
            neighbor_idx = indices[i, j]
            if neighbor_idx == -1:  # 没有更多邻居
                break

            similarity = similarities[i, j]
            if similarity < config["sim_threshold"]:
                continue

            neighbor = nodes[neighbor_idx]
            neighbor_text_len = len(neighbor["text"])

            # 检查文本长度比例
            len_ratio = min(node_text_len, neighbor_text_len) / max(
                node_text_len, neighbor_text_len
            )
            if len_ratio < config["len_ratio_min"]:
                continue

            # 从 ID 中提取全局位置
            node_pos = extract_global_position(node["id"])
            neighbor_pos = extract_global_position(neighbor["id"])

            # 按全局位置确定主节点
            if node_pos < neighbor_pos:
                master, duplicate = node, neighbor
            elif node_pos > neighbor_pos:
                master, duplicate = neighbor, node
            else:  # 位置完全相同
                if node["id"] < neighbor["id"]:
                    master, duplicate = node, neighbor
                else:
                    master, duplicate = neighbor, node

            # 避免重复记录节点对
            if i < neighbor_idx:
                duplicates.append((master["id"], duplicate["id"], similarity))

    logger.info(f"Found {len(duplicates)} potential duplicates")
    return duplicates


def cluster_duplicates(duplicates: List[Tuple[str, str, float]]) -> Tuple[Dict[str, str], int]:
    """
    使用并查集对重复节点进行聚类。

    返回：
        `(dedup_map, num_clusters)` 元组，其中：
        - `dedup_map`：`{duplicate_id: master_id}` 映射
        - `num_clusters`：最终形成的聚类数量
    """
    if not duplicates:
        return {}, 0

    uf = UnionFind()

    # 记录初始候选对里谁被选为主节点
    # 在 `duplicates` 中，第一个元素始终是主节点
    initial_masters = {}
    for master_id, duplicate_id, _ in duplicates:
        uf.union(master_id, duplicate_id)
        # 记录当前重复节点应映射到哪个主节点
        initial_masters[duplicate_id] = master_id

    # 获取聚类结果
    clusters = uf.get_clusters()
    dedup_map = {}

    # 为每个聚类确定最终主节点
    for cluster_nodes in clusters.values():
        if len(cluster_nodes) > 1:
            # 找出在原始候选对中曾被选为主节点的节点
            # 如果有多个，则取最小值
            masters_in_cluster = set()
            for node in cluster_nodes:
                if node not in initial_masters:
                    # 该节点曾在某个重复对里担任主节点
                    masters_in_cluster.add(node)

            # 确定最终主节点
            if masters_in_cluster:
                master_id = min(masters_in_cluster)
            else:
                # 如果所有节点都只被当作重复项出现，则取最小值
                master_id = min(cluster_nodes)

            # 为除主节点外的其他节点建立映射
            for node_id in cluster_nodes:
                if node_id != master_id:
                    dedup_map[node_id] = master_id

    logger.info(f"Formed {len(clusters)} clusters, {len(dedup_map)} nodes marked as duplicates")
    return dedup_map, len(clusters)


def rewrite_graph(graph: Dict, dedup_map: Dict[str, str]) -> Tuple[Dict, Dict]:
    """
    重写图结构，把重复节点 ID 替换为主节点 ID，并移除空文本节点。

    返回：
        `(new_graph, statistics)` 元组
    """
    # 创建新的图结构
    new_graph = {"nodes": [], "edges": []}

    # 过滤节点
    removed_duplicates = 0
    removed_empty = 0
    for node in graph["nodes"]:
        # 跳过重复节点
        if node["id"] in dedup_map:
            removed_duplicates += 1
            continue

        # 移除空文本节点，仅针对 `Chunk` 与 `Assessment`
        if node.get("type") in ["Chunk", "Assessment"]:
            text = node.get("text", "")
            if not text.strip():
                removed_empty += 1
                continue

        # 将节点写入新图
        new_graph["nodes"].append(node)

    logger.info(f"Removed {removed_duplicates} duplicate nodes, {removed_empty} empty nodes")

    # 更新边
    seen_edges = set()  # 用于去除重复边
    updated_edges_count = 0

    for edge in graph["edges"]:
        # 若端点是重复节点，则替换为对应主节点
        source = dedup_map.get(edge["source"], edge["source"])
        target = dedup_map.get(edge["target"], edge["target"])

        # 检查端点节点是否仍存在，避免悬挂边
        node_ids = {n["id"] for n in new_graph["nodes"]}
        if source not in node_ids or target not in node_ids:
            logger.debug(f"Dropped dangling edge: {source} -> {target}")
            continue

        # 构造去重键
        edge_key = (source, target, edge["type"])
        if edge_key in seen_edges:
            continue
        seen_edges.add(edge_key)

        # 若端点发生变化，则视为边已更新
        if source != edge["source"] or target != edge["target"]:
            updated_edges_count += 1

        new_edge = edge.copy()
        new_edge["source"] = source
        new_edge["target"] = target
        new_graph["edges"].append(new_edge)

    logger.info(f"Updated {updated_edges_count} edges, final count: {len(new_graph['edges'])}")

    # 汇总统计信息
    stats = {
        "nodes_removed_duplicates": removed_duplicates,
        "nodes_removed_empty": removed_empty,
        "nodes_removed_total": removed_duplicates + removed_empty,
        "edges_updated": updated_edges_count,
    }

    return new_graph, stats


def save_dedup_map(dedup_map: Dict[str, str], duplicates: List[Tuple[str, str, float]]):
    """
    将重复节点映射关系保存为 CSV 文件。
    """
    logs_dir = Path("logs")
    logs_dir.mkdir(exist_ok=True)

    csv_path = logs_dir / "dedup_map.csv"

    # 建立相似度字典，便于快速查询
    similarity_map = {(master, dup): sim for master, dup, sim in duplicates}

    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["duplicate_id", "master_id", "similarity"])

        for duplicate_id, master_id in sorted(dedup_map.items()):
            # 查找对应的相似度
            sim = similarity_map.get(
                (master_id, duplicate_id),
                similarity_map.get((duplicate_id, master_id), 0.0),
            )
            writer.writerow([duplicate_id, master_id, f"{sim:.4f}"])

    logger.info(f"Saved duplicate mapping to {csv_path}")


def update_metadata(
    existing_meta: Optional[Dict],
    config: Dict,
    statistics: Dict,
    processing_time: float,
) -> Dict:
    """
    更新或创建去重元数据。

    参数：
        existing_meta: 输入图中已有的元数据，如存在
        config: 去重配置
        statistics: 去重统计信息
        processing_time: 去重耗时

    返回：
        更新后的元数据字典
    """
    # 基于已有元数据继续补充；如果不存在则新建
    metadata = existing_meta.copy() if existing_meta else {}

    # 写入去重相关元数据
    metadata["deduplication"] = {
        "performed_at": datetime.now().isoformat(),
        "config": {
            "similarity_threshold": config.get("sim_threshold", 0.97),
            "length_ratio_threshold": config.get("len_ratio_min", 0.8),
            "top_k": config.get("k_neighbors", 5),
            "min_similarity": config.get("sim_threshold", 0.97),
            "model": config.get("embedding_model", "text-embedding-3-small"),
        },
        "statistics": {
            "nodes_analyzed": statistics.get("nodes_analyzed", 0),
            "embeddings_created": statistics.get("embeddings_created", 0),
            "potential_duplicates": statistics.get("potential_duplicates", 0),
            "clusters_formed": statistics.get("clusters_formed", 0),
            "nodes_removed": {
                "duplicates": statistics.get("nodes_removed_duplicates", 0),
                "empty": statistics.get("nodes_removed_empty", 0),
                "total": statistics.get("nodes_removed_total", 0),
            },
            "edges_updated": statistics.get("edges_updated", 0),
            "processing_time_seconds": processing_time,
        },
        "before_after": {
            "nodes_before": statistics.get("nodes_before", 0),
            "nodes_after": statistics.get("nodes_after", 0),
            "edges_before": statistics.get("edges_before", 0),
            "edges_after": statistics.get("edges_after", 0),
        },
        "quality_issues": {
            "duplicate_nodes_removed": statistics.get("nodes_removed_duplicates", 0),
            "empty_nodes_removed": statistics.get("nodes_removed_empty", 0),
            "total_nodes_removed": statistics.get("nodes_removed_total", 0),
        },
    }

    return metadata


def main():
    """程序主入口。"""
    start_time = time.time()

    try:
        # 读取配置
        config = load_config()
        dedup_config = config["dedup"]

    except Exception as e:
        logger.error(f"Configuration loading error: {e}")
        return EXIT_CONFIG_ERROR

    # 定义文件路径
    input_path = Path("data/out/LearningChunkGraph_raw.json")
    output_path = Path("data/out/LearningChunkGraph_dedup.json")

    # 检查输入文件是否存在
    if not input_path.exists():
        logger.error(f"Input file not found: {input_path}")
        return EXIT_INPUT_ERROR

    try:
        # 读取图数据
        logger.info("Loading knowledge graph...")
        with open(input_path, encoding="utf-8") as f:
            graph_data = json.load(f)

        # 提取图结构，同时兼容带 `_meta` 和不带 `_meta` 的两种格式
        if "nodes" in graph_data and "edges" in graph_data:
            graph = {"nodes": graph_data["nodes"], "edges": graph_data["edges"]}
            # 如存在元数据则一并保留
            metadata = graph_data.get("_meta")
        else:
            logger.error("Invalid graph structure: missing nodes or edges")
            return EXIT_INPUT_ERROR

        # 初始化统计信息
        statistics = {
            "nodes_before": len(graph["nodes"]),
            "edges_before": len(graph["edges"]),
        }

        # 校验输入图结构
        try:
            validate_json(graph, "LearningChunkGraph")
        except Exception as e:
            logger.error(f"Input graph does not match schema: {e}")
            return EXIT_INPUT_ERROR

        # 筛选需要参与去重的节点
        nodes_to_dedup = filter_nodes_for_dedup(graph["nodes"])
        statistics["nodes_analyzed"] = len(nodes_to_dedup)

        if len(nodes_to_dedup) < 2:
            logger.info("Not enough nodes for deduplication, copying graph without changes")

            # 无需去重时也补齐统计信息
            statistics.update(
                {
                    "nodes_after": len(graph["nodes"]),
                    "edges_after": len(graph["edges"]),
                    "embeddings_created": 0,
                    "potential_duplicates": 0,
                    "clusters_formed": 0,
                    "nodes_removed_duplicates": 0,
                    "nodes_removed_empty": 0,
                    "nodes_removed_total": 0,
                    "edges_updated": 0,
                }
            )

            # 更新元数据
            elapsed_time = time.time() - start_time
            metadata = update_metadata(metadata, dedup_config, statistics, elapsed_time)

            # 组装带元数据的输出
            output_data = {"_meta": metadata, **graph}

            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(output_data, f, ensure_ascii=False, indent=2)
            # 即使没有重复项，也输出空的映射文件
            save_dedup_map({}, [])
            return EXIT_SUCCESS

        # 按全局位置排序，保证结果可复现
        nodes_to_dedup.sort(key=lambda n: (extract_global_position(n["id"]), n["id"]))

        # 获取向量
        logger.info(f"Getting embeddings for {len(nodes_to_dedup)} nodes...")
        texts = [node["text"] for node in nodes_to_dedup]
        statistics["embeddings_created"] = len(texts)

        try:
            embeddings = get_embeddings(texts, dedup_config)
        except Exception as e:
            if "rate" in str(e).lower() or "limit" in str(e).lower():
                logger.error(f"API limit exceeded: {e}")
                return EXIT_API_LIMIT_ERROR
            else:
                logger.error(f"Error getting embeddings: {e}")
                return EXIT_RUNTIME_ERROR

        # 构建 FAISS 索引
        logger.info("Building FAISS index...")
        index = build_faiss_index(embeddings, dedup_config)

        # 搜索重复候选
        logger.info("Searching for duplicates...")
        duplicates = find_duplicates(nodes_to_dedup, embeddings, index, dedup_config)
        statistics["potential_duplicates"] = len(duplicates)

        if not duplicates:
            logger.info("No duplicates found, removing only empty nodes")

            # 即使没有重复节点，也仍需清理空文本节点
            dedup_map = {}
            new_graph, rewrite_stats = rewrite_graph(graph, dedup_map)

            # 更新统计信息
            statistics.update(
                {
                    "nodes_after": len(new_graph["nodes"]),
                    "edges_after": len(new_graph["edges"]),
                    "clusters_formed": 0,
                    **rewrite_stats,
                }
            )

            # 更新元数据
            elapsed_time = time.time() - start_time
            metadata = update_metadata(metadata, dedup_config, statistics, elapsed_time)

            # 组装带元数据的输出
            output_data = {"_meta": metadata, **new_graph}

            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(output_data, f, ensure_ascii=False, indent=2)
            # 输出空的重复映射文件
            save_dedup_map({}, [])

            logger.info(f"Nodes were: {len(graph['nodes'])}, became: {len(new_graph['nodes'])}")
            logger.info(f"Edges were: {len(graph['edges'])}, became: {len(new_graph['edges'])}")

            return EXIT_SUCCESS

        # 对重复候选做聚类
        logger.info("Clustering duplicates...")
        dedup_map, num_clusters = cluster_duplicates(duplicates)
        statistics["clusters_formed"] = num_clusters

        # 重写图结构
        logger.info("Rewriting graph...")
        new_graph, rewrite_stats = rewrite_graph(graph, dedup_map)

        # 更新统计信息
        statistics.update(
            {
                "nodes_after": len(new_graph["nodes"]),
                "edges_after": len(new_graph["edges"]),
                **rewrite_stats,
            }
        )

        # 校验输出图结构
        try:
            validate_json(new_graph, "LearningChunkGraph")
        except Exception as e:
            logger.error(f"Output graph does not match schema: {e}")
            return EXIT_RUNTIME_ERROR

        # 保存结果
        logger.info("Saving results...")

        # 把去重信息写入元数据
        elapsed_time = time.time() - start_time
        metadata = update_metadata(metadata, dedup_config, statistics, elapsed_time)

        # 组装带元数据的输出
        output_data = {"_meta": metadata, **new_graph}

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(output_data, f, ensure_ascii=False, indent=2)

        # 保存重复映射关系
        save_dedup_map(dedup_map, duplicates)

        logger.info(f"Deduplication completed in {elapsed_time:.2f} seconds")
        logger.info(f"Nodes were: {len(graph['nodes'])}, became: {len(new_graph['nodes'])}")
        logger.info(f"Edges were: {len(graph['edges'])}, became: {len(new_graph['edges'])}")

        return EXIT_SUCCESS

    except Exception as e:
        logger.error(f"Unexpected error: {e}", exc_info=True)
        return EXIT_RUNTIME_ERROR


if __name__ == "__main__":
    sys.exit(main())
