# Invoicely MCP Server

A Python HTTP MCP server with a simple OAuth code-entry flow. Built with the official MCP Python SDK, it exposes invoice and math tools and includes the OAuth endpoints Claude custom connectors expect.

## Tools

| Tool | Description |
|------|-------------|
| `add` | Add two numbers |
| `multiply` | Multiply two numbers |
| `invoice_total` | Calculate invoice total from line items, tax rate, and discount |
| `invoice_*`, `customer_*`, `payment_*`, `recurring_*`, `report_*`, `storage_*`, `system_*` | Proxy authenticated Invoicely backend API operations |

## Project Structure

```
src/invoicely_mcp/
├── server.py       # MCP setup and tool registration
├── oauth_provider.py # OAuth code-entry flow, client registration, and tokens
├── config.py       # Environment configuration
└── tools/
    ├── math_tools.py     # Math tool logic
    └── invoice_tools.py  # Invoice calculation logic
```

## Local Setup

Requires Python 3.11+.

```bash
cp .env.example .env
python3.11 -m venv .venv
source .venv/bin/activate
pip install -e .
```

Configure `.env`:

```env
MCP_RESOURCE_URL=http://localhost:3000
OAUTH_ISSUER_URL=http://localhost:3000
MCP_TRANSPORT_PATH=/
INVOICE_VERIFY_CODE_URL=http://localhost:3000/api/mcp/verify-code
INVOICE_BACKEND_URL=http://localhost:3000
DATABASE_URL=postgresql://...
REQUIRED_SCOPES=mcp:tools
MCP_ENABLED_TOOL_GROUPS=all
```

Start the MCP server:

```bash
invoicely-mcp
```

The server starts at `http://localhost:3000`.

To run it as a local stdio server for Claude Desktop auto-launch:

```bash
invoicely-mcp --transport stdio
```

## Deploy on Render

