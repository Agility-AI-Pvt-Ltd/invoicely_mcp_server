# Invoicely MCP Server

Authenticated Model Context Protocol server for Invoicely. It runs as a Python
MCP server over Streamable HTTP for remote connectors, and can also run over
stdio for local Claude Desktop development.

The server exposes Invoicely invoice, customer, payment, recurring invoice,
expense ledger, budget, report, storage, and system-health workflows through
Claude-compatible MCP tools. It includes an OAuth 2.0 authorization-code flow
with dynamic client registration, PKCE, refresh tokens, and optional
Postgres-backed OAuth state for production deployments.

Deployed service:

```text
https://invoicely-mcp-server.onrender.com
```

Public pages:

- Privacy policy: `https://invoicely-mcp-server.onrender.com/privacy`
- Connector documentation: `https://invoicely-mcp-server.onrender.com/docs`

## Features

- Streamable HTTP MCP transport for remote MCP clients
- Optional stdio transport for Claude Desktop local auto-launch
- OAuth 2.0 authorization-code flow with dynamic client registration
- PKCE S256 support through the MCP Python SDK auth flow
- Refresh tokens and token introspection endpoint
- Verification-code login page for connecting an Invoicely account
- Durable OAuth storage through Postgres, with in-memory fallback for local use
- Organization-scoped backend API requests using the verified backend access token
- Tool group controls for read/create/update/delete exposure
- Public `/privacy` and `/docs` routes for connector review
- Official MCP Registry manifest in `.mcp/server.json`

## Tool Summary

The default `MCP_ENABLED_TOOL_GROUPS=all` configuration registers 61 tools:
3 local utility tools plus 58 authenticated backend tools.

### Local Utility Tools

| Tool | Description |
|------|-------------|
| `add` | Add two numbers |
| `multiply` | Multiply two numbers |
| `invoice_total` | Calculate subtotal, tax, discount, and total from invoice line items |

### Read Tools

| Tool | Description |
|------|-------------|
| `auth_whoami` | Return the authenticated Invoicely user, organization, scopes, and token expiry data |
| `invoice_list` | List and search invoices with status, customer, search, limit, and offset filters |
| `business_invoice_list` | List organization invoices without a customer filter |
| `customer_invoice_list` | List invoices for a specific customer by customer ID or name |
| `invoice_get` | Get one invoice by ID |
| `invoice_pdf_get` | Download an invoice as a PDF (embedded file), optionally with a chosen template |
| `invoice_payments_overview` | List invoices with money still owing: balance due, days overdue, outstanding and overdue totals |
| `receivables_aging` | Group money owed into current / 1-30 / 31-60 / 61-90 / 90+ days overdue, overall and per customer |
| `customer_statement` | Account statement for one customer: invoices, payments, balance due, overdue amount |
| `sales_summary` | Invoiced, collected, average invoice, and top customers for a period, plus outstanding/overdue today |
| `customer_list` | List customers derived from invoice history |
| `recurring_list` | List recurring invoice templates |
| `recurring_get` | Get one recurring invoice template |
| `product_list` | List products with category, search, limit, and offset filters |
| `expense_overview` | Return the expense dashboard summary |
| `get_expense_summary` | Alias for the expense dashboard summary |
| `list_ledger_entries` | List income and expense ledger entries with date, kind, limit, and offset filters |
| `get_income_by_category` | List income ledger entries with category totals |
| `get_expenses_by_category` | List expense ledger entries with category totals |
| `expense_budget_list` | List expense budgets and current spend by category |
| `expense_report` | Income vs expense totals per month, quarter, or year |
| `expense_daily_totals` | Total expense spend per day for a year |
| `report_gstr1_generate` | Generate a GSTR-1 report for a month and year |
| `system_health_check` | Return backend health information |

### Create And Action Tools

| Tool | Description |
|------|-------------|
| `invoice_create` | Create an invoice |
| `customer_create` | Create a customer |
| `payment_record` | Record a payment against an invoice |
| `payment_link_create` | Create a payment link for an invoice |
| `recurring_create` | Create a recurring invoice template |
| `recurring_manual_run` | Generate an invoice from a recurring template |
| `storage_sign_upload_url` | Create a signed upload URL |
| `add_ledger_entry` | Add an income or expense ledger entry |
| `add_income` | Add an income ledger entry |
| `add_expense` | Add an expense ledger entry |
| `expense_budget_upsert` | Create or update an expense budget |

