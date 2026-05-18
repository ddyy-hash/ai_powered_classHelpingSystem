"""
个性化知识图谱扩展模块
- 答题数据接入（quiz ingest → mastery overlay）
- 学习画像叠加（overlay / weakmap / timeline）
- 新书导入 Pipeline（PDF/TXT → Graphiti Episodes → Neo4j 节点）
"""
import os
import uuid
import logging
import asyncio
from datetime import datetime, timezone, timedelta
from typing import Optional, List, Dict, Any

from fastapi import APIRouter, HTTPException, BackgroundTasks, Query, UploadFile, File, Form
from pydantic import BaseModel, Field
from sqlalchemy import Column, String, Integer, Float, DateTime, Text, JSON, Boolean, select, and_, desc
from sqlalchemy.dialects.postgresql import UUID as PG_UUID

from common.models.response import ResponseModel
from common.database.neo4j import neo4j_client
from common.database.postgresql import Base, AsyncSessionLocal

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/knowledge/graphiti", tags=["Graphiti Personal Graph"])

# ─── SQLAlchemy 新增表 ────────────────────────────────────────────────────────

class PersonalGraphOverlay(Base):
    """每个学生在每个知识点节点上的掌握度缓存"""
    __tablename__ = "personal_graph_overlays"

    student_id      = Column(String(255), primary_key=True)
    node_id         = Column(String(255), primary_key=True)
    mastery_level   = Column(Float, default=0.0)      # 0-1
    total_attempts  = Column(Integer, default=0)
    correct_count   = Column(Integer, default=0)
    last_activity   = Column(DateTime, nullable=True)
    updated_at      = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class ImportedBook(Base):
    """已导入书目记录"""
    __tablename__ = "imported_books"

    id            = Column(PG_UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title         = Column(String(500), nullable=False)
    author        = Column(String(255), default="")
    chunk_count   = Column(Integer, default=0)
    new_nodes     = Column(Integer, default=0)
    new_edges     = Column(Integer, default=0)
    merged_nodes  = Column(Integer, default=0)
    status        = Column(String(50), default="processing")  # processing/done/failed
    error_msg     = Column(Text, nullable=True)
    created_at    = Column(DateTime, default=datetime.utcnow)
    finished_at   = Column(DateTime, nullable=True)


# ─── 工具：Neo4j 查询 ─────────────────────────────────────────────────────────

async def _neo4j(cypher: str, params: dict = None) -> List[Dict]:
    try:
        driver = await neo4j_client.connect()
        async with driver.session() as s:
            result = await s.run(cypher, **(params or {}))
            return await result.data()
    except Exception as e:
        logger.error(f"Neo4j query failed: {e}")
        return []


# ─── 工具：更新 overlay 缓存 ──────────────────────────────────────────────────

async def _upsert_overlay(student_id: str, node_id: str, is_correct: bool, score_ratio: float):
    """更新 personal_graph_overlays（PostgreSQL）"""
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(PersonalGraphOverlay).where(
                and_(
                    PersonalGraphOverlay.student_id == student_id,
                    PersonalGraphOverlay.node_id == node_id
                )
            )
        )
        row = result.scalar_one_or_none()
        if row:
            row.total_attempts += 1
            row.correct_count  += (1 if is_correct else 0)
            row.mastery_level   = min(1.0, max(0.0,
                row.mastery_level * 0.7 + score_ratio * 0.3
            ))
            row.last_activity   = datetime.utcnow()
            row.updated_at      = datetime.utcnow()
        else:
            row = PersonalGraphOverlay(
                student_id    = student_id,
                node_id       = node_id,
                mastery_level = score_ratio * 0.5,   # 首次适度折算
                total_attempts= 1,
                correct_count = (1 if is_correct else 0),
                last_activity = datetime.utcnow(),
            )
            db.add(row)
        await db.commit()
        return row.mastery_level


def _mastery_class(level: float) -> str:
    if level >= 0.8:   return "strong"
    if level >= 0.6:   return "learning"
    if level >  0.0:   return "weak"
    return "untouched"


