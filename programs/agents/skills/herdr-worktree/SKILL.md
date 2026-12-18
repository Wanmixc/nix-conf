---
name: herdr-worktree
description: Use when working on more than one task at a time in one repository with Herdr, when asked for a worktree or a parallel branch, or when a task needs an isolated checkout, its own dev server, or its own database. Wraps the `wm` command. Requires HERDR_ENV=1 for workspace creation.
---

# Herdr worktrees with wm

`wm` is the lifecycle layer over `herdr worktree create`. One task is one
worktree, one Herdr workspace, and one agent pane. Herdr already makes the branch,
the checkout, and a grouped workspace; `wm` adds the gitignored files a project
needs to run, the hooks, and teardown that also deletes the branch.

Start by confirming the environment, then read the project's `wm.toml`:

    test "${HERDR_ENV:-}" = 1
    wm ls

Create a task with an explicit branch name. The report's `! manual` block is part
of the contract: read it, and tell your human partner which lines still need a
human.

    wm add feat/thing

## Rules

- Ports and databases are yours to change, never `wm`'s. It prints the steps and
  touches nothing. Change the backend port with
  `dotnet run --project backend --urls http://localhost:5003`, not by editing
  `backend/Properties/launchSettings.json`: that file is tracked, so editing it
  leaves the worktree permanently dirty and `wm merge` will refuse it.
- Before creating an EF migration, confirm this worktree has its own database.
  `wm ls` shows each worktree's `Database=` value; if it matches the main checkout,
  run `wm sql`, create the database, and point the worktree's own `.env` at it
  first. A backend that migrates on startup mutates a shared database silently,
  and two agents on one schema produce phantom bugs.
- Never symlink `node_modules` or copy `.next`. pnpm hard-links a shared store, so
  a fresh install costs almost no disk and no network, while a shared
  `node_modules` breaks the other checkout's dev server (`.modules.yaml` and the
  lockfile reconciliation are per-project).
- `.env` in a worktree is always a copy, so editing it cannot move the main
  checkout. Do not add it to a symlink list.
- Run project commands through the dev shell: `pnpm`, `psql`, and `dotnet` exist
  only inside `direnv exec .` in these repositories.
- Config resolves from the tree you run in. If you edit `wm.toml`, do it in the
  same tree, or commit it first, then `wm sync`.
- Repair instead of re-creating: `wm sync` re-applies the borrow step, `wm setup`
  re-runs `post_create` hooks, `wm doctor` reports dangling symlinks and missing
  local config.
- Confirm an agent pane is ready with `herdr agent get <name>`; a submitted prompt
  is not proof a turn started.
- Finish with `wm merge` from inside the worktree. It refuses a dirty worktree and
  refuses when the main checkout is dirty or not on the base branch. Report what it
  printed instead of assuming success. Use `wm remove` for the PR flow.
- Never pass `--group` to `herdr workspace close`, and never run
  `herdr server stop`.

## When not to use it

Single-task work in the main checkout, or any repository without a `wm.toml` and a
git remote you trust: create the branch normally. `wm` earns its keep only when two
or more checkouts run at once.
