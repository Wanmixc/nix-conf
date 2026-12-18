"""The fixed six-block report. Text for humans, JSON for agents."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .config import PortHint, slug

WIDTH = 9
CAVEAT_LINES = (
    "          note      backend/Properties/launchSettings.json is tracked; it",
    "                    pins applicationUrl 5002, so change ports with --urls",
    "                    instead of editing it, or the worktree stays dirty",
)


@dataclass
class Context:
    handle: str
    base: str
    worktree: Path | None = None
    workspace: str | None = None
    tab: str | None = None
    pane: str | None = None
    agent: str | None = None
    agent_state: str | None = None
    copied: int = 0
    linked: int = 0
    skipped: list[tuple[str, str]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    hooks: list[tuple[str, int, float]] = field(default_factory=list)
    ports: list[PortHint] = field(default_factory=list)
    db_note: str = ""
    db_lines: list[str] = field(default_factory=list)
    herdr_note: str | None = None
    origin_database: str | None = None
    worktree_database: str | None = None
    notes: list[str] = field(default_factory=list)


def _line(label: str, value: str) -> str:
    return f"{label:<{WIDTH}} {value}"


def _database_head(ctx: Context) -> str:
    if ctx.origin_database and ctx.worktree_database and \
            ctx.origin_database != ctx.worktree_database:
        return (f"database  own database {ctx.worktree_database} "
                f"(main checkout uses {ctx.origin_database})")
    if ctx.db_note:
        return f"database  {ctx.db_note}"
    return "database  not configured"


def text(ctx: Context) -> str:
    out: list[str] = []
    out.append(_line("worktree", f"{ctx.worktree or '(not created)'}   "
                                 f"[{slug(ctx.handle)}] base {ctx.base}"))
    if ctx.herdr_note:
        out.append(_line("herdr", f"skipped - {ctx.herdr_note}"))
        out.append(_line("", f"attach later: herdr worktree open --branch "
                             f"{ctx.handle}"))
    else:
        agent = f"  agent {ctx.agent} {ctx.agent_state or 'unknown'}" \
            if ctx.agent else ""
        out.append(_line("herdr", f"{ctx.workspace} (tab {ctx.tab}, pane "
                                  f"{ctx.pane}){agent}"))
    for note in ctx.notes:
        out.append(_line("", note))

    out.append(_line("borrow", f"{ctx.copied} copied  {ctx.linked} symlinked  "
                               f"{len(ctx.skipped)} skipped"))
    for name, why in ctx.skipped:
        out.append(_line("", f"skipped {name}: {why}"))
    for warning in ctx.warnings:
        out.append(_line("", f"warning {warning}"))

    if ctx.hooks:
        for command, code, seconds in ctx.hooks:
            out.append(_line("hooks", f"{command}   exit {code}  "
                                      f"{seconds:.1f}s"))
    else:
        out.append(_line("hooks", "none configured"))

    out.append("")
    out.append(_line("! manual", "ports (wm changes nothing)"))
    if ctx.ports:
        for hint in ctx.ports:
            out.append(_line("", f"{hint.file:<12} {hint.hint}"))
        out.extend(CAVEAT_LINES)
    else:
        out.append(_line("", "no [[ports]] entries in wm.toml"))

    out.append("")
    out.append(_line("", _database_head(ctx)))
    for line in ctx.db_lines:
        out.append(_line("", line))

    out.append("")
    out.append(_line("next", f"cd {ctx.worktree or '(no worktree)'}"))
    out.append(_line("", "wm focus <handle> | wm merge | wm remove"))
    return "\n".join(out)


def json_payload(ctx: Context) -> dict:
    return {
        "handle": ctx.handle,
        "base": ctx.base,
        "worktree": str(ctx.worktree) if ctx.worktree else None,
        "workspace": ctx.workspace,
        "tab": ctx.tab,
        "pane": ctx.pane,
        "agent": ctx.agent,
        "agent_state": ctx.agent_state,
        "herdr_note": ctx.herdr_note,
        "notes": ctx.notes,
        "borrow": {"copied": ctx.copied, "linked": ctx.linked,
                   "skipped": [{"path": p, "reason": r}
                               for p, r in ctx.skipped],
                   "warnings": ctx.warnings},
        "hooks": [{"command": c, "exit": e, "seconds": round(s, 1)}
                  for c, e, s in ctx.hooks],
        "ports": [{"file": p.file, "hint": p.hint} for p in ctx.ports],
        "database": {"note": ctx.db_note, "sql": ctx.db_lines,
                     "origin": ctx.origin_database,
                     "worktree": ctx.worktree_database},
        "next": {"cd": str(ctx.worktree) if ctx.worktree else None,
                 "commands": ["wm focus <handle>", "wm merge", "wm remove"]},
    }


def render(ctx: Context, as_json: bool) -> str:
    if as_json:
        return json.dumps(json_payload(ctx), indent=2, sort_keys=False)
    return text(ctx)
