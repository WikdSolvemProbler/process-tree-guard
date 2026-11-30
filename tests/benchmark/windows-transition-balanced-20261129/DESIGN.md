# Windows Manual transition-balanced diagnostic

q352 is a prospective design. Root is the sole launcher.

Use the exact q343 arms on the same PC. A is the q304 feature-free guard and B is
the q342 feature-free guard. Keep the staged Manual fast relay, NO_WINDOW,
0xf000 disposable-runner affinity, current directory, environment exclusions,
per-slot stream files, private SlotJob, and same held executable pathname and
basename within the fresh namespace. Reuse q343 CUSTODY.py unmodified. PLAN.json
pins the images, qualification records, q343 original execution and raw baseline
records, unchanged harness inputs, and the new adapter. The q343 baseline is a
historical diagnostic, and the q338 and q343 captures stay intact.

The q338 and q343 measured orders put a same-image predecessor before every
first leg after slot 0 and a different-image predecessor before every second
leg. A transition-balanced schedule can estimate image contrasts at the same
period and examine predecessor and transition associations. Both bank objects
are read and hashed every slot in the existing custody operation. This design
makes no claim about cache state, cold starts, or the cause of the old pattern.

## Fixed sequence

Run one B conditioning exposure as native slot 0, with the exact measured
workload, custody and settlement. Its prior state is undefined. Keep its
intent and observation in conditioning.jsonl, its stdout and stderr in
slot-00, and its original handoff in row 0 of rotation.json. Its successful
completion, exact streams and settled SlotJob are required for slot 1.

Run the following 64 measured exposures in order. Each line is a superblock
of four four-slot blocks. There are no pauses or resets at the separators.

```text
BBAA | BAAB | ABBA | AABB
BBAA | ABBA | BAAB | AABB
ABBA | BBAA | AABB | BAAB
ABBA | AABB | BBAA | BAAB
```

Use native indices 1 through 64, measured indices 0 through 63, zero-based
superblock and block identifiers, and periods 0 through 3 within each
four-slot block. A transition names the immediately previous and current
images, in that order, including across block and superblock boundaries.
For each superblock and period, the four blocks supply exactly one AA,
AB, BA and BB row. Each transition therefore has 16 measured rows, four
at each period. There are 32 measured exposures per image.

## Locked analysis

Join every intent and original observation by native index, the 65 ordered
rotation receipts by index, and each original slot stream by its private
directory. Require the declared schedule and bank digests, the same original
volume and file object before/active/retired for each slot, one distinct
stable bank object per image, successful native completion and the existing
relay exit, stdout/stderr and SlotJob eligibility checks. Verify elapsed
milliseconds against the recorded monotonic ns start/end. Report the
historical q343 primary separately without pooling. Any incomplete or
failed capture remains an original failed prefix with its data retained.

All 64 measured rows enter the overall arm summaries and matched analysis.
Summarize each arm and each of the four transition cells with elapsed median,
nearest-rank p95, maximum, CPU and peak working-set medians, and forced-drain
counts. Report elapsed medians for each transition at each period, with
sample counts. Report slot 0 independently with its streams and drain.
Timing uses the existing run_slot endpoint from setup through process wait
and resource and stream readback. Outer Job drainage follows that endpoint.
A forced outer drain remains visible and earns no natural-cleanup credit.

Use exact elapsed ns. Within each (superblock, period), calculate the
following signed contrasts. For each contrast, report its median and counts
of negative, positive and zero values across all 16 matched sets. A
negative value favors B for current-image contrasts.

- Previous A, current-image contrast: AB minus AA.
- Previous B, current-image contrast: BB minus BA.
- Repeat, current-image contrast: BB minus AA.
- Switch, current-image contrast: AB minus BA.
- Current A, switch-minus-repeat: BA minus AA.
- Current B, switch-minus-repeat: AB minus BB.
- Balanced current-image contrast: average the two current-image contrasts
  at fixed predecessor within each matched set, then report those 16
  averages and their median and signs overall and by period and superblock.

Retain every row and disclose any disagreement across cells and periods.
The result covers one default Manual NO_WINDOW relay case on this PC.
The existing protection-qualification receipts remain required. There is
no selective rerun or new threshold. Product-wide superiority and acceptance
remain subject to the previously agreed complete comparison.

The existing 10 s subject, 30 s slot, 36 s reserve, 150 s runner admission
cutoff and 180 s process-tree guard remain in effect. Root may launch only
after the native Linux VM work has settled and the exact packet has cleared
review. The diagnostic runs serially with no other experiment.
