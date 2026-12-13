# Command Reference
<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

This page answers what each form, option, subcommand, exit code, notice and environment variable of process-tree-guard means. Every command form stands on this page. The text comes from the help texts in the source.

## Contents

- [Forms at a glance](#forms-at-a-glance)
- [Options](#options)
- [Subcommands](#subcommands)
- [Exit codes](#exit-codes)
- [Fixed for 1.x](#fixed-for-1x)
- [Diagnostics](#diagnostics)
- [Environment variables](#environment-variables)
- [Full option tables by role](#full-option-tables-by-role)

## Forms at a glance

| Form | Program |
|---|---|
| `--timeout SECONDS [--] COMMAND [ARGS...]` | Full, deadline, contain |
| `--timeout SECONDS --shell {powershell,bash,cmd} --command-b64 BASE64` | Full, deadline, contain |
| `--extendable [--max-extension SECONDS] [--extension-log PATH] [--authenticate {desktop,console}] --timeout ...` | Full, deadline |
| `extend SECONDS` | Full, deadline |
| `hook [VENDOR]` | Full only |
| `auto [--timeout SECONDS] [--shell ...] [--command-b64 BASE64 \| [--] COMMAND...]` | Full, deadline |
| `[VENDOR]` | Gate only. The default vendor is `pretooluse`. |

`SECONDS` is a finite number. `SECONDS` is greater than zero. `SECONDS` is at most 86400.

`ptg` is the short name of the full program. Every form above that runs in the full program runs the same way under `ptg.exe`. `ptg-auto.exe` is the automatic copy of `ptg.exe`. The earlier names `process-guard` and `process-guard-auto` are accepted as aliases of the full program. The examples on this page use `process-tree-guard`.

[↑ Back to Contents](#contents)

## Options

| Option | Meaning |
|---|---|
| `--timeout SECONDS` | Set the deadline for the run. This option is required for a direct run. |
| `--shell {powershell,bash,cmd}` | Run the command text in the named shell. Use this option with `--command-b64`. |
| `--command-b64 BASE64` | Give the command text as Base64 encoded 8-bit Unicode Transformation Format (UTF-8) text. |
| `--extendable` | Start an extendable run. [Extendable Runs](Extendable-Runs.md) states the rules. |
| `--max-extension SECONDS` | Set the cap for one hold. The default cap is 21600 seconds. The largest cap is 86400 seconds. This option needs `--extendable`. |
| `--extension-log PATH` | Name the audit file for an extendable run. This option needs `--extendable`. |
| `--authenticate {desktop,console}` | Choose the approval method for a cap over the default. This option needs `--extendable`. |
| `-h`, `--help` | Print the usage text and exit with code 0. The gate prints its usage without a payload read. |

`--max-extension`, `--extension-log` and `--authenticate` without `--extendable` are refused with a message of their own. The refusal is a guard error. A cap over 21600 needs user approval before the run starts. [Approval Above the Cap](Approval-Above-the-Cap.md) states the approval rules.

[↑ Back to Contents](#contents)

## Subcommands

`extend SECONDS` asks the enclosing extendable run for a hold. The hold lasts `SECONDS` from now. The cap of the run bounds the hold.

`hook [VENDOR]` runs a hook form of the full program. The default vendor is `pretooluse`. [Hook Integrations](Hook-Integrations.md) lists every vendor.

`auto` runs automatic mode. A file name that ends in `-auto` also selects automatic mode.

[↑ Back to Contents](#contents)

## Exit codes

| Code | Meaning |
|---|---|
| The command code | The command finished normally and the guard confirmed cleanup. This includes nonzero exit codes. |
| 0 | Success. A hook allow answer also uses code 0 for the rewrite vendors. |
| 2 | Hook forms only: a hook denial. The check family denies with code 2. A host reads code 2 as a block of its hook event, so the guard uses code 2 only in hook forms. |
| 124 | The deadline triggered a stop and the guard confirmed cleanup. |
| 125 | Cleanup was unconfirmed, the owner exited first, approval failed, or another guard or parse error occurred. |

A command can return 124 or 125 itself, so the exit code alone cannot identify the cause. On Windows, the guard reports a deadline with `PROCESS_TIMEOUT` and an owner exit with `PROCESS_OWNER_EXITED` on standard error when it can write the notice. The command also inherits standard error, so check it for a guard diagnostic. Outside hook mode a parse error returns 125.

[↑ Back to Contents](#contents)

## Fixed for 1.x

From version 1.0.0 these items are fixed for all 1.x releases:

- the command forms;
- the exit codes 0, 2, 124 and 125;
- the notices `PROCESS_TIMEOUT` and `PROCESS_OWNER_EXITED`;
- the environment variables;
- the program names and their earlier aliases;
- the install layout.

A later 1.x release only adds to them. A change that breaks one of them needs a new major version.

[↑ Back to Contents](#contents)

## Diagnostics

The notices `PROCESS_TIMEOUT` and `PROCESS_OWNER_EXITED` report a deadline end and an owner end. A program run writes each notice to standard error after the tree ends. A guard error is one line on standard error of the form `PROCESS_GUARD_ERROR: MESSAGE`, and the exit code is 125.

A library call returns the notices as owned records. Call `take_diagnostics` after a library call to get the records. The record queue holds at most 1 MiB or 256 records. The queue adds a truncation marker at that limit.

[↑ Back to Contents](#contents)

## Environment variables

| Variable | Meaning |
|---|---|
| `PROCESS_TREE_GUARD_AUTO_TIMEOUT` | The default deadline of automatic mode, in seconds. Where it is unset, the guard reads the earlier name `PROCESS_GUARD_AUTO_TIMEOUT`, then `HARNESS_AUTO_TIMEOUT`. With none set, the default is 7200 seconds. |
| `PROCESS_TREE_GUARD_CHANNEL` | The name of the private pipe of an extendable run. The guard sets it for the command. A process in the run reads it to ask for a hold. |
| `PROCESS_TREE_GUARD_TRACE` | When set, the guard notes the milliseconds since start at each stage and writes the lines to standard error after the tree ends. The earlier name `PROCESS_GUARD_TRACE` is read where the new name is unset. |
| `PROCESS_TREE_GUARD_TIMING_NONCE` | A 32-character lowercase hexadecimal value that selects the opt-in self-measurement record when the trace is on. The earlier name `PROCESS_GUARD_TIMING_NONCE` is read where the new name is unset. |

[↑ Back to Contents](#contents)

## Full option tables by role

Open one dropdown per role for the full table of that role. The summary table above stays open.

<details>
<summary>The full program accepts every form in this table.</summary>

| Form | Notes |
|---|---|
| `--timeout` run | Direct form and shell form. |
| `--extendable` options | `--max-extension`, `--extension-log`, `--authenticate`. |
| `extend SECONDS` | Asks the enclosing run for a hold. |
| `hook [VENDOR]` | Vendors: `pretooluse`, `cursor`, `cursor-context`, `antigravity`, `antigravity-context`, `powershell-auto`. |
| `auto` | Subcommand form or `-auto` file name form. |

</details>

<details>
<summary>The deadline role accepts the deadline forms in this table.</summary>

| Form | Notes |
|---|---|
| `--timeout` run | Direct form and shell form. |
| `--extendable` options | `--max-extension`, `--extension-log`, `--authenticate`. |
| `extend SECONDS` | Asks the enclosing run for a hold. |
| `auto` | Subcommand form or `-auto` file name form. |
| `hook` | Not a form of this role. The role reads `hook` as a program name and refuses it with 125. |

</details>

<details>
<summary>The gate accepts only a vendor in this table.</summary>

| Form | Notes |
|---|---|
| `[VENDOR]` | The default vendor is `pretooluse`. |
| `-h`, `--help` as first argument | Prints usage. Exits with code 0. Reads no payload. |
| Any other argument | Refuses with usage text on standard error and exit code 125. Reads no payload. |

</details>

<details>
<summary>The contain role accepts only the request form in this table.</summary>

| Form | Notes |
|---|---|
| `--timeout SECONDS` run | Direct form and shell form. Runs only inside an extendable run. The value of that flag is a request to that run. |
| No enclosing run | Exits with code 125. Runs nothing. |
| Extension options, `auto`, `hook` | Not forms of this role. The role refuses them. |

</details>

[↑ Back to Contents](#contents)
