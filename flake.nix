{
  description = "Wanmixc multi-machine Home Manager configuration";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-26.11";
    nixpkgs-unstable.url = "github:NixOS/nixpkgs/nixos-unstable";

    home-manager.url = "github:nix-community/home-manager/release-26.11";
    home-manager.inputs.nixpkgs.follows = "nixpkgs";

    sops-nix.url = "github:Mic92/sops-nix";
    sops-nix.inputs.nixpkgs.follows = "nixpkgs";

    herdr.url = "github:herdrdev/herdr/v0.9.5";
    herdr.inputs.nixpkgs.follows = "nixpkgs-unstable";

    hermes-agent.url = "github:NousResearch/hermes-agent";
  };

  outputs = { nixpkgs, home-manager, herdr, ... }@inputs:
    let
      system = "x86_64-linux";
      pkgsUnstable = import inputs.nixpkgs-unstable {
        inherit system;
        config.allowUnfree = true;
      };
      mkHome = hostName: module:
        home-manager.lib.homeManagerConfiguration {
          pkgs = import nixpkgs {
            inherit system;
            config.allowUnfree = true;
          };

          extraSpecialArgs = { inherit herdr inputs system pkgsUnstable hostName; };

          modules = [ module ];
        };
    in
    {
      packages.${system} =
        let
          pkgs = import nixpkgs {
            inherit system;
            overlays = [ (import ./pkgs) ];
          };
        in
        {
          inherit (pkgs) neossh notion-mcp-server pi-coding-agent vi-sql wm zn;
        };

      checks.${system} = builtins.mapAttrs (_: home: home.activationPackage) inputs.self.homeConfigurations;

      homeConfigurations = {
        "wanmixc-cachyos-nix" = mkHome "cachyos-nix" ./hosts/cachyos-nix.nix;
        "wanmixc-wsl" = mkHome "wsl" ./hosts/wsl.nix;
        "wanmixc-vps" = mkHome "vps" ./hosts/vps.nix;
      };
    };
}
