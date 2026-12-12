<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

# src/plugins

## Contents

- [src/plugins](#srcplugins)
- [Files](#files)
- [Vendors](#vendors)

This folder holds the adapters for the hook vendor families that need more than the shared check. An adapter speaks one vendor protocol to the core hook mechanism. The parent file `src/plugins.rs` selects the vendor, and `pretooluse`, `cursor` and `cursor-context` are served from the shared verdict form without a file of their own.

**Belongs here:** One adapter file for each vendor family that rewrites, and the shared verdict form.

**Does not belong here:** The core hook mechanism. The mechanism lives in `src/hook/`.

[↑ Back to Contents](#contents)

## Files

| File | Subject |
|---|---|
| `antigravity.rs` | The antigravity vendor: rewriting a `run_command` call into the automatic wrapper, or denying it. |
| `powershell_auto.rs` | The powershell-auto vendor: rewriting a PowerShell tool call into the automatic wrapper, or denying it. |
| `verdict.rs` | The verdict family: the check-only vendors give one scan and one answer, in the shape of each vendor. |

[↑ Back to Contents](#contents)

## Vendors

The vendor string is exact. `process-tree-guard hook VENDOR` accepts `pretooluse` (the default), `cursor`, `cursor-context`, `antigravity`, `antigravity-context` and `powershell-auto`. `pretooluse` and `cursor` check and answer allow or deny. `antigravity` and `powershell-auto` rewrite a command into the automatic wrapper. The two context vendors print the installed policy and read no payload.

**Next:** The [integrations README](../../integrations/README.md) states the wiring side of each vendor.

[↑ Back to Contents](#contents)
