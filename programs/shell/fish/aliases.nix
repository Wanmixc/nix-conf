{
  tdf = "tdf -m 1 -f";
  pamcan = "pacman";
  gc = "git clone";
  l = "eza --icons --group-directories-first";
  ls = "eza --icons";
  clear = "printf '\\033[2J\\033[3J\\033[1;1H'";
  ll = "eza --icons --group-directories-first -T -L 1";
  l1 = "eza --icons --group-directories-first -T -L 1";
  l2 = "eza --icons --group-directories-first -T -L 2";
  cachy-nix = "home-manager switch --impure --flake .#wanmixc-cachyos-nix";
  wsl-nix = "home-manager switch --impure --flake .#wanmixc-wsl";
  vps-nix = "home-manager switch --impure --flake .#wanmixc-vps";
}
