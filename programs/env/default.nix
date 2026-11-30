{ ... }:
{
  imports = [
    ./github.nix
    ./xkiro.nix
    ./tokenharbor.nix
    ./paste.nix
  ];

  home.sessionVariables = {
    EDITOR = "nvim";
  };

  programs.fish.shellInit = ''
    if test -f "$HOME/.config/runtime-env/paste.fish"
      source "$HOME/.config/runtime-env/paste.fish"
    end

    if test -f "$HOME/.config/runtime-env/gh.fish"
      source "$HOME/.config/runtime-env/gh.fish"
    end

    if test -f "$HOME/.config/runtime-env/xkiro.fish"
      source "$HOME/.config/runtime-env/xkiro.fish"
    end

    if test -f "$HOME/.config/runtime-env/tokenharbor.fish"
      source "$HOME/.config/runtime-env/tokenharbor.fish"
    end
  '';
}
