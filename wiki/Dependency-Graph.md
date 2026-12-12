# process-tree-guard: module dependency graph
<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

This page is the map of the source tree of process-tree-guard version 1.0.0, as built for Windows. It lists each file under `src/` with its line count, the number of direct platform calls it makes, and the first sentence of its documentation. It then lists each module declaration, each reference from one module to another, and the platform calls of each file. The tables are generated from the source. Regenerate them after any file move or change of line count.

Scope. The tables cover the files of the Windows build. They leave out the opt-in Linux components under `src/sys/linux/` and their two program entry points, which a Windows build never compiles. [Platform Support](Platform-Support.md) states their tier.

Edges are mechanical. An edge is a `mod` declaration (parent to child), or a textual `crate::MODULE` reference in a file, where MODULE is one of the modules that `src/lib.rs` declares for production. A reference from a file to its own top-level module is not listed. References to types, constants and functions at the crate root are not module edges. A submodule file also glob-imports its parent with `use super::*;`, which is how it reaches the parent's re-exports. That channel is structural and is not an edge for each file. The platform module `sys` does not travel it: every production file imports the platform names that it uses from `crate::sys` explicitly, in its own text. The crate root, `src/lib.rs`, names its own modules bare, so for that file alone a declared module named as a path head (`MODULE::`) also counts as an edge.

Direct platform calls. For each production file, the count is the number of call sites of the functions declared in the `extern` blocks of `src/sys/windows.rs`, matched by name in the production text of the file, with its `#[cfg(test)]` items removed. A production file is a file under `src/` that is not under `src/sys/`, is not a `tests.rs` file, and is declared by at least one `mod` declaration that is not gated to test builds. A file that fails this definition shows `n/a` in that column. A production file whose count is not zero shows its `sys` edge in the cross-module table even where its own text names no `crate::sys` path, because its own header imports the names from `crate::sys`.

## Contents

