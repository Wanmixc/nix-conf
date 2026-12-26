{ pkgs, ... }:
{
  home.packages = with pkgs; [
    bubblewrap
    speedtest-cli
    croc
    neossh
    btop
    oxker
    zn
  ];
}
