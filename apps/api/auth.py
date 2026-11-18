"""OIDC/OAuth2 JWT validation, hashed service API key authentication, and RBAC dependencies."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum

import jwt
from fastapi import Depends, HTTPException, Request, Security, status
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from research_engine.core.config import Settings, get_settings
from research_engine.core.security import hash_api_key
from research_engine.db.models import ServiceAPIKey
from research_engine.db.session import get_db_session


class Role(StrEnum):
    ADMIN = "admin"
    OPERATOR = "operator"
    REVIEWER = "reviewer"
    VIEWER = "viewer"


@dataclass
class AuthenticatedPrincipal:
    subject: str
    role: Role
    auth_method: str  # oidc_jwt | api_key
    email: str | None = None


bearer_scheme = HTTPBearer(auto_error=False)
api_key_scheme = APIKeyHeader(name="X-API-Key", auto_error=False)

_jwks_client_cache: dict[str, jwt.PyJWKClient] = {}


def get_jwks_client(jwks_url: str) -> jwt.PyJWKClient:
    if jwks_url not in _jwks_client_cache:
        _jwks_client_cache[jwks_url] = jwt.PyJWKClient(jwks_url)
    return _jwks_client_cache[jwks_url]


def decode_oidc_jwt(token: str, settings: Settings) -> AuthenticatedPrincipal:
    """Verify an OIDC JWT token against the configured JWKS endpoint."""
    try:
        jwks_client = get_jwks_client(settings.oidc_jwks_url)
        signing_key = jwks_client.get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256", "ES256"],
            audience=settings.oidc_audience,
            issuer=settings.oidc_issuer_url,
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid OIDC bearer token: {exc}",
        ) from exc

    role_claim = claims.get("role") or (
        claims.get("realm_access", {}).get("roles", ["viewer"])[0]
        if isinstance(claims.get("realm_access"), dict)
        else "viewer"
    )
    try:
        role = Role(str(role_claim).lower())
    except ValueError:
        role = Role.VIEWER

    return AuthenticatedPrincipal(
        subject=str(claims.get("sub", "unknown")),
        role=role,
        auth_method="oidc_jwt",
        email=claims.get("email"),
    )


async def get_current_principal(
    request: Request,
    bearer: HTTPAuthorizationCredentials | None = Security(bearer_scheme),
    raw_api_key: str | None = Security(api_key_scheme),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> AuthenticatedPrincipal:
    """Authenticate request via OIDC Bearer JWT or hashed X-API-Key."""
    if bearer and bearer.credentials:
        # Allow app.state override for deterministic local/unit test JWKS verification
        custom_verifier = getattr(request.app.state, "oidc_verifier", None)
        if custom_verifier is not None:
            return custom_verifier(bearer.credentials)
        return decode_oidc_jwt(bearer.credentials, settings)

    if raw_api_key:
        digest = hash_api_key(raw_api_key, settings.api_key_pepper)
        stmt = select(ServiceAPIKey).where(
            ServiceAPIKey.key_hash == digest,
            ServiceAPIKey.is_active.is_(True),
        )
        key_row = (await session.execute(stmt)).scalar_one_or_none()
        if key_row is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or revoked API key",
            )
        key_row.last_used_at = datetime.now(UTC)
        await session.commit()
        return AuthenticatedPrincipal(
            subject=key_row.owner_subject,
            role=Role(key_row.role),
            auth_method="api_key",
        )

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required (OIDC Bearer JWT or X-API-Key)",
    )


def require_roles(*allowed_roles: Role) -> Callable:
    """FastAPI dependency enforcing RBAC roles."""

    async def _guard(
        principal: AuthenticatedPrincipal = Depends(get_current_principal),
    ) -> AuthenticatedPrincipal:
        if principal.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{principal.role}' lacks permission for this operation",
            )
        return principal

    return _guard
