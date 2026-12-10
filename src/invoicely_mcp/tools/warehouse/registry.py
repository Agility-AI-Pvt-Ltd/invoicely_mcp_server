"""Tool names exposed to Warehouse users."""

TOOL_NAMES = frozenset(
    {
        "add",
        "multiply",
        "invoice_total",
        "auth_whoami",
        # finance / expenses (read + write)
        "expense_overview",
        "get_expense_summary",
        "list_ledger_entries",
        "get_income_by_category",
        "get_expenses_by_category",
        "expense_budget_list",
        "expense_report",
        "expense_daily_totals",
        "add_income",
        "add_expense",
        "add_ledger_entry",
        # products
        "product_list",
        "product_get",
        # subscriptions (read-only)
        "recurring_list",
        "recurring_get",
        # invoice payments (read-only)
        "invoice_payments_overview",
        # inventory
        "inventory_warehouse_list",
        "inventory_stock_get",
        "inventory_movements_list",
        "inventory_movement_record",
        "inventory_transfer_create",
        "inventory_stock_set",
        "system_health_check",
    }
)
