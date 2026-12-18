"""Launch one interactive receiver with a private checkpoint via Herdr Core."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tempfile

AGENTS = {"claude": ["claude"], "codex": ["codex"], "agy": ["agy", "-i"]}


def executable(name):
    # Core and the calling agent can have different PATHs.
    path = shutil.which(name) or shutil.which(name, path=str(Path.home() / ".local/bin"))
    if not path:
        raise FileNotFoundError(f"Cannot find {name} on PATH or in ~/.local/bin")
    return os.path.abspath(path)


def hc(*args):
    result = subprocess.run([executable("hc"), *args], stdin=subprocess.DEVNULL,
                            capture_output=True, text=True, timeout=20)
    if result.returncode:
        try:
            error = json.loads(result.stderr)["error"]
        except (ValueError, KeyError, TypeError):
            raise RuntimeError(f"hc {args[0]} failed: {result.stderr.strip()}") from None
        if error.get("kind") == "not_found":
            raise LookupError(error["message"])
        raise RuntimeError(error["message"])
    return json.loads(result.stdout)


def source_space(origin, source):
    address = source or os.getenv("HC_TERMINAL_ID")
    if not address:
        return None  # Ordinary shell, no Core space.
    try:
        info = hc("get", "--json", address)
    except LookupError:
        if source:
            raise
        info = None

    # Codex's shared app server can inherit a different terminal's environment.
    foreground = (info or {}).get("foreground") or {}
    cwd = str(Path.cwd())
    stale_codex = origin == "codex" and (
        foreground.get("name") != "codex" or foreground.get("cwd", cwd) != cwd
    )
    if not source and (not info or info["state"] != "live" or stale_codex):
        names = {"agy", "antigravity"} if origin == "agy" else {origin}
        candidates = []
        for terminal in hc("ls", "--json")["terminals"]:
            if terminal.get("agent") not in names or terminal["state"] != "live":
                continue
            address = terminal["address"]
            if "/" in address:
                continue
            candidate = hc("get", "--json", address)
            current = (candidate.get("foreground") or {}).get("cwd") or candidate.get("cwd")
            if current == cwd:
                candidates.append(candidate)
        if len(candidates) != 1:
            raise RuntimeError("Cannot identify the source. Check hc ls and specify --source.")
        info = candidates[0]

    seen = set()
    while True:
        if info["address"] in seen or info["state"] != "live":
            raise RuntimeError("Invalid or inactive source terminal.")
        seen.add(info["address"])
        space = (info.get("labels") or {}).get("herdr.space")
        if space or not info.get("parent"):
            return space
        info = hc("get", "--json", info["parent"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from", dest="origin", required=True, choices=AGENTS)
    parser.add_argument("--source", help="Explicit source Core terminal address")
    parser.add_argument("target", choices=AGENTS)
    args = parser.parse_args()
    summary = sys.stdin.read().strip()
    if not summary:
        parser.error("Supply a redacted checkpoint on stdin.")
    program, *flags = AGENTS[args.target]
    receiver = executable(program)
    ident = secrets.token_hex(5)
    name = f"handoff-{args.target}-{ident}"
    timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", prefix=name+"-",
                                     suffix=".md", delete=False) as f:
        f.write(f"# Handoff {ident} · {timestamp} · {args.origin} → {args.target}\n\n")
        f.write("Recheck the working tree, branch and external state before acting. "
                "The following is a snapshot of the original task.\n\n")
        f.write(summary + "\n")
    print(f"Checkpoint: {f.name}", flush=True)
    space = source_space(args.origin, args.source)
    cmd = ["run", "--json", "--bg", "--no-parent", "--cwd", str(Path.cwd()), "--name", name]
    if space:
        cmd += ["--label", f"herdr.space={space}"]
    task = (f"Read the private checkpoint at {json.dumps(f.name)}. Verify the project state, "
            "then acknowledge the transfer ID from the document in your first reply and "
            "continue its next action within the user's original permissions. "
            "Do not start another handoff. Stop if the file is missing or the scope is unclear.")
    print(f"Receiver name: {name}", flush=True)
    result = hc(*cmd, "--", receiver, *flags, task)
    address = result["address"]
    print(f"Attach: hc attach {address}")
    if result.get("state") != "live" or (result.get("first_message") or {}).get("sent") is False:
        raise RuntimeError(f"Check hc read {address} before retrying.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, LookupError, RuntimeError, subprocess.TimeoutExpired) as exc:
        sys.exit(f"Handoff unconfirmed: {exc}. Check hc ls --all before retrying.")
