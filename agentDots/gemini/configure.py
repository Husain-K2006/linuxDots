"""Generate Antigravity's global MCP config from agentDots/manifest.json."""

import argparse
import json
import os
from pathlib import Path
import shutil
import tempfile


ROOT = Path(__file__).resolve().parents[1]
CONFIG = Path(".gemini/config/mcp_config.json")


def render(servers, existing, managed):
    entries = existing.setdefault("mcpServers", {})
    names = set()
    for server in servers:
        name, url = server["name"], server["url"]
        if not name or name in names or server["transport"] != "http" or not url:
            raise SystemExit(f"Invalid or duplicate HTTP MCP server: {name}")
        names.add(name)
        previous = entries.get(name, {})
        # Never transfer local headers or credentials to a different endpoint.
        endpoints = {previous[k] for k in ("url", "httpUrl", "serverUrl") if k in previous}
        if endpoints == {url}:
            entry = previous.copy()
            entry.pop("url", None)
            entry.pop("httpUrl", None)
        else:
            entry = {}
        entry.setdefault("disabled", False)
        entry["serverUrl"] = url
        entries[name] = entry
    for name in managed - names:
        entries.pop(name, None)
    return existing


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, mode="w", delete=False) as tmp:
        json.dump(data, tmp, indent=2)
        tmp.write("\n")
    os.replace(tmp.name, path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("backup_root", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    target = Path.home() / CONFIG
    state = Path.home() / ".local/state/agentDots/agy-mcps.json"
    managed = set(json.loads(state.read_text())) if state.exists() else set()
    servers = json.loads((ROOT / "manifest.json").read_text())["mcps"]
    names = [server["name"] for server in servers]
    original = target.read_text() if target.exists() else None
    desired = render(servers, json.loads(original) if original is not None else {}, managed)
    if args.dry_run:
        print(f"[dry-run] render manifest.json -> {target} ({', '.join(names)})")
        return
    if target.is_symlink() or original is None or json.loads(original) != desired:
        if os.path.lexists(target):
            backup = args.backup_root / CONFIG
            backup.parent.mkdir(parents=True, exist_ok=True)
            if original is not None:
                # Snapshot contents so retiring the old repository file cannot break recovery.
                with backup.open("xb") as fh:
                    os.fchmod(fh.fileno(), 0o600)
                    fh.write(original.encode())
            else:
                shutil.copy2(target, backup, follow_symlinks=False)
            print(f"[agentDots] backup: {target} -> {backup}")
        write_json(target, desired)
        print(f"[agentDots] render: {target}")
    else:
        print(f"[agentDots] ok: {target}")
    if not state.exists() or managed != set(names):
        write_json(state, names)


if __name__ == "__main__":
    main()
