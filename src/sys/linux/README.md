# Linux

Linux has two opt-in execution paths. The default CLI remains disabled.

| Cargo feature | Targets | Execution context |
| --- | --- | --- |
| `linux-ordinary-library` | x86-64 and ARM64 GNU Linux | The enrolled caller’s context. A matching helper runs for each invocation. |
| `linux-separate-service` | Native x86-64 and Arm64 GNU Linux | A configured systemd service. Every client call requires `--separate-service-context`. |

## Ordinary library and command

[Manual and Auto](ordinary.rs) capture the original owner handles and a finite deadline.
[Manual](../../../README.md#opt-in-linux-ordinary-component) watches the parent.
During setup, Manual also verifies the captured parent's own parent ID.
Reparenting during that check can refuse a launch. After admission, the
grandparent is outside Manual's watch set.
Auto watches the chain through PID 1. Both require an enrolled, single-threaded
child subreaper with exclusive custody of its child waits.

The [source command](../../../README.md#unix-command-candidates) enables and
checks child subreaping at startup. It uses the same per-invocation helper and
the same retirement evidence as the library. An absolute path avoids CLI search.
A relative path is anchored at the original working directory. A bare name
uses PATH. Both preserve the supplied argument zero. Only the CLI resets the
Rust runtime's ignored SIGPIPE disposition for the launch.

The [native code](ordinary) starts the helper, supervises the command in its
cgroup and checks the original waits and retirement record. It installs no
daemon. Build and deploy the helper with the library that produced it.
On `Unconfirmed`, retain independent supervision until the original helpers
and descendants have exited and the caller has recovered child-wait custody.
An empty cgroup alone cannot establish those facts.

The first parent sample precedes the procfs reads. A changed parent invalidates
capture. No observation can reconstruct an owner lost before its first sample.
Once the watchdog holds the original payload pidfd, it checks the owners,
reaper and payload again on a deadline wake. The reaper makes the corresponding
zero-time check with the watchdog as its peer after releasing the launch gate.
An invalid final snapshot or a lost peer cannot certify a payload exit. Otherwise an observed owner exit takes precedence over a
pending payload exit, which takes precedence over the timer. The first committed
stop still wins. Simultaneous readiness does not prove the order of events
while both controllers were off CPU.

The intake pins the same cgroup before the first clone into it and the same
payload pidfd before release. Success requires matching payload and leaf
identities. A controller can publish a stop and then stall before sealing
the lease. The reaper checks both conditions before releasing the payload.
The payload checks them when it receives the release and again after it
restores the caller's descriptors and signal mask. The final check and
`execve` are separate operations. A later stop still requires physical
cleanup.

The watchdog also wakes on payload exit. If the reaper stalls,
the watchdog allows at most one 50 ms inspection interval before acting,
subject to the original deadline and any earlier published stop. An early
watchdog intervention alone cannot establish a natural exit.

The intake checks the original owners, payload and clock on its existing
inspection cadence. Two observations without a committed stop trigger
recovery. Within the five-second settlement window, the intake checks for
a physical stop after 50 ms and missing evidence after three quarters of
the window. A stop can predate a pending clone. Only a held payload pidfd
lets the intake use the later check. It checks queued messages before declaring a stall. The watchdog
reserves half the window for recovery if the reaper stalls. The final
helper waits reserve the last eighth for fencing. These are decision points
for scheduled code, not guarantees of kernel completion by a timestamp.

Once the intake verifies its timer at the selected cutoff, it sends a
separate receipt to the watchdog, reaper and boundary sentinel. It tries
each held channel even if an earlier send failed. Any failure rules out
success. Each recipient checks the sender, intended recipient, deadline
and cutoff, releases the message descriptors, then checks time again.
A missing, invalid or late receipt leaves that recipient responsible for
watching the intake.

The intake can seal and stop the pinned cgroup on failure. It preserves
the creator reservation during pre-admission recovery. After admission it
requires terminal controllers before repeating the stop to cover an
in-flight clone, then checks for emptiness before removal. Neither a
successful rescue nor an empty group permits a positive receipt.
For transient write failures the intake may retry immediately and at
50 ms intervals during the first half of its remaining recovery window.
It resamples published cutoffs before retrying and after the creator wait.
The local stop budget is separate from the caller's final adoption duties.
A terminal reaper that never published completion starts the failure path
after a check for queued data. This applies even if the watchdog has stalled
before the group handoff. The intake checks for owner loss during setup on
its existing inspection cadence. The boundary sentinel keeps its original role.

A retry cannot erase the controller's first failed physical write or
restore success. If the controller never delivers its record, the final
receipt may lack that detail.
The watchdog reserves the original midpoint for its reaper wait. If a
transient failure persists and the timer alone fires with no existing
authority to fence, it can retry within half the remaining time. This
also applies when a write spans the midpoint or a peer reports a stop
but stalls before completion. The watchdog first checks the reaper
and needs its own fresh stop to authorize this recovery fence.
Once a payload has been created, the reaper reserves half its remaining
window for joins. An unreleased payload can have appeared after an early
watchdog stop. The reaper ignores that stale stop during recovery.
After reaper adoption the watchdog likewise needs a fresh physical stop.
The settlement cutoff bounds the evidence for success, including the
caller's final child observation. Serializing those bytes and delivering
the exit code can finish later. The independent observer must still time
the whole return. First emergency stops and signals can remain necessary
after expiry. They cannot rescue a late proof. Their recorded lower bounds
can start at the earlier cause or adoption sample, so do not interpret
those intervals as syscall durations.
See the [scripted challenges](../../../tests/unix/README.md).
Qualification must interrupt each handoff, overlap controller stalls with
owner loss and deadline expiry, and inject transient and persistent write
errors. Loss of all active holders, uninterruptible kernel waits or repeated
stop failures can still leave work behind. The extra handoffs and wakeups
need native latency and CPU measurements.

A timeout requires the worker to have reached the last stage before `execve`
without reporting an exec error. Setup-only expiry or a known exec refusal
cannot supply that evidence. This stage does not prove successful image
replacement or execution of an application instruction. The [startup receiver](ordinary/bootstrap_wire_primitives.h)
rejects unexpected attachments and unused fields in the initial request,
owner, descriptor and payload transfers. The [Rust adapter](ordinary/caller_adapter.rs)
checks that the native status, wait fields and evidence descriptor agree.

[Settlement](ordinary/caller.c) checks the projected wait results against the
original records, including the payload identity, terminal status, final child
exhaustion and ordering of cleanup. A contradictory record or failed required
kill remains unconfirmed, even after later removal. The [focused checks](../../../tests/linux/ordinary/check_scope.c)
cover conflicting records and readiness. Native qualification still needs a
delayed reaper across expiry and a concurrent watchdog kill during removal.

## Separate service

The [client](client.rs) submits a request to the [service](root_main.rs).
Installation alone leaves the service inactive. See the
[build instructions](../../../README.md#opt-in-linux-separate-service-components)
and [deployment requirements](deployment/README.md).

## Optional CLI failure detail

Set `PROCESS_TREE_GUARD_DIAGNOSTICS=1` to include a short receipt summary on
unconfirmed cleanup. The CLI still returns 125. A program that itself exits
125 retains its ordinary output. Stage numbers follow `ptg220_failure_stage`
in [evidence.h](ordinary/evidence.h). Zero means no failure recorded at that
stage. The caller records an intake startup failure as stage 26 during
bootstrap or 27 during commit. Stage 22 covers the subsequent result read.

The watchdog and reaper each have a stop call flag and errno. The CLI
uses `watchdog_stop_called` and `watchdog_stop_errno` for the watchdog, and
`reaper_stop_called` and `reaper_stop_errno` for the reaper. The latter replaces
the old `stop_errno` label. A call flag states only that a call was recorded.
Missing records or zero errno do not prove cleanup.
`receipt=unavailable` means the CLI could
not read a sealed record matching the reported error. The CLI keeps the
same bounded stderr write and never prints the raw record.

## Current x86-64 runtime evidence

The [ordinary API results](../../../README.md#opt-in-linux-ordinary-component)
cover deadlines, owner loss, command status, signals, exec refusal and inherited
context. The [benchmark](../../../tests/benchmark/README.md#linux-argument-preparation)
measures individual preparation steps. Whole-command superiority remains open.

The [separate-service observations](https://github.com/WikdSolvemProbler/process-tree-guard/blob/8aed22a25bab9192e2ed21ac7f060106c88a1351/src/sys/linux/README.md#current-x86-64-runtime-evidence)
include resource-limit checks and normal and deadline exits on the recorded
guest configurations. Each result applies to its named build and kernel.

## Normal exit on ARM64

The [native separate-service results](https://github.com/WikdSolvemProbler/process-tree-guard/blob/8aed22a25bab9192e2ed21ac7f060106c88a1351/src/sys/linux/README.md#normal-exit-on-arm64)
cover normal exit, ancestor loss, expiry and overlapping commands.
The ordinary ARM64 bootstrap and
the new command still require native validation. The
[native build check](../../../tests/linux/ordinary/build_public_deadline_case.sh)
builds all three ordinary command names, checks the refusal path and exercises
the actual freestanding bootstrap before any enrollment tests. The
[behavior driver](../../../tests/unix/behavior.py) additionally needs a matching
helper, a nonroot enrolled caller and independent whole-tree supervision.

At `08f23f8`, a Windows `git archive` with `core.autocrlf=true` preserved
the Linux packaging script's LF line endings. A native ARM64 build produced
the same separate-service tarball as the build from Git blob bytes
(SHA-256 `7fb7ace8b0a39bd22b921edbb855ac8366ae68f36772e6c9d0176c70b73baa7b`).
All ten internal checksums matched. With deployment absent, the three packaged
client entry points returned 125 and the payload marker stayed absent.

[Earlier engineering notes and evidence](https://github.com/WikdSolvemProbler/process-tree-guard/blob/8aed22a25bab9192e2ed21ac7f060106c88a1351/src/sys/linux/README.md) ·
[Remaining Linux release requirements](https://github.com/WikdSolvemProbler/process-tree-guard/issues/2)
