from __future__ import annotations

import hashlib
import secrets
import time
from collections import deque
from urllib.parse import quote

import httpx


def build_dingtalk_auth_url(*, app_key: str, redirect_uri: str, state: str) -> str:
    return (
        "https://login.dingtalk.com/oauth2/auth?"
        f"redirect_uri={quote(redirect_uri, safe='')}&"
        f"response_type=code&client_id={quote(app_key, safe='')}&scope=openid&state={quote(state, safe='')}"
    )


async def fetch_app_access_token(*, app_key: str, app_secret: str) -> str:
    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.post(
            "https://api.dingtalk.com/v1.0/oauth2/accessToken",
            json={"appKey": app_key, "appSecret": app_secret},
        )
        response.raise_for_status()
        payload = response.json()
    return payload.get("accessToken") or payload.get("access_token") or ""


async def exchange_auth_code_for_user_identity(*, app_key: str, app_secret: str, code: str) -> dict:
    async with httpx.AsyncClient(timeout=20.0) as client:
        token_response = await client.post(
            "https://api.dingtalk.com/v1.0/oauth2/userAccessToken",
            json={
                "clientId": app_key,
                "clientSecret": app_secret,
                "code": code,
                "grantType": "authorization_code",
            },
        )
        token_response.raise_for_status()
        token_payload = token_response.json()
        user_access_token = token_payload.get("accessToken") or token_payload.get("access_token") or ""

        user_response = await client.get(
            "https://api.dingtalk.com/v1.0/contact/users/me",
            headers={"x-acs-dingtalk-access-token": user_access_token},
        )
        user_response.raise_for_status()
        user_payload = user_response.json()

    return {
        "union_id": user_payload.get("unionId") or user_payload.get("union_id") or "",
        "open_id": user_payload.get("openId") or user_payload.get("open_id") or "",
        "nick": user_payload.get("nick") or user_payload.get("name") or "",
        "mobile": user_payload.get("mobile") or "",
        "userid": user_payload.get("userid") or user_payload.get("userId") or "",
        "raw": user_payload,
    }


async def sync_dingtalk_departments_and_users(*, app_key: str, app_secret: str, root_dept_id: int = 1) -> dict:
    access_token = await fetch_app_access_token(app_key=app_key, app_secret=app_secret)
    departments: list[dict] = []
    users: list[dict] = []
    queue: deque[int] = deque([int(root_dept_id)])
    seen_depts: set[int] = set()

    async with httpx.AsyncClient(timeout=20.0) as client:
        while queue:
            dept_id = queue.popleft()
            if dept_id in seen_depts:
                continue
            seen_depts.add(dept_id)

            dept_response = await client.post(
                f"https://oapi.dingtalk.com/topapi/v2/department/listsub?access_token={quote(access_token, safe='')}",
                json={"dept_id": dept_id},
            )
            dept_response.raise_for_status()
            dept_payload = dept_response.json()
            for item in dept_payload.get("result", []) or []:
                departments.append(item)
                next_id = item.get("dept_id")
                if next_id is not None:
                    queue.append(int(next_id))

            user_response = await client.post(
                f"https://oapi.dingtalk.com/topapi/v2/user/list?access_token={quote(access_token, safe='')}",
                json={"dept_id": dept_id, "cursor": 0, "size": 100},
            )
            user_response.raise_for_status()
            user_payload = user_response.json()
            result = user_payload.get("result", {}) or {}
            users.extend(result.get("list", []) or [])

    return {
        "departments": departments,
        "users": users,
        "access_token": access_token,
    }


# JSAPI ticket 按应用缓存，减少重复请求并避免频繁触发平台限流。

# 缓存结构：`(ticket_str, expire_epoch)`
_jsapi_ticket_cache: dict[str, tuple[str, float]] = {}


async def fetch_jsapi_ticket(*, app_key: str, app_secret: str) -> str:
    """
    获取企业应用的 JSAPI ticket。

    钉钉返回的 ticket 默认有效期约为 7200 秒。
    这里会按 app_key 做本地缓存，并提前 5 分钟刷新。
    """
    now = time.time()
    cached = _jsapi_ticket_cache.get(app_key)
    if cached and cached[1] > now + 300:
        return cached[0]

    access_token = await fetch_app_access_token(app_key=app_key, app_secret=app_secret)
    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.get(
            "https://oapi.dingtalk.com/get_jsapi_ticket",
            params={"access_token": access_token},
        )
        response.raise_for_status()
        payload = response.json()

    if payload.get("errcode", 0) != 0:
        raise RuntimeError(
            f"DingTalk get_jsapi_ticket failed: "
            f"errcode={payload.get('errcode')} errmsg={payload.get('errmsg')}"
        )

    ticket: str = payload["ticket"]
    expires_in: int = int(payload.get("expires_in", 7200))
    _jsapi_ticket_cache[app_key] = (ticket, now + expires_in)
    return ticket


def sign_jsapi(*, ticket: str, nonce_str: str, timestamp: int, url: str) -> str:
    """生成 JSAPI 签名。"""
    parts = [
        f"jsapi_ticket={ticket}",
        f"noncestr={nonce_str}",
        f"timestamp={timestamp}",
        f"url={url}",
    ]
    string1 = "&".join(sorted(parts))
    return hashlib.sha1(string1.encode("utf-8")).hexdigest()


async def get_jsapi_config(*, app_key: str, app_secret: str, corp_id: str, url: str) -> dict:
    """生成前端 `dd.config()` 所需配置。"""
    ticket = await fetch_jsapi_ticket(app_key=app_key, app_secret=app_secret)
    nonce_str = secrets.token_hex(8)
    timestamp = int(time.time())
    signature = sign_jsapi(ticket=ticket, nonce_str=nonce_str, timestamp=timestamp, url=url)
    return {
        "agentId":   app_key,   # 企业内部应用场景下，dd.config 直接使用 AppKey 作为 agentId
        "corpId":    corp_id,
        "timeStamp": timestamp,
        "nonceStr":  nonce_str,
        "signature": signature,
    }
