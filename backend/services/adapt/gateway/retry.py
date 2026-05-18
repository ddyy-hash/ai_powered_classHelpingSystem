from __future__ import annotations

import asyncio


async def run_with_retry(func, *, max_attempts: int, base_delay_seconds: float) -> dict:
    last_error = None
    for attempt in range(1, max_attempts + 1):
        try:
            result = await func()
            return {**result, "attempts": attempt}
        except Exception as error:  # pragma: no cover - exercised by tests
            last_error = error
            if attempt < max_attempts:
                await asyncio.sleep(base_delay_seconds * attempt)

    return {
        "success": False,
        "error": str(last_error) if last_error else "unknown error",
        "attempts": max_attempts,
    }
