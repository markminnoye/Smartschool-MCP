# Smartschool MCP plugin

The Smartschool MCP server runs on the user's computer and connects to Smartschool directly. No Smartschool server is hosted by this project. The plugin package and one-click marketplace installation described below are for ChatGPT Desktop; the same MCP server can also be configured in other MCP clients, including Cursor.

## Install

1. Install [uv](https://docs.astral.sh/uv/) on the computer running ChatGPT Desktop.
2. Add `MauroDruwel/Smartschool-MCP` as a GitHub marketplace in ChatGPT Desktop, then install **Smartschool** from the **Smartschool** marketplace.
3. Open the Smartschool setup form from the plugin and enter your school address, username, password and the verification value Smartschool requests (typically your birth date, or your configured TOTP secret).
4. Save the settings and start a local chat with the plugin.

The form sends values directly to the local MCP process. The server stores them in the operating system credential store (macOS Keychain, Windows Credential Manager or a supported Linux Secret Service backend). The password and verification value are not returned in tool results or written to the chat. If the OS credential store is unavailable, the form reports that it could not save; the plugin does not fall back to a plain-text file.

## Requirements and availability

- ChatGPT Desktop with local plugin execution enabled
- `uv` available on `PATH`
- Network access from the user's computer to fetch the MCP server from GitHub and to reach the school's Smartschool portal

This local MCP plugin is not available in ChatGPT Web or mobile. Public directory submission for local MCP plugins requires OpenAI partner approval.

## Cursor and other MCP clients

Cursor uses its own MCP configuration rather than installing this ChatGPT plugin package. Add the following to the project's `.cursor/mcp.json` (or your user-level Cursor MCP configuration):

```json
{
  "mcpServers": {
    "smartschool": {
      "command": "uvx",
      "args": [
        "--from",
        "git+https://github.com/MauroDruwel/Smartschool-MCP.git",
        "smartschool-mcp"
      ]
    }
  }
}
```

After Cursor starts the server, use its `setup_smartschool` tool to open the local credential form. Cursor supports MCP Apps, which lets compatible clients display that form. The MCP server and setup form use the standard MCP interface; other clients can use the tools through stdio even if they do not display MCP Apps. For those clients, configure the existing `SMARTSCHOOL_*` environment variables as described in the [main README](../../README.md#environment-variables).
