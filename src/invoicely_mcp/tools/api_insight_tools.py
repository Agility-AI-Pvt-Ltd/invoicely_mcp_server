"""Analysis tools built by combining invoice list pages client-side.

The invoice backend exposes a paged invoice list (with payments) but no
receivables or statement endpoints, so these tools fetch the relevant invoices
and compute balances here, using the same rules as the app's dashboard:
an invoice owes money while it is DRAFT, SENT, PARTIALLY_PAID, or OVERDUE, and
its balance is its total minus the payments recorded against it.

All amounts returned by these tools are converted to the organization's main
currency unit (rupees), using the amount scale reported by /api/mcp/me.
"""

from __future__ import annotations

import asyncio
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Any

from invoicely_mcp.backend_client import BackendApiError
from invoicely_mcp.tools.api_common import (
    OPEN_INVOICE_STATUSES,
    BackendToolBase,
    InvoiceStatus,
)

_PAGE_SIZE = 100  # /api/mcp/invoices clamps limit to 100.
_MAX_INVOICES = 2000  # Upper bound per fetch so one tool call stays quick.
_CONCURRENT_PAGES = 4
_AGING_BUCKETS = ("current", "1-30", "31-60", "61-90", "90+")


@dataclass(frozen=True)
class _OrgMoney:
    scale: int
    currency: str

    def convert(self, raw: Any) -> float:
        try:
            value = float(raw or 0)
        except (TypeError, ValueError):
            value = 0.0
        return round(value / self.scale, 2)


@dataclass
class _InvoiceFetch:
    invoices: list[dict[str, Any]]
    matched: int  # how many invoices the backend says match the filter

    @property
    def truncated(self) -> bool:
        return len(self.invoices) < self.matched


def _parse_date(value: Any) -> date | None:
    if not value:
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is not None:
        parsed = parsed.astimezone(timezone.utc)
    return parsed.date()


def _today() -> date:
    return datetime.now(timezone.utc).date()


def _raw_paid(invoice: dict[str, Any]) -> float:
    total = 0.0
    for payment in invoice.get("payments") or []:
        if isinstance(payment, dict):
            try:
                total += float(payment.get("amount") or 0)
            except (TypeError, ValueError):
                continue
    return total


def _raw_total(invoice: dict[str, Any]) -> float:
    try:
        return float(invoice.get("total") or 0)
    except (TypeError, ValueError):
        return 0.0


def _customer_ref(invoice: dict[str, Any]) -> dict[str, Any]:
    customer = invoice.get("customer") if isinstance(invoice.get("customer"), dict) else {}
    return {"id": customer.get("id") or invoice.get("customerId"), "name": customer.get("name")}


def _aging_bucket(days_overdue: int) -> str:
    if days_overdue <= 0:
        return "current"
    if days_overdue <= 30:
        return "1-30"
    if days_overdue <= 60:
        return "31-60"
    if days_overdue <= 90:
        return "61-90"
    return "90+"


def _in_range(day: date | None, start: date | None, end: date | None) -> bool:
    if day is None:
        return start is None and end is None
    if start and day < start:
        return False
    if end and day > end:
        return False
    return True


