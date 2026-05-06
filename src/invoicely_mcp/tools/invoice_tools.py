"""Invoice calculation helpers used by MCP tool wrappers."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

from pydantic import BaseModel, Field


MONEY_QUANT = Decimal("0.01")


class InvoiceLineItem(BaseModel):
    """Single invoice line item."""

    description: str = Field(..., min_length=1)
    quantity: Decimal = Field(..., ge=0)
    unit_price: Decimal = Field(..., ge=0)


class InvoiceTotal(BaseModel):
    """Calculated invoice total."""

    subtotal: Decimal
    discount: Decimal
    taxable_amount: Decimal
    tax: Decimal
    total: Decimal


def _money(value: Decimal) -> Decimal:
    return value.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)


class InvoiceTools:
    """Business logic for invoice-related MCP tools."""

    @staticmethod
    def calculate_total(
        items: list[InvoiceLineItem],
        tax_rate: Decimal = Decimal("0"),
        discount: Decimal = Decimal("0"),
    ) -> InvoiceTotal:
        subtotal = sum((item.quantity * item.unit_price for item in items), Decimal("0"))
        bounded_discount = min(max(discount, Decimal("0")), subtotal)
        taxable_amount = subtotal - bounded_discount
        tax = taxable_amount * tax_rate

        return InvoiceTotal(
            subtotal=_money(subtotal),
            discount=_money(bounded_discount),
            taxable_amount=_money(taxable_amount),
            tax=_money(tax),
            total=_money(taxable_amount + tax),
        )
