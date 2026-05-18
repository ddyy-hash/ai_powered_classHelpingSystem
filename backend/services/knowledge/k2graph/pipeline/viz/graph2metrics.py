#!/usr/bin/env python3
"""
为 K2-18 知识图谱可视化计算图指标。

该模块会基于 NetworkX 为 `LearningChunkGraph` 补充可视化所需指标。
输入文件：`LearningChunkGraph.json` 与 `ConceptDictionary.json`
输出文件：带指标的 `LearningChunkGraph_wow.json` 与 `ConceptDictionary_wow.json`
"""

import argparse
import json
import logging
import math
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import networkx as nx

# 尝试导入 `python-louvain`，用于社区发现
try:
    import community as community_louvain

    LOUVAIN_AVAILABLE = True
except ImportError:
    LOUVAIN_AVAILABLE = False
    # 真正使用到 Louvain 聚类时再输出警告
# 将 `src` 加入导入路径
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.utils.config import ConfigValidationError, load_config  # noqa: E402
from src.utils.console_encoding import setup_console_encoding  # noqa: E402
from src.utils.exit_codes import (  # noqa: E402
    EXIT_CONFIG_ERROR,
    EXIT_INPUT_ERROR,
    EXIT_IO_ERROR,
    EXIT_RUNTIME_ERROR,
    EXIT_SUCCESS,
    log_exit,
)
from src.utils.validation import (  # noqa: E402
    GraphInvariantError,
    ValidationError,
    validate_graph_invariants,
    validate_json,
)


def setup_logging(log_file: Path, test_mode: bool = False) -> logging.Logger:
    """初始化日志配置。

    参数：
        log_file: 日志文件路径
        test_mode: 是否以测试模式运行

    返回：
        已配置完成的日志实例
    """
    # 确保日志目录存在
    log_file.parent.mkdir(parents=True, exist_ok=True)

    # 配置日志输出
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
        handlers=[logging.FileHandler(log_file, encoding="utf-8"), logging.StreamHandler()],
    )

    logger = logging.getLogger(__name__)
    if test_mode:
        logger.info("[TEST MODE] Logging initialized")
    else:
        logger.info("Logging initialized")

    return logger


