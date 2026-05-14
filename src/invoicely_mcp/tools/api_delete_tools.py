"""Delete backend API MCP tool handlers."""

from __future__ import annotations

from typing import Any

from invoicely_mcp.tools.api_common import BackendToolBase


class BackendDeleteTools(BackendToolBase):
    """Backend API tools that delete existing records."""

    async def invoice_delete(self, id: str) -> Any:
        return await self._client.request("DELETE", f"/api/invoices/{id}")

    async def recurring_delete(self, id: str) -> Any:
        return await self._client.request("DELETE", f"/api/recurring/{id}")
