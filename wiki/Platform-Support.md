# Platform Support
<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

This page states which target has which evidence tier. The 1.0.0 release targets are Windows x64 and Arm64 with Microsoft Visual C++ (MSVC). The Windows programs are tested on Windows 11 and built for Windows 10 and later, for x86-64 and Arm64. No test has run on Windows 10.

Linux x64 with the `gnu` target environment is available as opt-in execution. Linux Arm64 has no check in this repository. macOS remains a theory tier. The tables describe the evidence for each platform.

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
| Linux x64, GNU | Opt-in execution | The enrolled caller can run Manual or Auto with a helper for each invocation. The separate-service client requires explicit acknowledgment. The ordinary library runs in the context of an enrolled caller, and the separate service runs a command in the context of a configured service. Continuous Integration (CI) builds both components, runs the client tests and checks the refusals of the client entry points before activation. A configured service and an enrolled caller are checked by the administrator who deploys them, not by this repository. [Ordinary library](Linux-Components.md#ordinary-library) · [Runtime evidence](Linux-Components.md#evidence-and-open-points) |
| Linux Arm64, GNU | Theory | The separate-service components are written to build natively on Arm64 GNU Linux with the same Cargo alias. No workflow of this repository builds or runs them on Arm64, so no check stands behind this row. The ordinary library requires x64. [Arm64](Linux-Components.md#evidence-and-open-points) |
| macOS | Theory | No backend exists. A named place stands at `src/sys/macos/`. A build for a macOS target is refused. |

On x64 GNU Linux, CI runs the release-mode tests of the separate-service client. All three client entry points return 125 with the expected diagnostics for a missing acknowledgment and a missing program. CI also runs the C checks of the descriptor limit and of the result record of the ordinary component. Enrolled ordinary execution requires x64. [Client checks](https://github.com/WikdSolvemProbler/process-tree-guard/blob/main/.github/workflows/ci.yml) · [Result-record check](https://github.com/WikdSolvemProbler/process-tree-guard/blob/main/tests/linux/ordinary/check_exec_result.c)

A build for a macOS target stops at the backend selection with the unsupported-target error. No workflow of this repository runs on macOS. [Backend selection](https://github.com/WikdSolvemProbler/process-tree-guard/blob/main/src/sys/mod.rs)

Windows programs import their security and registry calls through Application Programming Interface (API) set contracts, and Windows resolves those contracts at load time. An ordinary run therefore does not load `advapi32.dll`. The few calls that remain there load it on first use. The programs link the C runtime statically ([The C runtime](Building-From-Source.md#the-c-runtime)).

The three contracts are `api-ms-win-security-base-l1-1-0`, `api-ms-win-core-processthreads-l1-1-0` and `api-ms-win-core-registry-l1-1-0`. A run loads no more system code than it uses. Tier: Windows, proven backend.

[↑ Back to Contents](#contents)

## The architecture table

| Architecture | Tier |
|---|---|
| x64, Windows MSVC | Release target, proven backend. The library tests, the four Rust integration targets and the Python suite run natively on Windows x64. [Test suites and coverage](Testing.md#where-the-suites-run) · [Release 1.0.0](https://github.com/WikdSolvemProbler/process-tree-guard/releases/tag/v1.0.0) |
| Arm64, Windows MSVC | Release target, with native execution. The library and all four Rust integration targets run on native Windows 11 Arm64. [Test suites and coverage](Testing.md#where-the-suites-run) · [Release 1.0.0 ZIPs and checksums](https://github.com/WikdSolvemProbler/process-tree-guard/releases/tag/v1.0.0) |
| i686, Windows MSVC | Type-and-borrow tier only. No execution evidence stands. `cargo check` passes with zero warnings. This target is not a release target. |
| x86-64, Windows GNU toolchain | Type-and-borrow tier only. `cargo check` passes with zero warnings. The build carries no version resource. This target is not a release target. |

`cargo check` passes with zero warnings for `x86_64-pc-windows-msvc`, `aarch64-pc-windows-msvc`, `i686-pc-windows-msvc` and `x86_64-pc-windows-gnu`. CI runs it from a Linux host in the debug profile and in the release profile, with warnings denied. CI also checks the declared minimum Rust version, 1.88. A check is type-and-borrow evidence only.

[↑ Back to Contents](#contents)

## Why the guard refuses a weak backend

A backend must keep the promise. The promise needs placement at creation. The promise needs an end of the whole tree on close. The promise needs a refusal of breakaway. A process group gives none of those three facts.

A child leaves a process group by a new session. A double fork hides a child from a watcher. No creation step places a Unix child inside a group before its first instruction.

The guard therefore refuses a build for a target with no proven backend. The refusal text states the fact:

```text
this build has no proven backend for its target; the proven backend at this version is Windows
```

Default Linux builds and macOS builds stop with that compile error. The opt-in Linux components build only with an explicit Cargo feature on a native GNU Linux host. [Linux Components](Linux-Components.md) lists the components and their target architectures. The refusal is by design. CI checks the diagnostic, and the absence of any other error, on a Linux target.

[↑ Back to Contents](#contents)

## Named places and revival conditions

A named place is a folder that holds only a README. The README names the place, states its tier and states its revival condition. The folder `src/sys/macos/` is the named place for a macOS backend. It holds its README and no code. A file there that is not that README is a defect at this version. Its tier is theory: an argument and no check.

### Current position of macOS

At version 1.0.0 the guard has no macOS backend. A build for a macOS target stops at `src/sys/mod.rs` with the compile error above. The compile error is selected by target operating system. It applies to every non-Windows target that is not an opt-in Linux build. No macOS target is built or run by CI.

No mechanism for macOS has been qualified. The guard does not claim that it ends a process tree on macOS, and it does not ship a macOS program.

### Revival conditions

A future backend revives a place in one of two ways. First, name a mechanism set on that system. That set must give placement at creation, an end of the whole tree on close, and no breakaway. Second, argue a changed promise for that backend as a product decision. Silence on both points is a refusal.

A macOS backend returns to the backend table only when it meets the promise that the Windows backend keeps. It must give all three of the following.

- Placement at creation. The command starts inside the mechanism that holds its process tree. No window exists in which a process of the tree stands outside it.
- An end of the whole tree on close. Every process of the tree ends when the guard closes the mechanism or its own end arrives. This includes a process that creates new processes while the end is in progress. The guard can tell when none is left.
- No breakaway. A process of the tree cannot leave the mechanism by any call that the mechanism allows.

The acceptance condition for a backend is the shared process behaviour tests in [shared_process_behavior.rs](https://github.com/WikdSolvemProbler/process-tree-guard/blob/main/tests/support/shared_process_behavior.rs), run on macOS, and repeated escape runs that leave no survivor.

### Mechanisms considered for macOS

The notes below state design candidates and open questions. They are not results. The reading applies only to the public revision `f6217f891ac0bb64f3d375211650a4c1ff8ca1ea` of the Apple kernel source, X is Not Unix (XNU), in its [repository](https://github.com/apple-oss-distributions/xnu/tree/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea). It establishes no mapping to the kernel of any installed macOS release.

- **Process group and signal broadcast.** A Unix process group gives no placement at creation and no refusal of breakaway. A signal sweep over the processes of a user or a group is not shown to finish in bounded time. This holds against a tree that keeps creating processes. It does not meet the end-of-tree requirement by itself.
- **Dedicated user identifier with a process-count limit.** The kernel charges a new process to the real user identifier of the caller before the child exists (`bsd/kern/kern_fork.c`, function `fork1`). A design could run the tree under a dedicated identifier. A verifier with `RLIMIT_NPROC` set to two would witness that no other process is charged to that identifier. The design is untested. It needs an exclusive lease on the identifier, a way to stop continued process creation during the end, and a drain of the existing members.
- **Coalitions.** A coalition groups processes by fork. The termination request (`coalition_request_terminate_internal` in `osfmk/kern/coalition.c`) marks the coalition and sends an empty notice when the active count reaches zero. It does not end live members, and it does not stop existing members from creating processes. Coalitions are therefore at most a grouping component, and some coalition calls require membership in a privileged coalition.
- **Endpoint Security.** The descendant-scoped client of the [Endpoint Security framework](https://developer.apple.com/documentation/endpointsecurity) needs an entitlement and delivers authorization and notification events. Whether it can give a bounded end of a whole tree is not established.
- **Kernel queue process events.** Process event subscriptions report exit and fork events for a watched process. Whether they can supply the identity of every descendant, with no gap, is not established.

[↑ Back to Contents](#contents)

## What a tier means

Proven means the claim has execution evidence on that platform. Opt-in execution means that the checks named in the row run for a component that a build must select. Type-and-borrow means the code checks as types and borrows, with no execution. Theory means an argument stands and no check stands. A page that states a platform fact states its tier in the same sentence or in the same table row. A platform claim with no tier is a defect in this set.

[↑ Back to Contents](#contents)
