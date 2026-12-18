"""Thin argv-only wrapper over the herdr CLI. JSON in, data out."""
from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path

EXPLANATIONS = {
    "not_found":
        "No herdr executable. wm falls back to plain `git worktree add` and "
        "prints the command to attach a workspace later.",
    "server_not_running":
        "No Herdr server for that session. Start one with "
        "`herdr --session <name> server`, or let wm create the worktree with git.",
    "workspace_group_close_required":
        "Herdr refuses to close a primary workspace while its linked worktree "
        "workspaces are open; a group close is explicit intent, so remove each "
        "child instead of adding --group.",
    "connection_refused":
        "No reachable Herdr server. wm will create the worktree and skip the "
        "workspace step.",
    "trust_repository_required":
        "Herdr needs the repository trusted. Re-run with --trust-repository "
        "only if you have verified it.",
    "agent_not_ready":
        "The agent pane is blocked or not ready. Inspect it with "
        "`herdr agent read <name>` before sending input.",
    "unknown_workspace": "That workspace is gone. Run `wm ls` and re-check.",
    "unknown_agent": "No live agent by that name.",
}


def explain(code: str) -> str:
    return EXPLANATIONS.get(code, f"herdr error: {code}")


class HerdrError(Exception):
    def __init__(self, code: str, message: str = ""):
        self.code = code
        super().__init__(f"{code}: {message}" if message else code)


@dataclass(frozen=True)
class Records:
    workspace: str
    tab: str
    pane: str
    worktree_path: Path | None
    raw: dict


class Herdr:
    def __init__(self, session: str | None = None, binary: str = "herdr"):
        self.session = session
        self.binary = binary

    def _argv(self, argv: list[str]) -> list[str]:
        # the session selector must precede the subcommand
        head = [self.binary]
        if self.session:
            head += ["--session", self.session]
        return head + argv

    def call(self, argv: list[str]) -> dict:
        try:
            proc = subprocess.run(self._argv(argv), capture_output=True,
                                  text=True)
        except FileNotFoundError as exc:
            raise HerdrError("not_found",
                             f"{self.binary} is not runnable") from exc
        if proc.returncode != 0:
            # the CLI writes server errors as JSON on stderr and exits 1
            code, message = "cli_error", (proc.stderr or proc.stdout).strip()
            try:
                err = json.loads(proc.stderr)
                code = err.get("error", {}).get("code", code)
                message = err.get("error", {}).get("message", message)
            except (json.JSONDecodeError, TypeError):
                pass
            raise HerdrError(code, message)
        try:
            return json.loads(proc.stdout).get("result", {})
        except json.JSONDecodeError as exc:
            raise HerdrError("bad_json", f"could not decode herdr output: {exc}")

    def reachable(self) -> bool:
        try:
            self.call(["workspace", "list"])
            return True
        except HerdrError:
            return False

    def worktree_create(self, cwd: Path, branch: str,
                        base: str | None = None,
                        trust: bool = False) -> Records:
        argv = ["worktree", "create", "--cwd", str(cwd), "--branch", branch,
                "--no-focus"]
        if base:
            argv += ["--base", base]
        if trust:
            argv += ["--trust-repository"]
        result = self.call(argv)
        workspace = result.get("workspace", {}).get("workspace_id", "")
        tab = result.get("tab", {}).get("tab_id", "")
        pane = result.get("root_pane", {}).get("pane_id", "")
        path = result.get("worktree", {}).get("path")
        return Records(workspace, tab, pane,
                       Path(path).resolve() if path else None, result)

    def worktree_open(self, cwd: Path, branch: str) -> Records:
        """`create` already checks out an existing branch; this names the intent."""
        result = self.call(["worktree", "open", "--cwd", str(cwd),
                            "--branch", branch, "--no-focus"])
        workspace = result.get("workspace", {}).get("workspace_id", "")
        tab = result.get("tab", {}).get("tab_id", "")
        pane = result.get("root_pane", {}).get("pane_id", "")
        path = result.get("worktree", {}).get("path")
        return Records(workspace, tab, pane,
                       Path(path).resolve() if path else None, result)

    def worktree_remove(self, workspace_id: str, force: bool = False,
                        trust: bool = False) -> None:
        argv = ["worktree", "remove", "--workspace", workspace_id]
        if force:
            argv.append("--force")
        if trust:
            argv.append("--trust-repository")
        self.call(argv)

    def worktree_list(self, cwd: Path) -> list[dict]:
        return self.call(["worktree", "list", "--cwd", str(cwd)]
                         ).get("worktrees", [])

    def workspace_list(self) -> list[dict]:
        return self.call(["workspace", "list"]).get("workspaces", [])

    def workspace_checkout_path(self, workspace: dict) -> Path | None:
        """Provenance field is `checkout_path`, verified against a live server."""
        path = (workspace.get("worktree") or {}).get("checkout_path")
        return Path(path).resolve() if path else None

    def workspace_focus(self, workspace_id: str) -> None:
        self.call(["workspace", "focus", workspace_id])

    def agent_start(self, name: str, kind: str, pane: str,
                    timeout: int | None = None) -> dict:
        argv = ["agent", "start", name, "--kind", kind, "--pane", pane]
        if timeout:
            argv += ["--timeout", str(timeout)]
        return self.call(argv)

    def agent_prompt(self, name: str, text: str, wait: bool = False) -> dict:
        """Submit a prompt. Success means bytes were written, not that a turn ran."""
        argv = ["agent", "prompt", name, text]
        if wait:
            argv.append("--wait")
        return self.call(argv)

    def agent_states(self) -> dict[str, str]:
        agents = self.call(["agent", "list"]).get("agents", [])
        return {a.get("name", ""): a.get("state", "unknown") for a in agents}
