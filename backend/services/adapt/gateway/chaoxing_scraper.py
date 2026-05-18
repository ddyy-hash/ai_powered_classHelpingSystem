from __future__ import annotations

import base64
import re
from datetime import UTC, datetime, timedelta
from uuid import uuid4
from typing import Any

import httpx


CHAOXING_LOGIN_URL = "https://passport2.chaoxing.com/fanyalogin"
CHAOXING_QR_LOGIN_URL = "https://passport2.chaoxing.com/cloudscanlogin"
CHAOXING_QR_STATUS_URL = "https://passport2.chaoxing.com/getauthstatus"
CHAOXING_COURSE_JSON_URL = "https://mooc1-api.chaoxing.com/mycourse/backclazzdata?view=json&rss=1"
CHAOXING_TEACH_HTML_URL = "https://mooc1-api.chaoxing.com/visit/courses/teach?isAjax=true"
DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36"
    ),
    "Referer": "https://i.chaoxing.com/",
}


def _encode_password(password: str) -> str:
    return base64.b64encode(password.encode("utf-8")).decode("utf-8")


def _image_bytes_to_data_url(content: bytes, content_type: str = "image/png") -> str:
    resolved_type = _resolve_image_content_type(content, content_type)
    return f"data:{resolved_type};base64,{base64.b64encode(content).decode('utf-8')}"


def _resolve_image_content_type(content: bytes, declared_type: str | None = None) -> str:
    declared = str(declared_type or "").strip().lower()
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if content.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if content.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if content.startswith(b"RIFF") and content[8:12] == b"WEBP":
        return "image/webp"
    if declared.startswith("image/"):
        return declared
    return "image/png"


def _pick_first(*values: Any) -> str:
    for value in values:
        text = str(value or "").strip()
        if text:
            return text
    return ""


def _extract_hidden_input(html: str, field_id: str) -> str:
    tag_pattern = rf"<input[^>]*id\s*=\s*['\"]{re.escape(field_id)}['\"][^>]*>"
    tag_match = re.search(tag_pattern, html, re.IGNORECASE)
    if not tag_match:
        return ""
    tag = tag_match.group(0)
    value_match = re.search(r"value\s*=\s*['\"]([^'\"]+)['\"]", tag, re.IGNORECASE)
    return value_match.group(1) if value_match else ""


def _extract_qr_path(html: str) -> str:
    # 优先匹配带有 id="ewm" 的二维码图片标签，两种属性顺序都兼容。
    match = re.search(r'<img\s+src="([^"]*createqr[^"]+)"[^>]*id\s*=\s*"ewm"', html, re.IGNORECASE)
    if not match:
        match = re.search(r'<img\s[^>]*id\s*=\s*"ewm"[^>]*src="([^"]*createqr[^"]+)"', html, re.IGNORECASE)
    if not match:
        # 兜底匹配登录页中任意包含 createqr 的图片地址。
        match = re.search(r'src="([^"]*createqr[^"]+)"', html, re.IGNORECASE)
    return match.group(1) if match else ""


def _cookies_to_payload(cookies: httpx.Cookies) -> list[dict[str, Any]]:
    payload: list[dict[str, Any]] = []
    jar = getattr(cookies, "jar", None)
    if not jar:
        return payload
    for cookie in jar:
        payload.append(
            {
                "name": cookie.name,
                "value": cookie.value,
                "domain": cookie.domain,
                "path": cookie.path,
            }
        )
    return payload


def _apply_cookie_payload(client: httpx.AsyncClient, cookies: list[dict[str, Any]] | None) -> None:
    for cookie in cookies or []:
        name = str(cookie.get("name") or "").strip()
        value = str(cookie.get("value") or "").strip()
        if not name:
            continue
        client.cookies.set(
            name,
            value,
            domain=cookie.get("domain"),
            path=cookie.get("path") or "/",
        )


def _course_from_nested_payload(item: dict[str, Any], fallback_index: int) -> dict[str, Any] | None:
    if not isinstance(item, dict):
        return None
    content = item.get("content") if isinstance(item.get("content"), dict) else {}
    course = content.get("course") if isinstance(content.get("course"), dict) else {}
    course_data = course.get("data") if isinstance(course.get("data"), list) else []
    first = course_data[0] if course_data and isinstance(course_data[0], dict) else {}
    if not first and not content and not item:
        return None
    return {
        "course_id": _pick_first(first.get("id"), item.get("courseid"), item.get("courseId"), f"chaoxing-course-{fallback_index}"),
        "class_id": _pick_first(item.get("key"), content.get("id"), first.get("classid"), first.get("clazzId")),
        "course_name": _pick_first(first.get("name"), item.get("name"), item.get("title")),
        "class_name": _pick_first(content.get("name"), item.get("className"), item.get("clazzname")),
        "teacher_name": _pick_first(first.get("teacherfactor"), first.get("teachers"), item.get("teacherName")),
        "student_count": int(first.get("studentcount") or item.get("studentCount") or 0),
        "course_url": _pick_first(first.get("courseSquareUrl"), first.get("url"), item.get("url")),
        "sync_source": "chaoxing_json",
    }


