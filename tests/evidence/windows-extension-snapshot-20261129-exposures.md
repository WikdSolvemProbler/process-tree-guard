# Windows extension snapshot timing rows

This JSONL is a privacy-filtered projection of the two frozen revision 010 engineering cohorts. All 128 exposures remain in their original cohort order, 64 Manual followed by 64 extendable with no requests. See the [qualification and timing summary](windows-extension-snapshot-20261129-summary.json) for executable provenance and experimental limits.

## Provenance

- Manual original observations SHA-256 `65c5a8bbe063e9d9c323e09c618f806ce51f63dd5d6f05b8bbfc9ca0439fea82`
- Extendable original observations SHA-256 `1327fabf8e7c546a5aa02862df3e08da512f3c930d0d357d0d03d4fd367d7156`
- Projected JSONL SHA-256 `9cdf64ab02707d0ccaec92daa774f6d8d13fb990ceb4e3583c463aff1434ce61`

Each original journal has an intent and a settled record for each exposure. This projection retains selected settled fields and omits process IDs, executable paths, absolute clock readings, and native file identities. All exposures remain, including harness-forced drains. The original forensic journals are retained privately. Their digests bind the source records without making them reconstructible from this projection.

## Recompute

Group by `mode` and zero-based `pair`. Within each cohort, `index` is zero-based exposure order. Each pair has one A and one B row. `source_bank_sha256` comes from the matching rotation record. `duration_ns` is the original monotonic end minus start, in integer nanoseconds. The measured window includes setup, the original outcome, and stream checks. It ends before the final harness drain.

Take the median of each arm's durations, CPU milliseconds, and peak working-set bytes. CPU and peak describe the measured wrapper process. For each pair subtract A's duration from B's. Take medians over all pairs or by AB/BA order and cohort half. Each of the 16 ABBA block contrasts is the mean of its successive AB and BA pair differences. A negative difference favors B in this diagnostic. Divide nanoseconds by one million for milliseconds.

Use `slot_job.terminated` to reproduce the descriptive forced and unforced subsets. `active_before` and `active_after` are harness observations around drain. A forced row remains in the primary estimates and supplies no natural product cleanup credit. Keep the two cohorts separate. This comparison establishes neither parity nor final speed acceptance.
