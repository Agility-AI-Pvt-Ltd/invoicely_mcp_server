"""Class-based MCP server wiring."""

from __future__ import annotations

from decimal import Decimal
from typing import Annotated, Literal

from mcp.server.auth.settings import AuthSettings, ClientRegistrationOptions
from mcp.server.fastmcp import FastMCP
from pydantic import AnyHttpUrl, Field

from invoicely_mcp.backend_client import BackendApiClient
from invoicely_mcp.config import ServerConfig
from invoicely_mcp.oauth_provider import (
    InvoicelyOAuthProvider,
    InvoiceVerificationClient,
)
from invoicely_mcp.tools.api_tools import BackendApiTools
from invoicely_mcp.tools.invoice_tools import InvoiceLineItem, InvoiceTools, InvoiceTotal
from invoicely_mcp.tools.math_tools import MathTools


class InvoicelyMcpServer:
    """Owns MCP server configuration, auth, and tool registration."""

    _BACKEND_TOOL_GROUPS: dict[str, tuple[str, ...]] = {
        "read": (
            "auth_whoami",
            "invoice_list",
            "business_invoice_list",
            "customer_invoice_list",
            "invoice_get",
            "customer_list",
            "recurring_list",
            "recurring_get",
            "product_list",
            "inventory_warehouse_list",
            "inventory_stock_get",
            "inventory_movements_list",
            "report_gstr1_generate",
            "report_activity_log_list",
            "system_health_check",
        ),
        "create": (
            "invoice_create",
            "customer_create",
            "payment_record",
            "payment_link_create",
            "recurring_create",
            "recurring_manual_run",
            "product_create",
            "inventory_movement_record",
            "storage_sign_upload_url",
        ),
        "update": (
            "invoice_update",
            "customer_update",
            "payment_webhook_process",
            "payment_gateway_config_upsert",
            "recurring_update",
            "recurring_toggle_active",
            "product_update",
            "invoice_send_email",
            "invoice_send_whatsapp",
            "cron_process_recurring_invoices",
        ),
        "delete": (
            "recurring_delete",
        ),
    }

    def __init__(self, config: ServerConfig | None = None) -> None:
        self.config = config or ServerConfig.from_env()
        self._math_tools = MathTools()
        self._invoice_tools = InvoiceTools()
        self._api_tools = BackendApiTools(BackendApiClient(self.config))
        self._auth_provider = InvoicelyOAuthProvider(
            issuer_url=self.config.issuer_url,
            resource_url=self.config.resource_url,
            verification_client=InvoiceVerificationClient(
                self.config.invoice_verify_code_url
            ),
            required_scopes=self.config.required_scopes,
        )
        self.mcp = self._build_mcp()
        self._register_oauth_routes()
        self._register_tools()
        self._register_backend_api_tools()

    def run(self, transport: Literal["stdio", "streamable-http"] = "streamable-http") -> None:
        """Start the server using the selected MCP transport."""

        self.mcp.run(transport=transport)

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

    def _register_backend_api_tools(self) -> None:
        """Register backend API operations as MCP tools."""

        tool_names: list[str] = []
        for group_name in self.config.enabled_tool_groups:
            tool_names.extend(self._BACKEND_TOOL_GROUPS.get(group_name, ()))

        for tool_name in tool_names:
            self.mcp.tool()(getattr(self._api_tools, tool_name))
