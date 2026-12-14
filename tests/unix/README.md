# Unix research kit

The question is whether a short headless command returns its exact status and
bytes, with the original processes retired, before comparing its latency.
This is a scoped Unix experiment. Keep it separate from Windows, the published
Linux API measurements and any release decision under SPEC_Benchmark.md.

## Offline checks

Use Python 3.10+ from the repository root under a finite independent whole-tree
deadline. Allow 120 seconds for the tests or audit, 30 seconds per other
offline action, 120 seconds per C build and 10 seconds per replay. Use a new
private output directory each time. The planner and auditor launch no commands.
Save the interpreter, compiler, flags, revision, exact generated plan and
standard streams for every attempt, including interrupted or refused attempts.

```sh
python3 -I -B tests/unix/test_kit.py
python3 -I -B tests/unix/test_model.py
python3 -I -B tests/unix/model.py
python3 -I -B tests/unix/kit.py extract linux "$out/linux.c"
python3 -I -B tests/unix/kit.py extract darwin "$out/darwin.c"
python3 -I -B tests/unix/kit.py plan linux "$out/linux.json"
python3 -I -B tests/unix/kit.py plan darwin "$out/darwin.json"
```

Compile each generated file only for its corresponding target. In a matching
supervised lab execute the resulting replay binary with no arguments. A zero
exit means all scripted checks passed. Cross-compilation alone establishes no
runtime result. Re-lowering pure compiler IR on another OS can exercise the
decisions with mocks, but cannot validate native calls, timing or ABI behavior.

```sh
cc -std=c11 -O2 -Wall -Wextra -Werror -Isrc/sys/linux -Isrc/sys/linux/ordinary "$out/linux.c" -o "$out/linux"
cc -std=c11 -O2 -Wall -Wextra -Werror -Isrc/sys/macos "$out/darwin.c" -o "$out/darwin"
```

For a falsification check, generate a deliberately incorrect copy of a
mocked replay in a separate new file. For example, use
`python3 -I -B tests/unix/kit.py challenge linux stale-join "$out/stale-join.c"`.
Compile and run it with the same target and flags as its unchanged control.
Use a separate 10 s deadline per replay. Each altered replay must exit 1
through a failed check. Inspect the line returned by `run_cases` in an
instrumented build if needed. Compilation errors, crashes and timeouts do
not count. The expected failure for each Linux variant is the early cutoff
(`inclusive-cutoff`), number of attempted writes (`stale-retry`) or join timer
(`stale-join`). For Darwin require rejection of an overlong record
(`oversize`), a restored binding (`restored-claim`) or a mixed owner event
(`mixed-note`). These controls never change the source tree.

