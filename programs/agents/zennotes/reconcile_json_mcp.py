#!/usr/bin/env python3
"""Merge a single MCP server entry into a JSON client configuration.

Used for Claude Code (~/.claude.json) and Pi (~/.pi/agent/mcp.json), which share
the `mcpServers` shape. Everything except the named server entry is preserved.
"""

import json
import os
import sys
import tempfile
from pathlib import Path

USAGE = "usage: reconcile_json_mcp.py reconcile CONFIG SERVER_NAME ENTRY_JSON"
DOCUMENT_ERROR = "MCP configuration must be a JSON object with an mcpServers object"
ENTRY_ERROR = "MCP server entry must be a JSON object"
NAME_ERROR = "MCP server name must be a non-empty string"


def load_document(config_path: Path) -> dict:
    config_path = Path(config_path)
    if not config_path.exists():
        return {}
    try:
        document = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise ValueError(DOCUMENT_ERROR) from None
    if not isinstance(document, dict):
        raise ValueError(DOCUMENT_ERROR)
    if not isinstance(document.get("mcpServers", {}), dict):
        raise ValueError(DOCUMENT_ERROR)
    return document


def write_document(config_path: Path, document: dict) -> None:
    config_path = Path(config_path)
    config_path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        dir=config_path.parent,
        prefix=f".{config_path.name}.",
    )
    try:
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as output:
            output.write(json.dumps(document, indent=2, ensure_ascii=False) + "\n")
        os.replace(temporary_name, config_path)
        config_path.chmod(0o600)
    except BaseException:
        try:
            os.close(descriptor)
        except OSError:
            pass
        Path(temporary_name).unlink(missing_ok=True)
        raise


def reconcile_config(config_path: Path, server_name: str, entry: dict) -> None:
    if not isinstance(server_name, str) or not server_name.strip():
        raise ValueError(NAME_ERROR)
    if not isinstance(entry, dict):
        raise ValueError(ENTRY_ERROR)

    document = load_document(config_path)
    servers = document.get("mcpServers") or {}
    servers[server_name.strip()] = entry
    document["mcpServers"] = servers
    write_document(config_path, document)


def main(arguments: list[str]) -> int:
    if len(arguments) != 4 or arguments[0] != "reconcile":
        print(USAGE, file=sys.stderr)
        return 2

    try:
        entry = json.loads(arguments[3])
    except ValueError:
        print(ENTRY_ERROR, file=sys.stderr)
        return 1

    try:
        reconcile_config(Path(arguments[1]), arguments[2], entry)
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