1. Push this repo to GitHub
2. Create a new **Web Service** on [Render](https://render.com), connect the repo
3. Render auto-detects `render.yaml` and configures the service
4. Set these environment variables in the Render dashboard:

| Variable | Value |
|----------|-------|
| `MCP_RESOURCE_URL` | Your MCP service origin/resource identifier, e.g. `https://invoicely-mcp-server.onrender.com` |
| `OAUTH_ISSUER_URL` | OAuth issuer URL, usually the same value as `MCP_RESOURCE_URL` |
| `MCP_TRANSPORT_PATH` | MCP transport path. Use `/` for Claude.ai custom connectors configured with the service origin |
| `INVOICE_VERIFY_CODE_URL` | Invoice backend endpoint that accepts a pasted verification code |
| `INVOICE_BACKEND_URL` | Invoice backend origin used by backend API tools, e.g. `https://your-invoice-app.com` |
| `DATABASE_URL` | Postgres URL used to persist OAuth clients, authorization codes, access tokens, and refresh tokens |
| `OAUTH_DATABASE_URL` | Optional override if OAuth state should use a different Postgres database than `DATABASE_URL` |
| `CRON_SECRET` | Optional secret for `cron_process_recurring_invoices` |
| `REQUIRED_SCOPES` | Comma-separated scopes required to connect, usually `mcp:tools` |
| `MCP_ENABLED_TOOL_GROUPS` | Comma-separated tool groups to expose: `read`, `create`, `update`, `delete`, or `all` |

When adding this server as a Claude.ai custom connector, use the service origin:

`https://invoicely-mcp-server.onrender.com`

Public submission URLs on the same service origin:

- Privacy policy: `https://invoicely-mcp-server.onrender.com/privacy`
- Connector documentation: `https://invoicely-mcp-server.onrender.com/docs`

## Claude OAuth Flow

Claude does not call your product `POST /login` endpoint directly. On Connect,
Claude reads this MCP server's protected-resource metadata, registers itself as
an OAuth client, then opens this server's `/oauth/login` page.

That page asks for a verification code. The MCP server posts the code to
`INVOICE_VERIFY_CODE_URL`. If the invoice backend accepts the code, the MCP
server creates an authorization code and redirects back to Claude.

## Connecting to Claude Desktop

Add to `~/Library/Application Support/Claude/claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "invoicely": {
      "command": "/Users/krishnakumar/Desktop/AGILITY/invoicely/mcp_server/.venv/bin/invoicely-mcp",
      "args": ["--transport", "stdio"]
    }
  }
}
```

With this local `command`-based config, Claude Desktop starts the MCP server automatically. If you prefer the deployed HTTP connector instead, use:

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

## Auth Flow

1. Claude connects to the MCP server
2. Server returns `401` with protected-resource metadata
3. Claude discovers `/.well-known/oauth-authorization-server`
4. Claude registers through `/register` and opens `/authorize`
5. The user pastes a verification code into `/oauth/login`
6. The MCP server verifies the code through the invoice backend
7. The server redirects back to Claude with an authorization code
8. Client sends requests with a `Bearer` token
9. Server validates the issued token on every request

## OAuth State Storage

For deployed HTTP connectors, set `DATABASE_URL` or `OAUTH_DATABASE_URL` to a
Postgres database. The server stores OAuth clients, pending authorization
requests, authorization codes, access tokens, and refresh tokens in the
`invoicely_mcp_oauth_store` table. The table and expiry index are created
automatically on first use.

If neither variable is set, the server falls back to in-memory OAuth storage for
local development. Do not use the in-memory fallback for a submitted or
production Claude connector because Render restarts would invalidate existing
Claude client registrations and refresh tokens.

## Claude Connector Submission Checklist

Before submitting to the Claude connector directory:

- Set `MCP_RESOURCE_URL` and `OAUTH_ISSUER_URL` to the deployed Render origin.
- Set `DATABASE_URL` or `OAUTH_DATABASE_URL` so OAuth state persists across
  Render restarts.
- Confirm `/.well-known/oauth-authorization-server` advertises PKCE support.
- Confirm Claude's callback URL is accepted:
  `https://claude.ai/api/mcp/auth_callback`.
- Confirm `/privacy` and `/docs` are publicly reachable.
- Run MCP Inspector against the deployed URL.
- Connect the deployed URL as a Claude custom connector.
- Exercise every exposed tool with valid parameters.
- Record reviewer instructions, including auth type, test account steps,
  privacy URL, docs URL, and any required verification-code workflow.

## Backend API Tools

Backend API tools call the invoice app with the `backendAccessToken` returned by
`INVOICE_VERIFY_CODE_URL`. Before every backend request, the MCP server checks
that both the MCP access token and backend access token are still unexpired. If
the session expired, the tool asks the user to reconnect and generate a new code.

Implemented backend-backed tools:

- Auth: `auth_whoami`
- Invoice: `invoice_create`, `invoice_get`, `invoice_update`, `invoice_delete`, `invoice_change_status`
- Customers: `customer_create`
- Payments: `payment_record`, `payment_link_create`
- Recurring invoices: `recurring_list`, `recurring_create`, `recurring_get`, `recurring_update`, `recurring_toggle_active`, `recurring_manual_run`, `recurring_delete`
- Expenses: `expense_overview`, `get_expense_summary`, `list_ledger_entries`, `add_ledger_entry`, `add_income`, `add_expense`, `get_income_by_category`, `get_expenses_by_category`, `ledger_entry_update`, `ledger_entry_delete`, `expense_budget_list`, `expense_budget_upsert`, `expense_budget_delete`
- Reports and system: `report_gstr1_generate`, `storage_sign_upload_url`, `system_health_check`, `cron_process_recurring_invoices`
- Communications: `invoice_send_email`, `invoice_send_whatsapp`

Documented tools whose backend routes are not present yet return a clear
`Backend endpoint is not implemented yet` response from the MCP layer.

## Tool Group Controls

You can control which backend MCP tools are exposed by setting
`MCP_ENABLED_TOOL_GROUPS` in `.env`.

Examples:

```env
MCP_ENABLED_TOOL_GROUPS=all
MCP_ENABLED_TOOL_GROUPS=read,create
MCP_ENABLED_TOOL_GROUPS=read
MCP_ENABLED_TOOL_GROUPS=update,delete
```

Group mapping:

- `read`: list/get/report/health tools such as `invoice_list`, `invoice_get`, `product_list`, `expense_overview`, `list_ledger_entries`, `expense_budget_list`, `report_gstr1_generate`
- `create`: create/action-starting tools such as `invoice_create`, `customer_create`, `payment_record`, `add_income`, `add_expense`, `expense_budget_upsert`, `storage_sign_upload_url`
- `update`: mutating tools such as `invoice_update`, `recurring_update`, `ledger_entry_update`, `invoice_send_email`, `invoice_send_whatsapp`
- `delete`: destructive tools such as `recurring_delete`, `ledger_entry_delete`, `expense_budget_delete`

After changing `.env`, restart the MCP server so the new tool availability takes effect.

## Auth Token Lifetimes

- Claude connect request (`request_id`) expires in `600` seconds (`10` minutes)
- OAuth authorization code expires in `600` seconds (`10` minutes)
- MCP access token expires in `3600` seconds (`1` hour)
- Refresh token expires in `30` days

Note: the pasted verification code is validated by your backend at
`INVOICE_VERIFY_CODE_URL`. Its lifetime is controlled by the backend, not by
this MCP server.
