# Changelog
<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

Each item states what changed. The link at the end of an item goes to the wiki section that holds the present behaviour. The folder `wiki/` at each tag holds the pages of that release. A change adds its item under an `Unreleased` heading, which the release renames.

## Contents

- [Unreleased](#unreleased)
- [1.0.0 (12DEC2026)](#100-12dec2026)
- [0.5.0 (04NOV2026)](#050-04nov2026)

## Unreleased

- The reference documentation moved to the wiki and the README became a landing page; [Home](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Home) maps the pages.

## 1.0.0 (12DEC2026)

- Version 1.0.0 fixes the command forms, the exit codes 0, 2, 124 and 125, and the notices. It also fixes the environment variables, the program names and their earlier aliases, and the install layout. A later 1.x release only adds to them. The library entry points for the programs are hidden from its documentation and are not part of that surface. `Grant` and `DiagnosticStream` are marked non-exhaustive. See [Command Reference, Fixed for 1.x](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Command-Reference#fixed-for-1x).
- The Windows programs in the release ZIPs, and any build made from a checkout with no `RUSTFLAGS` set, link the C runtime statically. They no longer need `VCRUNTIME140.dll`. A `cargo install` from crates.io does not read the Cargo configuration of the repository. It links the runtime dynamically unless `RUSTFLAGS` carries `-C target-feature=+crt-static`. See [Building From Source, The C runtime](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Building-From-Source#the-c-runtime).
- The Windows release assets carry the two Windows ZIPs and their `SHA256SUMS`. The opt-in Linux archives stay in the Linux build artifact of the same run. A release whose programs are signed also carries `signing-record.json`, which lists the Secure Hash Algorithm 256-bit (SHA-256) hash of each program before and after signing. See [Contributing and Release, Release workflow](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Contributing-and-Release#release-workflow).
- After a command exits by itself, a Job process list may count more members than it names. It is then observed again for at most 250 ms before termination. It is accepted only when the Job then reads empty, or when a complete list names exactly the active members. Otherwise cleanup stays unconfirmed and the run exits with 125. A run the guard ends is terminated at once, without this wait. See [Measurement, The plain run path](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Measurement#22-the-plain-run-path).
- The Windows programs are tested on Windows 11 and built for Windows 10 and later. See [Platform Support](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Platform-Support).
- A command that exits by itself can leave its Job proven empty without any termination. The input of the launching consoles is no longer flushed after such a command. Input queued there, the type-ahead of the user included, stays where it was. The flush remains after every run the guard ended or whose cleanup it could not confirm. See [Measurement, The plain run path](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Measurement#22-the-plain-run-path).
- Ordinary runs no longer load `advapi32.dll`. Their security and registry calls are imported through the application programming interface (API) set contracts `api-ms-win-security-base-l1-1-0`, `api-ms-win-core-processthreads-l1-1-0` and `api-ms-win-core-registry-l1-1-0`. The calls that remain in `advapi32.dll` load it on first use. See [Measurement, The method](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Measurement#1-the-method).
- Process and thread descriptors are read and written through `GetKernelObjectSecurity` and `SetKernelObjectSecurity`, so self-hardening no longer loads `ntmarta.dll`. The lease check of the extension still reads its section through `GetSecurityInfo`. See [Measurement, The method](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Measurement#1-the-method).
- Password approval of a cap over the default has a budget across runs. The console and the desktop method share three attempts for each Windows account. A failed or unfinished check keeps its slot for 15 minutes. The times of those attempts are kept in the registry value `Attempts` under `HKEY_CURRENT_USER\Software\ProcessTreeGuard\PasswordBudget`, which holds no password and no account name. See [Approval Above the Cap, Attempts, waits and the retry budget](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Approval-Above-the-Cap#attempts-waits-and-the-retry-budget).
- A returning library call (`run`, `run_shell`, `run_auto`) made inside an extendable run ends its hold by retiring a lifetime marker as it returns. It no longer waits for a release exchange. The call needs an enclosing run that supports this. Under an enclosing run that does not, the call returns an error and holds nothing. See [Extension Log and Holds, Library calls inside a run](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Extension-Log-and-Holds#library-calls-inside-a-run).
- Two opt-in Linux components can be built on Linux with an explicit Cargo feature: a separate service, and an ordinary library for x86-64. Neither is a default backend. A Linux build without one of the features still stops with the compile error. See [Linux Components](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Linux-Components).
- The installer places its `bin` folder first on the user `PATH` and keeps the other entries and the type of the value. The new `uninstall.ps1` removes the files that the installer wrote, the `PATH` entry and the registry key above. It removes nothing from a folder that is not an installation. See [Getting Started, Remove the guard](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Getting-Started#remove-the-guard).
- Every released file carries a build provenance attestation. Continuous integration (CI) installs the staged release assets, runs a command through them and uninstalls them on every push to `main` and every pull request. See [Contributing and Release, What CI runs](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Contributing-and-Release#what-ci-runs).
- The README states that the programs open no network connection and what they store. `NOTICE` names the Rust standard library and the Microsoft C runtime that the Windows programs contain. See [Security Model, Network use and stored data](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Security-Model#network-use-and-stored-data).

## 0.5.0 (04NOV2026)

First public release.

Running commands:

- Runs one command under a finite, stated deadline: `process-tree-guard --timeout SECONDS -- COMMAND [ARGS...]`. `SECONDS` is greater than zero and at most 86400.
- Creates the command suspended, places it in a Windows job object at creation (`PROC_THREAD_ATTRIBUTE_JOB_LIST`), then resumes it. Every descendant is born in the same job.
- The job carries kill on close and refuses breakaway. At the deadline the guard closes the job, which ends every process in the tree. It waits at most 5 seconds for every process to exit.
- Passes standard input, standard output, standard error and the exit code of the command through unchanged.
- Exit code 124 means the deadline ended the run. Exit code 125 means a guard error, a parse error, a failed approval, or the owner process exited first. Exit code 2 is used only by hook forms, as a denial.
- Ends the tree when the owner process exits: the process that started the guard, or, in automatic mode, any live ancestor.
- Runs shell text given as Base64 encoded 8-bit Unicode Transformation Format (UTF-8) text in `powershell`, `bash` or `cmd` with `--shell` and `--command-b64`.
- Automatic mode, through the `auto` subcommand or a copy whose name ends in `-auto`, with a default deadline of 7200 seconds, set by `PROCESS_TREE_GUARD_AUTO_TIMEOUT`.
- `ptg` is the short name of the full program: `ptg.exe` is a copy of `process-tree-guard.exe`, and `ptg-auto.exe` of `process-tree-guard-auto.exe`. Each behaves exactly as the program it copies.

See [Command Reference](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Command-Reference) and [Getting Started](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Getting-Started).

Extendable runs:

- `--extendable` lets processes in the job ask for a hold through `process-tree-guard extend SECONDS` or the library function `extend`, over a private named pipe.
- Each hold is capped by `--max-extension`: 21600 seconds by default, at most 86400. Every request and every grant is logged, and refusals within stated limits, to standard error or to the file named by `--extension-log`.
- A cap over the default needs the approval of the signed-in user before the run starts. The approval is by Windows Hello consent or by password (`--authenticate desktop` or `--authenticate console`). A nested guard, the contain role and automatic mode never ask.

See [Extendable Runs](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Extendable-Runs).

Approval above the default cap: the approval by Windows Hello or by password, and the refusals before any prompt. The text of the prompt, the attempts and waits, and the record also stand there. See [Approval Above the Cap](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Approval-Above-the-Cap).

Log and holds: the lines of the log and the limit of 8 holds for one process. The withdrawal of a grant that the client does not take also stands there. See [Extension Log and Holds](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Extension-Log-and-Holds).

Approval details: the refused run with its exit code 125, and the start of the deadline of the run after the approval. The lines of the log that name the method, the deadline and the starter also stand there. See [Approval Above the Cap, The record](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Approval-Above-the-Cap#the-record).

Limits and records of extendable runs: the scope of a report and the known behaviour of the channel and of the log. The cost and the limits of the approval also stand there. See [Extension Log and Holds](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Extension-Log-and-Holds) and [Approval Above the Cap](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Approval-Above-the-Cap).

Programs:

- Four programs: `process-tree-guard` (full), `process-tree-guard-deadline` (deadline), `process-tree-guard-gate` (gate) and `process-tree-guard-contain` (contain).
- The earlier names `process-guard` and `process-guard-auto`, and the variables `PROCESS_GUARD_AUTO_TIMEOUT` and `HARNESS_AUTO_TIMEOUT`, are accepted as aliases.
- A library, `process_tree_guard`, with the entry points `run`, `run_shell`, `run_auto`, `run_hook` and `extend`.

See [Programs and Roles](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Programs-and-Roles).

Hook integrations:

- Hook vendors `pretooluse` (Claude Code Bash tool, Codex), `powershell-auto` (Claude Code PowerShell tool), `cursor` and `cursor-context` (Cursor), and `antigravity` and `antigravity-context` (Google Antigravity).
- Check vendors allow only the documented envelope and deny every other command. Rewrite vendors send each command through the automatic copy. Context vendors print the installed `POLICY.md`.
- Hook answers fail closed. Payloads are read with a streaming scanner under a 16 mebibyte (MiB) cap.
- Wiring examples for each vendor, in a full-role form and a gate form, stand under [integrations/](https://github.com/WikdSolvemProbler/process-tree-guard/blob/main/integrations/README.md).

See [Hook Integrations](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Hook-Integrations).

Platforms and build:

- Windows is the only backend. A build for a target with no proven backend, including Linux and macOS, stops with a compile error.
- `cargo check` passes with zero warnings for `x86_64-pc-windows-msvc`, `aarch64-pc-windows-msvc`, `i686-pc-windows-msvc` and `x86_64-pc-windows-gnu`, in debug and release profiles.
- No third-party crates. Rust 1.88 or later. Each program carries a Windows version resource on the Microsoft Visual C++ toolchain (MSVC) target.
- Licensed under the Apache License, Version 2.0.

See [Platform Support](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Platform-Support) and [Building From Source](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Building-From-Source).

Tests:

- The extension log tests left a folder named `ptg-<name>-<pid>-<tick>` in the system temporary folder whenever an assertion failed. They also left it when a file in it was still held open as the test ended. Each folder is now held by a guard that removes it when the test ends, passed or failed, and retries while open files close. Folders left by earlier runs can be deleted by hand.

See [Testing, What the tests cover](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Testing#what-the-tests-cover).

[↑ Back to Contents](#contents)
