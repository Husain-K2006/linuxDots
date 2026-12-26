"""Offline regression checks. Run with python3 codex/test_install.py."""

import json
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import tempfile
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1]


class CodexInstall(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.codex = self.home / ".codex"
        self.config = self.codex / "config.toml"
        for command in ("npx", "codex", "claude", "bun", "agy"):
            stub = self.home / command
            stub.write_text('#!/bin/sh\necho "$0 $*" >> "$HOME/calls"\n')
            stub.chmod(0o755)

    def install(self, *args, expected=0, root=ROOT):
        env = dict(os.environ, HOME=str(self.home), CODEX_HOME=str(self.codex),
                   PATH=f"{self.home}:{os.environ['PATH']}")
        result = subprocess.run([root / "install.sh", *args], env=env,
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, expected, result.stderr)
        return result.stdout

    def test_upstream_targets(self):
        calls = self.home / "calls"
        for flags in (["--claude-only"], ["--agy-only"], ["--codex-only"], []):
            with self.subTest(flags=flags):
                calls.write_text("")
                self.install(*flags, "--skip-plugins", "--skip-mcps")
                commands = [line.split() for line in calls.read_text().splitlines()
                            if "npx -y skills add " in line]
                self.assertTrue(commands)
                sources = [command[4:command.index("-g")] for command in commands]
                self.assertIn(["mattpocock/skills", "--exclude", "handoff", "claude-handoff", "retro"], sources)
                self.assertIn(["figma/mcp-server-guide"], sources)
                for command in commands:
                    self.assertIn("--symlink", command)
                    self.assertEqual(command[command.index("-a") + 1:], ["codex"])
                self.assertNotIn("claude mcp", calls.read_text())

    def test_claude_mcp_registration(self):
        flags = ("--claude-only", "--skip-plugins")
        self.install(*flags)
        self.assertIn("claude mcp add -s user -t http figma", (self.home / "calls").read_text())
        (self.home / "claude").write_text("""#!/bin/sh
if [ "$7" = figma ] && [ -e "$HOME/fail" ]; then
    echo "permission denied" >&2
    exit 1
fi
echo "MCP server $7 already exists in user config" >&2
exit 1
""")
        self.assertIn("Keeping existing Claude MCP: figma", self.install(*flags))
        (self.home / "fail").touch()
        output = self.install(*flags, expected=1)
        self.assertIn("Claude MCP figma (registration failed)", output)
        self.assertIn("Keeping existing Claude MCP: context7", output)
        self.assertIn("[dry-run] claude mcp add", self.install(*flags, "--dry-run"))

    def test_shared_skills(self):
        source = ROOT / ".agents/skills"
        skills = {p.parent.name for p in source.glob("*/SKILL.md")}
        self.assertTrue({"delegate", "figma-router", "handoff", "herdr", "video"} <= skills)
        targets = [self.home / ".claude/skills", self.home / ".gemini/config/skills",
                   self.codex / "skills"]
        for directory in targets:
            directory.mkdir(parents=True)
            (directory / "delegate").symlink_to(self.home / "retired/skills/delegate")
            (directory / "unrelated").mkdir()
        self.install("--link-only")
        for directory in targets:
            self.assertTrue((directory / "unrelated").is_dir())
            self.assertEqual({p.name for p in directory.iterdir() if p.is_symlink()}, skills)
            for name in skills:
                shared = self.home / ".agents/skills" / name
                self.assertEqual((directory / name).readlink(), shared)
                self.assertFalse(shared.is_symlink())
                self.assertEqual((shared / "SKILL.md").read_bytes(), (source / name / "SKILL.md").read_bytes())
                self.assertTrue((directory / name / "SKILL.md").is_file())
            refs = directory / "delegate/references"
            for guide in ("orchestration", "claude", "antigravity", "codex"):
                self.assertTrue((refs / f"{guide}.md").is_file())
        self.assertNotIn("backup:", self.install("--link-only"))

    def test_skill_migration(self):
        shared = self.home / ".agents/skills"
        claude = self.home / ".claude/skills"
        claude.mkdir(parents=True)
        (claude / "commit").symlink_to(ROOT / ".agents/skills/commit")
        for name in ("commit", "extra", "synced"):
            (shared / name).mkdir(parents=True)
            (shared / name / "SKILL.md").write_text("previous")
        (claude / "synced").mkdir()
        self.install("--claude-only", "--link-only")
        for name in ("commit", "extra"):
            self.assertEqual((claude / name).readlink(), shared / name)
        self.assertFalse((claude / "synced").is_symlink())
        backups = self.home / ".local/state/agentDots-backups"
        self.assertEqual(next(backups.glob("*/.agents/skills/commit/SKILL.md")).read_text(), "previous")
        self.assertFalse(self.codex.exists())
        self.assertFalse((self.home / ".gemini").exists())
        self.assertNotIn("backup:", self.install("--claude-only", "--link-only"))

    def test_skills_only(self):
        shared = self.home / ".agents/skills"
        (shared / "extra").mkdir(parents=True)
        (shared / "extra/SKILL.md").write_text("extra")
        config = self.home / ".gemini/config"
        (config / "skills").mkdir(parents=True)
        (config / "skills/shared").symlink_to(shared)
        dirs = [self.home / ".claude/skills", config / "skills"]
        for directory in dirs:
            (directory / "local").mkdir(parents=True)
            (directory / "local/SKILL.md").write_text("custom")
            (directory.parent / "settings.json").write_text('{"local": true}')
        self.install("--skills-only", "--dry-run")
        self.assertTrue((config / "skills/shared").is_symlink())
        self.install("--skills-only")
        self.assertFalse((config / "skills/shared").is_symlink())
        self.assertFalse((self.home / "calls").exists())
        self.assertFalse(self.config.exists())
        for directory in dirs:
            self.assertFalse(directory.is_symlink())
            self.assertEqual((directory / "extra").readlink(), shared / "extra")
            self.assertEqual((directory / "local/SKILL.md").read_text(), "custom")
            self.assertEqual((directory.parent / "settings.json").read_text(), '{"local": true}')
        entries = json.loads((config / "skills.json").read_text())["entries"]
        self.assertEqual({entry["path"] for entry in entries},
                         {"~/.gemini/config/plugins/superpowers/skills",
                          "~/.gemini/config/plugins/ponytail/skills"})
        self.assertNotIn("backup:", self.install("--skills-only"))

    def test_isolation(self):
        self.install("--codex-only", "--dry-run")
        self.assertFalse(self.codex.exists())
        for flag in ("--agy-only", "--claude-only"):
            self.install(flag, "--codex-only", expected=2)
            self.install(flag, "--link-only")
            self.assertFalse(self.codex.exists())
        self.install("--link-only")
        data = tomllib.loads(self.config.read_text())
        self.assertEqual(data["approvals_reviewer"], "auto_review")
        self.assertTrue(data["features"]["prevent_idle_sleep"])
        self.assertEqual(data["agents"]["max_concurrent_threads_per_session"], 10)
        self.assertEqual(data["model_context_window"], 512000)
        self.assertEqual(data["model_auto_compact_token_limit"], 512000)
        self.assertEqual(data["model_reasoning_effort"], "medium")
        self.assertEqual(data["plan_mode_reasoning_effort"], "medium")
        claude = json.loads((self.home / ".claude/settings.json").read_text())
        self.assertEqual(
            claude["enabledPlugins"],
            {"ponytail@ponytail": True, "superpowers@superpowers-dev": True},
        )
        source = claude["extraKnownMarketplaces"]["ponytail"]["source"]
        self.assertEqual(source, {"source": "github", "repo": "DietrichGebert/ponytail"})
        self.assertEqual(
            claude["extraKnownMarketplaces"]["superpowers-dev"]["source"],
            {"source": "github", "repo": "obra/superpowers"},
        )
        self.assertEqual(claude["effortLevel"], "medium")
        self.assertEqual(claude["autoCompactWindow"], 512000)
        self.assertEqual(claude["modelSettings"]["claude-opus-5-5"]["autoCompactWindow"], 512000)
        for settings in claude["modelSettings"].values():
            self.assertEqual(settings["effortLevel"], "medium")
        agy = json.loads((self.home / ".gemini/antigravity-cli/settings.json").read_text())
        self.assertEqual(agy["model"], "Gemini 4 Neon (Medium)")
        self.assertFalse((self.home / "calls").exists())

    def test_antigravity_retired_symlink(self):
        config = self.home / ".gemini/config/mcp_config.json"
        config.parent.mkdir(parents=True)
        config.symlink_to(self.home / "removed.json")
        self.install("--agy-only", "--link-only")
        self.assertFalse(config.is_symlink())
        self.assertFalse((self.home / "removed.json").exists())
        self.assertEqual(config.stat().st_mode & 0o777, 0o600)
        servers = json.loads(config.read_text())["mcpServers"]
        manifest = json.loads((ROOT / "manifest.json").read_text())
        self.assertEqual(servers, {m["name"]: {"serverUrl": m["url"], "disabled": False}
                                   for m in manifest["mcps"]})

    def test_antigravity_mcp_migration(self):
        config = self.home / ".gemini/config/mcp_config.json"
        self.assertIn("mcp_config.json", self.install("--agy-only", "--dry-run"))
        self.assertFalse(config.exists())
        self.install("--agy-only", "--link-only", "--skip-mcps")
        self.assertFalse(config.exists())
        manifest = json.loads((ROOT / "manifest.json").read_text())
        urls = {m["name"]: m["url"] for m in manifest["mcps"]}
        legacy = self.home / "legacy.json"
        original = {"mcpServers": {
            "local": {"command": "local-tool"},
            "context7": {"url": urls["context7"], "disabled": True, "headers": {"X": "test"}}
        }}
        legacy.write_text(json.dumps(original))
        config.parent.mkdir(parents=True, exist_ok=True)
        config.symlink_to(legacy)
        self.install("--agy-only", "--link-only")
        self.assertFalse(config.is_symlink())
        self.assertEqual(json.loads(legacy.read_text()), original)
        backup, = self.home.glob(".local/state/agentDots-backups/*/.gemini/config/mcp_config.json")
        self.assertEqual(json.loads(backup.read_text()), original)
        entries = json.loads(config.read_text())["mcpServers"]
        self.assertEqual(entries["local"], original["mcpServers"]["local"])
        self.assertEqual(entries["context7"]["headers"], {"X": "test"})
        self.assertTrue(entries["context7"]["disabled"])
        self.assertNotIn("url", entries["context7"])
        for name, url in urls.items():
            self.assertEqual(entries[name]["serverUrl"], url)
        self.assertNotIn("backup:", self.install("--agy-only", "--link-only"))

        # Change the manifest in an isolated checkout, including a URL change.
        checkout = self.home / "checkout"
        shutil.copytree(ROOT, checkout, symlinks=True)
        manifest["mcps"] = [{"name": name, "transport": "http", "url": "https://example.org/mcp"}
                            for name in ("context7", "added")]
        (checkout / "manifest.json").write_text(json.dumps(manifest))
        self.install("--agy-only", "--link-only", root=checkout)
        entries = json.loads(config.read_text())["mcpServers"]
        self.assertEqual(set(entries), {"local", "context7", "added"})
        self.assertNotIn("headers", entries["context7"])
        self.assertEqual(entries["added"]["serverUrl"], "https://example.org/mcp")

    def test_existing_install(self):
        self.codex.mkdir()
        original = """# local
model_context_window = 272000
model_auto_compact_token_limit = 200000
model_reasoning_effort = "high"
approvals_reviewer = "user"
[features]
hooks = true
[agents]
max_concurrent_threads_per_session = 4
[tui]
theme = "local"
status_line = [
  "current-dir"
]
[mcp_servers.context7]
url = "https://example.org"
[mcp_servers.context7.http_headers]
Example = "local"
"""
        self.config.write_text(original)
        (self.codex / "AGENTS.md").write_text("local rules")
        self.install("--codex-only", "--link-only")
        self.assertFalse((self.home / "calls").exists())
        self.assertFalse((self.home / ".claude").exists())
        self.assertFalse((self.home / ".gemini").exists())
        backups = list((self.home / ".local/state/agentDots-backups").glob("*/.codex"))
        self.assertEqual(len(backups), 1)
        self.assertEqual((backups[0] / "config.toml").read_text(), original)
        self.assertEqual((backups[0] / "AGENTS.md").read_text(), "local rules")
        self.assertEqual(
            {p.parent.name for p in self.codex.glob("skills/*/SKILL.md")},
            {p.parent.name for p in ROOT.glob(".agents/skills/*/SKILL.md")},
        )
        with (self.codex / "themes/tokyonight.tmTheme").open("rb") as theme:
            self.assertEqual(plistlib.load(theme)["name"], "Tokyo Night")
        before = self.config.read_text()
        self.assertIn("# local\n", before)
        data = tomllib.loads(before)
        self.assertEqual(data["model_context_window"], 272000)
        self.assertEqual(data["model_auto_compact_token_limit"], 200000)
        self.assertEqual(data["model_reasoning_effort"], "high")
        self.assertEqual(data["approvals_reviewer"], "user")
        self.assertEqual(data["features"], {"hooks": True, "prevent_idle_sleep": True, "tui_extensions_statusline": True})
        self.assertEqual(data["agents"]["max_concurrent_threads_per_session"], 4)
        self.assertEqual(data["tui"]["theme"], "local")
        self.assertEqual(data["tui"]["status_line"][:2], ["project-name", "git-branch"])
        self.assertEqual(data["mcp_servers"], tomllib.loads(original)["mcp_servers"])
        self.assertNotIn("backup:", self.install("--codex-only", "--link-only"))
        self.assertEqual(before, self.config.read_text())

    def test_symlinked_config(self):
        self.codex.mkdir()
        source = self.home / "local.toml"
        source.write_text("# managed elsewhere")
        self.config.symlink_to(source)
        self.install("--codex-only", "--link-only", expected=1)
        self.assertTrue(self.config.is_symlink())
        self.assertEqual(source.read_text(), "# managed elsewhere")
        self.assertFalse((self.codex / "AGENTS.md").exists())

    def test_upstream(self):
        self.install("--codex-only", "--skip-plugins", "--skip-mcps")
        self.assertNotIn("mcp_servers", tomllib.loads(self.config.read_text()))
        calls = self.home / "calls"
        self.assertNotIn("codex plugin", calls.read_text())
        self.install("--codex-only")
        self.assertIn("-a codex", calls.read_text())
        for plugin in ("ponytail@ponytail", "superpowers@superpowers-dev"):
            self.assertIn(f"codex plugin add {plugin}", calls.read_text())
        data = tomllib.loads(self.config.read_text())
        self.assertEqual(set(data["mcp_servers"]), {"figma", "context7", "agentdots"})

        self.assertEqual(data["tui"]["status_line_provider"],
                         {"server": "agentdots", "tool": "statusline"})
        self.assertNotIn("backup:", self.install("--codex-only"))

        server = data["mcp_servers"]["agentdots"]
        state = {
            "thread": {"model": {"display_name": "GPT", "reasoning_level": "medium"},
                       "usage": {"context": {"used_percentage": 0}},
                       "approval": {"reviewer": "auto-review"}},
            "account": {"rate_limits": [{"limit_id": "codex",
                "primary_limit": {"window_minutes": 300, "used_percent": 19},
                "secondary_limit": {"window_minutes": 10080, "used_percent": 38}}]},
        }
        def read(snapshot):
            return {"uri": "ui://agentdots/footer",
                    "_meta": {"com.openai/codex-statusline-state": snapshot}}

        requests = [("tools/list", {}), ("resources/read", read(state)), ("resources/read", read({}))]
        lines = [json.dumps({"jsonrpc": "2.0", "id": i, "method": method, "params": params})
                 for i, (method, params) in enumerate(requests)]
        result = subprocess.run([server["command"], *server["args"]], text=True,
                                input="\n".join(lines), capture_output=True, check=True)
        tools, full, empty = [json.loads(line)["result"] for line in result.stdout.splitlines()]
        self.assertEqual(tools["tools"][0]["name"], "statusline")
        footer = json.loads(full["contents"][0]["text"])
        self.assertEqual(footer["props"]["gap"], 1)
        spacer, content = footer["children"]
        self.assertEqual(spacer["type"], "spacer")
        self.assertEqual(content["props"]["gap"], 0)
        rows = content["children"]
        self.assertEqual(len(rows), 2)
        for row in rows:
            self.assertEqual(row["props"]["maxLines"], 1)
        self.assertIn("Ctx: 0%", str(rows[0]))
        self.assertIn("5h Limit: 19%", str(rows[1]))
        self.assertIn("Weekly: 38%", str(rows[1]))
        self.assertIn("auto review on", str(rows[1]))
        fallback = json.loads(empty["contents"][0]["text"])
        self.assertEqual(len(fallback["children"][1]["children"]), 1)


if __name__ == "__main__":
    unittest.main()
