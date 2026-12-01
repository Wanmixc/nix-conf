#!/usr/bin/env python3
"""Reconcile the ZenNotes streamable HTTP server in ~/.codex/config.toml.

Line-based on purpose: the repository does not add a TOML dependency to the
Codex activation, and the config holds user tables that must survive with
their formatting.
"""

import os
import sys
import tempfile
from pathlib import Path

ZENNOTES_HEADER = "[mcp_servers.zennotes]"


def quote(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"')
    return f'"{escaped}"'


def table_span(lines: list[str]) -> tuple[int, int] | None:
    """Return the half-open line range of the ZenNotes table, if present."""
    for index, line in enumerate(lines):
        if line.strip() == ZENNOTES_HEADER:
            end = index + 1
            while end < len(lines) and not lines[end].strip().startswith("["):
                end += 1
            return index, end
    return None


def _trim(lines: list[str], leading: bool, trailing: bool) -> list[str]:
    start = 0
    stop = len(lines)
    while leading and start < stop and not lines[start].strip():
        start += 1
    while trailing and stop > start and not lines[stop - 1].strip():
        stop -= 1
    return lines[start:stop]


def render_config(content: str, endpoint: str, helper: str) -> str:
    lines = content.splitlines()
    block = [
        ZENNOTES_HEADER,
        f"url = {quote(endpoint)}",
        f"http_headers_helper = {quote(helper)}",
    ]
    span = table_span(lines)

    if span is None:
        retained = _trim(lines, leading=False, trailing=True)
        if retained:
            retained.append("")
        retained.extend(block)
    else:
        start, end = span
        retained = (
            lines[:start]
            + block
            + [""]
            + _trim(lines[end:], leading=True, trailing=False)
        )

    return "\n".join(_trim(retained, leading=False, trailing=True)) + "\n"


def reconcile_config(config_path: Path, endpoint: str, helper: str) -> None:
    config_path = Path(config_path)
    current = config_path.read_text(encoding="utf-8") if config_path.exists() else ""
    config_path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        dir=config_path.parent,
        prefix=f".{config_path.name}.",
    )
    try:
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as output:
            output.write(render_config(current, endpoint, helper))
        os.replace(temporary_name, config_path)
        config_path.chmod(0o600)
    except BaseException:
        try:
            os.close(descriptor)
        except OSError:
            pass
        Path(temporary_name).unlink(missing_ok=True)
        raise


def main(arguments: list[str]) -> int:
    if len(arguments) != 3:
        print(
            "usage: reconcile_zennotes_config.py CONFIG ENDPOINT HELPER",
            file=sys.stderr,
        )
        return 2

    reconcile_config(Path(arguments[0]), arguments[1], arguments[2])
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
