from __future__ import annotations

from urllib.parse import quote

import hashlib
import httpx
import time
import json
from uuid import uuid4

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes


def build_mooc_launch_url(
    *,
    base_url: str,
    course_id: str,
    target: str = "course-home",
    school_id: str | None = None,
) -> str:
    root = (base_url or "https://www.icourse163.org").rstrip("/")
    query = [
        f"courseId={quote(str(course_id), safe='')}",
        f"target={quote(str(target), safe='')}",
    ]
    if school_id:
        query.append(f"schoolId={quote(str(school_id), safe='')}")
    return f"{root}/learn/content?{'&'.join(query)}"


def build_mooc_signature(*, app_secret: str, nonce: str, timestamp: int) -> str:
    raw = f"{app_secret}{nonce}{timestamp}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def _pkcs7_pad(data: bytes, block_size: int = 16) -> bytes:
    pad = block_size - (len(data) % block_size)
    return data + bytes([pad]) * pad


def encrypt_mooc_login_payload(*, aes_key: str, payload: dict) -> str:
    key = aes_key.encode("utf-8")
    cipher = Cipher(algorithms.AES(key), modes.ECB())
    encryptor = cipher.encryptor()
    content = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    encrypted = encryptor.update(_pkcs7_pad(content)) + encryptor.finalize()
    return encrypted.hex()


def _compact_payload(payload: dict) -> dict:
    compact: dict = {}
    for key, value in payload.items():
        if value in (None, "", [], {}):
            continue
        compact[key] = value
    return compact


def build_mooc_login_url(
    *,
    base_url: str,
    app_id: str,
    aes_key: str,
    login_id: str,
    nick_name: str,
    real_name: str,
    notify_url: str,
    error_url: str,
    return_url: str | None = None,
    school_name: str | None = None,
    school_role: str | None = None,
    email: str | None = None,
    phone_number: str | None = None,
    teacher_no: str | None = None,
    student_no: str | None = None,
    auto_verify: bool = False,
    nonce: str | None = None,
    timestamp: int | None = None,
) -> str:
    root = (base_url or "https://www.icourse163.org").rstrip("/")
    payload = _compact_payload({
        "appId": app_id,
        "timestamp": timestamp or int(time.time() * 1000),
        "nonce": nonce or uuid4().hex,
        "loginId": login_id,
        "nickName": nick_name,
        "realName": real_name,
        "schoolName": school_name,
        "schoolRole": school_role,
        "email": email,
        "phoneNumber": phone_number,
        "teacherNo": teacher_no,
        "studentNo": student_no,
        "autoVerify": auto_verify,
        "notifyUrl": notify_url,
        "errorUrl": error_url,
        "returnUrl": return_url,
    })
    value = encrypt_mooc_login_payload(aes_key=aes_key, payload=payload)
    return (
        f"{root}/api/account/login2site.do?"
        f"appId={quote(app_id, safe='')}&value={quote(value, safe='')}"
    )


def normalize_mooc_courses(raw_courses: list[dict] | None) -> list[dict]:
    courses = raw_courses or []
    return [
        {
            "course_id": item.get("courseId") or item.get("course_id") or item.get("id"),
            "course_name": item.get("courseName") or item.get("course_name") or item.get("name") or "MOOC 课程",
            "term_id": item.get("termId") or item.get("term_id"),
            "launch_url": item.get("termLearnUrl") or item.get("launch_url"),
        }
        for item in courses
    ]


def normalize_mooc_learning_progress(payload: dict | list | None) -> list[dict]:
    if isinstance(payload, dict):
        items = (
            payload.get("learningInfo", {}).get("openLearningInfos")
            or payload.get("openLearningInfos")
            or payload.get("items")
            or []
        )
    else:
        items = payload or []

    normalized = []
    for item in items:
        normalized.append(
            {
                "course_id": item.get("courseId"),
                "course_name": item.get("courseName"),
                "term_id": item.get("termId"),
                "progress": round(float(item.get("learningProcess", 0) or 0)),
                "launch_url": item.get("termLearnUrl"),
            }
        )
    return normalized


def normalize_mooc_scores(payload: dict | list | None) -> dict | list[dict]:
    if isinstance(payload, list):
        return [normalize_mooc_scores(item) for item in payload]

    item = payload or {}
    return {
        "term_id": item.get("termId"),
        "open_uid": item.get("openUid"),
        "term_score": item.get("termScore") or item.get("score") or 0,
        "assignment_score": item.get("assignmentScore") or 0,
        "exam_score": item.get("examScore") or 0,
    }


