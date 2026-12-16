"""wm command line. Orchestration only: git, herdr, borrow, report."""
from __future__ import annotations

import argparse
import json
import os
import shlex
import subprocess
import sys
import time
from pathlib import Path

from . import borrow, config, db, git, herdr, report
from .report import Context

EXIT_OK, EXIT_FATAL, EXIT_PARTIAL = 0, 1, 2


def fallback_path(repo: Path, handle: str) -> Path:
    """Where to put a worktree when no Herdr server is reachable."""
    return repo.parent / f"{repo.name}__worktrees" / config.slug(handle)


def hook_env(origin: Path, worktree: Path, handle: str,
             base: str) -> dict[str, str]:
    env = dict(os.environ)
    env.update(WM_HANDLE=handle, WM_WORKTREE_PATH=str(worktree),
               WM_PROJECT_ROOT=str(origin), WM_CONFIG_DIR=str(worktree),
               WM_BRANCH_NAME=handle, WM_TARGET_BRANCH=base)
    return env


def hook_command(entry) -> str:
    return " ".join(entry) if isinstance(entry, list) else entry


def run_hook(entry, cwd: Path, env: dict) -> tuple[int, float]:
    argv = entry if isinstance(entry, list) else shlex.split(entry)
    start = time.monotonic()
    proc = subprocess.run(argv, cwd=str(cwd), env=env)
    return proc.returncode, time.monotonic() - start


def add(args, cfg_path: Path | None, cwd: Path) -> int:
    origin = git.toplevel(cwd)
    cfg = config.load(cfg_path)
    base = args.base or cfg.base_branch or git.default_base(origin)
    handle = config.validate_branch(args.handle or _prompt())

    client = herdr.Herdr(session=args.session, binary=args.binary)
    worktree = None
    note = None
    records = None

    trust = bool(args.trust_repository)
    if args.dry_run:
        print(f"would create worktree for {handle} from {base}")
    elif client.reachable():
        try:
            records = client.worktree_create(origin, handle, base, trust=trust)
            worktree = records.worktree_path
        except herdr.HerdrError as exc:
            note = f"{exc.code}: {exc}"
    else:
        note = "herdr unreachable"

    if worktree is None and not args.dry_run:
        worktree = fallback_path(origin, handle)
        argv = ["git", "worktree", "add", "-b", handle, str(worktree), base]
        proc = subprocess.run(argv, cwd=str(origin), capture_output=True,
                              text=True)
        if proc.returncode != 0:
            # never borrow into a directory that is not a checkout
            if worktree.is_dir() and not any(worktree.iterdir()):
                worktree.rmdir()
            print(f"wm: git worktree add failed: "
                  f"{(proc.stderr or proc.stdout).strip()}", file=sys.stderr)
            return EXIT_FATAL
        note = note or "created without a Herdr workspace"

    target = worktree or origin
    ignored = [] if cfg.mode == "explicit" else git.ignored(
        origin, cfg.exclude)
    items = borrow.build_plan(origin, target, cfg, ignored)
    result = borrow.execute(items, dry_run=args.dry_run)
    for pattern in borrow.missing_sources(origin, cfg):
        result.warnings.append(f"borrow: no match for {pattern!r}")

    hooks: list[tuple[str, int, float]] = []
    failed = False
    if not args.dry_run:
        env = hook_env(origin, target, handle, base)
        entries = [] if not args.install else cfg.hooks.get("post_create", [])
        if not args.install and cfg.hooks.get("post_create"):
            result.warnings.append("post_create skipped (--no-install)")
        for entry in entries:
            code, seconds = run_hook(entry, target, env)
            hooks.append((hook_command(entry), code, seconds))
            failed = failed or code != 0

    name = config.agent_name(handle)
    state = None
    notes: list[str] = []
    want_agent = bool(cfg.agent) and not args.no_agent
    if want_agent and records and not args.dry_run:
        try:
            client.agent_start(name, cfg.agent, records.pane)
            state = client.agent_states().get(name)
        except herdr.HerdrError as exc:
            result.warnings.append(f"agent: {exc}")
        if args.prompt:
            try:
                client.agent_prompt(name, args.prompt)
                notes.append(f"prompt submitted to {name}; verify with "
                             f"`herdr agent get {name}`")
            except herdr.HerdrError as exc:
                result.warnings.append(f"prompt: {exc}")

    origin_dsn = db.current_database(origin, cfg)
    worktree_dsn = db.current_database(target, cfg)
    plan = db.plan(origin_dsn, cfg.name_pattern, handle)
    ctx = Context(
        handle=handle, base=base, worktree=target,
        workspace=records.workspace if records else None,
        tab=records.tab if records else None,
        pane=records.pane if records else None,
        agent=name if want_agent else None, agent_state=state,
        copied=result.copied, linked=result.linked, skipped=result.skipped,
        warnings=result.warnings, hooks=hooks, ports=cfg.ports,
        notes=notes,
        db_note=plan.note, db_lines=plan.lines, herdr_note=note,
        origin_database=origin_dsn.database if origin_dsn else None,
        worktree_database=worktree_dsn.database if worktree_dsn else None)
    print(report.render(ctx, args.json))

    if args.dry_run:
        return EXIT_OK
    return EXIT_PARTIAL if (failed or note) else EXIT_OK


