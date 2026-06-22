"""Tool names exposed to Warehouse users."""

TOOL_NAMES = frozenset(
    {
        "add",
        "multiply",
        "invoice_total",
        "auth_whoami",
        "expense_overview",
        "get_expense_summary",
        "product_list",
        "product_get",
        "inventory_warehouse_list",
        "inventory_stock_get",
        "inventory_movements_list",
        "inventory_movement_record",
        "inventory_transfer_create",
        "inventory_stock_set",
        "system_health_check",
    }
)
