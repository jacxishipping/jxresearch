"""Shared pytest fixtures for isolated DB, storage, OIDC RS256 test JWTs, and API client."""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException
from httpx import ASGITransport, AsyncClient

from apps.api.auth import AuthenticatedPrincipal, Role
from apps.api.main import create_app
from research_engine.core.config import Settings, get_settings
from research_engine.core.storage import LocalObjectStorage
from research_engine.db.session import DatabaseManager, get_db_session


@pytest.fixture(scope="session")
def rsa_keypair() -> tuple[str, str]:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    priv_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode("utf-8")
    pub_pem = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("utf-8")
    return priv_pem, pub_pem


def mint_test_oidc_token(private_pem: str, *, sub: str = "user-1", role: str = "admin") -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": sub,
        "role": role,
        "email": f"{sub}@jxai.test",
        "iss": "https://auth.example.com/realms/jx",
        "aud": "jx-research-engine",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=1)).timestamp()),
    }
    return jwt.encode(payload, private_pem, algorithm="RS256")


@pytest.fixture
async def test_settings(tmp_path: Path) -> Settings:
    db_path = tmp_path / "test.db"
    storage_dir = tmp_path / "storage"
    storage_dir.mkdir(parents=True, exist_ok=True)
    return Settings(
        app_env="test",
        database_url=f"sqlite+aiosqlite:///{db_path}",
        database_sync_url=f"sqlite:///{db_path}",
        local_storage_path=str(storage_dir),
        orchestrator_mode="local",
        api_key_pepper="test-pepper-secret",
    )


@pytest.fixture
async def db_manager(test_settings: Settings) -> AsyncIterator[DatabaseManager]:
    mgr = DatabaseManager(test_settings)
    await mgr.init_schema()
    yield mgr
    await mgr.close()


@pytest.fixture
async def storage(tmp_path: Path) -> LocalObjectStorage:
    return LocalObjectStorage(tmp_path / "obj_storage")


@pytest.fixture
async def api_client(
    test_settings: Settings,
    db_manager: DatabaseManager,
    rsa_keypair: tuple[str, str],
) -> AsyncIterator[AsyncClient]:
    app = create_app(test_settings)
    _, pub_pem = rsa_keypair

    async def _override_session():
        async with db_manager.session_factory() as session:
            yield session

    def _override_oidc(token: str) -> AuthenticatedPrincipal:
        try:
            claims = jwt.decode(
                token,
                pub_pem,
                algorithms=["RS256"],
                audience="jx-research-engine",
                issuer="https://auth.example.com/realms/jx",
            )
            return AuthenticatedPrincipal(
                subject=claims["sub"],
                role=Role(claims["role"]),
                auth_method="oidc_jwt",
                email=claims.get("email"),
            )
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=401, detail=str(exc)) from exc

    app.dependency_overrides[get_db_session] = _override_session
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.state.oidc_verifier = _override_oidc

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as client:
        yield client
