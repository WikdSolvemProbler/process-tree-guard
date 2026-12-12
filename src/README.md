<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

# src

## Contents

- [src](#src)
- [Files at the root of this folder](#files-at-the-root-of-this-folder)
- [Folders](#folders)

This folder holds the product source of the guard at version 1.0.0. The library, the programs and every mechanism live here. The proven backend is Windows. Windows programs are tested on Windows 11 and built for Windows 10 and later. The Linux components are opt-in through Cargo features, and macOS has no backend.

**Belongs here:** Production Rust modules, each with one subject, and the native C sources of the opt-in Linux components.

**Does not belong here:** Tests that drive the built programs. Those tests live in `tests/`.

The guard has four roles: full, deadline, gate and contain. `dispatch.rs` is the one place that knows all four roles. `src/main.rs` starts the full role, and `src/bin/` holds the start lines of the other programs. `ptg` is the short name of the full role.

[↑ Back to Contents](#contents)

## Files at the root of this folder

| File | Subject |
|---|---|
| `lib.rs` | The public library surface, the role type, the exit codes (124 for a deadline, 125 for a guard error, 2 for a hook denial) and the statement of the seam criterion with its pure set. |
| `main.rs` | The start line of the full role, `process-tree-guard`. |
| `dispatch.rs` | Role dispatch: the choice of the behavior a process performs, from its arguments or its own file name. |
| `cli.rs` | The command-line forms: `--timeout SECONDS ...`, automatic mode, `extend` and the contain role. |
| `cli_process.rs` | The policy of a process that owns its run: hardening, standard streams and console cleanup. |
| `engine.rs` | The engine: one command in a job object, a deadline, and the end of every process in the job. |
| `extend.rs` | Extendable runs: the channel, the holds, the deadline and the log. |
| `hook.rs` | The core hook mechanism: whether a payload's command is exactly the guard envelope. |
| `plugins.rs` | `process-tree-guard hook VENDOR`: the selection of a vendor adapter and its answer. |
| `auth.rs` | The approval of the signed-in user for a hold cap above the default. |
| `base64.rs` | Standard Base64 and the encoded command text the guard accepts. |
| `deadline.rs` | The numeric policy for requested deadlines. |
| `diagnostics.rs` | Optional output that returning library calls own and only the command-line finalizer writes. |
| `timing.rs` | Opt-in self-measurement that does no input or output while a run is supervised. |

[↑ Back to Contents](#contents)

## Folders

| Folder | Subject |
|---|---|
| [auth](auth/README.md) | The parts of the approval module that stand as their own files. |
| [bin](bin/README.md) | The start lines of the programs other than the full role. |
| [cli](cli/README.md) | The help texts and the automatic-mode form. |
| [cli_process](cli_process/README.md) | The hardening steps and standard-stream handling of a process-owning run. |
| [engine](engine/README.md) | The parts of the engine that stand as their own files. |
| [extend](extend/README.md) | The extend mechanism: client, codec, descriptor, lease, server and snapshot, with the log, serve and state subfolders. |
| [hook](hook/README.md) | The envelope check, the payload scanner, the JavaScript Object Notation (JSON) reader and the path rules. |
| [plugins](plugins/README.md) | One adapter for each hook vendor family. |
| [sys](sys/README.md) | The platform axis: the backend selector and one folder for each operating system name. |

**Next:** The [sys folder](sys/README.md) states the platform axis. The [plugins folder](plugins/README.md) states the integrations axis. The wiki [Architecture](../wiki/Architecture.md) and [Seam Criterion](../wiki/The-Seam-Criterion.md) pages state the design.

[↑ Back to Contents](#contents)
