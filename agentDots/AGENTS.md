# agentDots

Reproducible setup for **Claude Code** (`~/.claude`), **Antigravity** (`~/.gemini`), and **Codex** (`~/.codex`), tracked inside the public `AvgBlank/linuxDots` repo.

Only personal configs, customizations, and custom skills live here. Upstream skills, plugins (`ponytail`, `superpowers`), `ccstatusline`, and shared HTTP MCP servers are declared in `manifest.json` and installed directly from upstream by `install.sh`. Each target installs independently.

## Bootstrap on a fresh machine

```bash
cd ~/linuxDots/agentDots
./install.sh                # full setup for all three tools
./install.sh --codex-only   # Codex (~/.codex) only
./install.sh --agy-only     # Antigravity (~/.gemini) only
./install.sh --claude-only  # Claude Code (~/.claude + ccstatusline) only
./install.sh --link-only    # offline setup of local files and settings
./install.sh --dry-run      # preview without changing anything
```

Claude Code defaults to medium effort, including the Opus and Sonnet overrides. Claude Code requests a 512,000-token auto-compaction window. Antigravity selects Gemini 4 Neon (Medium), which supports up to 512,000 tokens.

### Flags

| Flag | Effect |
| --- | --- |
| `--codex-only` | Only install Codex rules, settings, theme, skills, plugins, and MCPs |
| `--agy-only` | Only link and install Antigravity (`~/.gemini`) configs, skills, plugins, and MCPs |
| `--claude-only` | Only link and install Claude Code (`~/.claude`, `ccstatusline`) configs, skills, plugins, and MCPs |
| `--skills-only` | Refresh custom skill copies, discovery and links from the existing shared store without downloads or settings changes. |
| `--link-only` | Link local files, render templates and merge Codex settings offline. Render Antigravity’s MCP config locally. Skip downloads and Claude and Codex MCP registration. |
| `--skip-plugins` | Skip installing upstream plugins (`ponytail`, `superpowers`) |
| `--skip-mcps` | Leave MCP configuration untouched for all three tools |
| `--dry-run` | Print planned actions without touching disk or running installs |
| `-h`, `--help` | Show CLI usage |

Choose at most one of `--codex-only`, `--claude-only` and `--agy-only`. Combine it with other options, such as `./install.sh --codex-only --dry-run`.

`install.sh` is idempotent and moves any existing non-symlink target to `~/.local/state/agentDots-backups/<timestamp>-<pid>/` (outside scanned skill/theme dirs) before replacing it. When re-rendering `~/.claude/settings.json` or `~/.gemini/antigravity-cli/settings.json` on an existing machine, it preserves machine-local `autoMode` and `trustedWorkspaces` keys.

## Shared MCP servers

Define each HTTP server once in `manifest.json` under `mcps`. Claude registers it through the CLI, Codex adds missing entries to TOML, and Antigravity generates `~/.gemini/config/mcp_config.json` using `serverUrl`.

Run `./install.sh --agy-only --link-only` after changing the manifest or upgrading from the old symlink. The installer replaces the symlink with a private file. It keeps local servers and preserves per-server settings when the URL stays the same. It records managed names in `~/.local/state/agentDots/agy-mcps.json` so removing a manifest entry removes that server from Antigravity on the next run. Keep credentials out of the repository.

## Codex

Use Python 3.11+ for `tomllib` and a Codex CLI with `codex plugin add`. The installer expects the default home (`~/.codex`). Preview with `./install.sh --codex-only --dry-run`.

- The installer backs up and replaces existing `AGENTS.md` and matching skill paths. Check the backup for local rules you want to keep.
- The full install registers a local Python MCP server for the Tokyo Night footer. It shows model, effort, context used, project, branch and thread name above quota reset timers and the current approval mode. Missing usage data stays blank or shows a dash. The provider reads Codex snapshots and checks the local Git branch.
- Existing provider selections take precedence. Choose **Tokyo Night · agentDots** in `/statusline` to switch. The built-in field list remains available as a fallback. Offline installs and `--skip-mcps` skip provider registration.
- Other settings are defaults. Fresh installs request 512,000 tokens for both context and auto-compaction. Codex caps the compaction threshold at 90% of the window (460,800 tokens). Defaults include medium reasoning in regular and plan modes, full screen and Tokyo Night syntax highlighting. Codex reviews approval requests automatically, prevents idle sleep during active turns and allows up to 10 concurrent subagent threads per session. Existing themes, model choices, permissions, trust entries, MCP definitions and credentials stay local. The installer checks the merged TOML before writing and refuses to edit a symlinked config.
- Codex reads upstream skills from `~/.agents/skills`. Use `$figma-router`, `$video` and `$delegate` for the shared workflows. The full install adds Ponytail and Superpowers from their marketplaces and fills missing MCP entries from the manifest. Restart Codex and run `codex mcp login figma` to authenticate.

