---
name: test-writing
description: Use when writing, maintaining, debugging, or reviewing automated tests, including fixtures, helpers, mocks, and snapshots.
license: Internal
metadata:
  version: "1.0"
  category: testing
---

# Test Writing

**What regression should this catch? What harmless refactor should it survive?**

## Pin intent

- Verify expected behavior against requirements or caller expectations. Current output alone is weak evidence. Question unexplained changes, especially snapshot updates.
- Raise suspected bugs with a minimal repro, expected vs. actual, and evidence. Flag ambiguous intent before pinning it.
- Each test should cover a distinct risk. A higher coverage score alone isn't enough. Pick cases that expose plausible mistakes, like an inclusive limit and one beyond.
- Choose the smallest test that exposes the risk. Prefer cheap, deterministic real collaborators. Mock at boundaries unless the wiring itself needs testing.

## Control the world

- Keep unit tests fast, deterministic, and independent. They should pass alone, in any order, and ideally in parallel. Avoid unnecessary I/O and real delays.
- Control relevant inputs including clock, date, time zone, locale, randomness, environment, files, and network. Make random failures replayable.
- Isolate mutable state. Restore globals, timers, and patches even on failure.
- Await observable completion or advance virtual time. Investigate flakes. Don't hide them with retries, longer sleeps, or weaker assertions.

## Make assertions count

- **No tautologies.** Use an independent example or invariant. Repeating production logic or checking a stub against itself proves little.
- **No change detectors.** Avoid pinning implementation details, incidental ordering, or oversized snapshots. When a payment is retried, verify the customer is charged only once. Leave the number of database queries unspecified.
- **No vacuous tests.** Ensure the intended case runs and assertions can fail. Watch for empty collections, skipped branches, and unawaited work.
- Expect a specific failure from the action. Keep setup outside that assertion. Check relevant side effects, including that rejected writes leave state intact.

## Maintain and review

- Name the scenario and expected outcome. Make failures diagnosable from test output. Keep decisive inputs visible. Minimize branching, loops, and calculations.
- Search existing tests and helpers first. Reuse or extract common setup. Preserve unique coverage when consolidating.
- Before weakening an assertion, distinguish a changed contract from a regression or broken setup. When feasible, confirm a regression test fails for the right reason before the fix and passes after.
- Ground review findings in a concrete missed bug, false alarm, or source of flakiness. Suggest the smallest correction.
