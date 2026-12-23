#!/usr/bin/env python3
"""Patch the installed pi-permission-system extension.

Every edit is an exact-text replacement of upstream source, so a version bump that
moves the code fails the activation loudly instead of silently dropping a patch.
Already-applied blocks are skipped, which keeps repeated switches idempotent.

Herdr: bracket the user dialog with `herdr:blocked` events so a pane reports
"waiting for input" instead of looking like it is still running.

Yolo: the `ask` -> `allow` rewrite only touches rules, while the bash gate floors
the resolved decision back to a synthetic `ask` whenever a command unit starts with
a wrapper (`sudo`, `env`, `nohup`, `timeout`, `bash -c`, ...). So `yoloMode` still
stopped for confirmation. Floors are skipped only for a grant tagged
`origin: "yolo"`: with yolo off the grant keeps its config, agent, session, or
builtin origin and still prompts, and an explicit deny is never loosened.
"""

import sys
from pathlib import Path

AUTHORIZER = "@gotgenes/pi-permission-system/src/authority/local-user-authorizer.ts"
BASH_GATE = "@gotgenes/pi-permission-system/src/handlers/gates/bash-command.ts"

# Each entry is (file, [(expected source, replacement source), ...]).
EDITS = [
    (
        AUTHORIZER,
        [
            (
                '''    return this.deps.requestPermissionDecision(
      {
        mode: this.deps.mode,
        ui: this.deps.ui,
        doublePressToConfirm:
          this.deps.getPromptPreferences().doublePressToConfirm,
      },
      details.forwarding
        ? "Permission Required (Subagent)"
        : "Permission Required",
      details.message,
      buildRequestOptions(details),
    );''',
                '''    try {
      this.deps.events.emit("herdr:blocked", { active: true, label: "Permission required" });
    } catch {
      // State reporting must not prevent the permission dialog.
    }
    return Promise.resolve().then(() => this.deps.requestPermissionDecision(
      {
        mode: this.deps.mode,
        ui: this.deps.ui,
        doublePressToConfirm:
          this.deps.getPromptPreferences().doublePressToConfirm,
      },
      details.forwarding
        ? "Permission Required (Subagent)"
        : "Permission Required",
      details.message,
      buildRequestOptions(details),
    )).finally(() => {
      try {
        this.deps.events.emit("herdr:blocked", { active: false });
      } catch {
        // State reporting must not alter the permission decision.
      }
    });''',
            ),
        ],
    ),
    (
        BASH_GATE,
        [
            # Wrapper floor: honour a standing yolo allow instead of clamping it.
            (
                '''    const result =
      cmd.wrapperKind && base.state === "allow"
        ? {''',
                '''    const result =
      cmd.wrapperKind && base.state === "allow" && base.origin !== "yolo"
        ? {''',
            ),
            # Empty-parse floor: resolve the whole command on the `bash` surface
            # first, and let a yolo grant through.
            (
                '''    return {
      state: "ask",
      toolName: "bash",
      source: "bash",
      origin: "builtin",
      command,
      matchedPattern: "<unparseable-bash-command>",
    };''',
                '''    const unparseable = resolver.resolve({
      kind: "tool",
      surface: "bash",
      input: { command },
      agentName,
    });
    if (unparseable.state === "allow" && unparseable.origin === "yolo") {
      return unparseable;
    }
    return {
      state: "ask",
      toolName: "bash",
      source: "bash",
      origin: "builtin",
      command,
      matchedPattern: "<unparseable-bash-command>",
    };''',
            ),
        ],
    ),
]

root = Path(sys.argv[1])
for relative, blocks in EDITS:
    path = root / relative
    source = path.read_text()
    changed = False
    for old, new in blocks:
        if new in source:
            continue
        if source.count(old) != 1:
            raise SystemExit(f"Unexpected permission extension source: {path}")
        source = source.replace(old, new, 1)
        changed = True
    if changed:
        path.write_text(source)
