"""Shared helpers for backend API MCP tool handlers."""

from __future__ import annotations

from typing import Any, Literal

from invoicely_mcp.backend_client import BackendApiClient


InvoiceStatus = Literal[
    "PENDING",
    "CONFIRMED",
    "DISPATCHED",
    "PARTIALLY_PAID",
    "PAID",
    "OVERDUE",
    "CANCELLED",
]
RecurringInterval = Literal["WEEKLY", "MONTHLY", "QUARTERLY", "YEARLY"]
ExpenseLedgerKind = Literal["INCOME", "EXPENSE"]
ProductKind = Literal["GOOD", "SERVICE"]
InventoryMovementType = Literal[
    "SALE",
    "SALE_REVERSAL",
    "ADJUSTMENT",
    "INITIAL",
    "TRANSFER_OUT",
    "TRANSFER_IN",
]


def body_without_none(**values: Any) -> dict[str, Any]:
    """Return a JSON body without fields that were not supplied."""

    return {key: value for key, value in values.items() if value is not None}


def missing_backend_endpoint(tool_name: str, expected_route: str) -> dict[str, str]:
    return {
        "error": "Backend endpoint is not implemented yet.",
        "tool": tool_name,
        "expectedRoute": expected_route,
    }


class BackendToolBase:
    """Base class shared by operation-specific backend API tool mixins."""

    def __init__(self, client: BackendApiClient) -> None:
        self._client = client
