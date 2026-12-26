# T3 Code dispatch

Use `delegate_task` for all delegation in T3 Code. Do not use native subagent tools (`invoke_subagent`, Claude `Agent`, Codex `spawn_agent`), and do not use `t3_thread_launch` or `create_threads` for delegation (those create top-level threads only when the user asks for a new thread).

Inherit the parent’s provider, model, and options by default by omitting `target`. Never auto-route or downgrade children to weaker models. Set `target` (and `target.options`) only when the user explicitly names another provider, model, or option. If a requested provider or model is unavailable, say so instead of switching unasked or falling back to native tools.

- Call `orchestrator_capabilities` once per thread before the first `delegate_task`. Call it again only after an error or a user-named provider change.
- Default to `mode: "async"`. Launch a wave as multiple `delegate_task` calls in one turn; use `mode: "wait"` only when the current turn needs the result immediately.
- Use `isolation: "worktree"` for parallel file edits or separate checkouts, and `isolation: "shared"` for read-only work. Never create a child’s checkout or worktree in the shell or inside `task`.
- Omit `runtimeMode` by default so the child inherits the parent’s runtime mode. Set it only when the user asks for a supervised child.
- Follow the `next` guidance returned by a running delegate. Do not poll `task_status`, sleep, or set watchers while waiting for completion.
- Send follow-ups to an existing delegate with `t3_thread_send` (using its `childThreadId`). Stop a delegate you replace or no longer need with `task_cancel`; never call `t3_thread_interrupt` on a `childThreadId`.
- When dispatching a reviewer in a separate worktree, give it a reachable commit or patch. For remote review of unpushed work, include the complete local `git diff --binary` against the base, plus any new files and uncommitted edits, in the task or follow-up.

## Workflow mode

Use Workflow mode only when the user explicitly asks for it. Otherwise coordinate multi-stage or deep work with `delegate_task` waves.
