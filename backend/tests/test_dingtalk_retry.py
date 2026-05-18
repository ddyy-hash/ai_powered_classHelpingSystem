import asyncio

from services.adapt.gateway.retry import run_with_retry


def test_run_with_retry_retries_until_success():
    attempts = {"count": 0}

    async def flaky():
        attempts["count"] += 1
        if attempts["count"] < 3:
            raise RuntimeError("temporary failure")
        return {"success": True}

    result = asyncio.run(run_with_retry(flaky, max_attempts=3, base_delay_seconds=0))

    assert attempts["count"] == 3
    assert result["success"] is True


def test_run_with_retry_returns_last_error_when_exhausted():
    async def always_fail():
        raise RuntimeError("permanent failure")

    result = asyncio.run(run_with_retry(always_fail, max_attempts=2, base_delay_seconds=0))

    assert result["success"] is False
    assert "permanent failure" in result["error"]
    assert result["attempts"] == 2