def workspace_for(client: herdr.Herdr, path: Path) -> str | None:
    """Map a worktree path to its Herdr workspace id through provenance."""
    try:
        workspaces = client.workspace_list()
    except herdr.HerdrError:
        return None
    for workspace in workspaces:
        source = client.workspace_checkout_path(workspace)
        if source and source == path:
            return workspace.get("workspace_id")
    return None


def ls(args, cfg_path, cwd: Path) -> int:
    origin = git.toplevel(cwd)
    cfg = config.load(cfg_path)
    base = cfg.base_branch or git.default_base(origin)
    client = herdr.Herdr(session=args.session, binary=args.binary)
    rows = []
    for item in git.worktree_list(origin):
        dsn = db.current_database(item.path, cfg)
        ahead, behind = (0, 0)
        if item.branch and item.path.is_dir():
            try:
                ahead, behind = git.ahead_behind(origin, base, item.branch)
            except git.GitError:
                pass
        present = item.path.is_dir()
        rows.append({
            "branch": item.branch or "(detached)",
            "path": str(item.path),
            "is_main": item.is_main,
            "missing": not present,
            "dirty": len(git.is_dirty(item.path)) if present else 0,
            "ahead": ahead,
            "behind": behind,
            "database": dsn.database if dsn else None,
            "workspace": workspace_for(client, item.path),
        })
    if args.json:
        print(json.dumps({"base": base, "worktrees": rows}, indent=2))
        return EXIT_OK
    header = (f"{'BRANCH':<24}{'AHEAD':>6}{'BEHIND':>7}{'DIRTY':>6}  "
              f"{'DATABASE':<22}WORKSPACE  PATH")
    print(header)
    print("-" * len(header))
    for row in rows:
        mark = " *" if row["is_main"] else "  "
        print(f"{row['branch']:<24}{row['ahead']:>6}{row['behind']:>7}"
              f"{row['dirty']:>6}  {str(row['database'] or '-'):<22}"
              f"{str(row['workspace'] or '-'):<10}{mark}{row['path']}")
    return EXIT_OK


def sql(args, cfg_path, cwd: Path) -> int:
    origin = git.toplevel(cwd)
    cfg = config.load(cfg_path)
    handle = config.validate_branch(args.handle or git.current_branch(cwd))
    dsn = db.current_database(origin, cfg)
    plan = db.plan(dsn, cfg.name_pattern, handle)
    if plan.lines:
        print("\n".join(plan.lines))
        return EXIT_OK
    print(f"wm: {plan.note}", file=sys.stderr)
    return EXIT_FATAL


def focus(args, cfg_path, cwd: Path) -> int:
    origin = git.toplevel(cwd)
    handle = config.validate_branch(args.handle)
    client = herdr.Herdr(session=args.session, binary=args.binary)
    for item in git.worktree_list(origin):
        if item.branch == handle or config.slug(item.branch or "") == \
                config.slug(handle):
            target = workspace_for(client, item.path)
            if target:
                client.workspace_focus(target)
                print(f"focused {target}  ({item.path})")
                return EXIT_OK
            print(f"wm: no Herdr workspace recorded for {handle}",
                  file=sys.stderr)
            return EXIT_FATAL
    print(f"wm: no worktree for {handle}", file=sys.stderr)
    return EXIT_FATAL


def _prompt() -> str:
    if not sys.stdin.isatty():
        raise config.ConfigError(
            "no handle given and stdin is not a terminal; pass it explicitly: "
            "wm add feat/thing")
    answer = input("branch name for the new worktree: ").strip()
    if not answer:
        raise config.ConfigError("empty handle")
    return answer