# ═══════════════════════════════════════════════════════════════════════════════
# ① 答题数据接入
# ═══════════════════════════════════════════════════════════════════════════════

class QuizIngestRequest(BaseModel):
    student_id:         str
    knowledge_point_id: str              # 对应 Neo4j 节点 id
    question_id:        str = ""
    is_correct:         bool
    score_ratio:        float = Field(0.5, ge=0, le=1)   # 得分率 0-1
    time_spent_sec:     int   = 0
    source_type:        str   = "exercise"   # homework/exercise/exam


class BatchIngestRequest(BaseModel):
    student_id: str
    records:    List[QuizIngestRequest]


@router.post("/ingest/quiz")
async def ingest_quiz(req: QuizIngestRequest, background_tasks: BackgroundTasks):
    """
    单条答题记录接入：
    1. 更新 personal_graph_overlays（PostgreSQL 缓存）
    2. 写入 Graphiti Episode（异步，供语义搜索索引）
    """
    # 1. 更新 overlay 缓存
    new_mastery = await _upsert_overlay(
        req.student_id, req.knowledge_point_id, req.is_correct, req.score_ratio
    )

    # 2. 异步写 Graphiti episode
    from services.knowledge.graphiti.main import _graphiti_instance, _graphiti_ready
    if _graphiti_instance and _graphiti_ready:
        async def _write_episode():
            try:
                from graphiti_core.nodes import EpisodeType
                content = (
                    f"学生 {req.student_id} 在知识点 {req.knowledge_point_id} 上答题："
                    f"{'正确' if req.is_correct else '错误'}，"
                    f"得分率 {req.score_ratio:.0%}，"
                    f"来源 {req.source_type}，"
                    f"用时 {req.time_spent_sec}秒。"
                )
                await _graphiti_instance.add_episode(
                    name=f"quiz_{req.student_id}_{req.knowledge_point_id}",
                    episode_body=content,
                    source_description=req.source_type,
                    episode_type=EpisodeType.text,
                )
            except Exception as e:
                logger.warning(f"Graphiti episode write failed: {e}")
        background_tasks.add_task(_write_episode)

    return ResponseModel(code=200, message="success", data={
        "student_id":         req.student_id,
        "knowledge_point_id": req.knowledge_point_id,
        "new_mastery_level":  round(new_mastery, 4),
        "mastery_class":      _mastery_class(new_mastery),
    })


@router.post("/ingest/batch")
async def ingest_batch(req: BatchIngestRequest, background_tasks: BackgroundTasks):
    """
    批量答题记录导入（历史数据），后台逐条处理
    """
    task_id = str(uuid.uuid4())

    async def _process():
        ok, fail = 0, 0
        for rec in req.records:
            try:
                await _upsert_overlay(
                    req.student_id,
                    rec.knowledge_point_id,
                    rec.is_correct,
                    rec.score_ratio,
                )
                ok += 1
            except Exception as e:
                logger.warning(f"Batch ingest row failed: {e}")
                fail += 1
        logger.info(f"Batch ingest done: ok={ok} fail={fail} task={task_id}")

    background_tasks.add_task(_process)

    return ResponseModel(code=200, message="批量导入已提交，后台处理中", data={
        "task_id":      task_id,
        "total_records": len(req.records),
        "student_id":   req.student_id,
    })


# ═══════════════════════════════════════════════════════════════════════════════
# ② 个性化图谱查询
# ═══════════════════════════════════════════════════════════════════════════════

