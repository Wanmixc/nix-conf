{ pkgs, lib, config, hostName, secretsPath, ... }:
let
  piDir = ".pi/agent";

  # Chrome DevTools MCP drives a real browser. Only the desktop profile installs
  # Microsoft Edge, so expose the server only on hosts where that binary exists.
  hasEdge = builtins.elem pkgs.microsoft-edge config.home.packages;

  settings = {
    theme = "dark";
    quietStartup = true;
    enableInstallTelemetry = false;
    collapseChangelog = true;
    # Regular (main-screen) mode keeps the transcript in the terminal scrollback
    # so Herdr copy mode (prefix+[) can scroll it line by line. Fullscreen mode
    # draws on the alt screen, which Herdr cannot scroll.
    tuiMode = "regular";
    defaultProvider = "9router";
    defaultModel = "combo-qwen3.8-flash";
    defaultThinkingLevel = "xhigh";
    # Home Manager installs these packages. Local sources prevent Pi from
    # starting a competing npm install while activation is replacing them.
    # MCP is built into Pi since 1.0.0 (see ~/.pi/agent/mcp.json), so the former
    # pi-mcp-adapter package is intentionally absent: it replaces built-in MCP.
    packages = [
      "~/.pi/agent/npm/node_modules/pi-web-access"
      "~/.pi/agent/npm/node_modules/@gotgenes/pi-permission-system"
      "~/.pi/agent/npm/node_modules/pi-zentui"
      "~/.pi/agent/npm/node_modules/pi-modelbench"
    ];
  };

  # Pi resolves these keys at request time from the decrypted SOPS runtime file.
  # Environment variables only reach shells started after `home-manager switch`,
  # so long-lived parents such as the Herdr server kept providers added by a
  # later activation hidden from /model.
  secretsKey = name:
    "!${pkgs.jq}/bin/jq -r --arg k ${name} '.[$k] // empty' ${secretsPath}";

  models = {
    providers = {
      xkiro = {
        baseUrl = "https://api.xkiro.com/v1";
        api = "openai-completions";
        apiKey = secretsKey "xkiro_api_key";
        models = [
          {
            id = "qwen/qwen3.8-max:free";
            name = "qwen/qwen3.8-max:free";
          }
        ];
      };

      tokenharbor = {
        baseUrl = "https://tokenharbor.ai/v1";
        api = "openai-completions";
        apiKey = secretsKey "tokenharbor_api_key";
        models = [
          {
            id = "deepseek-v4.1-flash:free";
            name = "deepseek-v4.1-flash:free";
          }
        ];
      };

      "9router" = {
        baseUrl = "https://9router.wanmixc.dev/v1";
        api = "openai-completions";
        apiKey = secretsKey "9router_api_key";
        models = [
          {
            id = "combo-deepseek";
            name = "combo-deepseek";
          }
          {
            id = "combo-gpt6-luna";
            name = "combo-gpt6-luna";
          }
          {
            id = "combo-qwen3.8-flash";
            name = "combo-qwen3.8-flash";
            contextWindow = 1000000;
          }
          {
            id = "combo-haiku5.5";
            name = "combo-haiku5.5";
          }
        ];
      };
    };
  };

  permissionConfig = builtins.fromJSON (builtins.readFile ./permission-config.json);

  # Shared with Codex and Claude Code: same secrets key, token file, and wrapper.
  notionMcpWrapper = import ../notion/notion-mcp-wrapper.nix { inherit pkgs secretsPath; };
  # Shared with Codex and Pi: header helpers and the JSON mcpServers merge.
  zennotesHelpers = import ../zennotes/header-helper.nix { inherit pkgs; };
  zennotesCredentials = ../zennotes/mcp_credentials.py;
  zennotesJsonMcp = ../zennotes/reconcile_json_mcp.py;
  # Built-in MCP reads user-level servers from ~/.pi/agent/mcp.json, using the
  # same mcpServers shape as other MCP clients.
  mcpConfig = {
    mcpServers = {
      notion-api = {
        command = "${notionMcpWrapper}/bin/notion-mcp-server";
      };
    } // lib.optionalAttrs (hostName == "cachyos-nix") {
      pencil = {
        command = "/home/wanmixc/.local/opt/pen/resources/app.asar.unpacked/out/mcp-server-linux-x64";
        args = [ "--app" "desktop" "--agent" "piAgent" ];
      };
    } // lib.optionalAttrs (hostName == "wsl") {
      pencil = {
        command = "/mnt/c/Users/itd18/AppData/Local/Programs/Pen/resources/app.asar.unpacked/out/mcp-server-windows-x64.exe";
        args = [ "--app" "desktop" "--agent" "codexCLI" ];
      };
      playwright = {
        command = "${pkgs.nodejs}/bin/npx";
        # --isolated: keep each server's browser profile in memory. Without it the
        # profile directory is derived from the client cwd, so agents started in the
        # same repository fight over one locked Edge profile.
        args = [ "-y" "@playwright/mcp@latest" "--browser" "msedge" "--isolated" ];
        env = {
          PLAYWRIGHT_MCP_EXECUTABLE_PATH = "${pkgs.microsoft-edge}/bin/microsoft-edge";
          PLAYWRIGHT_MCP_HEADLESS = "false";
          DISPLAY = ":0";
          WAYLAND_DISPLAY = "wayland-0";
          XDG_RUNTIME_DIR = "/mnt/wslg/runtime-dir";
        };
      };
    } // lib.optionalAttrs hasEdge {
      chrome-devtools = {
        command = "${pkgs.nodejs}/bin/npx";
        args = [
          "-y"
          "chrome-devtools-mcp@latest"
          "--executablePath"
          "${pkgs.microsoft-edge}/bin/microsoft-edge"
        ];
      };
    };
  };
