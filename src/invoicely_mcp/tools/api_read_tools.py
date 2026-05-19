"""Read/list backend API MCP tool handlers."""

from __future__ import annotations

from typing import Any, Literal

from invoicely_mcp.tools.api_common import (
    BackendToolBase,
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

        The logged-in account has exactly one business/organization. Session auth automatically
        scopes all results to that organization - no business name needed.

        Parameters:
        - customerName: name of the CUSTOMER (the buyer/client that was billed).
          Use this whenever the user mentions a customer, client, school, college, or any
          external party name. Supports case-insensitive partial matching.
          Example: "invoices for keshavmahavidyalaya" -> customerName="keshavmahavidyalaya"
        - customerId: the customer's database ID (use if you have it).
        - status: filter by invoice status (DRAFT, SENT, PAID, OVERDUE, PARTIALLY_PAID, CANCELLED).
        - search: free-text search across invoice number and customer name.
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
        """List ALL invoices for the currently logged-in business (no customer filter).

        Each account has exactly one business. Session auth automatically identifies it -
        no business name parameter is needed or accepted.

        Use this ONLY for broad queries with no specific customer:
          "show all my invoices", "list all invoices", "get all invoices"

        DO NOT use when the user mentions any customer, client, school, college, or
        external party name - use customer_invoice_list with customerName instead:
          "get invoices for keshavmahavidyalaya" -> customer_invoice_list
          "invoices for ABC School"              -> customer_invoice_list
        """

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
        """List invoices issued TO a specific customer, client, school, college, or business.

        Use this whenever the user mentions any external party name - whether they call it
        a "customer", "client", "business name", "school", "organization", or "company".
        The logged-in account has one business; session auth handles the seller automatically.

        Parameters:
        - customerName: the CUSTOMER's name (the buyer). Use this for any of these phrases:
            "business name = X"       -> customerName="X"
            "for client X"            -> customerName="X"
            "for school X"            -> customerName="X"
            "for organization X"      -> customerName="X"
          Supports case-insensitive partial matching, so short names work too.
        - customerId: the customer's database ID (preferred if available).

        Examples:
          "get all invoices for business name = keshavmahavidyalaya"
            -> customerName="keshavmahavidyalaya"
          "show invoices for ABC School"
            -> customerName="ABC School"
        """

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
        return await self._client.request("GET", f"/api/mcp/backend/invoices/{id}")

    async def invoice_pdf_download_url(
        self,
        id: str,
        template: Literal["modern", "classic", "minimal"] | None = None,
    ) -> Any:
        """Return a protected download URL for an invoice PDF.

        The returned URL points at the Next.js MCP backend proxy and requires the same
        authenticated Invoicely session that can access the invoice itself.
        """

        await self.invoice_get(id)
        query = {"template": template} if template else None
        return {
            "invoiceId": id,
            "downloadUrl": self._client.build_url(
                f"/api/mcp/backend/invoices/{id}/pdf",
                query=query,
            ),
            "method": "GET",
            "requiresAuthentication": True,
            "note": (
                "Open this URL with the same authenticated Invoicely session used for MCP "
                "to download the PDF."
            ),
        }


    async def customer_list(
        self,
        limit: int = 50,
        offset: int = 0,
        search: str | None = None,
    ) -> Any:
        """List known customers from invoice history until a backend route exists."""

        batch_size = 100
        target_count = max(offset, 0) + max(limit, 1)
        invoice_offset = 0
        pages_fetched = 0
        max_pages = 10
        customer_map: dict[str, dict[str, Any]] = {}
        has_more_invoices = False

        while len(customer_map) < target_count and pages_fetched < max_pages:
            response = await self._client.request(
                "GET",
                "/api/mcp/invoices",
                query={
                    "customerName": search,
                    "limit": batch_size,
                    "offset": invoice_offset,
                },
            )

            invoices = response.get("invoices", []) if isinstance(response, dict) else []
            for invoice in invoices:
                customer = invoice.get("customer")
                if not isinstance(customer, dict):
                    continue
                customer_key = str(customer.get("id") or customer.get("name") or "")
                if customer_key:
                    customer_map.setdefault(customer_key, customer)

            has_more_invoices = (
                bool(response.get("hasMore")) if isinstance(response, dict) else False
            )
            if not invoices or not has_more_invoices:
                break

            invoice_offset += batch_size
            pages_fetched += 1

        customers = list(customer_map.values())
        paginated_customers = customers[max(offset, 0) : max(offset, 0) + max(limit, 1)]

        return {
            "customers": paginated_customers,
            "total": len(customers),
            "hasMore": max(offset, 0) + len(paginated_customers) < len(customers)
            or has_more_invoices,
            "partial": has_more_invoices,
            "source": "invoice_history",
            "note": (
                "Derived from customers attached to invoices because GET /api/customers "
                "is not implemented on the backend yet."
            ),
        }

    async def recurring_list(
        self,
        limit: int = 50,
        offset: int = 0,
        active: bool | None = None,
    ) -> Any:
        recurring = await self._client.request("GET", "/api/mcp/backend/recurring")
        if active is not None and isinstance(recurring, list):
            recurring = [item for item in recurring if item.get("active") is active]
        if isinstance(recurring, list):
            return {"recurring": recurring[offset : offset + limit], "total": len(recurring)}
        return recurring

    async def recurring_get(self, id: str) -> Any:
        return await self._client.request("GET", f"/api/mcp/backend/recurring/{id}")

    async def product_list(
        self,
        limit: int = 50,
        offset: int = 0,
        categoryId: str | None = None,
        search: str | None = None,
    ) -> Any:
        """List products for the authenticated organization.

        Use this for requests like "list all my products", "show catalog", or
        "find products matching X". Supports free-text search and optional category id.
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

    async def inventory_warehouse_list(self, limit: int = 50, offset: int = 0) -> Any:
        return missing_backend_endpoint(
            "inventory_warehouse_list",
            "GET /api/inventory/warehouses",
        )

    async def inventory_stock_get(self, productId: str) -> Any:
        return missing_backend_endpoint(
            "inventory_stock_get",
            "GET /api/inventory/stock/[productId]",
        )

    async def inventory_movements_list(
        self,
        productId: str | None = None,
        warehouseId: str | None = None,
        type: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Any:
        return missing_backend_endpoint(
            "inventory_movements_list",
            "GET /api/inventory/movements",
        )

    async def report_gstr1_generate(
        self,
        month: int,
        year: int,
        format: Literal["json", "csv"] = "json",
    ) -> Any:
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
        return await self._client.request("GET", "/api/mcp/backend/health")
