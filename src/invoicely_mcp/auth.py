"""OAuth token verification for the MCP resource server."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import httpx
from mcp.server.auth.provider import AccessToken, TokenVerifier


def _normalize_audiences(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, Sequence):
        return [item for item in value if isinstance(item, str)]
    return []


def _normalize_scopes(value: Any) -> list[str]:
    if isinstance(value, str):
        return [scope for scope in value.split(" ") if scope]
    if isinstance(value, Sequence):
        return [scope for scope in value if isinstance(scope, str)]
    return []


def _normalize_resource(value: str) -> str:
    return value.rstrip("/")


@dataclass(frozen=True)
class IntrospectionConfig:
    """Settings for validating tokens through the auth backend."""

    introspection_url: str
    resource_url: str
    required_scopes: tuple[str, ...]


class IntrospectionTokenVerifier(TokenVerifier):
    """Validate bearer tokens using an OAuth token introspection endpoint."""

    def __init__(self, config: IntrospectionConfig) -> None:
        self._config = config

    async def verify_token(self, token: str) -> AccessToken | None:
        token_data = await self._introspect(token)
        if not self._is_active(token_data):
            return None

        audiences = _normalize_audiences(token_data.get("aud"))
        expected_resource = _normalize_resource(self._config.resource_url)
        if expected_resource not in {_normalize_resource(audience) for audience in audiences}:
            return None

        scopes = _normalize_scopes(token_data.get("scope"))
        if not self._has_required_scopes(scopes):
            return None

        client_id = token_data.get("client_id")
        if not isinstance(client_id, str) or not client_id:
            return None

        expires_at = token_data.get("exp")
        return AccessToken(
            token=token,
            client_id=client_id,
            scopes=scopes,
            expires_at=expires_at if isinstance(expires_at, int) else None,
            resource=self._config.resource_url,
        )

    async def _introspect(self, token: str) -> dict[str, Any]:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(
                self._config.introspection_url,
                data={"token": token},
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
            response.raise_for_status()
            return response.json()

    @staticmethod
    def _is_active(token_data: dict[str, Any]) -> bool:
        return token_data.get("active") is True

    def _has_required_scopes(self, scopes: Sequence[str]) -> bool:
        return all(scope in scopes for scope in self._config.required_scopes)
