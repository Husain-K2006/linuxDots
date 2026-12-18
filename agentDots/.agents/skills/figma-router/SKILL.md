---
name: figma-router
description: Use for any Figma task — reading or implementing a Figma design or URL, writing to a Figma file, Slides, FigJam, diagrams, design systems, Code Connect, motion, shaders, or creating a new Figma file. Load before calling any Figma MCP tool.
---

Read the relevant specialist’s `SKILL.md` before calling Figma. Use the directory for the active tool.

- **Claude Code** uses Read on `~/.claude/skills/<name>/SKILL.md`. Figma tools use the `mcp__figma__` prefix.
- **Antigravity** uses `read_file` on `~/.gemini/config/skills/<name>/SKILL.md` and `call_mcp_tool` with `ServerName: "figma"`. Tool schemas live in `~/.gemini/antigravity-cli/mcp/figma/`.
- **Codex** reads `~/.agents/skills/<name>/SKILL.md` and discovers tools on the `figma` MCP server. If authentication fails, run `codex mcp login figma` and retry.

| Task | Specialist |
| --- | --- |
| Call `use_figma` | `figma-use` |
| Call `get_design_context` | `figma-design-to-code` |
| Call `create_new_file` | `figma-create-new-file` |
| Slides or FigJam | `figma-use-slides` or `figma-use-figjam` |
| Generate a design, library or diagram | `figma-generate-design`, `figma-generate-library` or `figma-generate-diagram` |
| Code Connect or code workflows | `figma-code-connect` or `figma-code-workflows` |
| Motion | `figma-implement-motion` or `figma-use-motion` |
| Shaders, plugins, specs or SwiftUI | `figma-shaders`, `figma-generative-plugins`, `figma-spec` or `figma-swiftui` |

Read any sibling skill the specialist calls for in the same directory. Resolve references from that skill’s folder.