| Additional control | Required rejection |
| --- | --- |
| Linux `published-stop` | A published stop leaves a launch gate open |
| Linux `late-timer-receipt` | A recipient accepts a timer at its cutoff |
| Linux `missed-timer-recipient` | The reaper receipt goes to the watchdog |
| Linux `lost-timer-error` | A later observation loses a delivery failure |
| Linux `wrong-commit-stage` | A bootstrap commit failure is attributed to intake result collection |
| Darwin `late-channel-fork` | A helper starts after channel setup consumed the remaining time |
| Darwin `late-preflight` | A setup wait ending at the deadline is credited |
| Darwin `late-custodian` | A collected custodian outlives an earlier shared cutoff |
| Darwin `loose-witness` | A witness attempts to exceed its inherited hard limit |
| Darwin `early-witness` | A witness starts from the wrong count |
| Darwin `unchecked-limit` | A mismatched soft limit passes readback |
| Darwin `missed-boundary-drain` | At the deadline, an authorized drain is lost |
| Darwin `lost-request` | The provisional reason is lost on a failed release |
| Darwin `invented-owner-errno` | An owner registration failure is presented as a known missing process |
| Darwin `wake-as-drain` | A pending wake substitutes for confirmation |
| Darwin `lost-drain-failure` | An unsuccessful drain is omitted from the failure detail |
| Linux `unchecked-release` | The reaper releases after a published stop |
| Linux `unchecked-restore` | The payload restores descriptors despite a recorded stop |
| Linux `unchecked-exec` | A stop published during descriptor restoration is missed before exec |
| Darwin `false-empty` | An inconclusive second fork is accepted as proof of an empty lease |
| Darwin `stale-setup` | A reserve ignores a shorter shared cutoff during setup |
| Darwin `probe-errno` | A signal probe timeout is mislabeled as a permission error |
| Darwin `late-bad-command` | A malformed control byte is treated as ordinary expiry |
| Linux `wrong-sealed-stage` | The caller loses the original stage while preparing the receipt |
| Darwin `retired-as-accepted` | Preflight credits disappearance without an accepted operation |
| Darwin `early-bad-command` | A pre-registration invalid byte is mistaken for expiry |
| Darwin `io-as-expiry` | A receive error is credited as a deadline observation |
| Linux `lost-attempt` | A failed watchdog clone was never marked as attempted |
| Linux `late-boundary` | Failed startup acts on the boundary after watchdog creation was attempted |
| Linux `lost-setup-set` | A blocked request, descriptor or commit watches only the caller after owner verification |
| Linux `lost-setup-owner` | While intake waits for commit, the caller survives but a verified ancestor exits |
| Linux `stale-result` | An empty first channel sample masks a queued result after the original sender exited |
| Linux `prebirth-credit` | The intake credits a stop before an unobserved payload is born and postpones recovery |
| Linux `skip-midpoint` | A failed write spans the midpoint and the watchdog writes again before checking the original reaper |
| Darwin `cancel-as-drain` | A prelaunch cancellation is accepted during a normal drain |
| Darwin `false-cancellation` | A failed reserve retirement is reported as a clean startup cancellation |
| Darwin `late-exit-seal` | An exit seal published between final harvest and drain fails to veto an unwitnessed timeout |
| Darwin `late-readback` | The batch time is credited to an owner identity read that finished at the limit |
| Darwin `missing-exit` | The monitor provisionally selects timeout despite an uncorroborated exit seal |
| Darwin `late-owner` | An owner note at the end of the corroboration interval is credited |
| Darwin `late-corroboration` | An exit first observed at the earlier peer-corroboration cutoff is accepted |
| Darwin `lost-reservation` | A new stop forgets a possible pre-acknowledgment stub and drops sweep authority |
| Darwin `overwritten-seal` | A later publication replaces the first committed cause |
| Darwin `late-publication` | A delayed custody decision starts a fresh budget after a recorded exit |
| Darwin `stale-alarm` | A relative timer finishes arming at the absolute cutoff yet the helper continues |
| Darwin `skip-harvest` | Health readback spans expiry and a queued exit is missed |
| Darwin `late-dispatch` | A reserve is told to change identity after an earlier shared cutoff |
| Linux `missed-recovery` | Watchdog fails to retry after the midpoint event despite unresolved transient pressure and no current fence authority |
| Linux `lost-reaper` | Another blocking wait after a terminal reaper failed to publish completion |
| Linux `late-intake` | Missed intervention before the intake holds the group |
| Linux `single-attempt` | Failure to retry a transient write while another attempt is possible |
| Linux `stale-stop` | Suppressed retry because a stop before a delayed birth was credited to that birth |
| Darwin `missing-count` | Supervisor loses an exact privileged-child wait but would allow the holder's claim to be released |
| Darwin `missed-seal` | Supervisor waits for a socket notification after a general drain seal |
| Darwin `uncapped-count` | Paused count child consumes the original command budget after a shorter cutoff |
| Darwin `cached-release` | Final proof ignores the custodian's earlier published sample |
| Darwin `full-reserve-wait` | Stalled reservation consumes the backup's full recovery window |

The C templates insert production ranges from unique line anchors and replace
selected observations with scripts. Inspect the generated source after any
source change. A change within an anchored function can still extract cleanly.
The protocol hashes the expanded unit and the kit sources with LF endings.