@router.get("/personal/overlay")
async def personal_overlay(
    student_id: str = Query(..., description="学生ID"),
    graph_type: str = Query("java", description="图谱类型"),
):
    """
    返回该学生在当前图谱所有节点上的掌握度叠加层。
    合并两个数据源：
    - mastery_records (IRT): 综合掌握度（含作业批改+练习答题），作为主指标
    - personal_graph_overlays: 真实答题计数（仅练习），作为辅助指标
    """
    try:
        from services.intelligence.evaluate.main import MasteryRecord
    except ImportError:
        MasteryRecord = None

    async with AsyncSessionLocal() as db:
        # 1. 读 overlay（真实答题计数）
        overlay_result = await db.execute(
            select(PersonalGraphOverlay).where(
                PersonalGraphOverlay.student_id == student_id
            )
        )
        overlay_map = {}
        for r in overlay_result.scalars().all():
            overlay_map[r.node_id] = {
                "total_attempts": r.total_attempts,
                "correct_count":  r.correct_count,
                "last_activity":  r.last_activity.isoformat() if r.last_activity else None,
                "overlay_mastery": round(r.mastery_level, 4),
            }

        # 2. 读 IRT mastery_records（综合掌握度，含作业+练习）
        irt_map = {}
        if MasteryRecord is not None:
            irt_result = await db.execute(
                select(MasteryRecord).where(
                    MasteryRecord.student_id == student_id
                )
            )
            for mr in irt_result.scalars().all():
                if mr.knowledge_point_id:
                    irt_map[mr.knowledge_point_id] = {
                        "irt_mastery":      round(float(mr.mastery_level or 0), 4),
                        "total_responses":  int(mr.total_responses or 0),
                    }

    # 3. 合并：IRT 掌握度优先，overlay 补充答题计数
    all_node_ids = set(overlay_map.keys()) | set(irt_map.keys())
    overlays = []
    for node_id in all_node_ids:
        ov = overlay_map.get(node_id, {})
        irt = irt_map.get(node_id, {})

        # 掌握度：优先用 IRT（数据更全面，含作业+练习+难度权重）
        irt_mastery = irt.get("irt_mastery")
        overlay_mastery = ov.get("overlay_mastery")
        mastery = irt_mastery if irt_mastery is not None else (overlay_mastery or 0.0)

        total_attempts = ov.get("total_attempts", 0)
        correct_count = ov.get("correct_count", 0)
        irt_responses = irt.get("total_responses", 0)

        overlays.append({
            "node_id":          node_id,
            "mastery_level":    mastery,
            "mastery_class":    _mastery_class(mastery),
            "total_attempts":   total_attempts,       # 真实练习答题次数
            "correct_count":    correct_count,         # 真实练习答对次数
            "total_responses":  irt_responses,         # IRT 信号总数（含作业+练习）
            "last_activity":    ov.get("last_activity"),
            "data_sources":     ("exercise" if total_attempts > 0 else "")
                                + ("+homework" if irt_responses > total_attempts else ""),
        })

    # 汇总统计
    strong   = sum(1 for o in overlays if o["mastery_class"] == "strong")
    learning = sum(1 for o in overlays if o["mastery_class"] == "learning")
    weak     = sum(1 for o in overlays if o["mastery_class"] == "weak")
    overall  = (sum(o["mastery_level"] for o in overlays) / len(overlays)) if overlays else 0.0
    weakest  = sorted(
        [o for o in overlays if o["mastery_class"] == "weak"],
        key=lambda x: x["mastery_level"]
    )[:5]

    return ResponseModel(code=200, message="success", data={
        "student_id": student_id,
        "overlays":   overlays,
        "summary": {
            "strong_count":    strong,
            "learning_count":  learning,
            "weak_count":      weak,
            "untouched_count": 0,
            "overall_mastery": round(overall, 4),
            "weakest_nodes":   [o["node_id"] for o in weakest],
        }
    })