class BackendInsightTools(BackendToolBase):
    """Receivables, statements, and sales summaries computed from invoice data."""

    # ------------------------------------------------------------------ helpers

    async def _org_money(self) -> _OrgMoney:
        try:
            me = await self._client.request("GET", "/api/mcp/me")
        except BackendApiError:
            return _OrgMoney(scale=1, currency="INR")
        scale = me.get("amountScale") if isinstance(me, dict) else None
        organization = me.get("organization") if isinstance(me, dict) else None
        currency = (organization or {}).get("currency") or "INR"
        # Older backends do not report a scale; live data is stored in rupees.
        return _OrgMoney(scale=scale if scale in (1, 100) else 1, currency=currency)

    async def _fetch_invoices(
        self,
        *,
        status: str | None = None,
        customerId: str | None = None,
        customerName: str | None = None,
        search: str | None = None,
    ) -> _InvoiceFetch:
        base_query = {
            "status": status,
            "customerId": customerId,
            "customerName": customerName,
            "search": search,
            "limit": _PAGE_SIZE,
        }
        first = await self._client.request(
            "GET", "/api/mcp/invoices", query={**base_query, "offset": 0}
        )
        if not isinstance(first, dict):
            return _InvoiceFetch(invoices=[], matched=0)

        invoices = [row for row in first.get("invoices") or [] if isinstance(row, dict)]
        matched = int(first.get("total") or len(invoices))
        target = min(matched, _MAX_INVOICES)

        semaphore = asyncio.Semaphore(_CONCURRENT_PAGES)

        async def fetch_page(offset: int) -> list[dict[str, Any]]:
            async with semaphore:
                page = await self._client.request(
                    "GET", "/api/mcp/invoices", query={**base_query, "offset": offset}
                )
            rows = page.get("invoices") if isinstance(page, dict) else None
            return [row for row in rows or [] if isinstance(row, dict)]

        pages = await asyncio.gather(
            *(fetch_page(offset) for offset in range(_PAGE_SIZE, target, _PAGE_SIZE))
        )
        seen = {row.get("id") for row in invoices}
        for rows in pages:
            for row in rows:
                if row.get("id") not in seen:
                    seen.add(row.get("id"))
                    invoices.append(row)
        return _InvoiceFetch(invoices=invoices[:_MAX_INVOICES], matched=matched)

    async def _fetch_open_invoices(
        self,
        statuses: tuple[str, ...],
        search: str | None = None,
    ) -> _InvoiceFetch:
        results = await asyncio.gather(
            *(self._fetch_invoices(status=status, search=search) for status in statuses)
        )
        invoices: list[dict[str, Any]] = []
        matched = 0
        for result in results:
            invoices.extend(result.invoices)
            matched += result.matched
        return _InvoiceFetch(invoices=invoices, matched=matched)

    @staticmethod
    def _receivable_row(
        invoice: dict[str, Any], money: _OrgMoney, today: date
    ) -> dict[str, Any] | None:
        raw_balance = _raw_total(invoice) - _raw_paid(invoice)
        if raw_balance <= 0:
            return None
        due = _parse_date(invoice.get("dueDate"))
        days_overdue = (today - due).days if due and due < today else 0
        return {
            "id": invoice.get("id"),
            "invoiceNumber": invoice.get("invoiceNumber"),
            "status": invoice.get("status"),
            "customer": _customer_ref(invoice),
            "issueDate": str(_parse_date(invoice.get("issueDate")) or ""),
            "dueDate": str(due or ""),
            "total": money.convert(invoice.get("total")),
            "totalPaid": money.convert(_raw_paid(invoice)),
            "balanceDue": money.convert(raw_balance),
            "isOverdue": days_overdue > 0 or invoice.get("status") == "OVERDUE",
            "daysOverdue": days_overdue,
            "agingBucket": _aging_bucket(days_overdue),
        }

    async def _receivables(
        self,
        *,
        statuses: tuple[str, ...],
        search: str | None = None,
    ) -> tuple[list[dict[str, Any]], _OrgMoney, bool]:
        money, fetched = await asyncio.gather(
            self._org_money(),
            self._fetch_open_invoices(statuses, search=search),
        )
        today = _today()
        rows = [
            row
            for row in (self._receivable_row(inv, money, today) for inv in fetched.invoices)
            if row is not None
        ]
        rows.sort(key=lambda row: (-row["daysOverdue"], row["dueDate"] or "9999"))
        return rows, money, fetched.truncated

    # -------------------------------------------------------------------- tools

    async def invoice_payments_overview(
        self,
        status: InvoiceStatus | None = None,
        overdue: bool = False,
        search: str | None = None,
        include_drafts: bool = True,
        limit: int = 50,
        offset: int = 0,
    ) -> Any:
        """List invoices that still have money owing, with balance due and overdue days.

        Returns totals across all matching invoices (totalOutstanding,
        totalOverdue, overdueCount, invoiceCount) plus one page of invoices,
        most overdue first, each with total, totalPaid, balanceDue, dueDate,
        daysOverdue, and customer. Amounts are in the organization's currency.

        - overdue=True: only invoices past their due date.
        - status: limit to one open status (DRAFT, SENT, PARTIALLY_PAID, OVERDUE).
        - include_drafts=False: leave out DRAFT invoices that were never sent.
        - search: matches invoice number or customer name.
        """

        if status is not None and status not in OPEN_INVOICE_STATUSES:
            return {
                "error": f"{status} invoices have nothing outstanding. "
                f"Use one of: {', '.join(OPEN_INVOICE_STATUSES)}."
            }
        statuses = (status,) if status else OPEN_INVOICE_STATUSES
        if not include_drafts and status is None:
            statuses = tuple(s for s in statuses if s != "DRAFT")

        rows, money, truncated = await self._receivables(statuses=statuses, search=search)
        overdue_rows = [row for row in rows if row["isOverdue"]]
        selected = overdue_rows if overdue else rows
        limit = max(1, min(limit, 200))
        offset = max(0, offset)

        return {
            "currency": money.currency,
            "asOf": str(_today()),
            "totalOutstanding": round(sum(row["balanceDue"] for row in rows), 2),
            "totalOverdue": round(sum(row["balanceDue"] for row in overdue_rows), 2),
            "overdueCount": len(overdue_rows),
            "invoiceCount": len(selected),
            "invoices": selected[offset : offset + limit],
            "hasMore": offset + limit < len(selected),
            "truncated": truncated,
        }

    async def receivables_aging(self, include_drafts: bool = True) -> Any:
        """Group money owed by how long it is past due, overall and per customer.

        Buckets: current (not yet due), 1-30, 31-60, 61-90, and 90+ days
        overdue. Customers are sorted by total owed, largest first, each with
        their bucket split and oldest overdue days. Use it to decide who to
        chase for payment first. include_drafts=False leaves out DRAFT
        invoices that were never sent.
        """

        statuses = OPEN_INVOICE_STATUSES
        if not include_drafts:
            statuses = tuple(s for s in statuses if s != "DRAFT")
        rows, money, truncated = await self._receivables(statuses=statuses)

        totals = {bucket: 0.0 for bucket in _AGING_BUCKETS}
        customers: dict[str, dict[str, Any]] = {}
        for row in rows:
            totals[row["agingBucket"]] += row["balanceDue"]
            customer = row["customer"]
            key = customer.get("id") or customer.get("name") or "unknown"
            entry = customers.setdefault(
                key,
                {
                    "customer": customer,
                    "totalOutstanding": 0.0,
                    "invoiceCount": 0,
                    "oldestDaysOverdue": 0,
                    "buckets": {bucket: 0.0 for bucket in _AGING_BUCKETS},
                },
            )
            entry["totalOutstanding"] += row["balanceDue"]
            entry["invoiceCount"] += 1
            entry["oldestDaysOverdue"] = max(entry["oldestDaysOverdue"], row["daysOverdue"])
            entry["buckets"][row["agingBucket"]] += row["balanceDue"]

        customer_rows = sorted(
            customers.values(), key=lambda entry: entry["totalOutstanding"], reverse=True
        )
        for entry in customer_rows:
            entry["totalOutstanding"] = round(entry["totalOutstanding"], 2)
            entry["buckets"] = {k: round(v, 2) for k, v in entry["buckets"].items()}

        return {
            "currency": money.currency,
            "asOf": str(_today()),
            "totalOutstanding": round(sum(totals.values()), 2),
            "buckets": {k: round(v, 2) for k, v in totals.items()},
            "invoiceCount": len(rows),
            "customers": customer_rows,
            "truncated": truncated,
        }

    async def customer_statement(
        self,
        customerId: str | None = None,
        customerName: str | None = None,
        from_date: str | None = None,
        to_date: str | None = None,
    ) -> Any:
        """Build an account statement for one customer: invoices, payments, and balance.

        Give customerId, or customerName (partial match; if it matches several
        customers the tool lists them so you can pick one). from_date/to_date
        (YYYY-MM-DD) limit invoices by issue date. Returns each invoice with
        total, paid, and balance; every payment received on those invoices in
        date order; and totals for invoiced, paid, balance due, and overdue.
        Cancelled invoices are listed but excluded from totals.
        """

        if not customerId and not customerName:
            return {"error": "Provide customerId or customerName."}
        start = _parse_date(from_date)
        end = _parse_date(to_date)
        if (from_date and start is None) or (to_date and end is None):
            return {"error": "from_date and to_date must be dates like 2025-04-01."}

        money, fetched = await asyncio.gather(
            self._org_money(),
            self._fetch_invoices(customerId=customerId, customerName=customerName),
        )

        matched_customers = {
            ref["id"]: ref for ref in (_customer_ref(inv) for inv in fetched.invoices)
        }
        if not fetched.invoices:
            return {
                "error": "No invoices found for that customer.",
                "customerId": customerId,
                "customerName": customerName,
            }
        if not customerId and len(matched_customers) > 1:
            return {
                "error": f'"{customerName}" matches several customers. Call again with customerId.',
                "matches": list(matched_customers.values()),
            }

        today = _today()
        invoices: list[dict[str, Any]] = []
        payments: list[dict[str, Any]] = []
        invoiced = paid = balance = overdue_amount = 0.0
        for invoice in fetched.invoices:
            issued = _parse_date(invoice.get("issueDate"))
            if not _in_range(issued, start, end):
                continue
            status = invoice.get("status")
            due = _parse_date(invoice.get("dueDate"))
            raw_total = _raw_total(invoice)
            raw_paid = _raw_paid(invoice)
            cancelled = status == "CANCELLED"
            invoice_balance = 0.0 if cancelled else max(0.0, money.convert(raw_total - raw_paid))
            invoices.append(
                {
                    "id": invoice.get("id"),
                    "invoiceNumber": invoice.get("invoiceNumber"),
                    "status": status,
                    "issueDate": str(issued or ""),
                    "dueDate": str(due or ""),
                    "total": money.convert(raw_total),
                    "paid": money.convert(raw_paid),
                    "balanceDue": invoice_balance,
                }
            )
            if not cancelled:
                invoiced += money.convert(raw_total)
                paid += money.convert(raw_paid)
                balance += invoice_balance
                if invoice_balance > 0 and due and due < today:
                    overdue_amount += invoice_balance
            for payment in invoice.get("payments") or []:
                if not isinstance(payment, dict):
                    continue
                payments.append(
                    {
                        "date": str(_parse_date(payment.get("paymentDate")) or ""),
                        "amount": money.convert(payment.get("amount")),
                        "method": payment.get("method"),
                        "invoiceNumber": invoice.get("invoiceNumber"),
                    }
                )

        invoices.sort(key=lambda row: row["issueDate"])
        payments.sort(key=lambda row: row["date"])
        customer = next(iter(matched_customers.values()))

        return {
            "customer": customer,
            "currency": money.currency,
            "period": {"from": str(start) if start else None, "to": str(end) if end else None},
            "totalInvoiced": round(invoiced, 2),
            "totalPaid": round(paid, 2),
            "balanceDue": round(balance, 2),
            "overdueAmount": round(overdue_amount, 2),
            "invoices": invoices,
            "payments": payments,
            "truncated": fetched.truncated,
        }

    async def sales_summary(
        self,
        from_date: str | None = None,
        to_date: str | None = None,
        top_customers: int = 5,
    ) -> Any:
        """Summarize sales for a period: invoiced, collected, outstanding, and top customers.

        from_date/to_date are YYYY-MM-DD; they default to the first of the
        current month through today. Returns, for the period: amount invoiced
        and invoice count (by issue date, cancelled excluded), payments
        collected (by payment date), and the top customers by amount invoiced.
        Also returns, as of today: total outstanding and overdue across all
        open invoices, and the count of invoices in each status. For expenses
        use expense_overview or expense_report.
        """

        today = _today()
        start = _parse_date(from_date) if from_date else today.replace(day=1)
        end = _parse_date(to_date) if to_date else today
        if start is None or end is None:
            return {"error": "from_date and to_date must be dates like 2025-04-01."}
        if start > end:
            return {"error": "from_date must be on or before to_date."}

        money, fetched = await asyncio.gather(self._org_money(), self._fetch_invoices())

        invoiced = collected = outstanding = overdue = 0.0
        invoice_count = 0
        status_counts: dict[str, int] = defaultdict(int)
        by_customer: dict[str, dict[str, Any]] = {}
        for invoice in fetched.invoices:
            status = invoice.get("status") or "UNKNOWN"
            status_counts[status] += 1
            for payment in invoice.get("payments") or []:
                if isinstance(payment, dict) and _in_range(
                    _parse_date(payment.get("paymentDate")), start, end
                ):
                    collected += money.convert(payment.get("amount"))

            if status in OPEN_INVOICE_STATUSES:
                row = self._receivable_row(invoice, money, today)
                if row:
                    outstanding += row["balanceDue"]
                    if row["isOverdue"]:
                        overdue += row["balanceDue"]

            if status == "CANCELLED":
                continue
            if not _in_range(_parse_date(invoice.get("issueDate")), start, end):
                continue
            amount = money.convert(invoice.get("total"))
            invoiced += amount
            invoice_count += 1
            customer = _customer_ref(invoice)
            key = customer.get("id") or customer.get("name") or "unknown"
            entry = by_customer.setdefault(
                key, {"customer": customer, "invoiced": 0.0, "invoiceCount": 0}
            )
            entry["invoiced"] += amount
            entry["invoiceCount"] += 1

        top = sorted(by_customer.values(), key=lambda e: e["invoiced"], reverse=True)
        top = top[: max(0, min(top_customers, 50))]
        for entry in top:
            entry["invoiced"] = round(entry["invoiced"], 2)

        return {
            "currency": money.currency,
            "period": {"from": str(start), "to": str(end)},
            "invoiced": round(invoiced, 2),
            "invoiceCount": invoice_count,
            "collected": round(collected, 2),
            "averageInvoice": round(invoiced / invoice_count, 2) if invoice_count else 0.0,
            "topCustomers": top,
            "asOfToday": {
                "date": str(today),
                "totalOutstanding": round(outstanding, 2),
                "totalOverdue": round(overdue, 2),
                "statusCounts": dict(status_counts),
            },
            "truncated": fetched.truncated,
            "note": (
                f"Only the newest {_MAX_INVOICES} invoices were analysed."
                if fetched.truncated
                else None
            ),
        }
