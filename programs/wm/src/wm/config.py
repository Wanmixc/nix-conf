"""wm.toml discovery, validation, and identifier rendering."""
from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

CONFIG_NAME = "wm.toml"
BRANCH_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]*$")
DB_NAME_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
MODES = ("ignored", "explicit")
LINK_AS = ("symlink", "copy")
DEFAULT_DSN_KEY = "ConnectionStrings__DefaultConnection"

SECTIONS: dict[str, set[str]] = {
    "project": {"base_branch", "agent", "workspace_label"},
    "borrow": {"mode", "as", "copy", "symlink", "exclude"},
    "hooks": {"post_create", "pre_merge", "pre_remove"},
    "database": {"dsn_file", "dsn_key", "name_pattern"},
    "ports": {"file", "hint"},
}


class ConfigError(Exception):
    """Raised for a missing, malformed, or unsafe value. Always fatal."""


@dataclass(frozen=True)
class PortHint:
    file: str
    hint: str


@dataclass
class WmConfig:
    path: Path | None = None
    base_branch: str | None = None
    agent: str | None = None
    mode: str = "ignored"
    link_as: str = "symlink"
    copy: list[str] = field(default_factory=list)
    symlink: list[str] = field(default_factory=list)
    exclude: list[str] = field(default_factory=list)
    hooks: dict[str, list] = field(default_factory=dict)
    dsn_file: str | None = None
    dsn_key: str = DEFAULT_DSN_KEY
    name_pattern: str = ""
    ports: list[PortHint] = field(default_factory=list)


def find_config(start: Path, override: str | None) -> Path | None:
    """Return the nearest wm.toml at or above start, or override when set."""
    if override:
        path = Path(override).expanduser().resolve()
        if not path.is_file():
            raise ConfigError(f"--config: no such file: {path}")
        return path
    current = start.resolve()
    for candidate in [current, *current.parents]:
        found = candidate / CONFIG_NAME
        if found.is_file():
            return found
    return None


def _check_keys(doc: dict, path: Path) -> None:
    for section, values in doc.items():
        if section not in SECTIONS:
            raise ConfigError(f"{path}: unknown section [{section}]")
        items = values if isinstance(values, list) else [values]
        for item in items:
            if not isinstance(item, dict):
                raise ConfigError(f"{path}: [{section}] must be a table")
            for key in item:
                if key not in SECTIONS[section]:
                    raise ConfigError(f"{path}: unknown key {section}.{key}")


def load(path: Path | None) -> WmConfig:
    cfg = WmConfig(path=path)
    if path is None:
        return cfg
    try:
        doc = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"{path}: invalid TOML: {exc}") from exc
    _check_keys(doc, path)

    project = doc.get("project", {})
    cfg.base_branch = project.get("base_branch")
    cfg.agent = project.get("agent")

    borrow = doc.get("borrow", {})
    cfg.mode = _enum(borrow.get("mode", cfg.mode), MODES, "borrow.mode", path)
    cfg.link_as = _enum(borrow.get("as", cfg.link_as), LINK_AS, "borrow.as",
                        path)
    cfg.copy = _strlist(borrow.get("copy", []), "borrow.copy", path)
    cfg.symlink = _strlist(borrow.get("symlink", []), "borrow.symlink", path)
    cfg.exclude = _strlist(borrow.get("exclude", []), "borrow.exclude", path)

    for name, entries in doc.get("hooks", {}).items():
        cfg.hooks[name] = [_hook(e, f"hooks.{name}", path) for e in entries]

    database = doc.get("database", {})
    cfg.dsn_file = database.get("dsn_file")
    cfg.dsn_key = database.get("dsn_key", DEFAULT_DSN_KEY)
    cfg.name_pattern = database.get("name_pattern", "")

    cfg.ports = [PortHint(p.get("file", ""), p.get("hint", ""))
                 for p in doc.get("ports", [])]
    return cfg


def _enum(value, allowed: tuple[str, ...], label: str, path: Path) -> str:
    if not isinstance(value, str) or value not in allowed:
        raise ConfigError(f"{path}: {label} must be one of "
                          f"{'|'.join(allowed)}, got {value!r}")
    return value


def _strlist(value, label: str, path: Path) -> list[str]:
    if not isinstance(value, list) or any(not isinstance(v, str) for v in value):
        raise ConfigError(f"{path}: {label} must be an array of strings")
    return list(value)


def _hook(entry, label: str, path: Path):
    if isinstance(entry, str) and entry.strip():
        return entry
    if isinstance(entry, list) and entry and all(isinstance(v, str)
                                                 for v in entry):
        return entry
    raise ConfigError(f"{path}: {label} entries must be non-empty strings "
                      f"or arrays of strings")


def validate_branch(name: str) -> str:
    """Accept branch names safe for paths, SQL text, and argv. Slash allowed."""
    if not isinstance(name, str) or not BRANCH_RE.match(name):
        raise ConfigError(
            f"unsafe handle {name!r}: must match {BRANCH_RE.pattern} "
            "(letters, digits, dot, underscore, hyphen, slash)")
    return name


def slug(handle: str) -> str:
    return handle.replace("/", "-")


def db_slug(handle: str) -> str:
    return handle.replace("/", "_").replace("-", "_").lower()


def agent_name(handle: str) -> str:
    """Herdr agent names must match [a-z][a-z0-9_-]{0,31}."""
    base = f"wm-{slug(handle)}".lower()
    return re.sub(r"[^a-z0-9_-]", "-", base)[:32].rstrip("-_") or "wm"


def render(pattern: str, handle: str) -> str:
    """Substitute {handle} and {dbhandle}. No validation: {handle} is a path
    slug, which legitimately contains hyphens."""
    return pattern.replace("{handle}", slug(handle)).replace(
        "{dbhandle}", db_slug(handle))


def render_db_name(pattern: str, handle: str) -> str:
    """A database identifier: substituted, then validated."""
    out = render(pattern, handle)
    if not DB_NAME_RE.match(out):
        raise ConfigError(f"unsafe database name {out!r} from pattern "
                          f"{pattern!r} and handle {handle!r}")
    return out
