from __future__ import annotations

import json
import os
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List


DEFAULT_MODEL_PATH = Path(__file__).resolve().parents[3] / "runtime" / "artifacts" / "teaching_loop_lite_rankers.json"


def get_lite_ranker_path(explicit_path: str | Path | None = None) -> Path:
    if explicit_path:
        candidate = Path(explicit_path)
        return candidate if candidate.is_absolute() else Path.cwd() / candidate
    env_path = (os.environ.get("TEACHING_LOOP_LITE_MODEL_PATH") or "").strip()
    if env_path:
        candidate = Path(env_path)
        return candidate if candidate.is_absolute() else Path.cwd() / candidate
    return DEFAULT_MODEL_PATH


def _safe_list(value: Any) -> List[Dict[str, Any]]:
    if isinstance(value, list):
        return [item for item in value if isinstance(item, dict)]
    return []


def train_lite_rankers(dataset: Dict[str, Any], output_path: str | Path | None = None) -> Dict[str, Any]:
    review_goldens = _safe_list(dataset.get("review_goldens"))
    exercise_acceptance = _safe_list(dataset.get("exercise_acceptance"))

    knowledge_counts: Counter[str] = Counter()
    source_counts: Counter[str] = Counter()
    bloom_preferences: defaultdict[str, Counter[str]] = defaultdict(Counter)
    difficulty_preferences: defaultdict[str, Counter[str]] = defaultdict(Counter)

    for item in review_goldens:
        tags = [str(tag) for tag in item.get("knowledge_tags", []) if tag]
        chain = _safe_list(item.get("evidence_chain"))
        for tag in tags:
            knowledge_counts[tag] += 1
        for evidence in chain:
            source = str(evidence.get("source") or "近期作业问题")
            source_counts[source] += 1
            knowledge_point = str(evidence.get("knowledge_point") or evidence.get("label") or "基础概念")
            bloom_preferences[knowledge_point]["apply"] += 1
            difficulty_preferences[knowledge_point]["medium"] += 1

    for item in exercise_acceptance:
        tags = [str(tag) for tag in item.get("knowledge_tags", []) if tag]
        expected_focus = str(item.get("expected_focus") or "基础概念")
        for tag in tags or [expected_focus]:
            knowledge_counts[tag] += 1
        bloom_preferences[expected_focus]["apply"] += 1
        difficulty_preferences[expected_focus]["medium"] += 1

    model = {
        "version": "phase1-lite-v1",
        "knowledge_priors": dict(knowledge_counts),
        "source_priors": dict(source_counts),
        "blueprint_preferences": {
            key: {
                "bloom": dict(counter),
                "difficulty": dict(difficulty_preferences[key]),
            }
            for key, counter in bloom_preferences.items()
        },
    }

    target = get_lite_ranker_path(output_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(model, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"model": model, "path": str(target)}


def load_lite_rankers(model_path: str | Path | None = None) -> Dict[str, Any]:
    path = get_lite_ranker_path(model_path)
    if not path.exists():
        return {"version": "phase1-lite-v1", "knowledge_priors": {}, "source_priors": {}, "blueprint_preferences": {}}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {"version": "phase1-lite-v1", "knowledge_priors": {}, "source_priors": {}, "blueprint_preferences": {}}


def _knowledge_prior(model: Dict[str, Any], knowledge_point: str) -> float:
    priors = model.get("knowledge_priors") or {}
    if not priors:
        return 0.15
    max_count = max(priors.values()) or 1
    return float(priors.get(knowledge_point, 0)) / float(max_count)


def apply_risk_priority(items: Iterable[Dict[str, Any]], model: Dict[str, Any] | None = None) -> List[Dict[str, Any]]:
    payload = list(items or [])
    scorer = model or load_lite_rankers()
    ranked: List[Dict[str, Any]] = []
    for item in payload:
        knowledge_point = str(item.get("knowledge_point") or "基础概念")
        prior = _knowledge_prior(scorer, knowledge_point)
        recurrence = min(float(item.get("issue_count", item.get("recurrence", 1))) / 5.0, 1.0)
        mastery_gap = float(item.get("mastery_gap", 0.3))
        recency = float(item.get("recency_factor", 0.5))
        priority_score = round(0.45 * mastery_gap + 0.25 * recurrence + 0.2 * recency + 0.1 * prior, 4)
        ranked.append({**item, "priority_score": priority_score})
    ranked.sort(key=lambda item: item.get("priority_score", 0), reverse=True)
    return ranked


def apply_blueprint_score(blueprint: Dict[str, Any], model: Dict[str, Any] | None = None) -> Dict[str, Any]:
    scorer = model or load_lite_rankers()
    knowledge_point = str(blueprint.get("knowledge_point") or "基础概念")
    prior = _knowledge_prior(scorer, knowledge_point)
    preferences = (scorer.get("blueprint_preferences") or {}).get(knowledge_point, {})
    bloom_pref = preferences.get("bloom") or {}
    difficulty_pref = preferences.get("difficulty") or {}
    target_bloom = str(blueprint.get("bloom_level") or "understand")
    target_difficulty = str(blueprint.get("difficulty") or "medium")
    bloom_bonus = 0.12 if bloom_pref.get(target_bloom) else 0.0
    difficulty_bonus = 0.08 if difficulty_pref.get(target_difficulty) else 0.0
    score = round(min(0.99, 0.52 + prior * 0.22 + bloom_bonus + difficulty_bonus), 4)
    return {
        **blueprint,
        "blueprint_score": score,
        "recommended_generation_mode": "retrieval_constrained" if score >= 0.6 else "template_fallback",
    }