def build_mooc_summary_from_snapshot(snapshot: dict) -> dict:
    courses = normalize_mooc_courses(snapshot.get("courses") or [])
    progress_items = snapshot.get("learning_progress") or []
    score_items = snapshot.get("scores") or []
    progress_by_term = {item.get("term_id"): item for item in progress_items}
    score_by_term = {item.get("term_id"): item for item in score_items}

    merged = []
    for course in courses:
        progress_item = progress_by_term.get(course.get("term_id"), {})
        score_item = score_by_term.get(course.get("term_id"), {})
        merged.append(
            {
                **course,
                "progress": progress_item.get("progress", 0),
                "score": score_item.get("term_score", 0),
            }
        )

    course_count = len(merged)
    average_progress = round(sum(item.get("progress", 0) for item in merged) / course_count) if course_count else 0
    average_score = round(sum(item.get("score", 0) for item in merged) / course_count) if course_count else 0

    return {
        "course_count": course_count,
        "average_progress": average_progress,
        "average_score": average_score,
        "courses": merged,
        "teacher_stats": snapshot.get("teacher_stats", {}),
        "synced_login_id": snapshot.get("synced_login_id", ""),
        "synced_open_uid": snapshot.get("synced_open_uid", ""),
        "updated_at": snapshot.get("updated_at"),
    }


def _build_open_api_headers(*, app_id: str, app_secret: str) -> dict[str, str]:
    return {
        "appid": app_id,
        "appsecret": app_secret,
    }


def _extract_payload_items(payload: dict | list | None) -> list[dict]:
    if isinstance(payload, list):
        return payload
    if not isinstance(payload, dict):
        return []

    candidates = [payload]
    for key in ("data", "result", "page", "pagination"):
        value = payload.get(key)
        if isinstance(value, dict):
            candidates.append(value)
        elif isinstance(value, list):
            return value

    for candidate in candidates:
        for key in ("list", "items", "records", "rows", "courses"):
            value = candidate.get(key)
            if isinstance(value, list):
                return value
    return []


def _extract_payload_dict(payload: dict | list | None) -> dict:
    if isinstance(payload, dict):
        for key in ("data", "result"):
            value = payload.get(key)
            if isinstance(value, dict):
                return value
        return payload
    return {}


def _extract_payload_total(payload: dict | list | None) -> int | None:
    if not isinstance(payload, dict):
        return None

    for candidate in (payload, payload.get("data"), payload.get("result"), payload.get("page"), payload.get("pagination")):
        if not isinstance(candidate, dict):
            continue
        for key in ("total", "totalCount", "count", "records"):
            value = candidate.get(key)
            try:
                if value is not None:
                    return int(value)
            except (TypeError, ValueError):
                continue
    return None


async def _request_json(
    client: httpx.AsyncClient,
    *,
    root: str,
    paths: list[str],
    headers: dict[str, str] | None = None,
    params: dict | None = None,
) -> dict | list:
    last_error: Exception | None = None
    for path in paths:
        try:
            response = await client.get(f"{root}{path}", headers=headers, params=params)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as error:
            if error.response.status_code not in {404, 405}:
                raise
            last_error = error
        except httpx.RequestError as error:
            last_error = error

    if last_error:
        raise last_error
    return {}


def _normalize_teacher_stats(payload: dict | list | None) -> dict:
    if not isinstance(payload, dict):
        return {}
    data = _extract_payload_dict(payload)
    return data or payload


async def fetch_mooc_course_catalog(
    *,
    app_id: str,
    app_secret: str,
    base_url: str,
    school_id: str | None = None,
) -> dict:
    root = (base_url or "https://www.icourse163.org").rstrip("/")
    headers = _build_open_api_headers(app_id=app_id, app_secret=app_secret)
    page_index = 1
    page_size = 100
    raw_courses: list[dict] = []

    async with httpx.AsyncClient(timeout=20.0) as client:
        try:
            while True:
                params = {"pageIndex": page_index, "pageSize": page_size}
                if school_id:
                    params["schoolId"] = school_id
                payload = await _request_json(
                    client,
                    root=root,
                    paths=[
                        "/mm-open-api/open/courses/permission",
                        "/open/courses/permission",
                    ],
                    headers=headers,
                    params=params,
                )
                items = _extract_payload_items(payload)
                if not items:
                    break
                raw_courses.extend(items)
                total = _extract_payload_total(payload)
                if (total is not None and len(raw_courses) >= total) or len(items) < page_size:
                    break
                page_index += 1

            teacher_stats_payload = await _request_json(
                client,
                root=root,
                paths=[
                    "/mm-open-api/open/statistic/studentStatistic",
                    "/open/statistic/studentStatistic",
                ],
                headers=headers,
                params={"schoolId": school_id} if school_id else None,
            )
            teacher_stats = _normalize_teacher_stats(teacher_stats_payload)
        except Exception:
            nonce = "ai-agent-platform"
            timestamp = int(time.time() * 1000)
            signature = build_mooc_signature(app_secret=app_secret, nonce=nonce, timestamp=timestamp)
            params = {
                "appId": app_id,
                "nonce": nonce,
                "timestamp": timestamp,
                "signature": signature,
            }
            if school_id:
                params["schoolId"] = school_id
            response = await client.get(f"{root}/mm-t/open/api/getCourseInfo", params=params)
            response.raise_for_status()
            payload = response.json()
            raw_courses = payload.get("courses") or payload.get("result") or payload.get("data") or []
            teacher_stats = payload.get("teacher_stats") or {}

    return {
        "courses": normalize_mooc_courses(raw_courses),
        "teacher_stats": teacher_stats,
    }


