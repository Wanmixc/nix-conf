"""Read-only git facts wm needs, plus the two mutations teardown makes."""
from __future__ import annotations

import fnmatch
import subprocess
from dataclasses import dataclass
from pathlib import Path

EXCLUDE_DIRS = frozenset({
    "node_modules", ".next", ".direnv", "bin", "obj", "target", "dist",
    ".venv", ".superpowers",
})
EXCLUDE_GLOBS = ("*.tsbuildinfo", "*.pyc")


class GitError(Exception):
    pass


@dataclass(frozen=True)
class Worktree:
    path: Path
    branch: str | None
    head: str
    is_main: bool


def _run(argv: list[str], cwd: Path) -> str:
    proc = subprocess.run(argv, cwd=str(cwd), capture_output=True, text=True)
    if proc.returncode != 0:
        raise GitError(f"{' '.join(argv)}: {proc.stderr.strip()}")
    return proc.stdout


def toplevel(cwd: Path) -> Path:
    return Path(_run(["git", "rev-parse", "--show-toplevel"], cwd).strip()).resolve()


def main_checkout(cwd: Path) -> Path:
    """The non-linked checkout that owns .git, from the common dir."""
    common = _run(["git", "rev-parse", "--path-format=absolute",
                   "--git-common-dir"], cwd).strip()
    return Path(common).resolve().parent


def current_branch(cwd: Path) -> str:
    return _run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd).strip()


def default_base(cwd: Path) -> str:
    try:
        head = _run(["git", "symbolic-ref", "-q", "refs/remotes/origin/HEAD"],
                    cwd).strip()
        return head.rsplit("/", 1)[-1]
    except GitError:
        pass
    for name in ("main", "master"):
        if branch_exists(cwd, name):
            return name
    return current_branch(cwd)


def is_dirty(cwd: Path) -> list[str]:
    out = _run(["git", "status", "--porcelain", "--untracked-files=no"], cwd)
    return [line[3:] for line in out.splitlines() if line.strip()]


def _excluded(rel: str, extra: list[str]) -> bool:
    parts = rel.split("/")
    if parts[0] == ".git":
        return True
    if any(part in EXCLUDE_DIRS for part in parts[:-1]):
        return True
    leaf = parts[-1]
    if any(fnmatch.fnmatch(leaf, pat) for pat in EXCLUDE_GLOBS):
        return True
    return any(fnmatch.fnmatch(rel, pat) or fnmatch.fnmatch(rel, pat + "/*")
               for pat in extra)


def ignored(cwd: Path, extra_exclude: list[str]) -> list[str]:
    """Ignored, untracked paths relative to cwd."""
    raw = _run(["git", "ls-files", "-z", "--others", "--ignored",
                "--exclude-standard"], cwd)
    paths = [p for p in raw.split("\0") if p]
    return [p for p in paths if not _excluded(p, extra_exclude)]


def worktree_list(cwd: Path) -> list[Worktree]:
    main = main_checkout(cwd)
    items: list[Worktree] = []
    path = branch = None
    head = ""
    for line in _run(["git", "worktree", "list", "--porcelain"],
                     cwd).splitlines():
        if line.startswith("worktree "):
            path = Path(line[len("worktree "):]).resolve()
            branch, head = None, ""
        elif line.startswith("HEAD "):
            head = line[5:]
        elif line.startswith("branch "):
            ref = line[len("branch "):]
            # a branch may itself contain slashes: refs/heads/feat/x -> feat/x
            branch = ref[len("refs/heads/"):] if ref.startswith(
                "refs/heads/") else ref
        elif line == "":
            if path is not None:
                items.append(Worktree(path, branch, head, path == main))
            path = None
    if path is not None:
        items.append(Worktree(path, branch, head, path == main))
    return items


def ahead_behind(cwd: Path, base: str, branch: str) -> tuple[int, int]:
    out = _run(["git", "rev-list", "--left-right", "--count",
                f"{base}...{branch}"], cwd).split()
    behind, ahead = int(out[0]), int(out[1])
    return ahead, behind


def branch_exists(cwd: Path, branch: str) -> bool:
    rc = subprocess.run(["git", "show-ref", "--verify", "--quiet",
                         f"refs/heads/{branch}"],
                        cwd=str(cwd), capture_output=True).returncode
    return rc == 0


def delete_branch(cwd: Path, branch: str, force: bool) -> str:
    """Return the failure text when Git refuses, empty string on success."""
    argv = ["git", "branch", "-D" if force else "-d", branch]
    proc = subprocess.run(argv, cwd=str(cwd), capture_output=True, text=True)
    if proc.returncode != 0:
        return (proc.stderr or proc.stdout).strip()
    return ""


def remove_worktree(cwd: Path, path: Path, force: bool) -> None:
    argv = ["git", "worktree", "remove"] + (["--force"] if force else [])
    _run(argv + [str(path)], cwd)


def prune(cwd: Path) -> None:
    _run(["git", "worktree", "prune"], cwd)


STRATEGIES = ("merge", "rebase", "squash")


def merge(cwd: Path, branch: str, strategy: str) -> tuple[int, str]:
    """Merge `branch` into the checked-out branch of cwd."""
    if strategy == "merge":
        argv = ["merge", "--no-ff", branch]
    elif strategy == "squash":
        argv = ["merge", "--squash", branch]
    elif strategy == "rebase":
        argv = ["merge", "--ff-only", branch]
    else:
        raise GitError(f"unknown strategy {strategy!r}: use {'|'.join(STRATEGIES)}")
    proc = subprocess.run(["git", *argv], cwd=str(cwd), capture_output=True,
                          text=True)
    return proc.returncode, (proc.stdout + proc.stderr).strip()


def rebase(cwd: Path, onto: str) -> tuple[int, str]:
    """Rebase the checked-out branch onto `onto`, always leaving it clean."""
    proc = subprocess.run(["git", "rebase", onto], cwd=str(cwd),
                          capture_output=True, text=True)
    if proc.returncode != 0:
        subprocess.run(["git", "rebase", "--abort"], cwd=str(cwd),
                       capture_output=True, text=True)
    return proc.returncode, (proc.stdout + proc.stderr).strip()
