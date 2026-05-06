"""Class-based MCP server wiring."""

from __future__ import annotations

from decimal import Decimal
from typing import Annotated

from mcp.server.auth.settings import AuthSettings
from mcp.server.fastmcp import FastMCP
from pydantic import AnyHttpUrl, Field

from invoicely_mcp.auth import IntrospectionConfig, IntrospectionTokenVerifier
from invoicely_mcp.config import ServerConfig
from invoicely_mcp.tools.invoice_tools import InvoiceLineItem, InvoiceTools, InvoiceTotal
from invoicely_mcp.tools.math_tools import MathTools


class InvoicelyMcpServer:
    """Owns MCP server configuration, auth, and tool registration."""

    def __init__(self, config: ServerConfig | None = None) -> None:
        self.config = config or ServerConfig.from_env()
        self._math_tools = MathTools()
        self._invoice_tools = InvoiceTools()
        self.mcp = self._build_mcp()
        self._register_tools()

    def run(self) -> None:
        """Start the server using MCP's Streamable HTTP transport."""

        self.mcp.run(transport="streamable-http")

    def _build_mcp(self) -> FastMCP:
        verifier = IntrospectionTokenVerifier(
            IntrospectionConfig(
                introspection_url=f"{self.config.auth_server_url}/introspect",
                resource_url=self.config.resource_url,
                required_scopes=self.config.required_scopes,
            )
        )

        return FastMCP(
            name=self.config.resource_name,
            json_response=True,
            stateless_http=True,
            host=self.config.host,
            port=self.config.port,
            token_verifier=verifier,
            auth=AuthSettings(
                issuer_url=AnyHttpUrl(self.config.auth_server_url),
                resource_server_url=AnyHttpUrl(self.config.resource_url),
                required_scopes=list(self.config.required_scopes),
            ),
        )

    def _register_tools(self) -> None:
        """Register MCP tools with thin wrappers around helper classes."""

        @self.mcp.tool()
        def add(a: float, b: float) -> dict[str, float]:
            """Add two numbers."""

            return self._math_tools.add(a, b)

        @self.mcp.tool()
        def multiply(x: float, y: float) -> dict[str, float]:
            """Multiply two numbers."""

            return self._math_tools.multiply(x, y)

        @self.mcp.tool()
        def invoice_total(
            items: list[InvoiceLineItem],
            tax_rate: Annotated[Decimal, Field(ge=0, le=1)] = Decimal("0"),
            discount: Annotated[Decimal, Field(ge=0)] = Decimal("0"),
        ) -> InvoiceTotal:
            """Calculate an invoice total from line items, tax, and discount."""

            return self._invoice_tools.calculate_total(
                items=items,
                tax_rate=tax_rate,
                discount=discount,
            )
