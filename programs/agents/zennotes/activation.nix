{ pkgs, lib, secretsPath, ... }:
let
  credentials = ./mcp_credentials.py;
  python3 = "${pkgs.python3}/bin/python3";
  tokenFile = "zennote-mcp-token";
in
{
  # A malformed or missing secret must stop activation before it writes state,
  # and the message must not contain a value.
  home.activation.validateZennotesSecrets = lib.hm.dag.entryBefore [ "writeBoundary" ] ''
    ${python3} ${credentials} check ${secretsPath}
  '';

  # Shared by the Codex, Claude Code, and Pi ZenNotes activations: stage the MCP
  # token outside the Nix store, then let each client read it through a helper.
  home.activation.zennotesToken = lib.hm.dag.entryAfter [ "writeBoundary" ] ''
    ${python3} ${credentials} write-token ${secretsPath} "$HOME/.config/runtime-env/${tokenFile}"
  '';
}
