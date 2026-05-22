"""Delete backend API MCP tool handlers."""

from __future__ import annotations

from typing import Any

from invoicely_mcp.tools.api_common import BackendToolBase


class BackendDeleteTools(BackendToolBase):
    """Backend API tools that delete existing records."""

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
