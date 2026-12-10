"""MCP tools that proxy Invoicely backend API routes.

The operation-specific handlers live in neighboring modules so read, create,
update, and delete behavior can be debugged independently while the server keeps
importing a single BackendApiTools class.
"""

from __future__ import annotations

from invoicely_mcp.tools.api_common import (
    ExpenseLedgerKind,
    InventoryMovementType,
    InvoiceStatus,
    ProductKind,
    RecurringInterval,
)
from invoicely_mcp.tools.api_create_tools import BackendCreateTools
from invoicely_mcp.tools.api_delete_tools import BackendDeleteTools
from invoicely_mcp.tools.api_insight_tools import BackendInsightTools
from invoicely_mcp.tools.api_read_tools import BackendReadTools
from invoicely_mcp.tools.api_update_tools import BackendUpdateTools


class BackendApiTools(
    BackendReadTools,
    BackendCreateTools,
    BackendUpdateTools,
    BackendDeleteTools,
    BackendInsightTools,
):
    """Tool handlers that call the existing Next.js backend APIs."""


__all__ = [
    "BackendApiTools",
    "ExpenseLedgerKind",
    "InventoryMovementType",
    "InvoiceStatus",
    "ProductKind",
    "RecurringInterval",
]
