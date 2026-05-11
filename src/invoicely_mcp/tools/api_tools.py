"""MCP tools that proxy Invoicely backend API routes."""

from __future__ import annotations

from typing import Any, Literal

from invoicely_mcp.backend_client import BackendApiClient


InvoiceStatus = Literal[
    "DRAFT",
    "SENT",
    "PARTIALLY_PAID",
    "PAID",
    "OVERDUE",
    "CANCELLED",
]
RecurringInterval = Literal["WEEKLY", "MONTHLY", "QUARTERLY", "YEARLY"]


def _body(**values: Any) -> dict[str, Any]:
    return {key: value for key, value in values.items() if value is not None}



def _missing_backend_endpoint(tool_name: str, expected_route: str) -> dict[str, str]:
    return {
        "error": "Backend endpoint is not implemented yet.",
        "tool": tool_name,
        "expectedRoute": expected_route,
    }


class BackendApiTools:
    """Tool handlers that call the existing Next.js backend APIs."""

    def __init__(self, client: BackendApiClient) -> None:
        self._client = client

    async def auth_whoami(self) -> dict[str, Any]:
        """Return the authenticated Invoicely MCP user and organization, including business name."""

        session = self._client.get_current_session()
        try:
            me = await self._client.request("GET", "/api/me")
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
        scopes all results to that organization — no business name needed.

        Parameters:
        - customerName: name of the CUSTOMER (the buyer/client that was billed).
          Use this whenever the user mentions a customer, client, school, college, or any
          external party name. Supports case-insensitive partial matching.
          Example: "invoices for keshavmahavidyalaya" → customerName="keshavmahavidyalaya"
        - customerId: the customer's database ID (use if you have it).
        - status: filter by invoice status (DRAFT, SENT, PAID, OVERDUE, PARTIALLY_PAID, CANCELLED).
        - search: free-text search across invoice number and customer name.
        """

        return await self._client.request(
            "GET",
            "/api/invoices",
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

        Each account has exactly one business. Session auth automatically identifies it —
        no business name parameter is needed or accepted.

        Use this ONLY for broad queries with no specific customer:
          "show all my invoices", "list all invoices", "get all invoices"

        DO NOT use when the user mentions any customer, client, school, college, or
        external party name — use customer_invoice_list with customerName instead:
          "get invoices for keshavmahavidyalaya" → customer_invoice_list
          "invoices for ABC School"              → customer_invoice_list
        """

        return await self._client.request(
            "GET",
            "/api/invoices",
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

        Use this whenever the user mentions any external party name — whether they call it
        a "customer", "client", "business name", "school", "organization", or "company".
        The logged-in account has one business; session auth handles the seller automatically.

        Parameters:
        - customerName: the CUSTOMER's name (the buyer). Use this for any of these phrases:
            "business name = X"       → customerName="X"
            "for client X"            → customerName="X"
            "for school X"            → customerName="X"
            "for organization X"      → customerName="X"
          Supports case-insensitive partial matching, so short names work too.
        - customerId: the customer's database ID (preferred if available).

        Examples:
          "get all invoices for business name = keshavmahavidyalaya"
            → customerName="keshavmahavidyalaya"
          "show invoices for ABC School"
            → customerName="ABC School"
        """

        if not customerId and not customerName:
            return {
                "error": "Provide either customerId or customerName to list customer invoices."
            }

        return await self._client.request(
            "GET",
            "/api/invoices",
            query={
                "customerId": customerId,
                "customerName": resolved_customer_name,
                "status": status,
                "search": search,
                "limit": limit,
                "offset": offset,
            },
        )

    async def invoice_create(
        self,
        invoiceNumber: str,
        issueDate: str,
        dueDate: str,
        customerNameOrId: str,
        items: list[dict[str, Any]],
        customerStateCode: str | None = None,
        customerEmail: str | None = None,
        customerPhone: str | None = None,
        placeOfSupply: str | None = None,
        notes: str | None = None,
    ) -> Any:
        return await self._client.request(
            "POST",
            "/api/invoices",
            json_body=_body(
                invoiceNumber=invoiceNumber,
                issueDate=issueDate,
                dueDate=dueDate,
                customerNameOrId=customerNameOrId,
                customerStateCode=customerStateCode,
                customerEmail=customerEmail,
                customerPhone=customerPhone,
                placeOfSupply=placeOfSupply,
                notes=notes,
                items=items,
            ),
        )

    async def invoice_get(self, id: str) -> Any:
        return await self._client.request("GET", f"/api/invoices/{id}")

    async def invoice_update(
        self,
        id: str,
        invoiceNumber: str | None = None,
        issueDate: str | None = None,
        dueDate: str | None = None,
        customerNameOrId: str | None = None,
        items: list[dict[str, Any]] | None = None,
        customerStateCode: str | None = None,
        notes: str | None = None,
        placeOfSupply: str | None = None,
    ) -> Any:
        return await self._client.request(
            "PUT",
            f"/api/invoices/{id}",
            json_body=_body(
                invoiceNumber=invoiceNumber,
                issueDate=issueDate,
                dueDate=dueDate,
                customerNameOrId=customerNameOrId,
                customerStateCode=customerStateCode,
                items=items,
                notes=notes,
                placeOfSupply=placeOfSupply,
            ),
        )

    async def invoice_delete(self, id: str) -> Any:
        return await self._client.request("DELETE", f"/api/invoices/{id}")

    async def invoice_change_status(self, id: str, status: InvoiceStatus) -> Any:
        return await self._client.request(
            "PATCH",
            f"/api/invoices/{id}/status",
            json_body={"status": status},
        )

    async def customer_list(
        self,
        limit: int = 50,
        offset: int = 0,
        search: str | None = None,
    ) -> Any:
        """List known customers, derived from invoice history until a dedicated backend route exists."""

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
                "/api/invoices",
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

            has_more_invoices = bool(response.get("hasMore")) if isinstance(response, dict) else False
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

    async def customer_create(
        self,
        name: str,
        stateCode: str,
        email: str | None = None,
        phone: str | None = None,
        gstin: str | None = None,
        address: str | None = None,
        isRegistered: bool = False,
    ) -> Any:
        return await self._client.request(
            "POST",
            "/api/customers",
            json_body=_body(
                name=name,
                stateCode=stateCode,
                email=email,
                phone=phone,
                gstin=gstin,
                address=address,
                isRegistered=isRegistered,
            ),
        )

    async def customer_update(
        self,
        id: str,
        name: str | None = None,
        email: str | None = None,
        phone: str | None = None,
        gstin: str | None = None,
        stateCode: str | None = None,
        address: str | None = None,
        isRegistered: bool | None = None,
    ) -> Any:
        return _missing_backend_endpoint("customer_update", "PATCH /api/customers/[id]")

    async def payment_record(
        self,
        invoiceId: str,
        amount: float,
        method: str | None = None,
        notes: str | None = None,
    ) -> Any:
        return await self._client.request(
            "POST",
            f"/api/invoices/{invoiceId}/payment",
            json_body=_body(amount=amount, method=method, notes=notes),
        )

    async def payment_link_create(self, invoiceId: str) -> Any:
        return await self._client.request(
            "POST",
            f"/api/invoices/{invoiceId}/payment-link",
            json_body={},
        )

    async def payment_webhook_process(self, event: str, payload: dict[str, Any]) -> Any:
        return _missing_backend_endpoint("payment_webhook_process", "POST /api/webhooks/razorpay")

    async def payment_gateway_config_upsert(
        self,
        provider: str,
        keyId: str,
        keySecret: str,
        webhookSecret: str,
        isActive: bool,
    ) -> Any:
        return _missing_backend_endpoint(
            "payment_gateway_config_upsert",
            "PUT /api/payment-gateway-config",
        )

    async def recurring_list(
        self,
        limit: int = 50,
        offset: int = 0,
        active: bool | None = None,
    ) -> Any:
        recurring = await self._client.request("GET", "/api/recurring")
        if active is not None and isinstance(recurring, list):
            recurring = [item for item in recurring if item.get("active") is active]
        if isinstance(recurring, list):
            return {"recurring": recurring[offset : offset + limit], "total": len(recurring)}
        return recurring

    async def recurring_create(
        self,
        customerId: str,
        interval: RecurringInterval,
        nextIssueDate: str,
        items: list[dict[str, Any]],
        title: str | None = None,
        endDate: str | None = None,
        dueDays: int = 30,
        autoSend: bool = False,
        notes: str | None = None,
    ) -> Any:
        return await self._client.request(
            "POST",
            "/api/recurring",
            json_body=_body(
                customerId=customerId,
                title=title,
                interval=interval,
                nextIssueDate=nextIssueDate,
                endDate=endDate,
                dueDays=dueDays,
                autoSend=autoSend,
                notes=notes,
                items=items,
            ),
        )

    async def recurring_get(self, id: str) -> Any:
        return await self._client.request("GET", f"/api/recurring/{id}")

    async def recurring_update(
        self,
        id: str,
        customerId: str | None = None,
        title: str | None = None,
        interval: RecurringInterval | None = None,
        nextIssueDate: str | None = None,
        endDate: str | None = None,
        dueDays: int | None = None,
        autoSend: bool | None = None,
        notes: str | None = None,
        items: list[dict[str, Any]] | None = None,
    ) -> Any:
        return await self._client.request(
            "PATCH",
            f"/api/recurring/{id}",
            json_body=_body(
                customerId=customerId,
                title=title,
                interval=interval,
                nextIssueDate=nextIssueDate,
                endDate=endDate,
                dueDays=dueDays,
                autoSend=autoSend,
                notes=notes,
                items=items,
            ),
        )

    async def recurring_toggle_active(self, id: str, active: bool | None = None) -> Any:
        if active is not None:
            current = await self.recurring_get(id)
            if isinstance(current, dict) and current.get("active") is active:
                return {"id": id, "active": active, "changed": False}
        result = await self._client.request("POST", f"/api/recurring/{id}/toggle", json_body={})
        if isinstance(result, dict):
            return {"id": id, **result, "changed": True}
        return result

    async def recurring_manual_run(self, id: str) -> Any:
        return await self._client.request("POST", f"/api/recurring/{id}/run", json_body={})

    async def recurring_delete(self, id: str) -> Any:
        return await self._client.request("DELETE", f"/api/recurring/{id}")

    async def product_list(
        self,
        limit: int = 50,
        offset: int = 0,
        categoryId: str | None = None,
        search: str | None = None,
    ) -> Any:
        return _missing_backend_endpoint("product_list", "GET /api/products")

    async def product_create(
        self,
        name: str,
        productKind: str = "GOOD",
        price: float = 0,
        description: str | None = None,
        sku: str | None = None,
        hsnCode: str | None = None,
        taxRate: float | None = None,
        unit: str | None = None,
        categoryId: str | None = None,
        imageUrls: list[str] | None = None,
    ) -> Any:
        return _missing_backend_endpoint("product_create", "POST /api/products")

    async def product_update(self, id: str, updates: dict[str, Any]) -> Any:
        return _missing_backend_endpoint("product_update", "PATCH /api/products/[id]")

    async def inventory_warehouse_list(self, limit: int = 50, offset: int = 0) -> Any:
        return _missing_backend_endpoint("inventory_warehouse_list", "GET /api/inventory/warehouses")

    async def inventory_stock_get(self, productId: str) -> Any:
        return _missing_backend_endpoint("inventory_stock_get", "GET /api/inventory/stock/[productId]")

    async def inventory_movement_record(
        self,
        productId: str,
        warehouseId: str,
        type: str,
        quantity: float,
        note: str | None = None,
    ) -> Any:
        return _missing_backend_endpoint("inventory_movement_record", "POST /api/inventory/movements")

    async def inventory_movements_list(
        self,
        productId: str | None = None,
        warehouseId: str | None = None,
        type: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Any:
        return _missing_backend_endpoint("inventory_movements_list", "GET /api/inventory/movements")

    async def report_gstr1_generate(
        self,
        month: int,
        year: int,
        format: Literal["json", "csv"] = "json",
    ) -> Any:
        return await self._client.request(
            "GET",
            "/api/reports/gstr1",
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
        return _missing_backend_endpoint("report_activity_log_list", "GET /api/activity-log")

    async def invoice_send_email(
        self,
        invoiceId: str,
        recipientEmail: str | None = None,
        subject: str | None = None,
        message: str | None = None,
    ) -> Any:
        return await self._client.request(
            "POST",
            f"/api/invoices/{invoiceId}/send-email",
            json_body=_body(
                recipientEmail=recipientEmail,
                subject=subject,
                message=message,
            ),
        )

    async def invoice_send_whatsapp(
        self,
        invoiceId: str,
        recipientPhone: str | None = None,
        message: str | None = None,
    ) -> Any:
        return await self._client.request(
            "POST",
            f"/api/invoices/{invoiceId}/send-whatsapp",
            json_body=_body(recipientPhone=recipientPhone, message=message),
        )

    async def storage_sign_upload_url(self, filename: str, contentType: str) -> Any:
        return await self._client.request(
            "POST",
            "/api/storage/sign-upload",
            json_body={"fileName": filename, "contentType": contentType},
        )

    async def system_health_check(self) -> Any:
        return await self._client.request("GET", "/api/health", require_auth=False)

    async def cron_process_recurring_invoices(self) -> Any:
        return await self._client.cron_request("/api/cron/process-recurring")
