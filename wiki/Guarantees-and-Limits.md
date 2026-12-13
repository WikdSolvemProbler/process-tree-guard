# Guarantees and Limits
<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

This page states what process-tree-guard version 1.0.0 promises, what it does not promise, and which releases are supported. It states each limit at the same strength as each guarantee. Every guarantee names its backend tier. The proven tier on this page is the Windows backend tier.

## Contents

- [The promise](#the-promise)
- [Born into containment](#born-into-containment)
- [Kill on close and no breakaway](#kill-on-close-and-no-breakaway)
- [Pass through](#pass-through)
- [Console input](#console-input)
- [Time only, no resource caps](#time-only-no-resource-caps)
- [Same user boundary](#same-user-boundary)
- [Remote and container boundary](#remote-and-container-boundary)
- [Scope of a run](#scope-of-a-run)
- [Support and versioning](#support-and-versioning)

## The promise

The guard runs one command under one finite, stated deadline. It ends the whole process tree at the deadline. A successful result requires confirmed cleanup. The guard reports uncertainty as a guard error, not as a successful run. Tier: Windows, proven backend.

Artificial intelligence (AI) coding agents, scripts and Continuous Integration (CI) jobs start processes all day. Some of those processes never end. A test run waits on a socket, a dev server stays in the background, or a build tool leaves a compiler worker behind. A plain timeout kills the process that it started, and the children of that process keep running. The result can be a hung agent session, a stuck CI runner, a locked file or a port that stays busy.

[↑ Back to Contents](#contents)

## Born into containment

The guard creates the command inside the job object at creation. It uses `PROC_THREAD_ATTRIBUTE_JOB_LIST` for that placement. It creates the command in a suspended state and resumes the command after placement. No gap stands between creation and placement. Every descendant inherits the job. Tier: Windows, proven backend.

| Approach | What happens at the deadline |
|---|---|
| Kill the parent process | The parent ends. Its children and grandchildren keep running. |
| Walk the tree and kill it, as `taskkill /T` does | The walk follows parent links at kill time. A process whose parent already exited has no link to follow, so it survives. A process can also start during the walk. |
| process-tree-guard | The command is created suspended, placed in the job at creation with `PROC_THREAD_ATTRIBUTE_JOB_LIST`, then resumed. Every descendant inherits the job. The job refuses breakaway and carries kill on close, so closing the job ends every process in it. |

A plain timeout ends only `npm test`, and the processes below it keep running. Under the guard, the processes end together when the job closes.

A system that cannot place a process at creation gets no backend. [Platform Support](Platform-Support.md#why-the-guard-refuses-a-weak-backend) states that refusal.

[↑ Back to Contents](#contents)

## Kill on close and no breakaway

The job object carries the kill on close flag. The close of the last job handle ends every process in the job. The job refuses breakaway. A child that asks to leave the job gets a refusal, so no descendant can leave the job by asking. Tier: Windows, proven backend.

During Windows cleanup, the guard has one bounded budget of five seconds. In that time it confirms three facts: its Job is empty, the original child has exited, and every retained member handle has signaled.

If the pre-termination member list remains incomplete after any permitted buffer growth, the guard requests termination and returns 125. A later zero count cannot clear that fault, a failed capture, a failed termination request or an unconfirmed wait. If required cleanup cannot be confirmed, the guard reports a guard error (125) and does not keep a successful child result. Kill on close remains the fallback. Pending Input and Output (I/O) can delay process exit, so a cleanup error gives no assurance that every process exited.

A command can exit by itself. A Job process list may then count more members than it names. The guard observes that list again for at most 250 milliseconds before termination. The list is accepted only when the Job then reads empty, or when a complete list names exactly the active members. Otherwise cleanup stays unconfirmed and the run exits with 125. A run that the guard ends is terminated at once, without this wait.

**Windows termination timing remains open.**

When a complete, timely Job list contains only the original child, the guard waits on the handle that it has held since atomic placement. Windows preserves the [process identifier](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/ns-processthreadsapi-process_information) for the held object and the [Job association](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects). Other active trees can still require member discovery and handle acquisition before termination. This work can delay the first stop request. An incomplete list still prevents a successful result.

[↑ Back to Contents](#contents)

## Pass through

The command inherits standard input, standard output and standard error. On normal completion, the guard returns the exit code of the command after confirming cleanup. A deadline stop with confirmed cleanup returns 124. Owner loss or unconfirmed cleanup returns 125. These guarantees apply to the Windows backend.

[↑ Back to Contents](#contents)

## Console input

A command can exit by itself with its Job proven empty and without any termination. In that case the guard leaves the input of the launching consoles alone. Input that is queued there, including the type-ahead of the user, stays where it was. The guard flushes the console input after every run that the guard ended, and after every run whose cleanup it could not confirm. This flush is best-effort and happens after cleanup.

The flush cannot cover a command that exits by itself. Input can reach those consoles from processes outside the Job. Tier: Windows, proven backend.

The command-line interface (CLI) admits only its duplicated standard handles. It probes actual console attachment, not a console window.

[↑ Back to Contents](#contents)

## Time only, no resource caps

The guard bounds time only. The job sets no cap on process count. The job sets no cap on memory use. The job sets no cap on central processing unit (CPU) rate. The job is set with kill on close (`KILL_ON_JOB_CLOSE`) and no resource caps.

This is a decision, not an omission. A default process or memory cap can end correct work by mistake, because a build that spawns freely is the home workload of the guard.

A cap end and a deadline end look the same in the exit surface. A missed containment costs seconds, because the deadline still ends the tree. A false end costs correct work. That price split is the reason for this limit. A tree that uses many processes, much memory or much CPU before its deadline is therefore not a vulnerability.

[↑ Back to Contents](#contents)

## Same user boundary

Containment is a process lifetime guard. It is not a full boundary against a hostile process of the same user. This is the weakness class Common Weakness Enumeration (CWE) entry CWE-693.

A service can create a process outside the job. Windows Management Instrumentation (WMI), Task Scheduler and a Component Object Model (COM) server are examples of such a service. A process with a powerful handle from before the run stands outside this protection. A process with administrator rights stands outside this protection.

The measures below reduce the exposure. They are not a replacement for a separate account, a container or a virtual machine. [Security Model](Security-Model.md#known-behaviour) and [SECURITY.md](https://github.com/WikdSolvemProbler/process-tree-guard/blob/main/SECURITY.md) state the report scope and the known behaviour.

### Self-hardening of the program

- At real `cli_exit` entry, before dispatch creates workers or a child, the CLI prepends aligned deny Access Control Entries (ACEs) for Everyone and `SYSTEM`. It also prepends an `OWNER RIGHTS` entry. All of them go to the discretionary access control lists (DACLs) of the process and of the supervising thread.
- The CLI reads and writes those descriptors with `GetKernelObjectSecurity` and `SetKernelObjectSecurity`, so hardening loads no `ntmarta.dll`. The lease check of the extension still reads its section through `GetSecurityInfo`.
- The process mask denies duplication, suspension, memory access and modification, thread creation, parent-process creation, settings and quota changes, and DACL and owner changes. Normal process termination remains allowed, so the Job closes.
- Hook-role entry also denies new process-termination handles, because it has no child Job to protect its decision.
- Existing allow ACEs are retained. Existing creator handles remain usable.
- In a process-owning extendable CLI run, the guard creates and hardens several workers through their original handles before payload creation. They are the four pipe workers, the Job monitor and the worker for due extension notices. The notice worker lets the Job monitor keep reporting native exits during audit accounting.
- Pending audit workers are also prepared before launch. Each created worker is hardened or confirmed retired, and an unstarted destination stays disabled. With both audit destinations enabled, their writers bring the prelaunch total to eight.
- A failed required server, monitor or notice-worker setup refuses launch. A failed audit worker that has natively retired stays disabled, and the existing audit rules refuse grants if no authoritative destination remains. Unconfirmed retirement refuses launch.
- Fixed Manual starts no extension workers.
- The deferred CLI diagnostic writer receives its thread deny DACL in `CreateThread`. It uses a fresh primary-token default DACL with the existing deny prefix, the null and empty-tail handling and the `OWNER RIGHTS` rule. A protected invocation never falls back to an unprotected writer.
- Original output handles and immutable byte or 16-bit Unicode Transformation Format (UTF-16) buffers remain owned until original native thread termination or immediate process exit. One total 500 ms output grace applies. Empty optional output starts no writer.
- Entry hardening failures still refuse the command. A hook denial exits with 2, and other guard errors exit with 125.
- Returning Application Programming Interface (API) calls of the library do not harden their host. They do not narrow its documented handle inheritance.
- These measures do not cover already-running outside actors. They do not revoke pre-existing handles and do not defeat an administrator. They do not prevent a service such as WMI, Task Scheduler or a COM server from creating a process outside the Job.
- The limits of the audit file and the channel still apply. [Extension Log and Holds](Extension-Log-and-Holds.md#known-behaviour-of-the-channel) states them.

[↑ Back to Contents](#contents)

## Remote and container boundary

The guard ends the local process that starts remote work. The guard does not end processes on a remote machine. The guard does not end processes inside a container. The guard does not end processes inside Windows Subsystem for Linux (WSL). Each such place needs a guard inside that place.

[↑ Back to Contents](#contents)

## Scope of a run

A run without `--extendable` ends by its fixed deadline. That deadline is at most 86400 seconds. Long services stand outside that form by design.

An [extendable run](Extendable-Runs.md) bounds how far ahead its deadline stands at each moment. It has no bound on total life when its processes renew in time. Each renewal is capped and stands in the log. Commands that never pass through the guard stand outside the guard.

[↑ Back to Contents](#contents)

## Support and versioning

- **Supported release.** The latest release is the supported one. The project makes fixes, security fixes included, there and not in earlier releases. A reporter updates to the latest release before reporting.
- **Maintenance.** The project has one maintainer, who handles every report. The maintainer acknowledges a vulnerability report within seven days. That is the only response time that the project states. Questions go to [Discussions](https://github.com/WikdSolvemProbler/process-tree-guard/discussions) and defects go to [Issues](https://github.com/WikdSolvemProbler/process-tree-guard/issues).
- **Version numbers.** Releases are numbered `MAJOR.MINOR.PATCH`. Within 1.x, the command forms, exit codes, notices, environment variables, program names, aliases and install layout keep their meaning. A later 1.x release only adds to them. A change that breaks one of them needs a new major version. [Fixed for 1.x](Command-Reference.md#fixed-for-1x) lists the fixed surface.
- **Library crate.** The library crate follows the semantic versioning of Cargo. Its four program entry points are hidden from its documentation and stand outside that promise. Its types that are marked non-exhaustive can gain members in a 1.x release. `Grant` and `DiagnosticStream` are such types.
- **Tested platform.** [Platform Support](Platform-Support.md) states the tested platform, the build targets and the evidence tier of each.
- **Dependencies.** The crate has no third-party crates, so `Cargo.lock` lists one package. The release programs contain the Rust standard library and the Microsoft C runtime, which the build links in. [NOTICE](https://github.com/WikdSolvemProbler/process-tree-guard/blob/main/NOTICE) names both. A fix in either reaches the programs through a new release built with updated tools.
- **Build and release.** Every workflow action is pinned to a full commit hash. A release is drafted only from a tag on `main` whose CI run passed. Every released file carries a build provenance attestation. [Getting Started](Getting-Started.md#verify-the-release) states how to verify it.

[↑ Back to Contents](#contents)
