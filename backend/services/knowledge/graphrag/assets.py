from __future__ import annotations

from collections import Counter
from typing import Any, Dict, Iterable, List


_GRAPH_SNAPSHOTS: Dict[str, Dict[str, Any]] = {}


def _summarize_texts(chunks: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    packets: List[Dict[str, Any]] = []
    for index, chunk in enumerate(chunks):
        content = str(chunk.get("content", "") or "").strip()
        if not content:
            continue
        title = chunk.get("title") or f"Global Packet {index + 1}"
        packets.append(
            {
                "packet_id": f"packet-{index + 1}",
                "title": title,
                "summary": content[:180],
                "doc_ids": [chunk.get("doc_id")] if chunk.get("doc_id") else [],
                "content": content,
            }
        )
    return packets


def build_graph_asset_snapshot(course_id: str, chunks: List[Dict[str, Any]]) -> Dict[str, Any]:
    packets = _summarize_texts(chunks)
    vocabulary = Counter()
    for packet in packets:
        for token in packet["summary"].split():
            vocabulary[token.lower()] += 1

    snapshot = {
        "course_id": course_id,
        "packets": packets,
        "graph_snapshot_metadata": {
            "course_id": course_id,
            "packet_count": len(packets),
            "entity_count": len(vocabulary),
            "available": bool(packets),
        },
    }
    _GRAPH_SNAPSHOTS[course_id] = snapshot
    return snapshot


def resolve_global_graph_context(
    query: str,
    *,
    course_id: str | None = None,
    snapshot: Dict[str, Any] | None = None,
    top_k: int = 3,
) -> Dict[str, Any]:
    effective_snapshot = snapshot or (_GRAPH_SNAPSHOTS.get(course_id) if course_id else None)
    if not effective_snapshot:
        return {
            "graph_fallback": True,
            "packets": [],
            "graph_snapshot_metadata": {"course_id": course_id, "available": False},
        }

    query_terms = {item.lower() for item in str(query or "").split() if item.strip()}
    packets = list(effective_snapshot.get("packets", []))
    packets.sort(
        key=lambda packet: (
            len(query_terms & {token.lower() for token in packet.get("summary", "").split()}),
            len(packet.get("summary", "")),
        ),
        reverse=True,
    )
    return {
        "graph_fallback": False,
        "packets": packets[:top_k],
        "graph_snapshot_metadata": dict(effective_snapshot.get("graph_snapshot_metadata", {})),
    }
