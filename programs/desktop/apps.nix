{ pkgs, ... }:
let
  test-os = pkgs.writeShellApplication {
    name = "test-os";
    runtimeInputs = [ pkgs.qemu ];
    text = builtins.readFile ./test-os.sh;
  };
in
{
  imports = [ ./chrome-devtools.nix ];

  home.packages = with pkgs; [
    microsoft-edge
    nerd-fonts.jetbrains-mono
    qemu
    libvirt
    virt-manager
    test-os
    sxiv
  ];

  xdg.desktopEntries.zen-browser-private = {
    name = "Zen Browser (Private)";
    exec = "zen-browser --private-window";
    icon = "zen-browser";
  };
}