in
{
  home.file.".pi/agent/AGENTS.md".source = ../AGENTS.md;
  home.file.".pi/agent/extensions/pi-permission-system/config.json".text = builtins.toJSON permissionConfig;
  # Include reference documents, prompts, and scripts alongside each SKILL.md.
  home.file.".pi/agent/skills" = {
    source = ../skills/superpowers;
    recursive = true;
  };
  home.file.".pi/agent/skills/commit-message-id" = {
    source = ../skills/commit-message-id;
    recursive = true;
  };
  home.file.".pi/agent/skills/teach" = {
    source = ../skills/teach;
    recursive = true;
  };
  home.file.".pi/agent/skills/herdr/SKILL.md".source = ../skills/herdr/SKILL.md;
  home.file.".pi/agent/skills/herdr-worktree/SKILL.md".source =
    ../skills/herdr-worktree/SKILL.md;
  home.file.".pi/agent/skills/reverse-engineer-anything" = {
    source = ../skills/reverse-engineer-anything;
    recursive = true;
  };

  home.file."${piDir}/settings.json".text = builtins.toJSON settings;
  home.file."${piDir}/zentui.json".text = builtins.toJSON {
    components.footer.styles.starship = {
      format = "$os $username $cwd($sep$session_name)( on $git_branch)($git_status)( via $runtime)$fill($context)($sep$tokens)($sep$time $date)";
      segments.cost = false;
    };
  };
  home.file."${piDir}/keybindings.json".text = builtins.toJSON {
    # Use Tab for queued follow-up messages while Pi is working. Pi's patched
    # editor gives autocomplete priority when a completion menu is visible.
    "app.message.followUp" = "tab";
  };
  home.file."${piDir}/models.json".text = builtins.toJSON models;
  # `force` relinks the store file on every switch, so the activation below can
  # merge the runtime ZenNotes entry into the linked result.
  home.file."${piDir}/mcp.json" = {
    force = true;
    text = builtins.toJSON mcpConfig;
  };

  # A Pi header value that starts with `!` is run as a shell command and its
  # trimmed stdout becomes the header, so the token stays in the mode-600
  # runtime file instead of this generated config.
  home.activation.piZennotes = lib.hm.dag.entryAfter [ "linkGeneration" ] ''
    zennotes_endpoint="$(${pkgs.python3}/bin/python3 ${zennotesCredentials} endpoint ${secretsPath})"
    zennotes_entry="$(${pkgs.jq}/bin/jq -cn --arg url "$zennotes_endpoint" \
      --arg auth "!${zennotesHelpers.bearer}/bin/zennotes-mcp-bearer-header" \
      '{type: "http", url: $url, headers: {Authorization: $auth}}')"
    ${pkgs.python3}/bin/python3 ${zennotesJsonMcp} reconcile "$HOME/${piDir}/mcp.json" zennotes "$zennotes_entry"
  '';
}
