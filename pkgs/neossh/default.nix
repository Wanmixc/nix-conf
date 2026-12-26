{ lib, buildGoModule, go_1_26, fetchFromGitHub, makeWrapper, openssh }:

(buildGoModule.override { go = go_1_26; }) rec {
  pname = "neossh";
  version = "2.2.0";

  src = fetchFromGitHub {
    owner = "WhiteRoseLK";
    repo = "neossh";
    rev = "v${version}";
    hash = "sha256-P3976KydcHz+dyS4zd3TeZaTm5x69EgYTE2ttMzv0lI=";
  };

  vendorHash = "sha256-+dyMJshTQrCmFx1mdLVlUVhuXxtZxk/BD2GJakW0wXY=";
  subPackages = [ "cmd" ];
  ldflags = [ "-s" "-w" "-X main.version=${version}" ];
  nativeBuildInputs = [ makeWrapper ];

  # Herdr can resize the pane while SSH runs. Keep tcell's screen dimensions
  # in sync with its resumed buffer or redraw can loop on a zero-width cell.
  postConfigure = ''
    substituteInPlace vendor/github.com/gdamore/tcell/v2/tscreen.go \
      --replace-fail 'if ws, err := t.tty.WindowSize(); err == nil && ws.Width != 0 && ws.Height != 0 {
		t.cells.Resize(ws.Width, ws.Height)
	}' 't.cells.Resize(t.w, t.h)
	t.resize()'
  '';

  # Upstream command tests initialize a file logger before running.
  preCheck = ''
    export XDG_STATE_HOME="$TMPDIR/neossh-state"
  '';

  postInstall = ''
    mv "$out/bin/cmd" "$out/bin/neossh"
    wrapProgram "$out/bin/neossh" --prefix PATH : ${lib.makeBinPath [ openssh ]}
  '';

  meta = {
    description = "Interactive terminal SSH manager";
    homepage = "https://github.com/WhiteRoseLK/neossh";
    license = lib.licenses.asl20;
    mainProgram = "neossh";
  };
}
