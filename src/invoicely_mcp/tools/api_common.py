"""Shared helpers for backend API MCP tool handlers."""

from __future__ import annotations

from typing import Any, Literal

from invoicely_mcp.backend_client import BackendApiClient


# Must match the InvoiceStatus enum in the invoice app's Prisma schema; the
# backend silently ignores status filters it does not recognise.
InvoiceStatus = Literal[
    "DRAFT",
    "SENT",
    "PARTIALLY_PAID",
    "PAID",
    "OVERDUE",
    "CANCELLED",
]
# Statuses a user may set by hand (paid states come from recording payments,
# cancellation goes through invoice_cancel so a remark is captured).
ManualInvoiceStatus = Literal["DRAFT", "SENT", "OVERDUE"]
# Statuses the app's dashboard counts as still owing money.
OPEN_INVOICE_STATUSES: tuple[str, ...] = ("DRAFT", "SENT", "PARTIALLY_PAID", "OVERDUE")
PdfTemplate = Literal["modern", "classic", "minimal", "tax"]
ExpenseReportGranularity = Literal["monthly", "quarterly", "annual"]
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
