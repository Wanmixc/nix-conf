{ pkgs, secretsPath, ... }:
{
  home.activation.xkiroRuntimeEnv = ''
    runtime_env_dir="$HOME/.config/runtime-env"
    xkiro_fish="$runtime_env_dir/xkiro.fish"

    ${pkgs.coreutils}/bin/mkdir -p "$runtime_env_dir"

    xkiro_api_key="$(${pkgs.python3}/bin/python3 -c '
import json
import sys

try:
    with open(sys.argv[1], "r", encoding="utf-8") as f:
        data = json.load(f)
except FileNotFoundError:
    print("")
    raise SystemExit(0)

value = data.get("xkiro_api_key", "")
if isinstance(value, str):
    print(value)
else:
    print("")
' ${secretsPath})"

    if [ -n "$xkiro_api_key" ]; then
      ${pkgs.python3}/bin/python3 - "$runtime_env_dir" "$xkiro_api_key" <<'PY'
import pathlib
import shlex
import sys

runtime_env_dir = pathlib.Path(sys.argv[1])
key = sys.argv[2]

(runtime_env_dir / "xkiro.fish").write_text(
    "set -gx XKIRO_API_KEY %s\n" % shlex.quote(key),
    encoding="utf-8",
)
PY

      ${pkgs.coreutils}/bin/chmod 600 "$xkiro_fish"
    else
      ${pkgs.coreutils}/bin/rm -f "$xkiro_fish"
    fi
  '';
}