| Challenge | Expected observation |
| --- | --- |
| Linux creator still in flight, delayed birth, stale receipt, timer race | No credit for a stale generation. A late clone needs a second stop after the creator barrier. Earlier publication can shorten recovery even when timer rearming fails. |
| Linux transient write pressure, permanent error, missing watchdog, reaper or payload retirement | After a transient write error, the intake uses its inspection timer and controllers use their own reserved timers. A failed write alone cannot fence the remaining stop authorities. Recovery never certifies success. |
| Darwin sparse descriptors, capacity shortfall, altered lease or oversized short read | Preflight before persistent claim. Held and named objects, metadata and IDs must agree at launch and release. A sampled mismatch remains disqualifying after restoration. Physical cleanup still runs. |
| Darwin owner reuse, mixed notifications, expiry coinciding with original exit, exhausted witnesses | Require the registered owner and correct note. Check independent seal, gate, exact status and remaining sweep time separately. Rescue alone cannot authorize release. |
| Missing, malformed or swapped evidence and observer cost | Retain failures and unpaired tails. Withhold a sample ranking on any invalid slot, history mismatch, fixture origin or failed overhead screen. |

### Model limits and falsifications

The original receipt search in `model.py` shares its abstraction across OSes.
It starts after trusted launch with one exited original, one possible extra
birth and an immutable observation. Original exits of 0 and 23 are crossed
with stale generations and independent decoded status values. This admits
the correct number from the wrong generation and an incorrect number
from the right one as separate negative controls. Evaluate both a still-reserved birth
and its later publication. It compares the acceptance predicate with
history, searches for a shortest witness after deleting each individual gate,
and enumerates ordered seven-event schedules. The custody graph enumerates
subsets of unavailable actors with and without identity and kernel progress.
Paths count potential stop authority only. They can share kernel resources.
The search cannot establish arbitrary tree size, liveness of a pending birth,
correct syscall implementation or the probability of a scheduling order.

The separate population search starts with two live members and no external
entry. Members can reserve births, publish or cancel, exit and be reaped.
A reservation can outlive the last visible creator in this deliberately broad
model. At capacities two through eight, `test_model.py` enumerates every
reachable labelled configuration and compares **every** successor set with
the counts-only graph. Slot reuse permits cycles. This checks merging for
these transitions. It does not check process identities across reuse.

Each reservation adds one outstanding obligation. Cancellation or reap
removes one, while publication and exit transfer one. The initial count
plus reservations minus cancellations and reaps must match the sum of
live, pending and unreaped obligations on every incoming edge. Zero is
absorbing only if external entry is closed and every birth is accounted
for. A missing kernel charge or a creator outside that boundary would
invalidate the inference. Linux needs the creator barrier and kernel
exclusion as well as visible emptiness. Darwin's eight-charge witness
alone can confuse one missing hold with one residual member. The model
separately applies the fresh zero-hold release probe to that same residual
population. A birth hidden from both observations defeats this abstraction.
The model tests counting assumptions, not the real scheduler or UID ledger.

The publication search enumerates all six legal orders of two samples
and their two publications. Linux uses the first committed observation.
Darwin takes the earlier bound. The cached variant deliberately omits
the last read after publication. Its late acceptances are negative controls.
The pressure search crosses every authority-loss subset with three possible
start times per path and four shared resource-availability times. Four
abstract ticks separate immediate, transient and persistent failures.
A tick represents no particular duration. Counts describe test coverage,
never failure probabilities or a claim that a runnable path will succeed.

The joint search uses one fixed order to expose failures that separate
graphs can miss. Tick 1 attempts a physical stop, tick 2 covers a Linux
creator wait or delayed Darwin transfers, and tick 3 allows one remaining
recovery path. Resource readiness varies across ticks 1, 3 and 9. A sample
at 4 precedes a possible veto at 5. The final evidence check is at 6, 9 or
10 with an exclusive cutoff of 9. A late check cannot be rescued by a
cached clock. The cutoff concerns evidence, not eventual CLI delivery.

Linux models one early or late birth and one remaining intake path.
Darwin varies all 45 splits of eight held, pending or missing reservations.
One workload can attempt a birth during either pass or keep one pending
through the probes. A separate privileged standby child either has its
exact wait or stays stopped. The grid distinguishes an empty workload
from retirement of that child. Remove the last wait, the late veto or
accounting for pending charges to see false acceptances. Reusing an early
Linux stop instead leaves work behind despite refusal.

