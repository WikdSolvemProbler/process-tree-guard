<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

# integrations

## Contents

- [integrations](#integrations)
- [Folders](#folders)
- [The two forms](#the-two-forms)

This folder holds one wiring example for each hook vendor. Each example shows a host how to call the guard before it runs a shell command. The examples are configuration files, not code.

**Belongs here:** One folder per vendor, each with its full-role form and its gate form.

**Does not belong here:** Adapter code. Adapter code lives in `src/plugins/`.

[↑ Back to Contents](#contents)

## Folders

| Folder | Vendor string | Host | Behavior |
|---|---|---|---|
| [pretooluse](pretooluse/README.md) | `pretooluse` | Hosts whose pre-execution hook speaks the PreToolUse protocol, such as Claude Code and Codex | Checks the command and answers allow or deny. |
| [cursor](cursor/README.md) | `cursor`, `cursor-context` | Cursor | Checks the command before shell execution, and prints the policy at session start. |
| [antigravity](antigravity/README.md) | `antigravity`, `antigravity-context` | Google Antigravity | Rewrites a `run_command` call into the automatic wrapper, and prints the policy at session start. |
| [powershell-auto](powershell-auto/README.md) | `powershell-auto` | The PowerShell tool of Claude Code | Rewrites the command into the automatic wrapper. |
| [muse-code](muse-code/README.md) | `pretooluse` | Meta Muse Code | Checks the command with the `pretooluse` vendor. The folder is named for the host because no separate vendor is needed. |

The vendor string is exact. A vendor name that the guard does not know is refused with exit code 125, and it reads no payload.

[↑ Back to Contents](#contents)

## The two forms

Each vendor folder holds two files with the same structure.

- `hooks.json` is the full-role form. It names `process-tree-guard.exe` in the `bin` folder and passes `hook VENDOR`.
- `hooks-gate.json` is the gate-role form. It names `process-tree-guard-gate.exe` in the `libexec` folder and passes the vendor string. The gate role runs the hook modes only and never runs a command.

Every file uses the example install folder `C:/Tools/process-tree-guard` and a hook time limit of 10 seconds. Change the path to the folder where the programs are installed, keep forward slashes, and keep a finite time limit. Hosts read their hook configuration when a session starts, so restart the host after a change.

**Next:** The [src/plugins README](../src/plugins/README.md) states the adapter side of each vendor. The wiki [Hook Integrations](../wiki/Hook-Integrations.md) page states the steps for each host.

[↑ Back to Contents](#contents)
