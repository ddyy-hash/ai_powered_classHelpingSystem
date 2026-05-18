from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, Iterable, List


def normalize_query_tokens(text: str) -> List[str]:
    raw_tokens = re.findall(r"[A-Za-z_]\w+|[\u4e00-\u9fff]{2,}|[><=]+\d+|\d+/\d+|[A-Z]+\d+(?::[A-Z]+\d+)?", text or "")
    seen = set()
    tokens: List[str] = []
    for token in raw_tokens:
        lowered = token.lower()
        if lowered not in seen:
            seen.add(lowered)
            tokens.append(token)
    return tokens


def score_reference_record(record: Dict[str, str], query: str) -> int:
    query_tokens = normalize_query_tokens(query)
    haystacks = [
        str(record.get("paragraph") or "").lower(),
        str(record.get("comment") or "").lower(),
        " ".join(str(item).lower() for item in record.get("keywords", []) or []),
    ]
    score = 0
    for token in query_tokens:
        lowered = token.lower()
        for haystack in haystacks:
            if lowered and lowered in haystack:
                score += 1
                break
    return score


def retrieve_reference_records(records: Iterable[Dict[str, str]], query: str, top_k: int = 3) -> List[Dict[str, str]]:
    scored = []
    for record in records or []:
        score = score_reference_record(record, query)
        if score:
            enriched = dict(record)
            enriched["_score"] = score
            scored.append(enriched)
    scored.sort(key=lambda item: item["_score"], reverse=True)
    return scored[:top_k]


def build_teacher_reference_records_from_docx(docx_path: Path) -> List[Dict[str, str]]:
    import zipfile
    from xml.etree import ElementTree as ET

    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    records: List[Dict[str, str]] = []
    with zipfile.ZipFile(str(docx_path), "r") as zf:
        comments_root = ET.fromstring(zf.read("word/comments.xml"))
        comments = {}
        for comment in comments_root.findall("w:comment", ns):
            cid = comment.attrib.get("{%s}id" % ns["w"])
            comments[cid] = "".join(t.text or "" for t in comment.findall(".//w:t", ns))
        doc_root = ET.fromstring(zf.read("word/document.xml"))
        for para in doc_root.findall(".//w:p", ns):
            paragraph = "".join(t.text or "" for t in para.findall(".//w:t", ns)).strip()
            starts = [el.attrib.get("{%s}id" % ns["w"]) for el in para.findall("w:commentRangeStart", ns)]
            if not paragraph or not starts:
                continue
            for cid in starts:
                comment = comments.get(cid, "")
                records.append(
                    {
                        "paragraph": paragraph,
                        "comment": comment,
                        "keywords": normalize_query_tokens(f"{paragraph} {comment}"),
                    }
                )
    return records


def save_reference_records(records: List[Dict[str, str]], target_path: Path) -> None:
    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")


def load_reference_records(target_path: Path) -> List[Dict[str, str]]:
    if not target_path.exists():
        return []
    return json.loads(target_path.read_text(encoding="utf-8"))


def course_reference_filename(course_id: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", (course_id or "default").lower()).strip("_")
    return f"{slug or 'default'}.json"
