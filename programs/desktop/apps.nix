{ pkgs, ... }:
{
  imports = [ ./chrome-devtools.nix ];

  home.packages = with pkgs; [
    microsoft-edge
    nerd-fonts.jetbrains-mono
    sxiv
  ];

  xdg.desktopEntries.zen-browser-private = {
    name = "Zen Browser (Private)";
    exec = "zen-browser --private-window";
    icon = "zen-browser";
  };
}
