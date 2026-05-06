# MCP Server

Python HTTP MCP server protected by OAuth bearer tokens. It uses the official
MCP Python SDK as a resource server, validates tokens through the auth backend
`/introspect` endpoint, and registers tools through a class-based server.

## Layout

- `src/invoicely_mcp/server.py` owns MCP setup and tool registration.
- `src/invoicely_mcp/auth.py` validates bearer tokens through introspection.
- `src/invoicely_mcp/config.py` loads environment configuration.
- `src/invoicely_mcp/tools/` contains reusable helper classes for tool logic.

## Setup

Use Python 3.11-3.13. The current published MCP package does not install on
Python 3.14 yet.

```sh
cp .env.example .env
python3.11 -m venv .venv
. .venv/bin/activate
pip install .
python -m invoicely_mcp
```

Then add `http://localhost:3000/mcp` as an HTTP MCP server in a client that supports
MCP authorization.

Start the auth backend first.
