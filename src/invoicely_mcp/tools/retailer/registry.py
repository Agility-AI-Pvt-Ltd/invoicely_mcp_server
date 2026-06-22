"""Tool names exposed to Retailer users."""

TOOL_NAMES = frozenset(
    {
        "add",
        "multiply",
        "invoice_total",
        "auth_whoami",
        "invoice_list",
        "business_invoice_list",
        "customer_invoice_list",
        "invoice_get",
        "customer_list",
        "product_list",
        "invoice_create",
        "customer_create",
        "payment_record",
        "payment_link_create",
        "storage_sign_upload_url",
        "invoice_update",
        "invoice_send_email",
        "invoice_send_whatsapp",
        "system_health_check",
    }
)
