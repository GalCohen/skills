# Project Map

The map turns "look for bugs" into a list of places to aim. It is built once, refined by later
runs, and corrected by the owner. Keep it short enough to read in full at the start of every run:
names and pointers, not explanations.

## What it records

### Seams

A seam is a chain of handoffs where one component produces data that another consumes. Find them
from:

- **entry points:** HTTP routes, CLI commands, jobs, queue and event consumers, UI actions;
- **configuration:** files, environment and flags → loaders → validated config → constructors;
- **persistence:** in-memory state → serialization → storage → the state loaded on the next run;
- **external systems:** outgoing requests and the response shapes the code assumes;
- **module boundaries:** where one package's output becomes another's input; and
- **orchestration glue:** the code that sequences the steps above, including its retry and
  failure paths.

Name each seam with a short ID (S1, S2, …), its chain of components, and the files where it
lives. Seven to twelve seams is typical; merge small ones rather than listing every call.

### Critical paths

Rank the code by how silent and irreversible a wrong result would be. The top of the list is
usually some of:

- money, quantities, balances and billing;
- persisted data, migrations and anything that is hard to repair once written;
- authentication, authorization and tenancy boundaries;
- external side effects: orders, payments, emails, deletions, deployments; and
- outputs people make decisions from: reports, metrics, exports.

Wrong output that is visible and easily corrected ranks lower. Name the functions or modules,
not just the domain. This list drives impact ranking and states which behaviour changes need a
human decision.

### Parity pairs

Two paths that should agree: client against server validation, two backends or platforms, a cache
against its source, an old implementation against its replacement, a simulation or backtest
against the live path, or an in-memory store against the real one. These feed the differential
technique.

### Claim sources

Places that make promises the code must keep: docs, README sections, config comments, error
messages, API schemas, field names carrying units, and skills. These feed the claims audit.

### Real inputs

Checked-in fixtures, sample configs, recorded responses, seed data and example files. Note where
each lives and what it represents. Prefer inputs that came from production or a real external
system over hand-written ones.

### Probe harness

How to drive the code in this repository:

- run one test file or a single test;
- run a throwaway script against real modules (the interpreter or runner, the import path, and any
  required environment);
- where throwaway files can live so the runner finds them, and how to make sure they are removed;
  and
- whether probes can run in parallel worktrees, or depend on shared resources such as a database,
  a port or a fixed path, which forces them to run one at a time; and
- anything that cannot run in the agent's environment, and why.

## Building it

Read the repository's guidance, its manifests, its entry points and its directory layout, then
the files at each seam's ends. Recent history helps: files with many fix commits and heavy churn
usually sit on a seam or a critical path. Verify every entry against the code; do not list a seam
or a path you have not opened.

When a new external system, entry point or persistence layer appears, add a seam for it.
