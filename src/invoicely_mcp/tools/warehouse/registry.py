"""Tool names exposed to Warehouse users."""

TOOL_NAMES = frozenset(
    {
        "add",
        "multiply",
        "invoice_total",
        "auth_whoami",
        "product_list",
        "inventory_warehouse_list",
        "inventory_stock_get",
        "inventory_movements_list",
        "inventory_movement_record",
        "system_health_check",
    }
)
