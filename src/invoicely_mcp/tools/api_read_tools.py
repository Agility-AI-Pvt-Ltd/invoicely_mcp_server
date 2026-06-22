"""Read/list backend API MCP tool handlers."""

from __future__ import annotations

from typing import Any, Literal

from invoicely_mcp.tools.api_common import (
    BackendToolBase,
    ExpenseLedgerKind,
    InvoiceStatus,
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

    async def invoice_payments_overview(
        self,
        status: InvoiceStatus | None = None,
        overdue: bool = False,
        search: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Any:
        """List unpaid / pending invoices with payment tracking and balance-due amounts.

        Returns a summary of all outstanding invoices for the organization including:
        - totalOutstanding: total money still owed across all pending invoices
        - totalOverdue: money owed on overdue invoices specifically
        - overdueCount: number of overdue invoices
        - Per-invoice: balanceDue, totalPaid, isOverdue, customer, dueDate

        Use overdue=True to see only overdue invoices.
        Use status to filter to a specific status (PENDING, CONFIRMED, DISPATCHED,
        PARTIALLY_PAID, OVERDUE).
        """

        return await self._client.request(
            "GET",
            "/api/mcp/invoices/payments",
            query={
                "status": status,
                "overdue": "true" if overdue else None,
                "search": search,
                "limit": limit,
                "offset": offset,
            },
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
        """List expense budgets merged with current month's actual spending.

        Returns a rich budget overview including:
        - summary: totalBudgeted, totalSpent, totalSurplus, overallUtilizationPct,
                   overBudgetCategories, warningCategories, unbudgetedSpend
        - categories: per-category breakdown with budgetLimit, currentMonthSpend,
                      previousMonthSpend, surplus, utilizationPct (0-100), momChangePct,
                      and status (ok / warning / over_budget / no_budget)

        Works even when no budgets are configured — unbudgeted categories with actual
        spend still appear under status='no_budget'.
        """

        return await self._client.request("GET", "/api/mcp/expenses/budgets")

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
