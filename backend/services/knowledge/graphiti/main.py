"""
Graphiti-powered Knowledge Graph API
Uses graphiti-core (getzep/graphiti) to provide temporal knowledge graph capabilities
on top of the existing K2-18 Java curriculum graph in Neo4j.

Architecture:
  - Fast path: Direct Neo4j Cypher queries for graph visualization & node lookup
  - Smart path: Graphiti semantic search + episode ingestion (Kimi LLM)
  - Temporal: Episodes capture student interactions over time (Q&A, reviews)
"""
import os
import uuid
import logging
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, HTTPException, BackgroundTasks, Query
from pydantic import BaseModel
from common.models.response import ResponseModel
from common.database.neo4j import neo4j_client
from common.core.config import settings

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/knowledge/graphiti", tags=["Graphiti Knowledge Graph"])

# ─── Graphiti lazy singleton ─────────────────────────────────────────────────
_graphiti_instance = None
_graphiti_ready = False


import sys
sys.path.insert(0, "/srv/ai-edu/graphiti-main")

try:
    from graphiti_core.embedder.client import EmbedderClient as _EmbedderBase
except Exception:
    _EmbedderBase = object  # fallback if not on server path


class SentenceTransformerEmbedder(_EmbedderBase):
    """
    本地 embedding：优先用 sentence-transformers，
    若环境有依赖冲突则降级为基于哈希的轻量向量（dim=384）。
    继承 graphiti_core.embedder.client.EmbedderClient 接口。
    """
    DIM = 384

    def __init__(self, model_name: str = "sentence-transformers/all-MiniLM-L6-v2"):
        self._st_model = None
        self.embedding_dim = self.DIM
        try:
            from sentence_transformers import SentenceTransformer
            self._st_model = SentenceTransformer(model_name)
            self.embedding_dim = self._st_model.get_sentence_embedding_dimension()
            logger.info(f"SentenceTransformer loaded: {model_name} dim={self.embedding_dim}")
        except Exception as e:
            logger.warning(f"SentenceTransformer unavailable ({e}), using hash-based fallback")

    def _hash_embed(self, text: str) -> list:
        import hashlib, struct, math
        vec = [0.0] * self.DIM
        for i, w in enumerate((text or "").lower().split()):
            h = hashlib.md5((w + str(i % 8)).encode()).digest()
            for j in range(0, 16, 2):
                idx = (i * 16 + j) % self.DIM
                vec[idx] += struct.unpack_from('h', h, j % 14)[0] / 32768.0
        norm = math.sqrt(sum(x * x for x in vec)) or 1.0
        return [x / norm for x in vec]

    async def create(self, input_data) -> list:
        text = input_data if isinstance(input_data, str) else str(input_data)
        if self._st_model:
            import asyncio
            vec = await asyncio.get_event_loop().run_in_executor(None, self._st_model.encode, text)
            return vec.tolist()
        return self._hash_embed(text)

    async def create_batch(self, input_data_list: list) -> list:
        if self._st_model:
            import asyncio
            vecs = await asyncio.get_event_loop().run_in_executor(None, self._st_model.encode, input_data_list)
            return [v.tolist() for v in vecs]
        return [self._hash_embed(t) for t in input_data_list]


