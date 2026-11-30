# Techniques

Each run uses one technique, the one the ledger shows unused the longest. Aim it at a critical
path from the map, not at the whole repository. Each technique ends in executed probes; record
each one in the ledger entry with its input and a one-line result.

## Invariants

State a conservation rule the system must keep, then check it over a real or generated run.
Examples: totals equal the sum of their parts; a quantity equals its additions minus its
removals; no balance, count or stock goes negative; every persisted record has the event that
produced it; an operation's output satisfies its own validation.

## Differential

Run the same input through a parity pair from the map and diff the output: two backends, a
simulation against the live path, a cache against its source, an in-memory store against the
real one, an old implementation against its replacement, or a saved state replayed from scratch.
Any difference is a candidate until one side is shown to be right.

## Fault injection

Make each external, persistence or network call in a sequence fail in turn, then run the next
step from the state that was left behind. Look for side effects applied twice, lost records,
stuck states and errors reported as success.

## Property and fuzz

Generate inputs with a seeded random generator (sizes, values, orderings, partial results) and
assert invariants and round-trips rather than hand-picked examples. Record the seed so the issue
can reproduce the failure.

## Mutation check

Flip a comparison, sign, boundary or branch in a critical-path function and run its tests. If no
test fails, the line is unguarded: probe its behaviour directly for a real defect. A surviving
mutant is evidence of a coverage hole, not a bug; file only what the probe shows. Revert every
mutant before moving on.

## Claims audit

List what the map's claim sources promise ("fails closed", "never sends twice", units in field
names, documented defaults, error messages that say what went wrong) and test each promise.

## Real inputs

Replay the map's real inputs end to end and look at the outputs for implausible values (totals,
durations, counts, rates, sizes) instead of re-reading the code. A number that cannot be right
usually leads straight to the defect.
