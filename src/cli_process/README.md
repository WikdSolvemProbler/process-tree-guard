<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

# src/cli_process

## Contents

- [src/cli_process](#srccli_process)
- [Files](#files)

This folder holds the parts of the process-owning policy that stand as their own files. The parent file `src/cli_process.rs` holds the rest of the module, including the console cleanup. The policy applies only to a program that owns its run. A library call that returns to its caller never enters it and never changes the access lists or the console attachment of its host.

**Belongs here:** The hardening steps and the standard-stream handling for a process-owning run.

**Does not belong here:** Process creation rules that the engine owns.

[↑ Back to Contents](#contents)

## Files

| File | Subject |
|---|---|
| `harden.rs` | Hardening: the deny-only access lists on the process and its threads, read and written with `GetKernelObjectSecurity` and `SetKernelObjectSecurity`. |
| `stdio.rs` | The standard handles and the console-mode probes. A process-owning run captures each handle once, before console cleanup can change the active console. |

The console cleanup in the parent file flushes queued console input only after the guard ended the tree or could not confirm cleanup. A command that exits by itself with the job proven empty gets no flush.

**Next:** The [src README](../README.md) states the source layout.

[↑ Back to Contents](#contents)