def cleanup(client, origin: Path, cfg, worktree: Path, handle: str, base: str,
            force: bool, keep_worktree: bool = False,
            keep_branch: bool = False, trust: bool = False) -> tuple[list[str], bool]:
    """Teardown in the only safe order: hooks, checkout, prune, branch."""
    notes: list[str] = []
    failed = False
    env = hook_env(origin, worktree, handle, base)
    for entry in cfg.hooks.get("pre_remove", []):
        code, _ = run_hook(entry, worktree, env)
        if code != 0:
            notes.append(f"pre_remove failed: {hook_command(entry)} "
                         f"(exit {code}) - cleanup aborted")
            return notes, True
    if keep_worktree:
        notes.append(f"kept worktree {worktree} and branch {handle}")
        return notes, False

    workspace = workspace_for(client, worktree)
    if workspace:
        try:
            client.worktree_remove(workspace, force=force, trust=trust)
        except herdr.HerdrError as exc:
            notes.append(f"herdr worktree remove: {exc}")
    if worktree.exists():
        try:
            git.remove_worktree(origin, worktree, force=force)
        except git.GitError as exc:
            notes.append(f"git worktree remove: {exc}")
            failed = True
    git.prune(origin)

    if keep_branch:
        notes.append(f"kept branch {handle}")
        return notes, failed
    refusal = git.delete_branch(origin, handle, force=force)
    if refusal:
        ahead, _ = git.ahead_behind(origin, base, handle)
        notes.append(f"branch kept: {refusal}")
        notes.append(f"  {handle} is {ahead} commit(s) ahead of {base}; "
                     "push it, or pass --force")
        failed = True
    return notes, failed


def db_drop_note(origin, worktree, cfg) -> str:
    if not cfg.dsn_file:
        return "database: not configured in wm.toml"
    origin_dsn = db.current_database(origin, cfg)
    worktree_dsn = db.current_database(worktree, cfg)
    if worktree_dsn and origin_dsn and \
            worktree_dsn.database != origin_dsn.database:
        return "database still to drop by hand: " + db.drop_stmt(
            worktree_dsn.database)
    return "database: same as the main checkout, no drop needed"


def merge(args, cfg_path, cwd: Path) -> int:
    worktree = git.toplevel(cwd)
    origin = git.main_checkout(cwd)
    cfg = config.load(cfg_path)
    base = args.base or cfg.base_branch or git.default_base(origin)
    handle = git.current_branch(worktree)
    client = herdr.Herdr(session=args.session, binary=args.binary)

    if worktree == origin:
        print("wm: run `wm merge` from inside a worktree, not the main "
              "checkout", file=sys.stderr)
        return EXIT_FATAL
    if args.strategy not in git.STRATEGIES:
        print(f"wm: unknown strategy {args.strategy!r}", file=sys.stderr)
        return EXIT_FATAL
    blocked = git.is_dirty(worktree)
    if blocked and not args.allow_dirty:
        print("wm: worktree is dirty:\n  " + "\n  ".join(blocked),
              file=sys.stderr)
        return EXIT_FATAL
    dirty_main = git.is_dirty(origin)
    if dirty_main:
        print("wm: main checkout is dirty, refusing to merge into it:\n  "
              + "\n  ".join(dirty_main), file=sys.stderr)
        print(f"  resolve it, then: git -C {origin} status", file=sys.stderr)
        return EXIT_FATAL
    if git.current_branch(origin) != base:
        print(f"wm: main checkout is not on base branch {base} "
              f"(it is on {git.current_branch(origin)})", file=sys.stderr)
        print(f"  then: git -C {origin} switch {base}", file=sys.stderr)
        return EXIT_FATAL

    env = hook_env(origin, worktree, handle, base)
    for entry in cfg.hooks.get("pre_merge", []):
        code, _ = run_hook(entry, worktree, env)
        if code != 0:
            print(f"wm: pre_merge hook failed (exit {code}), merge aborted",
                  file=sys.stderr)
            return EXIT_FATAL

    if args.strategy == "rebase":
        code, output = git.rebase(worktree, base)
        if code != 0:
            print(output)
            print("wm: rebase conflicted and was aborted; the worktree is "
                  "unchanged", file=sys.stderr)
            return EXIT_FATAL
    code, output = git.merge(origin, handle, args.strategy)
    if output:
        print(output)
    if code != 0:
        print(f"wm: merge conflict in {origin}; resolve it there, then run "
              "`wm remove` when you are done", file=sys.stderr)
        return EXIT_FATAL
    if args.strategy == "squash":
        print(f"squash merge staged in {origin}: commit it, then `wm remove`")
        return EXIT_OK

    drop_note = db_drop_note(origin, worktree, cfg)   # read before teardown
    notes, failed = cleanup(client, origin, cfg, worktree, handle, base,
                            args.force, keep_worktree=args.keep)
    for line in notes:
        print(line)
    print(drop_note)
    return EXIT_PARTIAL if failed else EXIT_OK


