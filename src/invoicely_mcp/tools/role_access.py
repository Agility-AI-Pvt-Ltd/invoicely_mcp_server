"""Role-aware MCP tool visibility."""

from __future__ import annotations

from mcp.server.auth.middleware.auth_context import get_access_token

from invoicely_mcp.oauth_provider import InvoicelyAccessToken
from invoicely_mcp.tools.factory import TOOL_NAMES as FACTORY_TOOL_NAMES
from invoicely_mcp.tools.retailer import TOOL_NAMES as RETAILER_TOOL_NAMES
from invoicely_mcp.tools.warehouse import TOOL_NAMES as WAREHOUSE_TOOL_NAMES

ADMIN_USER_TYPE = "ADMIN"
ROLE_TOOL_NAMES = {
    "RETAILER": RETAILER_TOOL_NAMES,
    "WAREHOUSE": WAREHOUSE_TOOL_NAMES,
    "FACTORY": FACTORY_TOOL_NAMES,
}


def get_current_user_type() -> str:
    """Return the authenticated Invoicely user type for the current MCP request."""

    access_token = get_access_token()
    if not isinstance(access_token, InvoicelyAccessToken):
        return ADMIN_USER_TYPE
    return (access_token.user_type or ADMIN_USER_TYPE).upper()


def is_tool_allowed_for_user_type(tool_name: str, user_type: str) -> bool:
    """Return whether a tool is visible/callable for the given user type."""

    role_tools = ROLE_TOOL_NAMES.get(user_type.upper())
    if role_tools is None:
        return True
    return tool_name in role_tools