### Update Tools

| Tool | Description |
|------|-------------|
| `invoice_update` | Update an existing invoice |
| `invoice_status_update` | Set an invoice's status to DRAFT, SENT, or OVERDUE |
| `recurring_update` | Update a recurring invoice template |
| `recurring_toggle_active` | Toggle a recurring invoice template active or inactive |
| `invoice_send_email` | Send an invoice by email |
| `invoice_send_whatsapp` | Send an invoice by WhatsApp |
| `cron_process_recurring_invoices` | Process recurring invoice templates that are due for generation |
| `ledger_entry_update` | Update an income or expense ledger entry |

### Delete Tools

| Tool | Description |
|------|-------------|
| `invoice_cancel` | Cancel an invoice with a required remark (kept as CANCELLED, not deleted) |
| `recurring_delete` | Delete a recurring invoice template |
| `ledger_entry_delete` | Delete an income or expense ledger entry |
| `expense_budget_delete` | Delete an expense budget |

Placeholder handlers also exist for future backend routes such as inventory,
activity logs, product creation/update, customer update, payment webhook
processing, and payment gateway configuration. They are not registered by the
current tool group map.

## Project Structure

```text
.
├── .mcp/server.json                 # Official MCP Registry manifest
├── render.yaml                      # Render web service config
├── src/invoicely_mcp/
│   ├── main.py                      # CLI entrypoint
│   ├── server.py                    # MCP server, routes, auth, and tool registration
│   ├── config.py                    # Environment configuration
│   ├── backend_client.py            # Authenticated backend HTTP client
│   ├── oauth_provider.py            # OAuth provider and verification-code flow
│   ├── oauth_store.py               # In-memory/Postgres OAuth state storage
│   ├── public_pages.py              # Public privacy/docs HTML pages
│   └── tools/
│       ├── math_tools.py            # Local math tools
│       ├── invoice_tools.py         # Local invoice total calculator
│       ├── api_tools.py             # Combined backend tool class
│       ├── api_read_tools.py        # Read/list backend tools
│       ├── api_create_tools.py      # Create/action backend tools
│       ├── api_update_tools.py      # Update/action backend tools
│       ├── api_delete_tools.py      # Delete backend tools
│       ├── api_insight_tools.py     # Receivables, statements, sales summary (computed from invoices)
│       └── api_common.py            # Shared backend tool types/helpers
├── CONNECTOR_DOCS.md                # Markdown version of public connector docs
├── PRIVACY.md                       # Markdown privacy policy
└── SUBMISSION.md                    # Claude connector submission notes
```

## Requirements

- Python 3.11+
- Invoicely backend endpoint that verifies one-time MCP connection codes
- Postgres database for production OAuth state
- Render or another public HTTPS host for remote MCP deployment

Python dependencies are declared in `pyproject.toml`:

- `mcp[cli]>=1.27.0,<2.0.0`
- `httpx>=0.28.0`
- `psycopg[binary]>=3.2.0`
- `python-dotenv>=1.0.0`

## Local Setup

```bash
cp .env.example .env
python3.11 -m venv .venv
source .venv/bin/activate
pip install -e .
```

Example local `.env`:

```env
HOST=127.0.0.1
PORT=3000
MCP_TRANSPORT_PATH=/
MCP_RESOURCE_URL=http://localhost:3000
OAUTH_ISSUER_URL=http://localhost:3000
RESOURCE_NAME=Invoicely MCP Server
INVOICE_VERIFY_CODE_URL=http://localhost:3000/api/mcp/verify-code
INVOICE_BACKEND_URL=http://localhost:3000
DATABASE_URL=
OAUTH_DATABASE_URL=
CRON_SECRET=
REQUIRED_SCOPES=mcp:tools
MCP_ENABLED_TOOL_GROUPS=all
```

Start the HTTP MCP server:

```bash
invoicely-mcp
```

The default local HTTP endpoint is:

```text
http://localhost:3000
```

Run as a local stdio server:

```bash
invoicely-mcp --transport stdio
```

You can also select the transport through `MCP_TRANSPORT`:

