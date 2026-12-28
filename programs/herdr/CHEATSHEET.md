# herdr Cheatsheet

Terminal multiplexer. Keys below reflect **your** config in
[`programs/herdr/config.toml`](config.toml).

> **Prefix = `Alt+a`** — press it, release, then press the next key.
> Notation: `⟨p⟩ x` means "prefix, then `x`".

---

## Session

| Keys | Action |
|------|--------|
| `⟨p⟩ q` | Detach (leave session running) |
| `⟨p⟩ r` | Reload config (`~/.config/herdr/config.toml`) |
| `⟨p⟩ b` | Toggle sidebar |

## Plugins

| Keys | Action |
|------|--------|
| `⟨p⟩ p` | Herdr Plus: Projects picker |
| `⟨p⟩ x` | Quick Actions picker (`prefix+x`, commented out by default) |
| `⟨p⟩ f` | Herdr Recent Navigator |

Configured via `[[keys.command]]` in `config.toml`; Herdr Plus and Recent
Navigator are installed declaratively by
[`programs/herdr/plus.nix`](plus.nix) and
[`programs/herdr/recent-navigator.nix`](recent-navigator.nix).

## Tabs

| Keys | Action |
|------|--------|
| `⟨p⟩ c` | New tab |
| `⟨p⟩ ,` / `⟨p⟩ .` | Previous / next tab (`prefix+comma` / `prefix+period`) |
| `⟨p⟩ 1`…`9` | Switch to tab N |

## Panes — split & close

| Keys | Action |
|------|--------|
| `⟨p⟩ \|` | Split vertical (side by side) |
| `⟨p⟩ -` | Split horizontal (stacked) |
| `⟨p⟩ x` | Close pane (confirm prompt is on) |
| `⟨p⟩ z` | Zoom / un-zoom pane (fullscreen toggle) |

## Panes — focus (vim h/j/k/l)

| Keys | Action |
|------|--------|
| `⟨p⟩ h` | Focus pane left |
| `⟨p⟩ j` | Focus pane down |
| `⟨p⟩ k` | Focus pane up |
| `⟨p⟩ l` | Focus pane right |

## Panes — swap (move pane in layout)

| Keys | Action |
|------|--------|
| `⟨p⟩ H` | Swap pane left  (`prefix+shift+h`) |
| `⟨p⟩ J` | Swap pane down  (`prefix+shift+j`) |
| `⟨p⟩ K` | Swap pane up    (`prefix+shift+k`) |
| `⟨p⟩ L` | Swap pane right (`prefix+shift+l`) |

## Resize mode

| Keys | Action |
|------|--------|
| `⟨p⟩ R` | Enter resize mode (`prefix+shift+r`) |
| `h/j/k/l` | Resize in the given direction (while in mode) |
| `Esc` | Exit resize mode |

## Copy mode

| Keys | Action |
|------|--------|
| `⟨p⟩ [` | Enter copy/scrollback mode |
| `h/j/k/l` | Navigate (no prefix, while in mode) |
| `Esc` / `q` | Exit copy mode |

---

## Config reference (`programs/herdr/config.toml`)

| Setting | Value | Meaning |
|---------|-------|---------|
| `onboarding` | `false` | Skip first-run wizard |
| `update.version_check` | `false` | No update checks |
| `terminal.shell_mode` | `"auto"` | Auto-detect shell |
| `terminal.new_cwd` | `"follow"` | New panes/tabs open in current pane's cwd |
| `theme.name` | `"catppuccin"` | Catppuccin (dark) theme |
| `ui.mouse_capture` | `true` | Mouse selects/focuses panes |
| `ui.pane_borders` | `true` | Draw pane borders |
| `ui.pane_gaps` | `true` | Add gaps between panes |
| `ui.confirm_close` | `true` | Ask before closing a pane |
| `ui.prompt_new_tab_name` | `false` | Don't prompt for tab name |
| `ui.toast.delivery` | `"herdr"` | Show notifications inside Herdr |
| `ui.toast.delay_seconds` | `1` | Delay agent-finished/needs-input toasts |
| `ui.toast.herdr.position` | `"bottom-right"` | Toast position |
| `experimental.kitty_graphics` | `true` | Render Kitty graphics in compatible terminals |

Edit keys in `programs/herdr/config.toml` → rebuild home-manager → `⟨p⟩ r` to reload.

## Worktrees (`wm`)

One Herdr workspace per task, with gitignored files borrowed on create. The tool
lives in [`../wm/README.md`](../wm/README.md); per-repo behaviour lives in that
repo's `wm.toml`. `wm` never edits a database or a port - it prints both as manual
steps.

| Command | Does |
|---------|------|
| `wm add feat/thing` | branch + worktree + linked workspace + borrow + hooks + agent pane |
| `wm ls` | worktrees, ahead/behind, dirty count, database, workspace id |
| `wm merge` | merge into base in the main checkout, then clean everything up |
| `wm remove --force` | clean up without merging |
| `wm sql feat/thing` | print the `CREATE DATABASE` / `DROP DATABASE` text |
| `wm focus feat/thing` | focus its workspace |
| `wm sync` / `wm setup` / `wm doctor` | re-borrow, re-run hooks, self-check |
