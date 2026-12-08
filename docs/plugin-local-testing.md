# Test the agent plugin locally (Codex, Claude Code)

`scripts/build_plugin.py` can write a **local marketplace** that holds the
`smartschool` plugin, and point the plugin's MCP server at **your checkout**
instead of a PyPI release. Python changes then show after restarting the
agent, without rebuilding.

Needs [uv](https://docs.astral.sh/uv/) and a checkout of this repository.

## 1. Credentials

The plugin never holds credentials. The server reads them from
`~/.config/smartschool-mcp/credentials.env`:

```bash
mkdir -p ~/.config/smartschool-mcp
cat > ~/.config/smartschool-mcp/credentials.env <<'EOF'
SMARTSCHOOL_MAIN_URL=myschool.smartschool.be
SMARTSCHOOL_USERNAME=your.username
SMARTSCHOOL_PASSWORD=your-password
SMARTSCHOOL_MFA=12-11-2014
EOF
chmod 600 ~/.config/smartschool-mcp/credentials.env
```

`SMARTSCHOOL_MFA` is the birth date Smartschool asks for after the password
(on a parent account, the child's), or a 2FA (TOTP) secret.

## 2. Build the local marketplace

From the root of the checkout:

```bash
uv sync
uv run python scripts/build_plugin.py --local --marketplace ~/smartschool-marketplace
```

- `--local` starts the server with `uv run --directory <checkout> smartschool-mcp`.
  Give a path (`--local ~/git/Smartschool-MCP`) to use another checkout.
  Without `--local` the plugin installs the PyPI release with `uvx`.
- `--marketplace DIR` writes `DIR/plugins/smartschool/` plus
  `DIR/.agents/plugins/marketplace.json` (Codex) and
  `DIR/.claude-plugin/marketplace.json` (Claude Code). The marketplace is
  called `smartschool-local`.

### Self-contained export

`--bundle-server` puts the server's source (`smartschool_mcp/`, `pyproject.toml`,
`uv.lock`) inside the plugin, in `server/`, and starts it with
`uv run --frozen --directory ./server`. The marketplace folder then needs
nothing else: zip it, copy it to another Mac, unzip and install.

```bash
uv run python scripts/build_plugin.py --bundle-server --marketplace ~/smartschool-marketplace
```

The first start installs the dependencies into `server/.venv`, which can
take longer than Codex waits for an MCP server. Warm it up once after
installing:

```bash
uv sync --frozen --directory ~/.codex/plugins/cache/smartschool-local/smartschool/<version>/server
```

## 3a. Codex

```bash
codex plugin marketplace add ~/smartschool-marketplace
codex plugin add smartschool@smartschool-local
codex plugin list      # smartschool@smartschool-local  installed, enabled
codex mcp list         # smartschool  uv  run --quiet --directory ...
```

Start `codex` and ask, for example, *Maak de ochtendbriefing voor vandaag.*
Codex asks to approve the Smartschool tool calls.

Codex installs a copy of the plugin in
`~/.codex/plugins/cache/smartschool-local/smartschool/<version>/`:

- **Changed Python code** (`smartschool_mcp/`): restart `codex`. The server
  runs from the checkout.
- **Changed skill, prompts or manifests**: build again (step 2), then
  `codex plugin remove smartschool@smartschool-local` and
  `codex plugin add smartschool@smartschool-local`.

Remove it with `codex plugin remove smartschool@smartschool-local` and
`codex plugin marketplace remove smartschool-local`.

## 3b. Claude Code

Either load the folder for one session:

```bash
claude --plugin-dir ~/smartschool-marketplace/plugins/smartschool
```

or install it from the marketplace: `/plugin marketplace add ~/smartschool-marketplace`,
then `/plugin install smartschool@smartschool-local`. Claude Code asks for the
four settings; leave them empty to use the credentials file.

## Troubleshooting

- *Missing Smartschool settings*: the credentials file is missing or
  incomplete; the error names the file the server looked at.
- A login error: fix the credentials before trying again. Smartschool locks
  an account after a few failed logins.
- `uv: command not found` when the agent starts the server: start the agent
  from a terminal where `uv --version` works, so it inherits that `PATH`.