```bash
MCP_TRANSPORT=stdio invoicely-mcp
```

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `HOST` | `0.0.0.0` | Bind host for HTTP transport |
| `PORT` | `3000` | Bind port for HTTP transport |
| `MCP_TRANSPORT_PATH` | `/` | Streamable HTTP MCP path |
| `MCP_RESOURCE_URL` | `http://localhost:{PORT}` | Public MCP resource URL/origin |
| `OAUTH_ISSUER_URL` | `MCP_RESOURCE_URL` | OAuth issuer URL |
| `RESOURCE_NAME` | `Invoicely MCP Server` | MCP server display name |
| `INVOICE_VERIFY_CODE_URL` | empty | Backend endpoint that validates pasted connection codes |
| `INVOICE_BACKEND_URL` | inferred from `INVOICE_VERIFY_CODE_URL` | Backend origin used by MCP tools |
| `DATABASE_URL` | empty | Postgres database URL for OAuth state |
| `OAUTH_DATABASE_URL` | empty | Optional OAuth store override; takes precedence over `DATABASE_URL` |
| `CRON_SECRET` | empty | Required only for `cron_process_recurring_invoices` |
| `REQUIRED_SCOPES` | `mcp:tools` | Comma-separated OAuth scopes |
| `MCP_ENABLED_TOOL_GROUPS` | `all` | Tool groups to expose: `read`, `create`, `update`, `delete`, or `all` |
| `MCP_TRANSPORT` | `streamable-http` | CLI default transport override |

If `INVOICE_BACKEND_URL` is omitted, the server derives the backend origin from
`INVOICE_VERIFY_CODE_URL`.

## OAuth Flow

Claude does not call the Invoicely application login endpoint directly. The MCP
server acts as the OAuth authorization server for the connector.

1. Claude connects to the MCP server.
2. The server returns `401` with protected-resource metadata.
3. Claude discovers the OAuth authorization server metadata.
4. Claude dynamically registers as an OAuth client.
5. Claude opens the server's `/oauth/login` page.
6. The user pastes an Invoicely verification code into that page.
7. The MCP server posts the code to `INVOICE_VERIFY_CODE_URL`.
8. The backend returns the user identity, organization ID, email, backend access token, and optional token expiry.
9. The MCP server creates an OAuth authorization code and redirects back to Claude.
10. Claude exchanges the code for an MCP access token and refresh token.
11. Tool calls use the MCP bearer token; backend calls use the stored backend access token.

The server also exposes `/introspect` for OAuth token introspection.

## OAuth State Storage

For production and submitted connectors, configure `DATABASE_URL` or
`OAUTH_DATABASE_URL`. The server stores OAuth clients, pending authorization
requests, authorization codes, access tokens, and refresh tokens in a Postgres
table named:

```text
invoicely_mcp_oauth_store
```

The table and expiry index are created automatically. If no database URL is
configured, the server falls back to in-memory storage for local development.
Do not use the in-memory fallback for production because Render restarts will
invalidate client registrations and refresh tokens.

Token lifetimes:

- Pending authorization request: 10 minutes
- OAuth authorization code: 10 minutes
- MCP access token: 1 hour
- Refresh token: 30 days

The Invoicely verification-code lifetime is controlled by the backend service,
not this MCP server.

## Tool Group Controls

Use `MCP_ENABLED_TOOL_GROUPS` to control backend tool exposure:

```env
MCP_ENABLED_TOOL_GROUPS=all
MCP_ENABLED_TOOL_GROUPS=read
MCP_ENABLED_TOOL_GROUPS=read,create
MCP_ENABLED_TOOL_GROUPS=update,delete
```

Group mapping:

- `read`: auth, invoice list/get, customer list, recurring list/get, product list, expense summaries, ledger reads, budgets, GSTR-1, and health
- `create`: invoice/customer/payment creation, payment links, recurring creation/manual run, upload signing, ledger creation, and budget upsert
- `update`: invoice and recurring updates, recurring toggle, invoice email/WhatsApp actions, recurring cron processing, and ledger updates
- `delete`: recurring template, ledger entry, and expense budget deletion

Local utility tools `add`, `multiply`, and `invoice_total` are always
registered.

## Deploy On Render

This repository includes `render.yaml`:

```yaml
services:
  - type: web
    name: invoicely-mcp
    runtime: python
    buildCommand: pip install -e .
    startCommand: python -m invoicely_mcp
```

Deployment steps:

1. Push this repo to GitHub.
2. Create a Render Web Service from the repo.
3. Let Render use `render.yaml`.
4. Configure production environment variables.

Recommended Render values:

