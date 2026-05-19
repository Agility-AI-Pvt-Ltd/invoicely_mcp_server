"""Delete backend API MCP tool handlers."""

from __future__ import annotations

from typing import Any

from invoicely_mcp.tools.api_common import BackendToolBase


class BackendDeleteTools(BackendToolBase):
    """Backend API tools that delete existing records."""

    async def invoice_delete(self, id: str, remark: str) -> Any:
        return await self._client.request(
            "DELETE",
            f"/api/mcp/backend/invoices/{id}",
            json_body={"remark": remark},
        )

    async def recurring_delete(self, id: str) -> Any:
        return await self._client.request("DELETE", f"/api/mcp/backend/recurring/{id}")
