# Smartschool MCP plugin

The Smartschool MCP server runs on the user's computer and connects to Smartschool directly. No Smartschool server is hosted by this project. The plugin package and one-click marketplace installation described below are for ChatGPT Desktop; the same MCP server can also be configured in other MCP clients, including Cursor.

## Install

1. Install [uv](https://docs.astral.sh/uv/) on the computer running ChatGPT Desktop.
2. Download `smartschool-chatgpt-<version>.zip` from the GitHub release. In ChatGPT Desktop, open **Plugins**, choose **Add** > **Upload plugin archive** and select the ZIP. To update, upload the newer ZIP the same way.
3. In a chat with `@Smartschool`, ask: *Set up Smartschool*. The plugin opens a private form for your school address, username, password and the verification value Smartschool requests (your birth date, or your TOTP secret).
4. If no form appears (for example in the Codex view of ChatGPT Desktop), run this in Terminal instead. It asks for the same details, without showing the password, and stores them in the keychain:

   ```bash
   uvx --from git+https://github.com/markminnoye/Smartschool-MCP.git@chatgpt-plugin smartschool-mcp setup
   ```

5. Start a new chat with `@Smartschool`.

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
        "git+https://github.com/markminnoye/Smartschool-MCP.git",
        "smartschool-mcp"
      ]
    }
  }
}
```

After Cursor starts the server, use its `setup_smartschool` tool to open the local credential form. Cursor supports MCP Apps, which lets compatible clients display that form. The MCP server and setup form use the standard MCP interface; other clients can use the tools through stdio even if they do not display MCP Apps. For those clients, configure the existing `SMARTSCHOOL_*` environment variables as described in the [main README](../../README.md#environment-variables).
