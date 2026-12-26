{ config, hostName, inputs, lib, pkgs, ... }:
{
  imports = [ inputs.sops-nix.homeManagerModules.sops ];

  home.packages = [ pkgs.sops pkgs.age ];
  sops = {
    age.keyFile = "${config.xdg.configHome}/sops/age/keys.txt";
    defaultSopsFile = ./shared.enc.json;
    defaultSopsFormat = "json";
    secrets."shared.json".key = "";
    secrets."github.json" = {
      sopsFile = ./${hostName}.enc.json;
      key = "";
    };
  };

  _module.args.secretsPath = config.sops.secrets."shared.json".path;

  # The regular user service starts after the first activation needs credentials.
  home.activation.prepareSecrets = lib.hm.dag.entryBefore [
    "writeBoundary"
    "githubRuntimeEnv"
    "ninerouterRuntimeEnv"
    "pasteRuntimeEnv"
    "tokenharborRuntimeEnv"
    "xkiroRuntimeEnv"
    "validateNotionToken"
    "validateClaudeNotionToken"
    "validatePiNotionToken"
    "validateZennotesSecrets"
  ] ''
    ${lib.head config.systemd.user.services.sops-nix.Service.ExecStart}
  '';
}
