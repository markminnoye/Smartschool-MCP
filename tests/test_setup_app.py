"""The ChatGPT setup form is actually served.

MCPServer copies an extension's tools and resources when it is built, so a
form registered on `apps` after `mcp` exists would silently disappear.
"""

from __future__ import annotations

import asyncio

from smartschool_mcp.server import mcp
from smartschool_mcp.setup_app import SETUP_APP_URI


def test_setup_tools_are_listed() -> None:
    names = {tool.name for tool in asyncio.run(mcp.list_tools())}

    assert {"setup_smartschool", "save_smartschool_credentials"} <= names


def test_setup_form_is_served_as_an_mcp_app() -> None:
    resources = asyncio.run(mcp.list_resources())

    form = [r for r in resources if str(r.uri) == SETUP_APP_URI]
    assert form
    assert form[0].mime_type == "text/html;profile=mcp-app"
