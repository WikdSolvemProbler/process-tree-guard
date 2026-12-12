# Benchmark specification
<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

This document specifies the Windows release benchmark of process-tree-guard
as the tools in [tests/benchmark](tests/benchmark/README.md) implement it. It
states the question, the workload, the design, the measurements, the
statistics, the registered release rule, the controls that validate the
measuring system, the record that a session leaves and what the benchmark
does not measure. The figures for version 1.0.0 come from a later run and
are recorded with it; this document records no measured figure.

## Contents

- [1. Question and subject](#1-question-and-subject)
- [2. Workload](#2-workload)
- [3. Sessions and rosters](#3-sessions-and-rosters)
- [4. Design](#4-design)
- [5. Measurements and validity](#5-measurements-and-validity)
- [6. Statistics](#6-statistics)
- [7. The registered release rule](#7-the-registered-release-rule)
- [8. Controls on the measuring system](#8-controls-on-the-measuring-system)
- [9. The phase diagnostic](#9-the-phase-diagnostic)
- [10. Record and replay](#10-record-and-replay)
- [11. Running it](#11-running-it)
- [12. What is not measured, and how to read a result](#12-what-is-not-measured-and-how-to-read-a-result)

## 1. Question and subject

The question is how much elapsed time process-tree-guard adds, on Windows,
to a short command that exits by itself and produces correct output, as
compared with the previous release of the same program and with the
alternatives that run one command under a deadline. A result is useful only
when it is the same program doing the same work: a guard that is faster
because it skips cleanup, or because it passes less output, has not won.

The subject is the candidate: the programs of the release under test, built
without optional features, run as `process-tree-guard --timeout SECONDS --
COMMAND`. The alternatives are the program's previous shipping build
(`baseline`, run with the identical command line) and three other programs,
each run through its own documented command line and each identified by the
SHA-256 (Secure Hash Algorithm, 256-bit) of its release archive and of its
executable in `tests/benchmark/windows-release-inputs.json`:

- SysPrims 0.5.1 (`sysprims.exe`, x64 and Arm64);
- ProcessKit 0.3.4 (`processkit-cli.exe`, x64 and Arm64);
- Nuewframe 1.0.0 (`timeout.exe`, x64 only).

The alternatives are measured as released. They are not tuned, repaired or
given a second attempt. Their command templates and expected exit codes are
in `tests/benchmark/windows-release-config.json`, so a reader can check that
each is asked to do the same work: run the relay below under a 10 second
deadline that never fires, pass its standard streams through and return its
exit code. The capabilities differ, and the comparison is only about this
workload. The guard does post-exit work, the proof that its Job is empty,
that Nuewframe's `timeout.exe` has no counterpart for, so the rule of
section 7 gives Nuewframe, the fastest alternative, a stated overhead budget.

## 2. Workload

One workload is measured, the short command relay (`relay 0` of the headless
test program, which is a Windows subsystem image and is checked to be one).
It reads the text `ptg-output-stdout` from standard input, which the runner
supplies as a regular file, writes that text and a newline to standard
output, writes `error-stream` and a newline to standard error, and exits with
code 0. The deadline argument is 10 seconds, so the deadline never fires. The
runner refuses a session whose workload definition differs from this one.

Each slot (one timed launch) runs in one of two launch contexts, kept
separate in every table: `DETACHED` (no console) and `NO_WINDOW` (a console
with no window). The expected outcome of every slot is the same: the program
exits 0, its standard output is exactly `ptg-output-stdout` and a newline, its
standard error is exactly `error-stream` and a newline, and the Job that
contains the slot is empty afterwards.

## 3. Sessions and rosters

A session is one ordered run of one roster. The rosters are:

| Roster | Arms | Purpose |
|---|---|---|
| Release | `guard`, `baseline`, `nuewframe` | The candidate, the previous shipping guard and the fastest alternative, x64 only. |
| Control | `guard` = `baseline`, `nuewframe` | The same as the release roster with the shipping guard in both guard positions, to show that the arrangement itself finds no difference. |
| Rivals | `guard`, `sysprims`, `processkit` | The candidate against the two other alternatives, x64 and Arm64. |
| Nuewframe pair | `guard`, `nuewframe` | The release roster without a baseline. |
| Diagnostic | `guard`, `noconsole`, `noadvapi` | A descriptive session of one local build, the same build without console cleanup and the same build with `advapi32.dll` never loaded on an ordinary run. It carries no verdict. |

`windows_release_battery.py` runs the full set on one machine, in this order:
the control, `release-1`, `release-2`, the rivals session and, when its
builds are given, the diagnostic session, with a fixed gap (300 seconds by
default) between sessions. Each session runs under
`tests/campaign/windows_slot_job.py --run SECONDS` with a finite deadline
(5,400 seconds), and then `windows_data_room.py` assembles the review record
of section 10. A session that is void or unstarted can be run again in place
under the same design (`--only`).

## 4. Design

**Blocks.** A session is a warmup phase of 6 blocks per context followed by
the measured phase of `BLOCKS` blocks per context. Each block holds one slot
of each arm in each context. The session default is 128 blocks; the full
battery asks for 1,032. A count other than 128 must be a positive multiple of
both 6 and 4, so that every order of the arms is presented equally often and
the bootstrap of section 6 fills whole runs. A session saved before the count
became a parameter carries no count and is read as 128.

**Order.** The order of the arms within a block, and which context goes first
in a block, are fixed by seeded shuffles (seed 947321). Each complete cycle
presents every permutation of the arms once, and the first context of the
blocks is balanced. The saved design records the full ordered slot list, and
a replay refuses a session whose saved order differs from the order that the
seed generates.

**Images.** Every image runs from a copy made at the start of the session,
with one file copy, at the same depth under the session folder, and the copy
is checked against its source byte for byte. The same bytes start measurably
slower from some paths than from a fresh copy, and the penalty differs per
file, so every arm is treated alike. Each image's machine type is read from
its Portable Executable header and must match the requested architecture,
the rival executables must match their pinned hashes, and the relay must be a
Windows subsystem image.

**Containment.** Each slot runs in a Job that kills its members when it
closes, created by the controller and independent of any guard under
measurement. The controller, not a guard, owns the deadline and the cleanup of
every slot. The slot's harness deadline is 30 seconds.

**Machine state.** A release session requires mains power; `--descriptive`
allows another state and reports no verdict. The driver runs at the `HIGH`
priority class, and each slot's Job limits its members to `HIGH` where the
account may set that limit (the increase-base-priority privilege); the
session records when it could not. The session records the logical processor
count, the processor name, the affinity masks, the priority class, the power
state and the state of the real-time scanner of Windows Defender. The full
battery places each session on a dedicated set of processors (`--bench-mask`,
default `0x2222`) and moves every other process that it may change to a
second set (`--fence-mask`, default `0xCCCC`) every two seconds, restoring
each one afterwards; console hosts are exempt because the guard's console work
waits on them. `--power battery` runs one unfenced, descriptive release
session instead.

## 5. Measurements and validity

For each slot the runner records the outcome, whether the original wait was
observed, the original exit code, the elapsed time, the pair of offsets that
bound the interval from launch to the original wait, the Job's active count
before and after cleanup and whether the controller had to terminate it, and
the length, SHA-256 and match of each output stream. The endpoints are:

- **Elapsed time** (the primary endpoint): the whole slot, including the setup
  of the standard streams and the byte checks. The independent Job drain
  follows it and is not timed.
- **Launch to original wait** (descriptive): the interval inside the slot from
  the launch to the return of the wait on the original process.
- **Processor cycles** (secondary, reported only): the cycles charged to the
  original process (`QueryProcessCycleTime`), with its lifetime and its kernel
  and user processor time in 100 ns ticks. No verdict uses them.

A slot is valid only when all of these hold: the outcome is `ok`; the
original wait was observed; the original exit code is the integer 0; the Job
was proven empty (a non-negative active count before, `forced` true exactly
when that count was nonzero, and an active count of 0 afterwards); the
elapsed time is an integer; the launch-to-wait offsets are integers with
`0 <= first < second <= elapsed`; and both output streams have the expected
length and SHA-256 and match. A successful exit code alone is not evidence of
correct behaviour.

An arm qualifies in a context only with all six valid warmups and all
`BLOCKS` valid measured slots. A session is complete only when every
scheduled slot was observed and valid; a missing or invalid row fails the
full collection. Collection stops at the first slot whose Job settlement
cannot be confirmed. A Job that had to be terminated after the timing
endpoint keeps its command timing and is counted separately; a slot is
classified as an infrastructure failure when Job settlement fails, when the
original wait exceeds the harness deadline, or when the spawn fails.

## 6. Statistics

The statistics are fixed in the code before collection.

- Each cell (context and arm) reports the arithmetic median and the
  nearest-rank 95th percentile (p95) of the elapsed time, of the
  launch-to-wait interval and, where recorded, of the processor cycles.
- Arms that qualify in a context are ranked by sample p95, ties sharing a
  rank. The ranking is descriptive.
- The contrasts are the differences guard minus other arm, for the median and
  for p95, in each context, for each other arm in the roster. The ratio
  guard over other arm is reported with the same intervals.
- Intervals come from a paired block bootstrap: circular runs of 4
  consecutive blocks are resampled jointly for every arm and quantile, 20,000
  times, with seed 916283. The two-sided percentile intervals are
  simultaneous within the architecture: each tail is 0.025 divided by the
  number of planned contrasts (contexts times other arms times two quantiles),
  a Bonferroni adjustment. A contrast's direction is `guard lower` when its
  upper bound is below zero, `rival lower` when its lower bound is above zero
  and `unresolved` otherwise.
- The processor cycle contrasts are a second family with the same size and
  adjustment, reported and never judged.

A difference that the interval does not resolve is not a result. Zero
observed failures does not establish zero failure probability, and the
results of a session apply to the machine, launch contexts and workload that
produced them.

## 7. The registered release rule

The rule is `FINISH_LINE` in `tests/benchmark/windows_release_speed.py`, fixed
before collection and copied into each session's saved design. Differences
are guard minus the other arm, in milliseconds, read from the simultaneous 95
percent intervals, and every condition must hold in both launch contexts:

| Arm | Condition |
|---|---|
| `nuewframe` | The upper bound of the median interval is at most 3.0 ms, and the lower bound of the p95 interval is at most 5.0 ms. This is the stated overhead budget of section 1. |
| `baseline` | The lower bound of the median interval is at most 0.0 ms: the session fails only on a demonstrated regression. The session is void, to be run again, when the upper bound of the median interval is above 1.5 ms, because it could not have resolved a 1.5 ms regression. |
| control | When the baseline image is the guard image, byte for byte, the session is an identical-build control: it passes only if every median interval contains 0.0 ms, and a failed control voids the set it belongs to. |
| `sysprims`, `processkit` | The upper bound of the median interval is below 0.0 ms: an alternative that accepts cleanup must be beaten outright. |

A verdict is `pass`, `fail` or `void` for each arm with a qualified pair in
both contexts and both quantiles; any other arm has no verdict. A
`--descriptive` session and the diagnostic roster report no verdict. The rule
in force at collection is recorded in each session's design, and a change to
the rule is made in the code and in this document together.

### Contingent rule for 1.x, registered before the final set

This subsection was registered on Saturday, 12DEC2026, before any session of
the final set of version 1.0.0 was collected, so that it cannot be fitted to
that set. It was first registered with limits in milliseconds and was revised
on the same day, still before collection, to the normalized form below; the
history of this file holds both forms. Its figures are `CONTINGENT_LINE` in
`tests/benchmark/windows_release_speed.py`, beside `FINISH_LINE`, and both are
copied into each session's saved design.

**Standing of the two rules.** The rule above is the original rule, and its
verdict is the verdict of record. It is computed first, on every session, and
the contingent rule never recomputes, replaces or hides it. The contingent
rule applies to a release set of the 1.x series only when the `nuewframe`
verdict of the original rule is `fail` in at least one release session of that
set. The review record then prints both verdicts side by side, the original
first. When no release session fails the original Nuewframe budget, the record
says that the contingent rule is not applied, and it has no effect. A release
session here is a session that judges the candidate against Nuewframe and is
not a control.

**Purpose.** The original budget against Nuewframe is stated in milliseconds,
which ties it to the speed of the machine, and it judges the guard against a
program that is not asked to do the guard's work. The contingent rule states
one condition as a ratio, applies it in the same way to every comparison
program, and fixes in advance what a miss means against each of them.

**The normalized condition.** The comparison programs are the shipping guard
(`baseline`), `sysprims`, `processkit` and `nuewframe`. For each of them, in
each launch context, at the median and at p95, the rule reads the ratio of the
guard's quantile to the other program's quantile and the simultaneous 95
percent interval of that ratio. The interval is the one of section 6: the same
paired block bootstrap, the same blocks, the same contexts and the same
adjustment as the differences. The limit is 1.10: the guard's quantile is to
be within 10 percent of the other program's. Each ratio has one of three
states:

- `within`, when the upper bound of the interval is at most 1.10;
- `miss`, when the lower bound of the interval is above 1.10;
- `unresolved`, otherwise.

A program's state in a session is `miss` when any of its four ratios is a
miss, `within` when all four are within, and `unresolved` otherwise.

**What a state means against each program.** The condition is the same for
every program. Its consequence depends on whether the program does the guard's
work.

| Program | Standing | `miss` | `unresolved` |
|---|---|---|---|
| Shipping guard | It gives the same guarantees as the candidate. | The release fails. | The set is void and is run again. |
| `sysprims`, `processkit` | They accept cleanup. | The release fails. | The set is void and is run again. |
| `nuewframe` | The workload does not ask it for the guard's guarantees. | A finding, disclosed and explained. It fails nothing. | Part of the same finding, reported as not shown to be within the limit. It voids nothing. |

The contingent rule excuses nothing but the Nuewframe budget. The original
verdicts of the control, of the shipping guard and of `sysprims` and
`processkit` must each be `pass`. The set must hold at least two release
sessions, one control and one rivals session, each of them complete.

**The verdict of the set, and how the record reads.**

| Case | Contingent verdict | How the record reads |
|---|---|---|
| No release session fails the original Nuewframe budget. | not applied | The guard meets the original Nuewframe budget. |
| A control fails. | `void` | The set is void, as under the original rule, and is run again. |
| The guard is a miss against the shipping guard, `sysprims` or `processkit`, or an original verdict against one of them is `fail`. | `fail` | The original Nuewframe verdict stands, and the release fails under the contingent rule as well. The difference is not attributed to the guarantees. |
| Nothing fails, but a required session is missing or incomplete, an original verdict is `void` or absent, or the guard is unresolved against the shipping guard, `sysprims` or `processkit`. | `void` | The original Nuewframe verdict stands. The contingent rule cannot be judged until the sessions named are run again. |
| The guard is within the limit against every program, Nuewframe included. | `pass` | The original Nuewframe verdict stands. The guard's median and p95 are within 10 percent of those of every comparison program. |
| The guard is within the limit against the shipping guard, `sysprims` and `processkit`, and is a miss or unresolved against Nuewframe in at least one release session. | `pass with finding` | The original Nuewframe verdict stands. The release is not failed. The finding names each release session in which the guard is not within 10 percent of Nuewframe, and the ratio table gives every ratio with its interval. The difference is attributed to the guarantees below. |

**Reasons, fixed with the figures.**

- The limit is 10 percent because that is the original budget in a form that
  does not depend on the machine. The original budget against Nuewframe is
  3.0 ms at the median and 5.0 ms at p95. A short command of the kind measured
  here runs for some tens of milliseconds, and 3.0 ms is one tenth of 30 ms as
  5.0 ms is one tenth of 50 ms. At that scale 10 percent is the same allowance
  as the original budget; on a faster machine it allows fewer milliseconds and
  on a slower machine it allows more.
- One figure serves both quantiles and every program, so that no figure is
  chosen for one program. The median states the typical cost and p95 the tail;
  a condition on the tail alone would let a slower typical run pass.
- A state is read from the bound that demonstrates it. `within` needs the
  upper bound and `miss` needs the lower bound, because a difference that the
  interval does not resolve is not a result (section 6).
- A miss against Nuewframe is a finding and not a failure because the guard
  gives three guarantees that the workload of section 2 does not ask of the
  alternatives: confirmed cleanup of the whole Job, the console flush after a
  run that the guard ended, and self-hardening. The 1.x series keeps all three
  and does not trade any of them for a lower figure against Nuewframe. A
  program that is not asked to do this work is not a like for like comparison.
- The like for like comparisons bound the finding. The guard must be shown to
  be within 10 percent of the shipping guard, which gives the same guarantees,
  and of both alternatives that accept cleanup, so a finding cannot stand
  beside a slowdown of the guard against the release before it or against a
  program that does comparable work. The rule sets no limit of its own on the
  size of a miss against Nuewframe; the record states that size in full.
- Two release sessions are required, so that one session cannot carry the
  verdict.

**Attribution.** A finding against Nuewframe is attributed to the guarantees
by the mechanisms below, each of which [MEASUREMENT.md](MEASUREMENT.md) counts
in section 2.2. A count names a mechanism and does not price it, so the
attribution is an inferred explanation in the sense of section 12 and is
published as one.

| Guarantee | Mechanism on this workload |
|---|---|
| Confirmed cleanup of the whole Job | The guard creates and configures a Job, creates the command suspended inside it through the creation attribute list, makes its pre-resume check, resumes the command and, after the command exits, reads the Job's accounting to prove the Job empty. |
| Console flush after a run that the guard ended | The guard probes for an attached console before it starts the command, so that it can flush the launching consoles after a run that it ended or could not confirm. The command of this workload exits by itself and leaves the Job proven empty, so no console call follows the teardown. |
| Self-hardening | At entry, before the Job exists, the guard reads and rewrites the security descriptors of its own process object and thread object. |

**What the record states.** When the contingent rule is applied, the review
record states, in this order: the original verdict, which stands; the
contingent verdict with each condition behind a `fail` or a `void`; the
finding against Nuewframe, when there is one; and the ratio of the guard to
every comparison program in every release and rivals session, by context and
quantile, with its interval and its state. A `pass` or a `pass with finding`
is never reported as meeting the original budget, and a finding is never
reported as a measured price of a guarantee. The phase diagnostic of section 9
and a diagnostic session may be added as descriptive evidence; they change
neither verdict.

**Changes.** A later change to either rule is made in the code and in this
document together, with its date, and before the collection of any set that it
judges. A rule written after a set was collected is a new rule, and the record
labels it as written after the data.

## 8. Controls on the measuring system

The measuring system is checked before its results are believed.

- The identical-build control of section 7 shows that the arrangement alone
  does not produce a difference.
- Every rival executable is verified against its pinned hash, and every image
  against its architecture, before the first slot runs.
- The host, the driver's interpreter and the requested architecture must be
  native and agree, so that no emulation layer enters the timing.
- The relay's output is verified byte for byte on every slot, so a program
  that is fast because it drops or alters output is invalid.
- The Job's emptiness is established by the controller after every slot.
- A saved session can be replayed without processes. The replay rebuilds the
  summary from the saved rows and refuses rows that differ from the physical
  order, so analysis cannot drift from collection.
- The tests in `tests/tests/test_campaign_logic.py` and
  `tests/tests/test_windows_slot_job.py` exercise the controller's logic and
  its Job handling.
- The tests in `tests/tests/test_release_rule.py` hold the figures of both
  rules of section 7 fixed, check that the contingent rule leaves the
  original verdicts as they are, and check the verdicts that the review
  record prints.

## 9. The phase diagnostic

`--relay-phases` (x64, Nuewframe pair, `DETACHED`, 128 blocks) is a
diagnostic, not a verdict. It runs balanced four-treatment squares of the two
arms with a private Job-notification observer switched on and off (seed
712498) and analyzes the phases of the wrapper's lifetime: before the
payload, the payload, and after it. It is eligible for inference only when
every gate holds: the schedule is complete; every slot is valid and drained
naturally; every observer-on slot joined its phases exactly, the phases summing
to the wrapper's native lifetime; every measured pair has a native wrapper
lifetime and a positive wrapper gap; and the overhead of the observer stays
within 1.0 ms per arm and 0.25 ms for the difference between the arms,
by the simultaneous intervals. A failed gate is named in the result, and a
failed run reports no phase interval.

## 10. Record and replay

A session folder holds `design.json` (the architecture, versions, image
hashes, commits, machine record, release rule, argument vectors, seeds, block
counts and the full ordered slot list), `rows.jsonl` (one observation per slot
in physical order, including failed and invalid slots with their failure
kind) and `summary.json`. `windows_release_speed.py --replay DIRECTORY`
recomputes the summary from the rows without launching a process and exits
nonzero when the session is incomplete.

`windows_data_room.py` assembles the review record for a set of sessions. It
replays each session and states whether the replay reproduces the saved
summary, and it writes an index (`README.md`) with every session's design,
machine state, verdicts and interval tables, and a manifest with the SHA-256
of every file it covers. The index opens with the verdicts of the set: every
session's verdicts under the original rule and, beside them, its conditions
under the contingent rule of section 7, then the contingent verdict of the
set and, when that rule is applied, any finding against Nuewframe and the
ratio of the guard to every comparison program with its interval and state. Earlier sessions can be included for comparison;
they are copied and labelled exploratory and carry no verdict.

## 11. Running it

Collection needs native Windows, a native interpreter, the candidate and the
other arms' executables, the headless test program, and these environment
variables: `PTG_SUBJECT_SHA`, `GITHUB_SHA` and `BUILD_RUN` name the candidate
(a 40-digit commit and a continuous integration run number), and
`PTG_BASELINE_SHA` and `BASELINE_RUN` name the shipping guard when a baseline
arm is present.

```
python -I -B tests/campaign/windows_slot_job.py --run 5400 python -I -B tests/benchmark/windows_release_speed.py --arch x64 --testkit TESTKIT --guard GUARD --baseline BASELINE --nuewframe TIMEOUT --output DIRECTORY
python -I -B tests/benchmark/windows_release_speed.py --replay DIRECTORY
```

The continuous integration workflow can run a hosted comparison on manual
dispatch (`comparison`: `sysprims-processkit` on x64 and Arm64, `nuewframe`,
or `nuewframe-phases` on x64), which builds the headless program, verifies the
pinned alternatives, runs the session with the default 128 blocks under a
finite deadline and keeps the slots and failures as an artifact.

## 12. What is not measured, and how to read a result

The benchmark measures one short workload to completion. It does not measure
the kill path, malformed input, large process trees, memory, long-running
commands or the extendable run; the behaviour of those is held by the test
suites described in [CONTRIBUTING.md](CONTRIBUTING.md#build-and-test), and the
cost of each run path is counted in [MEASUREMENT.md](MEASUREMENT.md). The
Nuewframe comparison is x64 only. A hosted runner is shared hardware, and a
hosted session is evidence for its own conditions only.

A result is the verdict of the registered rule on a complete session, together
with the intervals behind it. Report observed results, inferred explanations
and untested hypotheses separately; keep incomplete sessions, void sessions and
failed controls in the record; and state the conditions and limits of a figure
wherever the figure is quoted. A claim of speed names the architecture, the
launch context, the quantile and the alternative it was measured against.

[↑ Back to Contents](#contents)
