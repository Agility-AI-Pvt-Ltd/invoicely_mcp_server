# Invoicely MCP Server

A Python HTTP MCP server protected by OAuth bearer tokens. Built with the official MCP Python SDK, it validates tokens through an auth backend's `/introspect` endpoint and exposes invoice and math tools.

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
├── auth.py         # Bearer token validation via introspection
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
AUTH_SERVER_URL=http://localhost:8080
MCP_RESOURCE_URL=http://localhost:3000
```

Start the auth backend first, then run the MCP server:

```bash
invoicely-mcp
```

The server starts at `http://localhost:3000/mcp`.

## Deploy on Render

1. Push this repo to GitHub
2. Create a new **Web Service** on [Render](https://render.com), connect the repo
3. Render auto-detects `render.yaml` and configures the service
4. Set these environment variables in the Render dashboard:

| Variable | Value |
|----------|-------|
| `AUTH_SERVER_URL` | URL of your deployed auth backend |
| `MCP_RESOURCE_URL` | Your Render service URL (e.g. `https://invoicely-mcp.onrender.com`) |

## Connecting to Claude Desktop

Add to `~/Library/Application Support/Claude/claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "invoicely": {
      "type": "http",
      "url": "https://invoicely-mcp.onrender.com/mcp"
    }
  }
}
```

## Auth Flow

1. Claude Desktop connects to the MCP server
2. Server returns `401` — client must obtain a token from the auth backend
3. Client completes Google OAuth via the auth backend
4. Client sends requests with a `Bearer` token
5. Server validates the token via `/introspect` on every request
