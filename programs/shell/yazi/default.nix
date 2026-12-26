{ pkgs, ... }:
{
  programs.yazi = {
    enable = true;
    enableFishIntegration = true;
    shellWrapperName = "yy";

    theme = import ./theme.nix;

    keymap = import ./keymap.nix;

    settings = (import ./openers.nix { inherit pkgs; }) // {
      mgr.show_hidden = true;
    };
  };
}
