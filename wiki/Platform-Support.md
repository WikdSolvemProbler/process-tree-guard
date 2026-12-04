# Platform Support
<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

This page is the platform support page of process-tree-guard and the public home of its tier discipline. A tier is the evidence level of a claim. The guard is a universal guard. Proof is per backend, and this page states proof honestly.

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
| Linux ARM64, GNU | Opt-in execution | Separate-service normal exit, ancestor loss, deadline expiry, and overlapping invocations on the tested ARM64 configuration. [Runtime evidence](../src/sys/linux/README.md#normal-exit-on-arm64) |
| macOS | Theory | No backend exists. A named place stands at `src/sys/macos/`. |

At [`9858e1e`](https://github.com/WikdSolvemProbler/process-tree-guard/commit/9858e1ef6671785fe9df10c46bde0a580d1ef60e), GNU/Linux ARM64 passed all 12 release-mode separate-service client tests. All three client entry points returned 125 with the expected diagnostics for missing acknowledgment and missing program. The C test of the ordinary component's result reader and writer also passed on ARM64. Enrolled ordinary execution requires x86-64. [Client checks](../.github/workflows/ci.yml) · [Result-record check](../tests/linux/ordinary/check_exec_result.c)

On native ARM64 macOS, the same source passed all 143 tests discovered by the existing portable Python selectors. The default Rust library check exited 101 with the single intended backend-refusal diagnostic. [Portable test selectors](../tests/evidence/macos-selected-portable-20261126-summary.json) · [Backend selection](../src/sys/mod.rs)

[↑ Back to Contents](#contents)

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

A backend must keep the promise. The promise needs placement at creation. The promise needs an end of the whole tree on close. The promise needs a refusal of breakaway. A process group gives none of those three facts. A child leaves a process group by a new session. A double fork hides a child from a watcher. No creation step places a Unix child inside a group before its first instruction.

The guard therefore refuses a build for a target with no proven backend. The refusal text states the fact:

```text
this build has no proven backend for its target; the proven backend at this version is Windows
```

Default Linux builds and macOS builds stop with that compile error. The opt-in Linux components and their target architectures are listed in the backend table above.

[↑ Back to Contents](#contents)

## Named places and revival conditions

The macOS backend folder contains its [design and feasibility notes](../src/sys/macos/README.md).

A future backend revives a place in one of two ways. Name a mechanism set on that system. That set must give placement at creation. That set must give an end of the whole tree on close. That set must give no breakaway. Or argue a changed promise for that backend as a product decision. Silence on both points is a refusal.

[↑ Back to Contents](#contents)

## What a tier means

Proven means the claim has execution evidence on that platform. Opt-in execution covers the cases listed for explicitly selected components. Type-and-borrow means the code checks as types and borrows, with no execution. Theory means an argument stands and no check stands. A page that states a platform fact states its tier in the same sentence or in the same table row. A platform claim with no tier is a defect in this set.

[↑ Back to Contents](#contents)
