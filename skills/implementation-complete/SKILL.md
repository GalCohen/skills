---
name: implementation-complete
description: Mandatory final check for software implementation tasks. Invoke before declaring code complete, validated, ready for review, or ready for the next phase. Skip research, diagnosis, planning, and reviews that make no changes.
license: Internal
metadata:
  version: "2.3"
  category: quality
---

# Implementation Complete

Work through these steps in order. Whenever you find a task-related defect, fix it, rerun the failed check, and repeat any checks the fix could invalidate, including any affected outcome verification. Continue until the work is complete or a genuine blocker remains.

## 1. Establish scope

Re-read the original request and subsequent instructions. Identify what must be true for the task to be complete and how you can observe it.

Inspect staged, unstaged, and untracked files, plus commits made during the task. Distinguish your work from pre-existing changes and preserve unrelated work.

Read the repository's guidance and CI configuration to identify the applicable checks and how to run them. Prefer the project's documented commands.

## 2. Review once

Skip review for trivial changes, when the user declines it, or when the current implementation has already been reviewed. Use the conversation or handoff to establish review history. Count a prior `code-review-changes` run as complete once all required reports were read and triaged. Never infer review from leftover files or a clean working tree.

If nontrivial uncommitted changes still need review, run `code-review-changes` through triage and accepted fixes. For unreviewed commits, use the project's committed-range or PR review workflow. If required review is unavailable, report the gap.

Fixes made during review or validation stay in this completion cycle. They do not trigger another review.

## 3. Check completeness

Compare the implementation with each requirement. Confirm that new files and dependencies are included in the right build targets. Check affected contracts, their consumers, and compatibility with existing data.

Look for missing tests, debug code, secrets, and accidental changes. Check for orphaned references and assets after renames or removals. Update affected documentation, examples, and comments using the project's conventions.

## 4. Validate

Run the project's applicable static checks, build affected targets and dependents, and run the full applicable test suite, including configured coverage checks. Focused tests provide early feedback but do not replace the full suite.

Inspect changes made by formatters or generators and rerun affected checks. Investigate failures before attributing them to the environment or pre-existing issues. If a required check is blocked, run the strongest available substitute and record what remains unverified.

## 5. Verify outcomes

Exercise the changed behavior against the original request. Capture and inspect evidence that demonstrates the result. Choose the method that best shows what changed.

For a visual change, take a screenshot of the relevant state. Record a short video when motion or interaction matters. For a regression fix, demonstrate that the failing case now succeeds. An existing test can serve as evidence when it directly demonstrates the outcome.

Keep evidence safe to share and accessible to the user. If you cannot observe the outcome directly, explain the gap.

## 6. Clean up

Remove temporary artifacts you created for this task, including intermediate plans, scratchpad documents, probes, diagnostic scripts, disposable caches, and unused captures. Check temporary locations you used outside the repository too.

Preserve deliverables, verification evidence, shared caches, and anything whose ownership or purpose is uncertain. Inspect the final diff and working tree for omissions or unintended changes.

## 7. Report

Confirm every requirement is addressed. Declare completion only when review was satisfied or legitimately skipped, required checks passed on the final implementation, and no known task-related defect or required decision remains.

Summarize the outcome and share useful evidence. Report review status, check results, and any deferred findings or remaining risks. Identify skipped or blocked checks and explain why. If required verification is missing, state exactly what remains unverified.