async def get_graphiti():
    global _graphiti_instance, _graphiti_ready
    if _graphiti_instance is not None:
        return _graphiti_instance
    try:
        from graphiti_core import Graphiti
        from graphiti_core.llm_client.openai_client import OpenAIClient, LLMConfig

        kimi_key = getattr(settings, "KIMI_API_KEY", os.getenv("KIMI_API_KEY", ""))
        kimi_model = getattr(settings, "KIMI_MODEL", "moonshot-v1-8k")

        # Graphiti 内部各处默认会读 OPENAI_API_KEY 环境变量，确保它存在
        if kimi_key and not os.environ.get("OPENAI_API_KEY"):
            os.environ["OPENAI_API_KEY"] = kimi_key

        # LLM：Kimi（OpenAI 兼容，仅 chat completions，无 embedding 接口）
        llm_client = OpenAIClient(
            config=LLMConfig(
                api_key=kimi_key,
                base_url="https://api.moonshot.cn/v1",
                model=kimi_model,
            )
        )

        # Embedder：本地实现（Kimi 不开放 /v1/embeddings）
        embedder = SentenceTransformerEmbedder(
            model_name=getattr(settings, "EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
        )

        neo4j_url = f"bolt://{settings.NEO4J_HOST}:{settings.NEO4J_PORT}"

        # Graphiti 新版用 uri/user/password 直接构造
        _graphiti_instance = Graphiti(
            uri=neo4j_url,
            user=settings.NEO4J_USER,
            password=settings.NEO4J_PASSWORD or "",
            llm_client=llm_client,
            embedder=embedder,
        )
        # 必须 await 异步索引初始化（Graphiti 要求）
        await _graphiti_instance.build_indices_and_constraints()
        _graphiti_ready = True
        logger.info("Graphiti initialized: Kimi LLM + local embedder + Neo4j")
    except Exception as e:
        logger.warning(f"Graphiti init skipped (Neo4j fallback active): {e}")
        _graphiti_instance = None
    return _graphiti_instance


# ─── Models ──────────────────────────────────────────────────────────────────

class GraphitiSearchRequest(BaseModel):
    query: str
    num_results: int = 10
    node_types: Optional[List[str]] = None


class AddEpisodeRequest(BaseModel):
    name: str
    content: str
    source_type: str = "text"
    episode_type: str = "curriculum"


# ─── Neo4j helper ────────────────────────────────────────────────────────────

async def _neo4j(cypher: str, params: dict = None) -> List[Dict]:
    try:
        driver = await neo4j_client.connect()
        async with driver.session() as s:
            result = await s.run(cypher, **(params or {}))
            return await result.data()
    except Exception as e:
        logger.error(f"Neo4j query failed: {e}")
        return []


def _node_to_dict(n) -> dict:
    if n is None:
        return {}
    d = dict(n)
    return {
        "id": d.get("id", ""),
        "label": d.get("name", d.get("id", "")),
        "group": d.get("node_type", "KnowledgePoint"),
        "title": d.get("description", d.get("name", ""))[:300] if d.get("description") or d.get("name") else "",
        "properties": {k: v for k, v in d.items() if k not in ("id", "name", "node_type")},
    }


# ─── Routes ──────────────────────────────────────────────────────────────────

@router.get("/status")
async def graphiti_status():
    """Graphiti + Neo4j health check and graph statistics"""
    # 触发懒初始化（幂等，已初始化则立即返回）
    await get_graphiti()

    node_rows = await _neo4j(
        "MATCH (n) RETURN labels(n)[0] AS type, count(n) AS cnt ORDER BY cnt DESC"
    )
    edge_rows = await _neo4j(
        "MATCH ()-[r]->() RETURN type(r) AS type, count(r) AS cnt ORDER BY cnt DESC"
    )
    return ResponseModel(code=200, message="success", data={
        "neo4j": {
            "connected": True,
            "total_nodes": sum(r.get("cnt", 0) for r in node_rows),
            "total_edges": sum(r.get("cnt", 0) for r in edge_rows),
            "node_types": {r["type"]: r["cnt"] for r in node_rows if r.get("type")},
            "edge_types": {r["type"]: r["cnt"] for r in edge_rows if r.get("type")},
        },
        "graphiti": {
            "ready": _graphiti_instance is not None,
            "engine": "graphiti-core (getzep/graphiti)",
            "llm": "Kimi (moonshot-v1-8k)",
            "backend": "neo4j",
        },
    })


@router.get("/graph/full")
async def get_full_graph(
    node_type: Optional[str] = Query(None, description="Filter by: Course|Chapter|Section|KnowledgePoint"),
    edge_type: Optional[str] = Query(None, description="Filter by: CONTAINS|PREREQUISITE|NEXT"),
    limit: int = Query(504, ge=1, le=600),
):
    """
    Return full graph data for knowledge map workspace (vis-network / cytoscape compatible).
    Default returns all 504 nodes + 529 edges of the K2-18 Java curriculum graph.
    """
    if node_type:
        node_q = f"MATCH (n:{node_type}) RETURN n LIMIT $lim"
        if edge_type:
            edge_q = f"MATCH (a:{node_type})-[r:{edge_type}]->(b:{node_type}) RETURN a.id AS from_id, b.id AS to_id, type(r) AS rtype LIMIT $lim"
        else:
            edge_q = f"MATCH (a:{node_type})-[r]->(b) RETURN a.id AS from_id, b.id AS to_id, type(r) AS rtype LIMIT $lim"
    else:
        node_q = "MATCH (n) WHERE NOT n:Episode RETURN n LIMIT $lim"
        if edge_type:
            edge_q = f"MATCH (a)-[r:{edge_type}]->(b) RETURN a.id AS from_id, b.id AS to_id, type(r) AS rtype LIMIT $lim"
        else:
            edge_q = "MATCH (a)-[r]->(b) WHERE NOT a:Episode AND NOT b:Episode RETURN a.id AS from_id, b.id AS to_id, type(r) AS rtype LIMIT $lim"

    node_rows = await _neo4j(node_q, {"lim": limit})
    edge_rows = await _neo4j(edge_q, {"lim": limit * 4})

    nodes_out = [_node_to_dict(r.get("n")) for r in node_rows if r.get("n")]
    edges_out = [
        {"from": r["from_id"], "to": r["to_id"], "label": r.get("rtype", ""), "type": r.get("rtype", "RELATION")}
        for r in edge_rows if r.get("from_id") and r.get("to_id")
    ]

    # Node type counts
    type_counts: Dict[str, int] = {}
    for n in nodes_out:
        t = n.get("group", "Unknown")
        type_counts[t] = type_counts.get(t, 0) + 1

    return ResponseModel(code=200, message="success", data={
        "nodes": nodes_out,
        "edges": edges_out,
        "stats": {
            "total_nodes": len(nodes_out),
            "total_edges": len(edges_out),
            "node_types": type_counts,
        },
    })


@router.get("/graph/subgraph")
async def get_subgraph(
    center_id: str = Query(..., description="Center node id"),
    depth: int = Query(2, ge=1, le=4),
    limit: int = Query(100),
):
    """Get ego-centric subgraph around a node"""
    rows = await _neo4j(
        f"""
        MATCH (start {{id: $cid}})
        CALL apoc.path.subgraphAll(start, {{maxLevel: {depth}, limit: {limit}}})
        YIELD nodes, relationships
        RETURN nodes, relationships
        """,
        {"cid": center_id},
    )

    # Fallback without APOC
    if not rows:
        rows = await _neo4j(
            f"""
            MATCH (start {{id: $cid}})
            MATCH path = (start)-[*1..{depth}]-(neighbor)
            WITH nodes(path) AS ns, relationships(path) AS rs
            UNWIND ns AS n UNWIND rs AS r
            RETURN collect(DISTINCT {{id: n.id, name: n.name, node_type: n.node_type}}) AS all_nodes,
                   collect(DISTINCT {{f: startNode(r).id, t: endNode(r).id, rtype: type(r)}}) AS all_rels
            LIMIT 1
            """,
            {"cid": center_id},
        )
        nodes_out, edges_out = [], []
        for row in rows:
            for n in (row.get("all_nodes") or []):
                if n and n.get("id"):
                    nodes_out.append({
                        "id": n["id"], "label": n.get("name", n["id"]),
                        "group": n.get("node_type", "KnowledgePoint"), "title": n.get("name", ""),
                    })
            for e in (row.get("all_rels") or []):
                if e and e.get("f") and e.get("t"):
                    edges_out.append({"from": e["f"], "to": e["t"], "label": e.get("rtype", ""), "type": e.get("rtype", "")})
    else:
        nodes_out = [_node_to_dict(n) for n in (rows[0].get("nodes") or [])]
        edges_out = [
            {"from": r.start_node.get("id", ""), "to": r.end_node.get("id", ""), "label": r.type, "type": r.type}
            for r in (rows[0].get("relationships") or [])
        ]

    return ResponseModel(code=200, message="success", data={
        "nodes": nodes_out,
        "edges": edges_out,
        "center_id": center_id,
    })


@router.get("/node/{node_id}")
async def get_node_detail(node_id: str):
    """Get node detail + all neighbors"""
    rows = await _neo4j("MATCH (n {id: $id}) RETURN n", {"id": node_id})
    if not rows or not rows[0].get("n"):
        raise HTTPException(status_code=404, detail="Node not found")

    node = dict(rows[0]["n"])

    neighbor_rows = await _neo4j(
        """
        MATCH (n {id: $id})-[r]-(m)
        RETURN m, type(r) AS rtype,
               startNode(r).id AS from_id, endNode(r).id AS to_id
        LIMIT 50
        """,
        {"id": node_id},
    )

    neighbors = []
    for row in neighbor_rows:
        m = row.get("m")
        if m:
            neighbors.append({
                "node": {"id": m.get("id"), "name": m.get("name"), "type": m.get("node_type")},
                "relation": row.get("rtype"),
                "direction": "out" if row.get("from_id") == node_id else "in",
            })

    return ResponseModel(code=200, message="success", data={"node": node, "neighbors": neighbors})


@router.post("/search")
async def hybrid_search(req: GraphitiSearchRequest):
    """
    Hybrid search: Neo4j keyword + optional Graphiti semantic search.
    Neo4j always runs; Graphiti enriches results if initialized.
    """
    # Neo4j keyword search
    cypher = """
    MATCH (n)
    WHERE NOT n:Episode
      AND (n.name CONTAINS $q OR n.id CONTAINS $q
           OR (n.description IS NOT NULL AND n.description CONTAINS $q))
    RETURN n LIMIT $lim
    """
    rows = await _neo4j(cypher, {"q": req.query, "lim": req.num_results})

    results = []
    for row in rows:
        n = row.get("n", {})
        if n:
            results.append({
                "id": n.get("id"),
                "name": n.get("name"),
                "type": n.get("node_type"),
                "score": 1.0,
                "source": "neo4j",
                "excerpt": (n.get("description") or n.get("name") or "")[:200],
            })

    # Graphiti semantic enrichment
    graphiti = _graphiti_instance
    if graphiti and _graphiti_ready:
        try:
            g_results = await graphiti.search(req.query, num_results=req.num_results)
            for gr in g_results:
                results.append({
                    "id": str(getattr(gr, "uuid", "")),
                    "name": getattr(gr, "name", req.query),
                    "type": "Episode",
                    "score": getattr(gr, "score", 0.8),
                    "source": "graphiti",
                    "excerpt": getattr(gr, "fact", "")[:200],
                })
        except Exception as e:
            logger.warning(f"Graphiti search skipped: {e}")

    return ResponseModel(code=200, message="success", data={
        "results": results,
        "query": req.query,
        "total": len(results),
        "graphiti_used": bool(graphiti and _graphiti_ready),
    })


@router.post("/episode")
async def add_episode(req: AddEpisodeRequest, background_tasks: BackgroundTasks):
    """
    Add a temporal learning episode to the knowledge graph.
    Stores in Neo4j immediately; Graphiti ingests in background for semantic indexing.
    """
    from datetime import datetime, timezone

    ep_id = str(uuid.uuid4())
    ts = datetime.now(timezone.utc).isoformat()

    await _neo4j(
        """
        CREATE (e:Episode {
            id: $id, name: $name, content: $content,
            episode_type: $etype, timestamp: $ts, source: $src
        })
        """,
        {"id": ep_id, "name": req.name, "content": req.content,
         "etype": req.episode_type, "ts": ts, "src": req.source_type},
    )

    graphiti = _graphiti_instance
    if graphiti and _graphiti_ready:
        async def _ingest():
            try:
                from graphiti_core.nodes import EpisodeType
                await graphiti.add_episode(
                    name=req.name,
                    episode_body=req.content,
                    source_description=req.source_type,
                    episode_type=EpisodeType.text,
                )
            except Exception as e:
                logger.error(f"Graphiti episode ingest error: {e}")
        background_tasks.add_task(_ingest)

    return ResponseModel(code=200, message="Episode added", data={
        "id": ep_id, "name": req.name, "timestamp": ts,
        "graphiti_queued": bool(graphiti and _graphiti_ready),
    })


@router.get("/path")
async def find_learning_path(
    from_id: str = Query(...),
    to_id: str = Query(...),
    max_depth: int = Query(6, ge=2, le=10),
):
    """Find shortest learning path between two knowledge nodes"""
    rows = await _neo4j(
        f"""
        MATCH (a {{id: $from_id}}), (b {{id: $to_id}})
        MATCH path = shortestPath((a)-[*1..{max_depth}]->(b))
        RETURN [n IN nodes(path) | {{id: n.id, name: n.name, type: n.node_type}}] AS path_nodes,
               length(path) AS path_len
        LIMIT 3
        """,
        {"from_id": from_id, "to_id": to_id},
    )

    if not rows:
        return ResponseModel(code=200, message="No path found", data={"paths": [], "found": False})

    paths = [{"nodes": r["path_nodes"], "length": r["path_len"]} for r in rows]
    return ResponseModel(code=200, message="success", data={"paths": paths, "found": True})


@router.get("/community")
async def get_knowledge_communities():
    """Get knowledge communities grouped by chapter"""
    rows = await _neo4j("""
    MATCH (ch:Chapter)
    OPTIONAL MATCH (ch)-[:CONTAINS]->(sec:Section)-[:CONTAINS]->(kp:KnowledgePoint)
    RETURN ch.id AS chapter_id, ch.name AS chapter,
           collect(DISTINCT kp.name)[..8] AS sample_kps,
           count(DISTINCT kp) AS kp_count
    ORDER BY kp_count DESC
    """)

    communities = [
        {
            "id": row.get("chapter_id", f"c{i}"),
            "label": row.get("chapter", f"Chapter {i}"),
            "size": row.get("kp_count", 0),
            "sample_members": row.get("sample_kps", []),
        }
        for i, row in enumerate(rows)
    ]

    return ResponseModel(code=200, message="success", data={"communities": communities, "total": len(communities)})