| Variable | Value |
|----------|-------|
| `MCP_RESOURCE_URL` | `https://invoicely-mcp-server.onrender.com` |
| `OAUTH_ISSUER_URL` | `https://invoicely-mcp-server.onrender.com` |
| `MCP_TRANSPORT_PATH` | `/` |
| `INVOICE_VERIFY_CODE_URL` | Backend endpoint that validates Invoicely MCP codes |
| `INVOICE_BACKEND_URL` | Invoicely backend origin |
| `DATABASE_URL` or `OAUTH_DATABASE_URL` | Production Postgres URL |
| `CRON_SECRET` | Required only if exposing `cron_process_recurring_invoices` |
| `REQUIRED_SCOPES` | `mcp:tools` |
| `MCP_ENABLED_TOOL_GROUPS` | `all` or a smaller set |

After deployment, the protected MCP endpoint should return `401` without a
bearer token and include OAuth protected-resource metadata in the
`WWW-Authenticate` header.

## Claude Desktop

For local stdio development, add an entry like this to:

```text
~/Library/Application Support/Claude/claude_desktop_config.json
```

```json
{
  "mcpServers": {
    "invoicely": {
      "command": "/absolute/path/to/.venv/bin/invoicely-mcp",
      "args": ["--transport", "stdio"]
    }
  }
}
```

For the deployed HTTP connector, configure Claude or another MCP client with:

```json
{
  "mcpServers": {
    "invoicely": {
      "type": "http",
      "url": "https://invoicely-mcp-server.onrender.com"
    }
  }
}
```

## Official MCP Registry

The registry manifest is in:

```text
.mcp/server.json
```

Current registry identity:

```text
io.github.agility-ai-pvt-ltd/invoicely-mcp-server
```

The manifest publishes this as a remote Streamable HTTP MCP server:

```json
{
  "remotes": [
    {
      "type": "streamable-http",
      "url": "https://invoicely-mcp-server.onrender.com"
    }
  ]
}
```

It also includes `websiteUrl`, `license`, `keywords`, and repository metadata.

Validate the JSON locally:

```bash
python3 -m json.tool .mcp/server.json
```

Publish with the official publisher CLI:

```bash
mcp-publisher login github
mcp-publisher publish .mcp/server.json
```

GitHub-based publishing requires the `name` namespace to match the GitHub user
or organization that owns the repo.

## Claude Connector Submission

Use these public values:

| Field | Value |
|-------|-------|
| Connector URL | `https://invoicely-mcp-server.onrender.com` |
| Privacy policy URL | `https://invoicely-mcp-server.onrender.com/privacy` |
| Documentation URL | `https://invoicely-mcp-server.onrender.com/docs` |
| OAuth callback URL | `https://claude.ai/api/mcp/auth_callback` |
| Auth type | OAuth 2.0 authorization code with dynamic client registration and PKCE |

Before submission:

- Confirm `MCP_RESOURCE_URL` and `OAUTH_ISSUER_URL` use the deployed Render origin.
- Confirm durable Postgres OAuth state is configured.
- Confirm `/privacy` and `/docs` return public HTML pages.
- Confirm the authorization-server metadata advertises PKCE support.
- Confirm Claude's callback URL is accepted.
- Run MCP Inspector against the deployed URL.
- Connect the deployed URL as a Claude custom connector.
- Exercise representative read and mutating tools using test data.
- Add reviewer test account and verification-code generation instructions in `SUBMISSION.md`.

## Development Notes

- `BackendApiClient` attaches the backend bearer token returned by the verification endpoint to every authenticated backend request.
- Backend sessions are checked for MCP access-token expiry and backend access-token expiry before tool calls.
- A backend `401` is surfaced as a reconnect/session-expired message.
- `cron_process_recurring_invoices` requires `CRON_SECRET` and sends it as `x-invoicely-cron-secret`.
- Public page content is served from `src/invoicely_mcp/public_pages.py`; markdown versions live in `PRIVACY.md` and `CONNECTOR_DOCS.md`.

## Troubleshooting

If Claude cannot connect, verify the deployed URL returns protected-resource
metadata when requested without a token.

If the login page says code verification is not configured, set
`INVOICE_VERIFY_CODE_URL`.

If backend tools fail before making requests, set `INVOICE_BACKEND_URL` or make
sure it can be inferred from `INVOICE_VERIFY_CODE_URL`.

If reconnects happen after Render restarts, configure `DATABASE_URL` or
`OAUTH_DATABASE_URL` so OAuth state persists.

If `cron_process_recurring_invoices` fails, set `CRON_SECRET` to match the
backend cron secret.