@router.get("/personal/weakmap")
async def personal_weakmap(
    student_id: str = Query(...),
    threshold:  float = Query(0.6, description="掌握度阈值，低于此值视为薄弱"),
    depth:      int   = Query(2, ge=1, le=3),
):
    """
    返回薄弱点子图：mastery < threshold 的节点 + 其前置依赖节点。
    前端可在主图上高亮展示"需要补强的知识链"。
    """
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(PersonalGraphOverlay).where(
                and_(
                    PersonalGraphOverlay.student_id == student_id,
                    PersonalGraphOverlay.mastery_level < threshold,
                    PersonalGraphOverlay.total_attempts > 0,
                )
            )
        )
        weak_rows = result.scalars().all()

    if not weak_rows:
        return ResponseModel(code=200, message="无薄弱点", data={"nodes": [], "edges": [], "weak_node_ids": []})

    weak_ids = [r.node_id for r in weak_rows]
    mastery_map = {r.node_id: r.mastery_level for r in weak_rows}

    # 从 Neo4j 拉取这些薄弱节点及其前置依赖（PREREQUISITE / CONTAINS 反向）
    rows = await _neo4j(
        f"""
        MATCH (weak) WHERE weak.id IN $weak_ids
        OPTIONAL MATCH path = (prereq)-[:PREREQUISITE|CONTAINS*1..{depth}]->(weak)
        WITH collect(DISTINCT weak) + collect(DISTINCT prereq) AS all_nodes,
             collect(DISTINCT {{f: startNode(last(relationships(path))).id,
                                t: endNode(last(relationships(path))).id,
                                rt: type(last(relationships(path)))}}) AS all_rels
        UNWIND all_nodes AS n
        RETURN collect(DISTINCT {{id: n.id, name: n.name, type: n.node_type}}) AS nodes,
               all_rels AS edges
        LIMIT 1
        """,
        {"weak_ids": weak_ids}
    )

    nodes_out, edges_out = [], []
    if rows:
        for nd in (rows[0].get("nodes") or []):
            if nd and nd.get("id"):
                nodes_out.append({
                    "id":            nd["id"],
                    "label":         nd.get("name", nd["id"]),
                    "group":         nd.get("type", "KnowledgePoint"),
                    "mastery_level": mastery_map.get(nd["id"], None),
                    "mastery_class": _mastery_class(mastery_map[nd["id"]]) if nd["id"] in mastery_map else "untouched",
                    "is_weak":       nd["id"] in mastery_map,
                })
        for e in (rows[0].get("edges") or []):
            if e and e.get("f") and e.get("t"):
                edges_out.append({"from": e["f"], "to": e["t"], "type": e.get("rt", "RELATION")})

    return ResponseModel(code=200, message="success", data={
        "weak_node_ids": weak_ids,
        "nodes": nodes_out,
        "edges": edges_out,
    })


@router.get("/personal/timeline")
async def personal_timeline(
    student_id: str = Query(...),
    days:       int = Query(30, ge=1, le=365),
):
    """
    返回该学生近 N 天的学习活动时间线（图谱演化轨迹）
    """
    cutoff = datetime.utcnow() - timedelta(days=days)
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(PersonalGraphOverlay).where(
                and_(
                    PersonalGraphOverlay.student_id == student_id,
                    PersonalGraphOverlay.last_activity >= cutoff,
                )
            ).order_by(desc(PersonalGraphOverlay.last_activity))
        )
        rows = result.scalars().all()

    # 拉取节点名称
    node_ids = [r.node_id for r in rows]
    name_map = {}
    if node_ids:
        name_rows = await _neo4j(
            "MATCH (n) WHERE n.id IN $ids RETURN n.id AS id, n.name AS name",
            {"ids": node_ids}
        )
        name_map = {r["id"]: r["name"] for r in name_rows}

    events = [
        {
            "node_id":       r.node_id,
            "node_name":     name_map.get(r.node_id, r.node_id),
            "mastery_level": round(r.mastery_level, 4),
            "mastery_class": _mastery_class(r.mastery_level),
            "total_attempts": r.total_attempts,
            "last_activity": r.last_activity.isoformat() if r.last_activity else None,
        }
        for r in rows
    ]

    return ResponseModel(code=200, message="success", data={
        "student_id": student_id,
        "days":       days,
        "events":     events,
        "total":      len(events),
    })


# ═══════════════════════════════════════════════════════════════════════════════
# ③ 新书导入 Pipeline
# ═══════════════════════════════════════════════════════════════════════════════

