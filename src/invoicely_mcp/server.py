"""Class-based MCP server wiring."""

from __future__ import annotations

from decimal import Decimal
from typing import Annotated, Literal

from mcp.server.auth.settings import AuthSettings, ClientRegistrationOptions
from mcp.server.fastmcp.exceptions import ToolError
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import AnyHttpUrl, Field
from starlette.responses import HTMLResponse

from invoicely_mcp.backend_client import BackendApiClient
from invoicely_mcp.config import ServerConfig
from invoicely_mcp.oauth_provider import (
    InvoicelyOAuthProvider,
    InvoiceVerificationClient,
)
from invoicely_mcp.public_pages import DOCS_HTML, PRIVACY_HTML
from invoicely_mcp.tools.api_tools import BackendApiTools
from invoicely_mcp.tools.invoice_tools import InvoiceLineItem, InvoiceTools, InvoiceTotal
from invoicely_mcp.tools.math_tools import MathTools
from invoicely_mcp.tools.role_access import (
    get_current_user_type,
    is_tool_allowed_for_user_type,
)


class RoleAwareFastMCP(FastMCP):
    """FastMCP server that filters tools by authenticated Invoicely user type."""

    async def list_tools(self):
        user_type = get_current_user_type()
        tools = await super().list_tools()
        return [
            tool
            for tool in tools
            if is_tool_allowed_for_user_type(tool.name, user_type)
        ]

    async def call_tool(self, name: str, arguments: dict):
        user_type = get_current_user_type()
        if not is_tool_allowed_for_user_type(name, user_type):
            raise ToolError(f"{name} is not available for {user_type} users")
        return await super().call_tool(name, arguments)


