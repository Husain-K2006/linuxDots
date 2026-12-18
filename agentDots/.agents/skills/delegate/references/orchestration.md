# Orchestration contract

Read this contract when coordinating work. Leaf workers follow their assignment without loading orchestration workflows or delegating again unless the coordinator explicitly assigns further delegation.

## Choose the active tool

Check the session’s delegation permissions first. Read only the matching guide before dispatch, including when a review, research or investigation skill links here directly.

- [Claude Code](claude.md)
- [Antigravity](antigravity.md)
- [Codex](codex.md)

Identify the tool from the running session, not the selected model or the path of a symlink. If delegation is unavailable or disallowed, follow the serial fallback below.

## Dispatch decision and scaling

Delegate when independent work, context isolation, independent reasoning, specialized investigation, or lower total execution cost provides a concrete benefit. Execute directly when coordination costs more than the work. Batched tool calls can handle simple parallel searches without additional agents.

Choose workstreams by responsibilities, execution paths, trust boundaries, or independent hypotheses, not arbitrary file slices. Size them using repository size, coupling, services, packages, languages, critical paths, security risk, task difficulty, and coordination overhead. Subdivide a complex subsystem only where responsibilities separate cleanly.

Maintain a compact ledger: assignment, perspective or hypothesis, owner, model, effort, state, evidence, and coverage. Include cross-component interactions with an explicit owner. Mark work pending, running, complete, blocked, or deferred with a reason. The ledger can stay in the coordinator's context; it does not require a file.

Inspect runtime concurrency and existing activity. Respect any limit that counts the coordinator or other agents. Launch useful assignments up to available capacity, then process the pending queue in waves. If capacity is unknown, start conservatively and adjust to observed limits. Never treat a capacity error as completed coverage or retry spawning in a busy loop.

Reassess when results arrive. Add targeted work for newly discovered high-risk paths or material contradictions. Stop redundant investigations once evidence settles their question; keep unrelated pending coverage accounted for. Resolve failed or missing reports by a focused retry, reassignment, or direct work, and disclose anything still incomplete. A fixed minimum or maximum agent count is not a coverage plan.

## Assignment contract

Give each child:

- Objective, scope, assigned subsystem or files, and exclusions.
- Relevant architecture, interfaces, symptoms, or primary sources; avoid full transcript inheritance when isolated context is supported.
- Applicable instruction paths, target revision and working-tree context, and permission or resource constraints.
- Expected output: concise conclusions, exact evidence references, verification, uncertainty, and coverage. Findings use the active review or investigation schema.
- Completion criterion and escalation rule for discoveries outside ownership.

Share a concise reconnaissance summary so each child does not map the whole system again. Keep implementation ownership disjoint. Serialize tests that share databases, ports, caches, fixtures, or external services, or isolate those resources first. Read-only workers do not edit source or fix findings.

Wait using the exposed event or completion mechanism while no local work remains. Collect all assigned results before claiming completion. Use follow-ups to clarify an existing assignment rather than launching a duplicate.

## Model routing

Honor explicit user choices within session limits. Use the active tool’s guide to map these tasks to available models or effort levels.

- **Discovery** covers file searches, mapping, bounded extraction and simple documentation lookups.
- **Analysis** covers architecture review, bug discovery, routine consolidation, focused fixes, documentation research and straightforward comparisons.
- **Verification and complex work** covers checking substantive findings, incident diagnosis, conflicting evidence, difficult tradeoffs and changes across subsystems. Reassess a local fix if its scope grows. Judge complexity by coupling and reasoning demands.

For reviews, use the analysis tier for discovery and the verification tier for substantive candidates when the tool allows selection. Group related candidates by root cause. Give each verifier a neutral question, source, requirements and raw evidence. Check reachability, impact, supporting and contrary evidence, and confidence. Keep verification read-only. Skip it when there are no substantive candidates. Reject unsupported findings or state the uncertainty.

Before dispatch, briefly explain each distinct model or effort choice. Summarize the choices and reasons by assignment at completion. Label inherited models accurately. For direct execution report the current model if known and state that no child was selected.

## Workflow mode

For deep, exhaustive or thorough work, or an explicit workflow request, use the active tool’s workflow instructions. Establish scope, target and the list of questions, hypotheses or workstreams first. Run one coordinated workflow. Composed skills contribute stages to it. Keep dependent stages ordered, record skipped coverage and synthesize the result in the coordinator.

Include the applicable documentation and web research rules in each assignment. Use Context7 for library documentation when available. Batch related searches and verify claims against primary sources.

## Composition and fallback

Read referenced instructions before using their workflow. Expand only the active branch. Resolve links relative to the containing file; pass absolute instruction paths to children. If a required reference is missing, search the installed skill catalog for that skill, verify its identity, and disclose any remaining missing workflow rather than silently dropping it.

The top-level coordinator owns the queue. A composed skill runs as a workflow or leaf assignment, not a second coordinator spawning the same work. Do not recursively invoke `delegate` from its composed skills or create nested delegation loops.

When native subagents are unavailable, use the same assignments serially in the current agent. Keep review perspectives and hypotheses distinct, but disclose that execution was neither parallel nor independent. Preserve coverage and verification obligations. Do not edit global configuration, define custom agents, or require third-party MCP servers to enable these workflows.
