# Lenses

Each lens is one class of bug. Apply it exhaustively within a single seam, at every handoff along
the chain, rather than skimming many classes at once. Skip a seam and lens pair when the lens
does not meaningfully apply, and record the skip so the cycle moves on.

## L1 Shape

What the producer writes against what the consumer reads.

- Field names, casing and aliases that differ between the two sides.
- Nested against flat; arrays against single values; maps against lists.
- Optional fields that are silently dropped, defaulted or never set.
- External response shapes the code assumes but has never been checked against a real response.

## L2 Units and signs

- Percent against fraction; basis points; cents against whole currency units.
- Milliseconds against seconds; local time against UTC; inclusive against exclusive durations.
- Base against quote quantities; bytes against characters; zero- against one-based indices.
- Direction and sign: debit against credit, long against short, increase against decrease.
- Fees, taxes or adjustments applied zero, one or two times.

## L3 Defaults and fallbacks

- `||`, `or` or `?:` swallowing a legitimate `0`, `""` or `false`.
- Defaults that mask missing configuration instead of failing.
- Unknown enum values, types or states that fall through to a default branch.
- Fallback paths that are never exercised and quietly disagree with the main path.

## L4 Boundaries and time

- Off-by-one in loops, ranges, lookbacks and pagination.
- Empty, single-element and maximum-size inputs.
- Using current or future data where only past data should be visible.
- Time zones, daylight saving, interval alignment, clock skew and timestamp precision.

## L5 Failure paths

- Swallowed errors and catch-alls that turn failure into a wrong success.
- Partial failure mid-sequence that leaves state half-written.
- Retries that repeat side effects that are not safe to repeat.
- A missing `await`, an unobserved promise or a dropped error return.
- State persisted before or after the action it records, and what a crash between the two
  leaves behind.

## L6 Concurrency and ordering

- Check-then-act races on shared state, files or rows.
- Events, messages or callbacks arriving out of order, twice or not at all.
- Cancellation and timeouts that leave work half-done.
- Shared mutable state across requests, threads or tasks.

## L7 Lifecycle pairing

- Acquire and release, open and close, lock and unlock, subscribe and unsubscribe: does every
  path release, including error paths and early returns?
- Create and delete, or register and unregister, that leave orphans behind.
- Encode and decode, or serialize and deserialize, that do not round-trip.

## L8 Identity and caching

- Cache keys missing a dimension the result depends on, such as the user, locale or version.
- Invalidation that misses a writer.
- Normalization differences: case, Unicode forms, whitespace, trailing slashes, number formats.
- Equality against identity; comparison of floats; sorting stability.