Run `python3 codex/test_install.py` for offline installer tests. They use temporary homes and stub the network commands.

## Shared skill installation

The installer downloads upstream skills into `~/.agents/skills` and copies the custom skills from this checkout into the same directory. The Skills CLI uses `-a codex` for that shared location even on Claude-only and Antigravity-only installs. Only the selected tools receive links. Native plugins stay under each tool’s plugin manager.

Claude and Antigravity keep their local directories. Each shared skill gets its own link, except Claude’s reserved `synced` directory. Same-name local copies are backed up before replacement. Codex reads the shared directory directly. The installer also links custom skills at the paths used by each tool's instructions. After editing a custom skill, run `./install.sh --skills-only` to refresh its installed copy.

## Antigravity skill discovery

The discovery manifest `~/.gemini/config/skills.json` adds the Superpowers and Ponytail skill directories. T3 Code inherits it when preparing its Antigravity profile. These entries expose skills independently of plugin rules, hooks and enablement. Remove a plugin's entry if you want to hide its skills after disabling it.

## Manual handoffs

Use `/handoff codex` in Claude or Antigravity, or `$handoff claude` in Codex. Choose `claude`, `codex` or `agy` and optionally describe what to focus on. The selected CLI must be installed and signed in on the same machine.

The shared skill writes a redacted Markdown checkpoint to a private temporary file. Herdr Core launches the receiver in the current directory with the source space label and no tab label, so it gets a separate tab when the space is visible. Outside a space, attach with `hc attach <address>`. The receiver survives the source session exiting. Check the receiver before retrying a failed launch. Remove the temporary checkpoint after the receiver has read it.

The installer excludes Matt Pocock’s two handoff skills from new downloads. On older installs, check for previously downloaded copies under `~/.agents/skills` if duplicate commands appear. Run `python3 tests/test_handoff.py` for offline handoff tests.

## Installing via an agent

If the user opens Claude Code, Codex or Antigravity inside `agentDots/` and asks to install this setup:

1. Check which target they want (all three, `--codex-only`, `--agy-only`, or `--claude-only`).
2. Verify prerequisites are on `PATH`: `git`, `python3` (3.11+ for Codex), `codex` (for Codex plugins), `jq`, `npx` (for upstream skills), `agy` (for Antigravity plugins), `claude` and `bun` (for Claude plugins, MCPs, and `ccstatusline`), plus optional `sqlite3` (used only as a fallback in `statusline.sh` for conversation titles). Report anything missing before proceeding.
3. Preview first with `./install.sh --dry-run` (plus the target flag if requested).
4. Run `./install.sh` with the chosen flags. Note: writing into `~/.codex/`, `~/.gemini/` or `~/.claude/` and fetching upstream skills/plugins over the network requires unsandboxed shell access — ask the user to approve that command rather than skipping steps silently.
5. Verify symlinks resolve and remind the user of the manual post-install steps printed at the end (`~/.unslop/voice/husain/`, Herdr hooks, Figma OAuth).

## Layout

