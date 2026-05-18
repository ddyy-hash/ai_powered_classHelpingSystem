from common.models.response import UserResponse
from services.base.model_credentials.main import should_bootstrap_admin_default


def make_user(role: str = "admin") -> UserResponse:
    return UserResponse(
        id="admin-user-id",
        username="platform_admin_0411",
        email="platform_admin_0411@example.com",
        role=role,
        status="active",
        roles=[role],
        permissions=[],
    )


def test_should_bootstrap_admin_kimi_binding_when_system_key_exists():
    assert should_bootstrap_admin_default(
        current_user=make_user(),
        provider="kimi",
        has_record=False,
        system_api_key="sk-demo-key",
    ) is True


def test_should_not_bootstrap_non_admin_or_existing_record():
    assert should_bootstrap_admin_default(
        current_user=make_user(role="student"),
        provider="kimi",
        has_record=False,
        system_api_key="sk-demo-key",
    ) is False

    assert should_bootstrap_admin_default(
        current_user=make_user(),
        provider="kimi",
        has_record=True,
        system_api_key="sk-demo-key",
    ) is False
