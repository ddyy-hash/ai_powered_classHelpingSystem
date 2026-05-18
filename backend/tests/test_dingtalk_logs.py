from pathlib import Path
from uuid import uuid4

from services.adapt.gateway.logs import (
    append_delivery_log,
    list_delivery_logs,
)


def test_append_and_list_delivery_logs():
    sandbox_dir = Path(__file__).resolve().parent / "_tmp_dingtalk_logs" / uuid4().hex
    sandbox_dir.mkdir(parents=True, exist_ok=True)
    log_file = sandbox_dir / "dingtalk_logs.json"

    append_delivery_log(
        log_file,
        {
            "platform": "dingtalk",
            "event_type": "warning_summary",
            "success": True,
            "message": "ok",
        },
    )
    append_delivery_log(
        log_file,
        {
            "platform": "dingtalk",
            "event_type": "homework_review_completed",
            "success": False,
            "message": "retrying",
        },
    )

    items = list_delivery_logs(log_file)

    assert len(items) == 2
    assert items[0]["event_type"] == "homework_review_completed"
    assert items[1]["event_type"] == "warning_summary"
