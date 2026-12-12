<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

# src/extend/state

## Contents

- [src/extend/state](#srcextendstate)
- [Files](#files)

This folder holds two parts of the extension run state. The parent file `src/extend/state.rs` holds the rest of the state module.

**Belongs here:** The record of one process inside one extendable run, and the rate limit of the run.

**Does not belong here:** Grant decisions and log forms. Each has its own home in the extend group.

[↑ Back to Contents](#contents)

## Files

| File | Subject |
|---|---|
| `process.rs` | A process opened by handle: its image, its parent and the shell that encloses it. |
| `rate.rs` | The rate limit of a run: the share of requests that each process may make in a window. |

**Next:** The [extend README](../README.md) states the extend layout.

[↑ Back to Contents](#contents)
