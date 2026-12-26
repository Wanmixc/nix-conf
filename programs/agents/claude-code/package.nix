{ pkgs, lib }:
pkgs.claude-code.overrideAttrs (oldAttrs: {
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
})