def _extract_courses(payload: Any) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    if isinstance(payload, dict):
        if isinstance(payload.get("channelList"), list):
            items = [item for item in payload["channelList"] if isinstance(item, dict)]
        elif isinstance(payload.get("data"), list):
            items = [item for item in payload["data"] if isinstance(item, dict)]
        elif isinstance(payload.get("courseList"), list):
            items = [item for item in payload["courseList"] if isinstance(item, dict)]
    elif isinstance(payload, list):
        items = [item for item in payload if isinstance(item, dict)]

    courses: list[dict[str, Any]] = []
    for index, item in enumerate(items):
        course = _course_from_nested_payload(item, index)
        if not course:
            continue
        if not course.get("course_name"):
            continue
        courses.append(course)
    return courses


async def _login(client: httpx.AsyncClient, username: str, password: str) -> None:
    response = await client.post(
        CHAOXING_LOGIN_URL,
        data={
            "fid": "-1",
            "uname": username,
            "password": _encode_password(password),
            "refer": "https://i.chaoxing.com/",
            "t": "true",
            "forbidotherlogin": "0",
        },
        headers=DEFAULT_HEADERS,
    )
    response.raise_for_status()

    try:
        payload = response.json()
    except Exception:
        payload = None

    if isinstance(payload, dict):
        ok = bool(payload.get("status") or payload.get("result"))
        if not ok:
            message = _pick_first(payload.get("msg2"), payload.get("msg"), payload.get("errorMsg"), "超星登录失败")
            raise ValueError(message)


async def create_chaoxing_qr_login_session(*, pcrefer: str | None = None) -> dict[str, Any]:
    target_refer = pcrefer or "https://v8.chaoxing.com/"
    timeout = httpx.Timeout(25.0, connect=15.0)
    async with httpx.AsyncClient(timeout=timeout, headers=DEFAULT_HEADERS, follow_redirects=True) as client:
        response = await client.get(
            CHAOXING_QR_LOGIN_URL,
            params={
                "mobiletip": "电脑端登录确认",
                "time": int(datetime.now(UTC).timestamp() * 1000),
                "pcrefer": target_refer,
            },
        )
        response.raise_for_status()
        html = response.text
        uuid = _extract_hidden_input(html, "uuid")
        enc = _extract_hidden_input(html, "enc")
        qr_path = _extract_qr_path(html)
        if not uuid or not enc or not qr_path:
            raise ValueError("未能解析超星扫码登录页面")
        qr_url = qr_path if qr_path.startswith("http") else f"https://passport2.chaoxing.com{qr_path}"
        qr_response = await client.get(
            qr_url,
            headers={**DEFAULT_HEADERS, "Referer": "https://passport2.chaoxing.com/"},
        )
        qr_response.raise_for_status()
        return {
            "session_id": uuid4().hex,
            "uuid": uuid,
            "enc": enc,
            "qr_url": qr_url,
            "qr_data_url": _image_bytes_to_data_url(
                qr_response.content,
                qr_response.headers.get("content-type", "image/png"),
            ),
            "pcrefer": target_refer,
            "cookies": _cookies_to_payload(client.cookies),
            "expires_at": (datetime.now(UTC) + timedelta(minutes=3)).isoformat(),
        }


async def poll_chaoxing_qr_login_session(session_payload: dict[str, Any]) -> dict[str, Any]:
    timeout = httpx.Timeout(25.0, connect=15.0)
    async with httpx.AsyncClient(timeout=timeout, headers=DEFAULT_HEADERS, follow_redirects=True) as client:
        _apply_cookie_payload(client, session_payload.get("cookies"))
        response = await client.post(
            CHAOXING_QR_STATUS_URL,
            data={
                "enc": session_payload.get("enc", ""),
                "uuid": session_payload.get("uuid", ""),
            },
            headers={**DEFAULT_HEADERS, "X-Requested-With": "XMLHttpRequest"},
        )
        response.raise_for_status()
        payload = response.json()
        message = _pick_first(payload.get("mes"), payload.get("msg"))
        if payload.get("status") is True:
            return {
                "state": "confirmed",
                "raw": payload,
                "cookies": _cookies_to_payload(client.cookies),
            }
        if str(payload.get("type", "")) == "2" or "失效" in message:
            return {
                "state": "expired",
                "raw": payload,
                "cookies": _cookies_to_payload(client.cookies),
                "message": message or "二维码已失效",
            }
        return {
            "state": "pending",
            "raw": payload,
            "cookies": _cookies_to_payload(client.cookies),
            "message": message,
        }


