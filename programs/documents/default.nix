{ pkgs, ... }:
{
  home.packages = with pkgs; [
    doxx
    tdf
  ];
}
