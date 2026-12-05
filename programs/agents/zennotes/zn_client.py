#!/usr/bin/env python3
"""Connect the `zn` ZenNotes CLI and TUI to the self-hosted server.

`zn` keeps two files in its portable config directory: `workspaces.toml`, the
list of vaults and servers (world-readable, edited by `zn connect`, `zn vault
add`, and `zn use`), and `credentials.toml`, the server tokens (mode 0600).
This script merges one server entry and its token into those files without
rewriting anything else, so a switch never discards vaults the user added by
hand. The token is read from the gitignored secrets file at activation time and
is never printed, logged, or written to the Nix store.

Subcommands:
  check SECRETS_JSON
      Exit 0 when a usable API token exists, 3 when the key is absent.
  base-url SECRETS_JSON
      Print the server URL without the trailing /mcp path.
  connect SECRETS_JSON WORKSPACES CREDENTIALS NAME
      Merge the server and its token into the two files.
"""

import json
import os
import re
import sys
import tempfile
import tomllib
from pathlib import Path
from urllib.parse import urlsplit

SERVER_ERROR = "zennote_server must be a non-empty http(s) URL"
TOKEN_ERROR = "zennote_auth_token must be a non-empty string"
SECRETS_ERROR = "secrets file must contain the ZenNotes settings"
WORKSPACES_ERROR = "workspaces file exists but cannot be parsed; fix or move it"
CREDENTIALS_ERROR = "credentials file exists but cannot be parsed; fix or move it"
CREDENTIALS_TABLE_ERROR = "credentials file must contain a [tokens] table"

HEADER_WORKSPACES = "# Vaults and servers zn knows. `zn connect`, `zn vault add` and `zn use` edit it.\n"
HEADER_CREDENTIALS = "# Server tokens zn reads. Keep this file private.\n"
SKIP_EXIT = 3

def _clean(value):
    if not isinstance(value, str) or not value.strip():
        return ""
    return value.strip()

