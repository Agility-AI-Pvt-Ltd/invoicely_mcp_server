"""Executable entrypoint for the Invoicely MCP server."""

from invoicely_mcp.server import InvoicelyMcpServer


def main() -> None:
    InvoicelyMcpServer().run()


if __name__ == "__main__":
    main()
