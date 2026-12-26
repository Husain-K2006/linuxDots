# Antigravity dispatch

Inherit the coordinator’s model by default: omit `Model` (or pass `Model: "inherit"`) in `invoke_subagent`, and omit `model` in workflow calls. Override only when the user explicitly names a model; never auto-downgrade to weaker models.

- Read-only codebase search, file inspection, and web search → `invoke_subagent` with `TypeName: "research"` (read-only sandbox with `read_file` and `search_web`; no shell network access). Implementation, shell-based verification, and MCP tool calls → `TypeName: "self"` (or `define_subagent` when a custom read-only/write tool mix is needed).
- Give every subagent a distinct, descriptive `Role` (2–5 words).
- Parallel implementation that edits files → `Workspace: "share"` (shared repository working copy, worktree-style) or `Workspace: "branch"` (isolated clone). Readers and verifiers keep default `Workspace: "inherit"`.
- Launch a wave as several `invoke_subagent` calls in one turn. Subagents run in the background and wake the coordinator when done; do not poll. Send follow-ups with `send_message` using the returned `conversationId`.
- Web and documentation research → use the `context7` MCP (`resolve-library-id`, then `query-docs`, via `TypeName: "self"`) for library and framework documentation; use `search_web` for general web research. Batch planned searches in one turn and verify against primary sources rather than citing a single thin snippet. Include these rules in web research assignments.

## Workflow mode

Use `run_workflow` instead of manual `invoke_subagent` waves when the user asks for deep, exhaustive, or thorough work, asks for a workflow, or when orchestration requires programmatic fan-out, staged pipelines, or aggregation.

- Load the built-in `run-workflow` skill before writing the script.
- Group stages with `phase(name)`. Use `parallel(items, fn)` for concurrent fan-out and `pipeline(items, fn)` for ordered per-item stages. Note that `parallel` cancels remaining tasks if one fails, so validate inputs and guard optional steps.
- Omit `model` in `agent(...)` unless the user explicitly requested a different model, set `type_name="research"` for read-only workers or `"self"` for write/verification/MCP workers, set `workspace="share"` or `"branch"` for parallel edits, set a descriptive `role`, and always pass a JSON `schema` (workflow agents must return via `finish`).
- Log any skipped or dropped coverage with `log()`.
- For deep web research stages, fan out focused `agent(..., type_name="research", ...)` calls with `search_web` (or `type_name="self"` with `context7` for library docs), folding related web questions into a structured question set first.
