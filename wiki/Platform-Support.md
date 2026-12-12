# Platform Support
<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

The v1 release targets are Windows x64 and Arm64 with MSVC. Linux is available as an opt-in preview on the targets below. macOS has an experimental source build. The tables describe the execution evidence for each platform.

## Contents

- [The backend table](#the-backend-table)
- [The architecture table](#the-architecture-table)
- [Why the guard refuses a weak backend](#why-the-guard-refuses-a-weak-backend)
- [Named places and revival conditions](#named-places-and-revival-conditions)
- [What a tier means](#what-a-tier-means)

## The backend table

| Backend | Tier | State |
|---|---|---|
| Windows | Proven backend | One declaration module stands at `src/sys/windows.rs`. The crate refuses a build with no proven backend. |
| Linux x86-64, GNU | Opt-in execution | The ordinary library runs in an enrolled caller's context with a helper for each invocation. The separate service has resource-cap and refusal evidence on Linux 6.8 and normal and deadline exits on the tested Linux 5.14 configuration. [Ordinary library](../README.md#opt-in-linux-ordinary-component) · [Runtime evidence](../src/sys/linux/README.md#current-x86-64-runtime-evidence) |
| Linux ARM64, GNU | Opt-in execution | Separate-service normal exit, ancestor loss, deadline expiry, and overlapping invocations on the tested ARM64 configuration. Ordinary execution on ARM64 still needs native validation. [Runtime evidence](../src/sys/linux/README.md#normal-exit-on-arm64) |
| macOS, Intel and Apple Silicon | Experimental source | [The leased UID command](../src/sys/macos/README.md) requires external credential confinement, a process cap and independent supervision. |

At [`9858e1e`](https://github.com/WikdSolvemProbler/process-tree-guard/commit/9858e1ef6671785fe9df10c46bde0a580d1ef60e), GNU/Linux ARM64 passed all 12 release-mode separate-service client tests. All three client entry points returned 125 with the expected diagnostics for missing acknowledgment and missing program. The C test of the ordinary component's result reader and writer also passed on ARM64. Enrolled ordinary execution requires x86-64. [Client checks](../.github/workflows/ci.yml) · [Result-record check](../tests/linux/ordinary/check_exec_result.c)

On native ARM64 macOS, the same source passed all 143 tests discovered by the existing portable Python selectors. The default Rust library check exited 101 with the single intended backend-refusal diagnostic. [Portable test selectors](../tests/evidence/macos-selected-portable-20261126-summary.json) · [Backend selection](../src/sys/mod.rs)

[↑ Back to Contents](#contents)

### Unix source checks

On the experimental branch, rustc 1.98.1 and Zig 0.15.2 produced command
and unit-test binaries for both x86-64 and ARM64, targeting GNU Linux and
macOS. Cross-checks used direct compiler invocations with the selected
backend configuration. They included C objects with warnings as errors,
Rust metadata for all five common commands and verification of ELF and
Mach-O architecture headers. Both raw Linux bootstrap objects had no
undefined symbols. Linux helper link probes used dynamic linkage.

These checks do not exercise the native Cargo toolchain selection, the
static GNU helper build, Apple SDK behavior or privileged execution.
Run the [native qualification cases](../README.md#unix-command-candidates)
before making any platform, cleanup or performance claim about these builds.

### Windows behavior compared with the Unix commands

The [source comparison](https://github.com/WikdSolvemProbler/process-tree-guard/tree/4bd8ab6f70399a37be34a569bec6c6a1d9e0fc5f/src) covers every line of 71 Windows and shared Rust files under `src`, including comments and embedded tests. The count excludes `sys/linux/`, `sys/macos/`, `unix_cli*` and the two Linux service entry points. The Windows build selection and version resources in `build.rs` were reviewed separately. External integration suites and dependencies are outside this inventory.

| Source family | Files | Physical lines |
| --- | ---: | ---: |
| Windows engine and Windows system interfaces | 12 | 6,925 |
| Windows command parsing, dispatch, CLI process policy, diagnostics and timing | 9 | 3,824 |
| Authentication and extensions | 32 | 15,935 |
| Hooks and vendor adapters | 9 | 4,880 |
| Shared Base64 and duration validation | 2 | 466 |
| Mixed crate root, target selector and entry points | 7 | 589 |
| **Total** | **71** | **32,619** |

Count each source file once. For the Unix backends count Rust, C and header lines together. Linux ordinary has 5,976 lines in `sys/linux/ordinary.rs` and `sys/linux/ordinary/`. Both Linux variants use a further 418 in `invocation_capture.rs`, `invocation_native.rs`, `owner_watch.h` and `waitid_bridge.h`. The separate service accounts for another 9,478 including its two entry points. The Mac backend has 1,492 lines. The ordinary Unix commands share 572 more in `unix_cli.rs`, `unix_cli/arguments.rs` and `sys/unix_output.c`. These counts describe file ownership. They cannot establish feature parity, live code size or speed.

#### What each operation must establish

Paths in the first column are relative to `src`. Linux references in the second column are relative to [sys/linux](../src/sys/linux/). Mac references are relative to [sys/macos](../src/sys/macos/). The table groups related operations across the source inventory.

| Windows source and question | GNU Linux ordinary | macOS experimental |
| --- | --- | --- |
| `cli/auto.rs` 35–104, `dispatch.rs` 121–159. Can a guard option accidentally name a program? | Shared [argument parser](../src/unix_cli/arguments.rs) recognizes automatic help and explicit timeouts before PATH lookup. A separator protects literal arguments. | Same rules with explicit enrollment. An alias selects syntax only and grants no authority. |
| `hook/envelope.rs` 205–431, 1152–1377, `plugins/powershell_auto.rs` 111–210. Which bytes are authorized? | Both commands decode one validated UTF-8 command for an explicitly selected shell. Direct arguments remain separate. Repeated leading timeout options fail. | Same option boundary. Shell text follows the end of shell options even if it begins with a dash. No vendor rewriting on either port. |
| `hook/paths.rs` 156–251, 362–422, `engine/resolve.rs` 85–164. Where does the executable come from? | `ordinary/caller_adapter.rs` checks caller PATH under owner and time validation. Absolute paths avoid search. | `mod.rs` requires an absolute path. `supervise.c` supplies a fixed environment and working directory. |
| `engine/owners.rs` 223–341, 410–552, `auth.rs` 251–305. Is the original owner still present? | `invocation_capture.rs` brackets procfs inspection with a parent sample and retained pidfds. `ordinary/owners.c` checks the chain. | `supervise.c` registers original process events and checks parent, birth and exit state. Neither port can reconstruct an owner lost before capture. |
| `engine.rs` 463–571, `engine/attributes.rs` 43–81. Can execution start before containment? | `ordinary/native_control_primitives.h` places the child in its cgroup at creation. Both controllers must hold the original before release. | A trusted stub waits for permission under the leased credentials and process cap. The lease depends on external credential restrictions. |
| `extend/lease.rs` 380–469, `extend/state.rs` 921–965, 1180–1209. Can a prior approval be used after revocation? | `ordinary/lease.c` and `ordinary/lifecycle.c` recheck the launch seal before exec. | `lease.c` seals before teardown. `supervise.c` checks before sending permission and the stub checks again before unmapping. Later stops own any in-flight launch. |
| `extend/codec.rs` 65–137. Can a stale or contradictory message authorize a transition? | `ordinary/bootstrap_wire_primitives.h` validates required attachments and unused fields on five startup transfers. Invalid transfers close received descriptors. | Private one-use channels, exact gate bytes and independent reserve checks. No general-purpose extension channel. |
| `engine/wait.rs` 90–98, 198–343. What if exit and expiry become visible together? | Both controllers take a final nonblocking sample on expiry during payload supervision. The first committed stop wins. The exec stage establishes an attempt. | The supervisor preserves the first exit and seal observation through its last poll. A possible cleanup SIGKILL at expiry yields 124 only with confirmed exec and drain. |
| `engine/wait.rs` 432–550, 682–999, `extend/client/lease_exchange.rs` 153–239. Can a later empty list hide a missed wait? | `ordinary/caller.c` requires original terminal records, a matching peek and reap, acknowledgment, exhausted waits and leaf removal. Rust checks the returned status and descriptor. | `lease.c` requires retained reservations, a complete sweep, a successful count witness, exact waits and a final census. Rescue cannot certify success. |
| `cli_process/harden.rs`, `cli_process/stdio.rs`, `diagnostics.rs` 15–359. Who can interfere and what if output blocks? | Cooperative caller. The ordinary adapter restores eligible inherited descriptors. [Final CLI output](../src/sys/unix_output.c) preserves error status on failed reporting. | Standard streams only. Same-UID interference with verifiers must be excluded. The same bounded final writer runs after supervision. |
| `timing.rs` 16–259, `engine/trace.rs`. Can the stopwatch isolate guard cost? | The adapter consumes internal evidence. There is no equivalent exported phase trace. | The native interface returns outcome and value. Neither wall time nor exit status alone attributes phase cost. |

Windows authentication, extension grants, audit log delivery, console repair and vendor integration remain distinct product features. Their underlying checks for stale approval, original identity, incomplete messages and uncertain cleanup also matter to a headless command. A Unix guard must still refuse a positive result when required proof is missing. The [Linux](../src/sys/linux/README.md) and [Mac](../src/sys/macos/README.md) contracts list the remaining assumptions and native checks.

## The architecture table

| Architecture | Tier |
|---|---|
| x86-64, Windows Microsoft Visual C++ (MSVC) | Release target. [Windows test results and coverage](../README.md#results) |
| Arm64, Windows MSVC | Release target. The library and all four Rust integration targets run on native Windows 11 Arm64. [Results and coverage](../README.md#results) · [v0.5.0 ZIP and checksums](https://github.com/WikdSolvemProbler/process-tree-guard/releases/tag/v0.5.0) |
| i686, Windows MSVC | Type-and-borrow tier only. No execution evidence stands. This target is not a release target. |
| x86-64, Windows GNU toolchain | Type-and-borrow tier only. The build carries no version resource. This target is not a release target. |

`cargo check` passes with zero warnings for `x86_64-pc-windows-msvc`, `aarch64-pc-windows-msvc`, `i686-pc-windows-msvc`, and `x86_64-pc-windows-gnu`. The check passes in the debug profile and in the release profile. The check ran from a Linux aarch64 host and from a macOS arm64 host. A check is type-and-borrow evidence only.

[↑ Back to Contents](#contents)

## Why the guard refuses a weak backend

A process group alone cannot contain a descendant that starts a new session.
Nor does a watcher of the original child own the descendants of a double fork.
The [ordinary Linux command](../src/sys/linux/README.md) uses cgroup placement,
pidfds and exact waits. The macOS lab candidate uses an exclusive UID and
a custodian whose cleanup assumptions need native validation.

A default build for an unsupported target produces the following diagnostic.

```text
this build has no proven backend for its target; the proven backend at this version is Windows
```

Default Linux and macOS builds retain this refusal. See the [opt-in Unix builds and tests](../README.md#unix-command-candidates).

[↑ Back to Contents](#contents)

## Named places and revival conditions

The [macOS implementation and qualification notes](../src/sys/macos/README.md) distinguish the current candidate from earlier probes.

A future backend revives a place in one of two ways. Name a mechanism set on that system. That set must give placement at creation. That set must give an end of the whole tree on close. That set must give no breakaway. Or argue a changed promise for that backend as a product decision. Silence on both points is a refusal.

[↑ Back to Contents](#contents)

## What a tier means

Proven means the claim has execution evidence on that platform. Opt-in execution covers the cases listed for explicitly selected components. Type-and-borrow means the code checks as types and borrows, with no execution. Experimental source means a candidate exists and its native contract is unqualified. Theory means an argument stands and no check stands. A page that states a platform fact states its tier in the same sentence or in the same table row. A platform claim with no tier is a defect in this set.

[↑ Back to Contents](#contents)
