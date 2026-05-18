"""向量检索服务 - FAISS + PostgreSQL存储"""

import uuid
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import datetime
import hashlib
import random

router = APIRouter(prefix="/knowledge/vector", tags=["Vector Search"])

# SQLAlchemy
from sqlalchemy import Column, String, Integer, DateTime, Text, JSON
from sqlalchemy.dialects.postgresql import UUID
from common.database.postgresql import Base, AsyncSessionLocal
from common.core.config import settings


@router.get("/", response_model=dict)
async def get_vector_stats():
    """获取向量检索服务状态"""
    return {"code": 200, "message": "success", "data": {"status": "ok", "service": "vector search"}}


# 尝试导入FAISS
try:
    import faiss
    import numpy as np
    FAISS_AVAILABLE = True
except ImportError:
    FAISS_AVAILABLE = False
    np = None

# SQLAlchemy Model
class VectorDocument(Base):
    __tablename__ = "vector_documents"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    doc_id = Column(String(100), unique=True, index=True)
    content = Column(Text, nullable=False)
    doc_metadata = Column(JSON)
    vector_id = Column(Integer)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

# FAISS索引管理
vector_index = None
doc_id_mapping: Dict[int, str] = {}
dimension = 768

class Document(BaseModel):
    content: str
    metadata: Dict[str, Any] = {}

class SearchQuery(BaseModel):
    query: str
    top_k: int = 5

class AddDocument(BaseModel):
    documents: List[Document]

def get_embedding(text: str) -> List[float]:
    if not FAISS_AVAILABLE or np is None:
        seed = sum(ord(c) for c in text)
        random.seed(seed)
        return [random.random() for _ in range(dimension)]
    np.random.seed(sum(ord(c) for c in text))
    return np.random.rand(dimension).tolist()

def init_faiss_index():
    global vector_index
    if FAISS_AVAILABLE and vector_index is None:
        vector_index = faiss.IndexFlatL2(dimension)

async def add_documents_to_index(documents: List[Document]):
    global vector_index, doc_id_mapping
    if not FAISS_AVAILABLE or np is None:
        return
    init_faiss_index()
    embeddings = [get_embedding(doc.content) for doc in documents]
    if embeddings:
        embeddings_array = np.array(embeddings).astype("float32")
        vector_index.add(embeddings_array)
        start_idx = vector_index.ntotal - len(embeddings)
        for i, doc in enumerate(documents):
            doc_id = hashlib.md5(doc.content.encode()).hexdigest()[:16]
            doc_id_mapping[start_idx + i] = doc_id

async def search_index(query: str, top_k: int = 5) -> List[Dict]:
    global vector_index, doc_id_mapping
    if not FAISS_AVAILABLE or np is None or vector_index is None or vector_index.ntotal == 0:
        return []
    query_embedding = np.array([get_embedding(query)]).astype("float32")
    search_k = min(top_k, vector_index.ntotal)
    distances, indices = vector_index.search(query_embedding, search_k)
    results = []
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select
        for i, idx in enumerate(indices[0]):
            if idx >= 0 and idx in doc_id_mapping:
                doc_id = doc_id_mapping[idx]
                result = await session.execute(select(VectorDocument).where(VectorDocument.doc_id == doc_id))
                doc = result.scalar_one_or_none()
                if doc:
                    results.append({"doc_id": doc.doc_id, "content": doc.content, "score": float(1/(1+distances[0][i])), "metadata": doc.doc_metadata or {}})
    return results

@router.post("/documents", status_code=201)
async def add_documents(data: AddDocument):
    global vector_index, doc_id_mapping
    init_faiss_index()
    doc_ids = []
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select
        for doc in data.documents:
            doc_id = hashlib.md5(doc.content.encode()).hexdigest()[:16]
            result = await session.execute(select(VectorDocument).where(VectorDocument.doc_id == doc_id))
            if result.scalar_one_or_none():
                continue
            vector_doc = VectorDocument(doc_id=doc_id, content=doc.content, doc_metadata=doc.metadata, vector_id=vector_index.ntotal if vector_index else None)
            session.add(vector_doc)
            doc_ids.append(doc_id)
        await session.commit()
    await add_documents_to_index(data.documents)
    return {"code": 201, "message": f"成功添加 {len(doc_ids)} 个文档", "data": {"doc_ids": doc_ids, "total": len(doc_ids), "indexed": FAISS_AVAILABLE}}

