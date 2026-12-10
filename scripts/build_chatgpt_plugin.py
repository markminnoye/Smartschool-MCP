#!/usr/bin/env python3
"""Package the local Smartschool ChatGPT plugin as a clean ZIP."""

from __future__ import annotations

import argparse
import json
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PLUGIN = ROOT / "plugins" / "smartschool"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    manifest = json.loads((PLUGIN / "plugin.json").read_text(encoding="utf-8"))
    mcp = json.loads((PLUGIN / "mcp.json").read_text(encoding="utf-8"))
    if manifest["name"] != "smartschool":
        raise SystemExit("Unexpected plugin name")
    if mcp["mcpServers"]["smartschool"]["type"] != "stdio":
        raise SystemExit("Smartschool must remain a local stdio server")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(args.output, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(PLUGIN.rglob("*")):
            if path.is_file() and not path.is_symlink():
                archive.write(path, Path("smartschool") / path.relative_to(PLUGIN))


if __name__ == "__main__":
    main()
