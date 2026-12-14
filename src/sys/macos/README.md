<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

# Experimental macOS command

**Source candidate only.** Native build, privileged enrollment, cleanup and timing remain unqualified. Keep the default backend refusal. Use a disposable, independently supervised Mac lab with an outer finite deadline that contains all helpers and detached descendants. Do not install a setuid executable or grant ordinary users access to the root controller.

## Build and invocation

Select `--features macos-experimental` and `--bin process-tree-guard` on a matching native Intel or Apple Silicon Mac with Rust 1.88 or newer and Apple's SDK, Clang and libtool available through `xcrun`. The full and deadline roles support these command forms.

```text
process-tree-guard --leased-uid --timeout SECONDS -- /absolute/program [ARG ...]
process-tree-guard --leased-uid --timeout SECONDS --shell sh|bash --command-b64 BASE64
process-tree-guard --leased-uid auto [--timeout SECONDS] -- /absolute/program [ARG ...]
process-tree-guard --leased-uid auto [--timeout SECONDS] --shell sh|bash --command-b64 BASE64
```

The acknowledgment takes **no number**. Manual runs watch the immediate parent. Automatic runs watch the captured ancestor chain. Manual requires `--timeout SECONDS`. Auto accepts that spelling or `--timeout=SECONDS`. Without an explicit Auto timeout, use `PROCESS_TREE_GUARD_AUTO_TIMEOUT`, then `PROCESS_GUARD_AUTO_TIMEOUT`, then `HARNESS_AUTO_TIMEOUT`, defaulting to 7200 seconds. Timeouts must be finite, positive and at most 86400 seconds. Setup consumes that budget. The payload inherits descriptors 0–2, starts in `/`, and receives only `PATH=/usr/bin:/bin`, `HOME=/var/empty` and `TMPDIR=/private/tmp`.

