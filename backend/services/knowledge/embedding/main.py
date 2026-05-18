"""向量化嵌入服务 (EMBEDDING-SERVICE) - 真实sentence-transformers集成"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
from datetime import datetime
import hashlib
import json
import numpy as np
from common.core.config import settings
from common.core.model_hub import prepare_model_hub_env
from services.knowledge.runtime_registry import build_runtime_registry, utcnow_iso
from services.knowledge.embedding.research_profile import resolve_embedding_request_profile
from services.knowledge.research.config import load_research_retrieval_config

router = APIRouter(prefix="/knowledge/embedding", tags=["Embedding Service"])

# 全局embedding模型
embedding_model = None
model_loaded = False
embedding_model_name = None
embedding_models: Dict[str, Any] = {}
embedding_model_devices: Dict[str, str] = {}
embedding_last_preload_at = None
embedding_last_error = None
embedding_last_requested_device = None
embedding_last_fallback_reason = None

# 嵌入缓存
embedding_cache: Dict[str, List[float]] = {}


class EmbeddingRequest(BaseModel):
    """嵌入请求"""
    texts: List[str]
    batch_size: Optional[int] = None
    normalize: bool = True


class EmbeddingResponse(BaseModel):
    """嵌入响应"""
    embeddings: List[List[float]]
    model: str
    dimension: int
    batch_size: int
    processing_time: float


class ResearchEmbeddingRequest(EmbeddingRequest):
    query: str
    has_image: bool = False


def resolve_research_embedding_runtime(query: str, has_image: bool = False) -> Dict[str, Any]:
    return resolve_embedding_request_profile(query, has_image=has_image)


def resolve_research_device(preferred_device: Optional[str] = None) -> str:
    candidate = (preferred_device or getattr(settings, "RESEARCH_DEVICE_HINT", "cuda") or "cuda").lower()
    if candidate != "cuda":
        return candidate
    try:
        import torch

        return "cuda" if torch.cuda.is_available() else "cpu"
    except Exception:
        return "cpu"


async def prepare_research_embedding_runtime(query: str, has_image: bool = False) -> Dict[str, Any]:
    runtime = resolve_research_embedding_runtime(query, has_image=has_image)
    preferred_device = resolve_research_device(runtime["device_hint"])
    actual_runtime = {
        **runtime,
        "requested_device": preferred_device,
        "actual_device": preferred_device,
        "fallback_reason": None,
        "using_mock": False,
    }

    if runtime["model_name"] in embedding_models:
        actual_runtime["actual_device"] = embedding_model_devices.get(runtime["model_name"], preferred_device)
        return actual_runtime

    loaded = await _load_embedding_model_async(runtime["model_name"], preferred_device)
    if loaded:
        actual_runtime["actual_device"] = embedding_model_devices.get(runtime["model_name"], preferred_device)
        return actual_runtime

    if preferred_device == "cuda":
        cpu_loaded = await _load_embedding_model_async(runtime["model_name"], "cpu")
        if cpu_loaded:
            actual_runtime["actual_device"] = "cpu"
            actual_runtime["fallback_reason"] = "cuda_load_failed"
            return actual_runtime

    actual_runtime["using_mock"] = True
    actual_runtime["fallback_reason"] = "model_load_failed"
    actual_runtime["actual_device"] = "mock"
    return actual_runtime


def list_research_embedding_models(include_default: bool = True) -> List[str]:
    config = load_research_retrieval_config()
    models = []
    if include_default:
        models.append(settings.EMBEDDING_MODEL)
    models.extend(route.embedding_model for route in config.routes.values() if route.embedding_model)

    unique_models = []
    seen = set()
    for model_name in models:
        if model_name and model_name not in seen:
            seen.add(model_name)
            unique_models.append(model_name)
    return unique_models


async def preload_research_embedding_models(include_default: bool = True, device: Optional[str] = None) -> Dict[str, Any]:
    global embedding_last_preload_at, embedding_last_error, embedding_last_requested_device, embedding_last_fallback_reason
    loaded_models = []
    failed_models = {}
    target_device = resolve_research_device(device)
    embedding_last_requested_device = target_device

    for model_name in list_research_embedding_models(include_default=include_default):
        ok = await _load_embedding_model_async(model_name=model_name, device=target_device)
        if ok:
            loaded_models.append(model_name)
        else:
            failed_models[model_name] = "load_failed"

    embedding_last_preload_at = utcnow_iso()
    embedding_last_error = ", ".join(f"{name}:{reason}" for name, reason in failed_models.items()) or None
    embedding_last_fallback_reason = "model_load_failed" if failed_models else None
    return {
        "loaded_models": loaded_models,
        "failed_models": failed_models,
    }


def get_embedding_registry_status() -> Dict[str, Any]:
    loaded_models = sorted(embedding_models.keys())
    recommended_model = getattr(settings, "RESEARCH_EMBEDDING_MODEL", "BAAI/bge-m3")
    actual_model = embedding_model_name or (loaded_models[0] if loaded_models else None)
    actual_device = (
        embedding_model_devices.get(actual_model, embedding_last_requested_device or settings.EMBEDDING_DEVICE)
        if actual_model
        else "offline"
    )
    return build_runtime_registry(
        recommended_model=recommended_model,
        actual_model=actual_model,
        requested_device=embedding_last_requested_device or getattr(settings, "RESEARCH_DEVICE_HINT", settings.EMBEDDING_DEVICE),
        actual_device=actual_device,
        initialized=model_loaded,
        loaded_models=loaded_models,
        fallback_reason=embedding_last_fallback_reason,
        last_preload_at=embedding_last_preload_at,
        last_error=embedding_last_error,
        engine="sentence_transformers",
        capabilities=["encode", "batch_encode"],
        extras={"device_map": {name: embedding_model_devices.get(name, "unknown") for name in loaded_models}},
    )


def load_embedding_model(model_name: Optional[str] = None, device: Optional[str] = None):
    """加载embedding模型"""
    global embedding_model, model_loaded, embedding_model_name

    target_model = model_name or settings.EMBEDDING_MODEL
    target_device = device or settings.EMBEDDING_DEVICE

    if target_model in embedding_models:
        embedding_model = embedding_models[target_model]
        embedding_model_name = target_model
        model_loaded = True
        return True

    try:
        prepare_model_hub_env()
        from sentence_transformers import SentenceTransformer
        loaded_model = SentenceTransformer(
            target_model,
            device=target_device
        )
        embedding_models[target_model] = loaded_model
        embedding_model_devices[target_model] = target_device
        embedding_model = loaded_model
        embedding_model_name = target_model
        model_loaded = True
        print(f"成功加载embedding模型: {target_model}")
        return True
    except ImportError:
        print("sentence-transformers未安装，使用模拟embedding")
        return False
    except Exception as e:
        print(f"加载embedding模型失败: {e}")
        return False


async def _load_embedding_model_async(model_name: Optional[str] = None, device: Optional[str] = None):
    """异步加载embedding模型（在线程池中执行，避免阻塞事件循环）"""
    import asyncio
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, lambda: load_embedding_model(model_name=model_name, device=device))


def get_embedding_cache_key(text: str) -> str:
    """获取embedding缓存key"""
    return hashlib.md5(text.encode()).hexdigest()


def get_cached_embedding(text: str) -> Optional[List[float]]:
    """从缓存获取embedding"""
    cache_key = get_embedding_cache_key(text)
    return embedding_cache.get(cache_key)


def cache_embedding(text: str, embedding: List[float]):
    """缓存embedding"""
    if len(embedding_cache) < 100000:  # 限制缓存大小
        cache_key = get_embedding_cache_key(text)
        embedding_cache[cache_key] = embedding


def generate_mock_embedding(text: str, dimension: int = 384) -> List[float]:
    """生成模拟embedding（当模型不可用时）"""
    # 使用文本的hash作为随机种子，保证相同文本生成相同向量
    hash_val = int(hashlib.md5(text.encode()).hexdigest(), 16)
    np.random.seed(hash_val % (2**32))
    return np.random.randn(dimension).tolist()


async def generate_embeddings(
    texts: List[str], 
    batch_size: int = None,
    normalize: bool = True,
    model_name: Optional[str] = None,
    device: Optional[str] = None,
    dimension: Optional[int] = None,
) -> List[List[float]]:
    """
    生成文本嵌入向量
    
    Args:
        texts: 文本列表
        batch_size: 批处理大小
        normalize: 是否归一化
    
    Returns:
        嵌入向量列表
    """
    global embedding_model, model_loaded
    
    batch_size = batch_size or settings.EMBEDDING_BATCH_SIZE
    requested_dimension = dimension or settings.EMBEDDING_DIMENSION
    requested_model_name = model_name or settings.EMBEDDING_MODEL
    requested_device = device or settings.EMBEDDING_DEVICE
    
    # 尝试加载模型
    if requested_model_name not in embedding_models:
        await _load_embedding_model_async(requested_model_name, requested_device)

    embeddings = []

    active_model = embedding_models.get(requested_model_name, embedding_model)
    if active_model is not None:
        # 使用真实模型（在线程池中执行，避免阻塞事件循环）
        for i in range(0, len(texts), batch_size):
            batch = texts[i:i + batch_size]
            loop = asyncio.get_running_loop()
            batch_embeddings = await loop.run_in_executor(
                None,
                lambda b=batch: active_model.encode(
                    b,
                    normalize_embeddings=normalize,
                    show_progress_bar=False
                )
            )
            embeddings.extend(batch_embeddings.tolist())
    else:
        # 使用模拟embedding
        for text in texts:
            # 检查缓存
            cached = get_cached_embedding(text)
            if cached is not None:
                embeddings.append(cached)
            else:
                emb = generate_mock_embedding(text, requested_dimension)
                if normalize:
                    emb = normalize_vector(emb)
                embeddings.append(emb)
                cache_embedding(text, emb)
    
    return embeddings


async def generate_research_embeddings(request: ResearchEmbeddingRequest) -> Dict[str, Any]:
    runtime = await prepare_research_embedding_runtime(request.query, has_image=request.has_image)
    embeddings = await generate_embeddings(
        request.texts,
        batch_size=request.batch_size or runtime["batch_size"],
        normalize=request.normalize,
        model_name=runtime["model_name"],
        device=runtime["actual_device"] if runtime["actual_device"] != "mock" else settings.EMBEDDING_DEVICE,
        dimension=runtime["dimension"],
    )
    return {
        "runtime": runtime,
        "embeddings": embeddings,
    }


def normalize_vector(vec: List[float]) -> List[float]:
    """L2归一化"""
    arr = np.array(vec)
    norm = np.linalg.norm(arr)
    if norm > 0:
        arr = arr / norm
    return arr.tolist()


def cosine_similarity(vec1: List[float], vec2: List[float]) -> float:
    """计算余弦相似度"""
    v1 = np.array(vec1)
    v2 = np.array(vec2)
    return float(np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2) + 1e-8))


@router.post("/encode", response_model=EmbeddingResponse)
async def encode_texts(request: EmbeddingRequest):
    """
    批量生成文本嵌入
    
    使用 sentence-transformers/all-MiniLM-L6-v2 模型
    输出384维向量
    """
    start_time = datetime.now()
    
    # 生成embeddings
    embeddings = await generate_embeddings(
        request.texts,
        batch_size=request.batch_size,
        normalize=request.normalize
    )
    
    processing_time = (datetime.now() - start_time).total_seconds()
    
    return EmbeddingResponse(
        embeddings=embeddings,
        model=embedding_model_name or (settings.EMBEDDING_MODEL if model_loaded else "mock"),
        dimension=settings.EMBEDDING_DIMENSION,
        batch_size=request.batch_size or settings.EMBEDDING_BATCH_SIZE,
        processing_time=processing_time
    )


@router.post("/encode/research")
async def encode_texts_research(request: ResearchEmbeddingRequest):
    """研究级嵌入入口：按 query 选择运行时画像"""
    start_time = datetime.now()
    result = await generate_research_embeddings(request)
    processing_time = (datetime.now() - start_time).total_seconds()
    runtime = result["runtime"]

    return {
        "code": 200,
        "message": "success",
        "data": {
            "embeddings": result["embeddings"],
            "runtime": runtime,
            "actual_runtime": runtime,
            "model": runtime["model_name"],
            "dimension": runtime["dimension"],
            "batch_size": runtime["batch_size"],
            "processing_time": processing_time,
        },
    }


@router.post("/encode/single")
async def encode_single_text(text: str, normalize: bool = True):
    """单个文本嵌入"""
    embeddings = await generate_embeddings([text], normalize=normalize)
    
    return {
        "code": 200,
        "message": "success",
        "data": {
            "embedding": embeddings[0],
            "dimension": len(embeddings[0]),
            "cached": get_cached_embedding(text) is not None
        }
    }


@router.post("/similarity")
async def calculate_similarity(texts: List[str]):
    """计算文本间的相似度矩阵"""
    if len(texts) < 2:
        raise HTTPException(status_code=400, detail="需要至少2个文本")
    
    embeddings = await generate_embeddings(texts)
    
    # 计算相似度矩阵
    n = len(texts)
    similarity_matrix = np.zeros((n, n))
    
    for i in range(n):
        for j in range(n):
            similarity_matrix[i][j] = cosine_similarity(embeddings[i], embeddings[j])
    
    return {
        "code": 200,
        "message": "success",
        "data": {
            "texts": texts,
            "similarity_matrix": similarity_matrix.tolist(),
            "dimension": len(embeddings[0])
        }
    }


@router.get("/cache/stats")
async def get_cache_stats():
    """获取缓存统计"""
    return {
        "code": 200,
        "message": "success",
        "data": {
            "cache_size": len(embedding_cache),
            "max_size": 100000,
            "model_loaded": model_loaded,
            "model_name": settings.EMBEDDING_MODEL if model_loaded else None
        }
    }


@router.post("/cache/clear")
async def clear_cache():
    """清空缓存"""
    global embedding_cache
    embedding_cache.clear()
    return {
        "code": 200,
        "message": "缓存已清空",
        "data": {"cache_size": 0}
    }


@router.get("/model/info")
async def get_model_info(query: Optional[str] = None, has_image: bool = False):
    """获取模型信息"""
    runtime_profile = resolve_embedding_request_profile(query, has_image=has_image)
    return {
        "code": 200,
        "message": "success",
        "data": {
            "model_name": settings.EMBEDDING_MODEL,
            "dimension": settings.EMBEDDING_DIMENSION,
            "device": settings.EMBEDDING_DEVICE,
            "batch_size": settings.EMBEDDING_BATCH_SIZE,
            "loaded": model_loaded,
            "recommended_runtime": runtime_profile,
            "registry": get_embedding_registry_status(),
        }
    }


@router.get("/model/runtime")
async def get_runtime_profile(query: str, has_image: bool = False):
    """获取研究级嵌入运行时画像"""
    return {
        "code": 200,
        "message": "success",
        "data": resolve_embedding_request_profile(query, has_image=has_image),
    }


@router.get("/model/registry")
async def get_model_registry():
    """获取嵌入模型预热与注册状态"""
    return {
        "code": 200,
        "message": "success",
        "data": get_embedding_registry_status(),
    }


# @router.on_event("startup")
# async def startup_event():
#     """启动时预热模型"""
#     load_embedding_model()
#     # 预热
#     if model_loaded:
#         await generate_embeddings(["warmup"])
