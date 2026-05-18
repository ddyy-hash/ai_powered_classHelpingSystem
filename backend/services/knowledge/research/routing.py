from __future__ import annotations

from typing import Iterable

from services.knowledge.research.config import (
    ResearchRetrievalConfig,
    ResearchRouteConfig,
    load_research_retrieval_config,
)


GLOBAL_HINTS: tuple[str, ...] = (
    "总结",
    "整体",
    "全章",
    "知识结构",
    "共性",
    "趋势",
    "概览",
    "overview",
    "summary",
)

PRECISE_HINTS: tuple[str, ...] = (
    "区别",
    "对比",
    "差异",
    "compare",
    "comparison",
    "vs",
    "versus",
)

MULTIMODAL_HINTS: tuple[str, ...] = (
    "图片",
    "图像",
    "拍照",
    "试卷",
    "pdf",
    "批改",
    "作业图片",
    "report scan",
)


def _contains_any(query: str, hints: Iterable[str]) -> bool:
    query_lower = query.lower()
    return any(hint.lower() in query_lower for hint in hints)


def select_research_route(
    query: str,
    *,
    has_image: bool = False,
    config: ResearchRetrievalConfig | None = None,
) -> ResearchRouteConfig:
    effective_config = config or load_research_retrieval_config()

    if has_image or _contains_any(query, MULTIMODAL_HINTS):
        return effective_config.routes["multimodal"]

    if _contains_any(query, GLOBAL_HINTS):
        return effective_config.routes["global"]

    if _contains_any(query, PRECISE_HINTS):
        return effective_config.routes["precise"]

    return effective_config.routes["fast"]
