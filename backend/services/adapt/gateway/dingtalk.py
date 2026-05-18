from __future__ import annotations

import base64
import hashlib
import hmac
import time
from typing import Any
from urllib.parse import quote_plus

import httpx


def build_dingtalk_robot_signed_url(
    webhook_url: str,
    sign_secret: str | None,
    *,
    timestamp_ms: int | None = None,
) -> str:
    if not sign_secret:
        return webhook_url

    timestamp_ms = timestamp_ms or int(time.time() * 1000)
    string_to_sign = f"{timestamp_ms}\n{sign_secret}"
    digest = hmac.new(
        sign_secret.encode("utf-8"),
        string_to_sign.encode("utf-8"),
        digestmod=hashlib.sha256,
    ).digest()
    sign = quote_plus(base64.b64encode(digest))
    separator = "&" if "?" in webhook_url else "?"
    return f"{webhook_url}{separator}timestamp={timestamp_ms}&sign={sign}"


def build_dingtalk_robot_message(
    *,
    title: str,
    text: str,
    keyword: str | None = None,
    message_type: str = "markdown",
    action_card: dict[str, Any] | None = None,
) -> dict[str, Any]:
    normalized_title = f"[{keyword}] {title}" if keyword else title
    normalized_text = f"### {normalized_title}\n\n{text}"

    if message_type == "action_card":
        config = action_card or {}
        buttons = config.get("buttons") or []
        action_card_payload = {
            "title": normalized_title,
            "text": normalized_text,
            "btnOrientation": config.get("btn_orientation", "0"),
            "hideAvatar": config.get("hide_avatar", "0"),
        }
        if buttons:
            action_card_payload["btns"] = [
                {
                    "title": item.get("title", "查看详情"),
                    "actionURL": item.get("url", ""),
                }
                for item in buttons
            ]
        else:
            action_card_payload["singleTitle"] = config.get("single_title", "查看详情")
            action_card_payload["singleURL"] = config.get("single_url", "")
        return {
            "msgtype": "actionCard",
            "actionCard": action_card_payload,
        }

    return {
        "msgtype": "markdown",
        "markdown": {
            "title": normalized_title,
            "text": normalized_text,
        },
    }


async def send_dingtalk_robot_message(
    *,
    webhook_url: str,
    sign_secret: str | None,
    title: str,
    text: str,
    keyword: str | None = None,
    message_type: str = "markdown",
    action_card: dict[str, Any] | None = None,
) -> dict[str, Any]:
    target_url = build_dingtalk_robot_signed_url(webhook_url, sign_secret)
    payload = build_dingtalk_robot_message(
        title=title,
        text=text,
        keyword=keyword,
        message_type=message_type,
        action_card=action_card,
    )

    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.post(target_url, json=payload)
        response.raise_for_status()
        data = response.json()

    errcode = data.get("errcode", 0)
    success = errcode == 0

    return {
        "success": success,
        "status_code": response.status_code,
        "errcode": errcode,
        "errmsg": data.get("errmsg", ""),
        "payload": payload,
    }
