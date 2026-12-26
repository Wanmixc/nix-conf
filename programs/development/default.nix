{ pkgs, ... }:
{
  home.packages = with pkgs; [
    direnv
    shfmt
    atac
    vi-sql
    bun
    nodejs
    (python3.withPackages (pythonPackages: [ pythonPackages.mutagen ]))
  ];

  programs.direnv.enable = true;
}
