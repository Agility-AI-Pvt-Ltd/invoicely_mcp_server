"""Tool names exposed to Factory users."""

TOOL_NAMES = frozenset(
    {
        "add",
        "multiply",
        "invoice_total",
        "auth_whoami",
        "invoice_list",
        "business_invoice_list",
        "invoice_get",
        "invoice_pdf_get",
        "product_list",
        "product_get",
        "product_create",
        "inventory_warehouse_list",
        "inventory_stock_get",
        "inventory_movements_list",
        "inventory_movement_record",
        "inventory_stock_set",
        "payment_record",
        "payment_link_create",
        "storage_sign_upload_url",
        "invoice_send_email",
        "invoice_send_whatsapp",
        "system_health_check",
    }
)
