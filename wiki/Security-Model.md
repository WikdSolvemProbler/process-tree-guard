# Security Model
<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

This page states what a vulnerability report covers, what is known behaviour, and what the programs store. It holds the scope of a report. The copy of this scope in the repository at the release tag governs. A reader of a later copy, such as the published wiki, checks the tag.

## Contents

- [Report a vulnerability](#report-a-vulnerability)
- [In scope](#in-scope)
- [Out of scope](#out-of-scope)
- [Known behaviour](#known-behaviour)
- [Release integrity](#release-integrity)
- [Network use and stored data](#network-use-and-stored-data)

## Report a vulnerability

Report a vulnerability privately through the private vulnerability reporting of GitHub. Open the Security tab of the repository and choose Report a vulnerability. Do not open a public issue for a vulnerability. The file [SECURITY.md](https://github.com/WikdSolvemProbler/process-tree-guard/blob/main/SECURITY.md) in the repository holds the supported versions and this route.

Include the release or commit, the Windows version, the exact command line or hook payload, what you expected, and what happened. A minimal reproduction is the most useful thing that you can send. The project has one maintainer, who handles every report. The maintainer acknowledges a report within seven days. A fix, or an explanation of why the report is not a vulnerability, follows as soon as the issue is understood. Release notes credit a reporter unless the reporter asks not to be credited.

[↑ Back to Contents](#contents)

## In scope

The guard hardens the run against escape from the job object. It hardens the hook envelope against a false pass, and a hook denial against a stream error. It hardens its own files against a planted file in `PATH` or in the current folder. The program form hardens its own process against new handles that can suspend, change or duplicate it ([Same user boundary](Guarantees-and-Limits.md#same-user-boundary)).

Ordinary runs import their security and registry calls through Application Programming Interface (API) set contracts. They load `advapi32.dll` only when a remaining call needs it. A run therefore loads no more system code than it uses. A report is in scope when it shows one of the following.

1. A process escapes the job object, survives the deadline, or survives the exit of the process that launched the guard. This holds against commands that do not act against the guard on purpose. A hostile process of the same user inside the job can do the things listed under [Known behaviour](#known-behaviour). Those things are not vulnerabilities.
2. A command passes the hook mode envelope check without being exactly the documented envelope. The envelope may name the executable that the hook runs from. It may also name the same executable under its other names in the same folder. These are `process-tree-guard.exe`, the earlier name `process-guard.exe` (accepted as an alias) and the short name `ptg.exe`. A path in another folder, or in another letter case, that passes is in scope.
3. A hook mode denial does not exit with code 2 because a standard stream cannot be written. This is Common Weakness Enumeration (CWE) entry CWE-636, failing to fail securely. The host reads any other status as a non-blocking error and lets the command run.
4. A command passes the envelope check of the hook role (`process-tree-guard-gate`) without naming `process-tree-guard.exe`, `process-guard.exe`, `ptg.exe` or `process-tree-guard-deadline.exe`. That program must stand in the own folder of the gate, or in the `bin` folder beside a `libexec` folder. The folder name `libexec` is read in any letter case. The gate itself is never a valid envelope. This holds under any file name and any letter case.
5. A Google Antigravity `run_command` call reaches the shell through `hook antigravity` without being wrapped, exactly guarded already, or denied. The wrapper form of either name beside the guard counts as guarded already. An envelope of either name counts too.
6. A program uses a file found through `PATH` or the current folder, not relative to its own location. The files are the automatic copy that a hook rewrites to, and `POLICY.md`.
7. Malformed input to the hook parser for JavaScript Object Notation (JSON) or to the Base64 decoder. The input crashes the guard, hangs it, or changes its decision.
8. Argument or shell quoting runs a different command from the one given.
9. A flaw in the channel of an extendable run (`--extendable`). Processes in the job use the channel to ask for more time. [Extendable Runs](Extendable-Runs.md) describes the run. Nine kinds of flaw are in scope, listed under [Scope of the extendable run channel](#scope-of-the-extendable-run-channel).
10. A flaw in the approval of a cap over the default. [Approval Above the Cap](Approval-Above-the-Cap.md#scope-of-a-vulnerability-report) lists what is in scope. That approval applies to `--max-extension` over 21600 (see [Extendable Runs](Extendable-Runs.md)).

### Scope of the extendable run channel

- **Requests granted wrongly.**
  - A request is granted to a process that is not alive, is not in the job of the guard, or started after it connected.
  - A hold outlives its process, or is kept by a process identifier and so can pass to an unrelated process.
  - A hold made for a library call (`run`, `run_shell`, `run_auto`) outlives the call.
  - A hold stands for longer than half a second after its client was left without the reply that grants it.
- **The cap and the deadline.**
  - The deadline of the run is later than the latest of its own `--timeout` deadline and the holds of live processes.
  - A hold, or the start of a nested guard, exceeds `--max-extension` without being refused (exit code 125 for the guard).
  - Anything but the launch arguments of the guard can change the cap.
- **The log.**
  - A change of the deadline, or a hold, is not in the log.
  - A grant is made in a run with no `--extension-log`, and its line was not written to standard error. The same holds for a run that started with a standard error that is closed or is the null device.
  - A run starts although `--extension-log` names a device or a pipe, and not a file on a disk. Such a run must not start.
  - A grant is made while the audit file named by `--extension-log` cannot take its line. The file cannot be written, or it cannot be turned over and has less than 64 kibibytes (KiB) left before twice its limit. The lines that were on their way when it became so are not covered.
  - A value can end a log line or start a field of its own (CWE-117).
  - A log file grows without the bound of one mebibyte (MiB) and one rotation. Or it discards its earlier lines without a line in it that says its turn over failed.
- **Who can reach the channel.** Another machine, or another account on the machine, reaches the channel. A second instance of the pipe exists, or its name is predictable.
- **Hang, crash and late grant.**
  - A request makes the guard hang, crash or miss its deadline. This includes a request that is granted after the deadline has passed.
  - A message of a size other than the fixed ones is not refused.
  - A log destination keeps the tree from being ended or the guard from returning. A standard error that nobody reads, and the audit file, are such destinations.
  - A client waits for ever for a reply.
- **Missing log lines and floods.**
  - A request reaches the run and is not in its log. The refusals that the log coalesces and counts are the exception.
  - A flood of refusals, from one process or from processes outside the job, pushes earlier lines out of the log.
  - A flood of grants from many short-lived processes in the job is known behaviour. See [Known behaviour of the channel](Extension-Log-and-Holds.md#known-behaviour-of-the-channel).
- **Clients.** A client of the channel gets a reply whose numbers are out of range. It crashes, hangs or reports a grant, in place of refusing the reply with a reason (CWE-248 and CWE-20). The clients are `extend`, the start of a nested guard and the library call `extend`.
- **Denial by an outside client.** A client outside the job keeps the channel from serving the processes in the job.
- **Nested guards.** A guard started inside an extendable run is not held to the cap of the run. An extendable guard in a job that is not extendable outlives the outer deadline. The contain role runs a command with no extendable run around it.

[Extension Log and Holds](Extension-Log-and-Holds.md) states the behaviour of each part.

[↑ Back to Contents](#contents)

## Out of scope

- Commands that were never routed through the guard. The guard bounds what runs through it. [Guarantees and Limits](Guarantees-and-Limits.md) states each limit.
- Work on remote machines, in containers or in Windows Subsystem for Linux (WSL).
- Actions by a user who already has administrative rights on the machine.
- Actions by a hostile process of the same user inside the job. Examples are suspending the guard and asking a system service to start a process outside the job. See Known behaviour. Such a process can also put itself in a job of its own. That takes three calls, and nested jobs are allowed. The job test then does not refuse it as a run that another guard started.
- A deadline of up to 24 hours without `--extendable`. The option `--timeout` takes at most 86400 seconds. Renewal without end by a run at the default cap or below also needs no password and no Windows Hello. The approval gates only a `--max-extension` over 21600, which is the size of one request. It is not a limit on how long a run may last.
- Resource use inside the deadline. The guard bounds time only. The job is set with kill on close (`KILL_ON_JOB_CLOSE`) and no resource caps. It has no limit on the number of active processes, on memory, or on the central processing unit (CPU) rate. A tree that uses many processes, much memory or much CPU before its deadline is therefore not a vulnerability.
- Resource caps are a decision, not an omission. [Time only, no resource caps](Guarantees-and-Limits.md#time-only-no-resource-caps) gives the reason.

[↑ Back to Contents](#contents)

## Known behaviour

Known behaviour is not a vulnerability. The guard does not claim a boundary against a hostile process of the same user. It does not claim control of a service creation path, and it does not claim resource bounds.

- **Containment is not a complete boundary.** This holds against a hostile process of the same user (CWE-693). [Same user boundary](Guarantees-and-Limits.md#same-user-boundary) states the hardening that the guard applies and what that hardening does not cover.
- **Service mediated creation.** A service can create a process outside the job, and the job cannot hold that process. This fact is a limit of the mechanism, not a route for a defect report. A claim that a normal command escapes the job is a defect. A claim that a hostile process of the same user uses a service path is known behaviour.
- **Hooks.** [Known behaviour of the hooks](Hook-Integrations.md#known-behaviour-of-the-hooks) states the cases of Antigravity, of the other wrapper family and of `hook powershell-auto`.
- **Extendable runs.** [Known behaviour of the channel](Extension-Log-and-Holds.md#known-behaviour-of-the-channel) states access by another process of the same user, holds and the table of 256 places. It also states the audit file and the other items of the channel.
- **The exception above the cap.** [Approval Above the Cap](Approval-Above-the-Cap.md) states what the approval resists and what stays out of scope. A cap over the default needs a user approval. The guard asks only from a top-level program run. A nested guard never asks, and a guard under another guard never asks. That rule keeps a command from summoning a prompt for its own run.
- **Program search through `PATH`.** The program that the guard runs is found as the Windows search for a command finds it. That search uses `PATH`, and uses the current folder first unless `NoDefaultCurrentDirectoryInExePath` is set. The caller names that program, so a caller that needs one exact program gives its full path. The own files of the guard are never found this way: the automatic copy that a hook rewrites to, and `POLICY.md`.
- **Shell search.** The guard chooses the shell for `--shell powershell` (`pwsh.exe`, else `powershell.exe`). It chooses the shell for `--shell cmd` (the program named by `COMSPEC`, else `cmd.exe`). The shell is found the same way as the program.
- **Owner of library calls.** The library calls `run`, `run_shell` and `run_auto` take the parent of the calling process as the owner. For `run_auto`, the live ancestors are also owners. The call finds the owner by process identifier when the call starts. [The owner rule](Extendable-Runs.md#the-owner-rule) describes the owner. A program that can outlive its parent should start `process-tree-guard` as a child instead of calling the library.
- **Reuse of a process identifier.** Windows can reuse an identifier after its process has exited. The call therefore verifies the process that the identifier finds, on the handle that the call opens.
- **Order of creation times.** The creation time of the process that the identifier finds must be no later than that of the calling process. For `run_auto`, the creation time of each ancestor must be no later than that of its child. A process that took the identifier after the parent exited was created after the caller, so it fails that check and the call is refused. The call never watches an unrelated process that has taken the identifier.

[↑ Back to Contents](#contents)

## Release integrity

Each release file carries a build provenance attestation that records the commit and the workflow run that produced it. The release workflow runs at the tagged commit, and only for a commit on `main` whose Continuous Integration (CI) run passed. A release may be signed with Authenticode. A signed release carries `signing-record.json`, which lists the Secure Hash Algorithm 256-bit (SHA-256) hash of each program before and after signing. [Getting Started](Getting-Started.md#verify-the-release) states how to check a download.

[↑ Back to Contents](#contents)

## Network use and stored data

**No network use and no telemetry.**

The four programs and the short command open no network connection, send no usage data and make no update check. A test in every CI run reads the import table of each of the five programs (check G104 in `tests/guard.rs`). It fails if a program imports any module other than these: `kernel32.dll`, `ntdll.dll`, `bcryptprimitives.dll`, `user32.dll` and the Windows API set contracts. The module `advapi32.dll` loads on first use only.

The source names the libraries that a program loads later. Each is loaded by its file name from the Windows system folder. The libraries are `advapi32.dll` for an extendable run and for an approval prompt, and `secur32.dll`, `credui.dll`, `ole32.dll`, `combase.dll`, `wtsapi32.dll` and `user32.dll` for an approval prompt. None of them is a network library. The channel of an extendable run is a named pipe on the local machine that refuses remote clients.

One case reaches the network through Windows and not through the guard. When a run asks for approval by password, Windows checks the password. For a domain account, that check can contact a domain controller. [Approval Above the Cap](Approval-Above-the-Cap.md#the-password-check) states the events that it writes. The installer is the only part that downloads anything. [What the installer changes](Getting-Started.md#what-the-installer-changes) lists its requests.

**What the programs store.** A run writes no file except the audit file that its command line names, and the guard keeps one registry value.

| Stored item | When | Content |
|---|---|---|
| The audit file named by `--extension-log PATH`, and `PATH.1` | Extendable runs only | One line for each request, grant, refusal, release and approval decision: the time, the process identifier and program path of the asking process, the seconds asked for and granted, and the reason. An approval line also holds the account name and the first 140 characters of the command line. The file is turned over at one mebibyte, and one earlier file is kept. |
| The registry value `Attempts` under `HKEY_CURRENT_USER\Software\ProcessTreeGuard\PasswordBudget` | Only when a password is checked to approve a cap over the default | The times of at most three recent password attempts. It holds no password and no account name. |

The guard writes its notices, its errors and, for an extendable run, the same log lines to standard error. The launching host decides what is kept there. A command line can hold a secret, and an approval line records its first 140 characters, so pass secrets by environment variable or by file. In hook mode, a program reads the tool call of the agent from standard input, answers on standard output and keeps nothing. The programs read the environment variables that the [Command Reference](Command-Reference.md#environment-variables) lists. They set `PROCESS_TREE_GUARD_CHANNEL` for the command of an extendable run.

[↑ Back to Contents](#contents)
