"""Delete backend API MCP tool handlers."""

from __future__ import annotations

from typing import Any

from invoicely_mcp.tools.api_common import BackendToolBase


class BackendDeleteTools(BackendToolBase):
    """Backend API tools that delete existing records."""

    async def invoice_cancel(self, id: str, remark: str) -> Any:
        """Cancel an invoice, recording the reason in its activity log.

        remark is required (for example "Duplicate of INV-0042"). Paid invoices
        and already-cancelled invoices cannot be cancelled. The invoice is kept
        with status CANCELLED, not deleted. Confirm with the user before calling.
        """

        if not remark or not remark.strip():
            return {"error": "A cancellation remark is required."}

        return await self._client.request(
            "DELETE",
            f"/api/mcp/backend/invoices/{id}",
            json_body={"remark": remark.strip()},
        )

    async def recurring_delete(self, id: str) -> Any:
        """Delete a recurring invoice template."""

        return await self._client.request("DELETE", f"/api/mcp/backend/recurring/{id}")

    async def ledger_entry_delete(self, id: str) -> Any:
        """Delete an income or expense ledger entry."""

        return await self._client.request(
            "DELETE", f"/api/mcp/backend/expenses/ledger/{id}"
        )

    async def expense_budget_delete(self, id: str) -> Any:
        """Delete an expense budget by budget ID."""

        return await self._client.request(
            "DELETE", f"/api/mcp/backend/expenses/budgets/{id}"
        )