def remove(args, cfg_path, cwd: Path) -> int:
    origin = git.main_checkout(cwd)
    cfg = config.load(cfg_path)
    base = args.base or cfg.base_branch or git.default_base(origin)
    client = herdr.Herdr(session=args.session, binary=args.binary)

    if args.handle:
        handle = config.validate_branch(args.handle)
        matches = [w for w in git.worktree_list(origin) if w.branch == handle]
        if not matches:
            print(f"wm: no worktree for {handle}", file=sys.stderr)
            return EXIT_FATAL
        worktree = matches[0].path
    else:
        worktree = git.toplevel(cwd)
        handle = git.current_branch(worktree)
        if worktree == origin:
            print("wm: `wm remove` runs inside the worktree it removes; pass "
                  "a handle from the main checkout instead", file=sys.stderr)
            return EXIT_FATAL

    try:
        ahead, _ = git.ahead_behind(origin, base, handle)
    except git.GitError:
        ahead = 0
    if ahead and not args.force:
        print(f"wm: {handle} has {ahead} commit(s) not in {base}. "
              "Pass --force to remove anyway.", file=sys.stderr)
        return EXIT_FATAL

    drop_note = db_drop_note(origin, worktree, cfg)   # read before teardown
    notes, failed = cleanup(client, origin, cfg, worktree, handle, base,
                            args.force, keep_branch=args.keep_branch)
    for note in notes:
        print(note)
    print(drop_note)
    print(f"removed {worktree}")
    return EXIT_PARTIAL if failed else EXIT_OK


def _worktree_context(cfg_path, cwd: Path):
    worktree = git.toplevel(cwd)
    origin = git.main_checkout(cwd)
    cfg = config.load(cfg_path)
    handle = git.current_branch(worktree)
    return origin, worktree, cfg, handle


def sync(args, cfg_path, cwd: Path) -> int:
    origin, worktree, cfg, handle = _worktree_context(cfg_path, cwd)
    ignored = [] if cfg.mode == "explicit" else git.ignored(origin, cfg.exclude)
    items = borrow.build_plan(origin, worktree, cfg, ignored)
    result = borrow.execute(items, dry_run=args.dry_run)
    for pattern in borrow.missing_sources(origin, cfg):
        result.warnings.append(f"borrow: no match for {pattern!r}")
    print(f"sync {handle}: {result.copied} copied  {result.linked} symlinked  "
          f"{len(result.skipped)} skipped")
    for name, why in result.skipped:
        print(f"  skipped {name}: {why}")
    for warning in result.warnings:
        print(f"  warning {warning}")
    return EXIT_OK


def setup(args, cfg_path, cwd: Path) -> int:
    origin, worktree, cfg, handle = _worktree_context(cfg_path, cwd)
    env = hook_env(origin, worktree, handle,
                   cfg.base_branch or git.default_base(origin))
    failed = False
    entries = cfg.hooks.get("post_create", [])
    for entry in entries:
        code, seconds = run_hook(entry, worktree, env)
        print(f"  {hook_command(entry)}   exit {code}  {seconds:.1f}s")
        failed = failed or code != 0
    if not entries:
        print("setup: no post_create hooks configured")
    return EXIT_PARTIAL if failed else EXIT_OK


def dangling_links(worktree: Path) -> list[Path]:
    out = []
    for path in Path(worktree).rglob("*"):
        if path.is_symlink() and not path.exists():
            out.append(path)
    return out


def doctor(args, cfg_path, cwd: Path) -> int:
    origin, worktree, cfg, handle = _worktree_context(cfg_path, cwd)
    problems = 0
    print(f"worktree {worktree}  branch {handle}")
    if cfg.mode == "ignored":
        missing = [rel for rel in git.ignored(origin, cfg.exclude)
                   if not (worktree / rel).exists()
                   and not (worktree / rel).is_symlink()]
        if missing:
            problems += len(missing)
            print(f"{len(missing)} ignored path(s) not borrowed; run `wm sync`")
            for rel in missing[:10]:
                print(f"  {rel}")
    for path in dangling_links(worktree):
        problems += 1
        print(f"dangling symlink {path.relative_to(worktree)} -> "
              f"{os.readlink(path)}")
    probe = cfg.dsn_file or ".env"
    if (origin / probe).exists() and not (worktree / probe).exists():
        problems += 1
        print(f"{probe}: missing in this worktree; run `wm sync`")
    client = herdr.Herdr(session=args.session, binary=args.binary)
    workspace = workspace_for(client, worktree)
    print(f"workspace {workspace or 'none (closed or created offline)'}")
    return EXIT_PARTIAL if problems else EXIT_OK


