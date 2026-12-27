# skills

My personal collection of agent skills

## Installation

- skills.sh:
```
npx skills add https://github.com/GalCohen/skills
```

- or copy & paste into your `./claude/skills/`,  `./agents/skills/`, etc.

## Current Skills

### Code Comments

- Invoke automatically when writing, editing, reviewing, or pruning code comments and developer documentation.
- Defines what earns a comment, where removed context belongs, and how to keep comments concise, durable, and resistant to drift across coding projects.

### Test Writing

- Invoke automatically when writing, maintaining, debugging, or reviewing automated tests.
- Explains how to write reliable tests by controlling time and randomness, isolating shared state, and choosing assertions that catch regressions and survive refactors.

### Implementation Complete

- Invoke directly with `implementation-complete`.
- A mandatory completion gate that discovers and runs the project's own review, build, static-check, test, documentation, cleanup, and runtime validation workflow before an agent declares implementation work done.
- Triggers automatically when implementation work is being finalized. If the task's changes have not been reviewed, it invokes `code-review-changes` once before validating the settled result.

### Code Review Changes

- Invoke directly with `code-review-changes`.
- Runs three reviewers in parallel for code, comments and documentation, and tests. The implementation agent triages findings and applies accepted fixes.
- Triggers proactively once the implementation is believed working and before the completion gate, while enforcing a one-review budget that prevents recursive review/fix loops.
- Requires `code-comments` for documentation review and `test-writing` for test review.

### Hand Off

- Invoke manually with `handoff`
- Generates a doc describing all the work so far, findings, next steps, etc. that can be handed off to a human or agent and saves it locally so that it can be committed to version control. Perfect capturing everything after a long debugging or research session where you want just the right context to persist and aren't sure the regular context compaction will do. Plus, this way you can view the file, edit it, commit it, etc.
- Triggered automatically when telling the agent to hand off / pass along everthing to another agent.

### Complete Pull Request

- Invoke manually with `complete-pull-request` or provide a PR and ask the agent to finish, finalize, revive, unblock, or shepherd it.
- Independently validates that the problem is still real and the proposed direction is correct before changing the PR. If valid, it updates the branch with its base, resolves conflicts and necessary feedback, fixes relevant CI issues, runs the project validation, and reports whether the PR is genuinely merge-ready.
- Stops before mutation when the PR premise is obsolete, the approach is wrong, or a product/security/scope decision is required.

## Routines, Automations, and Loops

### Bug Hunt

- Invoke directly with `bug-hunt [area]` or from a scheduled maintenance routine, at whatever cadence the project wants.
- Searches for bugs. Each run works through prioritized stages: previously flagged candidates, recent changes, one rotating technique, then seam × lens cycling. Parallel sub-agents do the hunting, and a skeptic sub-agent tries to refute every candidate.
- Files bugs only, up to three per run, each with a confidence level and enough evidence for another human or agent to act on. It keeps a project map and run ledger in the project's own issue tracker.

### Increase Unit Test Coverage

- Invoke directly with `increase-unit-test-coverage` or from a scheduled maintenance routine.
- Selects one high-value coverage gap, verifies it is neither already tested nor duplicated by open work, and adds a small, meaningful unit-test improvement.
- Records coverage evidence, validates the change, and—where the repository workflow and access permit—creates a tracking issue and pull request. Reports and stops instead when the gap exposes a defect or unclear behavior.

### Skill Drift Sweep

- Invoke directly with `skill-drift-sweep [skill-name]` or from a scheduled maintenance routine.
- Selects one agent skill and audits it against the current codebase in both directions: whether its claims still hold and whether its guidance matches current practice.
- Corrects confirmed stale guidance, reports code drift or human decisions without guessing, and—where the repository workflow and access permit—creates the relevant issue and pull request.
