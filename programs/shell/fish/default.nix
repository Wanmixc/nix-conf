{ ... }:
{
  programs.fish = {
    enable = true;

    interactiveShellInit = ''
      fish_add_path /nix/var/nix/profiles/default/bin
      fish_add_path ~/.nix-profile/bin
      fish_add_path ~/.local/state/nix/profiles/profile/bin

      set fish_cursor_default block
      set fish_cursor_insert line
      set fish_cursor_replace_one underscore
      set fish_cursor_visual block

      fish_vi_key_bindings
      set fish_greeting

      starship init fish | source
      if test -f ~/.local/state/quickshell/user/generated/terminal/sequences.txt
        cat ~/.local/state/quickshell/user/generated/terminal/sequences.txt
      end

      zoxide init fish | source
      direnv hook fish | source

      fastfetch
    '';

    shellAliases = import ./aliases.nix;

    shellAbbrs = {
      wc = "wan-copy";
      wp = "wan-paste";
    };

    functions = import ./functions.nix;
  };
}
