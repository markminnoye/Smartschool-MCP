"""The cross-agent plugin stays in step with the server and the .mcpb.

No network: the tests stage the plugin tree and read the files back.
"""

from __future__ import annotations

import json
import re
import zipfile
from pathlib import Path
from typing import Any

import pytest

import scripts.build_plugin as build_plugin
from smartschool_mcp import prompts

ROOT = Path(__file__).resolve().parent.parent

# https://agentskills.io/specification
_SKILL_NAME_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


@pytest.fixture(scope="module")
def plugin(tmp_path_factory: pytest.TempPathFactory) -> Path:
    dest = tmp_path_factory.mktemp("plugin") / "smartschool"
    build_plugin.stage_plugin(dest)
    return dest


def _json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def _frontmatter(skill_md: str) -> dict[str, str]:
    match = re.match(r"---\n(.*?)\n---\n", skill_md, re.S)
    assert match, "SKILL.md must start with YAML frontmatter"
    fields: dict[str, str] = {}
    for line in match.group(1).splitlines():
        if line and not line.startswith(" "):
            key, _, value = line.partition(":")
            fields[key] = value.strip()
    return fields


def _server_tools() -> list[str]:
    source = (ROOT / "smartschool_mcp" / "server.py").read_text(encoding="utf-8")
    return re.findall(r"@mcp\.tool\(\)\ndef (\w+)\(", source)


def test_plugin_has_a_manifest_for_each_agent(plugin: Path) -> None:
    for name in (
        "plugin.json",
        "mcp.json",
        ".claude-plugin/plugin.json",
        ".codex-plugin/plugin.json",
        "skills/smartschool/SKILL.md",
        "assets/icon.png",
        "README.md",
        "LICENSE",
    ):
        assert (plugin / name).is_file(), name


def test_every_manifest_carries_the_project_version(plugin: Path) -> None:
    version = build_plugin.project_version()
    for name in (
        "plugin.json",
        ".claude-plugin/plugin.json",
        ".codex-plugin/plugin.json",
    ):
        assert _json(plugin / name)["version"] == version, name
    assert (
        f'version: "{version}"' in (plugin / "skills/smartschool/SKILL.md").read_text()
    )


def test_skill_frontmatter_follows_the_agent_skills_spec(plugin: Path) -> None:
    skill = plugin / "skills" / "smartschool"
    fields = _frontmatter((skill / "SKILL.md").read_text(encoding="utf-8"))

    assert fields["name"] == skill.name
    assert _SKILL_NAME_RE.fullmatch(fields["name"])
    assert len(fields["name"]) <= 64
    assert 0 < len(fields["description"]) <= 1024
    assert 0 < len(fields["compatibility"]) <= 500
    assert "<" not in fields["description"]


def test_skill_links_only_to_files_in_the_plugin(plugin: Path) -> None:
    skill = plugin / "skills" / "smartschool"
    links = re.findall(r"\]\((references/[^)]+)\)", (skill / "SKILL.md").read_text())

    assert links
    for link in links:
        assert (skill / link).is_file(), link


def test_skill_names_every_server_tool(plugin: Path) -> None:
    skill_md = (plugin / "skills/smartschool/SKILL.md").read_text(encoding="utf-8")
    reference = (plugin / "skills/smartschool/references/tools.md").read_text()

    for tool in _server_tools():
        assert f"`{tool}" in skill_md, tool
        assert f"## `{tool}(" in reference, tool


def test_briefings_are_the_server_prompts_word_for_word(plugin: Path) -> None:
    for name, text in prompts.BRIEFINGS.items():
        reference = (plugin / f"skills/smartschool/references/{name}.md").read_text()
        assert text in reference, name


def test_every_agent_starts_the_same_pinned_server(plugin: Path) -> None:
    version = build_plugin.project_version()
    expected = ["--from", f"smartschool-mcp=={version}", "smartschool-mcp"]

    portable = _json(plugin / "mcp.json")["mcpServers"]["smartschool"]
    claude = _json(plugin / ".claude-plugin/plugin.json")["mcpServers"]["smartschool"]

    assert portable["type"] == "stdio"
    assert (portable["command"], portable["args"]) == ("uvx", expected)
    assert (claude["command"], claude["args"]) == ("uvx", expected)
    assert _json(plugin / ".codex-plugin/plugin.json")["mcpServers"] == "./mcp.json"


