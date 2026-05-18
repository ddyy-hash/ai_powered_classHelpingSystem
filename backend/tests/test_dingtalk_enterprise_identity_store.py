from pathlib import Path
from uuid import uuid4

from services.adapt.gateway.dingtalk_app_store import (
    bind_dingtalk_identity,
    get_bound_identity_for_user,
    get_platform_user_by_union_id,
    save_org_snapshot,
    get_org_snapshot,
)


def _sandbox_path(name: str) -> Path:
    root = Path(__file__).resolve().parent / "_tmp_dingtalk_enterprise" / uuid4().hex
    root.mkdir(parents=True, exist_ok=True)
    return root / name


def test_bind_dingtalk_identity_round_trips(monkeypatch):
    identity_file = _sandbox_path("identities.json")
    org_file = _sandbox_path("org.json")
    monkeypatch.setattr("services.adapt.gateway.dingtalk_app_store.DINGTALK_IDENTITY_FILE", identity_file)
    monkeypatch.setattr("services.adapt.gateway.dingtalk_app_store.DINGTALK_ORG_SNAPSHOT_FILE", org_file)

    record = bind_dingtalk_identity(
        union_id="union-1",
        open_id="open-1",
        platform_user_id="user-1",
        actor_user_id="admin-1",
        profile={"nick": "张老师", "mobile": "13800000000"},
    )

    assert record["platform_user_id"] == "user-1"
    assert record["union_id"] == "union-1"
    assert get_platform_user_by_union_id("union-1") == "user-1"
    assert get_bound_identity_for_user("user-1")["profile"]["nick"] == "张老师"


def test_save_org_snapshot_persists_departments_and_users(monkeypatch):
    identity_file = _sandbox_path("identities.json")
    org_file = _sandbox_path("org.json")
    monkeypatch.setattr("services.adapt.gateway.dingtalk_app_store.DINGTALK_IDENTITY_FILE", identity_file)
    monkeypatch.setattr("services.adapt.gateway.dingtalk_app_store.DINGTALK_ORG_SNAPSHOT_FILE", org_file)

    save_org_snapshot(
        departments=[{"dept_id": "1", "name": "高一数学组"}],
        users=[{"userid": "u1", "name": "张老师", "dept_id_list": ["1"]}],
        actor_user_id="admin-1",
    )

    snapshot = get_org_snapshot()
    assert snapshot["departments"][0]["name"] == "高一数学组"
    assert snapshot["users"][0]["userid"] == "u1"
    assert snapshot["updated_by"] == "admin-1"
