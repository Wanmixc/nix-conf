{ pkgs, ... }:
{
  # Git worktree + Herdr workspace lifecycle glue.
  # Design: docs/superpowers/specs/2026-12-15-wm-herdr-worktree-design.md
  home.packages = [ pkgs.wm ];
}
