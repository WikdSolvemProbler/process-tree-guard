# Hook Integrations
<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

This page answers how to wire an agent host to process-tree-guard and what each vendor does. A host is a program that calls the guard through a hook. A vendor is one hook protocol. One vendor can serve two hosts, and one host can use two vendors. The six vendor names and the exit codes of the hook forms are fixed for the 1.x releases.

## Contents

- [The host and vendor table](#the-host-and-vendor-table)
- [What a check vendor allows](#what-a-check-vendor-allows)
- [Wire a host in four steps](#wire-a-host-in-four-steps)
- [Worked example: Claude Code](#worked-example-claude-code)
- [Wiring examples](#wiring-examples)
- [Meta Muse Code](#meta-muse-code)
- [The payload cap](#the-payload-cap)
- [Fail closed](#fail-closed)
- [Gate and full role differences](#gate-and-full-role-differences)
- [Known behaviour of the hooks](#known-behaviour-of-the-hooks)

## The host and vendor table

| Host | Vendor | Tool or event | Kind | Answer |
|---|---|---|---|---|
| Claude Code | `pretooluse` | Bash tool | Check | Allow gives an empty object. Deny gives exit code 2. |
| Codex | `pretooluse` | PreToolUse form | Check | The guard does not separate this host from Claude Code at the protocol level. |
| Claude Code | `powershell-auto` | PowerShell tool | Rewrite | The answer rewrites the call to the automatic wrapper, or denies. Exit code 0 when the answer is delivered, and 2 when delivery fails, so that the host blocks the original call. |
| Cursor | `cursor` | Hook event | Check | Allow gives `{"permission":"allow"}`. Deny gives exit code 2. |
| Cursor | `cursor-context` | Context event | Context | The answer prints the installed policy file. |
| Antigravity | `antigravity` | `run_command` call | Rewrite | The answer rewrites the call to the automatic wrapper, or denies. |
| Antigravity | `antigravity-context` | Context event | Context | The answer prints the installed policy file. |
| Meta Muse Code | `pretooluse` | `shell` and `exec_command` calls | Check | Allow gives an empty object. Deny gives exit code 2 and the reason on standard error. |

A kind predicts the code shape. Check reads a payload and answers allow or deny. Rewrite reads a payload and answers with a rewritten command or a denial. Context prints the installed policy and reads no payload.

The vendor string is exact. The guard refuses a vendor name that it does not know with exit code 125, and it reads no payload.

Each vendor has these properties:

- `pretooluse` serves the hosts whose pre-execution hook speaks the PreToolUse protocol in this shape, such as Claude Code and Codex. It reads `tool_input.command`, or `tool_input.cmd`. It answers allow with an empty JavaScript Object Notation (JSON) object and exit code 0. It answers deny with a PreToolUse decision and exit code 2.
- `cursor` serves Cursor. It reads the top-level `command` of the `beforeShellExecution` hook and answers with a `permission` of allow or deny. `cursor-context` prints the installed policy at session start.
- `antigravity` serves Google Antigravity. It rewrites instead of only checking. For the `run_command` tool, it replaces `CommandLine` with a call to the automatic wrapper beside the guard, so the command runs under a deadline. Every outcome, a denial included, is a JSON decision on standard output with exit code 0. `antigravity-context` prints the installed policy as a session start message.
- `powershell-auto` serves the PowerShell tool of Claude Code. It wraps a shell in automatic mode. It replaces `tool_input.command` with a call to the automatic wrapper, returned as the `updatedInput` of its decision, so the command runs under a deadline. It denies a payload that it cannot classify in the same PreToolUse form with exit code 0. This vendor therefore never passes a payload through in silence.

Codex is a named place as a wiring example. No `integrations/codex/` folder exists at this version. The missing pieces are the wiring example, its tests, and a host fact from the host documentation. The `pretooluse` row and its tests serve Codex today.

[↑ Back to Contents](#contents)

## What a check vendor allows

A check vendor allows one form of command and denies every other command. The allowed form is the envelope:

```text
{{BIN}}/process-tree-guard.exe --timeout SECONDS --shell powershell --command-b64 BASE64
```

`{{BIN}}` is the folder of the full program. The command text is Base64 encoded 8-bit Unicode Transformation Format (UTF-8) text. A rewrite vendor needs no envelope, and it sends each command through the automatic copy. The automatic copy has a default deadline of 7200 seconds, or the value of `PROCESS_TREE_GUARD_AUTO_TIMEOUT` when that variable is set.

The installed [`POLICY.md`](https://github.com/WikdSolvemProbler/process-tree-guard/blob/main/POLICY.md) tells the agent these rules in plain words. [Policy File and Layout](Policy-File-and-Layout.md) states which envelope each role accepts.

[↑ Back to Contents](#contents)

## Wire a host in four steps

1. Copy the example folder for your vendor. [Wiring examples](#wiring-examples) lists the folders.
2. Place `hooks.json` in the host configuration home. Place `hooks-gate.json` there when you use the gate role.
3. Name the full program in `hooks.json`. Name the gate in `hooks-gate.json`. Write the gate as `process-tree-guard-gate VENDOR`.
4. Keep a finite deadline in the host wiring. The examples carry `"timeout": 10`.

A wiring with no finite host deadline breaks the one promise of the guard. Hosts read their hook configuration when a session starts. Restart the host after a change.

[↑ Back to Contents](#contents)

## Worked example: Claude Code

This example wires the Bash tool of Claude Code to the full program. The file is [integrations/pretooluse/hooks.json](https://github.com/WikdSolvemProbler/process-tree-guard/blob/main/integrations/pretooluse/hooks.json).

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash",
        "hooks": [
          {
            "type": "command",
            "command": "C:/Tools/process-tree-guard/bin/process-tree-guard.exe hook pretooluse",
            "timeout": 10
          }
        ]
      }
    ]
  }
}
```

The gate form names `process-tree-guard-gate.exe pretooluse` in the `libexec` folder. The file is [integrations/pretooluse/hooks-gate.json](https://github.com/WikdSolvemProbler/process-tree-guard/blob/main/integrations/pretooluse/hooks-gate.json). The PowerShell tool uses the `powershell-auto` vendor with the matcher `PowerShell`. The file is [integrations/powershell-auto/hooks.json](https://github.com/WikdSolvemProbler/process-tree-guard/blob/main/integrations/powershell-auto/hooks.json).

A command in the envelope form passes the check. Any other Bash command gets a denial with exit code 2. The denial reason begins with `TIMEOUT_REQUIRED` and names the installed policy file. The agent can then send the command again in the envelope form.

[↑ Back to Contents](#contents)

## Wiring examples

The folder [integrations/](https://github.com/WikdSolvemProbler/process-tree-guard/tree/main/integrations) holds one wiring example for each vendor. Each example shows a host how to call the guard before it runs a shell command. A vendor folder holds the examples of that vendor only. The examples are configuration files, not code. Adapter code lives in `src/plugins/`, and [Source Tree](Source-Tree.md#srcplugins) lists it.

| Folder | Vendor string | Host | Behaviour |
|---|---|---|---|
| [pretooluse](https://github.com/WikdSolvemProbler/process-tree-guard/tree/main/integrations/pretooluse) | `pretooluse` | Hosts whose pre-execution hook speaks the PreToolUse protocol, such as Claude Code and Codex | Checks the command and answers allow or deny. |
| [cursor](https://github.com/WikdSolvemProbler/process-tree-guard/tree/main/integrations/cursor) | `cursor`, `cursor-context` | Cursor | Checks the command before shell execution, and prints the policy at session start. |
| [antigravity](https://github.com/WikdSolvemProbler/process-tree-guard/tree/main/integrations/antigravity) | `antigravity`, `antigravity-context` | Google Antigravity | Rewrites a `run_command` call into the automatic wrapper, and prints the policy at session start. |
| [powershell-auto](https://github.com/WikdSolvemProbler/process-tree-guard/tree/main/integrations/powershell-auto) | `powershell-auto` | The PowerShell tool of Claude Code | Rewrites the command into the automatic wrapper. |
| [muse-code](https://github.com/WikdSolvemProbler/process-tree-guard/tree/main/integrations/muse-code) | `pretooluse` | Meta Muse Code | Checks the command with the `pretooluse` vendor. The folder is named for the host because no separate vendor is needed. |

Each vendor folder holds two files with the same structure:

- `hooks.json` is the full-role form. It names `process-tree-guard.exe` in the `bin` folder and passes `hook VENDOR`.
- `hooks-gate.json` is the gate-role form. It names `process-tree-guard-gate.exe` in the `libexec` folder and passes the vendor string. The gate role runs the hook modes only and never runs a command.

Both files of a vendor share these settings:

- The `pretooluse` files match the `Bash` tool.
- The `cursor` files set `failClosed`, so a hook that fails blocks the command.
- The `antigravity` files each hold a `PreToolUse` group that matches `run_command` and a `SessionStart` entry for the policy.
- The `powershell-auto` files match the `PowerShell` tool.
- The `muse-code` files match the shell tools of the host, as [Meta Muse Code](#meta-muse-code) states.

Every file uses the example install folder `C:/Tools/process-tree-guard` and a hook time limit of 10 seconds. Change the path to the folder where you installed the programs. Keep forward slashes, and keep a finite time limit.

[↑ Back to Contents](#contents)

## Meta Muse Code

Meta Muse Code uses the `pretooluse` vendor with no code change. The folder [integrations/muse-code/](https://github.com/WikdSolvemProbler/process-tree-guard/tree/main/integrations/muse-code) holds `hooks.json` and `hooks-gate.json`. Each file holds `schema_version` and one `PreToolUse` group. The group matches the shell tools of the host. The matcher uses the exact-list form of the host. No adapter code is needed, because the `pretooluse` adapter serves this host unchanged.

### What the host sends and accepts

The facts below come from the public developer documentation of Meta Muse Code, version 1.4. The payload facts also come from a public report of a captured payload. A check vendor needs only the first four items.

- The host writes one JSON object on standard input. The object has `tool_name`, `tool_input` and `tool_use_id`. It also has `hook_event_name`, `session_id`, `cwd`, `transcript_path`, `model`, `permission_mode` and `turn_id`. The `shell` call carries `tool_input.command` as a string.
- The `exec_command` call is reported to carry the command as `tool_input.cmd`. The `pretooluse` vendor reads `command` first and `cmd` second, so it accepts both.
- Exit code 2 with text on standard error blocks the call. The host sends the text to the model as the reason.
- The host reads standard output only on exit code 0. A denial of the `pretooluse` vendor uses exit code 2 and writes the reason on standard error. The host therefore honours it.
- An allow of the `pretooluse` vendor is an empty JSON object and exit code 0. The host does not read a decision from it. The host then applies its own approval flow.
- The host can also answer `allow`, `ask` or `deny` in a `hookSpecificOutput` object, and can rewrite the input with `updatedInput`. An `allow` needs `updatedInput`, and the rewritten call still goes through approval. This folder does not use either form.
- Any exit code other than 0 and 2 is a failure, and the call continues. The guard uses exit code 2 for every denial.
- The host skips a hook for a payload over 256 kibibytes (KiB). The command then runs with no check. Keep commands under 256 KiB.
- The host runs a hook with a cleared environment. The guard builds every path from its own location and not from the environment, so this does not change a verdict.
- The host reads hooks when a session starts. Restart the host after a change.

### Where to place the files

Merge the `hooks` member of `hooks.json` into `~/.config/muse/settings.json`. When `XDG_CONFIG_HOME` is set, merge it into `$XDG_CONFIG_HOME/muse/settings.json` instead. The settings file must hold `"schema_version": 1`. The host rejects a file without it.

A project can use `.muse/hooks.json` instead. The host runs a project file only after you trust the folder. The host ignores top-level members of a project file other than `hooks`.

The installer writes `hooks/muse-code.json` with the paths of this machine when it finds `%USERPROFILE%\.config\muse` or `%XDG_CONFIG_HOME%\muse`. It does not edit the settings file.

The hook text in `command` and in `commandWindows` is the same. The host uses `commandWindows` on Windows. A denial reads as in the worked example above.

### Evidence tier

The integration follows the documented protocol. It has not yet been run against Meta Muse Code. What stands verified here is the behaviour of the `pretooluse` vendor. Its unit tests in `src/plugins.rs` read a payload with the field set above. They cover the `shell` call with `command` and the `exec_command` call with `cmd`. The integration tests of the vendor run in continuous integration.

Three facts rest on the documentation or on a report, and not on a run. The first is the Windows behaviour of the host. The second is the name and payload of the `exec_command` and `powershell` tools. The third is a block on exit code 2 when the denial also writes JSON on standard output. The host documentation named here is version 1.4, and a later version can differ.

[↑ Back to Contents](#contents)

## The payload cap

The guard reads a payload under a cap of 16 mebibytes (MiB). The guard decides on the first 16 MiB. The guard never reads bytes past the cap. A payload whose deciding text is not complete inside the cap fails. A malformed payload fails closed.

[↑ Back to Contents](#contents)

## Fail closed

Fail closed means a doubt gives a denial, not an allow. A malformed payload fails. A payload with no valid envelope fails. A stream error in a hook denial still protects the host. The host reads a denial status as a block.

<!-- pinned -->
Hook modes keep exit code 2 for a denial: a denial exits with 2 whether or not the guard can write its output and its reason. A host that reads code 2 as a block therefore never lets a command run because a stream could not be written. [Security Model](Security-Model.md) states the denial rule in full.

[↑ Back to Contents](#contents)

## Gate and full role differences

The gate accepts a smaller envelope set than the full program. The gate rewrites to the automatic copy of the deadline role. The full program rewrites to the automatic copy of its own name. The gate never accepts an envelope that names the gate. The gate never runs a command. [Policy File and Layout](Policy-File-and-Layout.md) states the envelope rules for each role.

[↑ Back to Contents](#contents)

## Known behaviour of the hooks

- Antigravity accepts a denial or rewrite only when it receives the JSON response of the hook on standard output and the hook exits successfully. It ignores hook execution errors. An unavailable or interrupted hook therefore cannot enforce a deadline in that host. See the [Antigravity command hook protocol](https://antigravity.google/docs/build-plugins).
- When `hook antigravity` sees a line already in the wrapper form of the other family, it lets the line pass unchanged. It does not check that the file exists. The other family is `process-tree-guard-auto.exe` for `process-guard.exe` and the reverse, the same for `ptg-auto.exe`, or any of the four automatic copies for `process-tree-guard-gate.exe`. This fails closed: if the file is missing, the host cannot start the line and nothing runs. The file would have to be in the guard's own folder, and a person who can write there can already replace the guard.
- `hook powershell-auto` rewrites a PowerShell tool call to the automatic copy beside the program. It does not check that the file exists. A line that already has that wrapper form passes through unchanged without the check.
- If `hook powershell-auto` finds the file missing, the rewritten line runs nothing. PowerShell reports the missing program, but the line can end with exit code 0, so a host may read it as success. The command is not run unguarded, but it is not run at all.
- This is the reverse of `hook antigravity`, which denies the call when the copy is missing. Install the automatic copy before you configure the vendor.

[↑ Back to Contents](#contents)
