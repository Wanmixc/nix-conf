"""DSN parsing and SQL text. Nothing here executes SQL."""
from __future__ import annotations

import shlex
from dataclasses import dataclass
from pathlib import Path

from . import config

KEYS = {"host": "host", "server": "host", "port": "port",
        "database": "database", "dbname": "database",
        "username": "user", "user id": "user", "user": "user",
        "password": "password"}
DANGEROUS = ('"', ";", "\\")


@dataclass(frozen=True)
class Dsn:
    host: str | None = None
    port: str | None = None
    user: str | None = None
    database: str | None = None


@dataclass(frozen=True)
class DbPlan:
    target: str | None
    lines: list[str]
    note: str


def read_env_value(path: Path, key: str) -> str | None:
    """Mirror .envrc's read_env: last assignment wins, surrounding quotes off."""
    try:
        raw = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    found = None
    for line in raw.splitlines():
        line = line.strip()
        if line.startswith("#") or not line.startswith(f"{key}="):
            continue
        found = line[len(key) + 1:].strip().strip('"').strip("'")
    return found or None


def parse_dsn(value: str) -> Dsn:
    fields: dict[str, str] = {}
    for segment in value.split(";"):
        if "=" not in segment:
            continue
        name, _, val = segment.partition("=")
        key = KEYS.get(name.strip().lower())
        if key:
            fields[key] = val.strip()
    return Dsn(host=fields.get("host"), port=fields.get("port"),
               user=fields.get("user"), database=fields.get("database"))


def redact(value: str) -> str:
    out = []
    for segment in value.split(";"):
        name, sep, _ = segment.partition("=")
        if sep and name.strip().lower() == "password":
            out.append(f"{name}=<redacted>")
        else:
            out.append(segment)
    return ";".join(out)


def _ident(name: str) -> str:
    """Names reach SQL unquoted, so the last-line guard has to hold."""
    if not name or any(c in name for c in DANGEROUS):
        raise config.ConfigError(f"unsafe database name {name!r}")
    return name


def psql_target(dsn: Dsn, dbname: str = "postgres") -> str:
    parts = [f"dbname={dbname}"]
    if dsn.host:
        parts.insert(0, f"host={dsn.host}")
    if dsn.port:
        parts.insert(1, f"port={dsn.port}")
    if dsn.user:
        parts.insert(2, f"user={dsn.user}")
    return "psql " + shlex.quote(" ".join(parts))


def create_stmt(template: str, target: str) -> str:
    return (f"CREATE DATABASE {_ident(target)} TEMPLATE {_ident(template)};")


def drop_stmt(target: str) -> str:
    return f"DROP DATABASE {_ident(target)};"


def size_stmt(source: Dsn) -> str:
    return ("SELECT pg_size_pretty(pg_database_size("
            f"'{_ident(source.database)}'));")


def plan(dsn: Dsn | None, name_pattern: str, handle: str) -> DbPlan:
    """Build the SQL wm shows the user. The user runs it."""
    if dsn is None or not name_pattern:
        return DbPlan(None, [], "database: not configured in wm.toml")
    if not dsn.database:
        return DbPlan(None, [], "database: could not determine database "
                                "from the DSN in the borrowed config file")
    target = config.render_db_name(name_pattern, handle)
    lines = [
        "-- clone cost, check before you pay it",
        size_stmt(dsn),
        "-- TEMPLATE needs no other session on the source database; if it",
        "-- reports 'source database is being accessed by other users', stop that",
        "-- backend first, or dump and restore instead.",
        create_stmt(dsn.database, target),
        f"-- then point the worktree at it: {psql_target(dsn)}",
        f"-- DSN change: Database={dsn.database} -> Database={target}",
        "-- when the task is done:",
        drop_stmt(target),
    ]
    return DbPlan(target, lines, f"currently sharing Database={dsn.database}")


def current_database(worktree: Path, cfg: config.WmConfig) -> Dsn | None:
    """Read the DSN out of a worktree's own borrowed config file."""
    if not cfg.dsn_file:
        return None
    value = read_env_value(worktree / cfg.dsn_file, cfg.dsn_key)
    return parse_dsn(value) if value else None
