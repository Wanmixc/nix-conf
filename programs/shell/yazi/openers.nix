{ pkgs }:
{
  opener = {
    sxiv = [
      { run = "sxiv %s1"; orphan = true; desc = "Open with sxiv"; }
    ];
    rmpc = [
      {
        run = "${pkgs.python3.withPackages (ps: [ ps.python-mpd2 ])}/bin/python3 ${./yazi-music.py} %s1";
        block = true;
        desc = "Play with rmpc";
      }
    ];
    mpv = [
      { run = "mpv %s1"; orphan = true; desc = "Play with mpv"; }
    ];
    doxx = [
      { run = ''doxx %s1''; block = true; desc = "Open with doxx"; }
    ];
    tdf = [
      { run = ''tdf -m 1 -f %s1''; block = true; desc = "Open with tdf"; }
    ];
    edit = [
      {
        run = ''nvim "$@"'';
        block = true;
        orphan = false;
        desc = "Edit with Neovim";
      }
    ];
  };

  open = {
    rules = [
      { url = "*.docx"; use = "doxx"; }
      { url = "*.pdf"; use = "tdf"; }
      { mime = "image/*"; use = "sxiv"; }
      { mime = "audio/*"; use = "rmpc"; }
      { mime = "video/*"; use = "mpv"; }
      { mime = "text/*"; use = "edit"; }
      { mime = "application/json"; use = "edit"; }
      { mime = "application/x-yaml"; use = "edit"; }
      { mime = "application/xml"; use = "edit"; }
      { mime = "*/javascript"; use = "edit"; }
      { mime = "*/typescript"; use = "edit"; }
      { mime = "*/x-python"; use = "edit"; }
      { mime = "*/x-shellscript"; use = "edit"; }
    ];
  };
}
