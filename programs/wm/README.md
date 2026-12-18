# wm - git worktree + Herdr workspace lifecycle glue

`wm` turns `herdr worktree create` into a runnable parallel-dev environment: it
creates the branch, checkout, and grouped Herdr workspace, copies or symlinks the
gitignored files the project needs, runs the project's setup hooks, starts an agent
pane, and on teardown removes the checkout **and** the branch, which Herdr never
does.

Design: `docs/superpowers/specs/2026-12-15-wm-herdr-worktree-design.md`
Plan: `docs/superpowers/plans/2026-12-15-wm.md`

## What it refuses to do

- It never touches a database. It prints `CREATE DATABASE` / `DROP DATABASE` text;
  you run it.
- It never rewrites ports. It prints which files hold them and the caveat that
  matters.
- It never prints file contents, and never emits `Password=` from a DSN.
- It never passes `--focus`, never closes a workspace group, never implies
  `--trust-repository`, and never stashes or switches branches in your main
  checkout.
- It holds no state. Worktrees, workspace ids, and database names are re-derived
  from `git`, the filesystem, and the Herdr server on every call.

## Install

`pkgs/wm.nix` builds it and runs the test suite in `checkPhase`;
`profiles/common.nix` adds `programs/wm` so all three hosts get `wm` on PATH.

```bash
nix build .#packages.x86_64-linux.wm
result/bin/wm --help
```

It needs `herdr` on PATH at runtime (from the `herdr` flake input), plus `git` and
`direnv`, which the wrapper supplies.

## Commands

| Command | Does |
|---|---|
| `wm add [handle]` | branch + worktree + linked workspace + borrow + hooks + agent pane, then the report |
| `wm ls [--json]` | worktrees with ahead/behind, dirty count, database, workspace id |
| `wm merge` | merge into base **in the main checkout**, then clean up everything |
| `wm remove [handle]` | clean up without merging (`--force`, `--keep-branch`) |
| `wm sql [handle]` | print only the database SQL block |
| `wm focus <handle>` | focus that worktree's workspace |
| `wm sync` | re-apply the borrow step (files added after create) |
| `wm setup` | re-run `post_create` hooks |
| `wm doctor` | dangling symlinks, unborrowed paths, missing local config, workspace |

Global flags `--session NAME`, `--json`, `--cwd`, `--binary`, `--no-agent`,
`--dry-run`, `--config` work before or after the subcommand. Exit codes: `0` ok,
`1` fatal user error, `2` partial (a hook failed or a step was skipped).

## `wm.toml`

One file per repository, committed to it. Structure only - secrets stay in the
gitignored files it names. Every key is optional; unknown keys are a hard error.

```toml
[project]
base_branch = "main"        # merge target and default --base
agent       = "codex"       # herdr agent kind; omit for a shell-only worktree

[borrow]
mode    = "ignored"         # "ignored" (from git) | "explicit" (your globs)
as      = "symlink"         # how the ignored set is brought in
copy    = []                # promoted to real copies
symlink = []                # used only by mode = "explicit"
exclude = []                # added to the built-in exclude list

[hooks]
post_create = ["direnv exec . pnpm --dir frontend install --frozen-lockfile"]
pre_merge   = []
pre_remove  = []

[database]
dsn_file     = ".env"
dsn_key      = "ConnectionStrings__DefaultConnection"
name_pattern = "mybudget__{dbhandle}"

[[ports]]
file = "backend"
hint = "--urls http://localhost:5002 -> pick a free port"
```

Defaults: `mode = "ignored"`, `as = "symlink"`, no agent, no database block (then
the SQL section says `not configured`).

Placeholders: `{handle}` is the branch with `/` replaced by `-` (the path slug),
`{dbhandle}` the same with `_` (a database identifier). A handle must match
`^[A-Za-z0-9][A-Za-z0-9._/-]*$`, because it reaches paths, argv, and SQL text.

Hook entries are either a string (split with `shlex`, no shell) or an argv array;
`&&` needs `["sh", "-c", "a && b"]`. Hooks run with the worktree as cwd and get
`WM_HANDLE`, `WM_WORKTREE_PATH`, `WM_PROJECT_ROOT`, `WM_CONFIG_DIR`,
`WM_BRANCH_NAME`, `WM_TARGET_BRANCH`.

## How borrowing decides

Built-in excludes keep the ignored set usable: `node_modules`, `.next`, `.direnv`,
`bin`, `obj`, `target`, `dist`, `.venv`, `.superpowers`, `*.tsbuildinfo`, `*.pyc`,
and anything under `.git`. In `my-budget` that turns 47,016 ignored paths into 635.

Everything in the ignored set is symlinked **except** the must-copy list, which is
always copied whether or not you configure it: `.env`, `.env.*` (except
`.env.example`), `appsettings*.json`, `*.local.json`, and whatever `dsn_file` names.
The reason is one failure: a symlinked `.env` means the first act in a worktree -
pointing it at its own database - rewrites the main checkout's `.env` and moves
every other worktree with it.

Symlink targets are absolute, so moving or deleting the origin checkout orphans
them; `wm doctor` finds the dangling ones.

Why not share `node_modules` or `.next`: pnpm's store hard-links package files
(measured `nlink` 3..13 in `my-budget`, same ext4 fs), so a second install costs
almost no bytes, while a shared `node_modules` gets reconciled against whichever
lockfile ran last and breaks the other checkout's dev server. `.next` is 335M of
cache keyed to absolute source paths, so copying it buys nothing.

## Herdr requirement

Inside a Herdr pane (`HERDR_ENV=1`) `wm add` creates the grouped workspace and the
agent pane. With no reachable server it still creates the checkout, at
`<repo-parent>/<repo-name>__worktrees/<slug>`, and prints
`herdr worktree open --branch <handle>` to attach later; the report then shows
`herdr skipped - ...` and the exit code is `2`.

For tests and agents, use a named session so nobody's live session is touched:

```bash
herdr --session wm-test server &      # headless
herdr session stop wm-test && herdr session delete wm-test
```

## Tests

```bash
# unit + fake-herdr integration, no server needed
PYTHONPATH=programs/wm/src python3 -m unittest discover -s programs/wm/tests -t programs/wm

# real Herdr end-to-end (requires a running named session and HERDR_ENV=1)
nix build .#packages.x86_64-linux.wm
WM_BIN=$PWD/result/bin/wm bash programs/wm/tests/live.sh
```

`live.sh` builds a throwaway repo, runs add, asserts `.env` is a regular file and
`docs/a.md` a symlink, that `node_modules` was not borrowed and the origin `.env`
is byte-identical, that a workspace appeared, then removes everything.

## Known limits

- One repository per `wm.toml`; no nested monorepo configs yet.
- Linux and macOS via Nix; Windows untested.
- The SQL text is Postgres. `IntegrationPKBAPI` (SQL Server) gets the reminder but
  needs its own backup/restore statements.
- `merge --strategy rebase` rebases the worktree onto base then fast-forwards the
  main checkout; it aborts the rebase on conflict and leaves the worktree intact.
- `wm` does not start dev servers. Pane layouts come from Herdr or from
  `herdr-plus` project templates.