Visible targets retire immediately after each successful modeled pass.
The grid deliberately varies correlated failures but includes no arbitrary
actor interleavings or kernel durations. Recovery and late-transfer vetoes
are assumptions. The replay tests exercise actual selected C branches.
No outcome count here estimates a probability.

## Enrolled behavior lane

Read the [Linux](../../src/sys/linux/README.md) and
[macOS](../../src/sys/macos/README.md) prerequisites first. Use a fresh
disposable guest per attempt with an independent outside controller able to
stop the entire guest even if all local actors stall. Bound a suite at 900 s.
Capture the guest state privately and stop on the first failure. Never reuse
an unresolved lease or delete its claim to resume testing. Names, PIDs, UIDs,
raw command lines and private paths stay out of published data.

The acknowledgment flag checks operator intent only. The lab must supply
actual containment, enrollment, credentials, a trusted interpreter accessible
to the payload and capacity for the declared cohort. Choose one matching row.

```sh
python3 -I -B tests/unix/behavior.py --guard "$guard" --lab linux-enrolled --expanded --scale --independently-supervised
python3 -I -B tests/unix/behavior.py --guard "$guard" --lab macos-leased --leased-uid "$uid" --expanded --independently-supervised
```

The unchanged default count is 57 per OS. Expanded adds a paired grandparent
loss control (Manual continues with its parent alive, Auto returns 125) and
seven-wide and four-deep detached trees on exit 23 and timeout 124. Check the
binary stream tails after the retirement check. Linux scale adds 24- and
72-child exit and 72-child timeout. Require every declared child plus its
primary to be live and pinned before release. Linux cross-checks kernel
parentage and the exact cgroup roster. Allow 148 simultaneous pidfds for the
72-child timeout plus the driver's other open files. Darwin checks reported parentage,
session and exit registrations within the eight-member lease limit.
A 72-child Darwin launch is outside that contract.

Expanded repeats the timeout tree twice. With a prefilled stderr pipe
the child signals readiness then tries to write one more byte. Hold
the reader open and unread. An early writer exit fails the liveness
check. In a separate case close the reader before launch and keep the
fixture silent on stderr so only the CLI faces a broken diagnostic pipe.
In both cases check the original member pins immediately at CLI notification,
then require absence, status 124 and unchanged blocking mode on the
shared writer. That gives 65 expanded cases per OS or 68 with Linux
scale. The driver cannot date the write syscall or establish the exact
instant of retirement relative to diagnostic output.

For timeout trees, observe liveness through a checkpoint 500 ms before
the lower bound, then watch the CLI and all members with a separate set of
registrations through that bound. Recheck the original pins after registration.
Use the timestamp before creating the launcher plus the requested interval.
This can catch premature exits only when observed early. A delayed observer
cannot reconstruct kernel exit times. Inspect the original pins immediately
upon CLI notification, before draining streams. Keep the stronger independent
lab evidence separate. A quiet run or a pass count cannot certify absence
of unobserved members.

## Headless speed study

Freeze one version 5 plan per OS, architecture and build before collecting
any data. Keep versions 1–4 under their original protocols. Do not backfill
missing observations or combine versions. The kit supplies ordering,
contracts and offline analysis. A lab must supply
the independent launch adapter, clock, process observer and whole-guest
deadline. No unqualified fallback runner is provided. Before admission, verify
the native behavior lane for that build, test the outer cutoff with a benign
control, verify the observer sees short-lived generations, and pin source,
build flags, toolchain, binaries, environment, power policy, affinity where
supported, enrollment and controller. Keep these fixed throughout. Missing
prerequisites mean unsupported. Never infer lab provenance from hashes alone.

Use an absolute executable for every symbolic binary in each slot's `argv`.
Run without a shell or terminal, with the plan's working directory and
environment, empty stdin and separate captured output pipes. Use the same
launch chain. Linux compares an enrolled nonroot caller in Manual and Auto
with GNU timeout and a direct floor. Darwin compares the two leased modes
only. A root direct launch would change identity. The direct control has only
the independent outer limit. GNU timeout is a speed comparator with a different
protection contract. Use separate true and false binaries returning 0 and 1
respectively, with no output. Do not pool tasks or subtract a floor.

