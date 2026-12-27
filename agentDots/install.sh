#!/usr/bin/env bash
# Idempotent bootstrap for Antigravity (~/.gemini), Claude Code (~/.claude), and Codex (~/.codex).
# Safe to run on a fresh machine or repeatedly on an existing setup.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MANIFEST="$SCRIPT_DIR/manifest.json"
TIMESTAMP="$(date +%Y%m%d-%H%M%S)"
BACKUP_ROOT="$HOME/.local/state/agentDots-backups/$TIMESTAMP-$$"

DRY_RUN=0
LINK_ONLY=0
SKILLS_ONLY=0
SKIP_MCPS=0
SKIP_PLUGINS=0
DO_CLAUDE=1
DO_AGY=1
DO_CODEX=1
EXTRA_CLAUDE_DIRS=()

usage() {
  cat <<'EOF'
Usage: ./install.sh [options]

Options:
  --agy-only       Only install and link Antigravity (~/.gemini) setup
  --claude-only    Only install and link Claude Code (~/.claude + ccstatusline) setup
  --claude-dir DIR Additional Claude config directory to sync (repeatable; T3 Claude dirs are auto-discovered)
  --codex-only     Only install and link Codex (~/.codex) setup
  --skills-only    Refresh local skill copies and links without downloads or settings changes
  --link-only      Only link tracked configs/skills and render templates (offline)
  --skip-plugins   Skip installing upstream plugins (ponytail, superpowers)
  --skip-mcps      Skip MCP configuration for every tool
  --dry-run        Print actions without modifying files or running installs
  -h, --help       Show this help
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --agy-only) DO_CLAUDE=0; DO_CODEX=0 ;;
    --claude-only) DO_AGY=0; DO_CODEX=0 ;;
    --claude-dir)
      if [[ $# -lt 2 || -z "$2" ]]; then
        echo "Error: --claude-dir requires a path." >&2
        exit 2
      fi
      EXTRA_CLAUDE_DIRS+=("$2")
      shift
      ;;
    --codex-only) DO_CLAUDE=0; DO_AGY=0 ;;
    --link-only) LINK_ONLY=1 ;;
    --skills-only) SKILLS_ONLY=1; LINK_ONLY=1 ;;
    --skip-plugins) SKIP_PLUGINS=1 ;;
    --skip-mcps) SKIP_MCPS=1 ;;
    --dry-run) DRY_RUN=1 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
  shift
done

if (( DO_CLAUDE + DO_AGY + DO_CODEX == 0 )); then
  echo "Error: --agy-only, --claude-only and --codex-only cannot be combined." >&2
  exit 2
fi

SKIPPED=()
MCP_FAILURES=0

CLAUDE_DIRS=()
if (( DO_CLAUDE )); then
  while IFS= read -r dir; do
    [[ -n "$dir" ]] && CLAUDE_DIRS+=("$dir")
  done < <(python3 - "$HOME" ${EXTRA_CLAUDE_DIRS[@]+"${EXTRA_CLAUDE_DIRS[@]}"} <<'PY'
import json, os, sys

home = os.path.normpath(sys.argv[1])
explicit = sys.argv[2:]
primary = os.path.join(home, ".claude")

dirs = [primary]
seen = {primary}

def add(raw, require_existing):
    if not raw:
        return
    expanded = os.path.normpath(os.path.expanduser(raw))
    if expanded in seen:
        return
    if require_existing and not os.path.isdir(expanded):
        return
    seen.add(expanded)
    dirs.append(expanded)

t3_settings = os.path.join(home, ".t3", "userdata", "settings.json")
if os.path.isfile(t3_settings):
    try:
        data = json.load(open(t3_settings, encoding="utf-8"))
        instances = data.get("providerInstances") or {}
        if isinstance(instances, dict):
            for inst in instances.values():
                if not isinstance(inst, dict) or inst.get("driver") != "claudeAgent":
                    continue
                cfg = inst.get("config") or {}
                if isinstance(cfg, dict):
                    add(cfg.get("homePath"), require_existing=True)
    except Exception:
        pass

for raw in explicit:
    add(raw, require_existing=False)

for d in dirs:
    print(d)
PY
  )
fi

log() { printf '[agentDots] %s\n' "$*"; }

run_cmd() {
  if [[ "$DRY_RUN" -eq 1 ]]; then
    printf '[dry-run] %s\n' "$*"
  else
    "$@"
  fi
}

ensure_dir() {
  local dir="$1"
  [[ -d "$dir" ]] && return 0
  if [[ "$DRY_RUN" -eq 1 ]]; then
    printf '[dry-run] mkdir -p %s\n' "$dir"
  else
    mkdir -p "$dir"
  fi
}

