---
name: second-opinion
description: Use when a non-trivial plan, architectural decision, risky diff, or stuck bug diagnosis would benefit from an independent check by a different model family.
argument-hint: "[provider/model] [focus]"
---

# Second opinion

Get an independent, read-only review from a different model family to catch blind spots and single-model bias.

## When to use

Invoke after drafting a non-trivial implementation plan, before a risky or cross-cutting change, after a substantive diff, or when stuck on a diagnosis. Skip for trivial edits, single-file tweaks, or simple lookups.

## Choose the reviewer

1. Check `orchestrator_capabilities` (once per thread, unless a provider error occurred) to inspect available providers and models.
2. **Optional user override:** The user may optionally specify a provider, model, or both (e.g., `/second-opinion codex`, `/second-opinion claude opus check the migration plan`). Match their choice against `orchestrator_capabilities`; if unavailable, say so and stop instead of switching unasked.
3. **Default (no override):** Automatically pick a strong model from a **different model family** than the current session (e.g., Gemini ↔ GPT/Codex ↔ Claude). Never pick a weak or mini tier model for a second opinion.
4. If T3 Code orchestration tools are absent or no other model family is available, say so and stop rather than silently reviewing with the same model family or shelling out to an external CLI.

## Dispatch

Call `delegate_task` with:

- `role: "review"`
- `isolation: "shared"` (read-only; never edit files)
- `mode: "async"` by default (`"wait"` only if this turn needs the verdict before proceeding)
- `target: { providerInstanceId, model }` set to the chosen cross-family model
- Omit `runtimeMode`

Keep the brief neutral and evidence-first:

- Provide the raw artifact (the full plan or file path, the diff or target files, or the bug symptoms, logs, and repro steps) plus the user's goal and constraints.
- Omit self-justification, confidence claims, and leading prompts.
- Include this instruction verbatim: *"Review this independently and read-only. You do not need to invent issues; a clean result is valid. Report only concrete flaws, blind spots, missing edge cases, wrong assumptions, or simpler alternatives, each backed by exact evidence."*
- If the reviewer runs on a remote environment against unpushed local changes, include the full `git diff --binary` plus new and uncommitted files in the task.

Do not poll `task_status`; wait for completion per the delegate's `next` guidance.

## Adjudicate and report

Verify every raised point against the codebase or requirements before acting. Do not accept or dismiss findings blindly.

- Revise the plan or fix confirmed issues before presenting or executing, or surface genuine tradeoffs for the user to decide.
- Report which model provided the second opinion, any concrete disagreements or blind spots it caught, and what changed (or note that it came back clean).
