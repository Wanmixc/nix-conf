{ pkgs, lib, secretsPath, ... }:
let
  znClient = ./zn_client.py;
  python3 = "${pkgs.python3}/bin/python3";
  # config.toml is shared with the ZenNotes desktop app and `zn`'s own settings
  # screens rewrite it, so it is seeded once and then owned by the app. Only the
  # keys below are pinned; LoadPrefs falls back to upstream defaults for the rest.
  seedConfig = builtins.toFile "zn-config.toml" ''
    # Seeded by Home Manager on the first switch. Edit it here, with :settings in
    # zn tui, or in the ZenNotes desktop app; later switches leave this file alone.
    [vim]
    enabled = true
    # Two characters that leave insert mode; "jj" presses the same finger twice.
    insert_escape = "jj"

    # Built into zn, so no theme file is needed. theme_mode picks Latte or Mocha;
    # theme_id overrides it for the in-between flavours (frappe, macchiato).
    [appearance]
    theme_family = "catppuccin"
    theme_mode = "dark"
    theme_id = "catppuccin-macchiato"
  '';
in
{
  # The CLI and TUI authenticate with the server's own ZENNOTES_AUTH_TOKEN, which
  # is a different secret from the MCP bearer token Home Manager already stages.
  # When that key is absent the switch skips the connection; a malformed server
  # URL still fails, and no message ever carries a value.
  # `zn` rewrites both of these files itself (`zn connect`, `zn vault add`,
  # `zn use`), so activation merges into them instead of linking store files.
  home.activation.zennotesZn = lib.hm.dag.entryAfter [ "linkGeneration" ] ''
    configDir="''${XDG_CONFIG_HOME:-$HOME/.config}/zennotes"
    ${pkgs.coreutils}/bin/mkdir -p "$configDir"
    if [ -L "$configDir/config.toml" ] || [ ! -f "$configDir/config.toml" ]; then
      ${pkgs.coreutils}/bin/install -m 644 ${seedConfig} "$configDir/config.toml"
    fi
    zn_status=0
    ${python3} ${znClient} check ${secretsPath} || zn_status=$?
    if [ "$zn_status" -eq 0 ]; then
      ${python3} ${znClient} connect ${secretsPath} "$configDir/workspaces.toml" "$configDir/credentials.toml" note
    elif [ "$zn_status" -ne 3 ]; then
      echo "zennotesZn: ZenNotes server settings are unusable; run 'zn connect' by hand" >&2
      exit 1
    fi
  '';

  # Upstream publishes Homebrew, Go, and raw archives, so the Fish completion is
  # generated from the binary at build time.
  home.file.".config/fish/completions/zn.fish".source = pkgs.runCommand "zn-fish-completion" { } ''
    ${pkgs.zn}/bin/zn completion fish > "$out"
  '';
}
