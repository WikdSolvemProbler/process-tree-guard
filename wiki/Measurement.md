# Measurement
<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

This page answers what each run of process-tree-guard costs in counted calls. It counts from the source of version 1.0.0. It also records how the faster streaming forms of the hook scanner are held equal to their reference forms. Section 2 counts operations. Section 3 inventories the equivalence evidence. The section numbers 1 to 6 are fixed, because source comments cite them.

The tools in [tests/benchmark](https://github.com/WikdSolvemProbler/process-tree-guard/blob/main/tests/benchmark/README.md) produce the measured Windows command latency, cleanup, memory and processor use. The page [Benchmark](Benchmark.md) describes them, and [SPEC_Benchmark.md](https://github.com/WikdSolvemProbler/process-tree-guard/blob/main/SPEC_Benchmark.md) specifies them. This page records no measured figure. Speed in this set is a distance above a floor, not a race claim.

## Contents

- [1. The method](#1-the-method)
- [2. The census](#2-the-census)
- [3. The differential-proof inventory](#3-the-differential-proof-inventory)
- [4. Evidence tiers, and what is not measured](#4-evidence-tiers-and-what-is-not-measured)
- [5. The claims discipline](#5-the-claims-discipline)
- [6. Verification of this page](#6-verification-of-this-page)

## 1. The method

The census counts native calls, heap allocations that scale with input or environment size, threads created and processes spawned. The benchmark measures elapsed time independently. Each benchmark session identifies the executables, workload, launch context and observation endpoints.

The yardstick is a shape, not a figure. On the ordinary route it is a small constant number of operations, with nothing standing between calls and no spawn but the command itself.

The floor is the cost of a spawn-and-die guard with no added work. Measure the guard as a distance above that floor. A path that adds no call above the floor is at the floor. A path that adds a call states that call by name and by count.

Each principal path stands in its own context. The hook allow path streams the payload and counts its scan work. The run path counts its creation, wait and teardown work. The extendable path counts the start of its extension.

What a count is, and what it is not:

- A count is a source-verifiable fact. The calls, allocations, threads and spawns of a path are in its code. A reader can recount them.
- A count is not a time. What one native call, one allocation or one spawn costs on Windows is a price. Counting measures no price. Per-operation prices and attribution of startup costs require their own measurements.
- A count therefore settles "what does each path cost, counted". It does not settle "who is faster". Only a completed benchmark session settles that. No speed verdict in this tree rests on a count.

The census counts named native calls one by one, with the function each was counted from. They are the `extern` calls declared in `src/sys/windows.rs`. Ordinary runs import their security and registry calls through the application programming interface (API) set contracts `api-ms-win-security-base-l1-1-0`, `api-ms-win-core-processthreads-l1-1-0` and `api-ms-win-core-registry-l1-1-0`. The few calls that remain in `advapi32.dll` are made only outside an ordinary run. That library is delay-loaded, so it is mapped only when one of them runs. Self-hardening reads and writes descriptors with `GetKernelObjectSecurity` and `SetKernelObjectSecurity`, which are counted below.

Standard-library operations that reach the operating system are listed separately as standard operations. Examples are a file probe, an environment read and a file write through `std::fs`. They are not folded into the native tally. Folding them in would price a standard call as if its cost were known to equal one declared call. The count refuses to make that assumption.

Allocations are counted only where they scale with one of these:

- the number of arguments;
- the length of `PATH`;
- the size of the environment;
- the membership of the job;
- the size of a payload or a line.

A fixed small allocation that every call of a path pays alike is named where it occurs. It is not the subject of the census.

[↑ Back to Contents](#contents)

## 2. The census

Three principal paths are counted, each on its ordinary route. "Ordinary" is defined per path. Every place where the count depends on an input says so and gives the dependence instead of a constant.

### 2.1 The hook verdict path

The route has these steps:

- `diagnostics::cli_exit` calls `cli_process::enter`.
- The entry dispatches to `plugins::main` for a verdict vendor (`pretooluse` or `cursor`).
- `plugins::verdict::check` calls `hook::scan_verdict`, which streams the payload from standard input.
- One decision line is written with `cli_process::write_stdout_line`.

Ordinary route, as counted:

- the allow decision;
- the payload arrives on a pipe or file (standard input is not a console, so it is read through its raw handle);
- standard output is not a console;
- the payload is `L` bytes with `0 < L <= 16384`;
- the decision line fits the 512-byte stack line of the writer.

Named native calls:

| Step (source) | Calls | Count |
|---|---|---|
| Hardening (`cli_process::enter` → `harden_self` → `deny_acl`, for the process object and the thread object) | `GetCurrentProcess` 1, `GetCurrentThread` 1, `GetKernelObjectSecurity` 2, `GetSecurityDescriptorDacl` 2, `SetKernelObjectSecurity` 2 | 8 |
| Console probes of the standard handles (`cli_process::probed_handle`, once per handle per invocation: each handle is probed at its own first use and kept in its own slot) | `GetStdHandle` 2, `GetConsoleMode` 2 (standard input and standard output; standard error is not used on this route) | 4 |
| The executable's own spelling (`hook::paths::stack_self_path`, resolved on first demand by `hook::LazyPaths`) | `GetModuleFileNameW` 1 | 1 |
| Standard input handle (`cli_process::standard_input`; the handle and the console verdict are the ones its slot cached, so neither a second fetch nor a second probe) | none | 0 |
| Payload reads (`hook::scanner::Scanner` over the raw standard input) | `ReadFile` per window fill | 2 at this size (see below) |
| The decision line (`cli_process::write_stdout_line`, byte form; its handle is the cached one above) | `WriteFile` 1 | 1 |
| Process exit (`diagnostics::cli_exit`) | `GetCurrentProcess` 1, `TerminateProcess` 1 (the guard itself) | 2 |
| **Total, allow** | | **18** |

Threads created: 0. Processes spawned: 0.

The deny decision writes a second line, the reason, on standard error. It builds its text first. It adds `WriteFile` 1 more. It also pays the own probe of the standard-error handle (`GetStdHandle` 1, `GetConsoleMode` 1). The total for the deny decision is 21.

The deny decision adds two more allocations: the formatted reason and the answer buffer. The policy path that the reason names is spelled from the two folder splits of the executable inside that format. It is not built as a string of its own first.

Standard operations, not in the tally: one or two standard environment reads, paid once per process and cached for the process. The trace name is read new-first as `PROCESS_TREE_GUARD_TRACE`, falling back to `PROCESS_GUARD_TRACE`. `trace_enabled_live` reads it behind the `trace("start")` call of the entry. It is held in its `OnceLock` slot thereafter. It takes one probe when the new name is set and two when it is not.

This is a once-per-process cached read, not a per-call count. No per-call total above moves for it.

Dependences on this path:

- Payload reads: the scanner holds a 16 kibibyte (KiB) window (`hook::Scanner`) and fills it with one `ReadFile` per fill. A payload of `L > 0` bytes takes the fills that carry it plus one final fill that reports the end of the input. That is `ceil(L / 16384) + 1` reads when every read returns all it was asked for. A pipe that returns short reads adds a fill per short return. The payload cap is 16 mebibytes (MiB) (`hook::MAX_INPUT`). The count above is the one-window case.
- The scan itself allocates nothing on the heap. The window is stack storage. The envelope checker (`hook::EnvelopeCheck`, with its `TimeoutCheck` and `PayloadCheck`) keeps only counters and cursors, in stack storage, borrowed from the spelling of the executable. No value tree of the payload is built.
- Hardening: the storage of the access list (`cli_process::AclOut`) is stack storage when the built list fits 1,024 bytes. Otherwise it is one heap allocation. Which of the two occurs depends on the size of the access list that the process already has.
- Hardening: the descriptor that list is read from is stack storage as well when it fits 1,024 bytes. A larger one is read a second time into one heap allocation (`GetKernelObjectSecurity` 1 more for that object).
- Arguments. The argument iterator materialises one `OsString` per argument it yields. This route consumes the vendor argument and, for the full command, the `hook` token before it. Nothing else on the route scales with the argument count.
- Long lines. A decision line longer than 512 bytes takes the allocating form of the writer: one formatted string, and on a console one `Vec<u16>`. A write that the stream accepts only in part is looped, one `WriteFile` or `WriteConsoleW` per part.
- Console input. A console standard input is read through the standard console path instead of `ReadFile`. That route is not the one counted here.

### 2.2 The plain run path

The route is `cli::run_args` → `engine::run_job_core` with no extension settings. The run takes these steps:

- The executable is resolved.
- A job is created.
- The child is created suspended inside the job by the creation attribute list, and then resumed.
- The guard waits on the child with its owner.
- The job is proved empty at teardown.

Ordinary route, as counted:

- the command is named without a path, so `engine::which` searches for it;
- the child is a distinct process for each of the three standard handles, all present;
- a console is attached;
- the child exits by itself during the first plain wait pass, leaving no other process in the job, so no console call follows teardown;
- the timing instrumentation is off. Neither the trace with a timing nonce nor the trace alone changes any count below, except as noted in section 4. The trace is `PROCESS_TREE_GUARD_TRACE`, falling back to `PROCESS_GUARD_TRACE`.

Named native calls:

| Step (source) | Calls | Count |
|---|---|---|
| Entry hardening (`diagnostics::cli_exit` → `cli_process::enter` → `harden_self` → `deny_acl`, for the process object and the thread object; the same row section 2.1 counts for the hook route) | `GetCurrentProcess` 1, `GetCurrentThread` 1, `GetKernelObjectSecurity` 2, `GetSecurityDescriptorDacl` 2, `SetKernelObjectSecurity` 2 | 8 |
| Automatic-name check (`dispatch::entry_full` / `dispatch::entry_deadline` → `auto_by_name`, the stack form; the contain and gate entries make no such check) | `GetModuleFileNameW` 1 | 1 |
| Job setup (`engine::run_job_core`) | `CreateJobObjectW` 1, `SetInformationJobObject` 1 | 2 |
| Standard handles (the handle loop in `run_job_core`. A process-owning invocation captures each raw handle once. It reads the console mode of standard output and standard error before cleanup. Passing stdin through needs only its handle. Only returning library calls duplicate the handles.) | `GetStdHandle` 3, `GetConsoleMode` 2 (standard output and standard error), `SetHandleInformation` 3 (one per distinct handle) | 8 |
| Owner, the parent only (`engine::watched_owner_handles` and `engine::parent_process_id_on` in `src/engine/owners.rs`; the one pseudo-handle fetch serves both the creation-time read of this process and the parent query through it) | `GetCurrentProcess` 1, `GetProcessTimes` 2, `NtQueryInformationProcess` 1, `OpenProcess` 1 | 5 |
| Console probe (`cli_process::Console::probe`) | `CreateFileW` 1 (the `CONIN$` device opens; 2 when `CONIN$` fails: whether `CONOUT$` then opens, so the probe succeeds with input missing, or neither console device opens) | 1 |
| Creation attributes (`engine::JobAttributeList::new`, stack storage) | `InitializeProcThreadAttributeList` 1, `UpdateProcThreadAttribute` 2 (the job list and the handle list) | 3 |
| Deadline anchor (`engine::fixed_deadline`) | `GetTickCount64` 1 | 1 |
| Spawn (`run_job_core`) | `CreateProcessW` 1 | 1 |
| Pre-resume check (`engine::poll_before_resume` and the deadline read in `fixed_pre_resume_with`, `src/engine/wait.rs`) | `WaitForMultipleObjects` 1, `GetTickCount64` 1 | 2 |
| Resume (`run_job_core`) | `ResumeThread` 1 | 1 |
| Wait, first plain pass, the child exits in it (`engine::wait_with_deadline_observed`) | `GetSystemTimeAsFileTime` 1, `GetTickCount64` 1, `CreateWaitableTimerExW` 1, `SetWaitableTimer` 1, `WaitForMultipleObjects` 1, `CloseHandle` 1 (the timer) | 6 |
| Exit code (`run_job_core`) | `GetExitCodeProcess` 1 | 1 |
| Teardown, the job already empty (`engine::terminate_and_wait` → `active_processes`) | `QueryInformationJobObject` 1 | 1 |
| Process exit (`diagnostics::cli_exit`) | `GetCurrentProcess` 1, `TerminateProcess` 1 (the guard itself) | 2 |
| **Total, fixed core** | | **43** |

The subtotal from job setup to process exit is 34. The total above is the entry-to-exit count, on the same boundary that section 2.1 uses for the hook route. That route counts its entry hardening and its process exit.

A contain-role run makes no automatic-name check at its entry. It totals 42 on this boundary for its run core. A contain run cannot start at all without its mandatory enclosing-run request, which the core above does not include. Before the job is set up, it pays the client exchange with that run. Section 2.3 names that exchange and does not count it. So no entry-to-exit total is given for a contain run.

A plain run started inside an extendable run pays the same request the same way. The ordinary route counted above is a top-level run, which pays none of it. Its channel probe finds no channel and makes no pipe call.

Threads created by the guard: 0. Processes spawned: 1 (the command).

Resolution is not in the native tally, because `engine::which` (`src/engine/resolve.rs`) makes no `sys.rs` call. What it costs:

- Filesystem probes: one `std::path::Path::is_file` probe per candidate until the first hit. The candidates per folder are 1 when the name already carries an extension from `PATHEXT`. Otherwise there is one per `PATHEXT` entry (`E` entries; four in the default list the code falls back to). The folders are the current folder (unless `NoDefaultCurrentDirectoryInExePath` is set) and then the `D` folders of `PATH`, in order. So the probe count `P` satisfies `1 <= P <= (D + 1) * E`, set by the position of the hit. On a process-owning invocation both parsed lists are read once and cached for the process.
- Allocations: the `PATHEXT` text takes one string and one vector of its entry ranges. The search folders take one `PathBuf` per `PATH` entry, `D` of them. One candidate `PathBuf` is reused for every probe. One result string holds the hit.

Standard operations, not in the tally: five standard environment reads, or six when the trace name is read at its fallback spelling. Each is paid once per process and cached for the process.

- The trace name, read new-first as `PROCESS_TREE_GUARD_TRACE`, falling back to `PROCESS_GUARD_TRACE`. `trace_enabled_live` reads it behind the `trace("start")` call of the entry, and it is held in its `OnceLock` slot.
- `PROCESS_TREE_GUARD_CHANNEL`, which the `register_start` channel probe reads through the `OnceLock` cache of the channel name in `extend::client`.
- The three reads of the resolver: `PATHEXT`, `PATH` and `NoDefaultCurrentDirectoryInExePath`. On a process-owning invocation each is read once and held in the `OnceLock` caches of the resolver. `PATHEXT` is held in its parsed list. `PATH` and `NoDefaultCurrentDirectoryInExePath` are held together in its search directories. A returning library call reads them live per call.

These are once-per-process cached reads, not per-call counts. No per-call total above moves for them.

Dependences on this path:

- Wait passes. The tally includes the first blocking pass, with a positive remaining deadline, and the timer close when that wait ends. Every such pass uses the suspend-inclusive timer, including the first. Its creation costs `CreateWaitableTimerExW` 1 on the ordinary high-resolution route. It costs one additional call if creation must fall back to the ordinary timer. The timer is closed once with `CloseHandle`.
- Cost and caps of a pass: each pass costs `GetSystemTimeAsFileTime` 1, `GetTickCount64` 1, `SetWaitableTimer` 1 and `WaitForMultipleObjects` 1. The first three fixed passes are capped at 250 ms each. Later fixed passes are capped at 10,000 ms. Every pass is also bounded by the time remaining. An already-expired deadline instead takes the final zero-time child and owner poll. It creates and arms no timer.
- Meaning of the counts. These are named-call counts, not a latency or central processing unit (CPU) cost measurement.
- Teardown with the job not empty. When `active_processes` does not report zero, `terminate_and_wait` adds these calls:
  - one `QueryInformationJobObject` for the member list, repeated only while the list outgrows the scratch buffer;
  - one `OpenProcess` per member (`M` members);
  - `TerminateJobObject` 1;
  - one `WaitForMultipleObjects` per window of at most 64 members;
  - one `CloseHandle` per member;
  - the polls of the empty wait: one `QueryInformationJobObject` per poll, with `Sleep` 10 ms between polls.

  All of them fall inside the one 5,000 ms teardown budget.
- Teardown after an incomplete list. A command may exit by itself while the list counts more assigned processes than it names. The list is then first read again for at most 250 ms (`INCOMPLETE_LIST_SETTLE_MS`), before any termination. It is accepted only when the Job accounting then reports no active process, or when a complete list names exactly the active count. Otherwise cleanup is unconfirmed and the run exits with 125. A run the guard ends is terminated at once, without that wait.
- Wait for a child at teardown. A child not already known to have exited is then waited on once (`WaitForSingleObject`) with what is left of that budget.
- The console finish. The ordinary route counted above makes no console call after teardown. A command that exits by itself, leaving its Job proven empty without any termination, skips `Console::finish`.
- The console finish after an ended run. Two kinds of run add its fixed part and at least one walk level. One is a run the guard ended (deadline, owner exit, or survivors terminated at teardown). The other is a run whose cleanup the guard could not confirm. The fixed part is `GetSystemWindowsDirectoryW` 1 and, for an attached console, `FlushConsoleInputBuffer` 1, `GetConsoleProcessList` 1 and `FreeConsole` 1. The walk level is `QueryFullProcessImageNameW` 1.
- The console finish walk. After its fixed part, `Console::finish` walks the owners from the first owner up, at most 64 levels. The finish builds no expected-path strings. Its boundary test is the in-place segment comparison of the engine (`engine::ends_the_walk`) over the one Windows folder string the finish queried. The first level examined is counted in the tally above. Each further level examined costs `QueryFullProcessImageNameW` 1 (its image path).
- Cost of a level: each level that is not a system boundary adds `GetProcessId` 1, `NtQueryInformationProcess` 1 and `OpenProcess` 1. When attaching to the console of that level succeeds, it adds `AttachConsole` 1 and the flush it drives. The flush is `CreateFileW` 1, `FlushConsoleInputBuffer` 1, `CloseHandle` 1, `GetConsoleProcessList` 1 and `FreeConsole` 1. Creation times are read once per retained handle. That is `levels + 1` `GetProcessTimes` over the whole walk, because the time of each parent is carried to the next level. Each superseded parent handle is closed once, the last one at the end.
- Scaling of the walk. The cost of the walk scales with the number of ancestors above the process that launched the guard, up to its 64-level bound.
- The owner fallback. The tally takes `NtQueryInformationProcess` succeeding. When it does not, `parent_process_id_by_snapshot` enumerates the processes of the system instead. It makes `GetCurrentProcessId` 1 (the identifier it scans the snapshot for), `CreateToolhelp32Snapshot` 1, `Process32FirstW` 1, `Process32NextW` once per process on the system, and `CloseHandle` 1. This cost scales with the process count of the system. The ordinary run does not take this route.
- Allocations that scale:
  - one string per command-line argument (the argument vector and the child vector);
  - the resolution allocations above;
  - the wide application and command lines: stack storage up to 260 and 1,024 16-bit Unicode Transformation Format (UTF-16) units respectively, and one heap vector each past those lengths;
  - in the console finish, one image string per level walked, and the flushed-process list, which grows with the process list of the console;
  - the handle lists of the run: inline up to 16 entries, and one vector past that;
  - the environment block of an extendable run. It is the one scaling allocation that the plain route does not pay, because the plain route builds none.
- Folder storage in the console finish. The finish allocates no folder storage. The folder units it compares against are stack-held on both routes into it. They are queried into its own buffer, or encoded from the handed-in string into stack storage. They spill to a heap vector only for a handed-in string past 512 units, which no route in this tree builds.

### 2.3 The extendable run path

The route is `cli::run_args` → `engine::run_job_with` → `engine::run_job_core`. Its extension starter is `Extension::start` (`src/extend/server.rs`). The run otherwise follows the plain path, with three differences:

- no fixed deadline anchor is read before creation, because the deadline is the holds';
- the environment of the child carries the channel name;
- the wait is the extendable wait (`engine::wait_extendable`).

This section counts the start of the extension and nothing else. Four parts are named at the end of the section with the functions that hold them. They are the passes of the supervisor, one grant, the retirement of the hold of a returning call, and the shutdown. No count is given for them.

Ordinary route, as counted:

- the cap is at or below the default, so no approval is asked;
- an `--extension-log` file is given and opens as a regular file;
- the run is not enclosed in another run.

Two start forms exist. `Extension::start` chooses between them by whether the process is a process-owning command-line interface (CLI) (`cli_process::process_owning_cli`).

| | Returning library call (lazy form) | Process-owning CLI |
|---|---|---|
| Serve threads started in `Extension::start` | 1, for the first pipe instance; the first connection a serve thread takes starts the thread of the next instance (`spawn_next`), up to the 4 instances (`INSTANCES` in `src/extend.rs`) | 4, one for each pipe instance |
| Job monitor (`extension-monitor`, `watch_job`) | 1 | 1 |
| Worker for due notices (`extension-accounting`, `active_notices`) | 1 | 1 |
| Audit writers | Each sink's thread starts with its first queued line (`Sink::ensure_started`) | Started before the command is created (`Log::prepare_workers`): one for standard error, and one for the audit file when a file is given |
| Hardening of each started thread (`cli_process::harden_worker`) | None: the call hardens a thread only in a process-owning CLI | `GetKernelObjectSecurity` 1, `GetSecurityDescriptorDacl` 1 and `SetKernelObjectSecurity` 1 for each thread |

Every thread that `Extension::start` starts is held at a start gate. The gate is a Rust channel, not a native event, so the gates make no native call.

The named native calls of `Extension::start`, in the order it makes them:

| Step (source) | Calls | Count |
|---|---|---|
| The log path check (`open_log` → `check_log_path` → `require_disk_file` in `src/extend/log.rs`) | `GetFileType` 1, on the handle that the check opened | 1 |
| The channel name (`channel_name` → `sys::secure_random_16`, first use in the process) | `LoadLibraryExW` 1, `GetProcAddress` 1, `GetModuleHandleExW` 1, and the generator call itself (`SystemFunction036`) 1 | 4 |
| The deadline base (`Extension::start` → `tick`) | `GetTickCount64` 1 | 1 |
| The wake and stop events (`create_events_with`) | `CreateEventW` 2 | 2 |
| The pipe instances (`create_pipes` in `src/extend/descriptor.rs`, including `current_user_sid`) | `GetCurrentProcess` 1, `OpenProcessToken` 1, `GetTokenInformation` 1, `ConvertSidToStringSidW` 1, `LocalFree` 1, `CloseHandle` 1 (the token), `ConvertStringSecurityDescriptorToSecurityDescriptorW` 2, `CreateNamedPipeW` 4, `SetKernelObjectSecurity` 4, `LocalFree` 2 | 18 |
| The completion port (`Extension::start`) | `CreateIoCompletionPort` 1, `SetInformationJobObject` 1 | 2 |
| **Subtotal, both forms** | | **28** |
| Hardening of the threads started here, process-owning CLI only (4 serve threads, the monitor and the worker for due notices) | `GetKernelObjectSecurity` 6, `GetSecurityDescriptorDacl` 6, `SetKernelObjectSecurity` 6 | 18 |

Each serve thread creates its own operation event as it starts (`ServerRequest::new` in `src/extend/serve.rs`). That is `CreateEventW` 1 for each serve thread, so 1 in the lazy form and 4 in the process-owning CLI. With that event the lazy form makes 29 named calls at its start. The process-owning CLI makes 50: the 28, the hardening 18 and the events 4. The audit writers that `Log::prepare_workers` starts add their own hardening, 3 named calls for each writer.

Standard operations at the start, not in the tally: the log file is opened once through `std::fs` for the path check. That handle is handed on to the audit file and held for the appends of the run. The other calls that `Log::start` makes, and the thread creations themselves, are not counted here. A second extension start in one process does not load the generator again, because `secure_random_16` keeps it for the life of the process.

Not counted in this section:

- The supervisor's passes (`Extension::remaining`, `Extension::observe_deadline` and `engine::wait_extendable`). An idle run wakes about once a second (`BACKSTOP_WAKE_MS` in `src/extend.rs`). A grant or a job exit ends the wait at once through the wake event.
- One grant. The server side is in `src/extend/serve.rs` and `src/extend/serve/decide.rs`. The client side is in `src/extend/client.rs` and `src/extend/client/lease_exchange.rs`. Every overlapped phase waits through `engine::wait_with_deadline`. So the number of named calls depends on how many passes the answer of the other side takes.
- The hold of a returning library call and its retirement (`src/extend/lease.rs`).
- The audit lines (`src/extend/log.rs`).
- The shutdown (`Extension::shutdown`). It signals the stop event and posts one packet to the completion port. It waits for the threads it started. It closes the four instances, the stop event, the port and the wake event.

Bounds that hold on this path:

- at most 256 holds (`MAX_HOLDS`) and 8 for one process (`MAX_HOLDS_PER_PROCESS`);
- at most 1,024 entries in the rate table (`MAX_RATE_KEYS`);
- 4 pipe instances (`INSTANCES`);
- a client's connect retries inside 5,000 ms (`CONNECT_MS`).

[↑ Back to Contents](#contents)

## 3. The differential-proof inventory

Several places in this tree replace a whole-value computation with a streaming or segment form that must give the same answers. This section states, for each, the form as it now stands. It states the property that makes the form equal to its reference. It states the evidence the tree holds. Where the tree has no test that compares a form directly with its reference, the entry says so.

**Reference forms.** The whole-string forms are kept in the tree. `parse_json` (`src/hook/json.rs`) builds the value tree. `valid_envelope` and `envelope_for` (`src/hook/envelope.rs`) check a whole command string. The test helper `dom_verdict` in the tests of `src/plugins.rs` computes the parsed verdict for comparison.

`tests/tests/scanner_reference.py` is a second, independent implementation of the parsed form. It is written from the documented envelope semantics and imports no guard logic.

**Evidence held in the tree.**

- `streaming_verdict_matches_the_parsed_verdict` (`src/plugins.rs`) asserts that the scan equals the parsed verdict for every payload in its list. The list holds these payloads:
  - envelope spellings in `command` and in `cmd`;
  - repeated keys with the last value winning in both positions;
  - non-string values;
  - nested unwatched values;
  - malformed numbers;
  - bad and good surrogate escapes;
  - escaped key spellings.

  Each runs under four executable spellings and both cursor settings. The spellings are the two names of the full command, the gate, and the empty path. The test also asserts that two inputs of invalid 8-bit Unicode Transformation Format (UTF-8) text are denied.
- `streaming_verdict_keeps_the_payload_cap` covers the 16 MiB cap. A valid payload padded with spaces past the cap is allowed, as its first 16 MiB decide. An unterminated payload past the cap is denied. A watched string standing after a 100,000-byte unwatched string decides as the parsed verdict decides.
- `streaming_verdict_with_multibyte_paths_and_window_edges` holds three kinds of input to the parsed verdict. They are multibyte scalars straddling the 16 KiB fill edges, escapes at the edges, and long plain runs. The long runs have a filler of 16,380, 40,000 and 16,383 bytes. All three stand in watched strings and in keys. The test also denies six listed invalid byte sequences.
- `streaming_verdict_timeout_tokens_short_and_long` holds 12 listed timeout tokens to the same answer from the scan and from the parsed verdict. Among them are `86400`, `86401`, `.5`, `5.`, `1e3`, and tokens of 100 to 400 digits settled from counters.
- `tests/tests/test_scanner_differential.py` drives the built programs over a seeded, deterministic corpus generated against the staged install layout. The programs are the full and gate roles and the `pretooluse` and `cursor` vendors. The test compares every verdict with the independent reference. The corpus covers segment walks, prefix forms, wrapper shapes, window edges, timeout tokens at both rounding bounds, mutations and fuzz. The comparison must catch two negative controls: a deliberately misaligned reference and a stub guard side that always allows. The family is skipped, and reported as skipped, where the built programs are absent.
- `F7PayloadCapTests` in `tests/tests/test_coverage_families.py` holds the 16 MiB cap shapes.
- `antigravity_decision_rewrites_allows_and_denies` (`src/plugins.rs`) asserts the Antigravity decision for its listed payloads. A plain command is rewritten, and the original is recoverable exactly from the Base64 of the rewrite. The wrapped form fed back passes unchanged. Other tools are allowed untouched. Listed malformed and ambiguous payloads (repeated keys, keys that match only in another letter case) are denied. The length boundary is the one computed from `MAX_REWRITTEN_LINE`.
- The 42 checks A1 to A42 of `tests/plugins_antigravity.rs` run the built programs end to end.
- The automatic-mode checks of `tests/auto.rs` exercise the PowerShell hook on the built programs. U18 shows that the PowerShell hook rewrites and that the rewrite runs under each program name. U21 shows that the rewrite of the deadline role names its own automatic copy.
- `base64_round_trip_and_strictness` (`src/base64.rs`) and `base64_encoder_round_trips_through_the_decoder` (`src/plugins.rs`) hold the Base64 forms.
- `a_settle_at_the_tick_of_the_last_reap_skips_it_and_the_next_tick_reaps_in_full` and `a_release_at_the_reaps_own_tick_polls_nobody_and_a_later_tick_polls_again` (`src/extend/tests.rs`) hold the order of the reap and its same-tick stamp.
- `direct_wide_renderer_matches_prior_utf8_then_wide_for_quotes_unicode_and_spill` (`src/engine/tests.rs`) holds the string renderer of a command line.

**Not compared directly.** The tree holds no test that compares the Antigravity streaming decision with a parsed reference decision. It holds none that compares the PowerShell span walk with a whole-payload parse of the same input. It holds none that names the bulk, dead-sink and run forms below as its own subject. Those forms are covered through the verdict comparisons above. These are stated gaps, not claims of coverage.

The forms, as they now stand:

**The bulk run of a discarding sink.** In `Scanner::string` (`src/hook/scanner.rs`), a sink that discards its characters (`Skip`, and `KeyProbe` with no names) consumes the maximal plain run of the current window whole. It does so when the run is valid UTF-8 as it stands. A run that the whole-run validation refuses falls back to the per-byte path without consuming anything. The cause is an invalid byte or a scalar split by the window edge. So invalid input is rejected exactly where the per-byte path rejects it.

The collecting sink of the Antigravity scan (`Capture`, which holds the one `CommandLine` a rewrite needs) takes the same validated run as one slice. A valid run starts and ends at a scalar boundary, so the collected text is the text that per-character delivery produces.

**The dead-sink bulk path.** A sink that can no longer change its answer reports `takes_bulk` in that state. The rest of its string is then validated whole instead of being decoded into an answer that cannot change. The sinks are `EnvelopeCheck` once dead, `KeyProbe` once every named slot is dead, and `MatchSink` once not alive. `WatchKey` is one too, once every slot is dead under both spellings.

The readers of each such sink consult only its live state. `push_char` on a dead sink changes nothing a reader can see.

**The envelope run forms.** A live `EnvelopeCheck` takes a validated plain run for run processing at three stages, on the same terms as the bulk run. The stages are the payload stage (`PayloadCheck::push_payload_run`), the timeout stage (`EnvelopeCheck::push_timeout_run`) and the two whitespace stages (`push_whitespace_run`). Each consumes only the prefix that its stage treats uniformly. It leaves the first character that is not part of it, and every byte after it, to the per-character path.

The payload form processes the whitespace-free prefix in quartets taken from the bytes of the run. It splits at the first decoded whitespace character by `char::is_whitespace` (the full Unicode set, never a space-byte test). It carries its group, padding and total state across window edges. The timeout form feeds the American Standard Code for Information Interchange (ASCII) digit-and-point prefix through the same `TimeoutCheck::push_char` that the per-character path feeds. The whitespace form reports the maximal decoded-whitespace prefix. It tests each character with `char::is_whitespace` at its own position.

Each run is validated once, in the scanner. The validated text is handed to the check, which repeats no validation. Each form stops at the step that settles the check. The unconsumed rest goes through the bulk path.

**Settling from the sub-checkers.** `TimeoutCheck::settled_false` and `PayloadCheck::settled_false` name the states that are final under every continuation. For the timeout they are:

- a bad character;
- a whole part past the cap by a whole unit;
- the 86400 boundary with its fraction already past the rounding bound;
- a zero whole part whose fraction is already below the half of the smallest subnormal.

For the payload they are:

- a non-alphabet byte;
- a byte after padding;
- a third `=`;
- a decoded byte that the UTF-8 decoder refused;
- a decoded null character (NUL).

The envelope check sets its dead flag from these predicates at every feed site. So the rest of such a string is validated whole. It is not fed through the sub-checker to the end of a string that may run to the input cap. `envelope_remainder`, the whole-string tail that the segment forms share, returns false at the feed on which `settled_false` first stands.

**The timeout check's bulk step.** `TimeoutCheck::push_run` takes the rest of a run in three states of a live, unsettled check past its kept prefix:

- in the fraction phase with both rounding comparisons already decided, the maximal ASCII digit run;
- in the whole phase with no significant digit yet, the maximal zero run;
- in the fraction phase at or past place 341, the maximal zero run.

Each step adds the length of the run to the byte count and to the one digit count of the phase. It changes nothing else.

**The structural whitespace skip and the number runs.** `Scanner::ws` consumes the maximal prefix of each window that holds the four whitespace bytes of the grammar (space, tab, line feed, carriage return). It refills only when a whole window was whitespace. `Scanner::number` consumes the maximal digit prefix of the window in the three shapes where a digit is a self-loop (`Whole`, `Fraction`, `ExponentDigits`). Once the shape is `Dead`, it consumes the maximal token-byte prefix. Every other byte takes the per-byte transition.

In each case the offset left behind, the fills, the budget spent and the end-of-input and failure states are those of the per-byte walk. The whole-string parser (`Parser::ws` and the number token in `src/hook/json.rs`) consumes the same runs. It uses a slice scan for the first byte outside the set of the run.

**The escape delivery.** The decoded character of a `\u` escape is delivered itself when the UTF-8 decoder stands at a scalar boundary. The string is rejected at once when the decoder stands mid-scalar. This equals encoding the character and feeding its bytes through the decoder. At a boundary that produces exactly the character and leaves the decoder at a boundary. Mid-scalar, the first byte of an encoding is never the continuation byte that the decoder waits for, so the first feed already fails.

**The Base64 forms.** `base64_decode` and `command_text_is_valid` (`src/base64.rs`) take whole quartets with `as_chunks::<4>()`. They shift the four values into one group and emit its three bytes at once. The partial group that a length in whole quartets allows is accumulated exactly as a per-byte walk accumulates it. The encoders emit the four characters of a full group without testing the position per character. Trailing `=` padding is counted only up to 3, because the only facts read from it are 0, 1, 2 and more than 2.

`command_text_is_valid` returns false at the quartet that sets a refused UTF-8 byte or a NUL, since both flags are sticky and either settles the answer.

**The fused command acceptance.** `nonempty_without_nul` settles both halves of the acceptance of a command in one pass: a non-whitespace character and no NUL. It returns at the first non-whitespace character after making the one remaining test as a byte scan for NUL. A NUL is the single byte 0x00, and no multi-byte character contains such a byte. The separator test of `engine::which` is fused the same way: one byte pass for `/` or `\`, both ASCII.

**The segment forms.** The envelope paths of the rewriting vendors are matched as segment walks over borrowed text (`PathSet` carrying the envelope paths, with a segment-prefix `envelope_for`). Wrapper comparisons are made on borrowed segments (`WrapperSpec`, with `first_wrapper` the only built string).

**The Antigravity and PowerShell streams.** `antigravity_scan` (`src/plugins/antigravity.rs`) streams the payload, and `antigravity_decision` decides from the scan alone. The payload is never materialised. The only string held is the one `CommandLine` a rewrite needs. `powershell_payload_facts` (`src/plugins/powershell_auto.rs`) walks the payload with the streaming scanner through a capturing reader. It records two facts: the bytes of the last `tool_input` value, and whether the last `permission_mode` is `bypassPermissions`.

Only that value is then parsed into a tree, because the rewrite refills its command slot. `arm_capture` seeds the capture from the unread part of the window of the scanner, which is exactly the already-fetched prefix of the span. So no whole-payload side copy is kept. Every other value is skipped by shape. A repeated or differently spelled watched key is rejected, so that the host and the hook cannot select different values.

**The reap's test order.** `State::release` (`src/extend/state.rs`) tests the membership of a hold in the process list of the job before its zero-timeout aliveness poll. The test is an in-place binary search over the list that the one query of the reap fetched. A hold that the list no longer names is dropped on the search alone, with no `WaitForSingleObject`. The retained set is unchanged.

The tests are a conjunction of queries that are already short-circuited. The poll is skipped for a hold whose time has run out, and in `started_before`. So their order decides only which calls are made. When the list is unreadable, the order is the poll first, then the per-hold job query.

**The command-line renderer and the environment key test.** `command_line` (`src/engine/resolve.rs`) counts the pending backslash run of each argument and writes it straight into the result, as `append_wide_arg` does. It writes 2n+1 backslashes before an embedded quote. It writes the run itself before any other character. It writes the run doubled ahead of the closing quote when the argument is quoted.

`already_upper_ascii` (`src/engine/environment.rs`) decides in one pass whether the name of an environment entry needs an owned upper-case sort key. It refuses on the first byte that is at or past 0x80 or is ASCII lower-case.

[↑ Back to Contents](#contents)

## 4. Evidence tiers, and what is not measured

**Counted from source.** Section 2 is a count of the named native calls and of the allocations that scale. It is read from the source of the version it documents. A reader can recount any row from the function it names.

**Tested in the tree.** The suites that [Testing](Testing.md) describes hold the behaviour that the counts and the equivalence arguments rest on. The Windows build has native build and test jobs for x64 and Arm64 in [the continuous integration (CI) definition](https://github.com/WikdSolvemProbler/process-tree-guard/blob/main/.github/workflows/ci.yml).

**Measured.** The benchmark measures elapsed time, cleanup, memory and processor use. The page [Benchmark](Benchmark.md) describes it, and [SPEC_Benchmark.md](https://github.com/WikdSolvemProbler/process-tree-guard/blob/main/SPEC_Benchmark.md) specifies it. The figures for 1.0.0 are on the Benchmark page and not on this page. Each measured figure belongs to the revision, launch context and workload that produced it. The whole-slot timing of the benchmark ends before the independent Job drainage of the controller, which follows it.

**Tiers.** A counted result is a source count, not a platform run, and no count is a speed result. Measured speed comes only from the benchmark tools, and each measured result carries the tier of the platform that ran it. The Windows programs are tested on Windows 11 and built for Windows 10 and later. No page in this set states an execution number for a platform that did not run it.

**Attribution.** A count does not price an operation, and the benchmark does not price the operations of the census one by one. Neither locates a difference between two programs in a particular function. Time is attributed to a stage only from intervals taken on the same clock within the same launch.

**Optional self-measurement.** With tracing enabled and a valid timing nonce, `src/timing.rs` can emit a `PROCESS_GUARD_NATIVE_TIMING_V1` record for a fixed run. Its timestamps come from the instrumented guard, so they are not the timestamps of the controller.

[↑ Back to Contents](#contents)

## 5. The claims discipline

Report correctness, latency, cleanup and resource use separately, for the revision and launch context that were measured. Keep incomplete runs and failed controls visible. Compare intervals within the same launch before attributing time to a stage. A count settles what a path costs, counted. It never settles which program is faster. A speed claim rests on a completed benchmark session that meets the registered rule of [SPEC_Benchmark.md](https://github.com/WikdSolvemProbler/process-tree-guard/blob/main/SPEC_Benchmark.md), and on nothing else.

[↑ Back to Contents](#contents)

## 6. Verification of this page

Each row of section 2 names the function it was counted from. The function names and file paths on this page are checked against the source. A name that the source no longer holds is a defect of this page. Section 2.3 counts the start of the extension only and names the parts of that path that it does not count.

For a numerical replay of a benchmark session, use the ordered observations, executable hashes and replay command that the record of the session holds (`windows_release_speed.py --replay DIRECTORY`).

[↑ Back to Contents](#contents)
