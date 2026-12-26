---
name: code-review-changes
description: Review task-relevant uncommitted changes when asked to check the current diff or once implementation is working, before final validation, commit, or PR creation. Triage findings and apply accepted fixes. Skip active iteration, trivial diffs, and reviews of commits, branches, or existing PRs.
license: Internal
compatibility: Requires the `code-comments` skill for the comment and documentation review.
metadata:
  version: "1.4"
  category: quality
---

# Code Review Changes

Get two independent reviews of the same changes. You own the decision to act on each finding.

## 1. Establish scope

Check the conversation or handoff for a completed review. A review is complete only after both reports have been read and triaged. Leftover reports and timestamps cannot establish this. If history is unclear and a nontrivial uncommitted task diff remains, review it once.

If review is complete, return unless the user explicitly requests another pass or the implementation has materially changed. Review and validation fixes do not restart review.

Inspect the working tree. Identify the requested behavior, task-relevant staged, unstaged, and untracked changes, and any exclusions. Protect unrelated user changes, including those within edited files.

## 2. Start both reviews

Create a unique directory for this run in the system temporary directory. Assign separate absolute paths for `code.md` and `comments.md`. Give each reviewer the requested behavior, scope, exclusions, assigned path, shared instructions, and their brief below.

Launch both reviewers in parallel before waiting for either. If delegation is unavailable, perform two separate passes yourself and disclose that limitation. Keep the same reporting requirements.

### Shared instructions

Read applicable project guidance. Inspect both staged and unstaged diffs, open in-scope untracked files directly, and read affected files in full. Respect the exclusions. Write only your assigned Markdown report and return its path with a brief summary. State what you inspected and flag anything you could not assess. Explicitly report when there are no findings.

### Code reviewer

Assess whether the implementation meets the request. Look for concrete failure cases, architectural or project convention violations, security and accessibility regressions, and gaps in test coverage. Leave prose cleanup to the other reviewer.

Rank findings by severity. For each, give the file and line, the conditions that expose the problem, its impact, and a concrete fix. Consolidate repeated causes. Omit automated style checks and speculative refactors.

### Comments and documentation reviewer

Read `code-comments` in full and apply it to comments, docstrings, and attached API documentation. Ignore its referral back to this skill. Check other developer documentation for accuracy, clarity, duplication, and likely drift.

Audit every added or edited item and any existing text whose meaning depends on changed code. For each, give its location, a **Keep**, **Revise**, or **Remove** verdict, and a brief reason. For proposed edits or removals, quote the original text exactly, using a short excerpt for long documents. Supply replacement wording or a precise edit for each revision. Flag discrepancies between code and prose without assuming which is correct.

## 3. Triage and apply fixes

Wait for both reviewers and read both current reports in full. If a report is missing, empty, or incomplete, retry that reviewer once. If it still fails, triage the available findings and report the review as incomplete.

Check each finding against the user's intent and current diff. **Address** valid in-scope issues, **defer** valid out-of-scope issues with a follow-up, or **dismiss** inapplicable findings with a reason. For review-only requests, recommend fixes without editing files. Otherwise, apply routine accepted fixes directly. Ask before making consequential decisions beyond your authority.

Apply code fixes first. Then locate and reassess each documentation verdict against the updated implementation. Preserve explanations of non-obvious constraints.

## 4. Verify and hand off

Inspect the final diff. Confirm accepted fixes resolve the reported problems and unrelated work remains intact. Record review status and summarize fixes, deferred or dismissed findings, and remaining risks.

When called by `implementation-complete`, return for comprehensive validation. For standalone reviews, run focused checks on any edits and share the results and paths to available reports.

Remove temporary files created for this review once they are no longer needed. Retain reports shared with the user or needed for follow-up.