def read_secrets(secrets_path: Path) -> tuple[str, str]:
    try:
        data = json.loads(Path(secrets_path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise ValueError(SECRETS_ERROR) from None
    if not isinstance(data, dict):
        raise ValueError(SECRETS_ERROR)

    server = _clean(data.get("zennote_server"))
    location = urlsplit(server) if server else None
    if location is None or location.scheme not in ("http", "https") or not location.netloc:
        raise ValueError(SERVER_ERROR)
    return server.rstrip("/"), _clean(data.get("zennote_auth_token"))

def has_auth_token(secrets_path: Path) -> bool:
    return bool(read_secrets(secrets_path)[1])

def _quote(value: str) -> str:
    # TOML basic strings and JSON strings agree on the escapes used here.
    return json.dumps(value)

def _atomic_write(text: str, destination: Path, mode: int) -> None:
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        dir=destination.parent,
        prefix=f".{destination.name}.",
    )
    try:
        os.fchmod(descriptor, mode)
        with os.fdopen(descriptor, "w", encoding="utf-8") as output:
            output.write(text)
        os.replace(temporary_name, destination)
        destination.chmod(mode)
    except BaseException:
        try:
            os.close(descriptor)
        except OSError:
            pass
        Path(temporary_name).unlink(missing_ok=True)
        raise

def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return ""
    except OSError as error:
        raise ValueError(f"cannot read {path.name}: {error.strerror}") from None

def _server_block(name: str, url: str) -> str:
    return f"[[server]]\nname = {_quote(name)}\nurl = {_quote(url)}\n"

def merge_workspaces(existing: str, name: str, url: str, make_default: bool) -> str:
    """Append the server block, keeping every other line untouched."""
    if existing:
        try:
            document = tomllib.loads(existing)
        except tomllib.TOMLDecodeError:
            raise ValueError(WORKSPACES_ERROR) from None
        servers = document.get("server")
        if servers is None:
            servers = []
        if not isinstance(servers, list) or not isinstance(document.get("vault", []), list):
            raise ValueError(WORKSPACES_ERROR)
        if any(isinstance(s, dict) and _clean(str(s.get("url", ""))).rstrip("/") == url for s in servers):
            text = existing
        else:
            text = existing if existing.endswith("\n") else existing + "\n"
            text += f"\n{_server_block(name, url)}"
        default = _clean(str(document.get("default", "")))
        if make_default and not default:
            text = _set_default(text, name)
        return text if text.endswith("\n") else text + "\n"
    text = HEADER_WORKSPACES
    if make_default:
        text += f"default = {_quote(name)}\n"
    return text + "\n" + _server_block(name, url)

def _set_default(text: str, name: str) -> str:
    pattern = re.compile(r"(?m)^default\s*=.*$")
    line = f"default = {_quote(name)}"
    if pattern.search(text):
        return pattern.sub(line, text, count=1)
    lines = text.split("\n")
    index = 0
    while index < len(lines) and lines[index].startswith("#"):
        index += 1
    lines.insert(index, line)
    return "\n".join(lines)

def merge_credentials(existing: str, url: str, token: str) -> str:
    """Set tokens[url] = token, keeping other entries and formatting."""
    entry = f"{_quote(url)} = {_quote(token)}"
    if not existing:
        return f"{HEADER_CREDENTIALS}\n[tokens]\n{entry}\n"
    try:
        document = tomllib.loads(existing)
    except tomllib.TOMLDecodeError:
        raise ValueError(CREDENTIALS_ERROR) from None
    tokens = document.get("tokens")
    if not isinstance(tokens, dict):
        raise ValueError(CREDENTIALS_TABLE_ERROR)
    if tokens.get(url) == token:
        return existing if existing.endswith("\n") else existing + "\n"

    quoted = _quote(url)
    key_line = re.compile(r"(?m)^(%s|\"%s\"|'%s'|%s)\s*=.*$"
                          % (re.escape(quoted), re.escape(url), re.escape(url), re.escape(url)))
    if key_line.search(existing):
        return key_line.sub(entry, existing, count=1)

    lines = existing.split("\n")
    table = next((i for i, line in enumerate(lines) if line.strip() == "[tokens]"), None)
    if table is None:
        raise ValueError(CREDENTIALS_TABLE_ERROR)
    index = table + 1
    while index < len(lines) and not lines[index].lstrip().startswith("["):
        index += 1
    while index > table + 1 and not lines[index - 1].strip():
        index -= 1
    lines.insert(index, entry)
    text = "\n".join(lines)
    return text if text.endswith("\n") else text + "\n"

def connect(secrets_path: Path, workspaces: Path, credentials: Path, name: str) -> None:
    url, token = read_secrets(secrets_path)
    if not token:
        raise ValueError(TOKEN_ERROR)
    if not _clean(name):
        raise ValueError("server name must not be empty")

    current_workspaces = _read_text(workspaces)
    merged_workspaces = merge_workspaces(current_workspaces, name, url, make_default=True)
    current_credentials = _read_text(credentials)
    merged_credentials = merge_credentials(current_credentials, url, token)

    if merged_workspaces != current_workspaces:
        _atomic_write(merged_workspaces, workspaces, 0o644)
    if merged_credentials != current_credentials:
        _atomic_write(merged_credentials, credentials, 0o600)

USAGE = (
    "usage: zn_client.py check SECRETS_JSON\n"
    "       zn_client.py base-url SECRETS_JSON\n"
    "       zn_client.py connect SECRETS_JSON WORKSPACES CREDENTIALS NAME"
)

ARGUMENT_COUNTS = {"check": 1, "base-url": 1, "connect": 4}

def main(arguments: list[str]) -> int:
    if not arguments or len(arguments) != ARGUMENT_COUNTS.get(arguments[0], -1) + 1:
        print(USAGE, file=sys.stderr)
        return 2

    command, *rest = arguments
    try:
        if command == "check":
            return 0 if has_auth_token(Path(rest[0])) else SKIP_EXIT
        if command == "base-url":
            print(read_secrets(Path(rest[0]))[0])
            return 0
        connect(Path(rest[0]), Path(rest[1]), Path(rest[2]), rest[3])
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
