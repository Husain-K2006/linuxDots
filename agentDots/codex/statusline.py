"""A Codex statusline provider using newline-delimited MCP over stdio."""

import json
from pathlib import Path
import subprocess
import sys
import time


URI = "ui://agentdots/footer"
TOOL = {
    "name": "statusline",
    "title": "Tokyo Night · agentDots",
    "description": "Show the current model and agent state in the Codex footer.",
    "inputSchema": {"type": "object", "properties": {}},
    "_meta": {
        "openai/ui": {"entrypoints": [{"type": "statusline", "resourceUri": URI}]}
    },
}


BLUE, PURPLE, ORANGE, GREY = "#7AA2F7", "#BB9AF7", "#FF9E64", "#9AA5CE"
GREEN, YELLOW, RED = "#9ECE6A", "#E0AF68", "#F7768E"


def text(value, color):
    return {"type": "text", "props": {"color": color}, "children": [value]}


def meter(label, used):
    color = RED if used >= 80 else YELLOW if used >= 50 else GREEN
    return text(f"{label}: {used:.0f}%", color)


def row(fields):
    items = []
    for field in fields:
        if items:
            items.append(text(" | ", "#565F89"))
        items.extend(field)
    return {"type": "text", "props": {"maxLines": 1}, "children": items}


def branch(cwd):
    try:
        return subprocess.run(
            ["git", "-C", cwd, "symbolic-ref", "--quiet", "--short", "HEAD"],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            timeout=0.5, text=True, errors="replace",
        ).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def countdown(reset):
    minutes = max(0, int(reset - time.time()) // 60)
    if minutes >= 1440:
        return f"{minutes // 1440}d{minutes % 1440 // 60}h"
    return f"{minutes // 60}h{minutes % 60:02d}m"


def render(state):
    thread = state.get("thread", {})
    model = thread.get("model", {})
    name = model.get("display_name") or "Codex"
    model_field = [text(f"Model: {name}", BLUE)]
    if effort := model.get("reasoning_level"):
        model_field.append(text(f" ({effort.capitalize()})", PURPLE))
    fields = [model_field]
    ctx = thread.get("usage", {}).get("context", {}).get("used_percentage")
    fields.append([meter("Ctx", ctx) if ctx is not None else text("Ctx: —", GREY)])
    if cwd := thread.get("workspace", {}).get("cwd"):
        project = [text(f"Project: {Path(cwd).name or cwd}", ORANGE)]
        if ref := branch(cwd):
            project.append(text(f" ({ref})", PURPLE))
        fields.append(project)
    if title := thread.get("name"):
        fields.append([text(title if len(title) <= 40 else title[:39] + "…", GREY)])
    rows = [row(fields)]

    limits = state.get("account", {}).get("rate_limits", [])
    quota = next((q for q in limits if q["limit_id"] == "codex"), None)
    if quota is None and len(limits) == 1:
        quota = limits[0]
    details = []
    for key in ("primary_limit", "secondary_limit"):
        window = (quota or {}).get(key)
        if not window:
            continue
        duration = window.get("window_minutes")
        label = {300: "5h Limit", 10080: "Weekly"}.get(duration)
        if not label:
            continue
        field = [meter(label, window["used_percent"])]
        if reset := window.get("resets_at"):
            field.append(text(f" ({countdown(reset)})", GREY))
        details.append(field)

    approval = thread.get("approval", {})
    permissions = thread.get("permissions", {})
    mode = permissions.get("display_name")
    if permissions.get("type") == "disabled":
        mode = "full access"
    elif approval.get("policy") != "never" and approval.get("reviewer") == "auto-review":
        mode = "auto review on"
    elif approval.get("policy") == "never":
        mode = "approval prompts off"
    if mode:
        details.append([text(f"⏵⏵ {mode}", ORANGE), text(" (/permissions)", GREY)])
    if details:
        rows.append(row(details))

    # Codex clips the footer at three lines. Reserve one above the two content lines.
    content = {"type": "col", "props": {"gap": 0}, "children": rows}
    return {"type": "col", "props": {"gap": 1}, "children": [{"type": "spacer"}, content]}


def respond(method, params):
    if method == "initialize":
        return {
            "protocolVersion": "2025-06-18",
            "capabilities": {"tools": {}, "resources": {}},
            "serverInfo": {"name": "agentdots", "version": "1.0"},
        }
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": [TOOL]}
    if method == "tools/call":
        if params.get("name") != TOOL["name"]:
            raise ValueError("Unknown tool name")
        return {
            "content": [{"type": "text", "text": f"The statusline resource is {URI}."}]
        }
    if method == "resources/list":
        return {
            "resources": [
                {"name": "footer", "uri": URI, "mimeType": "application/json"}
            ]
        }
    if method == "resources/templates/list":
        return {"resourceTemplates": []}
    if method == "resources/read":
        if params.get("uri") != URI:
            raise ValueError("Unknown resource URI")
        state = params.get("_meta", {}).get("com.openai/codex-statusline-state", {})
        return {
            "contents": [
                {
                    "uri": URI,
                    "mimeType": "application/json",
                    "text": json.dumps(render(state), ensure_ascii=False),
                }
            ]
        }
    raise KeyError(method)


def main():
    for line in sys.stdin.buffer:
        reply = {"jsonrpc": "2.0", "id": None}
        try:
            request = json.loads(line)
            if not isinstance(request, dict) or not isinstance(
                request.get("method"), str
            ):
                reply["error"] = {"code": -32600, "message": "Invalid request"}
            elif "id" not in request:
                continue
            else:
                reply["id"] = request["id"]
                reply["result"] = respond(request["method"], request.get("params", {}))
        except json.JSONDecodeError:
            reply["error"] = {"code": -32700, "message": "Parse error"}
        except KeyError:
            reply["error"] = {"code": -32601, "message": "Method not found"}
        except (TypeError, ValueError, AttributeError):
            reply["error"] = {"code": -32602, "message": "Invalid parameters"}
        print(json.dumps(reply), flush=True)


if __name__ == "__main__":
    main()