The [Unix entry](../../unix_cli.rs) preserves ordinary exits including 124 and 125. A signal yields 128 plus its number. A confirmed timeout yields 124. Owner loss, failed setup, failed exec or uncertain cleanup yields 125. [Final CLI messages](../../../README.md#unix-command-candidates) are best effort. Hooks, interactive elevation, extendable runs, Windows shell modes and general same-user execution are outside this candidate.

Set `PROCESS_TREE_GUARD_DIAGNOSTICS=1` for stage and custody flags on
preflight or unconfirmed supervision failures. Preflight means payload
launch was never attempted. A startup helper may still have run.
Both output modes preserve a reported preflight errno when available.
A failed owner-chain check can have no associated syscall error, so it
reports preflight failure without assuming a missing process.

On failure, `requested` records the original monitor observation before
cleanup. Its values include `timeout`, `owner-ended`, `exit-pending`,
`exit-at-expiry-pending` and `exec-refusal-pending`. An absent observation
is `undetermined`. A pending exit still needs its exact wait. A value of
`drain_failed=1` records failed cleanup, a missing primary wait or a
missed final cutoff, including a failure at the claim release stage.
These messages do not change the guard failure status of 125.
`release-unconfirmed` means the supervisor created a claim without
recording a successful unlink. A late unlink is reported as `unlinked`
and still fails the deadline. Pending flags describe outstanding waits,
not proven live processes. Zero means no such observation was recorded.
The custodian returns a distinct nonzero status for a timely prelaunch
cancellation with exact reserve retirement. Only rollback accepts it.
It cannot authorize a completed drain, a payload result or claim reuse.
A missing report or a clear flag never authorizes reuse.

## Lab enrollment

- Require a trusted single-threaded root process with real and effective UID and GID zero, valid standard streams, default child handling and exclusive child-wait ownership.
- Reserve one unused, non-login UID and GID in 60000–64999. No account or group may resolve to either ID. Externally prevent other admissions, credential changes, set-ID execution, persona transitions and privileged helpers throughout the run. This code cannot enforce those environmental assumptions by itself.
- Restrict the lab to workloads that cannot interfere with the holders or the same-UID verifier, including by [signaling or suspending it](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/kern/kern_sig.c#L316-L338). Verify task access and signal policy on the actual workload images. The lease alone does not isolate the verifier from peers.
- The fixed directory `/private/etc/process-tree-guard-macos` must be owned by `root:wheel`, mode 0700. Its `enrollment` file must be a singly linked regular file owned by `root:wheel`, mode 0600. Both must have no extended ACL. The file contains exactly `PTG_MACOS_EXPERIMENTAL_M8_V1 <uid> <gid>` with single spaces, five decimal digits per ID and a final LF. No environment variable selects the lease.
- Only one invocation may hold the enrollment lock. An existing `quarantine` file blocks reuse. An administrator must independently reconcile any failed or abandoned claim before permitting reuse. A timeout or a list with no visible processes cannot clear a claim.

## What the code checks

1. [lease.c](lease.c) checks descriptor capacity, creates an exclusive on-disk claim, verifies directory and process census results, checks UID accounting and requires a dropped sibling to terminate a controlled probe with an exact SIGKILL wait. Two holders pre-stage eight reservation children and one verifier each. The supervisor holds the backup. Both verifiers publish their identities before launch. The supervisor checks its own reserve bank and requires a fresh acknowledgment from the custodian after the custodian checks its bank. The custodian checks the original supervisor independently of socket EOF.
2. [supervise.c](supervise.c) watches owner and original-process events with kqueue. A trusted stub drops credentials, closes control descriptors and reads back both `RLIMIT_NPROC` limits at eight. A second verifier checks for exactly one charge while the stub waits for permission to exec. This cap can change valid workload behavior. An uncertain owner snapshot allows at most 20 ms for an original exit event within the deadline. During this interval the supervisor cannot authorize execution or certify a normal exit. Timeout requires both permission to exec and an observed exec event.
3. The supervisor requests cleanup on original exit, deadline or owner loss. [XNU can report exit before waitability](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/kern/kern_exit.c#L2353-L2428), so a notification initiates drainage. Only the exact child wait supplies status. Before release the custodian independently registers for the gated child's exit and each captured owner's exit. It checks the child's PID, birth time, parent and credentials. For owners it rechecks PID, birth and the captured parent links, starting from the supervisor. Manual covers the direct owner. Auto covers the captured chain. It also watches the launch seal, the absolute deadline and supervisor disconnection. The independent custodian transfers the eight parked children to the leased UID and retains their exact exits with `waitid(WNOWAIT)`. Under the [XNU accounting assumptions](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/kern/kern_prot.c#L697-L727), those eight charges block new workload forks even after a double fork or session change.
4. The nonroot verifier enumerates the leased real UID. It checks each candidate's identity and credentials between matching kernel audit tokens and requests [version-checked signaling](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/kern/proc_info.c#L3330-L3416). A changing [exec identity](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/kern/kern_exec.c#L6633-L6638) requires fresh samples. The verifier allows three attempts per target per pass and requires a complete pass before a positive witness can count. A permanent fault remains disqualifying. The supervisor reaps the original child if still owed. With all eight retained charges, the verifier must see rejection at nine and a successful, reaped fork at ten. The latter accounts for the eight charges, verifier and new fork. This test depends on every in-flight creation remaining charged.
5. The helpers share an absolute cleanup cutoff that can only move earlier. The cleanup budget is five seconds. The backup can attempt rescue after a failure or half-budget cutoff. Rescue cannot certify success. Release requires confirmed custody, exact waits, a fresh two-slot emptiness check, final census and the original quarantine inode. Loss of the supervisor before release leaves the claim in place. A late clock failure after verified release can still produce 125.

The supervisor preflights remaining descriptor slots before claiming the
lease. It rechecks the enrolled directory, locked record, exact IDs and
claim identity before GO and release. An observed mismatch vetoes release
even if restored. This cannot detect every change between checks. Keep
administrative changes out of the enrolled session. See the
[scripted challenges](../../../tests/unix/README.md).

The shared cutoff can move earlier while either holder polls. The
supervisor and count probe check it while the stub is gated. A count
child can be paused before dropping credentials and remain invisible to
the leased UID census. A missing exact wait for that child keeps the
claim in quarantine even after subsequent successful checks. Both holders
resample it during active waits. The backup keeps half its remaining
window for recovery if a reserve stalls, subject to the existing 250 ms
cap on waiting for reserves. After the exact custodian wait, the supervisor
reads the final limit again before authorizing release. The midpoint
reserves time for rescue while the custodian is outstanding. A successful
wait that crosses it still counts if observed before the hard cutoff.
Polling, uninterruptible
calls and suspension can cross a cutoff. Late evidence still vetoes success.

### Admission and expiry races

Every helper fork, including the directory lookup, now follows the
exclusive claim. A directory error therefore leaves quarantine too.
A helper stopped before its first instruction cannot read a cancellation
or install its own alarm. Neither privileged holder signals it. A lost
wait blocks reuse, and the outside controller must end the guest.
The directory and signal probes recheck the deadline even after a
successful exact wait. Late reaping clears the pending child but cannot
authorize another startup step. The signal probe, custodian and reserve
forks check the live deadline and shared seal again after their sockets are configured.
The signal probe requires both an accepted operation from the sender
and the expected terminal wait on the original target. A target that
already retired cannot by itself establish that capability.
After setting a relative alarm the helper rechecks the absolute end.
This detects an arm that finished too late, but cannot bound a suspension
inside a later call.

A general drain seal before expiry can wake the supervisor even if the
custodian stalls before notifying its socket. Owner and original-exit
seals still require independent observations. After noticing a seal
the supervisor permits at most one more 100 ms health interval for
corroboration, capped by both absolute limits. Missing evidence gives
125. A peer note alone cannot authorize an exit. If the deadline passes
during health checks the supervisor preserves its final event harvest.

The supervisor reserves the stub before the sole payload fork. A seal
that wins this race excludes the fork. Only a seal with no reservation
permits cancellation without a sweep on startup loss. A failed fork
keeps the reservation. Before acknowledgment a dropped stub can already
exist, so loss of the control channel still requires a sweep in that
case. An explicit drain still requires the regular witness. Reservation
does not prove a birth or discharge an exact wait.

The custodian closes launch permission before cleanup, even if the clock or notification fails. The supervisor checks the shared flag before sending permission. The trusted child checks it once more after receiving permission and must unmap the read-only page before exec. A later stop still owns cleanup of an already authorized launch.

The custodian waits on its control socket and registered exits together.
[Apple's kevent interface](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/kevent.2.html)
supports both filters. Read readiness never substitutes for the control
byte. The custodian checks the shared seal at most 100 ms apart plus
scheduling and system-call delays. It samples pending events once more
without blocking on expiry before starting a sweep. A validated exit
batch samples the clock before sealing. A single lock-free word commits
the first reason and the minimum bound together. Two bits encode the
reason, one bit records the sole payload fork reservation, and the
remaining bits encode nanoseconds from the immutable start. Later updates can only shorten the bound. A holder paused before
publication has supplied no evidence to its peer. A delay before control readback or queue close cannot
grant a new five seconds. A matching owner or child exit or a seal can start the sweep while the supervisor is paused. Owner exit takes precedence over child exit in a single returned event batch. The first committed seal wins across batches. A custodian owner wake vetoes a conflicting result unless the supervisor independently confirms owner loss. Neither event certifies the result. An in-time wake requires confirmation by the actual drain command and the original live supervisor. At expiry a final poll may also record an exit. If a second clock sample independently confirms expiry, the custodian can certify its sweep without receiving another byte. A malformed control byte read across expiry still vetoes certification. A receive error alone cannot establish expiry, even when its error number is `ETIMEDOUT`. Only the supervisor can authorize release after checking the waits and settlement evidence. The first seal records whether the custodian already observed the original exit. A later seal cannot overwrite that fact.

After observing expiry the supervisor takes a final nonblocking event sample if necessary. It retains the first original exit indication and whether exit was observed before cleanup by either holder. With confirmed exec, a clean gate and a successful drain, an observed terminal child keeps its waited status. A `SIGKILL` first observed after a drain seal can come from the custodian. In this ambiguous case expiry takes precedence and the guard returns 124. A self-sent kill can produce the same evidence. Event observation cannot establish the exact exit time or sender.

## Qualification still required

The [native behavior driver](../../../tests/unix/behavior.py) selects `--lab macos-leased`. Its numeric `--leased-uid` argument checks the expected identity independently. The `--independently-supervised` acknowledgment assumes a separate working outer guard. Run only after enrollment and containment review. The driver includes 20 detached-exit trials, owner loss and competing leases. Separate native qualification must still exercise sustained child creation during cleanup, custodian loss, clock errors and suspended helpers. Suspend the supervisor after release and again between sealing and sending the drain request. Verify independent cleanup, then compare timely resumption with a lost peer or missed cutoff. While the supervisor is stopped and the original command is live, end a watched grandparent in Auto and verify cleanup. The same outside-chain exit in Manual must leave the command running. Check both orders of owner and original exit within one batch. Delayed or missing notifications can defer cleanup until the independent deadline. The extra queue, identity checks and wakeups need native latency and CPU measurements. Concurrent loss of both holders, repeated image changes preventing stable identification, suspension beyond settlement or a stalled kernel can leave survivors. The 300 ms timeout case depends on observing exec in time. Missing that evidence requires 125 and fails that case. Quarantine prevents ordinary reuse and cannot terminate a survivor.

## Historical feasibility evidence

The following probes and pinned source reviews predate the command candidate. They do not establish that the privileged protocol works.

## Native target refusal

On ARM64 macOS, the native Cargo check for the Linux-only feature returned the expected unsupported-target diagnostic and produced zero product artifacts. An independent check confirmed that the temporary scratch directory and compiler group had retired. [Current native build evidence](../../../tests/evidence/macos-explicit-linux-feature-refusal-20261123-summary.json)

## UID witness probe

XNU charges a fork to the caller's real UID before admitting the child. A dedicated-UID design can use a non-root verifier with `RLIMIT_NPROC=2` as a conservative emptiness witness, provided an exclusive lease prevents new work under that UID. [XNU fork accounting](https://github.com/apple-oss-distributions/xnu/blob/main/bsd/kern/kern_fork.c)

The native arm64 probe on macOS 27.0.1 first forked and reaped a baseline child. It then held a same-UID peer alive, verified the process-local limit of two, and observed `EAGAIN` from the witness fork. The peer exited after its release pipe closed. The evidence covers rejection with a live peer. [Native probe evidence — raw archive withdrawn](../../../tests/evidence/README.md#withdrawn-private-evidence)

## Native kqueue process events

An ordinary-user probe on physical macOS ARM64 observed an ordinary fork event with a zero data field. On the same gated child, separate recursive tracking registrations using NOTE_TRACK, NOTE_TRACKERR and NOTE_CHILD each returned ENOTSUP. An exit-status subscription on that child succeeded, and its event agreed with waitpid on exit 7. The child was reaped naturally and a separate check found the process group gone. This rules out the tested kqueue registration path as a source of recursive child identity on this kernel. [Source, raw native receipts, and cleanup — raw archive withdrawn](../../../tests/evidence/README.md#withdrawn-private-evidence)

## Teardown requirements

Apple's published XNU source implements broadcast signaling by collecting a PID list under the process-list lock, releasing the lock, and then signaling the listed processes. The collection skips processes in the middle of being created. These source observations describe the pinned revision below. No observation of the kernel's internal snapshot is claimed. [Broadcast signaling](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/kern/kern_sig.c#L1566-L1598) · [PID collection and delivery](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/kern/kern_proc.c#L3853-L3901)

This permits a schedule in which a listed process creates a same-UID child after the collection and dies in the sweep. The new child can take the same role at the next collection. With at least one free process slot on each pass, any fixed sweep count admits this schedule. This is a source-based counterexample to a termination bound for repeated sweeps.

A successful fork by a trusted non-root verifier with both `RLIMIT_NPROC` limits set to two proves that the verifier and its new reservation were the only charges to the leased real UID at the accounting increment. A drained receipt also requires sealed admission, verified witness output, and evidence that all surviving workload processes and in-flight creations remain charged to that UID. A missing or failed witness leaves the lease quarantined and unavailable for reuse. The fixed eight-charge design above still needs native proof that it prevents continued process creation during teardown and drains existing members. [XNU fork accounting](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/kern/kern_fork.c#L236-L273)

Two related interfaces have narrower documented roles. Apple's descendant-scoped Endpoint Security client requires an entitlement and delivers authorization and notification events. The published coalition termination request marks the request and reports completion when the active count reaches zero. Both would require separate proof of bounded whole-tree teardown. [Endpoint Security descendants client](https://developer.apple.com/documentation/endpointsecurity/es_new_descendants_client%28_%3A_%3A%29?changes=_2_1_1&language=objc) · [XNU coalition termination request](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/osfmk/kern/coalition.c#L2030-L2085) · [XNU coalition count and notification](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/osfmk/kern/coalition.c#L1775-L1818)

### Retained child accounting

An ordinary-user test on physical macOS 27.0.1 ARM64 checked `fork` and `posix_spawn` at the same process-local limit before, during, and after retaining one exited child. Both calls succeeded before retention, returned `EAGAIN` while the exact child was held with `waitid(WNOWAIT)`, succeeded at the next higher limit while it was held, and succeeded again at the original limit after it was reaped. All eight trials completed. The first attempt failed calibration because it reused the inherited hard limit after XNU clamped it. The corrected attempt recorded the effective limits. Both attempts verified scratch and process group cleanup. [Sources and both native attempts — raw archive withdrawn](../../../tests/evidence/README.md#withdrawn-private-evidence)

The observed one-entry shift supports the hypothesis that a retained exit could help fence fork admission for a dedicated UID. The shared-UID test covers accounting only. Credential transfer at saturation, reserve custody, concurrent fork publication, and bounded cleanup on supervisor loss remain open. [XNU reap accounting](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/kern/kern_exit.c#L2593-L2617) · [XNU process limit clamping](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/kern/kern_resource.c#L1568-L1589)

Archive SHA-256 edcf989f29c5769973ab339c9ea07eede811fe38d636245d7ceb931bec085610.

A second physical Mac experiment tested who controls a retained child. The same-UID nonparent received `ECHILD` in both cases. The exact retained child disappeared after explicit reaping in the control and after the owning parent exited in the other case. This verifies that the reservation depends on continued custody on the tested macOS build. The first native compile failed its format checks. Both attempts and independent scratch and process group cleanup receipts are preserved. The test used ordinary credentials and did not exercise privileged UID transfer or concurrent publication. [Custody protocol, sources and receipts — raw archive withdrawn](../../../tests/evidence/README.md#withdrawn-private-evidence)

Archive SHA-256 470527f7e8fd5f95c74404638035da5c082fc41a775b3e0ba14c4ff19dad34eb.

Backend acceptance still requires the shared process behavior tests and 20 escape repetitions with no survivors. [Shared behavior tests](../../../tests/support/shared_process_behavior.rs) · [Issue #1](https://github.com/WikdSolvemProbler/process-tree-guard/issues/1)

### Coalition source review

Coalitions offer kernel-maintained fork grouping, but the examined XNU termination request does not kill live members or stop existing members from forking. It marks the coalition for an empty notification. Adoption refuses a terminated or reaped coalition, while termination is finalized only after the active count reaches zero. The syscall also requires privileged-coalition membership. Consequently, root or privileged coalition access alone does not establish the required bounded kill/drain fence. These source findings leave coalitions useful as a grouping component and leave other private interfaces unqualified. The dedicated-UID fork-fence and privileged-custody requirements remain open. [Termination and fork semantics](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/bsd/kern/sys_coalition.c#L88-L93) · [Adoption](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/osfmk/kern/coalition.c#L1847-L1888) · [Termination implementation](https://github.com/apple-oss-distributions/xnu/blob/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea/osfmk/kern/coalition.c#L2034-L2085)

This review pins public XNU revision `f6217f891ac0bb64f3d375211650a4c1ff8ca1ea`. It establishes no mapping to the installed macOS kernel and excludes no unexamined private interface. [Structured source references](../../../tests/evidence/macos-coalition-source-review.json)

### Deferred administrator validation

The corrected fixed-M8 credential/quota control compiled on the physical macOS ARM64 host with an explicit SDK. The earlier header failure and incorrect zero-group-readback source are preserved; that source never ran as root. The reviewed corrected invocation stopped at sudo authentication before either the privileged controller or native control started. Administrator-only tests are deferred at the user’s request and tracked in [issue10](https://github.com/WikdSolvemProbler/process-tree-guard/issues/10). The archive preserves sources, binaries, exact plans and refusal logs. Ordinary-user checks and identity-verified cleanup completed after preservation. There is no privileged native result, fork-fence proof or custody qualification from this preparation. [Prepared inputs and refusal evidence — raw archive withdrawn](../../../tests/evidence/README.md#withdrawn-private-evidence)

Archive SHA-256 487ec5a2899c4312ea2a15c0cc35ade3bcc6ece106ddd5cee310bf80690459bd.
