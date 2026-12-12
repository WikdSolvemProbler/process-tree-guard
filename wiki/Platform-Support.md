# Platform Support
<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

The 1.0.0 release targets are Windows x64 and Arm64 with Microsoft Visual C++ (MSVC). The Windows programs are tested on Windows 11 and built for Windows 10 and later. No test has run on Windows 10. Linux is available as opt-in execution on the targets below. macOS remains a theory tier. The tables describe the evidence for each platform.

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
| Linux x64, GNU | Opt-in execution | The ordinary library runs in an enrolled caller's context with a helper for each invocation. The separate service has resource-cap and refusal evidence and normal and deadline exits on the recorded guest configurations. Each result applies to its named build and kernel. [Ordinary library](../README.md#opt-in-linux-ordinary-component) · [Runtime evidence](../src/sys/linux/README.md#current-x86-64-runtime-evidence) |
| Linux Arm64, GNU | Opt-in execution | Separate-service normal exit, ancestor loss, deadline expiry, and overlapping invocations on the tested Arm64 configuration. [Runtime evidence](../src/sys/linux/README.md#arm64) |
| macOS | Theory | No backend exists. A named place stands at `src/sys/macos/`. |

The GNU/Linux Arm64 separate-service client passes its release-mode client tests natively, and all three client entry points return 125 with the expected diagnostics for a missing acknowledgment and a missing program. The C test of the result reader and writer of the ordinary component also passes on Arm64. Enrolled ordinary execution requires x64. [Client checks](../.github/workflows/ci.yml) · [Result-record check](../tests/linux/ordinary/check_exec_result.c)

On native Arm64 macOS, a Cargo check returns the expected unsupported-target diagnostic and produces no product artifact. [Backend selection](../src/sys/mod.rs)

[↑ Back to Contents](#contents)

## The architecture table

| Architecture | Tier |
|---|---|
| x64, Windows MSVC | Release target. The library tests, the four Rust integration targets and the Python suite run natively on Windows x64. [Test suites and coverage](../README.md#results) |
| Arm64, Windows MSVC | Release target. The library and all four Rust integration targets run on native Windows 11 Arm64. [Test suites and coverage](../README.md#results) · [Release 1.0.0 ZIPs and checksums](https://github.com/WikdSolvemProbler/process-tree-guard/releases/tag/v1.0.0) |
| i686, Windows MSVC | Type-and-borrow tier only. No execution evidence stands. This target is not a release target. |
| x86-64, Windows GNU toolchain | Type-and-borrow tier only. The build carries no version resource. This target is not a release target. |

`cargo check` passes with zero warnings for `x86_64-pc-windows-msvc`, `aarch64-pc-windows-msvc`, `i686-pc-windows-msvc`, and `x86_64-pc-windows-gnu`. Continuous Integration (CI) runs it from a Linux host in the debug profile and in the release profile. A check is type-and-borrow evidence only.

[↑ Back to Contents](#contents)

## Why the guard refuses a weak backend

A backend must keep the promise. The promise needs placement at creation. The promise needs an end of the whole tree on close. The promise needs a refusal of breakaway. A process group gives none of those three facts. A child leaves a process group by a new session. A double fork hides a child from a watcher. No creation step places a Unix child inside a group before its first instruction.

The guard therefore refuses a build for a target with no proven backend. The refusal text states the fact:

```text
this build has no proven backend for its target; the proven backend at this version is Windows
```

Default Linux builds and macOS builds stop with that compile error. The opt-in Linux components build only with an explicit Cargo feature on a native GNU Linux host. The opt-in Linux components and their target architectures are listed in the backend table above.

[↑ Back to Contents](#contents)

## Named places and revival conditions

The macOS backend folder contains its [design and feasibility notes](../src/sys/macos/README.md).

A future backend revives a place in one of two ways. Name a mechanism set on that system. That set must give placement at creation. That set must give an end of the whole tree on close. That set must give no breakaway. Or argue a changed promise for that backend as a product decision. Silence on both points is a refusal.

[↑ Back to Contents](#contents)

## What a tier means

Proven means the claim has execution evidence on that platform. Opt-in execution covers the cases listed for explicitly selected components. Type-and-borrow means the code checks as types and borrows, with no execution. Theory means an argument stands and no check stands. A page that states a platform fact states its tier in the same sentence or in the same table row. A platform claim with no tier is a defect in this set.

[↑ Back to Contents](#contents)
