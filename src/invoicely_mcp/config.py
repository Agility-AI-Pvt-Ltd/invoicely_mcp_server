"""Runtime configuration for the MCP server."""

from __future__ import annotations

from dataclasses import dataclass
import os
from urllib.parse import urlparse

from dotenv import load_dotenv

load_dotenv()


def _env_int(name: str, default: int) -> int:
    value = os.getenv(name)
    if value is None:
        return default

    try:
        return int(value)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer") from exc


def _env_csv(name: str, default: str) -> tuple[str, ...]:
    value = os.getenv(name, default)
    return tuple(part.strip() for part in value.split(",") if part.strip())


def _strip_trailing_slash(value: str) -> str:
    return value.rstrip("/")


def _origin_from_url(value: str | None) -> str | None:
    if not value:
        return None

    parsed = urlparse(value)
    if not parsed.scheme or not parsed.netloc:
        return None
    return f"{parsed.scheme}://{parsed.netloc}"


@dataclass(frozen=True)
class ServerConfig:
    """Configuration needed to run the MCP resource server."""

    host: str
    port: int
    transport_path: str
    issuer_url: str
    resource_url: str
    resource_name: str
    invoice_verify_code_url: str | None
    invoice_backend_url: str | None
    oauth_database_url: str | None
    cron_secret: str | None
    required_scopes: tuple[str, ...]
    enabled_tool_groups: tuple[str, ...]

    @classmethod
    def from_env(cls) -> "ServerConfig":
        allowed_tool_groups = ("read", "create", "update", "delete")
        host = os.getenv("HOST", "0.0.0.0")
        port = _env_int("PORT", 3000)
        resource_url = _strip_trailing_slash(
            os.getenv("MCP_RESOURCE_URL", f"http://localhost:{port}")
        )
        issuer_url = _strip_trailing_slash(os.getenv("OAUTH_ISSUER_URL", resource_url))

        invoice_verify_code_url = (
            _strip_trailing_slash(os.getenv("INVOICE_VERIFY_CODE_URL", ""))
            or None
        )
        invoice_backend_url = (
            _strip_trailing_slash(os.getenv("INVOICE_BACKEND_URL", ""))
            or _origin_from_url(invoice_verify_code_url)
        )
        enabled_tool_groups = tuple(
            dict.fromkeys(
                group.lower() for group in _env_csv("MCP_ENABLED_TOOL_GROUPS", "all")
            )
        )
        if "all" in enabled_tool_groups:
            enabled_tool_groups = allowed_tool_groups

        invalid_groups = tuple(
            group for group in enabled_tool_groups if group not in allowed_tool_groups
        )
        if invalid_groups:
            allowed = ", ".join(allowed_tool_groups)
            invalid = ", ".join(invalid_groups)
            raise ValueError(
                f"MCP_ENABLED_TOOL_GROUPS contains invalid values: {invalid}. "
                f"Allowed values: {allowed}, or 'all'."
            )

        return cls(
            host=host,
            port=port,
            transport_path=os.getenv("MCP_TRANSPORT_PATH", "/"),
            issuer_url=issuer_url,
            resource_url=resource_url,
            resource_name=os.getenv("RESOURCE_NAME", "Invoicely MCP Server"),
            invoice_verify_code_url=invoice_verify_code_url,
            invoice_backend_url=invoice_backend_url,
            oauth_database_url=os.getenv("OAUTH_DATABASE_URL")
            or os.getenv("DATABASE_URL")
            or None,
            cron_secret=os.getenv("CRON_SECRET") or None,
            required_scopes=tuple(
                scope.strip()
                for scope in os.getenv("REQUIRED_SCOPES", "mcp:tools").split(",")
                if scope.strip()
            ),
            enabled_tool_groups=enabled_tool_groups,
        )
