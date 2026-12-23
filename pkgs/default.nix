final: prev: {
  neossh = final.callPackage ./neossh.nix { };
  notion-mcp-server = final.callPackage ./notion-mcp-server { };
  pi-coding-agent = final.callPackage ./pi-coding-agent { };
  tdf = final.callPackage ./tdf { tdf = prev.tdf; };
  vi-sql = final.callPackage ./vi-sql.nix { };
  zn = final.callPackage ./zn.nix { };
  wm = final.callPackage ./wm.nix { };
}