GLOBAL_DEFAULTS = {
    "config": None, "session": None, "binary": "herdr", "cwd": None,
    "json": False, "no_agent": False, "dry_run": False,
    "trust_repository": False,
}


def _add_global_flags(parser: argparse.ArgumentParser) -> None:
    """Global flags work before *and* after the subcommand. SUPPRESS defaults so
    a subcommand-level flag does not overwrite an explicit top-level one."""
    parser.add_argument("--config", default=argparse.SUPPRESS,
                        help="path to wm.toml")
    parser.add_argument("--session", default=argparse.SUPPRESS,
                        help="herdr session name")
    parser.add_argument("--binary", default=argparse.SUPPRESS,
                        help="herdr executable")
    parser.add_argument("--cwd", default=argparse.SUPPRESS,
                        help="run as if started here")
    parser.add_argument("--json", action="store_true", default=argparse.SUPPRESS,
                        help="machine-readable output")
    parser.add_argument("--no-agent", action="store_true",
                        default=argparse.SUPPRESS,
                        help="do not start an agent pane")
    parser.add_argument("--dry-run", action="store_true",
                        default=argparse.SUPPRESS)
    parser.add_argument("--trust-repository", action="store_true",
                        default=argparse.SUPPRESS)


def build_parser() -> argparse.ArgumentParser:
    shared = argparse.ArgumentParser(add_help=False)
    _add_global_flags(shared)
    top = argparse.ArgumentParser(
        prog="wm", description="git worktree + Herdr workspace lifecycle glue",
        parents=[shared])
    sub = top.add_subparsers(dest="command", required=True)

    p_add = sub.add_parser("add", parents=[shared],
                           help="create a worktree + workspace")
    p_add.add_argument("handle", nargs="?")
    p_add.add_argument("--base")
    p_add.add_argument("-p", "--prompt", help="first instruction for the agent")
    p_add.add_argument("--install", action=argparse.BooleanOptionalAction,
                       default=True)
    p_add.set_defaults(func=add)

    p_ls = sub.add_parser("ls", parents=[shared],
                           help="list worktrees for this repository")
    p_ls.set_defaults(func=ls)

    p_sql = sub.add_parser("sql", parents=[shared],
                           help="print the database SQL and exit")
    p_sql.add_argument("handle", nargs="?")
    p_sql.set_defaults(func=sql)

    p_focus = sub.add_parser("focus", parents=[shared],
                           help="focus a worktree's workspace")
    p_focus.add_argument("handle")
    p_focus.set_defaults(func=focus)

    p_merge = sub.add_parser("merge", parents=[shared],
                           help="merge into base, then clean up")
    p_merge.add_argument("--base")
    p_merge.add_argument("--strategy", default="merge",
                         choices=["merge", "rebase", "squash"])
    p_merge.add_argument("--keep", action="store_true",
                         help="merge but keep worktree, branch, and workspace")
    p_merge.add_argument("--allow-dirty", action="store_true")
    p_merge.add_argument("--force", action="store_true")
    p_merge.set_defaults(func=merge)

    p_rm = sub.add_parser("remove", parents=[shared],
                           help="clean up without merging")
    p_rm.add_argument("handle", nargs="?")
    p_rm.add_argument("--base")
    p_rm.add_argument("--force", action="store_true")
    p_rm.add_argument("--keep-branch", action="store_true")
    p_rm.set_defaults(func=remove)

    for name, func, help_text in (("sync", sync, "re-apply the borrow step"),
                                  ("setup", setup, "re-run post_create hooks"),
                                  ("doctor", doctor,
                                   "check a worktree's borrowed files")):
        parser = sub.add_parser(name, parents=[shared],
                                help=help_text)
        parser.set_defaults(func=func)
    return top


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    for key, value in GLOBAL_DEFAULTS.items():
        if not hasattr(args, key):
            setattr(args, key, value)
    cwd = Path(args.cwd).resolve() if args.cwd else Path.cwd()
    try:
        cfg_path = config.find_config(cwd, args.config)
        return args.func(args, cfg_path, cwd)
    except config.ConfigError as exc:
        print(f"wm: {exc}", file=sys.stderr)
        return EXIT_FATAL
    except (git.GitError, herdr.HerdrError) as exc:
        print(f"wm: {exc}", file=sys.stderr)
        return EXIT_FATAL
    except BrokenPipeError:
        return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