def test_package_can_point_at_a_git_release(tmp_path: Path) -> None:
    spec = "git+https://github.com/owner/Smartschool-MCP@v9.9.9"
    build_plugin.stage_plugin(tmp_path / "p", version="v9.9.9", package=spec)

    assert (
        _json(tmp_path / "p/mcp.json")["mcpServers"]["smartschool"]["args"][1] == spec
    )
    assert _json(tmp_path / "p/plugin.json")["version"] == "9.9.9"


def test_no_credentials_are_written_into_the_plugin(plugin: Path) -> None:
    portable_env = _json(plugin / "mcp.json")["mcpServers"]["smartschool"]["env"]
    assert not any(name.startswith("SMARTSCHOOL_") for name in portable_env)

    # Claude Code only gets placeholders it fills from its own (keychain) settings.
    claude = _json(plugin / ".claude-plugin/plugin.json")
    env = claude["mcpServers"]["smartschool"]["env"]
    for key, name in build_plugin.USER_CONFIG_ENV.items():
        assert env[name] == f"${{user_config.{key}}}"
    assert claude["userConfig"]["password"]["sensitive"] is True


def test_claude_settings_mirror_the_desktop_extension(plugin: Path) -> None:
    desktop = _json(ROOT / "manifest.json")["user_config"]
    claude = _json(plugin / ".claude-plugin/plugin.json")["userConfig"]

    assert set(claude) == set(build_plugin.USER_CONFIG_ENV)
    for key, option in claude.items():
        assert option["title"] == desktop[key]["title"]
        # Optional, so the credentials file can be used instead.
        assert "required" not in option


def test_zip_holds_one_plugin_folder(tmp_path: Path) -> None:
    output = build_plugin.build(tmp_path / "plugin.zip")

    with zipfile.ZipFile(output) as archive:
        names = archive.namelist()
    assert "smartschool/plugin.json" in names
    assert "smartschool/skills/smartschool/SKILL.md" in names
    assert all(name.startswith("smartschool/") for name in names)


def test_local_package_runs_the_checkout_with_uv_run(tmp_path: Path) -> None:
    package = build_plugin.local_package(ROOT)
    build_plugin.stage_plugin(tmp_path / "p", package=package)
    server = _json(tmp_path / "p" / "mcp.json")["mcpServers"]["smartschool"]
    assert server["command"] == "uv"
    assert server["args"] == [
        "run",
        "--quiet",
        "--directory",
        str(ROOT.resolve()),
        "smartschool-mcp",
    ]
    claude = _json(tmp_path / "p" / ".claude-plugin" / "plugin.json")
    assert claude["mcpServers"]["smartschool"]["args"] == server["args"]


def test_marketplace_lists_the_plugin_for_codex_and_claude(tmp_path: Path) -> None:
    version = build_plugin.stage_marketplace(tmp_path)
    plugin_dir = tmp_path / "plugins" / "smartschool"
    assert (plugin_dir / ".codex-plugin" / "plugin.json").is_file()

    codex = _json(tmp_path / ".agents" / "plugins" / "marketplace.json")
    assert codex["name"] == build_plugin.MARKETPLACE_NAME
    (entry,) = codex["plugins"]
    assert entry["name"] == "smartschool"
    assert entry["source"] == {"source": "local", "path": "./plugins/smartschool"}
    assert (tmp_path / entry["source"]["path"]).resolve() == plugin_dir.resolve()

    claude = _json(tmp_path / ".claude-plugin" / "marketplace.json")
    (centry,) = claude["plugins"]
    assert (tmp_path / centry["source"]).resolve() == plugin_dir.resolve()
    assert centry["version"] == version


def test_bundled_server_travels_inside_the_plugin(tmp_path: Path) -> None:
    dest = tmp_path / "p"
    build_plugin.stage_plugin(dest, package=build_plugin.BUNDLED)
    server = dest / "server"
    for name in build_plugin.BUNDLED_FILES:
        assert (server / name).is_file(), name
    assert (server / "smartschool_mcp" / "server.py").is_file()
    assert not list(server.rglob("__pycache__"))

    codex = _json(dest / "mcp.json")["mcpServers"]["smartschool"]
    assert codex["command"] == "uv"
    assert codex["args"][-3:] == ["--directory", "./server", "smartschool-mcp"]
    claude = _json(dest / ".claude-plugin" / "plugin.json")["mcpServers"]
    assert "${CLAUDE_PLUGIN_ROOT}/server" in claude["smartschool"]["args"]