backup_path() {
  local target="$1"
  local rel="${target#"$HOME/"}"
  local backup="$BACKUP_ROOT/$rel"
  ensure_dir "$(dirname "$backup")"
  log "backup: $target -> $backup"
  run_cmd mv "$target" "$backup"
}

link_path() {
  local src="$1"
  local dst="$2"

  if [[ "$DRY_RUN" -eq 0 && ! -e "$src" ]]; then
    log "warn: missing source $src (skipping $dst)"
    return 0
  fi

  if [[ "$dst" -ef "$src" ]]; then
    log "ok: $dst -> $src"
    return 0
  fi

  ensure_dir "$(dirname "$dst")"

  if [[ -e "$dst" || -L "$dst" ]]; then
    backup_path "$dst"
  fi

  log "link: $dst -> $src"
  run_cmd ln -s "$src" "$dst"
}

render_json_template() {
  local src="$1"
  local dst="$2"
  shift 2
  local preserve_keys=("$@")

  ensure_dir "$(dirname "$dst")"

  if [[ "$DRY_RUN" -eq 1 ]]; then
    printf '[dry-run] render %s -> %s (preserve: %s)\n' "$src" "$dst" "${preserve_keys[*]:-none}"
    return 0
  fi

  python3 - "$src" "$dst" "$HOME" "$BACKUP_ROOT" "$MANIFEST" ${preserve_keys[@]+"${preserve_keys[@]}"} <<'PY'
import json, os, shutil, sys

src, dst, home, backup_root, manifest = sys.argv[1:6]
preserve_keys = sys.argv[6:]

raw = open(src, encoding="utf-8").read().replace("__HOME__", home)
desired = json.loads(raw)

if os.path.basename(src) == "settings.json.tmpl":
    for plugin in json.load(open(manifest, encoding="utf-8"))["plugins"]:
        if plugin.get("enableInClaude"):
            plugin_id = plugin["pluginId"]
            marketplace = plugin_id.split("@", 1)[1]
            desired.setdefault("enabledPlugins", {})[plugin_id] = True
            desired.setdefault("extraKnownMarketplaces", {})[marketplace] = {
                "source": {"source": "github", "repo": plugin["repo"]}
            }

if os.path.exists(dst):
    try:
        existing = json.load(open(dst, encoding="utf-8"))
        if isinstance(existing, dict):
            for key in preserve_keys:
                if key in existing and key not in desired:
                    desired[key] = existing[key]
    except Exception:
        pass

rendered = json.dumps(desired, indent=2) + "\n"

if os.path.exists(dst) and not os.path.islink(dst):
    try:
        if json.loads(open(dst, encoding="utf-8").read()) == desired:
            print(f"[agentDots] ok: {dst} (up to date)")
            raise SystemExit(0)
    except (OSError, ValueError):
        pass

if os.path.lexists(dst):
    rel = os.path.relpath(dst, home) if dst.startswith(home + os.sep) else os.path.basename(dst)
    backup = os.path.join(backup_root, rel)
    os.makedirs(os.path.dirname(backup), exist_ok=True)
    shutil.move(dst, backup)
    print(f"[agentDots] backup: {dst} -> {backup}")

with open(dst, "w", encoding="utf-8") as fh:
    fh.write(rendered)
print(f"[agentDots] render: {dst}")
PY
}

install_agy_plugin() {
  local name="$1" url="$2" subdir="$3"
  local dest="$HOME/.gemini/config/plugins/$name"

  if [[ -d "$dest" ]]; then
    log "ok: agy plugin $name already installed"
    return 0
  fi

  if [[ "$DRY_RUN" -eq 1 ]]; then
    printf '[dry-run] git clone --depth 1 %s <tmp> && agy plugin install <tmp>/%s\n' "$url" "$subdir"
    return 0
  fi

  local tmpdir
  tmpdir="$(mktemp -d)"
  if git clone --depth 1 --quiet "$url" "$tmpdir" </dev/null 2>/dev/null; then
    local target="$tmpdir"
    [[ "$subdir" != "." && -n "$subdir" ]] && target="$tmpdir/$subdir"
    log "Installing Antigravity plugin: $name ($url)"
    if ! agy plugin install "$target" </dev/null; then
      SKIPPED+=("agy plugin $name (agy plugin install failed)")
    fi
  else
    SKIPPED+=("agy plugin $name (git clone $url failed)")
  fi
  rm -rf "$tmpdir"
}

