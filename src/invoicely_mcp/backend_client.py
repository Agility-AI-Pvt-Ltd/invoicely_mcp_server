"""HTTP client for authenticated calls into the Invoicely backend API."""

from __future__ import annotations

import base64
import json
import time
from typing import Any
from urllib.parse import urlencode

import httpx
from mcp.server.auth.middleware.auth_context import get_access_token

from invoicely_mcp.config import ServerConfig
from invoicely_mcp.oauth_provider import InvoicelyAccessToken


class BackendApiError(RuntimeError):
    """Raised when the invoice backend rejects a proxied MCP tool request."""

    def __init__(self, status_code: int, detail: Any) -> None:
        self.status_code = status_code
        self.detail = detail
        message = detail.get("error") if isinstance(detail, dict) else str(detail)
        super().__init__(f"Invoicely backend returned {status_code}: {message}")


class BackendSessionError(RuntimeError):
    """Raised when the MCP request no longer has a valid backend session."""


class BackendApiClient:
    """Small JSON client that attaches the backend bearer token for each call."""

    def __init__(self, config: ServerConfig) -> None:
        if not config.invoice_backend_url:
            raise ValueError("INVOICE_BACKEND_URL or INVOICE_VERIFY_CODE_URL is required")
        self._base_url = config.invoice_backend_url.rstrip("/")
        self._cron_secret = config.cron_secret

    async def request(
        self,
        method: str,
        path: str,
        *,
        query: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        require_auth: bool = True,
        authorization: str | None = None,
        extra_headers: dict[str, str] | None = None,
    ) -> Any:
        response = await self._send(
            method,
            path,
            query=query,
            json_body=json_body,
            accept="application/json",
            require_auth=require_auth,
            authorization=authorization,
            extra_headers=extra_headers,
        )
        return self._decode_response(response)

    async def request_bytes(
        self,
        method: str,
        path: str,
        *,
        query: dict[str, Any] | None = None,
        accept: str = "*/*",
    ) -> httpx.Response:
        """Perform an authenticated request and return the raw response (e.g. a PDF)."""

        return await self._send(method, path, query=query, accept=accept)

    async def _send(
        self,
        method: str,
        path: str,
        *,
        query: dict[str, Any] | None = None,
        json_body: dict[str, Any] | None = None,
        accept: str,
        require_auth: bool = True,
        authorization: str | None = None,
        extra_headers: dict[str, str] | None = None,
    ) -> httpx.Response:
        headers: dict[str, str] = {"Accept": accept}
        if authorization:
            headers["Authorization"] = authorization
        elif require_auth:
            headers["Authorization"] = f"Bearer {self._get_valid_backend_token()}"
        if extra_headers:
            headers.update(extra_headers)

        url = self._build_url(path, query=query)
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.request(method, url, headers=headers, json=json_body)

        if response.status_code >= 400:
            if response.status_code == 401:
                raise BackendSessionError(
                    "Invoicely backend session is expired or unauthorized. Reconnect the MCP server and generate a new code."
                )
            raise BackendApiError(response.status_code, self._decode_response(response))
        return response

    async def cron_request(self, path: str) -> Any:
        if not self._cron_secret:
            raise ValueError("CRON_SECRET is required to run backend cron tools")
        return await self.request(
            "POST",
            path,
            extra_headers={"x-invoicely-cron-secret": self._cron_secret},
        )

    def get_current_session(self) -> dict[str, Any]:
        """Return the current MCP/backend identity after validating token expiry."""

        access_token = self._get_valid_access_token()
        backend_expires_at = self._normalize_expiry(
            access_token.backend_access_token_expires_at
        ) or self._jwt_exp(access_token.backend_access_token)
        return {
            "authenticated": True,
            "user_id": access_token.user_id,
            "organization_id": access_token.organization_id,
            "email": access_token.email,
            "user_type": access_token.user_type,
            "scopes": list(access_token.scopes),
            "mcp_access_token_expires_at": access_token.expires_at,
            "backend_access_token_expires_at": backend_expires_at,
        }

    def _build_url(self, path: str, *, query: dict[str, Any] | None) -> str:
        normalized_path = path if path.startswith("/") else f"/{path}"
        url = f"{self._base_url}{normalized_path}"
        clean_query = {
            key: value
            for key, value in (query or {}).items()
            if value is not None
        }
        if clean_query:
            url = f"{url}?{urlencode(clean_query)}"
        return url

    def build_url(self, path: str, *, query: dict[str, Any] | None = None) -> str:
        """Build an absolute backend URL without performing a request."""

        return self._build_url(path, query=query)

    def _get_valid_backend_token(self) -> str:
        return self._get_valid_access_token().backend_access_token

    def _get_valid_access_token(self) -> InvoicelyAccessToken:
        access_token = get_access_token()
        if not isinstance(access_token, InvoicelyAccessToken):
            raise BackendSessionError(
                "Authenticated Invoicely MCP session is required. Connect through the HTTP OAuth code flow first."
            )

        now = int(time.time())
        if access_token.expires_at is not None and access_token.expires_at <= now:
            raise BackendSessionError("MCP access token expired. Reconnect Invoicely.")

        backend_expires_at = self._normalize_expiry(
            access_token.backend_access_token_expires_at
        ) or self._jwt_exp(access_token.backend_access_token)
        if backend_expires_at is not None and backend_expires_at <= now:
            raise BackendSessionError(
                "Invoicely backend session expired. Generate a new MCP code and reconnect."
            )

        return access_token

    @staticmethod
    def _decode_response(response: httpx.Response) -> Any:
        content_type = response.headers.get("content-type", "")
        if "application/json" in content_type:
            return response.json()
        return response.text

    @staticmethod
    def _normalize_expiry(value: int | None) -> int | None:
        if value is None:
            return None
        return int(value / 1000 if value > 10_000_000_000 else value)

    @staticmethod
    def _jwt_exp(token: str) -> int | None:
        parts = token.split(".")
        if len(parts) != 3:
            return None
        payload_segment = parts[1]
        padding = "=" * (-len(payload_segment) % 4)
        try:
            payload = json.loads(base64.urlsafe_b64decode(payload_segment + padding))
        except (ValueError, json.JSONDecodeError):
            return None
        exp = payload.get("exp")
        return int(exp) if isinstance(exp, int | float) else None