| Phase | Design | Linux slots | Darwin slots |
| --- | --- | ---: | ---: |
| Sensitivity | 8 randomized paired rounds before warmup and 8 after primary, alternating first condition | 256 | 128 |
| Warmup | 2 complete rounds | 64 | 32 |
| Primary | 32 rounds of 4 balanced orders per task with the extra probe off | 1,024 | 512 |

Seed 61695 assigns randomized labels to a balanced order and shuffles blocks.
Within each round each arm occupies all positions equally and every ordered
predecessor pair within blocks occurs equally. Execute once, in order. Keep
all attempted slots, with no reseeding, replacement or extension. Stop on
unsafe conditions, unresolved containment, observer loss or insufficient time.
The pooled sensitivity screen rejects an absolute median paired on-minus-off
effect over 500 µs in any cell or a spread over 500 µs across arms of one
task. The plan also prespecifies a separate order screen. Apply the same
limits within the eight on-first and eight off-first pairs per cell. Reject
an absolute difference over 500 µs between those two signed medians in any
cell. A slower second trial can cancel in the pooled median. Report the
paired differences, medians by order and signed on-first minus off-first
median gaps. For each eight-round window report and screen its cell
medians and within-task spread at the same 500 µs threshold. Reject an
absolute early-minus-late median gap over 500 µs per cell. Even a single
absolute paired excursion over 500 µs anywhere withholds the ranking.
Show each cell's maximum absolute difference and exceedance count.
Apply the same median and spread limits in all four window-by-order
strata (four pairs each). Reject a within-cell range over 500 µs across
their four medians. Interactions can disappear in both marginal screens.
This conservative veto can suppress rankings under host noise. Sixteen
pairs cannot establish negligible p95 interference. These screens concern
the incremental probe. They do not measure common observer overhead.

### Observation contract

Write separate append-only header (one row), launch and independent receipt
streams. Use UTF-8 JSON objects, one per LF-terminated line, at most 16,384
bytes including LF. Use integers for times and counts and JSON booleans for
flags. SHA-256 values are lowercase hex. `kit.encoded` defines sorted compact
ASCII JSON for object hashes, without a newline. `test_kit.fixture` is an
in-memory schema example. Keep raw evidence and signatures outside the
published package. Verify the source of both streams independently.
For exit 1 inspect `invalid_input` for the first bad line (one-based)
and byte offset (zero-based) per damaged stream. With a valid manifest,
the CLI reports usable prefixes and allowlisted measurements from failed
and unmatched rows in `diagnostics`. It never ranks a damaged study.
When each stream's surviving timestamps are internally ordered, a
contradiction between streams stops both prefixes at that pair, even on
interruption. An inversion confined to one stream stops only that stream.
Retain the other stream's unmatched measurements.
Preserve the original suffixes separately, including unparsed bytes.

* Header fields are `protocol` (printed plan digest), `session` (opaque clock
  epoch and session hash), `revision` (40 hex), `architecture` (`x86_64`
  or `aarch64`), `origin` (fixture or lab),
  `resolution_ns` (1 to 100,000) and `identities`. Hash guard, true, false,
  controller, observer, build manifest, environment manifest and qualification
  record, plus Linux helper and gnu. Use the exact keys in `kit.contract`.
* Both streams bind `binding` to the header digest, `epoch` to session,
  `slot` to the zero-based index, `treatment` to the slot digest, and
  `result` to ok, failure, unsupported, invalid, infrastructure, interrupted
  or unknown. Use the exact field lists in `kit.RUN` and `kit.PROOF`.
  Retain incomplete records as failures, with nulls for unavailable readings
  and a non-ok outcome. Preserve any malformed tail verbatim. Failed trials
  still contribute known clock readings. The auditor flags overlapping slots,
  unknown prior finish times and missing campaign origins in later records.
  A subsequent valid row cannot restore eligibility.