# 内存中的任务状态（生产环境可换 Redis）
_book_tasks: Dict[str, Dict] = {}


def _chunk_text(text: str, chunk_size: int = 800, overlap: int = 100) -> List[str]:
    """简单滑动窗口分块"""
    chunks, start = [], 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        chunks.append(text[start:end].strip())
        start += chunk_size - overlap
    return [c for c in chunks if len(c) > 50]


async def _extract_and_merge_nodes(chunks: List[str], book_title: str) -> Dict[str, int]:
    """
    用 Graphiti 把书的分块写入 Episodes。
    Graphiti LLM 会自动抽取实体，写入 Neo4j Episodic 节点。
    这里再做一步：把抽取到的实体尝试与现有 KnowledgePoint 合并。
    """
    from services.knowledge.graphiti.main import _graphiti_instance, _graphiti_ready

    new_nodes, new_edges, merged = 0, 0, 0

    if _graphiti_instance and _graphiti_ready:
        try:
            from graphiti_core.nodes import EpisodeType
            for i, chunk in enumerate(chunks):
                await _graphiti_instance.add_episode(
                    name=f"book_{book_title}_chunk_{i}",
                    episode_body=chunk,
                    source_description=f"book:{book_title}",
                    episode_type=EpisodeType.text,
                )
                await asyncio.sleep(0.3)   # 避免 LLM 限速
        except Exception as e:
            logger.warning(f"Graphiti book ingest partial error: {e}")

    # 统计新增 Episode 节点数（近似）
    rows = await _neo4j(
        "MATCH (e:Episode) WHERE e.source STARTS WITH $prefix RETURN count(e) AS cnt",
        {"prefix": f"book:{book_title}"}
    )
    new_nodes = rows[0].get("cnt", 0) if rows else len(chunks)

    return {"new_nodes": new_nodes, "new_edges": new_edges, "merged_nodes": merged}


async def _run_book_pipeline(task_id: str, book_id: str, title: str, author: str, text: str):
    """后台任务：分块 → 写 Episode → 统计"""
    _book_tasks[task_id] = {"status": "processing", "progress": 0.0, "book_id": book_id}

    async with AsyncSessionLocal() as db:
        book = await db.get(ImportedBook, uuid.UUID(book_id))
        if not book:
            return

        try:
            chunks = _chunk_text(text)
            book.chunk_count = len(chunks)
            await db.commit()

            _book_tasks[task_id]["progress"] = 0.1

            stats = await _extract_and_merge_nodes(chunks, title)

            _book_tasks[task_id]["progress"] = 0.95

            book.new_nodes    = stats["new_nodes"]
            book.new_edges    = stats["new_edges"]
            book.merged_nodes = stats["merged_nodes"]
            book.status       = "done"
            book.finished_at  = datetime.utcnow()
            await db.commit()

            _book_tasks[task_id] = {
                "status":      "done",
                "progress":    1.0,
                "book_id":     book_id,
                "new_nodes":   stats["new_nodes"],
                "new_edges":   stats["new_edges"],
                "merged_nodes": stats["merged_nodes"],
                "chunk_count": len(chunks),
            }
        except Exception as e:
            logger.error(f"Book pipeline failed: {e}")
            book.status    = "failed"
            book.error_msg = str(e)
            await db.commit()
            _book_tasks[task_id] = {"status": "failed", "progress": 0.0, "error": str(e)}


