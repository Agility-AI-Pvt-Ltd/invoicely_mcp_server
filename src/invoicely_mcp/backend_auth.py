"""Helpers for accessing invoice-backend auth attached to the current MCP request."""

from __future__ import annotations

from mcp.server.auth.middleware.auth_context import get_access_token

from invoicely_mcp.oauth_provider import InvoicelyAccessToken


def get_current_backend_access_token() -> str | None:
    """Return the invoice backend bearer token for the current authenticated MCP user."""

    access_token = get_access_token()
    if not isinstance(access_token, InvoicelyAccessToken):
        return None
    return access_token.backend_access_token


def get_current_backend_identity() -> dict[str, str | None] | None:
    """Return user/org information associated with the current MCP request."""

    access_token = get_access_token()
    if not isinstance(access_token, InvoicelyAccessToken):
        return None

    return {
        "user_id": access_token.user_id,
        "organization_id": access_token.organization_id,
        "email": access_token.email,
        "user_type": access_token.user_type,
    }
