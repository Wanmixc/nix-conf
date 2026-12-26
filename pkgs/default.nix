final: prev: {
  neossh = final.callPackage ./neossh { };
  notion-mcp-server = final.callPackage ./notion-mcp-server { };
  pi-coding-agent = final.callPackage ./pi-coding-agent { };
  tdf = final.callPackage ./tdf { tdf = prev.tdf; };
  vi-sql = final.callPackage ./vi-sql { };
  zn = final.callPackage ./zn { };
  wm = final.callPackage ./wm.nix { };
}
