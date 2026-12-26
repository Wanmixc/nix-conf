{ pkgs, ... }:
{
  home.packages = with pkgs; [
    bat
    eza
    ripgrep
    unzip
    zoxide
    fzf
    jq
  ];
}