async def resolve_mooc_open_uid(
    *,
    app_id: str,
    app_secret: str,
    base_url: str,
    login_id: str,
) -> str:
    root = (base_url or "https://www.icourse163.org").rstrip("/")
    headers = _build_open_api_headers(app_id=app_id, app_secret=app_secret)
    params = {
        "loginId": login_id,
        "outsideUid": login_id,
    }

    async with httpx.AsyncClient(timeout=20.0) as client:
        payload = await _request_json(
            client,
            root=root,
            paths=[
                "/mm-open-api/open/account/outside/openUid",
                "/open/account/outside/openUid",
            ],
            headers=headers,
            params=params,
        )

    payload_dict = _extract_payload_dict(payload)
    open_uid = payload_dict.get("openUid") or payload_dict.get("open_uid")
    if open_uid:
        return str(open_uid)

    items = _extract_payload_items(payload)
    if items:
        item = items[0]
        return str(item.get("openUid") or item.get("open_uid") or "")

    return ""


async def fetch_mooc_learning_progress(
    *,
    app_id: str,
    app_secret: str,
    base_url: str,
    open_uid: str,
) -> list[dict]:
    root = (base_url or "https://www.icourse163.org").rstrip("/")
    headers = _build_open_api_headers(app_id=app_id, app_secret=app_secret)
    page_index = 1
    page_size = 100
    items: list[dict] = []

    async with httpx.AsyncClient(timeout=20.0) as client:
        while True:
            payload = await _request_json(
                client,
                root=root,
                paths=[
                    "/mm-open-api/open/account/learned",
                    "/open/account/learned",
                ],
                headers=headers,
                params={
                    "openUid": open_uid,
                    "pageIndex": page_index,
                    "pageSize": page_size,
                },
            )
            page_items = normalize_mooc_learning_progress(payload)
            if not page_items:
                break
            items.extend(page_items)
            total = _extract_payload_total(payload)
            if (total is not None and len(items) >= total) or len(page_items) < page_size:
                break
            page_index += 1

    return items


async def fetch_mooc_term_scores(
    *,
    app_id: str,
    app_secret: str,
    base_url: str,
    open_uid: str,
    term_ids: list[str | int],
) -> list[dict]:
    root = (base_url or "https://www.icourse163.org").rstrip("/")
    headers = _build_open_api_headers(app_id=app_id, app_secret=app_secret)
    scores: list[dict] = []

    async with httpx.AsyncClient(timeout=20.0) as client:
        for term_id in dict.fromkeys(str(term_id) for term_id in term_ids if term_id not in (None, "")):
            payload = await _request_json(
                client,
                root=root,
                paths=[
                    f"/mm-open-api/open/terms/{quote(term_id, safe='')}/scores/{quote(str(open_uid), safe='')}/V2",
                    f"/open/terms/{quote(term_id, safe='')}/scores/{quote(str(open_uid), safe='')}/V2",
                ],
                headers=headers,
            )
            normalized = normalize_mooc_scores(_extract_payload_dict(payload))
            if isinstance(normalized, list):
                scores.extend(normalized)
            elif normalized:
                scores.append(normalized)

    return scores


async def fetch_mooc_learning_snapshot(
    *,
    app_id: str,
    app_secret: str,
    base_url: str,
    login_id: str | None = None,
    open_uid: str | None = None,
) -> dict:
    resolved_open_uid = str(open_uid or "").strip()
    normalized_login_id = str(login_id or "").strip()

    if not resolved_open_uid and normalized_login_id:
        resolved_open_uid = await resolve_mooc_open_uid(
            app_id=app_id,
            app_secret=app_secret,
            base_url=base_url,
            login_id=normalized_login_id,
        )

    if not resolved_open_uid:
        return {
            "open_uid": "",
            "learning_progress": [],
            "scores": [],
        }

    learning_progress = await fetch_mooc_learning_progress(
        app_id=app_id,
        app_secret=app_secret,
        base_url=base_url,
        open_uid=resolved_open_uid,
    )
    scores = await fetch_mooc_term_scores(
        app_id=app_id,
        app_secret=app_secret,
        base_url=base_url,
        open_uid=resolved_open_uid,
        term_ids=[item.get("term_id") for item in learning_progress],
    )

    return {
        "open_uid": resolved_open_uid,
        "learning_progress": learning_progress,
        "scores": scores,
    }
