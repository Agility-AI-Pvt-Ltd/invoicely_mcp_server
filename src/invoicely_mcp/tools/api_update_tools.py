"""Update backend API MCP tool handlers."""

from __future__ import annotations

from typing import Any

from invoicely_mcp.tools.api_common import (
    BackendToolBase,
    InvoiceStatus,
    RecurringInterval,
    body_without_none,
    missing_backend_endpoint,
)


class BackendUpdateTools(BackendToolBase):
    """Backend API tools that update existing records or configuration."""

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
        if any(
            value is None
            for value in (
                invoiceNumber,
                issueDate,
                dueDate,
                customerNameOrId,
                items,
            )
        ):
            existing = await self._client.request("GET", f"/api/mcp/backend/invoices/{id}")
            if not isinstance(existing, dict):
                return existing

            customer = existing.get("customer") if isinstance(existing.get("customer"), dict) else {}
            current_items = existing.get("items") if isinstance(existing.get("items"), list) else []

            if invoiceNumber is None:
                invoiceNumber = existing.get("invoiceNumber")
            if issueDate is None and existing.get("issueDate") is not None:
                issueDate = str(existing.get("issueDate"))
            if dueDate is None and existing.get("dueDate") is not None:
                dueDate = str(existing.get("dueDate"))
            if customerNameOrId is None:
                customerNameOrId = customer.get("id") or customer.get("name")
            if items is None:
                items = [
                    {
                        "description": item.get("description"),
                        "hsnCode": item.get("hsnCode"),
                        "quantity": item.get("quantity"),
                        "unitPrice": item.get("unitPrice"),
                        "taxRate": item.get("taxRate"),
                        "discount": item.get("discount", 0),
                        "productId": item.get("productId"),
                    }
                    for item in current_items
                    if isinstance(item, dict)
                ]
            if customerStateCode is None:
                customerStateCode = customer.get("stateCode")
            if notes is None and "notes" in existing:
                notes = existing.get("notes")
            if placeOfSupply is None and "placeOfSupply" in existing:
                placeOfSupply = existing.get("placeOfSupply")

        return await self._client.request(
            "PUT",
            f"/api/mcp/backend/invoices/{id}",
            json_body=body_without_none(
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

    async def invoice_change_status(self, id: str, status: InvoiceStatus) -> Any:
        return await self._client.request(
            "PATCH",
            f"/api/mcp/backend/invoices/{id}/status",
            json_body={"status": status},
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
        return missing_backend_endpoint("customer_update", "PATCH /api/customers/[id]")

    async def payment_gateway_config_upsert(
        self,
        provider: str,
        keyId: str,
        keySecret: str,
        webhookSecret: str,
        isActive: bool,
    ) -> Any:
        return missing_backend_endpoint(
            "payment_gateway_config_upsert",
            "PUT /api/payment-gateway-config",
        )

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
            f"/api/mcp/backend/recurring/{id}",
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

    async def recurring_toggle_active(self, id: str, active: bool | None = None) -> Any:
        if active is not None:
            current = await self.recurring_get(id)
            if isinstance(current, dict) and current.get("active") is active:
                return {"id": id, "active": active, "changed": False}
        result = await self._client.request(
            "POST",
            f"/api/mcp/backend/recurring/{id}/toggle",
            json_body={},
        )
        if isinstance(result, dict):
            return {"id": id, **result, "changed": True}
        return result

    async def product_update(self, id: str, updates: dict[str, Any]) -> Any:
        return missing_backend_endpoint("product_update", "PATCH /api/products/[id]")
