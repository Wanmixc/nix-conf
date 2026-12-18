{ lib, stdenv, python3, makeBinaryWrapper, git, direnv, writableTmpDirAsHomeHook }:

let
  # cleanSource drops __pycache__ left by local test runs.
  source = lib.cleanSourceWith { src = ../programs/wm; };
in
stdenv.mkDerivation {
  pname = "wm";
  version = "0.1.0";

  src = source;

  dontUnpack = true;

  nativeBuildInputs = [ makeBinaryWrapper ];

  dontConfigure = true;
  dontBuild = true;

  installPhase = ''
    runHook preInstall
    install -d "$out/share/wm/wm"
    install -m644 "$src"/src/wm/*.py "$out/share/wm/wm/"
    mkdir -p "$out/bin"
    makeWrapper ${lib.getExe python3} "$out/bin/wm" \
      --set PYTHONPATH "$out/share/wm" \
      --add-flags "-m wm" \
      --prefix PATH : ${lib.makeBinPath [ git direnv ]}
    runHook postInstall
  '';

  # Tests create real git worktrees in a writable temp dir and need `git` and
  # `readlink`; no Herdr server is contacted (fakes stand in). The suite is kept
  # out of version control, so skip it when the tests directory is absent.
  doCheck = builtins.pathExists (source + "/tests");
  nativeCheckInputs = [ python3 git writableTmpDirAsHomeHook ];
  checkPhase = ''
    runHook preCheck
    cd "$src"
    PYTHONPATH="$src/src:$src" ${lib.getExe python3} \
      -m unittest discover -s tests -t . -v
    runHook postCheck
  '';

  meta = with lib; {
    description = "Git worktree and Herdr workspace lifecycle glue";
    longDescription = ''
      wm wraps `herdr worktree create` with per-project borrowing of gitignored
      files, post-create hooks, an agent pane, and merge/remove teardown that also
      deletes the branch. It never touches a database or a port: it prints both as
      manual steps. Python standard library only.
    '';
    license = licenses.mit;
    mainProgram = "wm";
    platforms = platforms.linux ++ platforms.darwin;
  };
}
