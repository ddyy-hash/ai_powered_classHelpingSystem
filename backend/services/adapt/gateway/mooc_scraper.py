"""
中国大学 MOOC (icourse163.org) 登录与课程数据抓取。

当前站点的旧密码登录域名 `passport.icourse163.org` 已失效，
因此这里改为优先走现网站内表单：
1. /passport/reg/icourseLogin.do
2. 对手机号账号再尝试 /passport/cellphone/login.htm
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import os
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid4

import httpx


_BASE = "https://www.icourse163.org"
_CURRENT_WEB_LOGIN_URL = f"{_BASE}/passport/reg/icourseLogin.do"
_CELLPHONE_LOGIN_URL = f"{_BASE}/passport/cellphone/login.htm"
_MOOC_QR_CODE_URL = f"{_BASE}/logonByQRCode/code.do"
_MOOC_QR_POLL_URL = f"{_BASE}/logonByQRCode/poll.do"
_MOOC_QR_CHANGE_COOKIE_URL = f"{_BASE}/passport/logingate/mocMobChangeCookie.htm"
_DEFAULT_RETURN_URL = f"{_BASE}/"
_DEFAULT_FAIL_URL = f"{_BASE}/member/login.htm"

_HEADERS_BASE = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Referer": f"{_BASE}/",
    "Origin": _BASE,
}


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[4]


def _frontend_dir() -> Path:
    return _repo_root() / "frontend"


def _browser_login_script() -> Path:
    return _frontend_dir() / "scripts" / "mooc_browser_login.mjs"


def _cookies_to_payload(cookies: list[dict[str, Any]] | httpx.Cookies) -> list[dict[str, Any]]:
    if isinstance(cookies, list):
        return [
            {
                "name": str(item.get("name") or "").strip(),
                "value": str(item.get("value") or "").strip(),
                "domain": item.get("domain"),
                "path": item.get("path") or "/",
            }
            for item in cookies
            if str(item.get("name") or "").strip()
        ]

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
        domain = cookie.get("domain")
        path = cookie.get("path") or "/"
        if domain:
            client.cookies.set(name, value, domain=domain, path=path)
        else:
            client.cookies.set(name, value, path=path)


def _md5(text: str) -> str:
    return hashlib.md5(text.encode("utf-8")).hexdigest()


def _b64(text: str) -> str:
    return base64.b64encode(text.encode("utf-8")).decode("utf-8")


def _image_bytes_to_data_url(content: bytes, content_type: str = "image/png") -> str:
    return f"data:{content_type};base64,{base64.b64encode(content).decode('utf-8')}"


def _looks_like_phone_number(username: str) -> bool:
    return bool(re.fullmatch(r"1\d{10}", str(username or "").strip()))


def _hash_cellphone_password(mobile: str, password: str) -> str:
    return _md5(_md5(f"{mobile}{password}"))


def _extract_csrf_from_cookies(cookies: dict[str, str]) -> str:
    return (
        cookies.get("csrf_token")
        or cookies.get("CSRF_TOKEN")
        or cookies.get("NTESSTUDYSI")
        or ""
    )


def _has_logged_in_session(cookies: dict[str, str]) -> bool:
    return bool(cookies.get("NTESSTUDYSI") or cookies.get("STUDY_SESS"))


def _mooc_qr_exchange_return_url() -> str:
    # 与当前网页登录页保持一致，returnUrl 使用双层 base64 编码。
    return _b64(_b64(f"{_BASE}/member/login.htm#/webLoginIndex"))


async def _warmup_login_pages(client: httpx.AsyncClient) -> None:
    await client.get(f"{_BASE}/")
    try:
        await client.get(f"{_BASE}/member/login.htm")
    except Exception:
        pass
    try:
        await client.get(f"{_BASE}/member/ursLogin.htm")
    except Exception:
        pass


async def create_mooc_qr_login_session() -> dict[str, Any]:
    timeout = httpx.Timeout(25.0, connect=15.0)
    async with httpx.AsyncClient(timeout=timeout, headers=_HEADERS_BASE, follow_redirects=True) as client:
        await _warmup_login_pages(client)
        response = await client.get(
            _MOOC_QR_CODE_URL,
            params={"width": 182, "height": 182},
            headers={**_HEADERS_BASE, "Referer": f"{_BASE}/member/login.htm"},
        )
        response.raise_for_status()
        payload = response.json()
        if payload.get("code") not in (0, None, ""):
            raise ValueError(payload.get("message") or "MOOC 二维码生成失败")
        result = payload.get("result") or {}
        code_url = str(result.get("codeUrl") or "").strip()
        poll_key = str(result.get("pollKey") or "").strip()
        if not code_url or not poll_key:
            raise ValueError("MOOC 二维码登录响应缺少二维码地址或轮询键")
        if code_url.startswith("http://"):
            code_url = "https://" + code_url[len("http://") :]
        image_response = await client.get(code_url)
        image_response.raise_for_status()
        return {
            "session_id": uuid4().hex,
            "poll_key": poll_key,
            "qr_url": code_url,
            "qr_data_url": _image_bytes_to_data_url(
                image_response.content,
                image_response.headers.get("content-type", "image/png"),
            ),
            "cookies": _cookies_to_payload(client.cookies),
            "expires_at": (datetime.now(UTC) + timedelta(minutes=3)).isoformat(),
        }


async def poll_mooc_qr_login_session(session_payload: dict[str, Any]) -> dict[str, Any]:
    timeout = httpx.Timeout(25.0, connect=15.0)
    async with httpx.AsyncClient(timeout=timeout, headers=_HEADERS_BASE, follow_redirects=True) as client:
        _apply_cookie_payload(client, session_payload.get("cookies"))
        response = await client.get(
            _MOOC_QR_POLL_URL,
            params={"pollKey": session_payload.get("poll_key", "")},
            headers={**_HEADERS_BASE, "Referer": f"{_BASE}/member/login.htm"},
        )
        response.raise_for_status()
        payload = response.json()
        if payload.get("code") not in (0, None, ""):
            raise ValueError(payload.get("message") or "MOOC 二维码轮询失败")

        result = payload.get("result") or {}
        code_status = int(result.get("codeStatus") or 0)
        token = str(result.get("token") or "").strip()

        if code_status in {0, 1, 4}:
            return {
                "state": "pending",
                "code_status": code_status,
                "raw": payload,
                "cookies": _cookies_to_payload(client.cookies),
            }

        if code_status == 3:
            return {
                "state": "expired",
                "code_status": code_status,
                "raw": payload,
                "cookies": _cookies_to_payload(client.cookies),
                "message": "MOOC 二维码已失效",
            }

        if code_status == 2 and token:
            exchange_response = await client.get(
                _MOOC_QR_CHANGE_COOKIE_URL,
                params={
                    "token": token,
                    "returnUrl": _mooc_qr_exchange_return_url(),
                },
                headers={**_HEADERS_BASE, "Referer": f"{_BASE}/member/login.htm"},
            )
            exchange_response.raise_for_status()
            return {
                "state": "confirmed",
                "code_status": code_status,
                "raw": payload,
                "cookies": _cookies_to_payload(client.cookies),
            }

        return {
            "state": "pending",
            "code_status": code_status,
            "raw": payload,
            "cookies": _cookies_to_payload(client.cookies),
        }


async def _login_via_web_form(
    client: httpx.AsyncClient,
    username: str,
    password: str,
) -> dict[str, Any]:
    response = await client.post(
        _CURRENT_WEB_LOGIN_URL,
        data={
            "returnUrl": _b64(_DEFAULT_RETURN_URL),
            "failUrl": _b64(_DEFAULT_FAIL_URL),
            "saveLogin": "true",
            "oauthType": "",
            "username": username,
            "passwd": password,
        },
        headers={
            **_HEADERS_BASE,
            "Content-Type": "application/x-www-form-urlencoded",
            "Referer": f"{_BASE}/member/ursLogin.htm",
        },
        follow_redirects=False,
    )

    location = str(response.headers.get("location") or "").strip()
    if response.status_code in {301, 302, 303, 307, 308}:
        if "errorCode=-1" in location:
            raise ValueError("MOOC 登录失败: 账号或密码错误")
        if location:
            await client.get(location)

    cookies = dict(client.cookies)
    if not _has_logged_in_session(cookies):
        raise ValueError("MOOC 登录失败: 账号或密码错误")

    return {
        "cookies": cookies,
        "csrf_key": _extract_csrf_from_cookies(cookies),
        "login_mode": "web_form",
    }


async def _login_via_cellphone_form(
    client: httpx.AsyncClient,
    username: str,
    password: str,
) -> dict[str, Any]:
    response = await client.post(
        _CELLPHONE_LOGIN_URL,
        data={
            "mobile": username,
            "password": _hash_cellphone_password(username, password),
            "saveFlag": "true",
            "returnUrl": _b64(_DEFAULT_RETURN_URL),
        },
        headers={
            **_HEADERS_BASE,
            "Referer": f"{_BASE}/member/ursLogin.htm",
            "X-Requested-With": "XMLHttpRequest",
        },
    )
    response.raise_for_status()

    payload = response.json()
    code = payload.get("code")
    if code not in (0, None, ""):
        message = payload.get("message") or payload.get("msg") or f"code={code}"
        raise ValueError(f"MOOC 手机号登录失败: {message}")

    redirect_url = payload.get("result") or payload.get("data") or ""
    if isinstance(redirect_url, str) and redirect_url.startswith("http"):
        await client.get(redirect_url)

    cookies = dict(client.cookies)
    if not _has_logged_in_session(cookies):
        raise ValueError("MOOC 手机号登录失败: 未建立有效会话")

    return {
        "cookies": cookies,
        "csrf_key": _extract_csrf_from_cookies(cookies),
        "login_mode": "cellphone_form",
    }


def _build_login_attempts(username: str, password: str) -> list[dict[str, Any]]:
    attempts: list[dict[str, Any]] = [
        {
            "name": "web_form",
            "runner": _login_via_web_form,
            "username": username,
            "password": password,
        }
    ]
    if _looks_like_phone_number(username):
        attempts.append(
            {
                "name": "cellphone_form",
                "runner": _login_via_cellphone_form,
                "username": username,
                "password": password,
            }
        )
    return attempts


async def login_mooc_browser_session(username: str, password: str) -> dict[str, Any]:
    frontend_dir = _frontend_dir()
    script_path = _browser_login_script()
    if not script_path.exists():
        raise RuntimeError(f"MOOC browser login script not found: {script_path}")

    env = os.environ.copy()
    env["MOOC_USERNAME"] = username
    env["MOOC_PASSWORD"] = password
    env.setdefault("MOOC_BROWSER_HEADLESS", "true")
    env.setdefault("MOOC_BROWSER_TIMEOUT_MS", "120000")

    process = await asyncio.create_subprocess_exec(
        "node",
        str(script_path),
        cwd=str(frontend_dir),
        env=env,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await process.communicate()
    stdout_text = stdout.decode("utf-8", errors="replace").strip()
    stderr_text = stderr.decode("utf-8", errors="replace").strip()

    if process.returncode != 0:
        detail = stderr_text or stdout_text or f"exit code {process.returncode}"
        raise RuntimeError(f"MOOC browser login failed: {detail}")

    try:
        payload = json.loads(stdout_text)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"MOOC browser login returned invalid JSON: {stdout_text}") from exc

    if not payload.get("success"):
        raise ValueError(str(payload.get("error") or "MOOC browser login failed"))

    cookies = _cookies_to_payload(payload.get("cookies") or [])
    if not cookies:
        raise ValueError("MOOC browser login succeeded but returned no cookies")

    return {
        "cookies": cookies,
        "bound_username": username,
        "auth_mode": "browser",
        "login_mode": payload.get("login_mode", "browser"),
        "bound_at": payload.get("bound_at", ""),
    }


async def login_mooc(username: str, password: str) -> dict[str, Any]:
    """
    登录 icourse163.org，返回 {cookies, open_uid, nickname, csrf_key}。
    优先走现网站内登录表单，手机号账号额外尝试手机登录接口。
    """
    errors: list[str] = []
    for attempt in _build_login_attempts(username, password):
        async with httpx.AsyncClient(
            follow_redirects=True,
            timeout=20.0,
            headers=_HEADERS_BASE,
        ) as client:
            await _warmup_login_pages(client)
            try:
                login_result = await attempt["runner"](client, attempt["username"], attempt["password"])
                cookies = dict(client.cookies)
                csrf_key = login_result.get("csrf_key") or _extract_csrf_from_cookies(cookies)
                if not csrf_key:
                    page_resp = await client.get(_BASE + "/member/index.htm")
                    m = re.search(r'window\._csrf\s*=\s*["\']([^"\']+)["\']', page_resp.text)
                    if not m:
                        m = re.search(r'"csrfKey"\s*:\s*"([^"]+)"', page_resp.text)
                    csrf_key = m.group(1) if m else ""

                user_info = await _fetch_user_info(client, csrf_key)
                return {
                    "cookies": cookies,
                    "csrf_key": csrf_key,
                    "open_uid": user_info.get("userId") or user_info.get("openUid") or "",
                    "nickname": user_info.get("nickname") or user_info.get("realName") or username,
                    "login_mode": login_result.get("login_mode", attempt["name"]),
                }
            except ValueError as exc:
                errors.append(str(exc))
            except Exception as exc:
                errors.append(f"{attempt['name']}: {exc}")

    joined = "；".join(errors) if errors else "未知错误"
    raise ValueError(joined)


async def _fetch_user_info(client: httpx.AsyncClient, csrf_key: str) -> dict:
    """从已登录 session 获取用户基本信息。"""
    try:
        resp = await client.post(
            _BASE + "/web/j/userController.getUserInfo.rpc",
            params={"csrfKey": csrf_key},
            headers={**_HEADERS_BASE, "X-Requested-With": "XMLHttpRequest"},
        )
        data = resp.json()
        return data.get("result") or data.get("data") or data or {}
    except Exception:
        return {}


async def scrape_mooc_snapshot_with_session(session_payload: dict[str, Any]) -> dict[str, Any]:
    timeout = httpx.Timeout(25.0, connect=15.0)
    async with httpx.AsyncClient(timeout=timeout, headers=_HEADERS_BASE, follow_redirects=True) as client:
        _apply_cookie_payload(client, session_payload.get("cookies"))
        try:
            await client.get(f"{_BASE}/member/index.htm")
        except Exception:
            pass

        cookies = dict(client.cookies)
        if not _has_logged_in_session(cookies):
            raise ValueError("MOOC 会话已失效，请重新绑定浏览器登录会话")

        csrf_key = session_payload.get("csrf_key") or _extract_csrf_from_cookies(cookies)
        user_info = await _fetch_user_info(client, csrf_key)
        courses = await fetch_enrolled_courses(cookies, csrf_key)

        if not user_info and not courses:
            raise ValueError("MOOC 会话未能获取到用户信息或课程数据，请重新绑定")

        open_uid = str(user_info.get("userId") or user_info.get("openUid") or "")
        nickname = user_info.get("nickname") or user_info.get("realName") or session_payload.get("bound_username") or ""

        return {
            "courses": courses,
            "learning_progress": [
                {
                    "course_id": c["course_id"],
                    "course_name": c["course_name"],
                    "term_id": c["term_id"],
                    "progress": c["progress"],
                    "launch_url": c["launch_url"],
                }
                for c in courses
            ],
            "scores": [
                {
                    "term_id": c["term_id"],
                    "open_uid": open_uid,
                    "term_score": c["score"],
                    "assignment_score": 0,
                    "exam_score": 0,
                }
                for c in courses
            ],
            "synced_login_id": session_payload.get("bound_username") or "",
            "synced_open_uid": open_uid,
            "synced_nickname": nickname,
            "teacher_stats": {},
            "auth_mode": session_payload.get("auth_mode") or "browser",
        }


async def fetch_enrolled_courses(
    cookies: dict[str, str],
    csrf_key: str,
) -> list[dict[str, Any]]:
    """
    抓取已登录用户的在学课程列表。
    返回: [{course_id, course_name, term_id, progress, score, launch_url}]
    """
    csrf_value = csrf_key or _extract_csrf_from_cookies(cookies)
    async with httpx.AsyncClient(
        follow_redirects=True,
        timeout=20.0,
        headers=_HEADERS_BASE,
        cookies=cookies,
    ) as client:
        courses: list[dict] = []

        try:
            resp = await client.post(
                _BASE + "/web/j/learnerCourseController.getLearnerCourseList.rpc",
                params={"csrfKey": csrf_value},
                data={"pageIndex": 1, "pageSize": 50},
                headers={**_HEADERS_BASE, "X-Requested-With": "XMLHttpRequest"},
            )
            payload = resp.json()
            items = (
                payload.get("result", {}).get("list")
                or payload.get("result", {}).get("termDtos")
                or payload.get("data", {}).get("list")
                or []
            )
            for item in items:
                courses.append(_normalize_rpc_course(item))
        except Exception:
            pass

        if not courses:
            try:
                resp = await client.post(
                    _BASE + "/web/j/courseController.getMyCourseList.rpc",
                    params={"csrfKey": csrf_value},
                    data={"pageIndex": 1, "pageSize": 50, "orderType": 1},
                    headers={**_HEADERS_BASE, "X-Requested-With": "XMLHttpRequest"},
                )
                payload = resp.json()
                items = (
                    payload.get("result", {}).get("list")
                    or payload.get("result", [])
                    or []
                )
                for item in items:
                    courses.append(_normalize_rpc_course(item))
            except Exception:
                pass

        if not courses:
            courses = await _scrape_courses_from_page(client, csrf_value)

        return courses


def _normalize_rpc_course(item: dict) -> dict:
    """统一 RPC 返回的各种字段名。"""
    course_id = (
        item.get("courseId")
        or item.get("course_id")
        or item.get("id")
        or ""
    )
    term_id = item.get("termId") or item.get("term_id") or ""
    course_name = (
        item.get("courseName")
        or item.get("course_name")
        or item.get("name")
        or "未知课程"
    )
    progress_raw = (
        item.get("learningProgress")
        or item.get("progress")
        or item.get("learnProcess")
        or 0
    )
    try:
        progress = round(float(progress_raw))
    except (TypeError, ValueError):
        progress = 0

    score_raw = item.get("score") or item.get("termScore") or item.get("finalScore") or 0
    try:
        score = round(float(score_raw))
    except (TypeError, ValueError):
        score = 0

    launch_url = (
        item.get("termLearnUrl")
        or item.get("learnUrl")
        or item.get("launch_url")
        or (f"https://www.icourse163.org/learn/{course_id}" if course_id else "")
    )

    return {
        "course_id": str(course_id),
        "course_name": course_name,
        "term_id": str(term_id),
        "progress": progress,
        "score": score,
        "launch_url": launch_url,
    }


async def _scrape_courses_from_page(
    client: httpx.AsyncClient,
    csrf_key: str,
) -> list[dict]:
    """从个人中心页面 HTML 中提取课程数据。"""
    try:
        resp = await client.get(_BASE + "/member/index.htm")
        html = resp.text

        patterns = [
            r'window\.__INITIAL_STATE__\s*=\s*({.+?});\s*</script>',
            r'var\s+courseList\s*=\s*(\[.+?\]);\s*\n',
            r'"termDtos"\s*:\s*(\[.+?\])',
        ]
        for pattern in patterns:
            m = re.search(pattern, html, re.DOTALL)
            if m:
                try:
                    data = json.loads(m.group(1))
                    if isinstance(data, list):
                        return [_normalize_rpc_course(i) for i in data]
                    for key in ("termDtos", "courseList", "list", "courses"):
                        items = data.get(key) if isinstance(data, dict) else None
                        if items:
                            return [_normalize_rpc_course(i) for i in items]
                except Exception:
                    continue
    except Exception:
        pass
    return []


async def scrape_mooc_snapshot(username: str, password: str) -> dict:
    """
    完整流程：登录 -> 抓课程 -> 返回与 mooc_snapshot.json 兼容的结果。
    """
    login_result = await login_mooc(username, password)
    cookies = login_result["cookies"]
    csrf_key = login_result["csrf_key"]
    open_uid = str(login_result.get("open_uid") or "")
    nickname = login_result.get("nickname") or username

    courses = await fetch_enrolled_courses(cookies, csrf_key)

    return {
        "courses": courses,
        "learning_progress": [
            {
                "course_id": c["course_id"],
                "course_name": c["course_name"],
                "term_id": c["term_id"],
                "progress": c["progress"],
                "launch_url": c["launch_url"],
            }
            for c in courses
        ],
        "scores": [
            {
                "term_id": c["term_id"],
                "open_uid": open_uid,
                "term_score": c["score"],
                "assignment_score": 0,
                "exam_score": 0,
            }
            for c in courses
        ],
        "synced_login_id": username,
        "synced_open_uid": open_uid,
        "synced_nickname": nickname,
        "teacher_stats": {},
        "login_mode": login_result.get("login_mode", ""),
    }
