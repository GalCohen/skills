---
name: bug-hunt
description: "Search a codebase for real defects that its tests miss and file up to three of them to the project's issue tracker, keeping a project map and run ledger there between runs. Use only when explicitly invoked or by a scheduled maintenance routine. Files bugs only; does not fix them."
disable-model-invocation: true
license: Internal
metadata:
  version: "1.0"
  category: quality
---

# Bug Hunt

Find real defects in tested code and file them. Bugs that survive a test suite tend to live at
handoffs, where a producer and a consumer were each tested against their own idea of the
contract. Undirected reading rarely finds them, so every run asks a narrow question: this seam
through this lens, or this technique against this critical path.

The only output is filed issues and a ledger entry. Never fix bugs, keep tests or open pull
requests. Probes are throwaway evidence.

## Ground rules

- File at most three issues per run, unless the invocation sets another cap.
- A run that only read code has not looked. It may not report "nothing found" without executed
  probes (section 5).
- Never file security vulnerabilities publicly (section 7).
- Work the way the project's tracker works: use its existing types, labels and conventions, and
  create no new ones.
- If the invocation names an area, stay inside it. If it names an assignee, assign issues to them.

## 1. Orient

Read the repository's guidance and learn how to run a test and a script against the code.
Identify the project's issue tracker. If you cannot tell which one it is or cannot reach it, stop
and report: a run that cannot file has nothing to deliver.

## 2. Ledger

The ledger is the hunt's memory across runs. It holds the project map and one entry per run.
Build it in whatever form suits the tracker and the project's habits. It must be reliably findable
by the next run, editable by the owner, cheap to read (recent entries in full, older ones
skimmed) and quiet for the team. Search for an existing ledger before creating one. If the
tracker offers no sensible home for it, report that and stop.

## 3. Map

If there is no map, building one is this run's main job; see
[references/project-map.md](references/project-map.md). Prove the probe harness with at least one
executed probe before recording it. Later runs update any part of the map that has drifted, and
an owner's edits take precedence over your inferences.

## 4. Plan

Work through the stages in order until the run has a full load:

1. **Carried work:** candidates the last entry carried over, and earlier issues from this hunt
   still at low or medium confidence. Re-probe them. Raise the confidence when new evidence
   supports it; when the issue is disproved, comment the evidence and recommend closing.
2. **Recent changes:** the diff since the HEAD the last entry recorded. Review the riskiest
   changed files, as ranked by the map's critical paths, together with their callers. Check the
   siblings of any recent bug fix, and mutation-check changed critical-path functions.
3. **One technique** from [references/techniques.md](references/techniques.md), the one unused
   longest, aimed at a critical path.
4. **Seam × lens:** only if stages 1 and 2 had nothing to work on. Take the pair from
   [references/lenses.md](references/lenses.md) that has gone longest without a hunt.

If there is nothing new to examine and the cycle is exhausted, record that, suggest a slower
schedule and stop.

## 5. Hunt

Give each slice of the plan to its own sub-agent, launched in parallel. If sub-agents are
unavailable, work the slices one at a time. Each hunter:

1. maps what the producer emits against what the consumer assumes, using real call sites and real
   inputs rather than test fixtures, which share the code's assumptions;
2. applies its lens and asks whether the existing tests would fail if the bug were real;
3. probes the real code path with realistic input; and
4. returns candidates with `file:line`, evidence, probe output and impact.

**Isolation.** Every hunter that probes works in its own git worktree, so its mutants and
throwaway files cannot affect another hunter. Run a probe on its own when it needs a shared
resource such as a database or a port. If worktrees are unavailable, run the probes one at a
time. Remove the worktrees at the end, and confirm that the main checkout is unchanged.

**Execution floor.** Run at least one realistic probe, plus a mutation check on any changed
critical-path function, before reporting nothing found. If nothing can execute, the run is
degraded: say so, and never call the result clean.

## 6. Challenge

A fresh sub-agent that did not find a candidate tries to refute it:

- **Intent:** is the behaviour deliberate? Check blame, docs and linked issues.
- **Reachability:** can real input reach it? Ruling a path out requires tracing every writer of
  that input.
- **Duplicates:** is it already filed, already fixed, or the subject of an open PR?
- **Probe validity:** does the probe exercise the real path with input production can produce?

A candidate either is refuted, with a reason, or stands, with a confidence level:

- **High:** a probe reproduces it.
- **Medium:** strong evidence from the code, but no reproduction.
- **Low:** plausible, with the evidence that would settle it.

## 7. File

Rank survivors by impact first, then confidence, and file the top three. Carry the rest to the
next run. Write each issue for a fixer agent. State the defect and its confidence, `file:line`,
expected against actual, the evidence, how real input reaches the defect, and the impact. When the
fix is not obvious, list the options and end with `Recommended: (x), because …`. Say whether any
option changes critical-path behaviour; a fixer should act unattended only when none does.

Report security findings through a private channel, such as a private security advisory, when one
is available. Otherwise, put them in the final report only. Keep them out of public issues and the
ledger.

## 8. Log and report

**Ledger entry:** the stages and slices run, the probes executed with their results, the HEAD
reviewed, any map changes, candidates refuted and why, carried candidates, and links to the issues
filed.

**Final report:** lead with the highest-impact finding, then list issue links, carried work and
what was ruled out. Report security findings here when they could not go through a private
channel. If nothing was found, say so plainly and list what was executed. If the run was degraded,
say that first.
