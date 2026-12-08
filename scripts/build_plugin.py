#!/usr/bin/env python3
"""Build the cross-agent plugin: one Smartschool skill plus the MCP server.

Next to the Claude Desktop extension (``build_mcpb.py``) this writes one
plugin folder, zipped, that several agents install:

- ``plugin.json`` + ``mcp.json``: the open Agent Plugins 1.0 format
  (https://agent-plugins.org), read by Codex, Cursor, GitHub Copilot and
  other clients that adopted it.
- ``.claude-plugin/plugin.json``: Claude Code, which asks for the four
  Smartschool settings itself (``userConfig``), like the ``.mcpb`` does.
- ``.codex-plugin/plugin.json``: the Codex overlay (display name, category).
- ``skills/smartschool/``: an Agent Skills (https://agentskills.io) skill
  that says which tool answers which question, with the two Dutch briefings
  from ``smartschool_mcp/prompts.py`` and a tool reference made from
  ``manifest.json``. Both stay single-sourced: nothing is copied by hand.

The server itself is not bundled: every agent starts it with
``uvx --from smartschool-mcp==<version> smartschool-mcp``. Credentials are
never written into the plugin; outside Claude Code the server reads them from
``~/.config/smartschool-mcp/credentials.env``.

Needs only the Python standard library. No Smartschool login is performed.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.build_mcpb import normalize_version, project_version  # noqa: E402
from smartschool_mcp import prompts  # noqa: E402

PLUGIN_NAME = "smartschool"
SKILL_SOURCE = ROOT / "plugin" / "skills" / PLUGIN_NAME
SERVER_NAME = "smartschool"
AGENT_PLUGINS_SCHEMA = "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"
AGENT_PLUGINS_MCP_SCHEMA = "https://agent-plugins.org/schemas/1.0.0/mcp.schema.json"

NETWORK_HOSTS = ("*.smartschool.be", "pypi.org", "files.pythonhosted.org")

# manifest.json user_config key -> environment variable the server reads.
USER_CONFIG_ENV = {
    "school": "SMARTSCHOOL_MAIN_URL",
    "username": "SMARTSCHOOL_USERNAME",
    "password": "SMARTSCHOOL_PASSWORD",
    "mfa": "SMARTSCHOOL_MFA",
}


def _dump(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", "utf-8")


def _manifest() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(
        (ROOT / "manifest.json").read_text(encoding="utf-8")
    )
    return data


LOCAL_PREFIX = "local:"
# The server's own source travels inside the plugin, in ``server/``: no PyPI,
# git remote or checkout needed on the machine that installs it.
BUNDLED = "bundled"
BUNDLED_DIR = "server"
BUNDLED_FILES = ("pyproject.toml", "uv.lock", "README.md", "LICENSE")
MARKETPLACE_NAME = "smartschool-local"


def local_package(checkout: Path) -> str:
    """The *package* value that runs the server from a source checkout."""
    return f"{LOCAL_PREFIX}{checkout.expanduser().resolve()}"


def server_command(package: str, root: str = ".") -> tuple[str, list[str]]:
    """The command that starts the server.

    *package* is a uv requirement or git URL for ``uvx``, or ``local:<path>``
    for a source checkout: ``uv run --directory <path>`` then starts the code
    as it is on disk, so a change shows after a restart without a rebuild.
    """
    if package == BUNDLED:
        # *root* is the plugin folder: Codex starts the server there, Claude
        # Code passes ${CLAUDE_PLUGIN_ROOT}.
        directory = f"{root}/{BUNDLED_DIR}"
        return "uv", [
            "run",
            "--quiet",
            "--frozen",
            "--directory",
            directory,
            "smartschool-mcp",
        ]
    if package.startswith(LOCAL_PREFIX):
        checkout = package.removeprefix(LOCAL_PREFIX)
        return "uv", ["run", "--quiet", "--directory", checkout, "smartschool-mcp"]
    return "uvx", ["--from", package, "smartschool-mcp"]


def _author(manifest: dict[str, Any]) -> dict[str, str]:
    return {key: manifest["author"][key] for key in ("name", "url")}


def portable_manifest(manifest: dict[str, Any], version: str) -> dict[str, Any]:
    return {
        "$schema": AGENT_PLUGINS_SCHEMA,
        "name": PLUGIN_NAME,
        "version": version,
        "description": manifest["description"],
        "author": _author(manifest),
        "homepage": manifest["homepage"],
        "repository": manifest["repository"]["url"],
        "license": manifest["license"],
        "keywords": manifest["keywords"],
    }


def portable_mcp(package: str) -> dict[str, Any]:
    command, args = server_command(package)
    return {
        "$schema": AGENT_PLUGINS_MCP_SCHEMA,
        "mcpServers": {
            SERVER_NAME: {
                "type": "stdio",
                "command": command,
                "args": args,
                # No credentials here: the spec forbids secrets in env, so the
                # server reads ~/.config/smartschool-mcp/credentials.env.
                "env": {"MCP_TRANSPORT": "stdio"},
            }
        },
    }


def claude_manifest(
    manifest: dict[str, Any], version: str, package: str
) -> dict[str, Any]:
    """Claude Code asks for the settings, as Claude Desktop does for the .mcpb.

    Every option may stay empty: the server then falls back to the
    credentials file, so one file can serve Claude Code and the other agents.
    """
    user_config = {}
    for key in USER_CONFIG_ENV:
        option = manifest["user_config"][key]
        user_config[key] = {
            field: option[field]
            for field in ("type", "title", "description", "sensitive")
            if field in option
        }
    command, args = server_command(package, "${CLAUDE_PLUGIN_ROOT}")
    env = {"MCP_TRANSPORT": "stdio"}
    env.update(
        {name: f"${{user_config.{key}}}" for key, name in USER_CONFIG_ENV.items()}
    )
    return {
        "name": PLUGIN_NAME,
        "displayName": manifest["display_name"],
        "version": version,
        "description": manifest["description"],
        "author": _author(manifest),
        "homepage": manifest["homepage"],
        "repository": manifest["repository"]["url"],
        "license": manifest["license"],
        "keywords": manifest["keywords"],
        "mcpServers": {SERVER_NAME: {"command": command, "args": args, "env": env}},
        "userConfig": user_config,
        # What the server reaches: the school's site, and PyPI for uvx.
        "network": {"hosts": list(NETWORK_HOSTS)},
    }


def codex_manifest(manifest: dict[str, Any], version: str) -> dict[str, Any]:
    return {
        "name": PLUGIN_NAME,
        "version": version,
        "description": manifest["description"],
        "author": _author(manifest),
        "homepage": manifest["homepage"],
        "repository": manifest["repository"]["url"],
        "license": manifest["license"],
        "keywords": manifest["keywords"],
        "skills": "./skills/",
        "mcpServers": "./mcp.json",
        "interface": {
            "displayName": manifest["display_name"],
            "shortDescription": manifest["description"],
            "longDescription": manifest["long_description"],
            "developerName": manifest["author"]["name"],
            "category": "Productivity",
            "websiteURL": manifest["homepage"],
            "defaultPrompt": "Maak de ochtendbriefing voor vandaag.",
        },
    }


def tools_reference(manifest: dict[str, Any]) -> str:
    """``references/tools.md``: every tool with its parameters and summary."""
    import asyncio

    from smartschool_mcp.server import mcp

    listed = {tool.name: tool for tool in asyncio.run(mcp.list_tools())}
    lines = [
        "# Smartschool tools",
        "",
        "All tools only read. Optional parameters show their default.",
        "",
    ]
    for entry in manifest["tools"]:
        name = entry["name"]
        schema = listed[name].input_schema if name in listed else {}
        props: dict[str, Any] = schema.get("properties", {})
        required = set(schema.get("required", []))
        params = []
        for pname, prop in props.items():
            if pname in required:
                params.append(pname)
            else:
                params.append(f"{pname}={json.dumps(prop.get('default'))}")
        lines.append(f"## `{name}({', '.join(params)})`")
        lines.append("")
        lines.append(entry["description"])
        lines.append("")
    return "\n".join(lines)


def briefing_reference(name: str) -> str:
    return f"# {prompts.DESCRIPTIONS[name]}\n\n{prompts.BRIEFINGS[name]}\n"


def _readme(version: str, package: str) -> str:
    command, args = server_command(package)
    run = " ".join([command, *args])
    return f"""# Smartschool plugin {version}