- [Files](#files)
- [Module declarations (parent -> child)](#module-declarations-parent---child)
- [Cross-module references (file -> crate modules named)](#cross-module-references-file---crate-modules-named)
- [The sys fan-in](#the-sys-fan-in)

## Files

| File | Lines | Direct sys calls | First doc line |
|---|---|---|---|
| `src/auth/console.rs` | 323 | 9 | The console approval prompt: the password asked on a console that is really there, its attempts and its bounded worker. |
| `src/auth/desktop.rs` | 218 | 4 | The desktop approval prompt: presence on an interactive desktop, and the credential dialog on the secure desktop. |
| `src/auth/hello/operation.rs` | 292 | 4 | The Windows Runtime operation of a request for Windows Hello: the thread it is waited on, the loop that drives it, and the window that owns it. |
| `src/auth/hello/text.rs` | 125 | 0 | The counted text of the request for Windows Hello: the fixed words and the fields, with its length in UTF-16 units counted as it is built. |
| `src/auth/hello.rs` | 448 | 4 | Windows Hello approval: the consent of the signed-in user, asked through the Windows Runtime. |
| `src/auth/message.rs` | 220 | 0 | The approval prompt's text: how a command is shown without letting look-alike characters disguise it. |
| `src/auth/names.rs` | 88 | 2 | Account names for the approval: the domain and user a logon checks, and the names a token reports. |
| `src/auth/password_budget/tests.rs` | 329 | n/a | Exercise the native retry store from separate test processes. |
| `src/auth/password_budget.rs` | 292 | 6 | A password attempt is charged before it reaches Windows. The charge survives process exit, including an interrupted or unanswered verification. |
| `src/auth/refusal.rs` | 362 | 2 | Why an approval is refused before anyone is asked: the refusal reasons, and the tests that detect a guard above. |
| `src/auth/seam.rs` | 32 | n/a | The test seam of the approval: the prompt and verifier a unit test substitutes, and the answer it gives. |
| `src/auth/secrets.rs` | 210 | 1 | Secrets held by the approval: wiping the compiler may not drop, and the registry of where a live secret is. |
| `src/auth/tests.rs` | 2988 | n/a | n/a |
| `src/auth/verify.rs` | 205 | 1 | Checking a password: the bounded background logon, so a check that never answers cannot hold the run. |
| `src/auth.rs` | 447 | 8 | The exception above the cap: the approval of the signed-in user, at the start of a run. |
| `src/base64.rs` | 432 | 0 | Standard Base64 and the encoded command text the guard accepts. |
| `src/bin/process-tree-guard-contain.rs` | 13 | 0 | `process-tree-guard-contain`: the contain role. It runs one command in a job of its own as a child of an extendable run, and its `--timeout` is a request to that run. The engine is in the library crate. |
| `src/bin/process-tree-guard-deadline.rs` | 13 | 0 | `process-tree-guard-deadline`: the deadline role. It is `process-tree-guard` with `--timeout` (and `--extendable`), `extend` or automatic mode, and no hook mode. The engine is in the library crate. |
| `src/bin/process-tree-guard-gate.rs` | 13 | 0 | `process-tree-guard-gate`: the hook role. It takes the vendors and formats of `process-tree-guard hook VENDOR`, with its own envelope set, automatic copy and help handling. The engine is in the library crate. |
| `src/bin/ptg.rs` | 13 | 0 | `ptg`: the short name of the full role, the same program as `process-tree-guard`. |
| `src/cli/auto.rs` | 292 | 0 | Automatic mode: the wrapper a host puts in front of every shell command. |
| `src/cli/help.rs` | 30 | 0 | The command-line texts: every role's usage string, plus the one place a role is given its text. |
| `src/cli.rs` | 531 | 0 | The command line forms: `--timeout SECONDS ...`, automatic mode, `extend` and the contain role. |
| `src/cli_process/harden.rs` | 413 | 15 | Hardening a process-owning invocation: the deny-only access lists on its process and its threads. |
| `src/cli_process/stdio.rs` | 425 | 15 | Standard handles and console-mode probes for process-owning and returning calls. |
| `src/cli_process.rs` | 809 | 20 | Process-owning CLI policy. No supervision engine lives here. Returning APIs never enter this policy or modify their host's ACLs or console attachment. ProcessOwnership test scopes do not activate it. |
| `src/deadline.rs` | 34 | 0 | Numeric policy for requested deadlines. |
| `src/diagnostics.rs` | 772 | 6 | Returning APIs own optional output; only the explicit CLI finalizer writes it. |
| `src/dispatch.rs` | 159 | 0 | Role dispatch: the choice of which role behaviour a process performs, from its arguments or its own file name. |
| `src/engine/attributes.rs` | 97 | 7 | The creation attributes of a run: the attribute list that places the child in its job and limits the handles it inherits. |
| `src/engine/environment.rs` | 139 | 0 | The environment block a run's child is created with: this process's environment with one entry set, sorted as `CreateProcessW` takes it. |
| `src/engine/owners.rs` | 720 | 38 | The owners a run watches: the parent and ancestors, opened once, and the walk that finds the boundary above them. |
| `src/engine/resolve.rs` | 368 | 0 | Finding the program to run: the PATH and PATHEXT search, in the order the system search uses. |
| `src/engine/tests.rs` | 2305 | n/a | n/a |
| `src/engine/trace.rs` | 94 | 0 | The trace of a run: the stage lines kept until the tree has ended, and the run's sample of whether the trace is on. |
| `src/engine/wait.rs` | 999 | 28 | The waits of a run: the plain and extendable deadline waits over the child and its owners, and the teardown wait. |
| `src/engine.rs` | 770 | 18 | The engine: one command in a job object, a deadline, and the cleanup of every process in the job. |
| `src/extend/client/lease_exchange.rs` | 316 | 11 | Bounded native custody for one V1 or V2 extension exchange. |
| `src/extend/client.rs` | 258 | 5 | The client of an extendable run: finding its channel, connecting, and exchanging one request and one reply. |
| `src/extend/codec.rs` | 174 | 0 | The wire form of an extension exchange: the fixed-size request and reply messages of the channel. |
| `src/extend/descriptor.rs` | 242 | 15 | The channel's security descriptor: the current user's identifier, in the text form the pipe's access list is built from. |
| `src/extend/lease.rs` | 639 | 17 | A per-call lifetime byte and the server's retained read-only view. |
| `src/extend/log/audit.rs` | 284 | 0 | The audit file: lines are appended, and the file is turned over to `PATH.1` when a line would take it past its limit. |
| `src/extend/log/format.rs` | 285 | 0 | One audit line's form: how a request, a grant and a refusal are written into the log's text. |
| `src/extend/log.rs` | 718 | 3 | The audit log of an extendable run: its sinks, their threads, and the file that is turned over at its limit. |
| `src/extend/serve/decide.rs` | 419 | 3 | Admission: the arrival of a connection and the decision that answers its request. |
| `src/extend/serve.rs` | 659 | 28 | Serving the channel: the pipe threads, their overlapped I/O, and the monitor that reports a job exit. |
| `src/extend/server.rs` | 372 | 9 | The extension server: a run's settings, and the running channel with its pipes, threads and deadline. |
| `src/extend/snapshot.rs` | 411 | 0 | Published extension authority. The pipe ledger has one serialized writer. |
| `src/extend/state/process.rs` | 203 | 11 | A process opened by handle: its image, its parent, and the shell that encloses it. |
| `src/extend/state/rate.rs` | 255 | 0 | The rate limit of an extendable run: the share of requests each process is allowed in a window. |
| `src/extend/state.rs` | 1210 | 2 | The state of an extendable run: the processes it opened, the holds it granted, and the rate limit it keeps. |
| `src/extend/tests.rs` | 2541 | n/a | n/a |
| `src/extend.rs` | 370 | 2 | Extendable runs: the channel, the holds, the deadline and the log. |
| `src/hook/envelope.rs` | 1437 | 0 | The envelope check: whether a watched command string is exactly the guard's envelope form, checked as it decodes. |
| `src/hook/json.rs` | 283 | 0 | JSON in the hook: the value tree of the parsed verdict, and the writer the hook's answers are built with. |
| `src/hook/paths.rs` | 513 | 0 | The hook's own paths: the program's names and family, and the automatic copy and policy file it looks for beside itself. |
| `src/hook/scanner.rs` | 758 | 0 | The streaming scanner: a payload walked through one window, its watched strings decoded straight into their checkers. |
| `src/hook.rs` | 35 | 0 | The core hook mechanism: whether a hook payload's command is exactly the guard envelope. |
| `src/lib.rs` | 483 | 0 | Runs one command under a finite deadline and ends the whole process tree at the deadline. |
| `src/main.rs` | 13 | 0 | `process-tree-guard`: the full command. Every mode runs in this process, with no extra process hop. The engine is in the library crate. |
| `src/plugins/antigravity.rs` | 581 | 0 | The Antigravity vendor: rewriting a run_command call into the automatic wrapper, or denying it. |
| `src/plugins/powershell_auto.rs` | 338 | 0 | The powershell-auto vendor: rewriting a PowerShell tool call into the automatic wrapper, or denying it. |
| `src/plugins/verdict.rs` | 88 | 0 | The verdict family: the check-only hook vendors: one scan, one verdict, answered in each vendor's shape. |
| `src/plugins.rs` | 847 | 0 | `process-tree-guard hook VENDOR`: the command envelope check for agent shell tools. |
| `src/sys/mod.rs` | 14 | n/a | This module selects the backend; it declares nothing; a declaration found here is a defect by definition. |
| `src/sys/windows/encoding.rs` | 8 | n/a | n/a |
| `src/sys/windows/rng.rs` | 380 | n/a | The system random generator: `RtlGenRandom`, resolved from the system folder at first use and retained for the process. |
| `src/sys/windows/test_api.rs` | 32 | n/a | Native functions used only by Windows test fixtures. |
| `src/sys/windows.rs` | 1013 | n/a | The Windows declarations for the whole crate: types, constants and `extern` blocks; the API tables bound at run time from the system folder, so programs that can never ask carry no credential import; and the small owned wrappers and helpers: `Com`, `HString`, error conversion, `wide`, `image_name_units`. |
| `src/timing.rs` | 393 | 8 | Opt-in, source-pinned self-measurement. No I/O or workers during supervision. |

Total: 32592 lines in 71 files.

These files are test code, not production, because each is declared only under `#[cfg(test)]`:

- `src/auth/seam.rs`, declared only under `#[cfg(test)]` in `src/auth.rs`
- `src/auth/tests.rs`, declared only under `#[cfg(test)]` in `src/auth.rs`
- `src/auth/password_budget/tests.rs`, declared only under `#[cfg(test)]` in `src/auth/password_budget.rs`
- `src/engine/tests.rs`, declared only under `#[cfg(test)]` in `src/engine.rs`
- `src/extend/tests.rs`, declared only under `#[cfg(test)]` in `src/extend.rs`
- `src/sys/windows/test_api.rs`, declared only under `#[cfg(test)]` in `src/sys/windows.rs`

[↑ Back to Contents](#contents)

## Module declarations (parent -> child)

- `src/auth.rs` declares `console`
- `src/auth.rs` declares `desktop`
- `src/auth.rs` declares `hello`
- `src/auth.rs` declares `message`
- `src/auth.rs` declares `names`
- `src/auth.rs` declares `password_budget`
- `src/auth.rs` declares `refusal`
- `src/auth.rs` declares `seam` (test code only)
- `src/auth.rs` declares `secrets`
- `src/auth.rs` declares `tests` (test code only)
- `src/auth.rs` declares `verify`
- `src/auth/hello.rs` declares `operation`
- `src/auth/hello.rs` declares `text`
- `src/auth/password_budget.rs` declares `process_tests` (test code only)
- `src/cli.rs` declares `auto`
- `src/cli.rs` declares `help`
- `src/cli_process.rs` declares `harden`
- `src/cli_process.rs` declares `stdio`
- `src/engine.rs` declares `attributes`
- `src/engine.rs` declares `environment`
- `src/engine.rs` declares `owners`
- `src/engine.rs` declares `resolve`
- `src/engine.rs` declares `tests` (test code only)
- `src/engine.rs` declares `trace`
- `src/engine.rs` declares `wait`
- `src/extend.rs` declares `client`
- `src/extend.rs` declares `codec`
- `src/extend.rs` declares `descriptor`
- `src/extend.rs` declares `lease`
- `src/extend.rs` declares `log`
- `src/extend.rs` declares `serve`
- `src/extend.rs` declares `server`
- `src/extend.rs` declares `snapshot`
- `src/extend.rs` declares `state`
- `src/extend.rs` declares `tests` (test code only)
- `src/extend/client.rs` declares `lease_exchange`
- `src/extend/log.rs` declares `audit`
- `src/extend/log.rs` declares `format`
- `src/extend/serve.rs` declares `decide`
- `src/extend/state.rs` declares `process`
- `src/extend/state.rs` declares `rate`
- `src/hook.rs` declares `envelope`
- `src/hook.rs` declares `json`
- `src/hook.rs` declares `paths`
- `src/hook.rs` declares `scanner`
- `src/lib.rs` declares `auth`
- `src/lib.rs` declares `base64`
- `src/lib.rs` declares `cli`
- `src/lib.rs` declares `cli_process`
- `src/lib.rs` declares `deadline`
- `src/lib.rs` declares `diagnostics`
- `src/lib.rs` declares `dispatch`
- `src/lib.rs` declares `engine`
- `src/lib.rs` declares `extend`
- `src/lib.rs` declares `hook`
- `src/lib.rs` declares `plugins`
- `src/lib.rs` declares `quiet_command` (test code only)
- `src/lib.rs` declares `sys`
- `src/lib.rs` declares `timing`
- `src/plugins.rs` declares `antigravity`
- `src/plugins.rs` declares `powershell_auto`
- `src/plugins.rs` declares `verdict`
- `src/sys/mod.rs` declares `ordinary_linux` (the opt-in Linux ordinary library, built only on a Linux host with its feature)
- `src/sys/mod.rs` declares `windows`
- `src/sys/windows.rs` declares `encoding`
- `src/sys/windows.rs` declares `rng`
- `src/sys/windows.rs` declares `test_api` (test code only)

[↑ Back to Contents](#contents)

## Cross-module references (file -> crate modules named)

- `src/auth/console.rs` -> `cli_process`, `sys`
- `src/auth/desktop.rs` -> `sys`
- `src/auth/hello/operation.rs` -> `cli_process`, `sys`
- `src/auth/hello.rs` -> `sys`
- `src/auth/names.rs` -> `sys`
- `src/auth/password_budget/tests.rs` -> `extend`, `sys`
- `src/auth/password_budget.rs` -> `sys`
- `src/auth/refusal.rs` -> `sys`
- `src/auth/secrets.rs` -> `sys`
- `src/auth/tests.rs` -> `engine`, `extend`, `sys`
- `src/auth/verify.rs` -> `cli_process`, `sys`
- `src/auth.rs` -> `engine`, `extend`, `sys`
- `src/cli/auto.rs` -> `base64`, `cli_process`, `engine`
- `src/cli/help.rs` -> `diagnostics`
- `src/cli.rs` -> `auth`, `base64`, `cli_process`, `deadline`, `engine`, `extend`
- `src/cli_process/harden.rs` -> `sys`
- `src/cli_process/stdio.rs` -> `sys`
- `src/cli_process.rs` -> `diagnostics`, `engine`, `sys`
- `src/diagnostics.rs` -> `cli_process`, `engine`, `sys`
- `src/dispatch.rs` -> `sys`
- `src/engine/attributes.rs` -> `sys`
- `src/engine/environment.rs` -> `sys`
- `src/engine/owners.rs` -> `sys`
- `src/engine/resolve.rs` -> `cli_process`
- `src/engine/tests.rs` -> `diagnostics`, `extend`, `sys`
- `src/engine/trace.rs` -> `cli_process`
- `src/engine/wait.rs` -> `diagnostics`, `extend`, `sys`
- `src/engine.rs` -> `auth`, `cli_process`, `extend`, `sys`, `timing`
- `src/extend/client/lease_exchange.rs` -> `engine`, `sys`
- `src/extend/client.rs` -> `cli_process`, `sys`
- `src/extend/descriptor.rs` -> `sys`
- `src/extend/lease.rs` -> `sys`
- `src/extend/log.rs` -> `cli_process`, `sys`
- `src/extend/serve/decide.rs` -> `sys`
- `src/extend/serve.rs` -> `cli_process`, `engine`, `sys`
- `src/extend/server.rs` -> `cli_process`, `engine`, `sys`
- `src/extend/snapshot.rs` -> `engine`, `sys`
- `src/extend/state/process.rs` -> `sys`
- `src/extend/state.rs` -> `engine`, `sys`
- `src/extend/tests.rs` -> `engine`, `sys`
- `src/extend.rs` -> `auth`, `engine`, `sys`
- `src/hook/envelope.rs` -> `base64`
- `src/hook/paths.rs` -> `cli_process`, `sys`
- `src/hook.rs` -> `cli_process`
- `src/lib.rs` -> `base64`, `cli`, `cli_process`, `deadline`, `diagnostics`, `dispatch`, `engine`, `extend`, `plugins`, `sys`
- `src/plugins/antigravity.rs` -> `base64`, `cli_process`
- `src/plugins/powershell_auto.rs` -> `base64`, `cli_process`
- `src/plugins/verdict.rs` -> `cli_process`, `hook`
- `src/plugins.rs` -> `base64`, `cli`, `cli_process`, `diagnostics`, `hook`
- `src/timing.rs` -> `diagnostics`, `engine`, `sys`

[↑ Back to Contents](#contents)

## The sys fan-in

302 direct sys call sites in 30 production files:

- `src/auth.rs` -> 8 direct sys call sites
- `src/auth/console.rs` -> 9 direct sys call sites
- `src/auth/desktop.rs` -> 4 direct sys call sites
- `src/auth/hello.rs` -> 4 direct sys call sites
- `src/auth/hello/operation.rs` -> 4 direct sys call sites
- `src/auth/names.rs` -> 2 direct sys call sites
- `src/auth/password_budget.rs` -> 6 direct sys call sites
- `src/auth/refusal.rs` -> 2 direct sys call sites
- `src/auth/secrets.rs` -> 1 direct sys call sites
- `src/auth/verify.rs` -> 1 direct sys call sites
- `src/cli_process.rs` -> 20 direct sys call sites
- `src/cli_process/harden.rs` -> 15 direct sys call sites
- `src/cli_process/stdio.rs` -> 15 direct sys call sites
- `src/diagnostics.rs` -> 6 direct sys call sites
- `src/engine.rs` -> 18 direct sys call sites
- `src/engine/attributes.rs` -> 7 direct sys call sites
- `src/engine/owners.rs` -> 38 direct sys call sites
- `src/engine/wait.rs` -> 28 direct sys call sites
- `src/extend.rs` -> 2 direct sys call sites
- `src/extend/client.rs` -> 5 direct sys call sites
- `src/extend/client/lease_exchange.rs` -> 11 direct sys call sites
- `src/extend/descriptor.rs` -> 15 direct sys call sites
- `src/extend/lease.rs` -> 17 direct sys call sites
- `src/extend/log.rs` -> 3 direct sys call sites
- `src/extend/serve.rs` -> 28 direct sys call sites
- `src/extend/serve/decide.rs` -> 3 direct sys call sites
- `src/extend/server.rs` -> 9 direct sys call sites
- `src/extend/state.rs` -> 2 direct sys call sites
- `src/extend/state/process.rs` -> 11 direct sys call sites
- `src/timing.rs` -> 8 direct sys call sites

[↑ Back to Contents](#contents)
