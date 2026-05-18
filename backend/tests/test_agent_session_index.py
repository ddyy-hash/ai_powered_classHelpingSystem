from pathlib import Path

from services.agent.crud.session_index import (
    delete_session_bundle,
    list_session_summaries,
    load_session_bundle,
    save_session_bundle,
)


def test_save_and_list_agent_sessions(tmp_path: Path):
    save_session_bundle(
      sessions_dir=tmp_path,
      session_id="agent_demo_1",
      messages=[
          {"role": "user", "content": "请解释知识图谱", "time": "2026-04-10T10:00:00"},
          {"role": "assistant", "content": "当然可以", "time": "2026-04-10T10:01:00"},
      ],
      metadata={"student_id": "stu_1", "agent_id": "demo"},
    )

    save_session_bundle(
      sessions_dir=tmp_path,
      session_id="agent_demo_2",
      messages=[
          {"role": "user", "content": "第二个会话", "time": "2026-04-10T11:00:00"},
      ],
      metadata={"student_id": "stu_2", "agent_id": "demo"},
    )

    summaries = list_session_summaries(tmp_path, student_id="stu_1", agent_id="demo")

    assert len(summaries) == 1
    assert summaries[0]["session_id"] == "agent_demo_1"
    assert summaries[0]["title"] == "请解释知识图谱"
    assert summaries[0]["message_count"] == 2


def test_load_and_delete_agent_session_bundle(tmp_path: Path):
    save_session_bundle(
      sessions_dir=tmp_path,
      session_id="agent_demo_1",
      messages=[{"role": "user", "content": "hello", "time": "2026-04-10T10:00:00"}],
      metadata={"student_id": "stu_1", "agent_id": "demo"},
    )

    bundle = load_session_bundle(tmp_path, "agent_demo_1")
    assert bundle["session_id"] == "agent_demo_1"
    assert bundle["messages"][0]["content"] == "hello"

    deleted = delete_session_bundle(tmp_path, "agent_demo_1")
    assert deleted is True
    assert load_session_bundle(tmp_path, "agent_demo_1") is None
