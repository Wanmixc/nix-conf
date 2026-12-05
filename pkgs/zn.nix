{ lib, buildGoModule, go_1_26, fetchFromGitHub, versionCheckHook, writableTmpDirAsHomeHook }:

# The upstream go.mod requires Go 1.26, newer than the nixpkgs default here.
(buildGoModule.override { go = go_1_26; }) rec {
  pname = "zn";
  version = "0.20.0";

  src = fetchFromGitHub {
    owner = "ZenNotes";
    repo = "tui";
    tag = "v${version}";
    hash = "sha256-FU0MlgMdWH4jL+yEuMGXIT3j89LvPinNn4654YfM9+E=";
  };

  vendorHash = "sha256-sGHO+48ghb14bx0R8aT1lrYuG85h2MP7ZtIhwL/tzfY=";

  subPackages = [ "cmd/zn" ];

  # Upstream releases a static binary with CGO disabled; do the same so the
  # package carries no glibc reference. buildGoModule already exports
  # CGO_ENABLED=1, so it has to be set in the build phase.
  preBuild = ''
    export CGO_ENABLED=0
  '';

  # Mirrors the ldflags in upstream .goreleaser.yaml; buildGoModule already
  # passes -trimpath.
  ldflags = [
    "-s"
    "-w"
    "-X github.com/ZenNotes/tui/internal/cli.Version=${version}"
  ];

  # Some CLI tests write state and configuration under HOME.
  nativeCheckInputs = [ writableTmpDirAsHomeHook ];
  nativeInstallCheckInputs = [ versionCheckHook ];
  doInstallCheck = true;

  meta = {
    description = "ZenNotes Markdown workspace, TUI, CLI, and MCP server";
    homepage = "https://github.com/ZenNotes/tui";
    changelog = "https://github.com/ZenNotes/tui/releases/tag/v${version}";
    license = lib.licenses.mit;
    mainProgram = "zn";
  };
}
