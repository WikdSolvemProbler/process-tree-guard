# Source Tree
<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

This page states what each folder and file under `src/` holds. It answers which file holds a subject before you open the source. [Architecture](Architecture.md) states the shape of the tree. [Dependency Graph](Dependency-Graph.md) gives the line count and the platform calls of each file.

## Contents

- [The root of `src/`](#the-root-of-src)
- [`src/auth`](#srcauth)
- [`src/auth/hello`](#srcauthhello)
- [`src/bin`](#srcbin)
- [`src/cli`](#srccli)
- [`src/cli_process`](#srccli_process)
- [`src/engine`](#srcengine)
- [`src/extend`](#srcextend)
- [`src/extend/log`](#srcextendlog)
- [`src/extend/serve`](#srcextendserve)
- [`src/extend/state`](#srcextendstate)
- [`src/hook`](#srchook)
- [`src/plugins`](#srcplugins)
- [`src/sys`](#srcsys)
- [`src/sys/windows`](#srcsyswindows)
- [`src/sys/linux`](#srcsyslinux)

## The root of `src/`

This folder holds the product source of the guard at version 1.0.0. The library, the programs and every mechanism live here. The proven backend is Windows. Windows programs are tested on Windows 11 and built for Windows 10 and later. The Linux components are opt-in through Cargo features, and macOS has no backend.

**Belongs here:** Production Rust modules, each with one subject, and the native C sources of the opt-in Linux components.

**Does not belong here:** Tests that drive the built programs. Those tests live in `tests/`.

The guard has four roles: full, deadline, gate and contain. The file `dispatch.rs` is the one place that knows all four roles. The file `src/main.rs` starts the full role, and `src/bin/` holds the start lines of the other programs. `ptg` is the short name of the full role.

| File | Subject |
|---|---|
| `lib.rs` | The public library surface, the role type, the exit codes (124 for a deadline, 125 for a guard error, 2 for a hook denial) and the statement of the seam criterion with its pure set. |
| `main.rs` | The start line of the full role, `process-tree-guard`. |
| `dispatch.rs` | Role dispatch: the choice of the behaviour a process performs, from its arguments or its own file name. |
| `cli.rs` | The command-line forms: `--timeout SECONDS ...`, automatic mode, `extend` and the contain role. |
| `cli_process.rs` | The policy of a process that owns its run: hardening, standard streams and console cleanup. |
| `engine.rs` | The engine: one command in a job object, a deadline, and the end of every process in the job. |
| `extend.rs` | Extendable runs: the channel, the holds, the deadline and the log. |
| `hook.rs` | The core hook mechanism: whether the command of a payload is exactly the guard envelope. |
| `plugins.rs` | `process-tree-guard hook VENDOR`: the selection of a vendor adapter and its answer. |
| `auth.rs` | The approval of the signed-in user for a hold cap above the default. |
| `base64.rs` | Standard Base64 and the encoded command text the guard accepts. |
| `deadline.rs` | The numeric policy for requested deadlines. |
| `diagnostics.rs` | Optional output that returning library calls own and only the command-line finalizer writes. |
| `timing.rs` | Opt-in self-measurement that does no input or output while a run is supervised. |

[Architecture](Architecture.md) states the platform axis and the integrations axis. [The Seam Criterion](The-Seam-Criterion.md) states the design of the `sys` folder.

[↑ Back to Contents](#contents)

## `src/auth`

This folder holds the parts of the approval module that stand as their own files. The parent file `src/auth.rs` holds the rest of the module. The module asks the signed-in user for approval at the start of a run whose hold cap is above the default of six hours. It refuses a run that another guard started, and it never asks on behalf of an agent.

**Belongs here:** The consent surfaces, the refusal reasons, the names, the secrets handling, the password budget and the verify step.

**Does not belong here:** Deadline rules. The engine owns the deadline. Approval only guards the cap.

| File | Subject |
|---|---|
| `console.rs` | The console approval prompt: the password asked on a console that is really there, its attempts and its bounded worker. |
| `desktop.rs` | The desktop approval prompt: the presence check for an interactive desktop, and the credential dialog used where Windows Hello is not available. |
| `message.rs` | The text of the prompt, with every character outside printable basic Latin written out so that a look-alike cannot disguise a command. A pure file. |
| `names.rs` | The domain and user names that a logon checks, and the names a token reports. |
| `password_budget.rs` | The charge for a password attempt, made before the attempt reaches Windows and kept after the process exits. Its tests, in `password_budget/tests.rs`, run from separate test processes. |
| `refusal.rs` | The reasons an approval is refused before anyone is asked, and the tests that detect a guard above the run. |
| `secrets.rs` | The wipe of a secret that the compiler may not drop, and the registry of where a live secret is. |
| `seam.rs` | The test seam: the prompt and verifier that a unit test substitutes. |
| `verify.rs` | The password check as a bounded background logon, so that a check that never answers cannot hold the run. |
| `tests.rs` | The module tests of this group. The tests sit with the module they test. |

The Windows Hello part of the module is the parent file `src/auth/hello.rs` and the folder `src/auth/hello`.

[↑ Back to Contents](#contents)

## `src/auth/hello`

This folder holds two parts of the Windows Hello approval. The parent file `src/auth/hello.rs` holds the rest of the Hello module. That part is the availability check and the request for the consent of the signed-in user, asked through the Windows Runtime.

**Belongs here:** The operation that asks for consent and reads the answer, and the pure text of the request.

**Does not belong here:** Approval policy. The auth group owns the policy around this operation.

| File | Subject |
|---|---|
| `operation.rs` | The Windows Runtime operation of a request for Windows Hello: the thread it is waited on, the loop that drives it, and the window that owns it. A request that is left open is cancelled before the process ends. |
| `text.rs` | The counted text of the request: the fixed words and the fields, with the length in 16-bit Unicode Transformation Format (UTF-16) units counted as the text is built. A pure file. |

[↑ Back to Contents](#contents)

## `src/bin`

This folder holds the start lines of the programs other than the full role. Each file is a thin start line. The full role starts at `src/main.rs`.

**Belongs here:** One small file for each program that is not the full role.

**Does not belong here:** Role logic. Logic lives in the library and in `dispatch.rs`.

| File | Program | Notes |
|---|---|---|
| `process-tree-guard-deadline.rs` | `process-tree-guard-deadline` | The deadline role: deadline runs, `extend` and automatic mode, with no hook mode. |
| `process-tree-guard-gate.rs` | `process-tree-guard-gate` | The gate role: the hook answer only. It never runs a command. |
| `process-tree-guard-contain.rs` | `process-tree-guard-contain` | The contain role: one command in a job of its own, as a child of an extendable run. |
| `ptg.rs` | `ptg` | The short name of the full role, so that `cargo install` installs it. |
| `process-tree-guard-linux-client.rs` | `process-tree-guard-client` | The opt-in Linux separate-service client. Built only with the `linux-separate-service` feature. The full command and `ptg` share this entry on that build. |
| `process-tree-guard-linux-root.rs` | `process-tree-guard-root` | The opt-in Linux separate-service executable that systemd runs. Built only with the `linux-separate-service` feature. |

The deadline, gate and contain files are Windows-only and refuse a separate-service Linux build with a compile error. [Linux Components](Linux-Components.md) describes the two Linux files.

[↑ Back to Contents](#contents)

## `src/cli`

This folder holds the parts of the command-line module that stand as their own files. The parent file `src/cli.rs` holds the rest of the module: the argument rules and the command forms.

**Belongs here:** The automatic-mode form and the help text of the command line.

**Does not belong here:** Argument rules that the parent module owns.

| File | Subject |
|---|---|
| `help.rs` | Every help text, and the one place that gives a role its text. The [Command Reference](Command-Reference.md) page is written from these texts. A pure file. |
| `auto.rs` | Automatic mode: the wrapper a host puts in front of every shell command, its default hard deadline of two hours and the environment variables that set it. |

[↑ Back to Contents](#contents)

## `src/cli_process`

This folder holds the parts of the process-owning policy that stand as their own files. The parent file `src/cli_process.rs` holds the rest of the module, including the console cleanup. The policy applies only to a program that owns its run. A library call that returns to its caller never enters it. Such a call never changes the access lists or the console attachment of its host.

**Belongs here:** The hardening steps and the standard-stream handling for a process-owning run.

**Does not belong here:** Process creation rules that the engine owns.

| File | Subject |
|---|---|
| `harden.rs` | Hardening: the deny-only access lists on the process and its threads, read and written with `GetKernelObjectSecurity` and `SetKernelObjectSecurity`. |
| `stdio.rs` | The standard handles and the console-mode probes. A process-owning run captures each handle once, before console cleanup can change the active console. |

The console cleanup in the parent file flushes queued console input only after the guard ended the tree or could not confirm cleanup. A command that exits by itself with the job proven empty gets no flush.

[↑ Back to Contents](#contents)

## `src/engine`

This folder holds the parts of the engine module that stand as their own files. The parent file `src/engine.rs` holds the rest of the engine. The engine runs the command in a job object, keeps the deadline and ends every process in the job.

**Belongs here:** The creation attributes, the environment block, the owner rule, the name resolution, the trace and the waits.

**Does not belong here:** Hook rules and extension rules. Each has its own module.

| File | Subject |
|---|---|
| `attributes.rs` | The creation attributes of a run: the attribute list that places the child in its job and limits the handles it inherits. |
| `environment.rs` | The environment block of the child: the environment of this process with one entry set, sorted as `CreateProcessW` takes it. It encodes operating system text through the Windows backend, so it is not in the pure set. |
| `owners.rs` | The owners a run watches: the parent and the ancestors, opened once, and the walk that finds the boundary above them. |
| `resolve.rs` | Finding the program to run: the `PATH` and `PATHEXT` search in the order the system search uses. A pure file. |
| `trace.rs` | The trace of a run: stage lines kept until the tree has ended and written afterward, never while the tree runs. A pure file. |
| `wait.rs` | The waits of a run: the plain and extendable deadline waits over the child and its owners, and the teardown wait. |
| `tests.rs` | The module tests of the engine. |

The criterion statement in `src/lib.rs` names the pure set.

[↑ Back to Contents](#contents)

## `src/extend`

This folder holds the parts of the extend module that stand as their own files. The parent file `src/extend.rs` holds the rest of the module. The extend mechanism grants holds that extend a run past its first deadline, under a cap. A run started with `--extendable` serves a private named pipe. A process in the job of the run can ask on it for a hold. [Extendable Runs](Extendable-Runs.md) teaches the hold concept end to end.

**Belongs here:** The client, the codec, the descriptor, the lease, the server, the serve loop and the published snapshot of one extendable run.

**Does not belong here:** The log form and the run state beyond the files below. Each has its own subfolder here.

| File | Subject |
|---|---|
| `client.rs` | The client of an extendable run: finding the channel, connecting, and exchanging one request and one reply. |
| `client/lease_exchange.rs` | Bounded native custody for one request and reply exchange. |
| `codec.rs` | The wire form of an exchange: the fixed-size request and reply messages. A pure file. |
| `descriptor.rs` | The security descriptor of the channel, built from the identifier of the current user. |
| `lease.rs` | A per-call lifetime byte and the retained read-only view of it that the server keeps. |
| `server.rs` | The extension server: the settings of a run, and the running channel with its pipes, threads and deadline. |
| `serve.rs` | Serving the channel: the pipe threads, their overlapped input and output, and the monitor that reports a job exit. |
| `snapshot.rs` | Published extension authority. The pipe ledger has one serialized writer, and the supervising thread reads a published snapshot without acquiring that ledger. |
| `log.rs` | The audit log of an extendable run: its sinks, their threads, and the file that is turned over at its limit. |
| `state.rs` | The state of a run: the processes it opened, the holds it granted and the rate limit it keeps. |
| `tests.rs` | The module tests of the extend mechanism. |

The subfolders hold the parts below.

- [`log`](#srcextendlog) holds the two pure parts of the log: the audit file and the line form.
- [`serve`](#srcextendserve) holds the decision side of the server.
- [`state`](#srcextendstate) holds the process record and the rate limit.

[↑ Back to Contents](#contents)

## `src/extend/log`

This folder holds the two pure parts of the extension log. The parent file `src/extend/log.rs` holds the rest of the log module.

**Belongs here:** The audit file form and the log line form.

**Does not belong here:** Grant decisions. The serve folder holds the decision side.

| File | Subject |
|---|---|
| `audit.rs` | The audit file: lines are appended, and the file is turned over to `PATH.1` when a line would take it past its limit. A pure file. |
| `format.rs` | One audit line: how a request, a grant and a refusal are written into the text of the log. A pure file. |

Each file states one form and decides nothing.

[↑ Back to Contents](#contents)

## `src/extend/serve`

This folder holds the decision part of the extension server. The parent file `src/extend/serve.rs` holds the rest of the serve module.

**Belongs here:** The one file that decides a hold request.

**Does not belong here:** Log forms and run state. Each has its own home in the extend group.

| File | Subject |
|---|---|
| `decide.rs` | Admission: the arrival of a connection, and the decision that answers its request. |

[↑ Back to Contents](#contents)

## `src/extend/state`

This folder holds two parts of the extension run state. The parent file `src/extend/state.rs` holds the rest of the state module.

**Belongs here:** The record of one process inside one extendable run, and the rate limit of the run.

**Does not belong here:** Grant decisions and log forms. Each has its own home in the extend group.

| File | Subject |
|---|---|
| `process.rs` | A process opened by handle: its image, its parent and the shell that encloses it. |
| `rate.rs` | The rate limit of a run: the share of requests that each process may make in a window. |

[↑ Back to Contents](#contents)

## `src/hook`

This folder holds the core hook mechanism. A hook run reads one payload, decides, and prints one answer. The parent file `src/hook.rs` holds the shared pieces: the payload size limit of 16 mebibytes (MiB) and the one output primitive.

**Belongs here:** The envelope check, the payload scanner, the JavaScript Object Notation (JSON) reader and the path rules.

**Does not belong here:** Vendor rules. One vendor is one adapter in `src/plugins/`.

| File | Subject |
|---|---|
| `envelope.rs` | The envelope check: whether a watched command string is exactly the envelope form of the guard, checked as it decodes. |
| `scanner.rs` | The streaming scanner: a payload is walked through one window, and its watched strings are decoded straight into their checkers. It never builds a second form of the payload. A pure file. |
| `json.rs` | The value tree of the parsed verdict, and the writer that the answers of the hook are built with. A pure file. |
| `paths.rs` | The paths of the hook: the program names and family, and the automatic copy and policy file that it looks for beside itself. |

[Hook Integrations](Hook-Integrations.md) states the vendor side of a hook run.

[↑ Back to Contents](#contents)

## `src/plugins`

This folder holds the adapters for the hook vendor families that need more than the shared check. An adapter speaks one vendor protocol to the core hook mechanism. The parent file `src/plugins.rs` selects the vendor. The vendors `pretooluse`, `cursor` and `cursor-context` are served from the shared verdict form without a file of their own.

**Belongs here:** One adapter file for each vendor family that rewrites, and the shared verdict form.

**Does not belong here:** The core hook mechanism. The mechanism lives in `src/hook/`.

| File | Subject |
|---|---|
| `antigravity.rs` | The antigravity vendor: rewriting a `run_command` call into the automatic wrapper, or denying it. |
| `powershell_auto.rs` | The powershell-auto vendor: rewriting a PowerShell tool call into the automatic wrapper, or denying it. |
| `verdict.rs` | The verdict family: the check-only vendors give one scan and one answer, in the shape of each vendor. |

The vendor string is exact. `process-tree-guard hook VENDOR` accepts `pretooluse` (the default), `cursor`, `cursor-context`, `antigravity`, `antigravity-context` and `powershell-auto`. The vendors `pretooluse` and `cursor` check and answer allow or deny. The vendors `antigravity` and `powershell-auto` rewrite a command into the automatic wrapper. The two context vendors print the installed policy and read no payload.

[Hook Integrations](Hook-Integrations.md) states the wiring side of each vendor.

[↑ Back to Contents](#contents)

## `src/sys`

This folder is the platform axis of the guard. It holds the backend selector and one folder for each operating system name. The proven backend at version 1.0.0 is Windows. The Linux components are opt-in through Cargo features and are not a default backend. macOS has no backend.

**Belongs here:** The selection module and one folder per backend or named place.

**Does not belong here:** Platform declarations outside a backend. A declaration outside its backend is a defect.

| Path | Subject |
|---|---|
| `mod.rs` | Selects the backend and declares nothing. On Windows it selects `windows.rs`. It exposes the opt-in ordinary Linux library only on x86-64 Linux with the `gnu` target environment and the `linux-ordinary-library` feature. Any other target without the opt-in separate-service build stops with the compile error `this build has no proven backend for its target; the proven backend at this version is Windows`. |
| `windows.rs` | The Windows backend module: every declaration for Windows. See [`src/sys/windows`](#srcsyswindows). |
| `windows` | The parts of the Windows backend that stand as their own files. |
| `linux` | The opt-in Linux components. They are not a default backend. See [`src/sys/linux`](#srcsyslinux). |
| `macos` | A named place. It holds a `README.md` and no code. [Platform Support](Platform-Support.md#named-places-and-revival-conditions) states its tier. |

[Platform Support](Platform-Support.md) states the tier of each backend and named place.

[↑ Back to Contents](#contents)

## `src/sys/windows`

This folder holds the parts of the Windows backend that stand as their own files. The backend module `src/sys/windows.rs` holds the declarations. These are the types, the constants, the `extern` blocks, the interface tables bound at run time from the system folder, and the small owned wrappers. Windows is the proven backend at this version. The programs are tested on Windows 11 and built for Windows 10 and later, on x86-64 and Arm64.

**Belongs here:** The random-number part, the text-encoding part and the test-only declarations of the Windows backend.

**Does not belong here:** Declarations for any other system. No other system has a backend at this version.

| File | Subject |
|---|---|
| `rng.rs` | The system random generator: `RtlGenRandom`, resolved from the system folder at first use and retained for the process. |
| `encoding.rs` | The encoding of Windows operating system text to UTF-16 units without replacing unpaired surrogates. |
| `test_api.rs` | Native functions that Windows test fixtures use. It is compiled only for tests. |

The linking of these programs stands in [Building From Source](Building-From-Source.md#the-c-runtime).

[↑ Back to Contents](#contents)

## `src/sys/linux`

This folder holds the opt-in Linux components: the ordinary library and the separate service. [Linux Components](Linux-Components.md) states the two components, their build and their evidence. The table lists the source layout.

| Path | Subject |
|---|---|
| `mod.rs` | One-shot admission and the types that join the parts below. |
| `client.rs`, `client_main.rs` | The original in-process caller and the standalone client entry. |
| `root_main.rs`, `entry.rs` | The dedicated installed service entry. It accepts only the `--service` role. |
| `request.rs`, `delegation.rs` | The private request record that carries the original owners, the deadline time, the arguments and the environment; and the delegation policy grammar. |
| `manager.rs`, `service_scope.rs`, `cgroup_authority.rs` | The bounded calls to the systemd manager, the held authority for one invocation, and the control group checks. |
| `supervisor.rs`, `terminal_controller.rs`, `child_reaper.rs`, `settlement.rs` | The one-shot supervisor, the terminal controller, the reaping of owned children and the settlement of an invocation. |
| `native_port.rs`, `native_activation.rs`, `native_arming.rs`, `arming_failure_controller.rs` | The native port, the activation of a run and the arming of its deadline timer. |
| `invocation.rs`, `invocation_capture.rs`, `invocation_native.rs` | The capture of the original invocation before any helper starts. |
| `*.c`, `*.h` in this folder | The native bridges: the entry timer, the arming, the payload bootstrap, the terminal and wait bridges, and the signal and owner-watch helpers. |
| `ordinary.rs` and [`ordinary`](https://github.com/WikdSolvemProbler/process-tree-guard/tree/main/src/sys/linux/ordinary) | The ordinary component: the Rust entry points, and the native caller, helper, enrollment, lease, request and lifecycle code in C. |
| [`deployment`](https://github.com/WikdSolvemProbler/process-tree-guard/blob/main/src/sys/linux/deployment/README.md) | The inactive deployment files of the separate service: the socket and service units and the polkit rule template. |

[↑ Back to Contents](#contents)