@router.post("/search")
async def search_documents(query: SearchQuery):
    if FAISS_AVAILABLE and vector_index is not None and vector_index.ntotal > 0:
        results = await search_index(query.query, query.top_k)
        if results:
            return {"code": 200, "message": "success", "data": {"query": query.query, "results": results, "total": len(results), "search_method": "faiss"}}
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select
        result = await session.execute(select(VectorDocument).where(VectorDocument.content.ilike(f"%{query.query}%")).limit(query.top_k))
        docs = result.scalars().all()
        results = [{"doc_id": doc.doc_id, "content": doc.content, "score": 0.8, "metadata": doc.doc_metadata or {}} for doc in docs]
    return {"code": 200, "message": "success", "data": {"query": query.query, "results": results, "total": len(results), "search_method": "keyword"}}

@router.delete("/documents/{doc_id}")
async def delete_document(doc_id: str):
    async with AsyncSessionLocal() as session:
        from sqlalchemy import delete
        await session.execute(delete(VectorDocument).where(VectorDocument.doc_id == doc_id))
        await session.commit()
        return {"code": 200, "message": "文档删除成功"}


async def delete_vector_documents_by_filename(filename: str):
    """按文件名删除向量文档"""
    from sqlalchemy import delete, select
    async with AsyncSessionLocal() as session:
        # 查询匹配的文档
        result = await session.execute(select(VectorDocument).where(VectorDocument.doc_id.like(f"%{filename}%")))
        docs = result.scalars().all()
        doc_ids = [doc.doc_id for doc in docs]
        if doc_ids:
            await session.execute(delete(VectorDocument).where(VectorDocument.doc_id.in_(doc_ids)))
            await session.commit()
        return len(doc_ids)


@router.get("/documents")
async def list_documents(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100)):
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select, func
        count_result = await session.execute(select(func.count(VectorDocument.id)))
        total = count_result.scalar() or 0
        result = await session.execute(select(VectorDocument).order_by(VectorDocument.created_at.desc()).offset((page-1)*page_size).limit(page_size))
        docs = result.scalars().all()
        items = [{"doc_id": doc.doc_id, "content": doc.content[:200]+"..." if len(doc.content)>200 else doc.content, "metadata": doc.doc_metadata, "created_at": doc.created_at.isoformat() if doc.created_at else None} for doc in docs]
        return {"code": 200, "message": "success", "data": {"items": items, "total": total, "page": page, "page_size": page_size, "faiss_available": FAISS_AVAILABLE, "faiss_count": vector_index.ntotal if vector_index else 0}}

@router.get("/stats")
async def get_stats():
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select, func
        result = await session.execute(select(func.count(VectorDocument.id)))
        total_docs = result.scalar() or 0
    return {"code": 200, "message": "success", "data": {"total_documents": total_docs, "faiss_available": FAISS_AVAILABLE, "faiss_count": vector_index.ntotal if vector_index else 0, "dimension": dimension}}


@router.post("/rebuild-index")
async def rebuild_faiss_index():
    """重建 FAISS 索引，将所有数据库中的文档添加到索引"""
    global vector_index, doc_id_mapping

    if not FAISS_AVAILABLE:
        return {"code": 400, "message": "FAISS 不可用"}

    try:
        # 重新初始化索引
        vector_index = faiss.IndexFlatL2(dimension)
        doc_id_mapping = {}

        # 从数据库加载所有文档
        async with AsyncSessionLocal() as session:
            from sqlalchemy import select
            result = await session.execute(select(VectorDocument))
            all_docs = result.scalars().all()

        if not all_docs:
            return {"code": 200, "message": "没有文档需要索引", "data": {"indexed": 0}}

        # 批量添加文档
        docs_to_add = []
        for doc in all_docs:
            doc_id = doc.doc_id
            embedding = get_embedding(doc.content)
            docs_to_add.append({
                "embedding": embedding,
                "doc": doc
            })

        # 添加到 FAISS 索引
        if docs_to_add:
            embeddings_array = np.array([d["embedding"] for d in docs_to_add]).astype("float32")
            start_idx = vector_index.ntotal
            vector_index.add(embeddings_array)

            for i, doc_data in enumerate(docs_to_add):
                doc = doc_data["doc"]
                doc_id_mapping[start_idx + i] = doc.doc_id

        print(f"[Vector] FAISS 索引重建完成: {len(docs_to_add)} 个文档")

        return {
            "code": 200,
            "message": f"成功重建索引，添加了 {len(docs_to_add)} 个文档",
            "data": {
                "indexed": len(docs_to_add),
                "faiss_count": vector_index.ntotal
            }
        }
    except Exception as e:
        import traceback
        print(f"[Vector] 重建索引失败: {e}\n{traceback.format_exc()}")
        return {"code": 500, "message": f"重建索引失败: {str(e)}"}

@router.on_event("startup")
async def startup():
    init_faiss_index()
