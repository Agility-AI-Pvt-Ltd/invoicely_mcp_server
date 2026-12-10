"""Create/action backend API MCP tool handlers."""

from __future__ import annotations

from typing import Any

from invoicely_mcp.tools.api_common import (
    BackendToolBase,
    ExpenseLedgerKind,
    InventoryMovementType,
    ProductKind,
    RecurringInterval,
    body_without_none,
    missing_backend_endpoint,
)


class BackendCreateTools(BackendToolBase):
    """Backend API tools that create records or trigger action routes."""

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
        """Create an invoice for the authenticated organization."""

        return await self._client.request(
            "POST",
            "/api/mcp/backend/invoices",
            json_body=body_without_none(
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
        """Create a customer for the authenticated organization.

        stateCode is the 2-digit GST state code (e.g. "27" for Maharashtra).
        phone must be 10 digits and gstin 15 uppercase letters/digits when
        given. Customer names are unique per organization (case-insensitive);
        a duplicate name is rejected.
        """

        return await self._client.request(
            "POST",
            "/api/mcp/backend/customers",
            json_body=body_without_none(
                name=name,
                stateCode=stateCode,
                email=email,
                phone=phone,
                gstin=gstin,
                address=address,
                isRegistered=isRegistered,
            ),
        )

    async def payment_record(
        self,
        invoiceId: str,
        amount: float,
        method: str | None = None,
        notes: str | None = None,
    ) -> Any:
        """Record a payment against an invoice."""

        return await self._client.request(
            "POST",
            f"/api/mcp/backend/invoices/{invoiceId}/payment",
            json_body=body_without_none(amount=amount, method=method, notes=notes),
        )

    async def payment_link_create(self, invoiceId: str) -> Any:
        """Create a payment link for an invoice."""

        return await self._client.request(
            "POST",
            f"/api/mcp/backend/invoices/{invoiceId}/payment-link",
            json_body={},
        )

    async def payment_webhook_process(self, event: str, payload: dict[str, Any]) -> Any:
        return missing_backend_endpoint(
            "payment_webhook_process",
            "POST /api/webhooks/razorpay",
        )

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
        """Create a recurring invoice template."""

        return await self._client.request(
            "POST",
            "/api/mcp/backend/recurring",
            json_body=body_without_none(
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

    async def recurring_manual_run(self, id: str) -> Any:
        """Generate an invoice from a recurring invoice template."""

        return await self._client.request(
            "POST",
            f"/api/mcp/backend/recurring/{id}/run",
            json_body={},
        )

    async def product_create(
        self,
        name: str,
        productKind: ProductKind = "GOOD",
        price: float = 0,
        description: str | None = None,
        sku: str | None = None,
        hsnCode: str | None = None,
        taxRate: float | None = None,
        unit: str | None = None,
        categoryId: str | None = None,
        costPrice: float | None = None,
        mrp: float | None = None,
        imageUrls: list[str] | None = None,
    ) -> Any:
        """Create a product or service in the authenticated organization catalog."""

        return await self._client.request(
            "POST",
            "/api/mcp/products",
            json_body=body_without_none(
                name=name,
                productKind=productKind,
                price=price,
                description=description,
                sku=sku,
                hsnCode=hsnCode,
                taxRate=taxRate,
                unit=unit,
                categoryId=categoryId,
                costPrice=costPrice,
                mrp=mrp,
                imageUrls=imageUrls,
            ),
        )

    async def inventory_movement_record(
        self,
        productId: str,
        warehouseId: str,
        type: InventoryMovementType,
        quantity: float,
        note: str | None = None,
        idempotencyKey: str | None = None,
    ) -> Any:
        """Record a stock movement and update on-hand inventory."""

        return await self._client.request(
            "POST",
            "/api/mcp/inventory/movements",
            json_body=body_without_none(
                productId=productId,
                warehouseId=warehouseId,
                type=type,
                quantity=quantity,
                note=note,
                idempotencyKey=idempotencyKey,
            ),
        )

    async def inventory_transfer_create(
        self,
        fromWarehouseId: str,
        toWarehouseId: str,
        productId: str,
        quantity: float,
        note: str | None = None,
    ) -> Any:
        """Transfer stock between two warehouses as a paired out/in movement.

        BEFORE calling this tool, ALWAYS guide the user through these steps
        if they have not already provided all required IDs:

        STEP 1 — Discover warehouses (if fromWarehouseId / toWarehouseId unknown):
            Call inventory_warehouse_list and show the user the list.
            Ask: "Which warehouse do you want to transfer FROM, and which one TO?"

        STEP 2 — Discover product (if productId unknown):
            Call product_list (or product_list with a search term) and show results.
            Ask: "Which product do you want to transfer?"

        STEP 3 — Check available stock (always recommended):
            Call inventory_stock_get(productId) to show current stock per warehouse.
            Warn the user if source stock is zero or lower than requested quantity.

        STEP 4 — Confirm before executing:
            Summarize the transfer to the user:
            "Transfer <quantity> units of <product name> from <source> to <destination>. Proceed?"
            Only call this tool after the user confirms.

        STEP 5 — Execute the transfer:
            Call this tool with the resolved IDs and quantity.
            On success, tell the user:
            - What was transferred and how much
            - From/To warehouse names (not just IDs)
            - That the destination warehouse has been notified
            - The transfer ID for their records

        ERROR HANDLING — if the transfer fails, explain clearly:
            - "insufficient stock"     → source warehouse does not have enough units
            - "Only physical goods"    → services/non-goods cannot be transferred
            - "must be different"      → source and destination are the same
            - "not available"          → user does not have access to that warehouse
            - "not enabled"            → inventory tracking is off for this org (contact Admin)

        NATURAL LANGUAGE — users may say things like:
            "Move 50 bags of cement from Delhi to Mumbai"
            "Transfer 100 units of Steel Rods to the Pune warehouse"
        In that case resolve warehouse and product names using list calls before proceeding.

        Optional note field: if the user mentions a reason (e.g. "monthly replenishment"),
        include it as the note — it will be saved on the movement record.
        """

        return await self._client.request(
            "POST",
            "/api/mcp/inventory/transfers",
            json_body=body_without_none(
                fromWarehouseId=fromWarehouseId,
                toWarehouseId=toWarehouseId,
                productId=productId,
                quantity=quantity,
                note=note,
            ),
        )

    async def invoice_send_email(
        self,
        invoiceId: str,
        recipientEmail: str | None = None,
        subject: str | None = None,
        message: str | None = None,
    ) -> Any:
        """Send an invoice to an email recipient."""

        return await self._client.request(
            "POST",
            f"/api/mcp/backend/invoices/{invoiceId}/send-email",
            json_body=body_without_none(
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
        """Send an invoice to a WhatsApp recipient."""

        return await self._client.request(
            "POST",
            f"/api/mcp/backend/invoices/{invoiceId}/send-whatsapp",
            json_body=body_without_none(recipientPhone=recipientPhone, message=message),
        )

    async def storage_sign_upload_url(self, filename: str, contentType: str) -> Any:
        """Create a signed upload URL for invoice-related file storage."""

        return await self._client.request(
            "POST",
            "/api/mcp/backend/storage/sign-upload",
            json_body={"fileName": filename, "contentType": contentType},
        )

    async def cron_process_recurring_invoices(self) -> Any:
        """Process recurring invoice templates that are due for generation."""

        return await self._client.cron_request(
            "/api/mcp/backend/cron/process-recurring"
        )

    async def add_ledger_entry(
        self,
        kind: ExpenseLedgerKind,
        category: str,
        amount: float,
        occurredAt: str,
        description: str | None = None,
        currency: str = "INR",
    ) -> Any:
        """Add an income or expense ledger entry."""

        return await self._client.request(
            "POST",
            "/api/mcp/expenses/ledger",
            json_body=body_without_none(
                kind=kind,
                category=category,
                amount=amount,
                occurredAt=occurredAt,
                description=description,
                currency=currency,
            ),
        )

    async def add_income(
        self,
        category: str,
        amount: float,
        occurredAt: str,
        description: str | None = None,
        currency: str = "INR",
    ) -> Any:
        """Add an income ledger entry."""

        return await self.add_ledger_entry(
            kind="INCOME",
            category=category,
            amount=amount,
            occurredAt=occurredAt,
            description=description,
            currency=currency,
        )

    async def add_expense(
        self,
        category: str,
        amount: float,
        occurredAt: str,
        description: str | None = None,
        currency: str = "INR",
    ) -> Any:
        """Add an expense ledger entry."""

        return await self.add_ledger_entry(
            kind="EXPENSE",
            category=category,
            amount=amount,
            occurredAt=occurredAt,
            description=description,
            currency=currency,
        )

    async def expense_budget_upsert(
        self,
        category: str,
        limitAmount: float,
        currency: str = "INR",
    ) -> Any:
        """Create or update the expense budget for a category."""

        return await self._client.request(
            "POST",
            "/api/mcp/backend/expenses/budgets",
            json_body=body_without_none(
                category=category,
                limitAmount=limitAmount,
                currency=currency,
            ),
        )
