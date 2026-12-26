{ pkgsUnstable, ... }:
{
  # Match the host fontconfig 2.18 rather than stable mpv's 2.17.
  home.packages = [ pkgsUnstable.mpv ];

  xdg.configFile."mpv/mpv.conf".text = ''
    keep-open=yes
    vo=wlshm
    ytdl-format=bestvideo[height<=720]+bestaudio/best[height<=720]
  '';
}
