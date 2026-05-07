# Invoicely MCP Server

A Python HTTP MCP server protected by OAuth bearer tokens. Built with the official MCP Python SDK, it exposes invoice and math tools and includes the OAuth endpoints Claude custom connectors expect.

## Tools

| Tool | Description |
|------|-------------|
| `add` | Add two numbers |
| `multiply` | Multiply two numbers |
| `invoice_total` | Calculate invoice total from line items, tax rate, and discount |

## Project Structure

```
src/invoicely_mcp/
├── server.py       # MCP setup and tool registration
├── oauth_provider.py # OAuth code-entry flow, client registration, and tokens
├── auth.py         # Legacy bearer token validation via introspection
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
INVOICE_APP_URL=http://localhost:3000
INVOICE_VERIFY_CODE_URL=http://localhost:3000/api/mcp/verify-code
REQUIRED_SCOPES=mcp:tools
```

Start the MCP server:

```bash
invoicely-mcp
```

The server starts at `http://localhost:3000`.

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
| `INVOICE_APP_URL` | Public invoice web app URL for the MCP code-entry page |
| `INVOICE_VERIFY_CODE_URL` | Invoice backend endpoint that accepts a pasted verification code |
| `REQUIRED_SCOPES` | Comma-separated scopes required to connect, usually `mcp:tools` |

When adding this server as a Claude.ai custom connector, use the service origin:

`https://invoicely-mcp-server.onrender.com`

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
9. Server validates the token on every request
