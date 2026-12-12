<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

# src/bin

## Contents

- [src/bin](#srcbin)
- [Files](#files)

This folder holds the start lines of the programs other than the full role. Each file is a thin start line. The full role starts at `src/main.rs`.

**Belongs here:** One small file for each program that is not the full role.

**Does not belong here:** Role logic. Logic lives in the library and in `dispatch.rs`.

[↑ Back to Contents](#contents)

## Files

| File | Program | Notes |
|---|---|---|
| `process-tree-guard-deadline.rs` | `process-tree-guard-deadline` | The deadline role: deadline runs, `extend` and automatic mode, with no hook mode. |
| `process-tree-guard-gate.rs` | `process-tree-guard-gate` | The gate role: the hook answer only. It never runs a command. |
| `process-tree-guard-contain.rs` | `process-tree-guard-contain` | The contain role: one command in a job of its own, as a child of an extendable run. |
| `ptg.rs` | `ptg` | The short name of the full role, so that `cargo install` installs it. |
| `process-tree-guard-linux-client.rs` | `process-tree-guard-client` | The opt-in Linux separate-service client. Built only with the `linux-separate-service` feature. The full command and `ptg` share this entry on that build. |
| `process-tree-guard-linux-root.rs` | `process-tree-guard-root` | The opt-in Linux separate-service executable that systemd runs. Built only with the `linux-separate-service` feature. |

The deadline, gate and contain files are Windows-only and refuse a separate-service Linux build with a compile error. The two Linux files are described in the [Linux README](../sys/linux/README.md).

**Next:** The [src README](../README.md) states the source layout.

[↑ Back to Contents](#contents)
