# Claude Code dispatch

Inherit the parent’s model and effort by default: omit `model` and `effort` in Agent and workflow calls. Override only when the user explicitly names a model or effort level; never auto-downgrade to weaker models. Label forks as inherited.

- Read-only discovery and codebase search → `subagent_type: "Explore"`. Web research, implementation, and verification → `general-purpose`. Do not use `fork` for independent work: it inherits the full transcript.
- Parallel implementation that edits files → `isolation: "worktree"`.
- Launch a wave as several Agent calls in one message. Children run in the background and notify on completion; do not poll. Send follow-ups with SendMessage.
- Web research → WebSearch and WebFetch. Search with `mode: "standard"` by default and `mode: "extended"` for niche, very recent, price or availability, or multi-step questions, or when a standard result is thin, off-target, or possibly outdated. Send planned searches in one turn, and fetch the primary page instead of citing a search snippet. Include these rules in web research assignments.

## Workflow mode

Use the Workflow tool instead of separate Agent calls when the user asks for deep, exhaustive, or thorough work, or asks for a workflow. A skill that reads this contract counts as the opt-in the Workflow tool requires, but only under those conditions; otherwise use Agent calls.

- Load `workflow-authoring` before writing the script.
- Use `pipeline()` so each item moves to verification as soon as its own stage finishes. Use a barrier only to deduplicate across all results before verification, or to skip verification when nothing was found.
- Omit `agent()`'s `model` option unless the user explicitly requested a different model, and give find and verify stages a `schema`.
- Stay within the session's workflow size guideline, and `log()` any coverage the workflow drops.
- A deep web research stage runs the built-in `deep-research` workflow: `Workflow({ name: "deep-research", args })` when the run is web-only, otherwise `workflow("deep-research", question)` inside the script. Fold related web questions into one refined question, asking 2–3 clarifying questions first if it is underspecified.
