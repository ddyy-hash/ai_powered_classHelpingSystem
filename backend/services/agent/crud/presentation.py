from __future__ import annotations

import re
from typing import Any, Dict


_CORRUPTED_TEXT_PATTERN = re.compile(r"\?{2,}|\ufffd")
_SUFFIX_PATTERN = re.compile(r"-([a-z0-9]{6,})$", re.IGNORECASE)

_TYPE_LABELS = {
    "tutor": "答疑Agent",
    "grader": "批改Agent",
    "planner": "规划Agent",
    "explorer": "Explorer Agent",
}

_TYPE_PROMPTS = {
    "tutor": "你是一个课程答疑 Agent，负责提供清晰、准确、友好的学习支持。",
    "grader": "你是一个作业批改 Agent，负责给出准确、可执行的批改反馈。",
    "planner": "你是一个任务规划 Agent，负责拆解目标并生成可执行步骤。",
    "explorer": "You are an explorer agent that searches and explains available context.",
}


def _looks_corrupted(value: Any) -> bool:
    return isinstance(value, str) and bool(_CORRUPTED_TEXT_PATTERN.search(value))


def _build_agent_name(agent_type: str, raw_name: str) -> str:
    label = _TYPE_LABELS.get(agent_type, "课程Agent")
    suffix_match = _SUFFIX_PATTERN.search(raw_name or "")
    if suffix_match:
        return f"{label}-{suffix_match.group(1)}"
    return label


def normalize_agent_record(record: Dict[str, Any]) -> Dict[str, Any]:
    normalized = dict(record)
    agent_type = str(normalized.get("agent_type") or normalized.get("type") or "tutor").strip().lower()
    raw_name = str(normalized.get("name") or "").strip()
    raw_prompt = str(normalized.get("prompt") or "").strip()

    if _looks_corrupted(raw_name) or not raw_name:
        normalized["name"] = _build_agent_name(agent_type, raw_name)

    if _looks_corrupted(raw_prompt) or not raw_prompt:
        normalized["prompt"] = _TYPE_PROMPTS.get(agent_type, "你是一个课程 Agent。")

    return normalized