```text
agentDots/
├── AGENTS.md / CLAUDE.md       # This file (CLAUDE.md symlinks to AGENTS.md)
├── install.sh                  # Idempotent installer
├── manifest.json               # Upstream skill repos, plugins, MCPs, and global CLI tools
├── .agents/skills/             # Shared source for custom skills
│   ├── add/
│   ├── commit/
│   ├── adversarial-review/
│   ├── architecture-review/
│   ├── delegate/
│   │   └── references/         # Shared orchestration and one dispatch guide per tool
│   ├── figma-router/
│   ├── handoff/               # Manual transfers through Herdr Core
│   ├── herdr/                 # Reads hc --skill and herdr-app --skill
│   ├── investigate/
│   ├── parallel-research/
│   ├── review/
│   └── video/
├── codex/
│   ├── AGENTS.md              # -> ~/.codex/AGENTS.md
│   ├── config.toml            # Defaults and status line
│   ├── configure.py           # Merge defaults and MCPs into ~/.codex/config.toml
│   ├── statusline.py          # Local MCP footer provider
│   └── themes/tokyonight.tmTheme
├── claude/
│   ├── CLAUDE.md               # -> ~/.claude/CLAUDE.md
│   ├── settings.json.tmpl      # Rendered -> ~/.claude/settings.json (__HOME__ -> $HOME)
│   ├── statusline.py           # -> ~/.claude/statusline.py
│   └── themes/tokyonight.json  # -> ~/.claude/themes/tokyonight.json
└── gemini/
    ├── skills.json             # -> ~/.gemini/config/skills.json
    ├── GEMINI.md               # -> ~/.gemini/GEMINI.md
    ├── configure.py            # Generate ~/.gemini/config/mcp_config.json from manifest.json
    ├── cli-settings.json       # Rendered -> ~/.gemini/antigravity-cli/settings.json
    └── statusline.sh           # -> ~/.gemini/antigravity-cli/statusline.sh (Tokyo Night status line)
```

`ccstatusline` config lives in the sibling repo path `../.config/ccstatusline/` (`settings.json` and `segments.sh`); `install.sh` symlinks it to `~/.config/ccstatusline` and installs the `ccstatusline` binary with `bun add -g ccstatusline`.

## Maintenance rules for agents

- **Edit the source here, not the target:** Modify files under `~/linuxDots/agentDots/` (and re-run `./install.sh --link-only` if you changed a `.tmpl` file or added a new skill folder).
- **Custom skills** live in `agentDots/.agents/skills/<name>/SKILL.md`. Edit the tracked source and refresh the installed copy with `./install.sh --skills-only`.
- **Delegation** uses `delegate/references/orchestration.md` for shared rules. Keep model aliases, dispatch calls and workflow syntax in the matching `claude.md`, `antigravity.md` or `codex.md` beside it. Keep short tool-specific notes in the shared Figma and video skills.
- **Upgrading older installs** requires relinking the old skill paths. Preview with `./install.sh --link-only --dry-run` and run `./install.sh --link-only` for the desired targets. This also refreshes local settings.
- **Adding an upstream skill repo:** Add the repo and active skill list to `manifest.json` under `skillRepos`. Use `targets` for additional Antigravity compatibility paths, then run `./install.sh`.
- **Adding a plugin:** Add `{name, repo, subdir, pluginId}` to `manifest.json` under `plugins`. Claude and Codex share the `name@marketplace` ID. Set `enableInClaude` to `true` to include the plugin and its GitHub marketplace in Claude’s rendered settings. Run `./install.sh`.
- **Adding an MCP server:** Add `{name, transport, url}` to `manifest.json` under `mcps` with transport `http`, then run `./install.sh`.
- **Adding a hook:** Edit `claude/settings.json.tmpl` using `__HOME__` instead of hardcoded home paths, then run `./install.sh --link-only`. Leave Herdr-managed hooks (`~/.gemini/config/hooks.json`, `herdr-agent-state.sh`, `bettr-*`) out of the repo; Herdr writes them when enabled.

## Intentionally excluded (public repo)

Never commit any of the following to `linuxDots`:

- Secrets, API keys, PATs, OAuth tokens, or `.config/zsh/secrets.zsh`.
- Live `~/.codex/config.toml`, authentication, session history, caches and project trust entries. Edit only the public defaults in `codex/config.toml`.
- `~/.claude.json` (mixes runtime state/history with MCPs; MCPs are registered via `claude mcp add` instead).
- `autoMode` in `~/.claude/settings.json` and `trustedWorkspaces` in `~/.gemini/antigravity-cli/settings.json` (contain local project/file paths).
- `~/.unslop/voice/husain/` (personal writing samples; copy privately or regenerate with `/unslop teach`).
- `~/.claude/hooks/herdr-agent-state.sh`, `~/.gemini/config/hooks/herdr-agent-state.sh`, and `~/.gemini/config/hooks.json` (generated and overwritten by Herdr).
- `~/.claude/skills/synced/` and `~/.claude/plugins/synced/` (synced automatically by Claude account).
