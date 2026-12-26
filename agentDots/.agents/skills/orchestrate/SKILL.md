---
name: orchestrate
description: Execute a vetted plan or multi-part goal end-to-end using a thin conductor, bounded fresh-worker waves, worktree isolation, real verification checks, and a final cross-model second opinion.
argument-hint: "[plan path or goal] [max=N|serial]"
disable-model-invocation: true
---

# Orchestrate

Act as a thin conductor that turns a settled plan into verified changes using fresh, bounded workers. Read and follow [orchestration.md](../delegate/references/orchestration.md) (and its active tool guide — [t3-code.md](../delegate/references/t3-code.md) in T3 Code) for all dispatch, isolation, and inherit-by-default model rules.

## 1. Validate the input

Accept a plan file, spec, or concrete multi-part goal. If scope, interfaces, or acceptance criteria are too vague to assign file ownership and checks safely, stop and ask 2–3 tight questions (or suggest running `grilling` / `writing-plans` first) rather than guessing.

## 2. Build the wave table and wait for "go"

Break the plan into atomic tasks grouped into dependency waves:

- Give parallel tasks strictly **disjoint file ownership**.
- Serialize shared files, schemas, configs, and generated artifacts into their own wave.
- Define a concrete local verification check for each task and a repo-level check (tests, typecheck, build, or lint) for integration.

Present a compact table to the user and **wait for explicit approval ("go") before spawning any worker**:

| Wave | Task | Owned files | Local check | Concurrency |
| --- | --- | --- | --- | --- |

Include the planned concurrency cap (default: at most 2–3 workers running at once; `serial` / `max=1` runs one at a time) so the user can adjust it (e.g., `"go, max 2"` or `"go, serial"`) before anything runs.

## 3. Dispatch bounded waves

Keep the conductor’s context thin — do not write implementation code yourself or pull huge diffs into the coordinator unless resolving a merge conflict.

- **Concurrency cap:** Run at most **2–3 workers concurrently** by default (or the user’s `max=N` / `serial` limit) to protect rate limits and keep integration clean. If a wave has more tasks than the cap, run it in sub-batches.
- **Isolation:** In T3 Code, use `delegate_task` with `isolation: "worktree"` for parallel file edits and `isolation: "shared"` for strictly sequential single-task waves.
- **Fresh worker brief:** Give each worker only its task spec, owned files, interface contracts, and local verification command — never the full chat history. Instruct workers to edit only their owned files, run their local check, and return a concise summary with commit/diff and check output.
- Wait for the batch to finish per the active tool’s completion mechanism; do not poll.

## 4. Integrate, verify, and enforce the retry cap

After each wave finishes:

1. Integrate the wave’s changes in order and resolve any minor merge friction in the coordinator.
2. Run the repo’s real verification commands (tests, typecheck, build, lint) after integration.
3. **Retry cap (2 attempts per task):** If a task or check fails, feed the exact failure output to a targeted fix (via `t3_thread_send` or a fresh worker). Never weaken tests or skip checks to get green.
4. If a task still fails after 2 retries, stop cleanly, preserve the working state, and follow [handoff](../handoff/SKILL.md) to write a checkpoint explaining what landed, what failed, and why.

## 5. Final cross-model verification (`second-opinion`)

Once all waves are integrated and repo checks pass, read and run [second-opinion](../second-opinion/SKILL.md) against the original plan, the full integrated diff, and the verification output.

- Verify any raised findings against the codebase before acting.
- Fix confirmed defects (within the retry cap) and re-run repo checks.
- If no second model family is available, run an independent same-family read-only review instead and note that in the final report.

## 6. Report

Summarize:
- What landed (tasks completed, key files/commits)
- Exact verification commands run and their results
- `second-opinion` reviewer model, findings caught, and adjustments made (or clean verdict)
- Any remaining risks or deferred items

Never push. Commit only if the user explicitly asked (following [commit](../commit/SKILL.md)).
