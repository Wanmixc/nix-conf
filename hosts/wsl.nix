{ pkgs, ... }:
{
  imports = [
    ../profiles/common.nix
    ../programs/agents/codex
    ../programs/agents/claude-code.nix
    ../programs/agents/pi
  ];

  home.packages = [ pkgs.noto-fonts-color-emoji ];
}
