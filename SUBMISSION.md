# Claude Connector Submission Notes

## Auth Type

OAuth 2.0 authorization code flow with dynamic client registration, PKCE S256,
refresh tokens, and durable Postgres-backed OAuth state.

## Public URLs

Replace `https://YOUR-MCP-SERVICE` with the deployed Render service origin.

- MCP connector URL: `https://YOUR-MCP-SERVICE`
- Privacy policy URL: `https://YOUR-MCP-SERVICE/privacy`
- Documentation URL: `https://YOUR-MCP-SERVICE/docs`
- Claude callback URL: `https://claude.ai/api/mcp/auth_callback`

## Exposed Tool List

| Tool | Title | Annotation |
|------|-------|------------|
| `add` | Add Numbers | `readOnlyHint: true` |
| `multiply` | Multiply Numbers | `readOnlyHint: true` |
| `invoice_total` | Calculate Invoice Total | `readOnlyHint: true` |
| `auth_whoami` | Get Current Invoicely User | `readOnlyHint: true` |
| `invoice_list` | List Invoices | `readOnlyHint: true` |
| `business_invoice_list` | List Business Invoices | `readOnlyHint: true` |
| `customer_invoice_list` | List Customer Invoices | `readOnlyHint: true` |
| `invoice_get` | Get Invoice | `readOnlyHint: true` |
| `customer_list` | List Customers | `readOnlyHint: true` |
| `recurring_list` | List Recurring Invoices | `readOnlyHint: true` |
| `recurring_get` | Get Recurring Invoice | `readOnlyHint: true` |
| `product_list` | List Products | `readOnlyHint: true` |
| `expense_overview` | Get Expense Overview | `readOnlyHint: true` |
| `report_gstr1_generate` | Generate GSTR-1 Report | `readOnlyHint: true` |
| `system_health_check` | Check System Health | `readOnlyHint: true` |
| `invoice_create` | Create Invoice | `destructiveHint: true` |
| `customer_create` | Create Customer | `destructiveHint: true` |
| `payment_record` | Record Payment | `destructiveHint: true` |
| `payment_link_create` | Create Payment Link | `destructiveHint: true` |
| `recurring_create` | Create Recurring Invoice | `destructiveHint: true` |
| `recurring_manual_run` | Run Recurring Invoice | `destructiveHint: true` |
| `storage_sign_upload_url` | Create Upload URL | `destructiveHint: true` |
| `invoice_update` | Update Invoice | `destructiveHint: true` |
| `recurring_update` | Update Recurring Invoice | `destructiveHint: true` |
| `recurring_toggle_active` | Toggle Recurring Invoice | `destructiveHint: true` |
| `invoice_send_email` | Send Invoice Email | `destructiveHint: true` |
| `invoice_send_whatsapp` | Send Invoice WhatsApp | `destructiveHint: true` |
| `cron_process_recurring_invoices` | Process Recurring Invoices | `destructiveHint: true` |
| `recurring_delete` | Delete Recurring Invoice | `destructiveHint: true` |

## Hidden Until Backend Support Exists

The default `all` tool group does not expose placeholder-backed tools whose
backend routes are not implemented yet:

- `inventory_warehouse_list`
- `inventory_stock_get`
- `inventory_movements_list`
- `report_activity_log_list`
- `product_create`
- `inventory_movement_record`
- `payment_webhook_process`
- `payment_gateway_config_upsert`
- `customer_update`
- `product_update`

## Reviewer Test Instructions

1. Open the Claude connector URL.
2. Connect with OAuth.
3. Generate an Invoicely verification code from the test Invoicely account.
4. Paste the verification code into the connector login page.
5. Verify read tools first, for example `auth_whoami`, `invoice_list`,
   `expense_overview`, and `system_health_check`.
6. Verify mutating tools with test data only, for example `customer_create`,
   `invoice_create`, `payment_link_create`, and `recurring_delete`.

Add the actual test account instructions and verification-code generation steps
before submission.

## Local Verification Completed

- Tool annotations validated against `mcp==1.27.0`.
- Local tool list contains 28 exposed tools.
- Local OAuth authorization-server metadata returns 200.
- Local OAuth protected-resource metadata returns 200.
- PKCE metadata advertises `S256`.
- Dynamic registration accepts `https://claude.ai/api/mcp/auth_callback`.
- `/privacy` and `/docs` return public HTML pages locally.