async def scrape_chaoxing_snapshot_with_session(session_payload: dict[str, Any]) -> dict[str, Any]:
    timeout = httpx.Timeout(30.0, connect=15.0)
    async with httpx.AsyncClient(timeout=timeout, headers=DEFAULT_HEADERS, follow_redirects=True) as client:
        _apply_cookie_payload(client, session_payload.get("cookies"))
        # Warm up the session cookie domain so chaoxing accepts it for API calls
        for warmup_url in [
            session_payload.get("pcrefer") or "https://v8.chaoxing.com/",
            "https://i.chaoxing.com/base",
        ]:
            try:
                await client.get(warmup_url, timeout=httpx.Timeout(10.0, connect=8.0))
            except Exception:
                pass

        # Try both API endpoints: backclazzdata (teacher) and personal course list
        course_payload: dict[str, Any] = {}
        last_exc: Exception | None = None
        for attempt_url in [
            CHAOXING_COURSE_JSON_URL,
            "https://mooc1-api.chaoxing.com/mycourse/backclazzdata?view=json&rss=1&start=0&size=100",
        ]:
            try:
                resp = await client.get(attempt_url, timeout=httpx.Timeout(20.0, connect=10.0))
                resp.raise_for_status()
                course_payload = resp.json()
                if _extract_courses(course_payload):
                    break
            except Exception as exc:
                last_exc = exc
        courses = _extract_courses(course_payload)
        # 即使课程列表为空（学生账号或无课程），也允许绑定成功
        # 让用户在"同步课程"时再试，不阻断扫码流程
        if not courses and last_exc:
            # 只有在 API 调用本身失败（非空课程）时才报错
            detail = str(last_exc)
            raise ValueError(f"超星会话已失效或未获取到课程数据: {detail}")

        teacher_name = _pick_first(
            course_payload.get("realname"),
            course_payload.get("name"),
            courses[0].get("teacher_name"),
        )
        school_name = _pick_first(
            course_payload.get("schoolname"),
            course_payload.get("schoolName"),
            course_payload.get("unitName"),
        )

        return {
            "account_name": teacher_name,
            "display_name": teacher_name,
            "school_name": school_name,
            "courses": courses,
            "teacher_stats": {
                "course_count": len(courses),
                "class_count": len({item.get("class_id") or item.get("class_name") for item in courses if item.get("class_id") or item.get("class_name")}),
                "student_count": sum(int(item.get("student_count") or 0) for item in courses),
            },
            "synced_username": "",
        }


CHAOXING_WORK_LIST_URL = "https://mooc1-api.chaoxing.com/work/getAllWork"
CHAOXING_ACTIVITY_LIST_URL = "https://mobilelearn.chaoxing.com/ppt/activeAPI/taskactivelist"


