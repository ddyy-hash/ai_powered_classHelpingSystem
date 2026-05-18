"""K2-18 Knowledge Graph Service.

将 serve2/k2-18 的知识图谱数据（LearningChunkGraph、ConceptDictionary）
接入平台，提供 REST API 供前端 KnowledgeGraph 页面使用。

数据源路径可通过环境变量 K2_GRAPH_DATA_DIR 配置。
默认路径: ../addition/serve2/k2-18/k2-18/viz/data/out/
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from common.models.response import ResponseModel

router = APIRouter(prefix="/knowledge/k2graph", tags=["K2 Knowledge Graph"])

# ── 数据文件路径配置 ──────────────────────────────────────────────────────────────
# 优先读取环境变量，否则自动定位 serve2 目录
def _resolve_data_dir() -> Path:
    """
    优先级：
    1. 环境变量 K2_GRAPH_DATA_DIR
    2. backend/data/k2graph/viz/  ← 迁移后的主路径（含 wow 图谱）
    3. backend/data/k2graph/      ← 迁移后的备用路径（含 merged 等图谱）
    4. serve2 原始路径（兼容旧目录，未来可废弃）
    """
    env_path = os.environ.get("K2_GRAPH_DATA_DIR", "")
    if env_path:
        return Path(env_path)

    here = Path(__file__).resolve()
    # backend/services/knowledge/k2graph/main.py
    # parents[0]=k2graph, [1]=knowledge, [2]=services, [3]=backend
    backend_root = here.parents[3]

    # 主路径：backend/data/k2graph/viz/（wow 图谱文件在此）
    candidate = backend_root / "data" / "k2graph" / "viz"
    if candidate.exists():
        return candidate

    # 次路径：backend/data/k2graph/（merged 等图谱文件）
    candidate2 = backend_root / "data" / "k2graph"
    if candidate2.exists():
        return candidate2

    # 保留 serve2 兼容路径
    addition_root = backend_root.parent.parent / "addition"
    candidate3 = addition_root / "serve2" / "k2-18" / "k2-18" / "viz" / "data" / "out"
    if candidate3.exists():
        return candidate3

    return candidate  # 不存在时仍返回，调用时抛 HTTPException 503


K2_DATA_DIR = _resolve_data_dir()

# 图谱文件名常量
_FILE_GRAPH_WOW      = "LearningChunkGraph_wow.json"
_FILE_CONCEPT_WOW    = "ConceptDictionary_wow.json"
_FILE_MERGED_V3      = "merged_graph_v3.json"   # 优先使用 v3（更完整）
_FILE_MERGED_V2      = "merged_graph_v2.json"   # v3 不存在时回退到 v2
_FILE_CONCEPT_NET    = "concept_network.json"
_FILE_HIERARCHICAL   = "hierarchical_graph.json"
# 三门核心图谱（位于 backend/data/k2graph/ 根目录）
_FILE_JAVA           = "java_knowledge_graph.json"
_FILE_CS             = "cs_knowledge_graph.json"
_FILE_TRANSFER       = "cross_book_graph.json"   # 跨书知识迁移图谱


def _alt_data_dir() -> Path:
    """备用路径：backend/data/k2graph/（含 merged 图谱等）"""
    here = Path(__file__).resolve()
    backend_root = here.parents[3]
    candidate = backend_root / "data" / "k2graph"
    if candidate.exists():
        return candidate
    # serve2 兼容
    addition_root = backend_root.parent.parent / "addition"
    return addition_root / "serve2" / "k2-18" / "k2-18" / "data" / "out"

_ALT_DATA_DIR = _alt_data_dir()


def _resolve_merged_file() -> str:
    """优先使用 merged_graph_v3.json，若不存在则回退到 v2。"""
    here = Path(__file__).resolve()
    backend_root = here.parents[3]
    k2graph_root = backend_root / "data" / "k2graph"
    for base in [k2graph_root / "viz", k2graph_root, K2_DATA_DIR, _ALT_DATA_DIR]:
        if (base / _FILE_MERGED_V3).exists():
            return _FILE_MERGED_V3
    return _FILE_MERGED_V2


def _load_json(filename: str) -> Any:
    """
    从多个候选路径依次查找并加载 JSON 文件。
    搜索顺序：K2_DATA_DIR → _ALT_DATA_DIR → _ALT_DATA_DIR 的父目录
    """
    here = Path(__file__).resolve()
    backend_root = here.parents[3]
    k2graph_root = backend_root / "data" / "k2graph"

    search_paths = [
        K2_DATA_DIR,                         # backend/data/k2graph/viz/
        _ALT_DATA_DIR,                       # backend/data/k2graph/
        k2graph_root / "viz",                # 显式 viz 子目录
        k2graph_root,                        # backend/data/k2graph/
    ]

    for base in search_paths:
        filepath = base / filename
        if filepath.exists():
            try:
                with open(filepath, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                raise HTTPException(status_code=500, detail=f"读取 {filename} 失败: {e}")

    raise HTTPException(
        status_code=503,
        detail=(
            f"知识图谱数据文件 [{filename}] 未找到。"
            f"搜索路径: {', '.join(str(p) for p in search_paths)}"
        )
    )


# ── Pydantic 模型 ──────────────────────────────────────────────────────────────

class K2Node(BaseModel):
    id: str
    type: str                        # Chunk | Concept | Course | Chapter | Section | KnowledgePoint
    text: str
    definition: Optional[str] = None
    difficulty: Optional[int] = None
    domain: Optional[str] = None     # 前端 KnowledgeGraph 过滤用
    # 图分析指标（仅 LearningChunkGraph_wow 有）
    pagerank: Optional[float] = None
    betweenness_centrality: Optional[float] = None
    educational_importance: Optional[float] = None
    cluster_id: Optional[int] = None
    bridge_score: Optional[float] = None
    prerequisite_depth: Optional[int] = None
    learning_effort: Optional[float] = None
    degree_in: Optional[int] = None
    degree_out: Optional[int] = None
    # 概念列表（Chunk 节点）
    concepts: List[str] = []
    # 可视化字段（merged_graph_v2）
    size: Optional[int] = None
    color: Optional[str] = None
    source_book: Optional[str] = None
    group: Optional[str] = None


class K2Edge(BaseModel):
    id: str
    source: str
    target: str
    type: str                        # MENTIONS | PREREQUISITE | PARALLEL | CONTAINS | …
    weight: Optional[float] = None
    is_inter_cluster_edge: Optional[bool] = None


class K2Graph(BaseModel):
    nodes: List[K2Node]
    edges: List[K2Edge]
    meta: Dict[str, Any] = {}


class K2Concept(BaseModel):
    concept_id: str
    primary: str
    aliases: List[str] = []
    definition: str


class PathRequest(BaseModel):
    from_node: str
    to_node: str
    max_depth: int = 6


class SearchRequest(BaseModel):
    query: str
    node_types: Optional[List[str]] = None
    limit: int = 20


# ── 内部解析工具 ───────────────────────────────────────────────────────────────

def _parse_node(raw: dict, index: int) -> K2Node:
    """将原始 JSON 节点解析为 K2Node，容忍各种格式差异。

    支持两种格式：
    1. 平铺格式（wow/merged）：所有字段直接在 raw 顶层
    2. 属性嵌套格式（java/cs/transfer）：核心数据在 raw['properties'] 内
    """
    # 合并 properties 子字段到 raw，顶层字段优先
    props = raw.get("properties", {}) or {}
    merged = {**props, **{k: v for k, v in raw.items() if k != "properties"}}

    node_id = str(merged.get("id", raw.get("id", f"node_{index}")))
    node_type = merged.get("type", merged.get("group", merged.get("label", "Unknown")))
    text = merged.get("text", merged.get("name", merged.get("title", merged.get("label", ""))))
    return K2Node(
        id=node_id,
        type=node_type,
        text=text,
        definition=merged.get("definition", merged.get("description", merged.get("summary"))),
        difficulty=merged.get("difficulty", merged.get("level")),
        domain=merged.get("source_book", merged.get("book", merged.get("group", merged.get("category", merged.get("course"))))),
        pagerank=merged.get("pagerank"),
        betweenness_centrality=merged.get("betweenness_centrality"),
        educational_importance=merged.get("educational_importance"),
        cluster_id=merged.get("cluster_id"),
        bridge_score=merged.get("bridge_score"),
        prerequisite_depth=merged.get("prerequisite_depth"),
        learning_effort=merged.get("learning_effort"),
        degree_in=merged.get("degree_in"),
        degree_out=merged.get("degree_out"),
        concepts=merged.get("concepts", []),
        size=merged.get("size"),
        color=merged.get("color"),
        source_book=merged.get("source_book", merged.get("book")),
        group=merged.get("group"),
    )


def _parse_edge(raw: dict, index: int) -> K2Edge:
    """将原始 JSON 边解析为 K2Edge。"""
    edge_id = str(raw.get("id", f"edge_{index}"))
    src = str(raw.get("source", raw.get("from", "")))
    tgt = str(raw.get("target", raw.get("to", "")))
    return K2Edge(
        id=edge_id,
        source=src,
        target=tgt,
        type=raw.get("type", "UNKNOWN"),
        weight=raw.get("weight"),
        is_inter_cluster_edge=raw.get("is_inter_cluster_edge"),
    )


def _load_graph(filename: str) -> K2Graph:
    """加载指定图谱文件，统一解析为 K2Graph。"""
    data = _load_json(filename)
    raw_nodes: list = data.get("nodes", [])
    raw_edges: list = data.get("edges", [])
    meta = {k: v for k, v in data.items() if k not in ("nodes", "edges")}
    nodes = [_parse_node(n, i) for i, n in enumerate(raw_nodes)]
    edges = [_parse_edge(e, i) for i, e in enumerate(raw_edges)]
    return K2Graph(nodes=nodes, edges=edges, meta=meta)


# ── API 端点 ───────────────────────────────────────────────────────────────────

@router.get("/status", response_model=ResponseModel)
async def k2graph_status():
    """检查知识图谱数据目录状态及可用文件列表。"""
    here = Path(__file__).resolve()
    backend_root = here.parents[3]
    k2graph_root = backend_root / "data" / "k2graph"

    files_found: Dict[str, bool] = {}
    for fname in [_FILE_GRAPH_WOW, _FILE_CONCEPT_WOW, _FILE_MERGED_V2,
                  _FILE_CONCEPT_NET, _FILE_HIERARCHICAL]:
        found = (
            (k2graph_root / "viz" / fname).exists()
            or (k2graph_root / fname).exists()
            or (K2_DATA_DIR / fname).exists()
            or (_ALT_DATA_DIR / fname).exists()
        )
        files_found[fname] = found

    return ResponseModel(
        code=200,
        message="K2 知识图谱服务就绪" if any(files_found.values()) else "数据文件未找到",
        data={
            "primary_data_dir": str(k2graph_root / "viz"),
            "data_dir_exists": (k2graph_root / "viz").exists(),
            "fallback_data_dir": str(k2graph_root),
            "fallback_dir_exists": k2graph_root.exists(),
            "resolved_dir": str(K2_DATA_DIR),
            "files": files_found,
        }
    )


@router.get("/graph", response_model=ResponseModel)
async def get_main_graph(
    graph_type: str = Query(
        "wow",
        description="图谱类型: wow(带分析指标) | merged(跨书合并) | concept(概念网络) | hierarchical(层次图)"
    ),
    node_type: Optional[str] = Query(None, description="按节点类型过滤，如 Chunk/Concept/Chapter"),
    cluster_id: Optional[int] = Query(None, description="按 Louvain 聚类 ID 过滤（仅 wow 图）"),
    limit: int = Query(500, description="最大节点数量限制"),
):
    """
    获取知识图谱数据（节点 + 边）。

    - **graph_type=wow**：LearningChunkGraph_wow.json — 含 PageRank、PageRank、聚类等12项指标
    - **graph_type=merged**：merged_graph_v2.json — 多书合并图谱，含 Chinese 标签和 vis.js 颜色
    - **graph_type=concept**：concept_network.json — 纯概念节点网络
    - **graph_type=hierarchical**：hierarchical_graph.json — 课程→章节层次图
    """
    file_map = {
        "wow":          _FILE_GRAPH_WOW,
        "merged":       _resolve_merged_file(),
        "concept":      _FILE_CONCEPT_NET,
        "hierarchical": _FILE_HIERARCHICAL,
        "java":         _FILE_JAVA,
        "cs":           _FILE_CS,
        "transfer":     _FILE_TRANSFER,
    }
    filename = file_map.get(graph_type, _FILE_GRAPH_WOW)
    graph = _load_graph(filename)

    # 过滤节点
    nodes = graph.nodes
    if node_type:
        nodes = [n for n in nodes if n.type.lower() == node_type.lower()]
    if cluster_id is not None:
        nodes = [n for n in nodes if n.cluster_id == cluster_id]
    if len(nodes) > limit:
        nodes = nodes[:limit]

    # 只保留两端节点都在过滤结果中的边
    node_ids = {n.id for n in nodes}
    edges = [e for e in graph.edges if e.source in node_ids and e.target in node_ids]

    return ResponseModel(
        code=200,
        message="success",
        data={
            "graph_type": graph_type,
            "nodes": [n.model_dump(exclude_none=True) for n in nodes],
            "edges": [e.model_dump(exclude_none=True) for e in edges],
            "total_nodes": len(nodes),
            "total_edges": len(edges),
            "meta": graph.meta,
        }
    )


@router.get("/concepts", response_model=ResponseModel)
async def get_concepts(
    q: Optional[str] = Query(None, description="按关键词搜索概念名称或释义"),
    limit: int = Query(100, description="返回数量上限"),
    offset: int = Query(0, description="分页偏移"),
):
    """获取概念词典（ConceptDictionary）列表，支持关键词搜索。"""
    data = _load_json(_FILE_CONCEPT_WOW)
    raw_concepts: list = data.get("concepts", [])

    concepts: List[K2Concept] = []
    for c in raw_concepts:
        term = c.get("term", {})
        concept = K2Concept(
            concept_id=c.get("concept_id", ""),
            primary=term.get("primary", c.get("concept_id", "")),
            aliases=term.get("aliases", []),
            definition=c.get("definition", ""),
        )
        # 关键词过滤
        if q:
            q_lower = q.lower()
            if not (
                q_lower in concept.primary.lower()
                or q_lower in concept.definition.lower()
                or any(q_lower in a.lower() for a in concept.aliases)
            ):
                continue
        concepts.append(concept)

    total = len(concepts)
    concepts = concepts[offset: offset + limit]

    return ResponseModel(
        code=200,
        message="success",
        data={
            "total": total,
            "offset": offset,
            "limit": limit,
            "items": [c.model_dump() for c in concepts],
        }
    )


@router.get("/node/{node_id}", response_model=ResponseModel)
async def get_node(
    node_id: str,
    graph_type: str = Query("wow"),
):
    """获取指定节点的详情及其邻居。"""
    file_map = {
        "wow": _FILE_GRAPH_WOW,
        "merged": _FILE_MERGED_V2,
        "concept": _FILE_CONCEPT_NET,
        "hierarchical": _FILE_HIERARCHICAL,
    }
    filename = file_map.get(graph_type, _FILE_GRAPH_WOW)
    graph = _load_graph(filename)

    node = next((n for n in graph.nodes if n.id == node_id), None)
    if not node:
        raise HTTPException(status_code=404, detail=f"节点 {node_id} 不存在")

    # 收集邻居边
    out_edges = [e for e in graph.edges if e.source == node_id]
    in_edges  = [e for e in graph.edges if e.target == node_id]

    neighbor_ids = {e.target for e in out_edges} | {e.source for e in in_edges}
    neighbors = [n for n in graph.nodes if n.id in neighbor_ids]

    return ResponseModel(
        code=200,
        message="success",
        data={
            "node": node.model_dump(exclude_none=True),
            "outgoing_edges": [e.model_dump(exclude_none=True) for e in out_edges],
            "incoming_edges": [e.model_dump(exclude_none=True) for e in in_edges],
            "neighbors": [n.model_dump(exclude_none=True) for n in neighbors],
        }
    )


@router.post("/path", response_model=ResponseModel)
async def find_learning_path(
    req: PathRequest,
    graph_type: str = Query("wow"),
):
    """
    在知识图谱中查找从 from_node 到 to_node 的学习路径（BFS 最短路径）。
    仅沿 PREREQUISITE / ELABORATES / MENTIONS 等教育语义边搜索。
    """
    file_map = {
        "wow": _FILE_GRAPH_WOW,
        "merged": _FILE_MERGED_V2,
    }
    filename = file_map.get(graph_type, _FILE_GRAPH_WOW)
    graph = _load_graph(filename)

    # 构建邻接表（有向）
    adj: Dict[str, List[str]] = {}
    edge_map: Dict[tuple, K2Edge] = {}
    for e in graph.edges:
        adj.setdefault(e.source, []).append(e.target)
        edge_map[(e.source, e.target)] = e

    # BFS
    from collections import deque
    queue: deque = deque([[req.from_node]])
    visited = {req.from_node}
    paths: List[List[str]] = []

    while queue and len(paths) < 3:
        path = queue.popleft()
        current = path[-1]
        if current == req.to_node:
            paths.append(path)
            continue
        if len(path) >= req.max_depth:
            continue
        for neighbor in adj.get(current, []):
            if neighbor not in visited:
                visited.add(neighbor)
                queue.append(path + [neighbor])

    # 解析路径为详细节点信息
    node_map = {n.id: n for n in graph.nodes}
    result_paths = []
    for path_ids in paths:
        path_nodes = []
        for nid in path_ids:
            n = node_map.get(nid)
            if n:
                path_nodes.append({
                    "id": n.id,
                    "text": n.text,
                    "type": n.type,
                    "difficulty": n.difficulty,
                })
        path_edges = []
        for i in range(len(path_ids) - 1):
            e = edge_map.get((path_ids[i], path_ids[i + 1]))
            if e:
                path_edges.append({"type": e.type, "weight": e.weight})
        result_paths.append({"nodes": path_nodes, "edges": path_edges, "length": len(path_nodes)})

    return ResponseModel(
        code=200,
        message="success",
        data={
            "from_node": req.from_node,
            "to_node": req.to_node,
            "paths_found": len(result_paths),
            "paths": result_paths,
        }
    )


@router.post("/search", response_model=ResponseModel)
async def search_nodes(req: SearchRequest, graph_type: str = Query("wow")):
    """
    在知识图谱节点中全文搜索（匹配 text / definition）。
    """
    file_map = {
        "wow": _FILE_GRAPH_WOW,
        "merged": _FILE_MERGED_V2,
        "concept": _FILE_CONCEPT_NET,
        "hierarchical": _FILE_HIERARCHICAL,
    }
    filename = file_map.get(graph_type, _FILE_GRAPH_WOW)
    graph = _load_graph(filename)

    q = req.query.lower()
    results: List[K2Node] = []
    for n in graph.nodes:
        if req.node_types and n.type not in req.node_types:
            continue
        if q in n.text.lower() or (n.definition and q in n.definition.lower()):
            results.append(n)
        if len(results) >= req.limit:
            break

    return ResponseModel(
        code=200,
        message="success",
        data={
            "query": req.query,
            "total": len(results),
            "items": [n.model_dump(exclude_none=True) for n in results],
        }
    )


@router.get("/stats", response_model=ResponseModel)
async def get_graph_stats(graph_type: str = Query("wow")):
    """获取图谱统计信息（节点类型分布、边类型分布、聚类数等）。"""
    file_map = {
        "wow": _FILE_GRAPH_WOW,
        "merged": _FILE_MERGED_V2,
        "concept": _FILE_CONCEPT_NET,
        "hierarchical": _FILE_HIERARCHICAL,
    }
    filename = file_map.get(graph_type, _FILE_GRAPH_WOW)
    graph = _load_graph(filename)

    # 节点类型分布
    node_type_dist: Dict[str, int] = {}
    cluster_dist: Dict[int, int] = {}
    for n in graph.nodes:
        node_type_dist[n.type] = node_type_dist.get(n.type, 0) + 1
        if n.cluster_id is not None:
            cluster_dist[n.cluster_id] = cluster_dist.get(n.cluster_id, 0) + 1

    # 边类型分布
    edge_type_dist: Dict[str, int] = {}
    for e in graph.edges:
        edge_type_dist[e.type] = edge_type_dist.get(e.type, 0) + 1

    return ResponseModel(
        code=200,
        message="success",
        data={
            "graph_type": graph_type,
            "total_nodes": len(graph.nodes),
            "total_edges": len(graph.edges),
            "node_type_distribution": node_type_dist,
            "edge_type_distribution": edge_type_dist,
            "cluster_count": len(cluster_dist),
            "cluster_distribution": {str(k): v for k, v in sorted(cluster_dist.items())},
        }
    )


@router.get("/clusters", response_model=ResponseModel)
async def get_clusters(graph_type: str = Query("wow")):
    """列出所有 Louvain 聚类及其包含的节点摘要（仅 wow 图）。"""
    graph = _load_graph(_FILE_GRAPH_WOW)

    clusters: Dict[int, List[dict]] = {}
    for n in graph.nodes:
        if n.cluster_id is not None:
            clusters.setdefault(n.cluster_id, []).append({
                "id": n.id,
                "text": n.text,
                "type": n.type,
                "pagerank": n.pagerank,
                "educational_importance": n.educational_importance,
            })

    result = []
    for cid, members in sorted(clusters.items()):
        # 按 pagerank 降序排列，取 top 5 代表节点
        top = sorted(members, key=lambda x: x.get("pagerank") or 0, reverse=True)[:5]
        result.append({
            "cluster_id": cid,
            "size": len(members),
            "top_nodes": top,
        })

    return ResponseModel(
        code=200,
        message="success",
        data={"clusters": result, "total_clusters": len(result)}
    )
