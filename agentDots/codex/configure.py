"""Apply the status line and fill missing Codex defaults without serializing local settings or secrets."""

import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
import tomllib


def merge(original, defaults, servers):
    expected = tomllib.loads(original)
    scalars = {k: v for k, v in defaults.items() if not isinstance(v, dict)}
    text = original

    def missing(values, existing):
        lines = []
        for key, value in values.items():
            if key not in existing:
                lines.append(f"{key} = {json.dumps(value)}\n")
                existing[key] = value
        return "".join(lines)

    text = missing(scalars, expected) + text
    for section, values in defaults.items():
        if not isinstance(values, dict):
            continue
        if section not in expected:
            text += f"\n[{section}]\n"
        existing = expected.setdefault(section, {})
        if section == "agents" and "max_threads" in existing:
            # Preserve the legacy spelling without defining the same limit twice.
            values = {k: v for k, v in values.items() if k != "max_concurrent_threads_per_session"}
        additions = missing(values, existing)
        replace_status = section == "tui" and existing["status_line"] != values["status_line"]
        if not additions and not replace_status:
            continue
        header = re.search(rf"(?m)^[ \t]*\[\s*{section}\s*\][ \t]*(?:#.*)?$", text)
        if not header:
            raise SystemExit(f"Cannot safely extend inline or dotted {section} settings.")
        if replace_status:
            status = values["status_line"]
            line = re.compile(r"(?m)^([ \t]*status_line[ \t]*=[ \t]*)\[[^]]*\]")
            text = text[:header.end()] + line.sub(
                lambda match: match[1] + json.dumps(status), text[header.end():], count=1)
            existing["status_line"] = status
        if additions:
            text = text[:header.end()] + "\n" + additions.rstrip() + text[header.end():]

    if servers:
        # The local provider uses the same MCP transport as external servers.
        providers = expected.setdefault("mcp_servers", {})
        if "agentdots" not in providers:
            args = ["-u", str(Path(__file__).with_name("statusline.py").resolve())]
            providers["agentdots"] = {"command": "python3", "args": args}
            text += f'\n[mcp_servers.agentdots]\ncommand = "python3"\nargs = {json.dumps(args)}\n'
        if "status_line_provider" not in expected["tui"]:
            expected["tui"]["status_line_provider"] = {"server": "agentdots", "tool": "statusline"}
            text += '\n[tui.status_line_provider]\nserver = "agentdots"\ntool = "statusline"\n'

    for server in servers:
        name = server["name"]
        if name not in expected.setdefault("mcp_servers", {}):
            expected["mcp_servers"][name] = {"url": server["url"]}
            text += f'\n[mcp_servers.{name}]\nurl = {json.dumps(server["url"])}\n'

    if tomllib.loads(text) != expected:
        raise SystemExit("Cannot safely merge Codex settings. Config left unchanged.")
    return text


def main():
    root = Path(__file__).parent
    target = Path.home() / ".codex/config.toml"
    backup = Path(sys.argv[1]) / ".codex/config.toml"
    defaults = tomllib.loads((root / "config.toml").read_text())
    servers = json.loads((root.parent / "manifest.json").read_text())["mcps"] if sys.argv[2] == "1" else []
    original = target.read_text() if target.exists() else ""
    rendered = merge(original, defaults, servers)
    if rendered == original:
        print(f"[agentDots] ok: {target}")
        return
    if target.is_symlink():
        raise SystemExit(f"Refusing to write through symlink: {target}")
    if target.exists():
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(target, backup)
        print(f"[agentDots] backup: {target} -> {backup}")
    with tempfile.NamedTemporaryFile(dir=target.parent, mode="w", delete=False) as tmp:
        tmp.write(rendered)
    os.replace(tmp.name, target)
    print(f"[agentDots] updated: {target}")


if __name__ == "__main__":
    main()
