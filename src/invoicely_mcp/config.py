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
    auth_server_url: str
    resource_url: str
    resource_name: str
    required_scopes: tuple[str, ...]

    @classmethod
    def from_env(cls) -> "ServerConfig":
        host = os.getenv("HOST", "0.0.0.0")
        port = _env_int("PORT", 3000)
        resource_url = os.getenv("MCP_RESOURCE_URL", f"http://localhost:{port}")

        return cls(
            host=host,
            port=port,
            auth_server_url=_strip_trailing_slash(
                os.getenv("AUTH_SERVER_URL", "http://localhost:8080")
            ),
            resource_url=_strip_trailing_slash(resource_url),
            resource_name=os.getenv("RESOURCE_NAME", "Invoicely MCP Server"),
            required_scopes=tuple(
                scope.strip()
                for scope in os.getenv("REQUIRED_SCOPES", "mcp:tools").split(",")
                if scope.strip()
            ),
        )
