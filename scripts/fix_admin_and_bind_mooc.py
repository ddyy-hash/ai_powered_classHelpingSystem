#!/usr/bin/env python3
"""
本地辅助脚本：
1. 校验目标平台账号密码是否可用。
2. 登录平台并获取访问令牌。
3. 绑定 MOOC 凭据。
4. 触发 MOOC 同步。
5. 输出同步前后的掌握度记录数量。

运行前请通过环境变量提供参数：
- FIX_MOOC_DATABASE_URL
- FIX_MOOC_API_BASE
- FIX_TARGET_USERNAME
- FIX_TARGET_PASSWORD
- FIX_MOOC_USERNAME
- FIX_MOOC_PASSWORD
"""

import asyncio
import json
import os
import sys

import httpx

sys.path.insert(0, "/srv/ai-edu/backend")

DATABASE_URL = os.getenv("FIX_MOOC_DATABASE_URL", "").strip()
API_BASE = os.getenv("FIX_MOOC_API_BASE", "").strip()

TARGET_USERNAME = os.getenv("FIX_TARGET_USERNAME", "").strip()
TARGET_PASSWORD = os.getenv("FIX_TARGET_PASSWORD", "").strip()

MOOC_USERNAME = os.getenv("FIX_MOOC_USERNAME", "").strip()
MOOC_PASSWORD = os.getenv("FIX_MOOC_PASSWORD", "").strip()


def require_config() -> None:
    required = {
        "FIX_MOOC_DATABASE_URL": DATABASE_URL,
        "FIX_MOOC_API_BASE": API_BASE,
        "FIX_TARGET_USERNAME": TARGET_USERNAME,
        "FIX_TARGET_PASSWORD": TARGET_PASSWORD,
        "FIX_MOOC_USERNAME": MOOC_USERNAME,
        "FIX_MOOC_PASSWORD": MOOC_PASSWORD,
    }
    missing = [name for name, value in required.items() if not value]
    if missing:
        raise SystemExit(f"缺少必要环境变量：{', '.join(missing)}")


async def ensure_password() -> bool:
    """校验数据库中的目标账号密码，必要时自动重置。"""
    from passlib.context import CryptContext
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

    engine = create_async_engine(DATABASE_URL)
    pwd_ctx = CryptContext(schemes=["bcrypt"], deprecated="auto")

    async with AsyncSession(engine) as session:
        result = await session.execute(
            text("SELECT id, hashed_password FROM users WHERE username = :username"),
            {"username": TARGET_USERNAME},
        )
        row = result.fetchone()
        if not row:
            print(f"[错误] 数据库中不存在用户：{TARGET_USERNAME}")
            await engine.dispose()
            return False

        user_id, hashed_password = row
        print(f"[数据库] 已找到目标用户，ID={user_id}")

        try:
            password_ok = pwd_ctx.verify(TARGET_PASSWORD, hashed_password)
        except Exception as exc:
            password_ok = False
            print(f"[警告] 密码校验失败：{exc}")

        if password_ok:
            print("[数据库] 当前密码可正常使用")
            await engine.dispose()
            return True

        print("[数据库] 当前密码不匹配，开始重置")
        new_hash = pwd_ctx.hash(TARGET_PASSWORD)
        await session.execute(
            text("UPDATE users SET hashed_password = :hashed_password WHERE username = :username"),
            {"hashed_password": new_hash, "username": TARGET_USERNAME},
        )
        await session.commit()
        print("[数据库] 密码重置完成")

    await engine.dispose()
    return True


async def run_http_steps() -> None:
    """调用平台接口并输出同步结果。"""
    async with httpx.AsyncClient(base_url=API_BASE, timeout=60) as client:
        print("\n[接口] 正在登录目标账号")
        response = await client.post(
            "/auth/login",
            json={"username": TARGET_USERNAME, "password": TARGET_PASSWORD},
        )
        if response.status_code != 200:
            print(f"[错误] 登录失败：{response.status_code} {response.text}")
            return

        token = response.json().get("access_token")
        headers = {"Authorization": f"Bearer {token}"}
        print("[接口] 登录成功")

        from sqlalchemy import text
        from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

        engine = create_async_engine(DATABASE_URL)
        async with AsyncSession(engine) as session:
            before_result = await session.execute(text("SELECT COUNT(*) FROM mastery_records"))
            before_count = before_result.scalar()
        print(f"[数据库] 同步前 mastery_records 数量：{before_count}")

        print("\n[接口] 正在绑定 MOOC 凭据")
        bind_response = await client.post(
            "/adapt/gateway/config/mooc",
            headers=headers,
            json={"username": MOOC_USERNAME, "password": MOOC_PASSWORD},
        )
        print(f"[接口] 绑定结果：{bind_response.status_code} {bind_response.text[:200]}")

        print("\n[接口] 正在触发 MOOC 同步")
        sync_response = await client.post("/adapt/gateway/mooc/sync", headers=headers)
        print(f"[接口] 同步接口响应：{sync_response.status_code}")
        try:
            print(json.dumps(sync_response.json(), ensure_ascii=False, indent=2)[:1500])
        except Exception:
            print(sync_response.text[:500])

        async with AsyncSession(engine) as session:
            after_result = await session.execute(text("SELECT COUNT(*) FROM mastery_records"))
            after_count = after_result.scalar()
        print(f"\n[数据库] 同步后 mastery_records 数量：{after_count}，增量：{after_count - before_count}")

        if after_count > before_count:
            async with AsyncSession(engine) as session:
                latest_result = await session.execute(
                    text(
                        "SELECT student_id, knowledge_point_id, mastery_level, source_type, updated_at "
                        "FROM mastery_records ORDER BY updated_at DESC LIMIT 10"
                    )
                )
                latest_rows = latest_result.fetchall()
            print("\n[数据库] 最新 mastery_records 记录：")
            for row in latest_rows:
                print(
                    f"  student={row[0]}, kp={row[1]}, mastery={row[2]:.3f}, "
                    f"src={row[3]}, at={row[4]}"
                )

        await engine.dispose()

        me_response = await client.get("/auth/me", headers=headers)
        current_user_id = (
            me_response.json().get("data", {}).get("id")
            or me_response.json().get("id")
            or "1"
        )
        print(f"\n[接口] 当前用户 ID：{current_user_id}")

        portrait_response = await client.get(f"/portrait/{current_user_id}/panoramic", headers=headers)
        if portrait_response.status_code == 200:
            portrait_payload = portrait_response.json().get("data", portrait_response.json())
            dimensions = portrait_payload.get("ability_dimensions", [])
            print(f"[接口] has_real_data = {portrait_payload.get('has_real_data')}")
            print(f"[接口] platform_hints = {portrait_payload.get('platform_hints')}")
            print(
                "[接口] ability_dimensions = "
                f"{[f'{item['name']}={item['score']}' for item in dimensions]}"
            )
        else:
            print(f"[错误] 画像接口异常：{portrait_response.status_code} {portrait_response.text[:300]}")


async def main() -> None:
    require_config()
    if not await ensure_password():
        sys.exit(1)
    await run_http_steps()
    print("\n执行完成")


if __name__ == "__main__":
    asyncio.run(main())
