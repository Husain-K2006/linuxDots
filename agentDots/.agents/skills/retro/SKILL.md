---
name: retro
description: Audit a completed session (coding or non-coding) for agent friction, dead ends, or ignored constraints and propose severity-ranked improvements to skills, checks, tooling, or steering files.
argument-hint: "[optional focus or session note]"
disable-model-invocation: true
---

# Session retrospective

Review how the session went and improve the agent’s environment — skills, automated checks, tooling, or steering files — so the same friction does not recur. Do not redo the session’s task. If the session went smoothly with no real friction, say so and stop.

## 1. Audit the session

Inspect the current session (and any focus or notes passed as arguments) for concrete failure or friction points:

- Wasted searches or too many tool calls to find a file, command, or domain fact
- Repeated dead ends, wrong assumptions, or avoidable mistakes
- User corrections that should have been prevented automatically or by instructions
- Tool calls that returned noisy/expensive output or lacked needed read-only data
- Existing rules in skills or steering files that were ignored, ambiguous, contradictory, or dead weight

## 2. Map each finding to the narrowest durable fix

Prefer deterministic checks over prose, and task-local files over global steering files. Never assume a coding-only file like `CODING_STANDARDS.md` exists.

| What went wrong | Target fix |
| --- | --- |
| **Mechanical mistake** a script or tool could catch | Add or tighten an automated check (validator script, test, lint/type check, hook, or CI check). |
| **Workflow or domain mistake** (coding, research, alpha submission, ops, etc.) | Update the governing **skill**, runbook, or workflow checklist. |
| **Navigation friction** (hard to locate a file, fact, or command) | Add a short navigation pointer in a file the agent already reads (`AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, or the relevant skill). |
| **Tool economy or access gap** | Narrow or replace the expensive call, or surface the missing read-only signal/log. |
| **Steering bloat or no-op rules** | Delete stale rules or move task-specific rules out of global steering files into the relevant skill or project doc. |

## 3. Present ranked candidates

Return 1–5 concrete candidates ordered by impact (highest first). For each candidate, state:

1. **What happened** — the specific friction or mistake from the session.
2. **Proposed change** — exact target file (or check) and the tight edit, including anything to delete.
3. **Why this layer** — why it belongs in a check, skill, or steering file rather than elsewhere.

## 4. Confirm before editing

Make no edits until the user chooses which candidates to apply. When editing a skill, `AGENTS.md`, `CLAUDE.md`, or `GEMINI.md`, read and follow the `writing-for-agents` skill to keep the wording concise and durable.
