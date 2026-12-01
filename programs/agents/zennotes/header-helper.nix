{ pkgs }:
let
  python3 = "${pkgs.python3}/bin/python3";
  credentials = ./mcp_credentials.py;
  # Same runtime-secret location as the Notion token: activation stages the file
  # with mode 600 and only the connecting client reads it.
  token_file = ''token_file="$HOME/.config/runtime-env/zennote-mcp-token"'';
in
{
  # Codex `http_headers_helper` and Claude Code `headersHelper` want a JSON
  # object of header names and values on stdout.
  json = pkgs.writeShellScriptBin "zennotes-mcp-headers-json" ''
    set -euo pipefail
    ${token_file}
    exec ${python3} ${credentials} headers-json "$token_file"
  '';

  # Pi expands a whole header value from a command, so it needs the raw value.
  bearer = pkgs.writeShellScriptBin "zennotes-mcp-bearer-header" ''
    set -euo pipefail
    ${token_file}
    exec ${python3} ${credentials} bearer-header "$token_file"
  '';
}
