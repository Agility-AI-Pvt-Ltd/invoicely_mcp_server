"""Runtime configuration for the MCP server."""

from __future__ import annotations

from dataclasses import dataclass
import os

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


def _strip_trailing_slash(value: str) -> str:
    return value.rstrip("/")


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
    required_scopes: tuple[str, ...]

    @classmethod
    def from_env(cls) -> "ServerConfig":
        host = os.getenv("HOST", "0.0.0.0")
        port = _env_int("PORT", 3000)
        resource_url = _strip_trailing_slash(
            os.getenv("MCP_RESOURCE_URL", f"http://localhost:{port}")
        )
        issuer_url = _strip_trailing_slash(os.getenv("OAUTH_ISSUER_URL", resource_url))

        return cls(
            host=host,
            port=port,
            transport_path=os.getenv("MCP_TRANSPORT_PATH", "/"),
            issuer_url=issuer_url,
            resource_url=resource_url,
            resource_name=os.getenv("RESOURCE_NAME", "Invoicely MCP Server"),
            invoice_verify_code_url=(
                _strip_trailing_slash(os.getenv("INVOICE_VERIFY_CODE_URL", ""))
                or None
            ),
            required_scopes=tuple(
                scope.strip()
                for scope in os.getenv("REQUIRED_SCOPES", "mcp:tools").split(",")
                if scope.strip()
            ),
        )
