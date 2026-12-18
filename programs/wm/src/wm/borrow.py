"""The borrow step: bring gitignored files into a fresh worktree."""
from __future__ import annotations

import fnmatch
import glob as globmod
import os
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from .config import WmConfig

MUST_COPY = ("appsettings*.json", "*.local.json")


@dataclass(frozen=True)
class Item:
    src: Path
    dst: Path
    kind: str          # copy | symlink
    note: str


@dataclass
class Result:
    copied: int = 0
    linked: int = 0
    skipped: list[tuple[str, str]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def is_must_copy(rel: str, dsn_file: str | None) -> bool:
    """Files a worktree is expected to edit. A symlinked .env is a footgun."""
    if dsn_file and rel == dsn_file:
        return True
    name = Path(rel).name
    if name == ".env" or (name.startswith(".env.") and name != ".env.example"):
        return True
    return any(fnmatch.fnmatch(name, pat) for pat in MUST_COPY)


def _refusable(rel: str) -> bool:
    return rel == ".git" or rel.startswith(".git/") or rel.startswith("../")


def expand(origin: Path, patterns: list[str]) -> list[str]:
    """Glob relative to origin, matching dotfiles. Empty matches are reported
    by `missing_sources`, never silently."""
    hits: list[str] = []
    for pattern in patterns:
        hits.extend(globmod.glob(pattern, root_dir=str(origin), recursive=True,
                                 include_hidden=True))
    return sorted(h for h in set(hits) if not _refusable(h))


def _missing(origin: Path, patterns: list[str]) -> list[str]:
    out = []
    for pattern in patterns:
        if not globmod.glob(pattern, root_dir=str(origin), recursive=True,
                            include_hidden=True):
            out.append(pattern)
    return out


def build_plan(origin: Path, worktree: Path, cfg: WmConfig,
               ignored: list[str]) -> list[Item]:
    origin, worktree = Path(origin), Path(worktree)
    items: list[Item] = []
    if cfg.mode == "ignored":
        copied = {p for p in ignored if is_must_copy(p, cfg.dsn_file)
                  or p in cfg.copy}
        for rel in ignored:
            if _refusable(rel):
                continue
            if rel in copied:
                forced = is_must_copy(rel, cfg.dsn_file)
                items.append(Item(origin / rel, worktree / rel, "copy",
                                  "built-in must-copy" if forced
                                  else "borrow.copy"))
            else:
                items.append(Item(origin / rel, worktree / rel, cfg.link_as,
                                  "ignored set"))
        for rel in cfg.copy:
            if rel not in ignored and not _refusable(rel):
                items.append(Item(origin / rel, worktree / rel, "copy",
                                  "borrow.copy (not in ignored set)"))
        return items

    already = set()
    for rel in expand(origin, cfg.copy):
        items.append(Item(origin / rel, worktree / rel, "copy", "borrow.copy"))
        already.add(rel)
    for rel in expand(origin, cfg.symlink):
        if rel not in already:
            items.append(Item(origin / rel, worktree / rel, "symlink",
                              "borrow.symlink"))
    return items


def missing_sources(origin: Path, cfg: WmConfig) -> list[str]:
    if cfg.mode == "explicit":
        return _missing(origin, list(cfg.copy) + list(cfg.symlink))
    return _missing(origin, list(cfg.copy))


def execute(items: list[Item], dry_run: bool = False) -> Result:
    result = Result()
    for item in items:
        if item.dst.exists() or item.dst.is_symlink():
            result.skipped.append((item.dst.name, "destination exists"))
            continue
        if dry_run:
            if item.kind == "copy":
                result.copied += 1
            else:
                result.linked += 1
            continue
        item.dst.parent.mkdir(parents=True, exist_ok=True)
        try:
            if item.kind == "copy":
                shutil.copy2(item.src, item.dst)
                result.copied += 1
            else:
                os.symlink(os.path.abspath(item.src), item.dst)
                result.linked += 1
        except OSError as exc:
            result.skipped.append((item.dst.name, f"failed: {exc.strerror}"))
    return result
