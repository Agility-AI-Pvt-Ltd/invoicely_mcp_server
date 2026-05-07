"""Class-based MCP server wiring."""

from __future__ import annotations

from decimal import Decimal
from typing import Annotated

from mcp.server.auth.settings import AuthSettings, ClientRegistrationOptions
from mcp.server.fastmcp import FastMCP
from pydantic import AnyHttpUrl, Field

from invoicely_mcp.config import ServerConfig
from invoicely_mcp.oauth_provider import (
    InvoicelyOAuthProvider,
    InvoiceVerificationClient,
)
from invoicely_mcp.tools.invoice_tools import InvoiceLineItem, InvoiceTools, InvoiceTotal
from invoicely_mcp.tools.math_tools import MathTools


class InvoicelyMcpServer:
    """Owns MCP server configuration, auth, and tool registration."""

    def __init__(self, config: ServerConfig | None = None) -> None:
        self.config = config or ServerConfig.from_env()
        self._math_tools = MathTools()
        self._invoice_tools = InvoiceTools()
        self._auth_provider = InvoicelyOAuthProvider(
            issuer_url=self.config.issuer_url,
            resource_url=self.config.resource_url,
            verification_client=InvoiceVerificationClient(
                self.config.invoice_verify_code_url
            ),
            required_scopes=self.config.required_scopes,
            invoice_app_url=self.config.invoice_app_url,
        )
        self.mcp = self._build_mcp()
        self._register_oauth_routes()
        self._register_tools()

    def run(self) -> None:
        """Start the server using MCP's Streamable HTTP transport."""

        self.mcp.run(transport="streamable-http")

    def _build_mcp(self) -> FastMCP:
        return FastMCP(
            name=self.config.resource_name,
            json_response=True,
            stateless_http=True,
            host=self.config.host,
            port=self.config.port,
            streamable_http_path=self.config.transport_path,
            auth_server_provider=self._auth_provider,
            auth=AuthSettings(
                issuer_url=AnyHttpUrl(self.config.issuer_url),
                resource_server_url=AnyHttpUrl(self.config.resource_url),
                service_documentation_url=(
                    AnyHttpUrl(self.config.service_documentation_url)
                    if self.config.service_documentation_url
                    else None
                ),
                client_registration_options=ClientRegistrationOptions(
                    enabled=True,
                    valid_scopes=list(self.config.required_scopes),
                    default_scopes=list(self.config.required_scopes),
                ),
                required_scopes=list(self.config.required_scopes),
            ),
        )

    def _register_oauth_routes(self) -> None:
        """Register sign-in helpers used by the OAuth authorization flow."""

        @self.mcp.custom_route("/oauth/login", methods=["GET"])
        async def oauth_login(request):
            return await self._auth_provider.login_page(request)

        @self.mcp.custom_route("/oauth/login", methods=["POST"])
        async def oauth_complete_login(request):
            return await self._auth_provider.complete_login(request)

        @self.mcp.custom_route("/introspect", methods=["POST"])
        async def oauth_introspect(request):
            return await self._auth_provider.introspect(request)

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
