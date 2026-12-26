{ pkgs, ... }:
{
  imports = [
    ../profiles/common.nix
    ../profiles/development.nix
    ../profiles/agents.nix
  ];

  home.packages = [ pkgs.noto-fonts-color-emoji ];
}
