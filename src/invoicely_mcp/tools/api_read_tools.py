"""Read/list backend API MCP tool handlers."""

from __future__ import annotations

import base64
import re
from typing import Any, Literal

from mcp.types import BlobResourceContents, CallToolResult, EmbeddedResource, TextContent

from invoicely_mcp.tools.api_common import (
    BackendToolBase,
    ExpenseLedgerKind,
    ExpenseReportGranularity,
    InvoiceStatus,
    PdfTemplate,
    missing_backend_endpoint,
)


class BackendReadTools(BackendToolBase):
    """Backend API tools that read data without mutating state."""

    async def auth_whoami(self) -> dict[str, Any]:
        """Return the authenticated Invoicely MCP user and organization, including business name."""

        session = self._client.get_current_session()
        try:
            me = await self._client.request("GET", "/api/mcp/me")
            if isinstance(me, dict):
                session["organization_name"] = me.get("organization", {}).get("name")
                session["organization"] = me.get("organization")
                session["user"] = me.get("user")
        except Exception:
            pass
        return session

    async def invoice_list(
        self,
        status: InvoiceStatus | None = None,
        customerId: str | None = None,
        customerName: str | None = None,
        search: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Any:
        """List and search invoices with optional filters.

        Results are scoped to the authenticated organization. Optional filters
        include status, customer ID, customer name, free-text search, limit, and offset.
        """

        return await self._client.request(
            "GET",
            "/api/mcp/invoices",
            query={
                "status": status,
                "customerId": customerId,
                "customerName": customerName,
                "search": search,
                "limit": limit,
                "offset": offset,
            },
        )

    async def business_invoice_list(
        self,
        status: InvoiceStatus | None = None,
        search: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Any:
        """List invoices for the authenticated organization without a customer filter."""

        return await self._client.request(
            "GET",
            "/api/mcp/invoices",
            query={
                "status": status,
                "search": search,
                "limit": limit,
                "offset": offset,
            },
        )

    async def customer_invoice_list(
        self,
        customerId: str | None = None,
        customerName: str | None = None,
        status: InvoiceStatus | None = None,
        search: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Any:
        """List invoices for a specific customer by customer ID or customer name."""

        if not customerId and not customerName:
            return {
                "error": "Provide either customerId or customerName to list customer invoices."
            }

        return await self._client.request(
            "GET",
            "/api/mcp/invoices",
            query={
                "customerId": customerId,
                "customerName": customerName,
                "status": status,
                "search": search,
                "limit": limit,
                "offset": offset,
            },
        )

    async def invoice_get(self, id: str) -> Any:
        """Get one invoice by invoice ID."""

        return await self._client.request("GET", f"/api/mcp/backend/invoices/{id}")

    async def invoice_pdf_get(
        self,
        id: str,
        template: PdfTemplate | None = None,
    ) -> CallToolResult:
        """Download an invoice as a PDF document.

        Returns the rendered PDF as an embedded file. template overrides the
        invoice's saved template (modern, classic, minimal, or tax); omit it to
        use the invoice's or organization's default.
        """

        response = await self._client.request_bytes(
            "GET",
            f"/api/mcp/backend/invoices/{id}/pdf",
            query={"template": template},
            accept="application/pdf",
        )
        content_type = response.headers.get("content-type", "")
        if "application/pdf" not in content_type:
            return CallToolResult(
                isError=True,
                content=[
                    TextContent(
                        type="text",
                        text=f"Expected a PDF but the backend returned {content_type or 'no content type'}.",
                    )
                ],
            )

        filename = f"{id}.pdf"
        disposition = response.headers.get("content-disposition", "")
        match = re.search(r'filename="?([^";]+)"?', disposition)
        if match:
            filename = match.group(1)

        return CallToolResult(
            content=[
                TextContent(
                    type="text",
                    text=f"Invoice PDF {filename} ({len(response.content)} bytes).",
                ),
                EmbeddedResource(
                    type="resource",
                    resource=BlobResourceContents(
                        uri=f"invoicely://invoices/{id}/pdf",
                        mimeType="application/pdf",
                        blob=base64.b64encode(response.content).decode("ascii"),
                    ),
                ),
            ]
        )

    async def customer_list(
        self,
        limit: int = 50,
        offset: int = 0,
        search: str | None = None,
    ) -> Any:
        """List customers for the authenticated organization."""

        return await self._client.request(
            "GET",
            "/api/mcp/customers",
            query={"limit": limit, "offset": offset, "search": search},
        )

    async def customer_get(self, id: str) -> Any:
        """Get one customer by customer ID."""

        return await self._client.request("GET", f"/api/mcp/customers/{id}")

    async def recurring_list(
        self,
        limit: int = 50,
        offset: int = 0,
        active: bool | None = None,
    ) -> Any:
        """List recurring invoice templates for the authenticated organization."""

        recurring = await self._client.request("GET", "/api/mcp/backend/recurring")
        if active is not None and isinstance(recurring, list):
            recurring = [item for item in recurring if item.get("active") is active]
        if isinstance(recurring, list):
            return {"recurring": recurring[offset : offset + limit], "total": len(recurring)}
        return recurring

    async def recurring_get(self, id: str) -> Any:
        """Get one recurring invoice template by ID."""

        return await self._client.request("GET", f"/api/mcp/backend/recurring/{id}")

    async def product_list(
        self,
        limit: int = 50,
        offset: int = 0,
        categoryId: str | None = None,
        search: str | None = None,
    ) -> Any:
        """List products for the authenticated organization.

        Supports free-text search, category ID, limit, and offset.
        """

        return await self._client.request(
            "GET",
            "/api/mcp/products",
            query={
                "limit": limit,
                "offset": offset,
                "categoryId": categoryId,
                "search": search,
            },
        )

    async def product_get(self, id: str) -> Any:
        """Get one product by product ID, including category and stock rows."""

        return await self._client.request("GET", f"/api/mcp/products/{id}")

    async def expense_overview(self) -> Any:
        """Return the business expenses dashboard overview for the authenticated organization."""

        return await self._client.request("GET", "/api/mcp/expenses/summary")

    async def get_expense_summary(self) -> Any:
        """Return the business expenses dashboard overview for the authenticated organization."""

        return await self.expense_overview()

    async def list_ledger_entries(
        self,
        from_date: str | None = None,
        to_date: str | None = None,
        kind: ExpenseLedgerKind | None = None,
        limit: int = 5000,
        offset: int = 0,
    ) -> Any:
        """List income and expense ledger entries for the authenticated organization.

        Date values may be ISO timestamps or YYYY-MM-DD dates. The optional kind
        filter accepts INCOME or EXPENSE.
        """

        return await self._client.request(
            "GET",
            "/api/mcp/expenses/ledger",
            query={
                "from": from_date,
                "to": to_date,
                "kind": kind,
                "limit": limit,
                "offset": offset,
            },
        )

    async def get_income_by_category(
        self,
        from_date: str | None = None,
        to_date: str | None = None,
        limit: int = 5000,
        offset: int = 0,
    ) -> Any:
        """List income ledger entries with category totals.

        Defaults to the current UTC month when dates are not supplied.
        """

        return await self._client.request(
            "GET",
            "/api/mcp/expenses/income",
            query={
                "from": from_date,
                "to": to_date,
                "limit": limit,
                "offset": offset,
            },
        )

    async def get_expenses_by_category(
        self,
        from_date: str | None = None,
        to_date: str | None = None,
        limit: int = 5000,
        offset: int = 0,
    ) -> Any:
        """List expense ledger entries with category totals.

        Defaults to the current UTC month when dates are not supplied.
        """

        return await self._client.request(
            "GET",
            "/api/mcp/expenses/spending",
            query={
                "from": from_date,
                "to": to_date,
                "limit": limit,
                "offset": offset,
            },
        )

    async def expense_budget_list(self) -> Any:
        """List expense budgets with the current month's actual spending.

        Returns {"budgets": [{id, category, limit, actual}, ...]} where `limit` is
        the configured monthly budget and `actual` is the category's EXPENSE
        ledger total for the current UTC month. Only categories that have a
        budget configured are included; the list is empty when none exist.
        """

        return await self._client.request("GET", "/api/mcp/backend/expenses/budgets")

    async def expense_report(
        self,
        granularity: ExpenseReportGranularity = "quarterly",
    ) -> Any:
        """Return income vs expense totals per period for trend analysis.

        Returns {"granularity", "periods": [{"period", "income", "expenses"}]},
        oldest first, covering January 1 three years ago to today. income is
        income ledger entries plus invoice payments received; expenses is
        expense ledger entries. granularity is monthly, quarterly (default), or
        annual. Use it for questions like "how did spending change quarter over
        quarter?".
        """

        return await self._client.request(
            "GET",
            "/api/mcp/backend/expenses/report",
            query={"granularity": granularity},
        )

    async def expense_daily_totals(self, year: int | None = None) -> Any:
        """Return total expense spend for each day of a year.

        Returns {"year", "days": [{"date": "YYYY-MM-DD", "amount"}]}, listing
        only days with spending. Defaults to the current year. Useful for
        spotting spending spikes or busy periods.
        """

        return await self._client.request(
            "GET",
            "/api/mcp/backend/expenses/heatmap",
            query={"year": year},
        )

    async def inventory_warehouse_list(self, limit: int = 50, offset: int = 0) -> Any:
        """List warehouses available to the authenticated MCP user."""

        return await self._client.request(
            "GET",
            "/api/mcp/inventory/warehouses",
            query={"limit": limit, "offset": offset},
        )

    async def inventory_stock_get(self, productId: str) -> Any:
        """Get stock quantities for one product across accessible warehouses."""

        return await self._client.request(
            "GET",
            f"/api/mcp/inventory/stock/{productId}",
        )

    async def inventory_movements_list(
        self,
        productId: str | None = None,
        warehouseId: str | None = None,
        type: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Any:
        """List stock movements across accessible warehouses."""

        return await self._client.request(
            "GET",
            "/api/mcp/inventory/movements",
            query={
                "productId": productId,
                "warehouseId": warehouseId,
                "type": type,
                "limit": limit,
                "offset": offset,
            },
        )

    async def report_gstr1_generate(
        self,
        month: int,
        year: int,
        format: Literal["json", "csv"] = "json",
    ) -> Any:
        """Generate a GSTR-1 report for a month and year."""

        return await self._client.request(
            "GET",
            "/api/mcp/backend/reports/gstr1",
            query={"month": f"{year:04d}-{month:02d}", "format": format},
        )

    async def report_activity_log_list(
        self,
        entity: str | None = None,
        action: str | None = None,
        entityId: str | None = None,
        startDate: str | None = None,
        endDate: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Any:
        return missing_backend_endpoint("report_activity_log_list", "GET /api/activity-log")

    async def system_health_check(self) -> Any:
        """Return backend health information for the authenticated MCP server."""

        return await self._client.request("GET", "/api/mcp/backend/health")
