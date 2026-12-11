#!/usr/bin/env python3
"""Package the local Smartschool ChatGPT plugin as a clean ZIP.

The ZIP is the Agent Plugins layout that ChatGPT Desktop accepts under
Plugins > Add > Upload plugin archive: ``plugin.json``, ``mcp.json``,
``skills/`` and ``assets/`` at the archive root. ChatGPT rejects a manifest
that does not match the Agent Plugins 1.0.0 schema with only a generic
"Couldn't add plugin" message, so the schema rules that matter are checked
here before anything is written.
"""

from __future__ import annotations

import argparse
import json
import zipfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins" / "smartschool"

PLUGIN_SCHEMA = "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"
MCP_SCHEMA = "https://agent-plugins.org/schemas/1.0.0/mcp.schema.json"

# Agent Plugins 1.0.0 forbids any other top-level key in plugin.json
# (additionalProperties: false). Skills and MCP servers are found by their
# fixed paths, ``skills/`` and ``mcp.json``, not declared in the manifest.
PLUGIN_KEYS = {
    "$schema",
    "name",
    "version",
    "description",
    "author",
    "homepage",
    "repository",
    "license",
    "keywords",
    "extensions",
    "id",
}
STDIO_KEYS = {"type", "command", "args", "env", "cwd"}


def manifest_problems(manifest: dict[str, Any], mcp: dict[str, Any]) -> list[str]:
    """Return every reason ChatGPT would refuse these manifests."""
    problems: list[str] = []

    if manifest.get("$schema") != PLUGIN_SCHEMA:
        problems.append(f"plugin.json: $schema must be {PLUGIN_SCHEMA}")
    if manifest.get("name") != "smartschool":
        problems.append("plugin.json: name must be 'smartschool'")
    extra = sorted(set(manifest) - PLUGIN_KEYS)
    if extra:
        problems.append(f"plugin.json: keys not allowed by the schema: {extra}")

    openai = manifest.get("extensions", {}).get("com.openai", {})
    interface = openai.get("interface", {})
    for field in ("displayName", "shortDescription"):
        if len(interface.get(field, "")) > 30:
            problems.append(f"plugin.json: interface.{field} exceeds 30 characters")
    prompts = interface.get("defaultPrompt", [])
    if not isinstance(prompts, list) or len(prompts) > 3:
        problems.append("plugin.json: defaultPrompt must be a list of up to 3")
    elif any(not isinstance(p, str) or len(p) > 128 for p in prompts):
        problems.append("plugin.json: each defaultPrompt is at most 128 chars")
    for field in ("logo", "composerIcon"):
        path = interface.get(field)
        if path and not (PLUGIN / path).is_file():
            problems.append(f"plugin.json: interface.{field} file missing: {path}")

    if mcp.get("$schema") != MCP_SCHEMA:
        problems.append(f"mcp.json: $schema must be {MCP_SCHEMA}")
    if set(mcp) - {"$schema", "mcpServers"}:
        problems.append("mcp.json: only $schema and mcpServers are allowed")
    server = mcp.get("mcpServers", {}).get("smartschool", {})
    if server.get("type") != "stdio":
        problems.append("mcp.json: smartschool must remain a local stdio server")
    args = server.get("args", [])
    if not any("@" in arg and arg.startswith("git+") for arg in args):
        problems.append("mcp.json: pin the server to a commit (git+...@<sha>)")
    extra = sorted(set(server) - STDIO_KEYS)
    if extra:
        problems.append(f"mcp.json: keys not allowed on a stdio server: {extra}")

    if not (PLUGIN / "skills" / "smartschool" / "SKILL.md").is_file():
        problems.append("skills/smartschool/SKILL.md is missing")

    return problems


def build(output: Path) -> None:
    manifest = json.loads((PLUGIN / "plugin.json").read_text(encoding="utf-8"))
    mcp = json.loads((PLUGIN / "mcp.json").read_text(encoding="utf-8"))
    problems = manifest_problems(manifest, mcp)
    if problems:
        raise SystemExit("\n".join(problems))

    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(PLUGIN.rglob("*")):
            if path.is_file() and not path.is_symlink() and path.name != ".DS_Store":
                archive.write(path, path.relative_to(PLUGIN))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    build(args.output)


if __name__ == "__main__":
    main()
