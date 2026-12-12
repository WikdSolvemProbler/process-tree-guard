<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

# src/sys/macos

## Contents

- [src/sys/macos](#srcsysmacos)
- [Current position](#current-position)
- [What a backend must prove](#what-a-backend-must-prove)
- [Mechanisms considered](#mechanisms-considered)

This folder is a named place for a macOS backend. It holds this README and nothing else.

**Belongs here:** This README only.

**Does not belong here:** Code of any kind. A file here that is not this README is a defect at this version.

macOS is a named place, not a backend. Its tier is theory: an argument and no check. The revival condition stands on the wiki [Platform Support](../../../wiki/Platform-Support.md) page.

[↑ Back to Contents](#contents)

## Current position

At version 1.0.0 the guard has no macOS backend. A build for a macOS target stops at `src/sys/mod.rs` with the compile error `this build has no proven backend for its target; the proven backend at this version is Windows`. The refusal is by design. It is selected by target operating system, so it applies to every non-Windows target that is not an opt-in Linux build, and continuous integration checks the diagnostic and the absence of any other error on a Linux target. No macOS target is built or run by continuous integration.

No mechanism for macOS has been qualified. The guard does not claim that it ends a process tree on macOS, and it does not ship a macOS program.

[↑ Back to Contents](#contents)

## What a backend must prove

A macOS backend returns to the backend table only when it meets the promise that the Windows backend keeps. It must give all three of the following.

- Placement at creation: the command starts inside the mechanism that holds its process tree, with no window in which a process of the tree exists outside it.
- An end of the whole tree on close: when the guard closes the mechanism or its own end arrives, every process of the tree ends, including a process that creates new processes while the end is in progress, and the guard can tell when none is left.
- No breakaway: a process of the tree cannot leave the mechanism by any call that the mechanism allows.

The acceptance condition for a backend is the shared process behavior tests in [tests/support/shared_process_behavior.rs](../../../tests/support/shared_process_behavior.rs), run on macOS, and repeated escape runs that leave no survivor.

[↑ Back to Contents](#contents)

## Mechanisms considered

The notes below state design candidates and open questions. They are not results. The reading of Apple's published source applies to the public revision `f6217f891ac0bb64f3d375211650a4c1ff8ca1ea` of the kernel source of Apple, X is Not Unix (XNU), in its [repository](https://github.com/apple-oss-distributions/xnu/tree/f6217f891ac0bb64f3d375211650a4c1ff8ca1ea) only. It establishes no mapping to the kernel of any installed macOS release.

- **Process group and signal broadcast.** A Unix process group gives no placement at creation and no refusal of breakaway. A signal sweep over the processes of a user or a group is not shown to finish in bounded time against a tree that keeps creating processes, so it does not meet the end-of-tree requirement by itself.
- **Dedicated user identifier with a process-count limit.** The kernel charges a new process to the real user identifier of the caller before the child exists (`bsd/kern/kern_fork.c`, function `fork1`). A design that runs the tree under a dedicated identifier could use a verifier with `RLIMIT_NPROC` set to two as a witness that no other process is charged to that identifier. The design is untested. It needs an exclusive lease on the identifier, a way to stop continued process creation during the end, and a drain of the existing members.
- **Coalitions.** A coalition groups processes by fork. The termination request (`coalition_request_terminate_internal` in `osfmk/kern/coalition.c`) marks the coalition and sends an empty notice when the active count reaches zero. It does not end live members, and it does not stop existing members from creating processes. Coalitions are therefore at most a grouping component, and some coalition calls require membership in a privileged coalition.
- **Endpoint Security.** The descendant-scoped client of the [Endpoint Security framework](https://developer.apple.com/documentation/endpointsecurity) needs an entitlement and delivers authorization and notification events. Whether it can give a bounded end of a whole tree is not established.
- **Kernel queue process events.** Process event subscriptions report exit and fork events for a watched process. Whether they can supply the identity of every descendant, with no gap, is not established.

[↑ Back to Contents](#contents)