async def _scrape_course_homework(
    client: httpx.AsyncClient,
    course_id: str,
    class_id: str,
    course_name: str,
) -> list[dict[str, Any]]:
    """Fetch homework/work items for a single Chaoxing course."""
    homework_items: list[dict[str, Any]] = []

    # Endpoint 1: mooc1 work list
    try:
        resp = await client.get(
            CHAOXING_WORK_LIST_URL,
            params={
                "courseId": course_id,
                "classId": class_id,
                "view": "json",
            },
            timeout=httpx.Timeout(15.0, connect=8.0),
        )
        if resp.status_code == 200:
            payload = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
            work_list = payload if isinstance(payload, list) else (payload.get("data") or payload.get("list") or [])
            if isinstance(work_list, list):
                for item in work_list:
                    if not isinstance(item, dict):
                        continue
                    homework_items.append({
                        "work_id": str(item.get("workId") or item.get("id") or ""),
                        "title": _pick_first(item.get("title"), item.get("workTitle"), item.get("name")),
                        "status": _pick_first(item.get("status"), item.get("workStatus")),
                        "score": item.get("score") or item.get("stuScore") or item.get("studentScore"),
                        "full_score": item.get("fullScore") or item.get("totalScore") or 100,
                        "start_time": _pick_first(item.get("startTime"), item.get("starttime")),
                        "end_time": _pick_first(item.get("endTime"), item.get("endtime")),
                        "work_type": _pick_first(item.get("workType"), item.get("type"), "homework"),
                        "course_id": course_id,
                        "class_id": class_id,
                        "course_name": course_name,
                        "source": "chaoxing_work_list",
                    })
    except Exception:
        pass

    # Endpoint 2: activity list (includes exams, tasks, etc.)
    if not homework_items:
        try:
            resp = await client.get(
                CHAOXING_ACTIVITY_LIST_URL,
                params={
                    "courseId": course_id,
                    "classId": class_id,
                    "uid": "",
                },
                timeout=httpx.Timeout(15.0, connect=8.0),
            )
            if resp.status_code == 200:
                payload = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
                activities = payload.get("activeList") or payload.get("data") or []
                if isinstance(activities, list):
                    for item in activities:
                        if not isinstance(item, dict):
                            continue
                        act_type = str(item.get("activeType") or item.get("type") or "")
                        if act_type not in ("2", "4", "14", "homework", "work", "exam"):
                            continue
                        homework_items.append({
                            "work_id": str(item.get("id") or item.get("activeId") or ""),
                            "title": _pick_first(item.get("nameOne"), item.get("title"), item.get("name")),
                            "status": _pick_first(item.get("status"), str(item.get("activeStatus", ""))),
                            "score": item.get("stuScore") or item.get("score"),
                            "full_score": item.get("fullScore") or 100,
                            "start_time": _pick_first(item.get("startTime"), item.get("starttime")),
                            "end_time": _pick_first(item.get("endTime"), item.get("endtime")),
                            "work_type": "exam" if act_type in ("4", "exam") else "homework",
                            "course_id": course_id,
                            "class_id": class_id,
                            "course_name": course_name,
                            "source": "chaoxing_activity_list",
                        })
        except Exception:
            pass

    return homework_items


async def scrape_chaoxing_homework_with_session(
    session_payload: dict[str, Any],
    courses: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Scrape homework data for all courses using an authenticated session."""
    timeout = httpx.Timeout(30.0, connect=15.0)
    async with httpx.AsyncClient(timeout=timeout, headers=DEFAULT_HEADERS, follow_redirects=True) as client:
        _apply_cookie_payload(client, session_payload.get("cookies"))
        for warmup_url in [
            session_payload.get("pcrefer") or "https://v8.chaoxing.com/",
            "https://i.chaoxing.com/base",
        ]:
            try:
                await client.get(warmup_url, timeout=httpx.Timeout(10.0, connect=8.0))
            except Exception:
                pass

        if not courses:
            for url in [
                CHAOXING_COURSE_JSON_URL,
                "https://mooc1-api.chaoxing.com/mycourse/backclazzdata?view=json&rss=1&start=0&size=100",
            ]:
                try:
                    resp = await client.get(url, timeout=httpx.Timeout(20.0, connect=10.0))
                    resp.raise_for_status()
                    courses = _extract_courses(resp.json())
                    if courses:
                        break
                except Exception:
                    pass

        all_homework: list[dict[str, Any]] = []
        for course in (courses or []):
            cid = course.get("course_id", "")
            clid = course.get("class_id", "")
            cname = course.get("course_name", "")
            if not cid:
                continue
            items = await _scrape_course_homework(client, cid, clid, cname)
            all_homework.extend(items)
        return all_homework


async def scrape_chaoxing_snapshot(username: str, password: str) -> dict[str, Any]:
    timeout = httpx.Timeout(25.0, connect=15.0)
    async with httpx.AsyncClient(timeout=timeout, headers=DEFAULT_HEADERS, follow_redirects=True) as client:
        await _login(client, username, password)

        course_response = await client.get(CHAOXING_COURSE_JSON_URL)
        course_response.raise_for_status()
        course_payload = course_response.json()
        courses = _extract_courses(course_payload)
        if not courses:
            raise ValueError("超星登录成功，但未获取到课程数据")

        teacher_name = _pick_first(
            course_payload.get("realname"),
            course_payload.get("name"),
            courses[0].get("teacher_name"),
            username,
        )
        school_name = _pick_first(
            course_payload.get("schoolname"),
            course_payload.get("schoolName"),
            course_payload.get("unitName"),
        )

        return {
            "account_name": teacher_name,
            "display_name": teacher_name,
            "school_name": school_name,
            "courses": courses,
            "teacher_stats": {
                "course_count": len(courses),
                "class_count": len({item.get("class_id") or item.get("class_name") for item in courses if item.get("class_id") or item.get("class_name")}),
                "student_count": sum(int(item.get("student_count") or 0) for item in courses),
            },
            "synced_username": username,
        }
