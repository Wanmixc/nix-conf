{ pkgs, lib, secretsPath, ... }:
let
  claudeCodePkg = pkgs.claude-code.overrideAttrs (oldAttrs: {
    version = "2.1.355";

    src = pkgs.fetchurl {
      url = "https://storage.googleapis.com/claude-code-dist-86c565f3-f756-42ad-8dfa-d59b1c096819/claude-code-releases/2.1.355/linux-x64/claude";
      sha256 = "sha256-dMVTjd29usxwH1WtqbSfWyh5CSlnj87+fi4MAzHkjrI=";
    };

    # This pinned artifact is already uncompressed; keep the upstream wrapper
    # and checks while replacing its zstd extraction with a direct install.
    installPhase = lib.replaceStrings
      [ "unzstd -q $src -o $out/bin/claude" ]
      [ "install -m755 $src $out/bin/claude" ]
      oldAttrs.installPhase;
  });

  notionMcpWrapper = import ./notion/notion-mcp-wrapper.nix { inherit pkgs secretsPath; };
  zennotesHelpers = import ./zennotes/header-helper.nix { inherit pkgs; };
  zennotesCredentials = ./zennotes/mcp_credentials.py;
  zennotesJsonMcp = ./zennotes/reconcile_json_mcp.py;
in
{
  home.packages = [ claudeCodePkg ];

  home.file.".claude/CLAUDE.md" = {
    source = ./AGENTS.md;
    force = true;
  };
  # Superpowers skills come from the Claude Code plugin, so only shared extras here.
  home.file.".claude/skills/commit-message-id" = {
    source = ./skills/commit-message-id;
    recursive = true;
  };
  home.file.".claude/skills/teach" = {
    source = ./skills/teach;
    recursive = true;
  };
  home.file.".claude/skills/herdr" = {
    source = ./skills/herdr;
    recursive = true;
  };
  home.file.".claude/skills/herdr-worktree" = {
    source = ./skills/herdr-worktree;
    recursive = true;
  };
  home.file.".claude/skills/reverse-engineer-anything" = {
    source = ./skills/reverse-engineer-anything;
    recursive = true;
  };

  home.activation.validateClaudeNotionToken = lib.hm.dag.entryBefore [ "writeBoundary" ] ''
    ${pkgs.python3}/bin/python3 ${./notion/notion_token.py} check ${secretsPath}
  '';

  home.activation.claudeNotion = lib.hm.dag.entryAfter [ "writeBoundary" ] ''
    token_file="$HOME/.config/runtime-env/notion-token"
    config_file="$HOME/.claude.json"
    command="${notionMcpWrapper}/bin/notion-mcp-server"

    ${pkgs.python3}/bin/python3 ${./notion/notion_token.py} write ${secretsPath} "$token_file"

    current="$(${pkgs.jq}/bin/jq -r '.mcpServers["notion-api"].command // empty' "$config_file" 2>/dev/null || true)"
    if [ "$current" != "$command" ]; then
      ${claudeCodePkg}/bin/claude mcp remove --scope user notion-api >/dev/null 2>&1 || true
      ${claudeCodePkg}/bin/claude mcp add --scope user notion-api -- "$command"
    fi
  '';

  # User-scope ZenNotes entry: `type`/`url` plus a helper command, so the token
  # stays in the mode-600 runtime file that activation writes.
  home.activation.claudeZennotes = lib.hm.dag.entryAfter [ "claudeNotion" ] ''
    zennotes_endpoint="$(${pkgs.python3}/bin/python3 ${zennotesCredentials} endpoint ${secretsPath})"
    zennotes_entry="$(${pkgs.jq}/bin/jq -cn --arg url "$zennotes_endpoint" \
      --arg helper "${zennotesHelpers.json}/bin/zennotes-mcp-headers-json" \
      '{type: "http", url: $url, headersHelper: $helper}')"
    ${pkgs.python3}/bin/python3 ${zennotesJsonMcp} reconcile "$HOME/.claude.json" zennotes "$zennotes_entry"
  '';

}