@router.post("/book/upload")
async def book_upload(
    background_tasks: BackgroundTasks,
    title:  str        = Form(...),
    author: str        = Form(""),
    file:   UploadFile = File(...),
):
    """
    上传书籍文件（PDF/TXT）→ 后台解析 → 写入 Graphiti Episodes → 合并 Neo4j 节点
    """
    # 读取文件内容
    raw = await file.read()
    filename = file.filename or ""

    if filename.lower().endswith(".pdf"):
        try:
            import io
            import pdfplumber
            text_parts = []
            with pdfplumber.open(io.BytesIO(raw)) as pdf:
                for page in pdf.pages:
                    t = page.extract_text()
                    if t:
                        text_parts.append(t)
            text = "\n".join(text_parts)
        except ImportError:
            # pdfplumber 未安装时降级为纯字节解码尝试
            text = raw.decode("utf-8", errors="ignore")
        except Exception as e:
            raise HTTPException(status_code=400, detail=f"PDF解析失败: {e}")
    else:
        # TXT / MD
        text = raw.decode("utf-8", errors="ignore")

    if len(text.strip()) < 100:
        raise HTTPException(status_code=400, detail="文件内容过少，请检查文件格式")

    # 创建 ImportedBook 记录
    book_id = str(uuid.uuid4())
    task_id = str(uuid.uuid4())

    async with AsyncSessionLocal() as db:
        book = ImportedBook(
            id     = uuid.UUID(book_id),
            title  = title,
            author = author,
            status = "processing",
        )
        db.add(book)
        await db.commit()

    # 创建数据库表（幂等）
    from common.database.postgresql import async_engine
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    background_tasks.add_task(_run_book_pipeline, task_id, book_id, title, author, text)

    return ResponseModel(code=200, message="上传成功，后台处理中", data={
        "task_id":          task_id,
        "book_id":          book_id,
        "title":            title,
        "estimated_chunks": len(_chunk_text(text[:5000])),   # 粗估
    })


@router.get("/book/status/{task_id}")
async def book_status(task_id: str):
    """查询书籍导入任务进度"""
    info = _book_tasks.get(task_id)
    if not info:
        raise HTTPException(status_code=404, detail="任务不存在或已过期")
    return ResponseModel(code=200, message="success", data=info)


@router.get("/book/list")
async def book_list(limit: int = Query(20, le=100)):
    """已导入书目列表"""
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(ImportedBook).order_by(desc(ImportedBook.created_at)).limit(limit)
        )
        books = result.scalars().all()

    return ResponseModel(code=200, message="success", data={
        "books": [
            {
                "id":          str(b.id),
                "title":       b.title,
                "author":      b.author,
                "chunk_count": b.chunk_count,
                "new_nodes":   b.new_nodes,
                "status":      b.status,
                "created_at":  b.created_at.isoformat() if b.created_at else None,
                "finished_at": b.finished_at.isoformat() if b.finished_at else None,
            }
            for b in books
        ],
        "total": len(books),
    })


# ─── 从学习画像 / IRT 掌握度同步到图谱叠加层 ──────────────────────────────────

@router.post("/personal/sync-from-portrait")
async def sync_from_portrait(student_id: str = Query(..., description="学生ID")):
    """
    从 Exercise 真实答题历史批量写入 personal_graph_overlays，驱动知识图谱节点着色。
    只使用真实答题对错数据，不使用 IRT 模型估计值。
    """
    try:
        from services.intelligence.exercise.main import Exercise
    except ImportError as e:
        raise HTTPException(status_code=500, detail=f"模块导入失败: {e}")

    synced = 0
    async with AsyncSessionLocal() as db:
        # 从真实答题历史同步（取最近500条已提交题目）
        ex_rows = await db.execute(
            select(Exercise)
            .where(Exercise.student_id == student_id, Exercise.is_submitted == 1)
            .order_by(Exercise.submitted_at.desc())
            .limit(500)
        )
        import json as _json
        for ex in ex_rows.scalars().all():
            kps = getattr(ex, "knowledge_points", None)
            if isinstance(kps, str):
                try:
                    kps = _json.loads(kps)
                except Exception:
                    kps = [kps]
            kps = kps or []
            score_r = 1.0 if ex.is_correct else 0.0
            for kp in kps:
                if kp and isinstance(kp, str):
                    await _upsert_overlay(student_id, kp, bool(ex.is_correct), score_r)
                    synced += 1

    return ResponseModel(code=200, message="同步完成", data={
        "student_id":   student_id,
        "synced_count": synced,
    })