* Launch records hash the actual executable, payload, stdout and stderr as
  `executable`, `payload`, `out` and `err`. Record the actual status.
  Compute `argv_sha256` from the argument vector submitted, replacing only
  verified executable paths by symbolic keys. Never copy it from the plan.
  Use `kit.submitted` with the original argv bytes and pinned absolute path
  bindings. Require the exact qualified guard path and `guard_auto_alias`
  false for both guard arms, null for peers. A basename ending in `-auto`
  changes mode before argument dispatch even for identical binary bytes.
  In every slot record `root_generation` from the exact process created
  and waited for, independently of the observer. It must match the ledger's
  `payload` for direct, `wrapper` for GNU timeout or `cli` for either guard.
  Keep the command and observer identities independent.
* Both streams use the same `monotonic_ns` clock and origin. The outer
  controller arms a 15 s slot with at least 10 s left at launch. Reserve the
  full slot inside a 3,600 s campaign from first arming. The guard deadline
  is 5 s. Any wait minus launch of 5 s or more vetoes ranking the entire
  study, including when timely command exit is followed by slow settlement.
  Record the elapsed value. This veto alone cannot diagnose early expiry.
  Stop a stalled guest independently even if its clock stops.
* Require `armed ≤ start ≤ launch < wait ≤ snapshot ≤ end ≤ begin ≤ finish < cutoff`.
  Start capture, enter process creation, timestamp the first exact child wait,
  inspect independent membership within 500 µs, finish capture including both
  pipes, then begin and finish the independent drain. Treat an ambiguous
  snapshot as unknown. A snapshot after wait is an observation at a delay,
  never an atomic view of kernel exit. Report wait minus launch as primary,
  end minus start as capture, their difference as outside time, and report
  snapshot lag, gap to drain and duration of drain separately for each slot.
  Inspect previous finish to arming (`idle`) and arming to launch
  (`dispatch`) by arm before interpreting a result. A one-sided pause can
  change a host's condition without changing any measured interval. Report
  it as a possible confound. These diagnostics have no calibrated veto.
  Dispatch overlaps capture. Never sum the two.
* The independent receipt records `admitted`, `deadline` (outer protection
  verified), `complete` (outer coverage), `at_snapshot` (empty, live or
  unknown), `remaining`, `forced` and final `empty`. Require complete proof
  of an empty boundary with no forced cleanup even when `observer` is false.
  This delayed snapshot alone never establishes retirement by root exit.
  With the probe off use an empty `members` map and `terminal` list, and
  null for `probe_complete`, `lost_events` and `roster_sha256`.
* In every slot the independent outer ledger must supply `outer_members`
  (role to token) and `exit_order` (each token once in kernel terminal
  order, earliest first). Require every other generation to have retired
  before the original root's exit. Separately record `retired_before_root`
  as one token per nonroot whose reap or disappearance and discharge of
  wait custody the independent source establishes strictly before root
  exit. Exclude the root, which the launcher waits for. A terminal but
  unreaped generation fails this check even if absent by the snapshot. Preserve unknown order, event loss,
  ties that cannot be resolved at source or a missing original as an
  incomplete receipt with `complete` false. Neither delivery order nor
  the order of userspace waits can resolve such cases. Do not guess a
  total order or infer one from a later empty snapshot. Without a trusted
  ordering source the study is unsupported, including probe-off slots.
* Version 4 also rejects impossible terminal orders on successful true/false
  slots. On Linux the payload exits before both the reaper and boundary.
  The reaper exits before the watchdog and both watchdog and boundary exit
  before intake. This relies on the natural stop before timer transfer.
  Do not apply it to a timeout. On Darwin each count child waits for its
  witness. The directory check and initial count precede the signal pair,
  then the stub check precedes release. Under the lease accounting premise
  the payload and eight primary reserves exit before the verifier witness.
  The primary verifier then exits before the custodian. Backup exits follow
  the custodian and precede the final count witness. Siblings can exit in
  either order. These are consistency checks on the independent record.
  They cannot supply a missing event or prove the lease accounting premise.
