#!/usr/bin/env python3
"""ZenNotes MCP runtime credential handling.

Reads the ZenNotes endpoint and MCP token from the gitignored secrets file,
normalizes the MCP endpoint, stages the token in a mode-600 runtime file, and
prints connection headers for the managed MCP clients. No secret value is ever
embedded in a Nix expression, generated client configuration, or log line.
"""

import json
import os
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

SERVER_ERROR = "zennote_server must be a non-empty http(s) URL"
TOKEN_ERROR = "zennote_mcp_token must be a non-empty string"
SECRETS_ERROR = "secrets file must contain the ZenNotes MCP settings"
TOKEN_FILE_ERROR = "zennote MCP token file is missing or empty"

USAGE = (
    "usage: mcp_credentials.py check SECRETS_JSON\n"
    "       mcp_credentials.py endpoint SECRETS_JSON\n"
    "       mcp_credentials.py write-token SECRETS_JSON OUTPUT\n"
    "       mcp_credentials.py headers-json TOKEN_FILE\n"
    "       mcp_credentials.py bearer-header TOKEN_FILE"
)


def _require_string(value, error):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(error)
    return value.strip()


def read_secrets(secrets_path: Path) -> tuple[str, str]:
    try:
        data = json.loads(Path(secrets_path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise ValueError(SECRETS_ERROR) from None
    if not isinstance(data, dict):
        raise ValueError(SECRETS_ERROR)

    server = _require_string(data.get("zennote_server"), SERVER_ERROR)
    token = _require_string(data.get("zennote_mcp_token"), TOKEN_ERROR)
    location = urlsplit(server)
    if location.scheme not in ("http", "https") or not location.netloc:
        raise ValueError(SERVER_ERROR)
    return server, token


def make_endpoint(base_url: str) -> str:
    return _require_string(base_url, SERVER_ERROR).rstrip("/") + "/mcp"


def _atomic_write(content: str, destination: Path) -> None:
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        dir=destination.parent,
        prefix=f".{destination.name}.",
    )
    try:
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as output:
            output.write(content)
        os.replace(temporary_name, destination)
        destination.chmod(0o600)
    except BaseException:
        try:
            os.close(descriptor)
        except OSError:
            pass
        Path(temporary_name).unlink(missing_ok=True)
        raise


def write_token(token: str, destination: Path) -> None:
    _atomic_write(_require_string(token, TOKEN_ERROR), destination)


def read_token_file(token_path: Path) -> str:
    try:
        token = Path(token_path).read_text(encoding="utf-8").strip()
    except (OSError, ValueError):
        raise ValueError(TOKEN_FILE_ERROR) from None
    if not token:
        raise ValueError(TOKEN_FILE_ERROR)
    return token


def headers_json(token: str) -> str:
    return json.dumps({"Authorization": bearer_header(token)})


def bearer_header(token: str) -> str:
    return f"Bearer {_require_string(token, TOKEN_FILE_ERROR)}"


# Command -> number of required arguments.
ARGUMENT_COUNTS = {
    "check": 1,
    "endpoint": 1,
    "write-token": 2,
    "headers-json": 1,
    "bearer-header": 1,
}


def main(arguments: list[str]) -> int:
    if not arguments or len(arguments) != ARGUMENT_COUNTS.get(arguments[0], -1) + 1:
        print(USAGE, file=sys.stderr)
        return 2

    command, *rest = arguments
    try:
        if command in ("check", "endpoint"):
            server, _ = read_secrets(Path(rest[0]))
            if command == "endpoint":
                print(make_endpoint(server))
        elif command == "write-token":
            _, token = read_secrets(Path(rest[0]))
            write_token(token, Path(rest[1]))
        else:
            token = read_token_file(Path(rest[0]))
            print(headers_json(token) if command == "headers-json" else bearer_header(token))
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
