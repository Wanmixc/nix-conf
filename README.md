# Home Manager

Personal multi-machine [Home Manager](https://nix-community.github.io/home-manager/) configuration for:

- `cachyos-nix`
- `wsl`
- `vps`

`programs/` groups modules by area (`shell/`, `herdr/`, `agents/`, `media/`, `desktop/`). A module with supporting files is a directory with `default.nix`; a single-file module is a plain `.nix` file. Hosts compose modules through `profiles/`, and locally built packages live in `pkgs/` and are added to `pkgs` through an overlay.

## Host Targets

Available Home Manager flake targets:

- `wanmixc-cachyos-nix`
- `wanmixc-wsl`
- `wanmixc-vps`

## Rules

AI tool policy:

- `cachyos-nix` -> `codex`, `claude-code`, `ollama`, `pi-coding-agent`
- `wsl` -> `codex`, `claude-code`, `pi-coding-agent`
- `vps` -> `pi-coding-agent`
- Claude Code is split into `programs/agents/claude-code/default.nix` so it can be imported only on selected machines.

Neovim policy:

- one shared Neovim config
- source of truth is the `programs/development/nvim/` folder in this repo

## Repository Structure

- `hosts/` selects profiles and machine-specific settings.
- `profiles/` groups imports by capability. See the host matrix below.
- `pkgs/default.nix` registers custom packages and overrides, including the
  page-turn patch in `pkgs/tdf/`.
- `programs/development/` contains the development toolchain, Git, GitUI,
  Neovim and vi-sql. The `programs/nvim/CHEATSHEET.md` link keeps older Herdr shortcuts working.
- `programs/shell/` contains shell tools, Starship and Fastfetch. Fish aliases
  and functions live in `fish/`. Yazi's keymap, theme, openers and MPD helper
  live in `yazi/`.
- `programs/documents/` installs doxx and tdf. `programs/system/` holds shared
  system and network utilities.
- `programs/desktop/` contains XDG settings and graphical applications.
  `programs/media/` contains mpv, MPD and rmpc.
- `programs/agents/` contains agent modules and shared instructions, skills,
  Notion and ZenNotes helpers.
- `programs/env/` generates runtime environment files. `programs/herdr/`
  and `programs/wm/` configure the workspace tools.

## Secrets

All three hosts read common credentials from `secrets/shared.enc.json`.
Keep `github_token` only in the corresponding host file:

| Target | GitHub credentials |
| --- | --- |
| CachyOS | `secrets/cachyos-nix.enc.json` |
| WSL | `secrets/wsl.enc.json` |
| VPS | `secrets/vps.enc.json` |

Edit the host file with `sops edit secrets/wsl.enc.json` (replace wsl as needed).
Set `github_token` to a string and switch that host. An empty string disables
the managed credential. There is no fallback to the shared file. Start a new
shell to discard any old GH_TOKEN environment variable.

Only the encrypted files and public recipients in `.sops.yaml` belong in Git.
Keep a secure offline backup of your private age key outside the repository.
Losing all authorized keys means losing the ability to decrypt the file.
Each recipient can decrypt every value in the files it is authorized for.

### Edit and apply

From the repository root on an enrolled host, run:

```sh
sops edit secrets/shared.enc.json
home-manager switch --impure --flake .#wanmixc-cachyos-nix
```

Use the corresponding target on WSL or VPS. Use an editor with swap and
backups disabled for secrets. Sync the encrypted changes to each host and
switch there too. Restart Fish and any clients that cached credentials.

### Enroll WSL or VPS

Each host needs its own age key and a running systemd user session.
On the new host, check `systemctl --user status` and run:

```sh
mkdir -p ~/.config/sops/age
chmod 700 ~/.config/sops/age
nix shell nixpkgs#age -c age-keygen -o ~/.config/sops/age/keys.txt
nix shell nixpkgs#age -c age-keygen -y ~/.config/sops/age/keys.txt
```

If a key exists, skip generation. Send only the public `age1...` value to
the enrolled machine and verify it with the host owner. On that machine
append the new public key to the `age:` values for shared and that host
only in `.sops.yaml`, using a comma separator. Keep the original CachyOS
admin recipient. Do not copy the admin private key. Example for WSL
(substitute vps on the VPS):

```sh
sops updatekeys secrets/shared.enc.json
sops updatekeys secrets/wsl.enc.json
sops decrypt secrets/shared.enc.json >/dev/null
```

Sync the configuration including the updated recipient rules and encrypted files to the new host.
Before switching, verify decryption there with
`nix shell nixpkgs#sops -c sops decrypt secrets/shared.enc.json >/dev/null`.
Repeat the decryption check for the host file.
Use `home-manager switch --impure --flake .#wanmixc-wsl` on WSL or
`home-manager switch --impure --flake .#wanmixc-vps` on the VPS.

### Runtime

The shared module installs the decrypted JSON before credential validators
run. The sops-nix user service restores it at login. The path
`~/.config/sops-nix/secrets/shared.json` points into the user runtime
directory. Git and Fish use `~/.config/sops-nix/secrets/github.json`.
Existing application-specific runtime files and credentials
remain readable by the user. SOPS protects the repository copy.

Example decrypted shared structure:

```json
{
  "notion_token": "your Notion integration token",
  "paste_api_url": "https://your paste api domain",
  "xkiro_api_key": "your xKiro API key",
  "tokenharbor_api_key": "your TokenHarbor API key",
  "9router_api_key": "your 9router API key",
  "zennote_server": "https://your ZenNotes server",
  "zennote_mcp_token": "your ZenNotes MCP bearer token",
  "zennote_auth_token": "your ZenNotes server auth token",
  "ntfy_url": "https://ntfy.example/your-private-topic"
}
```

`github_token` is optional and enables authenticated GitHub HTTPS operations through a runtime credential helper generated under `~/.config/runtime-env/github-credential-helper`.

`notion_token` is required for machines that import `programs/agents/codex/default.nix`. Home Manager validates that it is a non-empty string before making changes, writes it at activation time to the mode-`0600` file `~/.config/runtime-env/notion-token`, and configures Codex with the managed `notion-api` MCP server. The token is not written to the Nix store or `~/.codex/config.toml`.

`paste_api_url` is optional and is written at activation time to `~/.config/runtime-env/paste.fish` as `WAN_PASTE_URL`. The `wan-copy` and `wan-paste` Fish functions require it and will print a warning if it is not configured.

`xkiro_api_key` is required on machines using Pi's configured xKiro provider. It is written to `~/.config/runtime-env/xkiro.fish` as `XKIRO_API_KEY`, and new Fish shells source this file automatically.

`tokenharbor_api_key` enables the `tokenharbor` Pi provider at `https://tokenharbor.ai/v1`, with `deepseek-v4.1-flash:free` available as a model. The key is written at activation time to the mode-`0600` file `~/.config/runtime-env/tokenharbor.fish` as `TOKENHARBOR_API_KEY`; new Fish shells source this file automatically. The key is not written to the Nix store or Pi's declarative model configuration.

`9router_api_key` enables the `9router` Pi provider at `https://9router.wanmixc.dev/v1`, with `combo-deepseek`, `combo-gpt6-luna`, `combo-qwen3.8-flash`, and `combo-haiku5.5` available as models. The key is written at activation time to the mode-`0600` file `~/.config/runtime-env/ninerouter.fish` as `NINEROUTER_API_KEY`; new Fish shells source this file automatically. The key is not written to the Nix store or Pi's declarative model configuration.

`zennote_server` and `zennote_mcp_token` register the ZenNotes MCP server with Codex, Claude Code, and Pi. `zennote_server` is required on every host that imports `programs/agents/zennotes/activation.nix`: Home Manager validates it before the write boundary, stages the token at activation time in the mode-`0600` file `~/.config/runtime-env/zennote-mcp-token`, and each client config stores only the endpoint plus a helper command that emits the header. Neither value is written to the Nix store or to a client config file.

`zennote_auth_token` is optional and connects the `zn` ZenNotes CLI and TUI to the server in `zennote_server`. It must match `ZENNOTES_AUTH_TOKEN` on that server, so it is a different secret from the MCP bearer token. Activation merges a `[[server]]` entry into `~/.config/zennotes/workspaces.toml` and the token into `~/.config/zennotes/credentials.toml` with mode `0600`, keeping vaults, servers, and tokens you added by hand. When the key is absent the switch skips the connection and you can run `zn connect` yourself. The token is not written to the Nix store.

## Pi Coding Agent

`pi-coding-agent` is imported by all three host targets through `programs/agents/pi/default.nix`. Its provider keys are read at request time from the decrypted runtime JSON through the `secretsKey` helper in `config.nix`, so a provider appears in `/model` even in shells or long-lived parents such as the Herdr server that were started before the last activation. The Pi extensions are installed from `programs/agents/pi/packages/`; `package.json` and `package-lock.json` pin their versions, and `config.nix` points Pi to the Home Manager-installed packages so it does not run an online package update check at startup. Update the package manifest and lockfile together when upgrading them.

### Long-task ntfy notifications

Automatic chat naming makes one best-effort attempt after the first successful interactive response. It sends one bounded user/assistant excerpt pair through the active model, uses no retries, does not backfill existing conversations, and preserves manual names. A naming failure leaves the chat unnamed and is final for that session.

The local Pi extension sends one notification when an interactive task finishes responding or ends with an agent/provider error **after more than 60 seconds**. Retries and queued follow-ups count as one busy period. Short tasks and manual cancellation stay silent; individual tool errors do not trigger alerts. Print, JSON, and RPC modes do not notify.

Set `ntfy_url` with `sops edit secrets/shared.enc.json` and switch.
The extension reads the decrypted file at notification time. Use an
unguessable topic URL and keep it private.

Edit `autoChatName.enable` and `ntfyNotifications.enable` independently in `programs/agents/pi/extensions.nix`; the extension is installed when either feature is enabled. Change `thresholdSeconds` (non-negative integer seconds) or the runtime `secretsFile` path there as well. Apply with your usual Home Manager switch (VPS: `home-manager switch --flake .#wanmixc-vps`), then restart Pi or run `/reload`. Ensure the new extension files are Git-tracked before using a Git-backed flake; Git flakes exclude untracked files.

Notifications include the server hostname, folder (`~` for your home directory), current Pi chat name, duration, and status. The title is `Pi finished — <server>` or `Pi error — <server>`. Name your chat with `/name`; unnamed chats show `Unnamed chat`, never a prompt-derived fallback. Folder paths and chat names are sent to ntfy, but prompts, code, and raw errors are not. Metadata is kept on one line per field and truncated to 240 characters per field. Delivery runs in the background with a five-second deadline, without redirects or retries. Missing/invalid configuration or failed delivery produces a generic local warning and does not fail the task. Cancelling a retry with the configured interrupt key (normally Esc) also stays silent.

Run the offline tests with:

```sh
node --test programs/agents/pi/tests/*.test.mjs
```

## Paste Commands

Fish provides paste API helpers:

```fish
wan-copy "hello from paste api"
wan-copy file.txt
wc file.txt
wan-paste aB3xZ
wan-paste aB3xZ output.txt
wp aB3xZ output.txt
wan-del-paste aB3xZ
```

`wan-copy` creates a paste and prints the returned 5-character ID. If the command receives one argument and it is a readable file, it sends that file's content. `wan-paste` fetches a paste by ID and prints its content, or writes it to the provided output file. If the output file already exists, `wan-paste` writes to the next available name such as `output-1.txt` or `output-2.txt` instead of overwriting. `wan-del-paste` deletes a paste by ID. Fish abbreviations expand `wc` to `wan-copy` and `wp` to `wan-paste` while typing.

File pastes preserve multiline content. Empty or whitespace-only files are rejected before upload, and API validation failures are printed with their HTTP status and response message.

The commands read the API base URL from `paste_api_url` in `secrets/shared.enc.json`:

```json
{
  "paste_api_url": "https://your paste api domain"
}
```

After changing `secrets/shared.enc.json`, run `home-manager switch` for the target machine and open a new Fish shell. If `paste_api_url` is missing, both commands exit with a warning instead of using a fallback URL.

## Host Module Matrix

| Host | Profiles | Host-specific additions |
| --- | --- | --- |
| cachyos-nix | common, development, agents, desktop, media | |
| wsl | common, development, agents | Noto Color Emoji |
| vps | common, development | Pi only |

The agents profile includes Codex, Claude Code and Pi. All hosts keep the
shared Yazi configuration. Its graphical and music openers require the
desktop and media profiles or equivalent tools installed separately.

To build the Home Manager generations for all three hosts without activating them,
run `nix flake check --impure` in the repository root.

To add a tool everywhere, import it in `profiles/common.nix`. To enable it on one machine, import it in that host file under `hosts/` or in a profile that host uses.

## Usage

Clone the repository wherever you want, for example:

```bash
git clone https://github.com/Wanmixc/home-manager-linux.git ~/.config/home-manager
cd ~/.config/home-manager
```

Apply a target with Home Manager:

```bash
home-manager switch --impure --flake .#wanmixc-cachyos-nix
home-manager switch --impure --flake .#wanmixc-wsl
home-manager switch --impure --flake .#wanmixc-vps
```

If local files already exist and need backup:

```bash
home-manager switch -b backup --impure --flake .#wanmixc-cachyos-nix
```

## Compatibility Wrapper

`home.nix` remains as a thin compatibility wrapper.

Current behavior:

- auto-selects `wsl` when WSL is detected
- auto-selects `cachyos-nix` on host `Wan-PC`
- requires explicit `--flake` selection for unsupported non-flake hosts such as VPS

For VPS, prefer:

```bash
home-manager switch --impure --flake .#wanmixc-vps
```

## Notes

- Desktop-only integrations such as Edge and Codex Chrome DevTools MCP are enabled through [programs/desktop/apps.nix](programs/desktop/apps.nix) and currently imported by `cachyos-nix`.
- Claude Code is packaged in [programs/agents/claude-code/package.nix](programs/agents/claude-code/package.nix) by overriding `pkgs.claude-code` to the pinned upstream binary version.
- Herdr itself is configured in [programs/herdr/default.nix](programs/herdr/default.nix), with raw TOML config in [programs/herdr/config.toml](programs/herdr/config.toml). Herdr and Herdr Plus are imported by all three host profiles.
- Herdr Plus is installed and registered by [programs/herdr/plus.nix](programs/herdr/plus.nix).
- Hermes Agent is available through [programs/agents/hermes.nix](programs/agents/hermes.nix), but is not currently imported by a host profile.