install_codex_plugins() {
  local repo plugin_id
  while IFS=$'\t' read -r -u 3 repo plugin_id; do
    run_cmd codex plugin marketplace add "$repo" </dev/null ||
      log "Could not add $repo; checking existing marketplace"
    run_cmd codex plugin add "$plugin_id" </dev/null ||
      SKIPPED+=("Codex plugin $plugin_id (install failed)")
  done 3< <(python3 -c '
import json, sys, pathlib, tomllib
config = pathlib.Path.home() / ".codex/config.toml"
plugins = tomllib.loads(config.read_text()).get("plugins", {}) if config.exists() else {}
for plugin in json.load(open(sys.argv[1]))["plugins"]:
    if plugin["pluginId"] not in plugins:
        print(plugin["repo"], plugin["pluginId"], sep="\t")
' "$MANIFEST")
}

# 1. Rules, settings, themes, statusline & MCP configs
if (( ! SKILLS_ONLY )); then log "Linking rules, configs, theme, and statusline..."; fi

if (( DO_CODEX && ! SKILLS_ONLY )); then
  if [[ "${CODEX_HOME:-$HOME/.codex}" != "$HOME/.codex" ]]; then
    echo "Expected CODEX_HOME=$HOME/.codex. Check your Codex home before installing." >&2
    exit 1
  fi
  ensure_dir "$HOME/.codex"
  register_mcps=$(( 1 - (LINK_ONLY || SKIP_MCPS) ))
  if [[ "$DRY_RUN" -eq 1 ]]; then
    log "preview: merge $SCRIPT_DIR/codex/config.toml into $HOME/.codex/config.toml"
    if [[ "$register_mcps" -eq 1 ]]; then
      log "preview: register local Codex status line provider $SCRIPT_DIR/codex/statusline.py"
      python3 -c 'import json,sys; [print("[dry-run] Codex MCP:", m["name"], m["url"]) for m in json.load(open(sys.argv[1]))["mcps"]]' "$MANIFEST"
    fi
  else
    python3 "$SCRIPT_DIR/codex/configure.py" "$BACKUP_ROOT" "$register_mcps"
  fi
  link_path "$SCRIPT_DIR/codex/AGENTS.md" "$HOME/.codex/AGENTS.md"
  link_path "$SCRIPT_DIR/codex/themes/tokyonight.tmTheme" "$HOME/.codex/themes/tokyonight.tmTheme"
fi

if (( DO_CLAUDE && ! SKILLS_ONLY )); then
  for claude_dir in "${CLAUDE_DIRS[@]}"; do
    link_path "$SCRIPT_DIR/claude/CLAUDE.md" "$claude_dir/CLAUDE.md"
    link_path "$SCRIPT_DIR/claude/statusline.py" "$claude_dir/statusline.py"
    link_path "$SCRIPT_DIR/claude/themes/tokyonight.json" "$claude_dir/themes/tokyonight.json"
    if [[ "$claude_dir" == "$HOME/.claude" ]]; then
      render_json_template "$SCRIPT_DIR/claude/settings.json.tmpl" "$claude_dir/settings.json" "autoMode"
    else
      link_path "$HOME/.claude/settings.json" "$claude_dir/settings.json"
    fi
  done

  # Ensure ccstatusline config from parent linuxDots repo is linked if present
  CCSTATUS_SRC="$(cd "$SCRIPT_DIR/.." && pwd)/.config/ccstatusline"
  if [[ -d "$CCSTATUS_SRC" ]]; then
    link_path "$CCSTATUS_SRC" "$HOME/.config/ccstatusline"
  fi
fi

if (( DO_AGY && ! SKILLS_ONLY )); then
  link_path "$SCRIPT_DIR/gemini/GEMINI.md" "$HOME/.gemini/GEMINI.md"
  if (( ! SKIP_MCPS )); then
    agy_mcp_args=("$BACKUP_ROOT")
    if (( DRY_RUN )); then agy_mcp_args+=(--dry-run); fi
    python3 "$SCRIPT_DIR/gemini/configure.py" "${agy_mcp_args[@]}"
  fi
  link_path "$SCRIPT_DIR/gemini/statusline.sh" "$HOME/.gemini/antigravity-cli/statusline.sh"
  render_json_template "$SCRIPT_DIR/gemini/cli-settings.json" "$HOME/.gemini/antigravity-cli/settings.json" "trustedWorkspaces"
fi

# 2. Upstream installs (skipped with --link-only)
if [[ "$LINK_ONLY" -eq 0 ]]; then
  # 2a. ccstatusline binary via bun (Claude only)
  if [[ "$DO_CLAUDE" -eq 1 ]]; then
    if [[ ! -x "$HOME/.bun/bin/ccstatusline" ]]; then
      if command -v bun >/dev/null 2>&1; then
        log "Installing ccstatusline via bun..."
        run_cmd bun add -g ccstatusline
      else
        SKIPPED+=("ccstatusline (bun not found; run: bun add -g ccstatusline)")
      fi
    else
      log "ok: ccstatusline already installed"
    fi
  fi

  # 2b. Upstream skills from manifest.json
  if command -v npx >/dev/null 2>&1; then
    # The Skills CLI's codex target writes only to ~/.agents/skills.
    skill_args=(-g -y --symlink -a codex)
    while IFS=$'\t' read -r -u 3 -a source_args; do
      repo="${source_args[0]}"
      log "Installing upstream skill repo: $repo"
      run_cmd npx -y skills add "${source_args[@]}" "${skill_args[@]}" </dev/null || SKIPPED+=("skills repo $repo (install failed)")
    done 3< <(python3 -c '
import json, sys
for entry in json.load(open(sys.argv[1]))["skillRepos"]:
    args = [entry["repo"]]
    if entry.get("exclude"):
        args.extend(["--exclude", *entry["exclude"]])
    print("\t".join(args))
' "$MANIFEST")

  else
    SKIPPED+=("upstream skills (npx not found)")
  fi

  # 2c. Upstream plugins (installed directly from GitHub for each selected tool)
  if [[ "$SKIP_PLUGINS" -eq 0 ]]; then
    if [[ "$DO_CODEX" -eq 1 ]]; then
      if command -v codex >/dev/null 2>&1; then
        install_codex_plugins
      else
        SKIPPED+=("Codex plugins (codex CLI not found)")
      fi
    fi

    if [[ "$DO_CLAUDE" -eq 1 ]]; then
      if command -v claude >/dev/null 2>&1; then
        for claude_dir in "${CLAUDE_DIRS[@]}"; do
          while IFS=$'\t' read -r -u 3 repo plugin_id; do
            [[ -n "$repo" ]] || continue
            log "Installing Claude plugin ($claude_dir): $plugin_id ($repo)"
            if [[ "$claude_dir" == "$HOME/.claude" ]]; then
              run_cmd claude plugin marketplace add "$repo" </dev/null || true
              run_cmd claude plugin install "$plugin_id" </dev/null || SKIPPED+=("Claude plugin $plugin_id in $claude_dir (install failed)")
            else
              run_cmd env CLAUDE_CONFIG_DIR="$claude_dir" claude plugin marketplace add "$repo" </dev/null || true
              run_cmd env CLAUDE_CONFIG_DIR="$claude_dir" claude plugin install "$plugin_id" </dev/null || SKIPPED+=("Claude plugin $plugin_id in $claude_dir (install failed)")
            fi
          done 3< <(python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print("\n".join("\t".join((p["repo"], p["pluginId"])) for p in d["plugins"]))' "$MANIFEST")
        done
      else
        SKIPPED+=("Claude plugins (claude CLI not found)")
      fi
    fi

    if [[ "$DO_AGY" -eq 1 ]]; then
      if command -v agy >/dev/null 2>&1; then
        while IFS=$'\t' read -r -u 3 name url subdir; do
          [[ -n "$name" ]] || continue
          install_agy_plugin "$name" "$url" "$subdir"
        done 3< <(python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print("\n".join("\t".join((p["name"], "https://github.com/" + p["repo"] + ".git", p["subdir"])) for p in d["plugins"]))' "$MANIFEST")
      else
        SKIPPED+=("Antigravity plugins (agy CLI not found)")
      fi
    fi
  fi

  # 2d. Claude global MCPs (Antigravity and Codex use their config files)
  if [[ "$DO_CLAUDE" -eq 1 && "$SKIP_MCPS" -eq 0 ]]; then
    if command -v claude >/dev/null 2>&1; then
      for claude_dir in "${CLAUDE_DIRS[@]}"; do
        while IFS=$'\t' read -r -u 3 name transport url; do
          [[ -n "$name" ]] || continue
          log "Registering Claude MCP ($claude_dir): $name ($url)"
          mcp_cmd=(claude mcp add -s user -t "$transport" "$name" "$url")
          if [[ "$claude_dir" != "$HOME/.claude" ]]; then
            mcp_cmd=(env CLAUDE_CONFIG_DIR="$claude_dir" "${mcp_cmd[@]}")
          fi
          if output=$(run_cmd "${mcp_cmd[@]}" </dev/null 2>&1); then
            printf '%s\n' "$output"
          elif [[ "$output" == "MCP server $name already exists in user config" ]]; then
            log "Keeping existing Claude MCP ($claude_dir): $name"
          else
            printf 'Claude MCP registration failed for %s in %s: %s\n' "$name" "$claude_dir" "$output" >&2
            SKIPPED+=("Claude MCP $name in $claude_dir (registration failed)")
            MCP_FAILURES=$((MCP_FAILURES + 1))
          fi
        done 3< <(python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print("\n".join("\t".join((m["name"], m["transport"], m["url"])) for m in d["mcps"]))' "$MANIFEST")
      done
    else
      SKIPPED+=("Claude MCP registration (claude CLI not found)")
    fi
  fi
fi

# 3. Install local skills alongside downloads, then link from one location.
shared="$HOME/.agents/skills"
ensure_dir "$shared"
for skill_dir in "$SCRIPT_DIR"/.agents/skills/*; do
  [[ -f "$skill_dir/SKILL.md" ]] || continue
  name="${skill_dir##*/}"
  dst="$shared/$name"
  if [[ -L "$dst" ]] || ! diff -qr "$skill_dir" "$dst" >/dev/null 2>&1; then
    if [[ -e "$dst" || -L "$dst" ]]; then backup_path "$dst"; fi
    log "install: $skill_dir -> $dst"
    run_cmd cp -R "$skill_dir" "$dst"
  fi
  if (( DO_CODEX )); then link_path "$dst" "$HOME/.codex/skills/$name"; fi
done

if (( DO_AGY )); then
  old="$HOME/.gemini/config/skills/shared"
  if [[ -L "$old" && "$old" -ef "$shared" ]]; then backup_path "$old"; fi
  link_path "$SCRIPT_DIR/gemini/skills.json" "$HOME/.gemini/config/skills.json"
fi

# Include local sources in the preview before their installed copies exist.
if (( DO_CLAUDE || DO_AGY )); then
  for src in "$shared"/* "$SCRIPT_DIR"/.agents/skills/*; do
    [[ -f "$src/SKILL.md" ]] || continue
    name="${src##*/}"
    [[ "$src" == "$shared/$name" || ! -f "$shared/$name/SKILL.md" ]] || continue
    if (( DO_CLAUDE )) && [[ "$name" != synced ]]; then
      for claude_dir in "${CLAUDE_DIRS[@]}"; do
        link_path "$shared/$name" "$claude_dir/skills/$name"
      done
    fi
    if (( DO_AGY )); then link_path "$shared/$name" "$HOME/.gemini/config/skills/$name"; fi
  done
fi

if (( DO_AGY )); then
  # Keep compatibility paths used by Antigravity CLI and skill references.
  while IFS=$'\t' read -r -u 3 skill_name target_key; do
    [[ -n "$skill_name" ]] || continue
    src="$shared/$skill_name"
    [[ -f "$src/SKILL.md" ]] || continue
    case "$target_key" in
      geminiCli)    link_path "$src" "$HOME/.gemini/antigravity-cli/skills/$skill_name" ;;
      geminiLegacy) link_path "$src" "$HOME/.gemini/skills/$skill_name" ;;
    esac
  done 3< <(python3 -c '
import json, sys
d = json.load(open(sys.argv[1]))
for r in d["skillRepos"]:
    for s in r["skills"]:
        for t in r["targets"]:
            print(f"{s}\t{t}")
' "$MANIFEST")
fi

# 4. Summary
echo ""
if (( MCP_FAILURES )); then
  log "Finished with $MCP_FAILURES Claude MCP registration failure(s)."
else
  log "Done."
fi
if [[ -n "${SKIPPED[*]-}" ]]; then
  log "Skipped items:"
  for item in "${SKIPPED[@]}"; do
    printf '  - %s\n' "$item"
  done
fi

if (( SKILLS_ONLY )); then exit 0; fi

echo
log "Manual post-install steps (kept out of git for privacy):"
echo '  Restore ~/.unslop/voice/husain/ privately or teach Unslop your voice.'
if (( DO_CLAUDE || DO_AGY )); then
  echo '  Enable the selected integrations in Herdr to generate its hooks.'
  echo '  Sign in to Figma MCP on first use.'
fi
if (( DO_CODEX )); then
  echo '  Restart Codex to pick up the new settings and skills.'
  if (( register_mcps )); then
    echo '  Run `codex mcp login figma` to authenticate.'
  fi
fi

if (( MCP_FAILURES )); then exit 1; fi