class InvoicelyMcpServer:
    """Owns MCP server configuration, auth, and tool registration."""

    _READ_ONLY_TOOL_NAMES = frozenset(
        {
            "add",
            "multiply",
            "invoice_total",
            "auth_whoami",
            "invoice_list",
            "business_invoice_list",
            "customer_invoice_list",
            "invoice_get",
            "customer_list",
            "customer_get",
            "recurring_list",
            "recurring_get",
            "product_list",
            "product_get",
            "expense_overview",
            "get_expense_summary",
            "list_ledger_entries",
            "get_income_by_category",
            "get_expenses_by_category",
            "expense_budget_list",
            "inventory_warehouse_list",
            "inventory_stock_get",
            "inventory_movements_list",
            "invoice_payments_overview",
            "invoice_pdf_get",
            "expense_report",
            "expense_daily_totals",
            "receivables_aging",
            "customer_statement",
            "sales_summary",
            "report_gstr1_generate",
            "system_health_check",
        }
    )

    _TOOL_TITLES: dict[str, str] = {
        "add": "Add Numbers",
        "multiply": "Multiply Numbers",
        "invoice_total": "Calculate Invoice Total",
        "auth_whoami": "Get Current Invoicely User",
        "invoice_list": "List Invoices",
        "business_invoice_list": "List Business Invoices",
        "customer_invoice_list": "List Customer Invoices",
        "invoice_get": "Get Invoice",
        "customer_list": "List Customers",
        "customer_get": "Get Customer",
        "recurring_list": "List Recurring Invoices",
        "recurring_get": "Get Recurring Invoice",
        "product_list": "List Products",
        "product_get": "Get Product",
        "expense_overview": "Get Expense Overview",
        "get_expense_summary": "Get Expense Summary",
        "list_ledger_entries": "List Ledger Entries",
        "get_income_by_category": "Get Income By Category",
        "get_expenses_by_category": "Get Expenses By Category",
        "expense_budget_list": "List Expense Budgets",
        "inventory_warehouse_list": "List Inventory Warehouses",
        "inventory_stock_get": "Get Product Stock",
        "inventory_movements_list": "List Inventory Movements",
        "invoice_payments_overview": "Get Invoice Payments Overview",
        "report_gstr1_generate": "Generate GSTR-1 Report",
        "system_health_check": "Check System Health",
        "invoice_create": "Create Invoice",
        "customer_create": "Create Customer",
        "payment_record": "Record Payment",
        "payment_link_create": "Create Payment Link",
        "recurring_create": "Create Recurring Invoice",
        "recurring_manual_run": "Run Recurring Invoice",
        "product_create": "Create Product",
        "storage_sign_upload_url": "Create Upload URL",
        "inventory_movement_record": "Record Inventory Movement",
        "inventory_transfer_create": "Create Inventory Transfer",
        "invoice_update": "Update Invoice",
        "customer_update": "Update Customer",
        "recurring_update": "Update Recurring Invoice",
        "recurring_toggle_active": "Toggle Recurring Invoice",
        "product_update": "Update Product",
        "inventory_stock_set": "Set Product Stock",
        "invoice_send_email": "Send Invoice Email",
        "invoice_send_whatsapp": "Send Invoice WhatsApp",
        "cron_process_recurring_invoices": "Process Recurring Invoices",
        "add_ledger_entry": "Add Ledger Entry",
        "add_income": "Add Income",
        "add_expense": "Add Expense",
        "expense_budget_upsert": "Create Or Update Expense Budget",
        "ledger_entry_update": "Update Ledger Entry",
        "recurring_delete": "Delete Recurring Invoice",
        "ledger_entry_delete": "Delete Ledger Entry",
        "expense_budget_delete": "Delete Expense Budget",
        "invoice_pdf_get": "Download Invoice PDF",
        "expense_report": "Get Income And Expense Report",
        "expense_daily_totals": "Get Daily Expense Totals",
        "receivables_aging": "Get Receivables Aging",
        "customer_statement": "Get Customer Statement",
        "sales_summary": "Get Sales Summary",
        "invoice_status_update": "Update Invoice Status",
        "invoice_cancel": "Cancel Invoice",
    }

    _BACKEND_TOOL_GROUPS: dict[str, tuple[str, ...]] = {
        "read": (
            "auth_whoami",
            "invoice_list",
            "business_invoice_list",
            "customer_invoice_list",
            "invoice_get",
            "customer_list",
            "customer_get",
            "recurring_list",
            "recurring_get",
            "product_list",
            "product_get",
            "expense_overview",
            "get_expense_summary",
            "list_ledger_entries",
            "get_income_by_category",
            "get_expenses_by_category",
            "expense_budget_list",
            "inventory_warehouse_list",
            "inventory_stock_get",
            "inventory_movements_list",
            "invoice_payments_overview",
            "invoice_pdf_get",
            "expense_report",
            "expense_daily_totals",
            "receivables_aging",
            "customer_statement",
            "sales_summary",
            "report_gstr1_generate",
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
            "storage_sign_upload_url",
            "add_ledger_entry",
            "add_income",
            "add_expense",
            "expense_budget_upsert",
            "inventory_movement_record",
            "inventory_transfer_create",
        ),
        "update": (
            "invoice_update",
            "invoice_status_update",
            "customer_update",
            "recurring_update",
            "recurring_toggle_active",
            "product_update",
            "inventory_stock_set",
            "invoice_send_email",
            "invoice_send_whatsapp",
            "cron_process_recurring_invoices",
            "ledger_entry_update",
        ),
        "delete": (
            "invoice_cancel",
            "recurring_delete",
            "ledger_entry_delete",
            "expense_budget_delete",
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
            database_url=self.config.oauth_database_url,
        )
        self.mcp = self._build_mcp()
        self._register_public_routes()
        self._register_oauth_routes()
        self._register_tools()
        self._register_backend_api_tools()

    def run(self, transport: Literal["stdio", "streamable-http"] = "streamable-http") -> None:
        """Start the server using the selected MCP transport."""

        self.mcp.run(transport=transport)

    def _build_mcp(self) -> FastMCP:
        return RoleAwareFastMCP(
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

    def _register_public_routes(self) -> None:
        """Register public pages needed for connector review."""

        @self.mcp.custom_route("/privacy", methods=["GET"])
        async def privacy_policy(request):
            return HTMLResponse(PRIVACY_HTML)

        @self.mcp.custom_route("/docs", methods=["GET"])
        async def connector_docs(request):
            return HTMLResponse(DOCS_HTML)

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

        @self.mcp.tool(**self._tool_metadata("add"))
        def add(a: float, b: float) -> dict[str, float]:
            """Add two numbers."""

            return self._math_tools.add(a, b)

        @self.mcp.tool(**self._tool_metadata("multiply"))
        def multiply(x: float, y: float) -> dict[str, float]:
            """Multiply two numbers."""

            return self._math_tools.multiply(x, y)

        @self.mcp.tool(**self._tool_metadata("invoice_total"))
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

        for tool_name in dict.fromkeys(tool_names):
            self.mcp.tool(**self._tool_metadata(tool_name))(
                getattr(self._api_tools, tool_name)
            )

    def _tool_metadata(self, tool_name: str) -> dict[str, object]:
        title = self._TOOL_TITLES[tool_name]
        read_only = tool_name in self._READ_ONLY_TOOL_NAMES
        return {
            "title": title,
            "annotations": ToolAnnotations(
                title=title,
                readOnlyHint=True if read_only else None,
                destructiveHint=True if not read_only else None,
            ),
        }