One skill (`skills/smartschool`) and the Smartschool MCP server, for Claude Code,
Codex, Cursor and other agents that read Agent Plugins or Agent Skills.
Claude only reads Smartschool: nothing is sent, answered or changed.

The server starts with `{run}`, so [uv](https://docs.astral.sh/uv/) must be
installed.

## Credentials

Put the four settings in `~/.config/smartschool-mcp/credentials.env` and make
the file private (`chmod 600`):

```
SMARTSCHOOL_MAIN_URL=myschool.smartschool.be
SMARTSCHOOL_USERNAME=your.username
SMARTSCHOOL_PASSWORD=your-password
SMARTSCHOOL_MFA=12-11-2014
```

`SMARTSCHOOL_MFA` is the birth date Smartschool asks for (on a parent account,
your child's), or a 2FA (TOTP) secret. Settings in the environment win over the
file; `SMARTSCHOOL_CREDENTIALS_FILE` points the server at another file.

## Install

- **Claude Code:** `claude --plugin-dir ./smartschool`. Claude Code asks for
  the four settings; leave them empty to use the credentials file.
- **Codex:** build a local marketplace from a checkout
  (`uv run python scripts/build_plugin.py --marketplace <dir>`), then
  `codex plugin marketplace add <dir>` and
  `codex plugin add smartschool@smartschool-local`. See
  `docs/plugin-local-testing.md` in the repository.
- **Cursor, GitHub Copilot and other Agent Plugins clients:** install this
  folder as a local plugin; they read `plugin.json` and `mcp.json`.
- **Only the skill:** copy `skills/smartschool` to the agent's skills folder
  and add the MCP server from `mcp.json` by hand.
"""


def stage_plugin(
    dest: Path, *, version: str | None = None, package: str | None = None
) -> str:
    """Fill *dest* with the plugin tree; return its version."""
    manifest = _manifest()
    version = normalize_version(version) if version else project_version()
    package = package or f"smartschool-mcp=={version}"
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)

    _dump(dest / "plugin.json", portable_manifest(manifest, version))
    _dump(dest / "mcp.json", portable_mcp(package))
    _dump(
        dest / ".claude-plugin" / "plugin.json",
        claude_manifest(manifest, version, package),
    )
    _dump(dest / ".codex-plugin" / "plugin.json", codex_manifest(manifest, version))

    skill = dest / "skills" / PLUGIN_NAME
    skill.mkdir(parents=True)
    skill_md = (SKILL_SOURCE / "SKILL.md").read_text(encoding="utf-8")
    (skill / "SKILL.md").write_text(
        skill_md.replace("{{VERSION}}", version), encoding="utf-8"
    )
    references = skill / "references"
    references.mkdir()
    (references / "tools.md").write_text(tools_reference(manifest), encoding="utf-8")
    for name in prompts.BRIEFINGS:
        (references / f"{name}.md").write_text(
            briefing_reference(name), encoding="utf-8"
        )

    if package == BUNDLED:
        server = dest / BUNDLED_DIR
        server.mkdir()
        for name in BUNDLED_FILES:
            shutil.copy2(ROOT / name, server / name)
        shutil.copytree(
            ROOT / "smartschool_mcp",
            server / "smartschool_mcp",
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )

    (dest / "assets").mkdir()
    shutil.copy2(ROOT / "icon.png", dest / "assets" / "icon.png")
    shutil.copy2(ROOT / "LICENSE", dest / "LICENSE")
    (dest / "README.md").write_text(_readme(version, package), encoding="utf-8")
    return version


def build(
    output: Path, *, version: str | None = None, package: str | None = None
) -> Path:
    """Zip the plugin; the archive holds one ``smartschool/`` folder."""
    with tempfile.TemporaryDirectory(prefix="smartschool-plugin-") as tmp:
        staging = Path(tmp) / PLUGIN_NAME
        stage_plugin(staging, version=version, package=package)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.unlink(missing_ok=True)
        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(staging.rglob("*")):
                if path.is_file():
                    archive.write(path, path.relative_to(staging.parent))
    return output


def marketplace_entries(version: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """Codex and Claude Code marketplace files for one local plugin folder."""
    manifest = _manifest()
    codex = {
        "name": MARKETPLACE_NAME,
        "interface": {"displayName": "Smartschool (local)"},
        "plugins": [
            {
                "name": PLUGIN_NAME,
                "source": {"source": "local", "path": f"./plugins/{PLUGIN_NAME}"},
                "policy": {
                    "installation": "AVAILABLE",
                    "authentication": "ON_INSTALL",
                },
                "category": "Productivity",
            }
        ],
    }
    claude = {
        "name": MARKETPLACE_NAME,
        "owner": {"name": manifest["author"]["name"]},
        "plugins": [
            {
                "name": PLUGIN_NAME,
                "source": f"./plugins/{PLUGIN_NAME}",
                "description": manifest["description"],
                "version": version,
            }
        ],
    }
    return codex, claude


def stage_marketplace(
    dest: Path, *, version: str | None = None, package: str | None = None
) -> str:
    """A local marketplace in *dest* holding the plugin, for Codex and Claude Code.

    ``codex plugin marketplace add <dest>`` reads
    ``.agents/plugins/marketplace.json``; ``/plugin marketplace add <dest>``
    in Claude Code reads ``.claude-plugin/marketplace.json``.
    """
    version = stage_plugin(
        dest / "plugins" / PLUGIN_NAME, version=version, package=package
    )
    codex, claude = marketplace_entries(version)
    _dump(dest / ".agents" / "plugins" / "marketplace.json", codex)
    _dump(dest / ".claude-plugin" / "marketplace.json", claude)
    return version


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--version",
        help="Version or git tag to stamp into the plugin (default: pyproject)",
    )
    parser.add_argument(
        "--package",
        help=(
            "What uvx installs (default: smartschool-mcp==<version> from PyPI), "
            "e.g. git+https://github.com/owner/Smartschool-MCP@v1.2.0"
        ),
    )
    parser.add_argument(
        "--local",
        nargs="?",
        const=ROOT,
        type=Path,
        metavar="CHECKOUT",
        help=(
            "Start the server from a source checkout (default: this one) with "
            "`uv run`, instead of installing it with uvx; for local testing"
        ),
    )
    parser.add_argument(
        "--bundle-server",
        action="store_true",
        help=(
            "Put the server's source in the plugin and start it with `uv run` "
            "from there: a self-contained export, nothing published"
        ),
    )
    parser.add_argument(
        "--marketplace",
        type=Path,
        metavar="DIR",
        help=(
            "Also write a local marketplace (Codex and Claude Code) holding the "
            "plugin to DIR, to install it from there"
        ),
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Where to write the zip (default: dist/smartschool-plugin-<version>.zip)",
    )
    parser.add_argument(
        "--dir",
        type=Path,
        help="Also leave the unzipped plugin folder here (to try it out)",
    )
    args = parser.parse_args()
    if sum(bool(x) for x in (args.local, args.package, args.bundle_server)) > 1:
        parser.error("use only one of --local, --package and --bundle-server")
    if args.local is not None:
        args.package = local_package(args.local)
    if args.bundle_server:
        args.package = BUNDLED
    version = normalize_version(args.version) if args.version else project_version()
    if args.output is None:
        args.output = ROOT / "dist" / f"smartschool-plugin-{version}.zip"
    print(
        f"Wrote {build(args.output.resolve(), version=version, package=args.package)}"
    )
    if args.dir is not None:
        stage_plugin(args.dir.resolve(), version=version, package=args.package)
        print(f"Wrote {args.dir.resolve()}")
    if args.marketplace is not None:
        stage_marketplace(
            args.marketplace.resolve(), version=version, package=args.package
        )
        print(f"Wrote {args.marketplace.resolve()}")


if __name__ == "__main__":
    main()
