"""Durable storage for OAuth state used by the MCP authorization server."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Protocol, TypeVar

from psycopg import AsyncConnection
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb


ModelT = TypeVar("ModelT")


class OAuthStore(Protocol):
    """Storage interface for short-lived and durable OAuth records."""

    async def put(
        self,
        kind: str,
        key: str,
        data: dict[str, Any],
        *,
        expires_at: int | float | None = None,
    ) -> None:
        """Store an OAuth record."""

    async def get(
        self,
        kind: str,
        key: str,
        model_type: type[ModelT] | None = None,
    ) -> ModelT | dict[str, Any] | None:
        """Return an OAuth record, optionally hydrated into a model."""

    async def delete(self, kind: str, key: str) -> None:
        """Delete an OAuth record."""

    async def cleanup_expired(self) -> None:
        """Delete expired OAuth records."""


@dataclass
class InMemoryOAuthStore:
    """Small fallback store for local development without a database."""

    _items: dict[tuple[str, str], tuple[dict[str, Any], int | float | None]]

    def __init__(self) -> None:
        self._items = {}

    async def put(
        self,
        kind: str,
        key: str,
        data: dict[str, Any],
        *,
        expires_at: int | float | None = None,
    ) -> None:
        self._items[(kind, key)] = (data, expires_at)

    async def get(
        self,
        kind: str,
        key: str,
        model_type: type[ModelT] | None = None,
    ) -> ModelT | dict[str, Any] | None:
        await self.cleanup_expired()
        item = self._items.get((kind, key))
        if item is None:
            return None
        data, _expires_at = item
        return _hydrate_model(data, model_type)

    async def delete(self, kind: str, key: str) -> None:
        self._items.pop((kind, key), None)

    async def cleanup_expired(self) -> None:
        now = datetime.now(timezone.utc).timestamp()
        self._items = {
            item_key: item
            for item_key, item in self._items.items()
            if item[1] is None or item[1] > now
        }


class PostgresOAuthStore:
    """Postgres-backed OAuth store suitable for Render/Neon deployments."""

    def __init__(self, database_url: str) -> None:
        self._database_url = database_url
        self._initialized = False

    async def put(
        self,
        kind: str,
        key: str,
        data: dict[str, Any],
        *,
        expires_at: int | float | None = None,
    ) -> None:
        await self._ensure_schema()
        expires_at_dt = _timestamp_to_datetime(expires_at)
        async with await self._connect() as conn:
            await conn.execute(
                """
                INSERT INTO invoicely_mcp_oauth_store
                    (kind, key, data, expires_at, updated_at)
                VALUES (%s, %s, %s, %s, now())
                ON CONFLICT (kind, key) DO UPDATE SET
                    data = EXCLUDED.data,
                    expires_at = EXCLUDED.expires_at,
                    updated_at = now()
                """,
                (kind, key, Jsonb(data), expires_at_dt),
            )

    async def get(
        self,
        kind: str,
        key: str,
        model_type: type[ModelT] | None = None,
    ) -> ModelT | dict[str, Any] | None:
        await self._ensure_schema()
        async with await self._connect() as conn:
            row = await conn.execute(
                """
                SELECT data
                FROM invoicely_mcp_oauth_store
                WHERE kind = %s
                  AND key = %s
                  AND (expires_at IS NULL OR expires_at > now())
                """,
                (kind, key),
            )
            result = await row.fetchone()

        if result is None:
            return None
        return _hydrate_model(result["data"], model_type)

    async def delete(self, kind: str, key: str) -> None:
        await self._ensure_schema()
        async with await self._connect() as conn:
            await conn.execute(
                "DELETE FROM invoicely_mcp_oauth_store WHERE kind = %s AND key = %s",
                (kind, key),
            )

    async def cleanup_expired(self) -> None:
        await self._ensure_schema()
        async with await self._connect() as conn:
            await conn.execute(
                "DELETE FROM invoicely_mcp_oauth_store WHERE expires_at <= now()"
            )

    async def _ensure_schema(self) -> None:
        if self._initialized:
            return

        async with await self._connect() as conn:
            await conn.execute(
                """
                CREATE TABLE IF NOT EXISTS invoicely_mcp_oauth_store (
                    kind text NOT NULL,
                    key text NOT NULL,
                    data jsonb NOT NULL,
                    expires_at timestamptz,
                    created_at timestamptz NOT NULL DEFAULT now(),
                    updated_at timestamptz NOT NULL DEFAULT now(),
                    PRIMARY KEY (kind, key)
                )
                """
            )
            await conn.execute(
                """
                CREATE INDEX IF NOT EXISTS invoicely_mcp_oauth_store_expires_at_idx
                ON invoicely_mcp_oauth_store (expires_at)
                WHERE expires_at IS NOT NULL
                """
            )
        self._initialized = True

    async def _connect(self) -> AsyncConnection[dict[str, Any]]:
        return await AsyncConnection.connect(
            self._database_url,
            autocommit=True,
            row_factory=dict_row,
        )


def build_oauth_store(database_url: str | None) -> OAuthStore:
    """Create the best available OAuth store for the current environment."""

    if database_url:
        return PostgresOAuthStore(database_url)
    return InMemoryOAuthStore()


def dump_model(value: Any) -> dict[str, Any]:
    """Serialize MCP SDK models while preserving JSON-safe values."""

    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    if hasattr(value, "dict"):
        return value.dict()
    if isinstance(value, dict):
        return value
    raise TypeError(f"Cannot serialize OAuth value of type {type(value).__name__}")


def _hydrate_model(
    data: dict[str, Any],
    model_type: type[ModelT] | None,
) -> ModelT | dict[str, Any]:
    if model_type is None:
        return data
    if hasattr(model_type, "model_validate"):
        return model_type.model_validate(data)
    return model_type(**data)


def _timestamp_to_datetime(value: int | float | None) -> datetime | None:
    if value is None:
        return None
    return datetime.fromtimestamp(value, tz=timezone.utc)
