---
name: code-review-changes
description: Review task-relevant uncommitted changes when asked to check the current diff or once implementation is working, before final validation, commit, or PR creation. Triage findings and apply accepted fixes. Skip active iteration, trivial diffs, and reviews of commits, branches, or existing PRs.
license: Internal
compatibility: Requires `code-comments` for comment and documentation review and `test-writing` for test review.
metadata:
  version: "1.5"
  category: quality
---

# Code Review Changes

Get three independent reviews of the same changes. You own the decision to act on each finding.

## 1. Establish scope

Check the conversation or handoff for a completed review. A review is complete only after all three reports have been read and triaged. Leftover reports and timestamps cannot establish this. If history is unclear and a nontrivial uncommitted task diff remains, review it once.

If review is complete, return unless the user explicitly requests another pass or the implementation has materially changed. Review and validation fixes do not restart review.

Inspect the working tree. Identify the requested behavior, task-relevant staged, unstaged, and untracked changes, and any exclusions. Protect unrelated user changes, including those within edited files.

## 2. Start three parallel reviews

Create a unique directory for this run in the system temporary directory. Give each reviewer the requested behavior, scope, exclusions, shared instructions, their brief below, and the absolute path to their report.

Launch one agent per brief in parallel before waiting for any results. If delegation is unavailable, perform three separate passes yourself and disclose that limitation. Keep the same reporting requirements.

### Shared instructions

Read applicable project guidance. Inspect both staged and unstaged diffs, open in-scope untracked files directly, and read affected files in full. Respect the exclusions. Write only your assigned Markdown report and return its path with a brief summary. State what you inspected and flag anything you could not assess. Explicitly report when there are no findings.

### Code reviewer (`code.md`)

Trace the requested behavior through the affected code and its callers. Check the assumptions that must hold for the change to work. Use these questions where relevant. A risk worth checking becomes a finding only when you can explain how the change creates or exposes it.

- **Correctness.** Does the change satisfy every requirement? What happens at input boundaries, on partial failure, or when an operation is retried?
- **State and resources.** Can concurrent work finish out of order, overwrite newer state, or repeat side effects? Check cleanup on cancellation and error paths.
- **Design.** Does the logic belong at this layer? Look for violations of project conventions, duplicated business rules that can diverge, and unnecessarily public APIs.
- **Compatibility.** Trace changed contracts to downstream consumers. Can existing callers and persisted data still work after an upgrade?
- **Security and privacy.** Follow untrusted input and sensitive data across boundaries. Check authorization, parsing, defaults, and what reaches logs or other users.
- **Performance.** What work grows with input size or request frequency? Ground concerns in a realistic workload.
- **User experience.** Can users complete the flow, recover from errors, and operate changed controls with a keyboard or assistive technology?

Report actionable findings in descending severity. Give the file and line, a concrete scenario, its impact, and a proposed fix. Support each claim with a code path or reproducible observation. Consolidate shared causes and list affected locations. Skip praise, automated style nits, speculative refactors, and prose cleanup.

### Comments and documentation reviewer (`comments.md`)

Read `code-comments` in full and apply it to comments, docstrings, and attached API documentation. Ignore its referral back to this skill. Check other developer documentation for accuracy, clarity, duplication, and likely drift.

Inspect new and edited text. Revisit existing comments beside changed code and documentation that references affected behavior, configuration, or examples. Compare claims with the implementation. Flag discrepancies without assuming which side is wrong.

Give each item a location, a verdict, and a brief reason. Judge each on its merits, even in files full of verbose documentation.

- **Keep** explanations of intent, invariants, and external constraints a reader cannot infer from the code.
- **Revise** useful context that is unclear, outdated, or likely to drift. Supply exact replacement wording or a precise documentation edit.
- **Remove** narration, repeated signatures, change history, and other text that adds no lasting information.

For revisions and removals, quote the original text exactly, including comment markers. For long documents, use the smallest excerpt that identifies the passage. If nothing falls within scope, say so and give no verdicts.

### Test reviewer (`tests.md`)

Read `test-writing` in full and apply it to changed tests and existing coverage of the affected behavior. Check for coverage gaps even when no tests changed. Use the code reviewer's reporting format.

## 3. Triage and apply fixes

Wait for all three reviewers and read their current reports in full. If a report is missing, empty, or incomplete, retry that reviewer once. If it still fails, triage the available findings and report the review as incomplete.

Check each finding against the user's intent and current diff. **Address** valid in-scope issues, **defer** valid out-of-scope issues with a follow-up, or **dismiss** inapplicable findings with a reason. For review-only requests, recommend fixes without editing files. Otherwise, apply routine accepted fixes directly. Ask before making consequential decisions beyond your authority.

Apply code fixes first. Reassess test findings and documentation verdicts against the updated implementation before editing tests or documentation. Preserve explanations of non-obvious constraints.

## 4. Verify and hand off

Inspect the final diff. Confirm accepted fixes resolve the reported problems and unrelated work remains intact. Record review status and summarize fixes, deferred or dismissed findings, and remaining risks.

When called by `implementation-complete`, return for comprehensive validation. For standalone reviews, run focused checks on any edits and share the results and paths to available reports.

Remove temporary files created for this review once they are no longer needed. Retain reports shared with the user or needed for follow-up.
