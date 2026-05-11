"""Executable entrypoint for the Invoicely MCP server."""

from __future__ import annotations

import argparse
import os

from invoicely_mcp.server import InvoicelyMcpServer


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the Invoicely MCP server.")
    parser.add_argument(
        "--transport",
        choices=("stdio", "streamable-http"),
        default=os.getenv("MCP_TRANSPORT", "streamable-http"),
        help="MCP transport to run. Defaults to MCP_TRANSPORT or streamable-http.",
    )
    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    InvoicelyMcpServer().run(transport=args.transport)


if __name__ == "__main__":
    main()
