"""Tests for staff authentication, refresh token rotation, RBAC, and provisioning."""

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import UserRole
from app.core.exceptions import DuplicateError
from app.modules.auth.models import LoginHistory
from app.modules.users.models import User
from app.modules.users.schemas import StaffCreate
from app.modules.users.service import create_staff_user, reset_staff_password
from tests.conftest import auth_headers


async def test_telecaller_and_astrologer_login_and_me(
    client: AsyncClient,
    db_session: AsyncSession,
    telecaller_user: User,
    astrologer_user: User,
) -> None:
    tel_login = await client.post(
        "/api/v1/auth/login",
        json={"email": telecaller_user.email, "password": "TelePassword123!"},
    )
    assert tel_login.status_code == 200
    tel_data = tel_login.json()
    assert tel_data["user"]["role"] == "telecaller"
    assert "access_token" in tel_data and "refresh_token" in tel_data

    me_resp = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {tel_data['access_token']}"},
    )
    assert me_resp.status_code == 200
    assert me_resp.json()["employee_code"] == "TEL001"

    ast_login = await client.post(
        "/api/v1/auth/login",
        json={"email": astrologer_user.email, "password": "AstroPassword123!"},
    )
    assert ast_login.status_code == 200
    assert ast_login.json()["user"]["role"] == "astrologer"

    history = (await db_session.execute(select(LoginHistory))).scalars().all()
    assert len(history) == 2
    assert all(item.success for item in history)


async def test_invalid_login_records_failure(
    client: AsyncClient,
    db_session: AsyncSession,
    telecaller_user: User,
) -> None:
    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": telecaller_user.email, "password": "WrongPassword!"},
    )
    assert resp.status_code == 401
    body = resp.json()
    assert body["success"] is False
    assert body["error"]["code"] == "INVALID_CREDENTIALS"

    history = (await db_session.execute(select(LoginHistory))).scalars().all()
    assert len(history) == 1
    assert history[0].success is False


async def test_refresh_token_rotation_and_reuse_detection(
    client: AsyncClient,
    telecaller_user: User,
) -> None:
    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"email": telecaller_user.email, "password": "TelePassword123!"},
    )
    first_refresh = login_resp.json()["refresh_token"]

    rotate_resp = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": first_refresh},
    )
    assert rotate_resp.status_code == 200
    second_refresh = rotate_resp.json()["refresh_token"]
    assert second_refresh != first_refresh

    # Reusing the rotated token must fail and revoke active sessions
    reuse_resp = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": first_refresh},
    )
    assert reuse_resp.status_code == 401

    # New refresh token should now also be revoked due to reuse safeguard
    blocked_resp = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": second_refresh},
    )
    assert blocked_resp.status_code == 401


async def test_logout_and_change_password(
    client: AsyncClient,
    telecaller_user: User,
) -> None:
    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"email": telecaller_user.email, "password": "TelePassword123!"},
    )
    access_token = login_resp.json()["access_token"]
    refresh_token = login_resp.json()["refresh_token"]
    headers = {"Authorization": f"Bearer {access_token}"}

    change_resp = await client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={
            "current_password": "TelePassword123!",
            "new_password": "NewStrongPassword99!",
        },
    )
    assert change_resp.status_code == 200

    # Refresh token should be invalidated after password change
    refresh_after = await client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token},
    )
    assert refresh_after.status_code == 401

    # Login with new password succeeds, then logout revokes token
    new_login = await client.post(
        "/api/v1/auth/login",
        json={"email": telecaller_user.email, "password": "NewStrongPassword99!"},
    )
    assert new_login.status_code == 200
    logout_resp = await client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {new_login.json()['access_token']}"},
        json={"refresh_token": new_login.json()["refresh_token"]},
    )
    assert logout_resp.status_code == 200


async def test_role_permissions_and_staff_provisioning(
    client: AsyncClient,
    db_session: AsyncSession,
    telecaller_user: User,
    astrologer_user: User,
) -> None:
    tel_headers = await auth_headers(client, telecaller_user.email, "TelePassword123!")
    ast_headers = await auth_headers(client, astrologer_user.email, "AstroPassword123!")

    # Telecaller cannot access astrologer dashboard; Astrologer cannot access telecaller dashboard
    assert (await client.get("/api/v1/astrologer/dashboard", headers=tel_headers)).status_code == 403
    assert (await client.get("/api/v1/telecaller/dashboard", headers=ast_headers)).status_code == 403
    assert (await client.get("/api/v1/telecaller/dashboard", headers=tel_headers)).status_code == 200
    assert (await client.get("/api/v1/astrologer/dashboard", headers=ast_headers)).status_code == 200

    # Duplicate employee provisioning blocked
    with pytest.raises(DuplicateError):
        await create_staff_user(
            db_session,
            StaffCreate(
                employee_code="TEL001",
                full_name="Duplicate",
                email="dup@astrocrm.test",
                mobile="+919876543299",
                password="Password123!",
                role=UserRole.TELECALLER,
            ),
        )

    # Controlled password reset works
    await reset_staff_password(
        db_session, email=telecaller_user.email, new_password="ResetPassword123!"
    )
    reset_login = await client.post(
        "/api/v1/auth/login",
        json={"email": telecaller_user.email, "password": "ResetPassword123!"},
    )
    assert reset_login.status_code == 200
