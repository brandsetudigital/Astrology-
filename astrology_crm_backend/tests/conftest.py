"""Shared pytest fixtures for async FastAPI & SQLAlchemy integration tests."""

from collections.abc import AsyncGenerator
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import settings
from app.core.database import Base, get_db
from app.core.enums import UserRole
from app.main import app
from app.modules.users.models import User
from app.modules.users.schemas import StaffCreate
from app.modules.users.service import create_staff_user


@pytest.fixture()
async def db_session(tmp_path: Path) -> AsyncGenerator[AsyncSession, None]:
    """Provide an isolated async SQLite database per test."""
    db_file = tmp_path / "test_crm.db"
    test_engine = create_async_engine(f"sqlite+aiosqlite:///{db_file}", echo=False)
    async_session = async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
        autocommit=False,
    )

    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    original_upload_dir = settings.UPLOAD_DIR
    original_provider = settings.ASTROLOGY_PROVIDER
    settings.UPLOAD_DIR = str(tmp_path / "uploads")
    settings.ASTROLOGY_PROVIDER = "local_astronomy"

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with async_session() as session:
            try:
                yield session
            except Exception:
                await session.rollback()
                raise

    app.dependency_overrides[get_db] = override_get_db

    async with async_session() as session:
        yield session

    app.dependency_overrides.clear()
    settings.UPLOAD_DIR = original_upload_dir
    settings.ASTROLOGY_PROVIDER = original_provider
    await test_engine.dispose()


@pytest.fixture()
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """Return an HTTPX AsyncClient wired to the FastAPI app."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.fixture()
async def telecaller_user(db_session: AsyncSession) -> User:
    return await create_staff_user(
        db_session,
        StaffCreate(
            employee_code="TEL001",
            full_name="Asha Telecaller",
            email="telecaller1@astrocrm.test",
            mobile="+919876543210",
            password="TelePassword123!",
            role=UserRole.TELECALLER,
        ),
    )


@pytest.fixture()
async def telecaller_user_2(db_session: AsyncSession) -> User:
    return await create_staff_user(
        db_session,
        StaffCreate(
            employee_code="TEL002",
            full_name="Vikram Telecaller",
            email="telecaller2@astrocrm.test",
            mobile="+919876543211",
            password="TelePassword123!",
            role=UserRole.TELECALLER,
        ),
    )


@pytest.fixture()
async def astrologer_user(db_session: AsyncSession) -> User:
    return await create_staff_user(
        db_session,
        StaffCreate(
            employee_code="AST001",
            full_name="Pandit Sharma",
            email="astrologer1@astrocrm.test",
            mobile="+919876543212",
            password="AstroPassword123!",
            role=UserRole.ASTROLOGER,
        ),
    )


@pytest.fixture()
async def astrologer_user_2(db_session: AsyncSession) -> User:
    return await create_staff_user(
        db_session,
        StaffCreate(
            employee_code="AST002",
            full_name="Acharya Verma",
            email="astrologer2@astrocrm.test",
            mobile="+919876543213",
            password="AstroPassword123!",
            role=UserRole.ASTROLOGER,
        ),
    )


async def auth_headers(client: AsyncClient, email: str, password: str) -> dict[str, str]:
    """Helper to log in and return Authorization Bearer headers."""
    resp = await client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