* In both ledgers bind the roles in `kit.roles` and all additional actors
  (`extra-1`, `extra-2`, …) to distinct session-local generation tokens.
  Use HMAC-SHA-256 with a private random session key over the same canonical
  original generation identity across the launcher, outer ledger and probe.
  Never use a PID alone or include the slot in a token. Keep raw identifiers,
  source evidence and the key private. Count each terminal generation exactly
  once. Record `probe_complete` true only for uninterrupted coverage from
  before launch through the final event flush, with zero `lost_events`.
  Unknown loss, ambiguous identity or missing coverage disqualifies the study.
* Independently collect all original generations inside the outer boundary,
  including brief helpers. With the probe on, set `roster_sha256` to
  `kit.digest(sorted(tokens))`
  from this independent ledger of unique generations, never from the probe
  lists. Both probe lists must match the ledger, including the role map.
  Number additional roles consecutively from one in original creation order. This catches omissions from
  both lists and equal-count substitutions when the ledger is intact. If
  independent acquisition is unavailable the probe is unsupported. Matching
  hashes cannot rule out common omissions across all sources.

```sh
python3 -I -B tests/unix/kit.py audit linux "$out/header.jsonl" "$out/launches.jsonl" "$out/receipts.jsonl"
```

Substitute `darwin` for its study. Exit 1 means invalid input, 2 means no
eligible ranking and 0 means a complete declared lab sample passed the
mechanical checks. The auditor cannot authenticate the adapter or prove that
a claimed outer deadline was enforced. Inspect the original evidence before
any use. Synthetic data must remain labeled fixture.

The auditor emits `ordered_timings_ns` in plan order for every accepted
pair across sensitivity, warmup and primary slots. The first idle interval
is unknown (`null`). Rejected and unpaired observations retain their own
diagnostics. A partial timing table does not qualify a study. The signed
`early_minus_late` field in `probe_windows_ns` compares the two medians
of paired probe differences for each cell.

### Interpretation and open challenges

Each primary cell has 128 observations, enough for a descriptive p95 at
nearest rank 122 with six values above that position. Show the slowest seven
linked slots, median, p95 and within-task sample place. Equal values share
place. Report signed left-minus-right p95 differences using 20,000 paired
circular block resamples (seed 61696), drawing 16 adjacent round pairs jointly
across all tasks and arms. Report percentile 95% intervals and a Bonferroni
family adjustment for twelve Linux or two Darwin contrasts. Linux
includes three direct-floor contrasts per task. `all_arms` includes
the unguarded floor for orientation. Only `sample` ranks the tools.
The report records the target, headless context, protocol and revision.

The `descriptive_contrasts` table uses the same draws for capture and
outside times, each computed within a launch. Report left minus right
p95 in nanoseconds. `paired_95_ns` is pointwise. `simultaneous_ns`
adjusts jointly for the two descriptive endpoints across 24 Linux or
four Darwin contrasts. This family is separate from the primary family.
Only about 21 draws reach each adjusted Linux descriptive tail. These
intervals do not cover both families jointly. Percentiles do not add.
The independent ledger provides order, without a calibrated root exit
instant. The launch-to-wait bracket still includes scheduling and the
delay before the driver notices completion. Neither descriptive endpoint
changes eligibility or rank.

The Windows release study ranks elapsed time through capture and counts
verified forced drains separately. Here launch to wait determines the
sample order. A forced drain vetoes ranking of the whole campaign. Keep
these studies separate even when comparing the same nominal workload.

Dependence beyond adjacent rounds, host drift and the sparse tail limit coverage. This is an
exploratory estimate. It does not establish a mechanism, superiority,
equivalence, production improvement or timeout ranking.

Two independent source reviews challenged the cutoff, enrollment and
witness assumptions. A permanently privileged extra Linux sentinel would
broaden authority and still share the kernel. A Darwin verifier running as
another UID cannot assume the same signaling rights. An administrative
change between samples is still outside the lease contract. Loss of every
stop authority, unbounded kernel stalls and resource exhaustion can still
defeat physical cleanup. No finite model, replay or passing behavior suite
removes those assumptions. Native pressure, suspension, concurrent failure,
whole-tree CPU and independent cleanup measurements remain separate work.