def load_input_data(
    input_dir: Path, logger: logging.Logger, test_mode: bool = False
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """加载并校验输入 JSON 文件。

    参数：
        input_dir: 输入文件所在目录
        logger: 日志实例
        test_mode: 是否以测试模式运行

    返回：
        `(graph_data, concepts_data)` 元组

    异常：
        FileNotFoundError: 输入文件不存在时抛出
        ValidationError: 输入数据校验失败时抛出
    """
    mode_prefix = "[TEST MODE] " if test_mode else ""

    # 按运行模式确定输入文件路径
    if test_mode:
        # 测试模式使用 `tiny_*` 文件
        graph_file = input_dir / "tiny_graph.json"
        concepts_file = input_dir / "tiny_concepts.json"
    else:
        # 正常模式使用标准文件名
        graph_file = input_dir / "LearningChunkGraph.json"
        concepts_file = input_dir / "ConceptDictionary.json"

    # 检查文件是否存在
    if not graph_file.exists():
        raise FileNotFoundError(f"Graph file not found: {graph_file}")
    if not concepts_file.exists():
        raise FileNotFoundError(f"Concepts file not found: {concepts_file}")

    logger.info(f"{mode_prefix}Loading input files from {input_dir}")

    # 加载图数据
    logger.info(f"{mode_prefix}Loading graph: {graph_file}")
    with open(graph_file, encoding="utf-8") as f:
        graph_data = json.load(f)

    # 加载概念数据
    logger.info(f"{mode_prefix}Loading concepts: {concepts_file}")
    with open(concepts_file, encoding="utf-8") as f:
        concepts_data = json.load(f)

    # 校验数据结构
    logger.info(f"{mode_prefix}Validating graph data")
    validate_json(graph_data, "LearningChunkGraph")
    validate_graph_invariants(graph_data)

    logger.info(f"{mode_prefix}Validating concepts data")
    validate_json(concepts_data, "ConceptDictionary")

    return graph_data, concepts_data


def convert_to_networkx(
    graph_data: Dict[str, Any], logger: logging.Logger, test_mode: bool = False
) -> nx.DiGraph:
    """将 JSON 图结构转换为 NetworkX `DiGraph`。

    参数：
        graph_data: 从 JSON 读取的图数据
        logger: 日志实例
        test_mode: 是否以测试模式运行

    返回：
        NetworkX 有向图
    """
    mode_prefix = "[TEST MODE] " if test_mode else ""

    logger.info(f"{mode_prefix}Converting to NetworkX DiGraph")

    # 创建有向图，必须使用 `DiGraph`，不能退化为无向图
    G = nx.DiGraph()  # noqa: N806

    # 写入节点及其属性
    for node in graph_data["nodes"]:
        G.add_node(node["id"], **node)

    # 写入边及其属性
    for edge in graph_data["edges"]:
        G.add_edge(
            edge["source"],
            edge["target"],
            type=edge.get("type"),
            weight=edge.get("weight", 1.0),
            conditions=edge.get("conditions"),
        )

    # 再次确认图对象确实为有向图
    if not G.is_directed():
        raise RuntimeError("Graph conversion failed: result is not directed")

    # 记录基础统计信息
    num_nodes = G.number_of_nodes()
    num_edges = G.number_of_edges()
    num_components = nx.number_weakly_connected_components(G)

    logger.info(f"{mode_prefix}Graph statistics:")
    logger.info(f"{mode_prefix}  - Nodes: {num_nodes}")
    logger.info(f"{mode_prefix}  - Edges: {num_edges}")
    logger.info(f"{mode_prefix}  - Weakly connected components: {num_components}")
    logger.info(f"{mode_prefix}  - Is directed: {G.is_directed()}")

    return G


def safe_metric_value(value: Any) -> float:
    """将 `NaN` 或 `inf` 安全转换为 `0.0`。

    参数：
        value: 可能为 `NaN` 或 `inf` 的指标值

    返回：
        安全浮点值；若为异常数值则返回 `0.0`
    """
    if value is None or math.isnan(value) or math.isinf(value):
        return 0.0
    return float(value)


def compute_edge_weights(G: nx.DiGraph, logger: Optional[logging.Logger]) -> nx.DiGraph:
    """为所有边补充 `inverse_weight`，供距离类算法使用。

    参数：
        G: NetworkX 有向图
        logger: 可选日志实例

    返回：
        已补充 `inverse_weight` 的图对象
    """
    if logger:
        logger.info("Computing inverse edge weights")

    for u, v, d in G.edges(data=True):
        weight = float(d.get("weight", 1.0))
        if weight > 0:
            G[u][v]["inverse_weight"] = 1.0 / weight
        else:
            G[u][v]["inverse_weight"] = float("inf")

    return G


def compute_distance_centrality(
    G: nx.DiGraph, logger: Optional[logging.Logger]
) -> Dict[str, Dict[str, float]]:
    """基于 `inverse_weight` 计算中介中心性与外向接近中心性。

    参数：
        G: 已包含 `inverse_weight` 的 NetworkX 有向图
        logger: 可选日志实例

    返回：
        包含 `betweenness` 与 `out_closeness` 的指标字典
    """
    if logger:
        logger.info("Computing distance-based centrality metrics")

    # 使用 `inverse_weight` 计算中介中心性
    if G.number_of_nodes() >= 3:
        betweenness = nx.betweenness_centrality(G, weight="inverse_weight", normalized=True)
    else:
        betweenness = {n: 0.0 for n in G.nodes()}

    # 通过反向图计算外向接近中心性
    if G.number_of_nodes() > 1:
        Gr = G.reverse(copy=True)
        out_closeness = nx.closeness_centrality(Gr, distance="inverse_weight", wf_improved=True)
    else:
        out_closeness = {n: 0.0 for n in G.nodes()}

    return {"betweenness": betweenness, "out_closeness": out_closeness}


def compute_component_ids(
    G: nx.DiGraph, node_order: List[str], logger: Optional[logging.Logger]
) -> Dict[str, int]:
    """计算弱连通分量，并生成稳定可复现的分量编号。

    参数：
        G: NetworkX 有向图
        node_order: JSON 中原始节点顺序
        logger: 可选日志实例

    返回：
        节点 ID 到分量 ID 的映射字典
    """
    if logger:
        logger.info("Computing component IDs")

    UG = G.to_undirected()
    components = list(nx.connected_components(UG))

    # 按原始节点顺序中最先出现的位置排序
    order_map = {n: i for i, n in enumerate(node_order)}
    sorted_comps = sorted(components, key=lambda c: min(order_map.get(n, 10**9) for n in c))

    # 依次分配连续编号
    component_map = {}
    for cid, comp in enumerate(sorted_comps):
        for node in comp:
            component_map[node] = cid

    return component_map


def compute_prerequisite_metrics(
    G: nx.DiGraph,
    graph_data: Dict[str, Any],
    config: Dict[str, Any],
    logger: Optional[logging.Logger],
) -> Tuple[Dict[str, int], Dict[str, float]]:
    """通过 SCC 与 DAG 计算 `prerequisite_depth` 与 `learning_effort`。

    参数：
        G: NetworkX 有向图
        graph_data: 原始图数据，包含节点难度等信息
        config: 配置字典
        logger: 可选日志实例

    返回：
        `(prerequisite_depth, learning_effort)` 两个字典
    """
    if logger:
        logger.info("Computing prerequisite metrics")

    # 从配置中读取默认难度
    default_diff = config.get("path_mode", {}).get("default_difficulty", 3)

    # 构建只包含 `PREREQUISITE` 边的子图
    prereq_edges = [
        (u, v) for u, v, d in G.edges(data=True) if str(d.get("type", "")).upper() == "PREREQUISITE"
    ]

    H = nx.DiGraph()
    H.add_nodes_from(G.nodes())

    # 复制节点属性，尤其是难度字段
    node_map = {node["id"]: node for node in graph_data["nodes"]}
    for node_id in H.nodes():
        if node_id in node_map:
            H.nodes[node_id]["difficulty"] = node_map[node_id].get("difficulty", default_diff)
        else:
            H.nodes[node_id]["difficulty"] = default_diff

    H.add_edges_from(prereq_edges)

    # 处理没有先修边的情况
    if H.number_of_edges() == 0:
        # 没有先修关系时，所有节点深度为 0，学习代价等于自身难度
        node_depth = {n: 0 for n in G.nodes()}
        node_effort = {n: float(H.nodes[n].get("difficulty", default_diff)) for n in G.nodes()}
        return node_depth, node_effort

    # 计算强连通分量
    scc_list = list(nx.strongly_connected_components(H))
    scc_index = {n: i for i, scc in enumerate(scc_list) for n in scc}

    # 构建压缩后的 DAG
    C = nx.DiGraph()
    C.add_nodes_from(range(len(scc_list)))

    for u, v in H.edges():
        cu, cv = scc_index[u], scc_index[v]
        if cu != cv and not C.has_edge(cu, cv):
            C.add_edge(cu, cv)

    # 计算每个 SCC 的难度总和
    scc_difficulty = {}
    for i, scc in enumerate(scc_list):
        total_diff = sum(H.nodes[n].get("difficulty", default_diff) for n in scc)
        scc_difficulty[i] = total_diff

    # 按拓扑顺序动态规划深度与学习代价
    if C.number_of_nodes() > 0 and C.number_of_edges() > 0:
        try:
            topo_order = list(nx.topological_sort(C))
        except nx.NetworkXError:
            # 理论上经过 SCC 压缩后不应再失败，但仍保留兜底处理
            topo_order = list(C.nodes())

        scc_depth = {i: 0 for i in C.nodes()}
        scc_effort = {i: 0.0 for i in C.nodes()}

        for c in topo_order:
            preds = list(C.predecessors(c))
            if preds:
                scc_depth[c] = max(scc_depth[p] for p in preds) + 1
                scc_effort[c] = max(scc_effort[p] for p in preds) + scc_difficulty[c]
            else:
                scc_effort[c] = scc_difficulty[c]
    else:
        # 若所有节点落在同一 SCC，或压缩图无边，则统一按基础值处理
        scc_depth = {i: 0 for i in range(len(scc_list))}
        scc_effort = {i: scc_difficulty[i] for i in range(len(scc_list))}

    # 将 SCC 级别指标映射回节点级别
    node_depth = {n: scc_depth.get(scc_index.get(n, 0), 0) for n in G.nodes()}
    node_effort = {n: float(scc_effort.get(scc_index.get(n, 0), 0.0)) for n in G.nodes()}

    return node_depth, node_effort


def sanitize_graph_weights(G: nx.DiGraph, eps: float = 1e-9) -> None:
    """清洗边权重，保证数值稳定性，原地修改图对象。

    处理规则：
    - 缺失权重补为 `1.0`
    - 非法权重（`<=0`）裁剪为 `eps`
    - 校验并补齐 `inverse_weight`
    - 删除自环边

    参数：
        G: NetworkX 有向图
        eps: 为保证稳定性而设置的最小权重值
    """
    # 删除自环边
    self_loops = list(nx.selfloop_edges(G))
    if self_loops:
        G.remove_edges_from(self_loops)

    # 清洗边权重
    for u, v, d in G.edges(data=True):
        # 确保 `weight` 字段存在且合法
        weight = d.get("weight", 1.0)
        if not isinstance(weight, (int, float)) or weight <= 0:
            weight = eps
        d["weight"] = float(weight)

        # 确保已经计算出 `inverse_weight`
        if "inverse_weight" not in d:
            d["inverse_weight"] = min(1.0 / max(weight, eps), 1e9)


def compute_louvain_clustering(
    G: nx.DiGraph, config: Dict[str, Any], logger: Optional[logging.Logger]
) -> Dict[str, int]:
    """执行 Louvain 聚类，并生成稳定可复现的簇编号。

    算法步骤：
    1. 构建无向投影图 `UG = G.to_undirected()`
    2. 对双向边聚合权重，采用求和方式
    3. 调用 `community_louvain.best_partition()`
    4. 按簇内最小节点 ID 做稳定重编号
    5. 返回 `{node_id: cluster_id}`，其中 `cluster_id` 从 0 开始连续编号

    边界情况：
    - 空图：返回空字典
    - 单节点图：唯一节点簇编号为 0
    - 非连通图：各连通区域会分别产生簇

    参数：
        G: NetworkX 有向图
        config: 配置字典
        logger: 可选日志实例

    返回：
        节点 ID 到簇 ID 的映射字典
    """
    # 检查是否可用 Louvain 聚类实现
    if not LOUVAIN_AVAILABLE:
        if logger:
            logger.warning("python-louvain not installed, skipping clustering")
        return {n: 0 for n in G.nodes()}  # All nodes in one cluster as fallback

    # 处理空图
    if G.number_of_nodes() == 0:
        return {}

    # 处理单节点图
    if G.number_of_nodes() == 1:
        return {list(G.nodes())[0]: 0}

    # 构建带聚合权重的无向投影图
    UG = nx.Graph()
    for u, v, d in G.edges(data=True):
        weight = float(d.get("weight", 1.0))
        if UG.has_edge(u, v):
            # 双向边权重累加
            UG[u][v]["weight"] += weight
        else:
            UG.add_edge(u, v, weight=weight)

    # 补入孤立节点
    for node in G.nodes():
        if node not in UG:
            UG.add_node(node)

    # 读取配置参数
    resolution = config.get("louvain_resolution", 1.0)
    random_state = config.get("louvain_random_state", 42)

    if logger:
        logger.info(f"Running Louvain with resolution={resolution}, random_state={random_state}")

    # 执行 Louvain 聚类
    try:
        partition = community_louvain.best_partition(
            UG, weight="weight", resolution=resolution, random_state=random_state
        )
    except Exception as e:
        if logger:
            logger.error(f"Louvain clustering failed: {e}")
        return {n: 0 for n in G.nodes()}

    # 为保证结果稳定，按簇内最小节点 ID 重排簇编号
    clusters = {}
    for node, cluster_id in partition.items():
        if cluster_id not in clusters:
            clusters[cluster_id] = []
        clusters[cluster_id].append(node)

    # 先按每个簇的最小节点 ID 排序
    sorted_clusters = sorted(clusters.items(), key=lambda x: min(x[1]))

    # 生成新的连续簇编号映射
    result = {}
    for new_id, (old_id, nodes) in enumerate(sorted_clusters):
        for node in nodes:
            result[node] = new_id

    if logger:
        num_clusters = len(sorted_clusters)
        logger.info(f"Louvain clustering found {num_clusters} clusters")

    return result


def compute_bridge_scores(
    G: nx.DiGraph,
    cluster_map: Dict[str, int],
    betweenness_centrality: Dict[str, float],
    config: Dict[str, Any],
) -> Dict[str, float]:
    """计算节点桥接分数。

    计算公式：
    `bridge_score = w_b * betweenness_norm + (1 - w_b) * inter_ratio`

    其中：
    - `w_b = config["bridge_weight_betweenness"]`，默认值为 `0.7`
    - `betweenness_norm` 为前面已计算好的中介中心性
    - `inter_ratio` 表示邻居中跨簇节点所占比例

    在有向图中：
    - `neighbors = predecessors ∪ successors`，取集合并集且不重复
    - `deg_total = in_degree + out_degree`

    边界情况：
    - `deg_total = 0` 时，`inter_ratio = 0`
    - 仅有单个簇时，所有节点的 `inter_ratio = 0`
    - 未执行聚类时，所有节点的 `inter_ratio = 0`

    参数：
        G: NetworkX 有向图
        cluster_map: `node_id -> cluster_id` 映射
        betweenness_centrality: 预先计算好的中介中心性
        config: 配置字典

    返回：
        `node_id -> bridge_score` 映射，取值范围约为 `[0, 1]`
    """
    # 读取桥接分数中中介中心性的权重
    w_b = config.get("bridge_weight_betweenness", 0.7)

    bridge_scores = {}

    for node in G.nodes():
        # 获取已归一化的中介中心性
        betweenness = betweenness_centrality.get(node, 0.0)

        # 计算跨簇邻居比例
        if G.is_directed():
            # 有向图场景下，邻居定义为前驱与后继的并集
            neighbors = set(G.predecessors(node)) | set(G.successors(node))
            deg_total = G.in_degree(node) + G.out_degree(node)
        else:
            neighbors = set(G.neighbors(node))
            deg_total = G.degree(node)

        # 统计不同簇中的邻居数量
        if deg_total > 0 and cluster_map:
            node_cluster = cluster_map.get(node)
            inter_count = sum(
                1 for neighbor in neighbors if cluster_map.get(neighbor) != node_cluster
            )
            inter_ratio = inter_count / len(neighbors)  # 使用去重后的邻居数量
        else:
            inter_ratio = 0.0

        # 计算桥接分数
        bridge_score = w_b * float(betweenness) + (1.0 - w_b) * float(inter_ratio)
        bridge_scores[node] = bridge_score

    return bridge_scores


def mark_inter_cluster_edges(G: nx.DiGraph, cluster_map: Dict[str, int]) -> None:
    """标记连接不同簇的边，原地修改图对象。

    对每条边 `(u, v)`：
    - `is_inter_cluster_edge = (cluster_map[u] != cluster_map[v])`
    - 若为跨簇边，还会额外补充：
      - `source_cluster_id = cluster_map[u]`
      - `target_cluster_id = cluster_map[v]`

    边界情况：
    - 未执行聚类时，所有边都视为非跨簇边
    - 节点不在 `cluster_map` 中时，也视为非跨簇边

    参数：
        G: NetworkX 有向图
        cluster_map: `node_id -> cluster_id` 映射
    """
    if not cluster_map:
        # 未执行聚类时，所有边统一标记为簇内边
        for u, v, d in G.edges(data=True):
            d["is_inter_cluster_edge"] = False
        return

    for u, v, d in G.edges(data=True):
        source_cluster = cluster_map.get(u)
        target_cluster = cluster_map.get(v)

        if source_cluster is not None and target_cluster is not None:
            is_inter = source_cluster != target_cluster
            d["is_inter_cluster_edge"] = bool(is_inter)

            if is_inter:
                d["source_cluster_id"] = source_cluster
                d["target_cluster_id"] = target_cluster
        else:
            # 缺少簇信息时，按簇内边处理
            d["is_inter_cluster_edge"] = False


def compute_educational_importance(
    G: nx.DiGraph, config: Dict[str, Any], logger: Optional[logging.Logger]
) -> Dict[str, float]:
    """在教育语义子图上计算教育重要性。

    实现方式是仅保留教育相关边，再在该子图上执行 PageRank。

    参数：
        G: NetworkX 有向图
        config: 配置字典
        logger: 可选日志实例

    返回：
        `node_id -> educational_importance` 映射
    """
    if logger:
        logger.info("Computing educational importance")

    edu_types = set(
        t.upper()
        for t in config.get("graph2metrics", {}).get(
            "educational_edge_types", ["PREREQUISITE", "ELABORATES", "TESTS", "EXAMPLE_OF"]
        )
    )

    # 构建教育语义子图
    edu_edges = [
        (u, v, d) for u, v, d in G.edges(data=True) if str(d.get("type", "")).upper() in edu_types
    ]

    E = nx.DiGraph()
    E.add_nodes_from(G.nodes())
    E.add_weighted_edges_from([(u, v, d.get("weight", 1.0)) for u, v, d in edu_edges])

    # 在子图上计算 PageRank
    if E.number_of_edges() > 0:
        damping = config.get("graph2metrics", {}).get("pagerank_damping", 0.85)
        try:
            edu_pr = nx.pagerank(E, alpha=damping, weight="weight")
        except nx.PowerIterationFailedConvergence:
            # 若首次迭代未收敛，则增加迭代次数后重试
            edu_pr = nx.pagerank(E, alpha=damping, weight="weight", max_iter=200, tol=1e-3)
    else:
        # 没有教育边时，退化为均匀分布
        n = E.number_of_nodes()
        edu_pr = {node: 1.0 / n for node in E.nodes()} if n > 0 else {}

    return edu_pr


def validate_metric_invariants(
    pagerank_vals: Dict[str, float],
    edu_importance_vals: Dict[str, float],
    logger: Optional[logging.Logger],
) -> None:
    """校验 PageRank 类指标是否满足基本不变量。

    这里主要检查普通 PageRank 与教育重要性分布之和是否接近 `1.0`。

    参数：
        pagerank_vals: PageRank 值
        edu_importance_vals: 教育重要性值
        logger: 可选日志实例
    """
    if not pagerank_vals or not edu_importance_vals:
        return

    pr_sum = sum(pagerank_vals.values())
    edu_sum = sum(edu_importance_vals.values())

    if logger:
        if abs(pr_sum - 1.0) > 0.01:
            logger.warning(f"PageRank sum = {pr_sum:.6f}, expected 1.0")

        if abs(edu_sum - 1.0) > 0.01:
            logger.warning(f"Educational importance sum = {edu_sum:.6f}, expected 1.0")


def compute_basic_centrality(
    G: nx.DiGraph, config: Dict[str, Any], logger: Optional[logging.Logger]  # noqa: N803
) -> Dict[str, Dict[str, Any]]:
    """计算基础中心性指标，例如度数与 PageRank。

    参数：
        G: NetworkX 有向图
        config: 配置字典
        logger: 可选日志实例

    返回：
        包含度数与 PageRank 的指标字典
    """
    if logger:
        logger.info("Computing basic centrality metrics")

    # 度数相关指标
    in_degrees = dict(G.in_degree())
    out_degrees = dict(G.out_degree())
    degree_centrality = nx.degree_centrality(G)

    # 带权重的 PageRank
    damping = config.get("graph2metrics", {}).get("pagerank_damping", 0.85)
    max_iter = config.get("graph2metrics", {}).get("pagerank_max_iter", 100)

    if G.number_of_edges() > 0:
        try:
            pagerank = nx.pagerank(G, alpha=damping, max_iter=max_iter, weight="weight")
        except nx.PowerIterationFailedConvergence:
            if logger:
                logger.warning("PageRank didn't converge, using partial results")
            pagerank = nx.pagerank(G, alpha=damping, max_iter=max_iter, weight="weight", tol=1e-3)
    else:
        # 空边图退化为均匀分布
        n = G.number_of_nodes()
        pagerank = {node: 1.0 / n for node in G.nodes()} if n > 0 else {}

    return {
        "degree_in": in_degrees,
        "degree_out": out_degrees,
        "degree_centrality": degree_centrality,
        "pagerank": pagerank,
    }


def compute_all_metrics(
    G: nx.DiGraph,  # noqa: N803
    graph_data: Dict[str, Any],
    config: Dict[str, Any],
    logger: Optional[logging.Logger],
) -> Dict[str, Any]:
    """按既定顺序计算全部 12 个图指标。

    参数：
        G: NetworkX 有向图
        graph_data: 原始图数据
        config: 配置字典
        logger: 可选日志实例

    返回：
        已补充全部指标的增强图数据
    """
    if logger:
        logger.info("Computing all graph metrics")

    # 1. 先计算边指标，后续距离类指标依赖这些结果
    compute_edge_weights(G, logger)

    # 同步把 `inverse_weight` 写回原始 `graph_data`
    for edge in graph_data.get("edges", []):
        source = edge["source"]
        target = edge["target"]
        if G.has_edge(source, target):
            edge["inverse_weight"] = G[source][target]["inverse_weight"]

    # 2. 基础中心性指标，例如度数与 PageRank
    basic_metrics = compute_basic_centrality(G, config, logger)

    # 3. 距离类指标，依赖 `inverse_weight`
    distance_metrics = compute_distance_centrality(G, logger)

    # 4. 连通分量编号，按原始节点顺序保证结果稳定
    node_order = [n["id"] for n in graph_data["nodes"]]
    component_ids = compute_component_ids(G, node_order, logger)

    # 5. 先修关系相关指标
    prereq_depth, learning_effort = compute_prerequisite_metrics(G, graph_data, config, logger)

    # 6. 教育重要性指标
    edu_importance = compute_educational_importance(G, config, logger)

    # 7. 校验指标不变量
    validate_metric_invariants(basic_metrics["pagerank"], edu_importance, logger)

    # 8. 高阶指标，例如聚类与桥接分数
    if logger:
        logger.info("Computing advanced metrics...")

    # 先清洗图权重，保证数值稳定
    sanitize_graph_weights(G)

    # 8.1 Louvain 聚类
    graph2metrics_config = config.get("graph2metrics", {})
    cluster_map = compute_louvain_clustering(G, graph2metrics_config, logger)

    # 8.2 桥接分数，依赖基础指标中的中介中心性
    betweenness_centrality = distance_metrics["betweenness"]
    bridge_scores = compute_bridge_scores(
        G, cluster_map, betweenness_centrality, graph2metrics_config
    )

    # 8.3 标记跨簇边
    mark_inter_cluster_edges(G, cluster_map)

    # 记录聚类统计信息
    if logger and cluster_map:
        num_clusters = len(set(cluster_map.values()))
        logger.info(f"Found {num_clusters} clusters")
        high_bridges = sum(1 for s in bridge_scores.values() if s > 0.1)
        logger.info(f"Found {high_bridges} nodes with bridge_score > 0.1")

    # 9. 将全部指标写回节点
    for node in graph_data["nodes"]:
        node_id = node["id"]

        if node_id in G.nodes():
            # 度数类指标，保持整数
            node["degree_in"] = basic_metrics["degree_in"].get(node_id, 0)
            node["degree_out"] = basic_metrics["degree_out"].get(node_id, 0)

            # 中心性指标，统一转为安全浮点值
            node["degree_centrality"] = safe_metric_value(
                basic_metrics["degree_centrality"].get(node_id, 0.0)
            )
            node["pagerank"] = safe_metric_value(basic_metrics["pagerank"].get(node_id, 0.0))
            node["betweenness_centrality"] = safe_metric_value(
                distance_metrics["betweenness"].get(node_id, 0.0)
            )
            node["out-closeness"] = safe_metric_value(
                distance_metrics["out_closeness"].get(node_id, 0.0)
            )

            # 结构类指标
            node["component_id"] = component_ids.get(node_id, 0)

            # 教育语义相关指标
            node["prerequisite_depth"] = prereq_depth.get(node_id, 0)
            node["learning_effort"] = safe_metric_value(learning_effort.get(node_id, 0.0))
            node["educational_importance"] = safe_metric_value(edu_importance.get(node_id, 0.0))

            # 高阶指标，例如聚类与桥接分数
            node["cluster_id"] = cluster_map.get(node_id, 0)
            node["bridge_score"] = safe_metric_value(bridge_scores.get(node_id, 0.0))

    # 10. 将跨簇边属性写回输出边数据
    for edge in graph_data.get("edges", []):
        u, v = edge["source"], edge["target"]
        if G.has_edge(u, v):
            edge_data = G[u][v]
            edge["is_inter_cluster_edge"] = edge_data.get("is_inter_cluster_edge", False)
            if edge["is_inter_cluster_edge"]:
                edge["source_cluster_id"] = edge_data.get("source_cluster_id")
                edge["target_cluster_id"] = edge_data.get("target_cluster_id")

    if logger:
        # 记录统计信息
        pr_values = [n.get("pagerank", 0) for n in graph_data["nodes"]]
        if pr_values:
            logger.info(f"PageRank range: [{min(pr_values):.6f}, {max(pr_values):.6f}]")
            logger.info(f"PageRank sum: {sum(pr_values):.6f}")

        edu_values = [n.get("educational_importance", 0) for n in graph_data["nodes"]]
        if edu_values:
            logger.info(f"Educational importance sum: {sum(edu_values):.6f}")

    # 11. 为可视化补充辅助数据
    if logger:
        logger.info("Adding visualization enrichments...")

    # 生成演示路径
    graph_data = generate_demo_path(G, graph_data, config, logger)

    # 生成课程顺序
    graph_data = generate_course_sequence(graph_data, logger)

    # 建立节点到概念的关联
    graph_data = link_nodes_to_concepts(graph_data)

    # 注意：`handle_large_graph()` 会在 `main()` 中稍后调用，
    # 因为它可能改变节点总数

    return graph_data


def compute_centrality_metrics(
    G: nx.DiGraph,  # noqa: N803
    graph_data: Dict[str, Any],
    config: Dict[str, Any],
    logger: logging.Logger,
    test_mode: bool = False,
) -> Dict[str, Any]:
    """为节点计算中心性指标，是 `compute_all_metrics()` 的包装函数。

    参数：
        G: NetworkX 有向图
        graph_data: 原始图数据
        config: 配置字典
        logger: 日志实例
        test_mode: 是否以测试模式运行

    返回：
        已补充指标的图数据
    """
    mode_prefix = "[TEST MODE] " if test_mode else ""

    # 在控制台输出进度
    num_nodes = G.number_of_nodes()
    if test_mode:
        print(f"[TEST MODE] Computing metrics for {num_nodes} nodes...")
    else:
        print(f"Computing metrics for {num_nodes} nodes...")

    # 记录当前运行模式
    if logger:
        logger.info(f"{mode_prefix}Computing all metrics using new implementation")

    # 调用统一的全量指标计算流程
    result = compute_all_metrics(G, graph_data, config, logger)

    print("  ✓ All metrics computed successfully")

    return result


def create_mention_index(
    graph_data: Dict[str, Any],
    concepts_data: Dict[str, Any],
) -> Dict[str, Any]:
    """创建概念在节点中的提及索引。

    参数：
        graph_data: 含节点与边的图数据
        concepts_data: 概念字典数据

    返回：
        在 `_meta` 中补入提及索引后的 `concepts_data`
    """
    # 建立节点类型映射，用于识别 `Concept` 节点
    node_types = {node["id"]: node.get("type") for node in graph_data.get("nodes", [])}

    # 使用集合自动去重
    mention_index_sets = {}

    # 遍历全部边，而不仅限于 `MENTIONS`
    for edge in graph_data.get("edges", []):
        source_id = edge["source"]
        target_id = edge["target"]

        # 如果源节点是 `Concept`，则记录其关联目标
        if node_types.get(source_id) == "Concept":
            if source_id not in mention_index_sets:
                mention_index_sets[source_id] = set()
            # 将目标节点加入该概念的索引
            mention_index_sets[source_id].add(target_id)

        # 如果目标节点是 `Concept`，则记录其关联来源
        if node_types.get(target_id) == "Concept":
            if target_id not in mention_index_sets:
                mention_index_sets[target_id] = set()
            # 将源节点加入该概念的索引
            mention_index_sets[target_id].add(source_id)

    # 将集合转为列表，便于 JSON 序列化
    mention_index = {}
    for concept_id, node_set in mention_index_sets.items():
        mention_index[concept_id] = {"nodes": list(node_set), "count": len(node_set)}

    # 写入 `concepts_data._meta`
    if "_meta" not in concepts_data:
        concepts_data["_meta"] = {}

    concepts_data["_meta"]["mention_index"] = mention_index

    return concepts_data


def link_nodes_to_concepts(graph_data: Dict[str, Any]) -> Dict[str, Any]:
    """根据与 `Concept` 节点的全部关联边，回填每个节点的 `concepts` 字段。

    参数：
        graph_data: 含节点与边的图数据

    返回：
        已补充 `concepts` 字段的图数据
    """
    # 建立节点类型映射，用于识别 `Concept` 节点
    node_types = {node["id"]: node.get("type") for node in graph_data.get("nodes", [])}

    # 使用集合自动去重
    node_concepts_sets = {}

    # 遍历全部边，而不仅限于 `MENTIONS`
    for edge in graph_data.get("edges", []):
        source_id = edge["source"]
        target_id = edge["target"]

        # 若目标节点是 `Concept`，则加入源节点的概念列表
        if node_types.get(target_id) == "Concept":
            if source_id not in node_concepts_sets:
                node_concepts_sets[source_id] = set()
            node_concepts_sets[source_id].add(target_id)

        # 若源节点是 `Concept`，则反向加入目标节点的概念列表
        if node_types.get(source_id) == "Concept":
            if target_id not in node_concepts_sets:
                node_concepts_sets[target_id] = set()
            node_concepts_sets[target_id].add(source_id)

    # 为每个节点补充 `concepts` 字段
    for node in graph_data.get("nodes", []):
        node_id = node["id"]
        # 将集合转成列表，便于 JSON 序列化
        node["concepts"] = list(node_concepts_sets.get(node_id, set()))

    return graph_data


def handle_large_graph(
    graph_data: Dict[str, Any],
    max_nodes: int = 1000,
    save_full_path: Optional[Path] = None,
    logger: Optional[logging.Logger] = None,
) -> Dict[str, Any]:
    """在节点数量超过阈值时，仅保留 PageRank 最高的前 N 个节点。

    参数：
        graph_data: 含节点与边的图数据
        max_nodes: 最多保留的节点数
        save_full_path: 裁剪前完整图的可选保存路径
        logger: 日志实例

    返回：
        若触发裁剪则返回裁剪后的图数据，否则返回原图数据
    """
    current_nodes = len(graph_data.get("nodes", []))

    if current_nodes <= max_nodes:
        return graph_data  # 无需裁剪

    if logger:
        logger.warning(f"Graph has {current_nodes} nodes, filtering to top-{max_nodes} by PageRank")

    # 如有需要，先保存完整图数据
    if save_full_path:
        save_full_path.parent.mkdir(parents=True, exist_ok=True)
        with open(save_full_path, "w", encoding="utf-8") as f:
            json.dump(graph_data, f, ensure_ascii=False, indent=2)
        if logger:
            logger.info(f"Full graph saved to {save_full_path}")

    # 按 PageRank 从高到低排序节点
    nodes = graph_data.get("nodes", [])
    nodes.sort(key=lambda n: n.get("pagerank", 0.0), reverse=True)

    # 保留前 `max_nodes` 个节点
    kept_nodes = nodes[:max_nodes]
    kept_node_ids = {n["id"] for n in kept_nodes}

    # 仅保留两端节点都仍存在的边
    edges = graph_data.get("edges", [])
    kept_edges = [e for e in edges if e["source"] in kept_node_ids and e["target"] in kept_node_ids]

    # 回写裁剪后的图数据
    graph_data["nodes"] = kept_nodes
    graph_data["edges"] = kept_edges

    # 补充裁剪相关元数据
    if "_meta" not in graph_data:
        graph_data["_meta"] = {}

    if "graph_metadata" not in graph_data["_meta"]:
        graph_data["_meta"]["graph_metadata"] = {}

    graph_data["_meta"]["graph_metadata"]["filtered"] = True
    graph_data["_meta"]["graph_metadata"]["original_nodes"] = current_nodes
    graph_data["_meta"]["graph_metadata"]["original_edges"] = len(edges)
    graph_data["_meta"]["graph_metadata"]["filtered_nodes"] = len(kept_nodes)
    graph_data["_meta"]["graph_metadata"]["filtered_edges"] = len(kept_edges)
    graph_data["_meta"]["graph_metadata"]["filter_method"] = "top_pagerank"
    graph_data["_meta"]["graph_metadata"]["filter_threshold"] = max_nodes

    if logger:
        logger.info(
            f"Filtered graph: {len(kept_nodes)} nodes, {len(kept_edges)} edges "
            f"(was: {current_nodes} nodes, {len(edges)} edges)"
        )

    return graph_data


# 路径生成辅助函数
def _build_educational_subgraph(
    G: nx.DiGraph,  # noqa: N803
    edge_types: Optional[List[str]] = None,
) -> nx.DiGraph:
    """提取仅包含教育语义边类型的子图。"""
    if edge_types is None:
        edge_types = ["PREREQUISITE", "ELABORATES", "EXAMPLE_OF", "TESTS"]

    H = nx.DiGraph()  # noqa: N806
    H.add_nodes_from(G.nodes(data=True))

    for u, v, data in G.edges(data=True):
        if data.get("type") in edge_types:
            H.add_edge(u, v, **data)

    return H


def _add_high_value_nodes(
    current_path: List[str],
    nodes_dict: Dict[str, Dict[str, Any]],
    target_count: int,
    metric: str = "pagerank",
) -> List[str]:
    """按指定指标补充高价值节点，直到达到目标数量。"""
    if len(current_path) >= target_count:
        return current_path

    # 找出当前路径中尚未包含的节点，并按目标指标排序
    available_nodes = [
        (node_id, node.get(metric, 0.0))
        for node_id, node in nodes_dict.items()
        if node_id not in current_path
    ]
    available_nodes.sort(key=lambda x: x[1], reverse=True)

    # 依次补入排名最高的节点
    nodes_to_add = target_count - len(current_path)
    for node_id, _ in available_nodes[:nodes_to_add]:
        current_path.append(node_id)

    return current_path


def _ensure_path_connectivity(
    G: nx.DiGraph,  # noqa: N803
    path_nodes: List[str],
    nodes_dict: Dict[str, Dict[str, Any]],
) -> List[str]:
    """尽量为路径中断开的节点补出连通关系。"""
    if len(path_nodes) <= 1:
        return path_nodes

    connected_path = [path_nodes[0]]

    for i in range(1, len(path_nodes)):
        target = path_nodes[i]
        if target not in connected_path:
            # 尝试从当前已连通的末端节点找到一条较短路径
            try:
                if G.has_node(connected_path[-1]) and G.has_node(target):
                    intermediate = nx.shortest_path(G, connected_path[-1], target)
                    # 加入中间节点，不重复加入已经在路径中的起点
                    for node in intermediate[1:]:
                        if node not in connected_path:
                            connected_path.append(node)
                else:
                    # 若无法建立连通关系，也仍然保留目标节点
                    connected_path.append(target)
            except nx.NetworkXNoPath:
                # 完全无法连通时，仍然直接补入节点
                connected_path.append(target)

    return connected_path


def _generate_optimal_path(
    G: nx.DiGraph,  # noqa: N803
    nodes_dict: Dict[str, Dict[str, Any]],
    max_nodes: int,
    config: Optional[Dict[str, Any]] = None,
    logger: Optional[logging.Logger] = None,
) -> List[str]:
    """生成最佳学习路径，优先串联最重要的概念节点。

    策略 1：以 `educational_importance` 为主构建学习旅程。

    参数：
        G: NetworkX 有向图
        nodes_dict: `node_id -> node_data` 映射，节点中已包含各项指标
        max_nodes: 路径允许的最大节点数
        config: 可选配置字典
        logger: 用于调试的可选日志实例

    返回：
        构成路径的节点 ID 列表
    """
    if not nodes_dict:
        return []

    if logger:
        logger.debug(f"Strategy 1: Starting with {len(nodes_dict)} nodes, max_nodes={max_nodes}")

    # 构建教育语义子图
    edu_graph = _build_educational_subgraph(G)

    # 1. 寻找入口点：优先选择先修深度最小且教育重要性较高的节点
    min_depth = min((n.get("prerequisite_depth", 0) for n in nodes_dict.values()), default=0)
    entry_candidates = [
        (node_id, node.get("educational_importance", 0.0))
        for node_id, node in nodes_dict.items()
        if node.get("prerequisite_depth", 0) == min_depth
    ]

    if not entry_candidates:
        # 若没有入口候选，则退化为选择教育重要性最高的节点
        entry_candidates = [
            (node_id, node.get("educational_importance", 0.0))
            for node_id, node in nodes_dict.items()
        ]

    entry_candidates.sort(key=lambda x: x[1], reverse=True)
    start_node = entry_candidates[0][0] if entry_candidates else list(nodes_dict.keys())[0]

    # 2. 按教育重要性选出高优节点
    edu_nodes = sorted(
        nodes_dict.items(), key=lambda x: x[1].get("educational_importance", 0.0), reverse=True
    )

    # 先多取一些候选，给后续连通留出余量
    top_edu_nodes = [node_id for node_id, _ in edu_nodes[: int(max_nodes * 1.5)]]

    # 3. 基于教育语义节点构建初始路径
    path = [start_node]
    visited = {start_node}

    # 尝试把教育语义节点连成路径
    for target in top_edu_nodes:
        if target not in visited and len(path) < max_nodes:
            # 优先在教育语义子图中查找连通路径
            try:
                if edu_graph.has_node(path[-1]) and edu_graph.has_node(target):
                    connecting_path = nx.shortest_path(edu_graph, path[-1], target)
                    for node in connecting_path[1:]:
                        if node not in visited and len(path) < max_nodes:
                            path.append(node)
                            visited.add(node)
            except (nx.NetworkXNoPath, nx.NodeNotFound):
                # 若教育语义边无法连通，再退回到全图中尝试
                try:
                    if G.has_node(path[-1]) and G.has_node(target):
                        connecting_path = nx.shortest_path(G, path[-1], target)
                        # 只接受长度合理的连接路径
                        if len(connecting_path) <= 5:
                            for node in connecting_path[1:]:
                                if node not in visited and len(path) < max_nodes:
                                    path.append(node)
                                    visited.add(node)
                except (nx.NetworkXNoPath, nx.NodeNotFound):
                    pass

    if logger:
        logger.debug(f"Strategy 1: After educational connections: {len(path)} nodes")

    # 4. 若路径仍偏短，则补入高 PageRank 节点
    min_nodes = min(15, max_nodes)  # 目标至少达到 15 个节点
    target_nodes = min(max_nodes // 2, 50)  # 尽量达到上限的一半，最多到 50

    if len(path) < min_nodes:
        path = _add_high_value_nodes(path, nodes_dict, target_nodes, "pagerank")
        if logger:
            logger.debug(f"Strategy 1: After adding PageRank nodes: {len(path)} nodes")

    # 5. 若仍不足，再补入桥接节点
    if len(path) < target_nodes:
        path = _add_high_value_nodes(path, nodes_dict, target_nodes, "bridge_score")
        if logger:
            logger.debug(f"Strategy 1: After adding bridge nodes: {len(path)} nodes")

    # 6. 若仍不足，再按中介中心性补点
    if len(path) < target_nodes:
        path = _add_high_value_nodes(path, nodes_dict, target_nodes, "betweenness_centrality")
        if logger:
            logger.debug(f"Strategy 1: After adding betweenness nodes: {len(path)} nodes")

    # 7. 若仍有空间，再按教育重要性继续补点
    if len(path) < max_nodes:
        path = _add_high_value_nodes(path, nodes_dict, max_nodes, "educational_importance")
        if logger:
            logger.debug(
                f"Strategy 1: After adding educational_importance nodes: {len(path)} nodes"
            )

    # 8. 最后按先修深度排序，形成更合理的学习顺序
    path.sort(key=lambda x: nodes_dict[x].get("prerequisite_depth", 0))

    if logger:
        logger.debug(f"Strategy 1: Final path length: {len(path)}")

    return path[:max_nodes]


def _generate_showcase_path(
    G: nx.DiGraph,  # noqa: N803
    nodes_dict: Dict[str, Dict[str, Any]],
    max_nodes: int,
    config: Optional[Dict[str, Any]] = None,
    logger: Optional[logging.Logger] = None,
) -> List[str]:
    """生成展示路径，每个簇至少选出一个代表节点。

    策略 2：从每个簇中选择 PageRank 最高的节点。

    参数：
        G: NetworkX 有向图
        nodes_dict: `node_id -> node_data` 映射，节点中已包含各项指标
        max_nodes: 路径允许的最大节点数

    返回：
        构成路径的节点 ID 列表
    """
    if not nodes_dict:
        return []

    # 按 `cluster_id` 分组节点
    clusters = {}
    for node_id, node in nodes_dict.items():
        cluster_id = node.get("cluster_id", 0)
        if cluster_id not in clusters:
            clusters[cluster_id] = []
        clusters[cluster_id].append(node_id)

    if not clusters:
        return []

    # 若没有聚类结果，或只有一个簇，则退回策略 1
    if len(clusters) == 1:
        return _generate_optimal_path(G, nodes_dict, max_nodes, config, logger)

    # 从每个簇中挑选 PageRank 最高的节点
    showcase_nodes = []
    for cluster_id, node_ids in clusters.items():
        if node_ids:
            # 选出该簇中 PageRank 最高的节点
            best_node = max(node_ids, key=lambda x: nodes_dict[x].get("pagerank", 0.0))
            showcase_nodes.append((best_node, nodes_dict[best_node].get("prerequisite_depth", 0)))

    # 按先修深度排序，形成更自然的展示顺序
    showcase_nodes.sort(key=lambda x: x[1])

    # 若簇数量多于允许节点数，则优先保留更大的簇
    if len(showcase_nodes) > max_nodes:
        # 统计每个簇的大小
        cluster_sizes = {cid: len(nodes) for cid, nodes in clusters.items()}

        # 根据簇大小重新选择代表节点
        showcase_nodes = []
        for cluster_id, _ in sorted(cluster_sizes.items(), key=lambda x: x[1], reverse=True)[
            :max_nodes
        ]:
            node_ids = clusters[cluster_id]
            best_node = max(node_ids, key=lambda x: nodes_dict[x].get("pagerank", 0.0))
            showcase_nodes.append((best_node, nodes_dict[best_node].get("prerequisite_depth", 0)))

        # 再按深度重新排序
        showcase_nodes.sort(key=lambda x: x[1])

    return [node_id for node_id, _ in showcase_nodes[:max_nodes]]


def _generate_critical_path(
    G: nx.DiGraph,  # noqa: N803
    nodes_dict: Dict[str, Dict[str, Any]],
    max_nodes: int,
    config: Optional[Dict[str, Any]] = None,
    logger: Optional[logging.Logger] = None,
) -> List[str]:
    """生成关键路径，从最复杂节点回溯到基础节点。

    策略 3：从复杂到简单追踪依赖链，并尽量保证覆盖度。

    参数：
        G: NetworkX 有向图
        nodes_dict: `node_id -> node_data` 映射，节点中已包含各项指标
        max_nodes: 路径允许的最大节点数
        config: 可选配置字典
        logger: 用于调试的可选日志实例

    返回：
        构成路径的节点 ID 列表，最终顺序为从简单到复杂
    """
    if not nodes_dict:
        return []

    if logger:
        logger.debug(f"Strategy 3: Starting with {len(nodes_dict)} nodes, max_nodes={max_nodes}")

    # 寻找 `learning_effort` 最高的节点
    max_effort = max((n.get("learning_effort", 0.0) for n in nodes_dict.values()), default=0.0)

    if max_effort == 0:
        # 若所有学习代价都为 0，则退回按教育重要性选择
        complex_node = max(
            nodes_dict.keys(), key=lambda x: nodes_dict[x].get("educational_importance", 0.0)
        )
    else:
        # 先筛出学习代价较高的节点
        complex_candidates = [
            (node_id, node.get("educational_importance", 0.0))
            for node_id, node in nodes_dict.items()
            if node.get("learning_effort", 0.0) >= max_effort * 0.9  # 取前 10% 高代价节点
        ]
        # 再从中挑选教育重要性最高的节点
        complex_candidates.sort(key=lambda x: x[1], reverse=True)
        complex_node = (
            complex_candidates[0][0] if complex_candidates else list(nodes_dict.keys())[0]
        )

    # 构建包含多种教育语义边的依赖图
    dep_graph = _build_educational_subgraph(G, ["PREREQUISITE", "ELABORATES", "EXAMPLE_OF"])

    # 在反向依赖图上用 BFS 查找全部祖先节点
    ancestors = set()
    to_visit = [complex_node]
    visited = {complex_node}
    depth_map = {complex_node: 0}

    while to_visit and len(ancestors) < max_nodes * 2:  # 额外多取一些，便于后续筛选
        current = to_visit.pop(0)
        current_depth = depth_map[current]

        # 沿依赖图前驱方向回溯
        if dep_graph.has_node(current):
            for pred in dep_graph.predecessors(current):
                if pred not in visited:
                    ancestors.add(pred)
                    visited.add(pred)
                    depth_map[pred] = current_depth + 1
                    to_visit.append(pred)

    if logger:
        logger.debug(f"Strategy 3: Found {len(ancestors)} ancestors")

    # 按先修深度对祖先节点分组
    depth_groups = {}
    for node in ancestors:
        depth = nodes_dict[node].get("prerequisite_depth", 0)
        if depth not in depth_groups:
            depth_groups[depth] = []
        depth_groups[depth].append(node)

    # 从每个深度层级中挑选代表节点
    path = [complex_node]
    for depth in sorted(depth_groups.keys()):
        # 按教育重要性排序，优先保留更重要的节点
        candidates = sorted(
            depth_groups[depth],
            key=lambda x: nodes_dict[x].get("educational_importance", 0.0),
            reverse=True,
        )
        # 选取该深度层级中的最佳节点
        for node in candidates:
            if node not in path and len(path) < max_nodes:
                path.append(node)
                if len(path) >= max_nodes:
                    break

    if logger:
        logger.debug(f"Strategy 3: After depth selection: {len(path)} nodes")

    # 若路径仍偏短，则补入高中介中心性的桥接节点
    min_nodes = min(15, max_nodes)  # 目标至少达到 15 个节点
    target_nodes = min(max_nodes // 2, 50)  # 尽量达到上限的一半，最多到 50

    if len(path) < min_nodes:
        bridge_nodes = sorted(
            [
                (n, nodes_dict[n].get("betweenness_centrality", 0.0))
                for n in nodes_dict
                if n not in path
            ],
            key=lambda x: x[1],
            reverse=True,
        )
        for node, _ in bridge_nodes:
            if len(path) >= target_nodes:
                break
            path.append(node)

        if logger:
            logger.debug(f"Strategy 3: After adding bridges: {len(path)} nodes")

    # 若仍不足，再补入高 PageRank 节点
    if len(path) < target_nodes:
        path = _add_high_value_nodes(path, nodes_dict, target_nodes, "pagerank")
        if logger:
            logger.debug(f"Strategy 3: After adding PageRank: {len(path)} nodes")

    # 若仍不足，再按教育重要性补点
    if len(path) < target_nodes:
        path = _add_high_value_nodes(path, nodes_dict, target_nodes, "educational_importance")
        if logger:
            logger.debug(f"Strategy 3: After adding educational_importance: {len(path)} nodes")

    # 若仍有空间，再按学习代价继续补点
    if len(path) < max_nodes:
        path = _add_high_value_nodes(path, nodes_dict, max_nodes, "learning_effort")
        if logger:
            logger.debug(f"Strategy 3: After adding learning_effort nodes: {len(path)} nodes")

    # 最终按先修深度升序排列，形成学习顺序
    path.sort(key=lambda x: nodes_dict[x].get("prerequisite_depth", 0))

    if logger:
        logger.debug(f"Strategy 3: Final path length: {len(path)}")

    return path[:max_nodes]


def generate_demo_path(
    G: nx.DiGraph,  # noqa: N803
    graph_data: Dict[str, Any],
    config: Dict[str, Any],
    logger: logging.Logger,
    test_mode: bool = False,
) -> Dict[str, Any]:
    """为导览模式生成演示路径。

    参数：
        G: NetworkX 有向图
        graph_data: 已包含指标的图数据
        config: 配置字典
        logger: 日志实例
        test_mode: 是否以测试模式运行

    返回：
        在 `_meta` 中补入演示路径后的图数据
    """
    mode_prefix = "[TEST MODE] " if test_mode else ""

    # 读取演示路径配置
    demo_config = config.get("demo_path", {})
    strategy = demo_config.get("strategy", 1)
    max_nodes = demo_config.get("max_nodes", 15)

    if logger:
        logger.info(f"{mode_prefix}Generating demo path (strategy={strategy}, max={max_nodes})")

    # 为便于访问，先建立节点字典
    nodes_dict = {node["id"]: node for node in graph_data.get("nodes", [])}

    # 选择演示路径生成策略
    if strategy == 1:
        path = _generate_optimal_path(G, nodes_dict, max_nodes, config, logger)
        strategy_name = "optimal"
    elif strategy == 2:
        path = _generate_showcase_path(G, nodes_dict, max_nodes, config, logger)
        strategy_name = "showcase"
    elif strategy == 3:
        path = _generate_critical_path(G, nodes_dict, max_nodes, config, logger)
        strategy_name = "critical"
    else:
        if logger:
            logger.warning(f"Unknown demo path strategy: {strategy}, using default (1)")
        path = _generate_optimal_path(G, nodes_dict, max_nodes, config, logger)
        strategy_name = "optimal"

    # 写入 `_meta`
    if "_meta" not in graph_data:
        graph_data["_meta"] = {}

    graph_data["_meta"]["demo_path"] = path
    graph_data["_meta"]["demo_generation_config"] = {
        "strategy": strategy,
        "strategy_name": strategy_name,
        "max_nodes": max_nodes,
        "actual_nodes": len(path),
    }

    if logger:
        logger.info(f"{mode_prefix}Generated {strategy_name} demo path with {len(path)} nodes")
        if path and len(path) <= 10:
            logger.debug(f"Demo path: {' → '.join(path)}")

    return graph_data


def generate_course_sequence(
    graph_data: Dict[str, Any],
    logger: Optional[logging.Logger] = None,
) -> Dict[str, Any]:
    """按位置顺序从 `Chunk` 节点生成课程序列。

    参数：
        graph_data: 含节点数据的图结构
        logger: 可选日志实例

    返回：
        在 `_meta` 中补入 `course_sequence` 的图数据
    """
    if logger:
        logger.info("Generating course sequence from Chunk nodes")

    # 找出全部 `Chunk` 节点
    chunk_nodes = [node for node in graph_data.get("nodes", []) if node.get("type") == "Chunk"]

    if logger:
        logger.debug(f"Found {len(chunk_nodes)} Chunk nodes")

    # 提取位置编号并构建序列
    course_sequence = []
    for node in chunk_nodes:
        node_id = node.get("id", "")
        # 节点 ID 格式约定为 `{slug}:c:{position}`
        if ":c:" in node_id:
            try:
                position = int(node_id.split(":c:")[1])
                course_sequence.append(
                    {
                        "id": node_id,
                        "cluster_id": node.get("cluster_id", 0),
                        "position": position,
                    }
                )
            except (ValueError, IndexError) as e:
                if logger:
                    logger.warning(f"Could not extract position from Chunk ID '{node_id}': {e}")

    # 按位置排序
    course_sequence.sort(key=lambda x: x["position"])

    # 写入 `_meta`
    if "_meta" not in graph_data:
        graph_data["_meta"] = {}

    graph_data["_meta"]["course_sequence"] = course_sequence

    if logger:
        logger.info(f"Generated course sequence with {len(course_sequence)} items")

    return graph_data


def save_output_data(
    output_dir: Path,
    graph_data: Dict[str, Any],
    concepts_data: Dict[str, Any],
    logger: logging.Logger,
    test_mode: bool = False,
) -> None:
    """将增强后的数据写入输出文件。

    参数：
        output_dir: 输出目录
        graph_data: 已增强的图数据
        concepts_data: 已增强的概念数据
        logger: 日志实例
        test_mode: 是否以测试模式运行
    """
    mode_prefix = "[TEST MODE] " if test_mode else ""

    # 为概念数据补充提及索引
    concepts_data = create_mention_index(graph_data, concepts_data)

    # 按需创建输出目录
    output_dir.mkdir(parents=True, exist_ok=True)

    # 定义输出文件路径，无论模式如何都保持相同文件名
    graph_output = output_dir / "LearningChunkGraph_wow.json"
    concepts_output = output_dir / "ConceptDictionary_wow.json"

    logger.info(f"{mode_prefix}Saving output files to {output_dir}")

    # 保存图数据
    logger.info(f"{mode_prefix}Saving graph: {graph_output}")
    with open(graph_output, "w", encoding="utf-8") as f:
        json.dump(graph_data, f, ensure_ascii=False, indent=2)

    # 保存概念数据
    logger.info(f"{mode_prefix}Saving concepts: {concepts_output}")
    with open(concepts_output, "w", encoding="utf-8") as f:
        json.dump(concepts_data, f, ensure_ascii=False, indent=2)

    logger.info(f"{mode_prefix}Output files saved successfully")


def scan_test_graphs(
    test_dir: Path, graph_filter: Optional[str] = None
) -> List[Tuple[str, Path, Path]]:
    """扫描测试目录，查找成对出现的测试图文件。

    参数：
        test_dir: 测试文件所在目录
        graph_filter: 可选图名过滤条件

    返回：
        `(name, input_path, expected_path)` 元组列表
    """
    test_pairs = []

    # 查找所有测试图文件，命名模式为 `test_*_graph.json`
    for input_file in sorted(test_dir.glob("test_*_graph.json")):
        # 提取基础名称，例如 `test_bridge_graph -> test_bridge`
        stem = input_file.stem  # test_bridge_graph
        name = stem[:-6]  # test_bridge

        # 若设置了过滤条件且当前图名不匹配，则跳过
        if graph_filter and graph_filter != name:
            continue

        # 查找对应的期望结果文件，例如 `test_bridge_graph_expected.json`
        expected_file = test_dir / f"{stem}_expected.json"

        if expected_file.exists():
            test_pairs.append((name, input_file, expected_file))

    return test_pairs


def validate_test_files(
    input_data: Dict[str, Any], expected_data: Dict[str, Any], logger: logging.Logger
) -> bool:
    """按 JSON 结构规则校验测试文件。

    参数：
        input_data: 输入图数据
        expected_data: 期望图数据
        logger: 日志实例

    返回：
        若校验通过则返回 `True`
    """
    try:
        # 校验输入数据
        validate_json(input_data, "LearningChunkGraph")
        validate_graph_invariants(input_data)

        # 校验期望结果数据
        validate_json(expected_data, "LearningChunkGraph")
        validate_graph_invariants(expected_data)

        return True
    except (ValidationError, GraphInvariantError) as e:
        logger.error(f"Schema validation failed: {e}")
        return False


def compare_metric_value(expected: Any, actual: Any, tolerance: float = 0.01) -> Tuple[str, float]:
    """按容差比较指标值。

    参数：
        expected: 期望值
        actual: 实际值
        tolerance: 相对容差，默认值为 1%

    返回：
        `(status, deviation_percent)` 元组
        其中状态可能为 `"PASS"`、`"FAIL"`、`"MISS"`、`"NaN"`
    """
    # 检查指标是否缺失
    if actual is None:
        return "MISS", 0.0

    # 检查是否出现 `NaN` 或无穷值
    if isinstance(actual, float) and (math.isnan(actual) or math.isinf(actual)):
        return "NaN", 0.0

    # 对期望值为 0 的情况使用绝对误差判断
    if expected == 0.0:
        abs_diff = abs(actual - expected)
        if abs_diff <= 0.001:  # Absolute tolerance for zero
            return "PASS", 0.0
        else:
            # 为展示方便，返回一个较大的偏差百分比
            return "FAIL", 999.9 if actual != 0 else 0.0

    # 计算相对偏差
    deviation = abs((actual - expected) / expected)
    deviation_percent = deviation * 100

    if deviation <= tolerance:
        return "PASS", deviation_percent
    else:
        return "FAIL", deviation_percent


def format_validation_result(status: str, deviation: float) -> str:
    """将校验结果格式化为带符号的显示文本。

    参数：
        status: 校验状态
        deviation: 偏差百分比

    返回：
        带图形符号的格式化字符串
    """
    if status == "PASS":
        return "✅"
    elif status == "FAIL":
        return f"❌ {deviation:.1f}%"
    elif status == "MISS":
        return "❌ MISS"
    elif status == "NaN":
        return "⚠️ NaN"
    else:
        return "?"


def validate_graph_metrics(
    graph_name: str,
    input_data: Dict[str, Any],
    expected_data: Dict[str, Any],
    config: Dict[str, Any],
    logger: logging.Logger,
    metric_filter: Optional[str] = None,
    verbose: bool = False,
) -> Dict[str, Any]:
    """校验单张测试图的指标结果。

    参数：
        graph_name: 测试图名称
        input_data: 输入图数据
        expected_data: 含期望指标的图数据
        config: 配置字典
        logger: 日志实例
        metric_filter: 可选指标过滤条件
        verbose: 是否输出详细日志

    返回：
        校验结果字典
    """
    # 转换为 NetworkX 图并计算指标
    G = convert_to_networkx(input_data, logger, test_mode=False)  # noqa: N806
    computed_data = compute_centrality_metrics(
        G, input_data.copy(), config, logger, test_mode=False
    )

    # 定义需要校验的指标集合
    node_metrics = [
        "degree_in",
        "degree_out",
        "degree_centrality",
        "pagerank",
        "betweenness_centrality",
        "out-closeness",
        "component_id",
        "prerequisite_depth",
        "learning_effort",
        "educational_importance",
    ]
    edge_metrics = ["inverse_weight"]

    results = {"graph": graph_name, "metrics": {}, "passed": 0, "failed": 0, "missing": 0}

    # 校验节点指标
    for metric in node_metrics:
        if metric_filter and metric_filter != metric:
            continue

        metric_results = []

        # 逐个节点比较
        for expected_node in expected_data["nodes"]:
            node_id = expected_node["id"]

            # 查找对应的计算结果节点
            computed_node = next((n for n in computed_data["nodes"] if n["id"] == node_id), None)

            if computed_node:
                # 兼容 `out-closeness` 的两种命名方式
                if metric == "out-closeness":
                    # 同时兼容 `"out-closeness"` 与 `"closeness_centrality"`
                    expected_val = expected_node.get("out-closeness") or expected_node.get(
                        "closeness_centrality"
                    )
                else:
                    expected_val = expected_node.get(metric)
                actual_val = computed_node.get(metric)

                if expected_val is not None:
                    status, deviation = compare_metric_value(expected_val, actual_val)
                    metric_results.append(
                        {
                            "node": node_id,
                            "expected": expected_val,
                            "actual": actual_val,
                            "status": status,
                            "deviation": deviation,
                        }
                    )

                    if verbose:
                        result_str = format_validation_result(status, deviation)
                        print(
                            f"  {graph_name}.{node_id}.{metric}: "
                            f"expected={expected_val}, actual={actual_val} {result_str}"
                        )

        # 汇总当前指标的校验结果
        if metric_results:
            passed = sum(1 for r in metric_results if r["status"] == "PASS")
            failed = sum(1 for r in metric_results if r["status"] == "FAIL")
            missing = sum(1 for r in metric_results if r["status"] == "MISS")

            results["metrics"][metric] = {
                "passed": passed,
                "failed": failed,
                "missing": missing,
                "failures": [r for r in metric_results if r["status"] != "PASS"],
            }

            results["passed"] += passed
            results["failed"] += failed
            results["missing"] += missing

    # 校验边指标
    for metric in edge_metrics:
        if metric_filter and metric_filter != metric:
            continue

        metric_results = []

        # 逐条边比较
        for expected_edge in expected_data.get("edges", []):
            source = expected_edge["source"]
            target = expected_edge["target"]

            # 查找对应的计算结果边
            computed_edge = next(
                (
                    e
                    for e in computed_data.get("edges", [])
                    if e["source"] == source and e["target"] == target
                ),
                None,
            )

            if computed_edge:
                expected_val = expected_edge.get(metric)
                actual_val = computed_edge.get(metric)

                if expected_val is not None:
                    status, deviation = compare_metric_value(expected_val, actual_val)
                    metric_results.append(
                        {
                            "edge": f"{source}->{target}",
                            "expected": expected_val,
                            "actual": actual_val,
                            "status": status,
                            "deviation": deviation,
                        }
                    )

                    if verbose:
                        result_str = format_validation_result(status, deviation)
                        print(
                            f"  {graph_name}.edge({source}->{target}).{metric}: "
                            f"expected={expected_val}, actual={actual_val} {result_str}"
                        )

        # 汇总当前边指标的校验结果
        if metric_results:
            passed = sum(1 for r in metric_results if r["status"] == "PASS")
            failed = sum(1 for r in metric_results if r["status"] == "FAIL")
            missing = sum(1 for r in metric_results if r["status"] == "MISS")

            results["metrics"][metric] = {
                "passed": passed,
                "failed": failed,
                "missing": missing,
                "failures": [r for r in metric_results if r["status"] != "PASS"],
            }

            results["passed"] += passed
            results["failed"] += failed
            results["missing"] += missing

    return results


def format_validation_matrix(all_results: List[Dict[str, Any]]) -> None:
    """打印格式化后的校验矩阵。

    参数：
        all_results: 所有测试图的校验结果列表
    """
    # 定义全部指标及其显示缩写
    metrics_map = [
        ("degree_in", "d_in"),
        ("degree_out", "d_out"),
        ("degree_centrality", "d_cen"),
        ("pagerank", "PR"),
        ("betweenness_centrality", "BW_c"),
        ("out-closeness", "out-c"),
        ("component_id", "comp"),
        ("prerequisite_depth", "pre_d"),
        ("learning_effort", "l_eff"),
        ("educational_importance", "e_imp"),
        ("inverse_weight", "inv_w"),
    ]

    # 输出表头
    print("\n" + "=" * 80)
    print("VALIDATION MATRIX")
    print("=" * 80)

    # 计算列宽，尽量保持表格紧凑
    graph_width = max(len(r["graph"]) for r in all_results) + 1
    metric_width = 6  # 6 chars max for cell content

    # 输出标题行
    header = "Graph".ljust(graph_width)
    for metric_key, short_name in metrics_map:
        header += short_name.ljust(metric_width)
    print(header)
    print("-" * len(header))

    # 输出每张图的校验结果
    for result in all_results:
        row = result["graph"].ljust(graph_width)

        for metric_key, short_name in metrics_map:
            if metric_key in result["metrics"]:
                m = result["metrics"][metric_key]
                total = m["passed"] + m["failed"] + m["missing"]

                if m["missing"] == total:
                    cell = "✗MISS"
                elif m["failed"] == 0 and m["missing"] == 0:
                    cell = "✓"
                else:
                    # 计算失败项的平均偏差
                    failures = m["failures"]
                    if failures:
                        avg_dev = sum(f["deviation"] for f in failures if f["status"] == "FAIL")
                        avg_dev = (
                            avg_dev / len([f for f in failures if f["status"] == "FAIL"])
                            if any(f["status"] == "FAIL" for f in failures)
                            else 0
                        )
                        # 紧凑格式，例如 `✗99%`
                        cell = f"✗{avg_dev:.0f}%"
                    else:
                        cell = "✓"
            else:
                cell = "✗MISS"

            # 在固定宽度内左对齐
            row += cell[:metric_width].ljust(metric_width)

        print(row)

    # 输出汇总信息
    print("-" * len(header))
    total_passed = sum(r["passed"] for r in all_results)
    total_failed = sum(r["failed"] for r in all_results)
    total_missing = sum(r["missing"] for r in all_results)
    total_checks = total_passed + total_failed + total_missing

    print(
        f"\nSUMMARY: {total_checks} checks, {total_passed} passed, "
        f"{total_failed} failed, {total_missing} missing"
    )

    if total_failed > 0 or total_missing > 0:
        pass_rate = (total_passed / total_checks * 100) if total_checks > 0 else 0
        print(f"Pass rate: {pass_rate:.1f}%")


def generate_json_report(all_results: List[Dict[str, Any]], output_path: Path) -> None:
    """生成 JSON 格式的校验报告。

    参数：
        all_results: 校验结果列表
        output_path: JSON 报告输出路径
    """
    # 按指标维度汇总结果
    by_metric = {}
    all_metrics = set()

    for result in all_results:
        for metric_name, metric_data in result["metrics"].items():
            all_metrics.add(metric_name)

            if metric_name not in by_metric:
                by_metric[metric_name] = {"passed": 0, "failed": 0, "missing": 0, "failures": []}

            by_metric[metric_name]["passed"] += metric_data["passed"]
            by_metric[metric_name]["failed"] += metric_data["failed"]
            by_metric[metric_name]["missing"] += metric_data["missing"]

            # 把失败项补上所属图的信息
            for failure in metric_data["failures"]:
                failure_entry = failure.copy()
                failure_entry["graph"] = result["graph"]
                by_metric[metric_name]["failures"].append(failure_entry)

    # 构建 `by_graph` 视图
    by_graph = {}
    for result in all_results:
        passed_metrics = []
        failed_metrics = {}

        for metric_name, metric_data in result["metrics"].items():
            if metric_data["failed"] == 0 and metric_data["missing"] == 0:
                passed_metrics.append(metric_name)
            else:
                # 取第一条失败记录用于展示
                if metric_data["failures"]:
                    first_failure = metric_data["failures"][0]
                    if first_failure["status"] == "MISS":
                        failed_metrics[metric_name] = "MISSING"
                    else:
                        failed_metrics[metric_name] = {
                            "expected": first_failure["expected"],
                            "actual": first_failure["actual"],
                        }

        by_graph[result["graph"]] = {"passed": passed_metrics, "failed": failed_metrics}

    # 计算总体统计
    total_passed = sum(r["passed"] for r in all_results)
    total_failed = sum(r["failed"] for r in all_results)
    total_missing = sum(r["missing"] for r in all_results)

    # 构建最终报告对象
    report = {
        "timestamp": datetime.now().isoformat(),
        "summary": {
            "total_checks": total_passed + total_failed + total_missing,
            "passed": total_passed,
            "failed": total_failed,
            "missing": total_missing,
        },
        "by_metric": by_metric,
        "by_graph": by_graph,
    }

    # 保存报告
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    print(f"\nValidation report saved to: {output_path}")


def run_validation_mode(
    viz_dir: Path,
    config: Dict[str, Any],
    logger: logging.Logger,
    graph_filter: Optional[str] = None,
    metric_filter: Optional[str] = None,
    verbose: bool = False,
) -> int:
    """运行校验模式，检查测试图是否满足预期指标。

    参数：
        viz_dir: `viz` 目录路径
        config: 配置字典
        logger: 日志实例
        graph_filter: 可选图过滤条件
        metric_filter: 可选指标过滤条件
        verbose: 是否输出详细结果

    返回：
        进程退出码
    """
    print("\n" + "=" * 80)
    print("VALIDATION MODE")
    print("=" * 80)

    # 扫描测试图文件
    test_dir = viz_dir / "data" / "test"
    test_pairs = scan_test_graphs(test_dir, graph_filter)

    if not test_pairs:
        print(f"No test graphs found in {test_dir}")
        return EXIT_INPUT_ERROR

    print(f"Found {len(test_pairs)} test graph(s)")

    # 依次处理每张测试图
    all_results = []

    for name, input_path, expected_path in test_pairs:
        print(f"\nValidating: {name}")

        # 读取输入文件
        with open(input_path, encoding="utf-8") as f:
            input_data = json.load(f)
        with open(expected_path, encoding="utf-8") as f:
            expected_data = json.load(f)

        # 校验结构
        if not validate_test_files(input_data, expected_data, logger):
            print(f"  ❌ Schema validation failed for {name}")
            continue

        print("  ✅ Schema validation passed")

        # 校验指标
        result = validate_graph_metrics(
            name, input_data, expected_data, config, logger, metric_filter, verbose
        )
        all_results.append(result)

    # 展示结果矩阵
    if not metric_filter:  # Only show matrix if not filtering by metric
        format_validation_matrix(all_results)

    # 生成 JSON 报告
    report_path = viz_dir / "logs" / "validation_report.json"
    generate_json_report(all_results, report_path)

    # 计算退出码
    total_failed = sum(r["failed"] for r in all_results)
    total_missing = sum(r["missing"] for r in all_results)

    if total_failed > 0 or total_missing > 0:
        return EXIT_RUNTIME_ERROR
    else:
        return EXIT_SUCCESS


def main() -> int:
    """`graph2metrics` 工具的主入口。

    返回：
        退出码，`0` 表示成功，非 `0` 表示失败
    """
    # 在 Windows 环境下初始化控制台编码
    setup_console_encoding()

    # 解析命令行参数
    parser = argparse.ArgumentParser(
        description="Compute metrics for K2-18 knowledge graph visualization"
    )
    parser.add_argument(
        "--test-mode",
        action="store_true",
        help="Use test data from /viz/data/test/ instead of /viz/data/in/",
    )
    parser.add_argument(
        "--validate",
        action="store_true",
        help="Run validation mode to check test graphs against expected results",
    )
    parser.add_argument(
        "--graph",
        type=str,
        help="Filter validation to specific graph (e.g., test_line)",
    )
    parser.add_argument(
        "--metric",
        type=str,
        help="Filter validation to specific metric (e.g., pagerank)",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Show detailed validation output",
    )
    args = parser.parse_args()

    # 定义路径
    viz_dir = Path(__file__).parent
    log_file = viz_dir / "logs" / "graph2metrics.log"

    # 初始化日志
    logger = setup_logging(log_file, args.test_mode or args.validate)

    try:
        # 处理校验模式
        if args.validate:
            # 读取配置
            config_path = viz_dir / "config.toml"
            logger.info(f"Loading configuration from {config_path}")
            config = load_config(str(config_path))

            # 执行校验
            return run_validation_mode(
                viz_dir, config, logger, args.graph, args.metric, args.verbose
            )
        # 记录启动信息
        mode_str = " (TEST MODE)" if args.test_mode else ""
        logger.info(f"=== START graph2metrics{mode_str} ===")

        # 读取配置
        config_path = viz_dir / "config.toml"
        logger.info(f"Loading configuration from {config_path}")
        config = load_config(str(config_path))

        # 记录配置检查结果
        demo_strategy = config.get("graph2metrics", {}).get("demo_strategy", 1)
        logger.info(f"Config loaded, demo_strategy: {demo_strategy}")

        # 确定输入目录
        if args.test_mode:
            input_dir = viz_dir / "data" / "test"
            print("[TEST MODE] Using test data")
        else:
            input_dir = viz_dir / "data" / "in"
            print("Using production data")

        # 读取输入数据
        graph_data, concepts_data = load_input_data(input_dir, logger, args.test_mode)

        # 转换为 NetworkX 图结构
        G = convert_to_networkx(graph_data, logger, args.test_mode)  # noqa: N806

        # 在控制台输出统计信息
        if args.test_mode:
            print(
                f"[TEST MODE] Graph loaded: {G.number_of_nodes()} nodes, "
                f"{G.number_of_edges()} edges"
            )
        else:
            print(f"Graph loaded: {G.number_of_nodes()} nodes, " f"{G.number_of_edges()} edges")

        # 计算指标
        graph_data = compute_centrality_metrics(G, graph_data, config, logger, args.test_mode)

        # 如有必要，对大图执行裁剪处理
        max_display = config.get("visualization", {}).get("max_display_nodes", 1000)
        if len(graph_data["nodes"]) > max_display:
            output_dir = viz_dir / "data" / "out"
            full_path = output_dir / "LearningChunkGraph_wow_full.json"
            graph_data = handle_large_graph(graph_data, max_display, full_path, logger)

        # 保存输出
        output_dir = viz_dir / "data" / "out"
        save_output_data(output_dir, graph_data, concepts_data, logger, args.test_mode)

        # 返回成功状态
        mode_str = " (TEST MODE)" if args.test_mode else ""
        success_msg = f"Graph metrics computed successfully{mode_str}"
        print(f"✓ {success_msg}")
        logger.info(f"=== SUCCESS graph2metrics{mode_str} ===")
        log_exit(logger, EXIT_SUCCESS, success_msg)
        return EXIT_SUCCESS

    except FileNotFoundError as e:
        error_msg = f"Input file not found: {e}"
        print(f"✗ Error: {error_msg}")
        log_exit(logger, EXIT_INPUT_ERROR, error_msg)
        return EXIT_INPUT_ERROR

    except ConfigValidationError as e:
        error_msg = f"Configuration error: {e}"
        print(f"✗ Error: {error_msg}")
        log_exit(logger, EXIT_CONFIG_ERROR, error_msg)
        return EXIT_CONFIG_ERROR

    except (ValidationError, GraphInvariantError) as e:
        error_msg = f"Validation error: {e}"
        print(f"✗ Error: {error_msg}")
        log_exit(logger, EXIT_INPUT_ERROR, error_msg)
        return EXIT_INPUT_ERROR

    except OSError as e:
        error_msg = f"I/O error: {e}"
        print(f"✗ Error: {error_msg}")
        log_exit(logger, EXIT_IO_ERROR, error_msg)
        return EXIT_IO_ERROR

    except Exception as e:
        error_msg = f"Unexpected error: {e}"
        print(f"✗ Error: {error_msg}")
        log_exit(logger, EXIT_RUNTIME_ERROR, error_msg)
        return EXIT_RUNTIME_ERROR


if __name__ == "__main__":
    sys.exit(main())
