# Measurement
<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

This document inventories what each run of process-tree-guard costs, as
counted from the source of version 1.0.0, and records how the faster
streaming forms of the hook scanner are held equal to their reference
forms. Section 2 counts operations; section 3 inventories the equivalence
evidence. Measured Windows command latency, cleanup, memory and processor
use are produced by the tools in [tests/benchmark](tests/benchmark/README.md),
which [SPEC_Benchmark.md](SPEC_Benchmark.md) specifies. No measured figure is
recorded in this document.

## Contents

- [1. The method](#1-the-method)
- [2. The census](#2-the-census)
  - [2.1 The hook verdict path](#21-the-hook-verdict-path)
  - [2.2 The plain run path](#22-the-plain-run-path)
  - [2.3 The extendable run path](#23-the-extendable-run-path)
- [3. The differential-proof inventory](#3-the-differential-proof-inventory)
- [4. Evidence tiers, and what is not measured](#4-evidence-tiers-and-what-is-not-measured)
- [5. The claims discipline](#5-the-claims-discipline)
- [6. Verification of this document](#6-verification-of-this-document)

## 1. The method

The census counts native calls, heap allocations that scale with input or
environment size, threads created and processes spawned. The benchmark
measures elapsed time independently; each benchmark session identifies the
executables, workload, launch context and observation endpoints.

The yardstick is a shape, not a figure: a small constant number of
operations on the ordinary route, nothing standing between calls, and no
spawn but the command's own.

What a count is, and what it is not:

- A count is a source-verifiable fact. The calls, allocations, threads and
  spawns of a path are in its code, and a reader can recount them.
- A count is not a time. What one native call, one allocation or one spawn
  costs on Windows is a price, and no price is measured by counting. Per-
  operation prices and attribution of startup costs require their own
  measurements.
- A count therefore settles "what does each path cost, counted". It does
  not settle "who is faster". Only a completed benchmark session settles that, and
  no speed verdict in this tree rests on a count.

The census counts named native calls (the `extern` calls declared in
`src/sys/windows.rs`) one by one, with the function each was counted from.
Ordinary runs import their security and registry calls through the application programming interface (API) set
contracts `api-ms-win-security-base-l1-1-0`,
`api-ms-win-core-processthreads-l1-1-0` and `api-ms-win-core-registry-l1-1-0`.
The few calls that remain in `advapi32.dll` are made only outside an
ordinary run, and that library is delay-loaded, so it is mapped only when
one of them runs. Self-hardening reads and writes descriptors with
`GetKernelObjectSecurity` and `SetKernelObjectSecurity`, which are counted
below. Standard-library operations that reach the operating system (a file
probe, an environment read, a file write through `std::fs`) are listed
separately as standard operations, not folded into the native tally:
folding them in would price a standard call as if its cost were known to
equal one declared call, which is exactly the assumption the count refuses
to make. Allocations are counted only where they scale: with the number
of arguments, the length of `PATH`, the size of the environment, the
membership of the job, or the size of a payload or a line. A fixed small
allocation that every call of a path pays alike is named where it occurs
but is not the census's subject.

[↑ Back to Contents](#contents)

## 2. The census

Three principal paths, each on its ordinary route. "Ordinary" is defined
per path, and every place where the count depends on an input says so and
gives the dependence instead of a constant.

### 2.1 The hook verdict path

The route: `diagnostics::cli_exit` calls `cli_process::enter`, the entry
dispatches to `plugins::main` for a verdict vendor (`pretooluse` or
`cursor`), `plugins::verdict::check` calls `hook::scan_verdict`, which
streams the payload from standard input, and one decision line is written
with `cli_process::write_stdout_line`.

Ordinary route, as counted: the allow decision; the payload arrives on a
pipe or file (standard input is not a console, so it is read through its
raw handle); standard output is not a console; the payload is `L` bytes
with `0 < L <= 16384`; the decision line fits the writer's 512-byte stack
line. Named native calls:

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

The deny decision writes a second line (the reason, on standard error)
and builds its text first: `WriteFile` 1 more, and the standard-error
handle's own probe (`GetStdHandle` 1, `GetConsoleMode` 1) is paid
there, for a total of 21, and two more allocations (the formatted
reason and the answer buffer; the policy path the reason names is
spelled from the executable's two folder splits inside that format,
not built as a string of its own first).

Standard operations, not in the tally: one or two standard
environment reads, paid once per process and cached for the process:
the trace name, read new-first as `PROCESS_TREE_GUARD_TRACE`,
falling back to `PROCESS_GUARD_TRACE`, by `trace_enabled_live`
behind the entry's `trace("start")` call and held in its `OnceLock`
slot thereafter: one probe when the new name is set, two when it is
not, so this is a once-per-process cached read, not a per-call
count, and no per-call total above moves for it.

Dependences on this path:

- Payload reads. The scanner holds a 16 kibibyte (KiB) window (`hook::Scanner`) and
  fills it with one `ReadFile` per fill. A payload of `L > 0` bytes takes
  the fills that carry it plus one final fill that reports the end of the
  input: `ceil(L / 16384) + 1` reads when every read returns all it was
  asked for. A pipe that returns short reads adds a fill per short return.
  The payload cap is 16 mebibytes (MiB) (`hook::MAX_INPUT`); the count above is the
  one-window case.
- The scan itself allocates nothing on the heap: the window is stack
  storage, and the envelope checker (`hook::EnvelopeCheck`, with its
  `TimeoutCheck` and `PayloadCheck`) keeps only counters and cursors, in
  stack storage, borrowed from the executable's spelling. No value tree
  of the payload is built.
- Hardening's access-list storage (`cli_process::AclOut`) is stack
  storage when the built list fits 1,024 bytes and one heap allocation
  otherwise; which of the two occurs depends on the size of the access
  list the process already has. The descriptor that list is read from
  is stack storage as well when it fits 1,024 bytes; a larger one is
  read a second time into one heap allocation (`GetKernelObjectSecurity`
  1 more for that object).
- Arguments: the argument iterator materialises one `OsString` per
  argument it yields, and this route consumes the vendor argument (and,
  for the full command, the `hook` token before it). Nothing else on the
  route scales with the argument count.
- A decision line longer than 512 bytes takes the allocating form of the
  writer (one formatted string, and on a console one `Vec<u16>`), and a
  write the stream accepts only in part is looped, one `WriteFile` or
  `WriteConsoleW` per part. A console standard input is read through the
  standard console path instead of `ReadFile`; that route is not the one
  counted here.

### 2.2 The plain run path

The route: `cli::run_args` → `engine::run_job_core` with no extension
settings. The executable is resolved, a job is created, the child is
created suspended inside the job by the creation attribute list, resumed,
waited on with its owner, and the job is proved empty at teardown.

Ordinary route, as counted: the command is named without a path, so
`engine::which` searches for it; the child is a distinct process for each
of the three standard handles, all present; a console is attached; the
child exits by itself during the first plain wait pass, leaving no other
process in the job, so no console call follows teardown; the timing instrumentation is off (neither
the trace (`PROCESS_TREE_GUARD_TRACE`, falling back to
`PROCESS_GUARD_TRACE`) with a timing nonce nor the trace alone changes any
count below except as noted in section 4). Named native calls:

| Step (source) | Calls | Count |
|---|---|---|
| Entry hardening (`diagnostics::cli_exit` → `cli_process::enter` → `harden_self` → `deny_acl`, for the process object and the thread object; the same row §2.1 counts for the hook route) | `GetCurrentProcess` 1, `GetCurrentThread` 1, `GetKernelObjectSecurity` 2, `GetSecurityDescriptorDacl` 2, `SetKernelObjectSecurity` 2 | 8 |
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

The subtotal from job setup to process exit is 34. The total above is
the entry-to-exit count, on the same boundary §2.1 uses for the hook
route (which counts its entry hardening and its process exit). A
contain-role run, whose entry makes no automatic-name check, totals
42 on this boundary for its run core, but a contain run cannot start
at all without its mandatory enclosing-run request, which the core
above does not include: before the job is set up it pays the client
exchange of §2.3, whose named calls are listed there and not totalled,
so no entry-to-exit total is given for a contain run. A plain run
started inside an extendable run pays the same request the same way; the ordinary route counted above
is a top-level run, which pays none of it (its channel probe finds no
channel and makes no pipe call).

Threads created by the guard: 0. Processes spawned: 1 (the command).

Resolution is not in the native tally because `engine::which`
(`src/engine/resolve.rs`) makes no `sys.rs` call. What it costs:

- Filesystem probes: one `std::path::Path::is_file` probe per candidate
  until the first hit. The candidates per folder are 1 when the name
  already carries an extension from `PATHEXT`, and otherwise one per
  `PATHEXT` entry (`E` entries; four in the default list the code falls
  back to). The folders are the current folder (unless
  `NoDefaultCurrentDirectoryInExePath` is set) and then the `D` folders
  of `PATH`, in order, so the probe count `P` satisfies
  `1 <= P <= (D + 1) * E`, set by the hit's position. On a process-owning
  invocation both parsed lists are read once and cached for the process.
- Allocations: the `PATHEXT` text (one string and one vector of its entry
  ranges), the search folders (one `PathBuf` per `PATH` entry, `D` of
  them), one candidate `PathBuf` reused for every probe, and one result
  string for the hit.

Standard operations, not in the tally: five standard environment
reads, or six when the trace name is read at its fallback spelling,
each paid once per process and cached for the process: the trace
name, read new-first as `PROCESS_TREE_GUARD_TRACE`, falling back to
`PROCESS_GUARD_TRACE` (read by `trace_enabled_live` behind the
entry's `trace("start")` call and held in its `OnceLock` slot),
`PROCESS_TREE_GUARD_CHANNEL` (the `register_start` channel probe,
whose channel probe the prose above mentions, read through the
channel name's `OnceLock` cache in `extend::client`), and the
resolver's three, `PATHEXT`, `PATH` and
`NoDefaultCurrentDirectoryInExePath` (each read once and held in the
resolver's `OnceLock` caches on a process-owning invocation:
`PATHEXT` in its parsed list, `PATH` and
`NoDefaultCurrentDirectoryInExePath` together in its search
directories, while a returning library call reads them live per
call, as the resolution prose above states for the lists themselves),
so these are once-per-process cached reads, not per-call counts,
and no per-call total above moves for them.

Dependences on this path:

- Wait passes. The tally includes the first blocking pass, with a positive
  remaining deadline, and the timer close when that wait ends. Every such
  pass uses the suspend-inclusive timer, including the first. Its creation
  costs `CreateWaitableTimerExW` 1 on the ordinary high-resolution route
  (one additional call if creation must fall back to the ordinary timer),
  and the timer is closed once with `CloseHandle`. Each pass costs
  `GetSystemTimeAsFileTime` 1, `GetTickCount64` 1, `SetWaitableTimer` 1
  and `WaitForMultipleObjects` 1. The first three fixed passes are capped
  at 250 ms each; later fixed passes are capped at 10,000 ms, always also
  bounded by time remaining. An already-expired deadline instead takes
  the final zero-time child/owner poll without creating or arming a timer.
  These are named-call counts, not a latency or central processing unit (CPU) cost measurement.
- Teardown with the job not empty. When `active_processes` does not
  report zero, `terminate_and_wait` adds: one `QueryInformationJobObject`
  for the member list (repeated only while the list outgrows the scratch
  buffer), one `OpenProcess` per member (`M` members), `TerminateJobObject`
  1, one `WaitForMultipleObjects` per window of at most 64 members, one
  `CloseHandle` per member, and the empty-wait's polls (one
  `QueryInformationJobObject` per poll with `Sleep` 10 ms between polls),
  all inside the one 5,000 ms teardown budget. When a command has exited
  by itself and the list counts more assigned processes than it names,
  the list is first read again for at most 250 ms
  (`INCOMPLETE_LIST_SETTLE_MS`), before any termination, and is accepted
  only when the Job's accounting then reports no active process, or when
  a complete list names exactly the active count; otherwise cleanup is
  unconfirmed and the run exits with 125. A run the guard ends is
  terminated at once, without that wait. A child not already known
  to have exited is then waited on once (`WaitForSingleObject`) with what
  is left of that budget.
- The console finish. The ordinary route counted above makes no console
  call after teardown: a command that exits by itself, leaving its Job
  proven empty without any termination, skips `Console::finish`. A run
  the guard ended (deadline, owner exit, or survivors terminated at
  teardown) or could not confirm adds its fixed part
  (`GetSystemWindowsDirectoryW` 1; for an attached console
  `FlushConsoleInputBuffer` 1, `GetConsoleProcessList` 1, `FreeConsole` 1)
  and at least one walk level (`QueryFullProcessImageNameW` 1).
- The console finish walk. After its fixed part, `Console::finish` walks
  the owners from the first owner up, at most 64 levels. The finish
  builds no expected-path strings: its boundary test is the engine's
  in-place segment comparison (`engine::ends_the_walk`) over the one
  Windows folder string the finish queried. The first level
  examined is counted in the tally above; each further level
  examined costs `QueryFullProcessImageNameW` 1 (its image path). Each
  level that is not a system boundary adds `GetProcessId` 1,
  `NtQueryInformationProcess` 1 and `OpenProcess` 1, and, when attaching
  to that level's console succeeds, `AttachConsole` 1 with the flush it
  drives (`CreateFileW` 1, `FlushConsoleInputBuffer` 1, `CloseHandle` 1,
  `GetConsoleProcessList` 1, `FreeConsole` 1). Creation times are read
  once per retained handle (`levels + 1` `GetProcessTimes` over the
  whole walk, because each parent's time is carried to the next level),
  and each superseded parent handle is closed once, the last one at the
  end. The walk's cost therefore scales with the number of ancestors
  above the process that launched the guard, up to its 64-level bound.
- The owner fallback. The tally takes `NtQueryInformationProcess`
  succeeding. When it does not, `parent_process_id_by_snapshot` enumerates
  the system's processes instead: `GetCurrentProcessId` 1 (the
  identifier it scans the snapshot for), `CreateToolhelp32Snapshot` 1,
  `Process32FirstW` 1, `Process32NextW` once per process on the system,
  and `CloseHandle` 1, a cost that scales with the system's process
  count, on a route the ordinary run does not take.
- Allocations that scale: one string per command-line argument (the
  argument vector and the child vector); the resolution allocations
  above; the wide application and command lines, which are stack storage
  up to 260 and 1,024 16-bit Unicode Transformation Format (UTF-16) units respectively and spill to one heap
  vector each past those lengths; in the console finish, one image
  string per level walked, and the flushed-process list, which grows
  with the console's process list; the folder units the finish
  compares against are stack-held on both routes into it (queried
  into its own buffer, or encoded from the handed-in string into
  stack storage, spilling to a heap vector only for a handed-in
  string past 512 units, which no route in this tree builds), so
  the finish allocates no folder storage. The handle lists of the run are inline up to
  16 entries and spill to one vector past that. An extendable run's
  environment block is the plain path's one scaling allocation the plain
  route does not pay: the plain route builds none.

### 2.3 The extendable run path

The route: `cli::run_args` → `engine::run_job_with` →
`engine::run_job_core`, whose extension starter is
`Extension::start` (`src/extend/server.rs`). The run otherwise follows
the plain path, with three differences counted where they occur: no
fixed deadline anchor is read before creation (the deadline is the
holds'), the child's environment carries the channel name, and the wait
is the extendable wait. This section counts what the extension itself
adds: its start, the supervisor's passes, and one grant.

Ordinary route, as counted: the cap is at or below the default, so no
approval is asked; an `--extension-log` file is given and opens as a
regular file; the run is not enclosed in another run.

Extension start (inside `run_job_core`, after the job is set up):

Two start forms exist, and the tables below count only the first. In the
lazy form, used by a returning library call, `Extension::start` creates one
serve thread and the job monitor, and each further serve thread starts when
the previous one takes its first connection (`spawn_next`). In the
process-owning command-line interface (CLI), `Extension::start` prepares everything before the payload
is created: the four serve threads (one for each pipe instance), the job
monitor (`extension-monitor`), the accounting worker for due notices
(`extension-accounting`, `active_notices`), and the audit writers
(`Log::prepare_workers`). Every one of those threads is held at a start gate
that is a Rust channel, not a native event, and is hardened with
`cli_process::harden_worker` before it is released.

The extension-start rows below describe the lazy form. The start gates of
the started threads are channels and make no native call, so they have no
row. The rows have not otherwise been recounted for 1.0.0. The
process-owning CLI adds the thread creations, the channel wakeups and the
worker hardening of the threads listed above, so no total in this section is
a count for that form.

| Step (source) | Calls | Count |
|---|---|---|
| Opening the log (`extend::open_log` → `extend::check_log_path`, `Log::start` in `src/extend/log.rs`) | `GetFileType` 1 (on the check's open; the handle that open made is handed through to the audit file, not opened or typed again) | 1 |
| The channel name (`extend::channel_name` → `sys::secure_random_16`, first use) | `LoadLibraryExW` 1, `GetProcAddress` 1, `GetModuleHandleExW` 1, and the generator call itself (`SystemFunction036`) 1 | 4 |
| The deadline base (`Extension::start` → `tick`: the tick the run's own deadline is counted from) | `GetTickCount64` 1 | 1 |
| The wake and stop events (`Extension::start`) | `CreateEventW` 2 | 2 |
| The pipe instances (`extend::create_pipes`, including `current_user_sid`) | `GetCurrentProcess` 1, `OpenProcessToken` 1, `GetTokenInformation` 1, `ConvertSidToStringSidW` 1, `LocalFree` 1, `CloseHandle` 1 (the token), `ConvertStringSecurityDescriptorToSecurityDescriptorW` 2, `CreateNamedPipeW` 4, `SetKernelObjectSecurity` 4, `LocalFree` 2 | 18 |
| The completion port (`Extension::start`) | `CreateIoCompletionPort` 1, `SetInformationJobObject` 1 | 2 |
| Hardening the two threads started here (`cli_process::harden_worker` → `harden_thread`, once per thread) | `GetKernelObjectSecurity` 2, `GetSecurityDescriptorDacl` 2, `SetKernelObjectSecurity` 2 | 6 |
| The first serve thread's own operation event (`extend::serve`, created as the thread starts and closed as it ends) | `CreateEventW` 1 | 1 |
| **Subtotal of the rows above, lazy form** | | **35** |

Threads created at the start of the lazy form: 2 (one serve thread for the
first pipe instance, and the job monitor thread). Each of those two threads is
started under a name built as one `String`: `"extension-server"` for
the serve thread and `"extension-monitor"` for the monitor thread
(the starter's `name.into()` in `Extension::start`): two fixed
allocations at the start, one per thread, neither scaling with any
input, and none for the thread bodies themselves, which the
starter takes as the closures they are rather than boxed trait
objects. The log's sink names are built the same way when the log is
made: one String per sink (`Sink::start_with`'s `name.into()`: two
sinks with an audit file, one without), fixed allocations of the same
kind, though no sink thread is started there. Two more fixed
allocations of the passage are named here so the passage's account
is complete: the channel name is one String, built once by
`channel_name` and held in the Extension for the run; and each sink
holds its writer as one boxed closure (`Sink`'s `write` field), one
box per sink of the same counts as the sink names, with the file
sink's idle hook and the audit file's alert boxed the same way. The log's own threads are not
among them: a log sink's thread starts on its first queued line, not at
the start (see the grant below). Standard operations at the start, not
in the tally: the log file is opened once through `std::fs` (the path
check), the handle that open made is handed through to the audit file
and held for the run's appends, and its metadata is read once to seed
the tracked size. Without `--extension-log`,
`standard_error_records` is asked instead of the file checks:
`GetStdHandle` 1, `GetConsoleMode` 1, and `GetFileType` 1 when standard
error is not a console. The first two are standard error's one slot
probe, paid here because this ask comes first: the handle loop of
§2.2 reads that slot back, so an extendable run without a log file
pays the pair once in all, at this ask; the pair §2.2 counts at the
handle loop is the same pair, not a second one.

The child's environment block (`engine::environment_block`) allocates in
proportion to the environment it copies: the entries are held as
`vars_os` yielded them (no per-entry encoding is built to hold them),
one upper-case string for each variable whose name is not already
upper-case American Standard Code for Information Interchange (ASCII) text its entry holds (a name that already is borrows
its entry's text, building nothing), one sort-key row and one sort
index per variable, and the block itself, reserved to a byte-length
upper bound on its unit size and written with each entry encoded once,
straight into it. The sort borrows each key's held text in place at
every comparison instead of re-forming its lossy text per comparison.
It scales with the number of variables
and their total length, and makes no native call.

Supervisor passes. The supervisor waits in `Extension::remaining` plus
one wait per pass (`engine::wait_extendable` → `wait_until` →
`wait_with_deadline_observed`, with the extension's wake event in the
wait set):

- Each blocking pass with positive time remaining costs
  `GetSystemTimeAsFileTime` 1, `GetTickCount64` 1 (in `remaining`, under
  the state lock), `SetWaitableTimer` 1 and `WaitForMultipleObjects` 1:
  4 named calls, including the first pass.
- A pass that carries the wake event waits in slices of at most
  1,000 ms (`wait_slice_wake`, the `BACKSTOP_WAKE_MS` of `src/extend.rs`),
  so an idle run makes about one pass per second, and a grant or a job
  exit ends the pass at once through the wake event instead.
- The first blocking pass creates its timer with `CreateWaitableTimerExW`
  1 on the ordinary high-resolution route (one more call on fallback).
  The wait closes it once with `CloseHandle`. These two one-time calls
  are additional to the four calls per pass above.
- `remaining` with `H` holds standing adds, per pass, the job's process
  list query (`QueryInformationJobObject` 1, into a thread-held buffer
  that is reused and grows only to the largest list its thread has seen)
  and one aliveness poll per hold the list still names
  (`WaitForSingleObject` with a zero timeout, in `State::release`:
  a hold the list no longer names is dropped on the in-place
  membership search alone, with no poll). With no holds it adds
  neither.
- The monitor thread (`extend::watch_job`) blocks in
  `GetQueuedCompletionStatus` with a 10,000 ms timeout and sets the wake
  event (`SetEvent` 1) for each job-exit packet it receives. It is the
  run's second standing thread, beside the supervisor itself.

One grant, steady state: not the run's first connection and not its first
log line, whose one-time costs follow. The asking side is a process in the
job asking for its own deadline (`Target::Caller`), and the grant stands.
No per-grant total is given. Every overlapped phase of the exchange waits
through `engine::wait_with_deadline`, the suspend-inclusive timer wait whose
per-pass calls are counted under "Wait passes" in §2.2, so the number of
named calls depends on how many passes the peer's answer takes. What each
side does, with the native calls each step makes:

- Server, accept (`ServerRequest::accept` in `src/extend/serve.rs`, when
  the overlapped connect completes pending): `ResetEvent` 1,
  `ConnectNamedPipe` 1, `GetLastError` 1, `WaitForMultipleObjects` 1
  (infinite, with the stop event), `GetSystemTimePreciseAsFileTime` 1 and
  `GetOverlappedResult` 1: 6 named calls. The time taken is the instant the
  serving thread learned of the connection.
- Server, who the client is (`handle_client_ranked`, `arrive` in
  `src/extend/serve/decide.rs`, `Process::open` in
  `src/extend/state/process.rs`): `GetNamedPipeClientProcessId`,
  `OpenProcess`, `GetProcessTimes`, `QueryFullProcessImageNameW`,
  `IsProcessInJob` and the tick of the rate admission (`GetTickCount64`).
  This is settled before a byte of the request is waited for.
- Server, the request (`Io::read`, `ServerRequest::start_read` and
  `finish`): `ResetEvent`, `ReadFile`, `GetLastError` when the read is
  pending, the bounded wait, then `GetOverlappedResult`.
- Server, the decision (`client_gone`, `evaluate`): `PeekNamedPipe` (the
  client's end must still be open), a zero-timeout `WaitForSingleObject`
  (the aliveness poll of `started_before`), the grant's tick and `SetEvent`
  on the wake event.
- Server, the reply (`Io::write`) and the disconnect: `ResetEvent`,
  `WriteFile`, `GetLastError` when the write is pending, the bounded wait,
  `GetOverlappedResult`, then `DisconnectNamedPipe`.
- Client (`extend::client::connect` and `ask`, `lease_exchange::legacy_exchange`
  for the request of the `extend` program or a nested guard's start):
  `CreateFileW`, `SetNamedPipeHandleState`, one `CreateEventW` for the
  exchange, then per phase (write, then read) `ResetEvent`, the I/O call,
  `GetLastError` when it is pending, the bounded wait, a zero-timeout
  `WaitForSingleObject` and `GetOverlappedResult`; the event and the pipe
  are closed when the exchange ends.

A call that completes synchronously instead of pending skips its wait and
its reap. A busy channel makes the client's connect retry (`WaitNamedPipeW`
once per retry, inside its 5,000 ms bound in `CONNECT_MS`).

Standard operations, not in the tally: one wall-clock query through the
standard clock (`SystemTime::now`) per grant, refusal or release on the
server side, for the log line's time and, on a grant, the reply's deadline.

Dependence on the holds already standing. The client's process handle is
not closed on a grant: `State::grant` moves the opened `Process` into the
hold it creates, and the handle is closed only when the hold is later
reaped, dropped or cleared at shutdown. `arrive` and `State::grant` each
settle the deadline first (`State::ended` → `State::expire` →
`State::release`). With `H` holds standing, each reap pays the job's
process-list query (`QueryInformationJobObject` 1) and one zero-timeout
aliveness poll (`WaitForSingleObject`, up to `H`) per hold whose time has
not run out and which the list still names; a hold the list no longer names
is dropped on the in-place membership search alone, with no poll. With no
holds a reap does nothing. `State::release` keeps a stamp, the tick of its
last completed reap, and a settle called with that same tick skips the
list query and the polls and stands on that reap's answers; the deadline is
still folded on every settle. A renewal, a grant whose (process, token)
already stands, does not move the newly opened client `Process` into a
hold, so it is dropped as `State::grant` returns, for one `CloseHandle`.
The supervisor's passes pay the same reap once per pass, as counted under
"Supervisor passes" above; a refusal decided before `State::grant` is
reached pays only `arrive`'s pass.

One-time costs around the grant:

- In the lazy form, the first connection a serve thread takes starts the
  serve thread of the next pipe instance (`spawn_next`): one thread
  creation, its hardening (`GetKernelObjectSecurity` 1,
  `GetSecurityDescriptorDacl` 1, `SetKernelObjectSecurity` 1), the thread's
  own operation event (`CreateEventW` 1) and one String for its name,
  built as at the start. The thread waits at a channel gate, which makes no
  native call. The fleet grows by one thread per concurrent connection up
  to the pipe's instance count, 4 (`INSTANCES` in `src/extend.rs`), and no
  further. The process-owning CLI has made all four before the payload.
- The first line queued for the log starts that sink's thread
  (`Sink::ensure_started` in `src/extend/log.rs`): one thread creation, its
  hardening (3 named calls) and a channel gate that makes no native call,
  per sink: two sinks with an audit file (standard error and the file), one
  without. In the process-owning CLI the sink threads are made before the
  payload by `Log::prepare_workers`.
- The grant's log line itself: the serve thread builds one line string and
  queues that one build for every sink (shared storage; a second sink queues
  a reference, not a copy). The writing is the sink threads' work: the
  standard-error sink writes through the counted line writer (`WriteFile`
  or `WriteConsoleW` 1 in steady state; the sink thread resolved its handle
  and console verdict once, on its first line, through one `GetStdHandle`
  and one `GetConsoleMode`, because the cached verdict of
  `cli_process::enter` is a property of the entering thread), and the file
  sink makes one file write through `std::fs` per line. With no audit file a
  grant stands only once its line has been written to standard error
  (`Log::record`, waited for at most 500 ms); with a file, the line is
  queued and not waited for.

Allocations that scale on this path, beyond the plain path's: the
environment block above; the hold table, which grows with the number of
live holds (at most 256, `MAX_HOLDS`); the rate table, one entry with
one image string and one vector of request times per distinct asking
process (at most 1,024 entries, `MAX_RATE_KEYS`); per connection, the
client's image strings (the message itself is held inline, in the
64 bytes the read already made, and copies into no vector); and the
log lines as described. The four pipe instance handles and each
serve thread's list of unserved instances are not allocations: both
are fixed stack storage bounded by `INSTANCES`.

Shutdown of the extension (`Extension::shutdown`, after the tree is
gone) adds `SetEvent` 1, `CancelIoEx` 4 (one per pipe instance),
`PostQueuedCompletionStatus` 1, `GetTickCount64` 1 (the tick the
final notices are sampled at) and `CloseHandle` 7 (the four instances,
the stop event, the port and the wake event): 14 named calls in
`shutdown` itself, and the joins of the threads it started. Accepts
are charged by one attribution rule (the counts of this paragraph are
those of the lazy form, with one serve thread): each accept is charged to the
connection it serves, and the final dangling accept of each serve
thread (the one no client ever completes) is charged to shutdown.
On the never-asked run this census quantifies, that dangling accept
is guaranteed to have been posted pending, so its issue is charged
here: `ResetEvent` 1, `ConnectNamedPipe` 1, `GetLastError` 1 and
`WaitForMultipleObjects` 1 (infinite), 4 named calls; and its
completion during the joins is charged here too: `GetOverlappedResult`
1 and the close of its own operation event (`CloseHandle` 1 per serve
thread, one on such a run), 2 named calls, for 20 named calls in all
on such a run (14 + issue 4 + completion 2), 21 when that serve
thread's own cancellation also fires. `shutdown` runs once: it is called
explicitly at the end of the run and again by the extension's
`Drop`, and a completion flag set by the first call makes the
second return at once, paying none of the above again.

[↑ Back to Contents](#contents)

## 3. The differential-proof inventory

Several places in this tree replace a whole-value computation with a
streaming or segment form that must give the same answers. This section
states, for each, the form as it now stands, the property that makes it
equal to its reference, and the evidence the tree holds. Where the tree has
no test that compares a form directly with its reference, the entry says so.

**Reference forms.** The whole-string forms are kept in the tree.
`parse_json` (`src/hook/json.rs`) builds the value tree. `valid_envelope`
and `envelope_for` (`src/hook/envelope.rs`) check a whole command string.
The test helper `dom_verdict` in the tests of `src/plugins.rs` computes the
parsed verdict for comparison. `tests/tests/scanner_reference.py` is a
second, independent implementation of the parsed form, written from the
documented envelope semantics and importing no guard logic.

**Evidence held in the tree.**

- `streaming_verdict_matches_the_parsed_verdict` (`src/plugins.rs`) asserts
  that the scan equals the parsed verdict for every payload in its list:
  envelope spellings in `command` and in `cmd`, repeated keys with the last
  value winning in both positions, non-string values, nested unwatched
  values, malformed numbers, bad and good surrogate escapes and escaped key
  spellings, each under four executable spellings (the full command's two
  names, the gate, and the empty path) and both cursor settings. It also
  asserts that two invalid-UTF-8 inputs are denied.
- `streaming_verdict_keeps_the_payload_cap` covers the 16 MiB cap: a valid
  payload padded with spaces past the cap is allowed as its first 16 MiB
  decide, an unterminated payload past the cap is denied, and a watched
  string standing after a 100,000-byte unwatched string decides as the
  parsed verdict decides.
- `streaming_verdict_with_multibyte_paths_and_window_edges` holds to the
  parsed verdict multibyte scalars straddling the 16 KiB fill edges,
  escapes at the edges and long plain runs (16,380, 40,000 and 16,383 bytes
  in its filler), in watched strings and in keys, and denies six listed
  invalid byte sequences.
- `streaming_verdict_timeout_tokens_short_and_long` holds 12 listed timeout
  tokens (among them `86400`, `86401`, `.5`, `5.`, `1e3`, and tokens of 100
  to 400 digits settled from counters) to the same answer from the scan and
  from the parsed verdict.
- `tests/tests/test_scanner_differential.py` drives the built programs (the
  full and gate roles, the `pretooluse` and `cursor` vendors) over a seeded,
  deterministic corpus generated against the staged install layout, and
  compares every verdict with the independent reference. The corpus covers
  segment walks, prefix forms, wrapper shapes, window edges, timeout tokens
  at both rounding bounds, mutations and fuzz. Two negative controls must be
  caught by the comparison: a deliberately misaligned reference and a stub
  guard side that always allows. The family is skipped, and reported as
  skipped, where the built programs are absent. `F7PayloadCapTests` in
  `tests/tests/test_coverage_families.py` holds the 16 MiB cap shapes.
- `antigravity_decision_rewrites_allows_and_denies` (`src/plugins.rs`)
  asserts the Antigravity decision for its listed payloads: a plain command
  is rewritten and the original is recoverable from the rewrite's Base64
  exactly; the wrapped form fed back passes unchanged; other tools are
  allowed untouched; listed malformed and ambiguous payloads (repeated keys,
  keys that match only in another letter case) are denied; and the length
  boundary is the one computed from `MAX_REWRITTEN_LINE`. The 42 checks
  A1 to A42 of `tests/plugins_antigravity.rs` run the built programs end to
  end.
- The automatic-mode checks of `tests/auto.rs` (U18, that the PowerShell
  hook rewrites and the rewrite runs under each program name; U21, that the
  deadline role's rewrite names its own automatic copy) exercise the
  PowerShell hook on the built programs.
- `base64_round_trip_and_strictness` (`src/base64.rs`) and
  `base64_encoder_round_trips_through_the_decoder` (`src/plugins.rs`) hold
  the Base64 forms.
- The reap's order and its same-tick stamp are held by
  `a_settle_at_the_tick_of_the_last_reap_skips_it_and_the_next_tick_reaps_in_full`
  and `a_release_at_the_reaps_own_tick_polls_nobody_and_a_later_tick_polls_again`
  (`src/extend/tests.rs`). The string renderer of a command line is held by
  `direct_wide_renderer_matches_prior_utf8_then_wide_for_quotes_unicode_and_spill`
  (`src/engine/tests.rs`).

**Not compared directly.** The tree holds no test that compares the
Antigravity streaming decision with a parsed reference decision, none that
compares the PowerShell span walk with a whole-payload parse of the same
input, and none that names the bulk, dead-sink and run forms below as its
own subject; those forms are covered through the verdict comparisons above.
These are stated gaps, not claims of coverage.

The forms, as they now stand:

**The bulk run of a discarding sink.** In `Scanner::string`
(`src/hook/scanner.rs`), a sink that discards its characters (`Skip`, and
`KeyProbe` with no names) consumes the maximal plain run of the current
window whole when the run is valid 8-bit Unicode Transformation Format (UTF-8) as it stands. A run that the
whole-run validation refuses, because of an invalid byte or a scalar split
by the window edge, falls back to the per-byte path without consuming
anything, so invalid input is rejected exactly where the per-byte path
rejects it. The collecting sink of the Antigravity scan (`Capture`, which
holds the one `CommandLine` a rewrite needs) takes the same validated run as
one slice: a valid run starts and ends at a scalar boundary, so the
collected text is the text that per-character delivery produces.

**The dead-sink bulk path.** A sink that can no longer change its answer
(`EnvelopeCheck` once dead, `KeyProbe` once every named slot is dead,
`WatchKey` once every slot is dead under both spellings, `MatchSink` once not
alive) reports `takes_bulk` in that state, so the rest of its string is
validated whole instead of being decoded into an answer that cannot change.
Each such sink's readers consult only its live state, and `push_char` on a
dead sink changes nothing a reader can see.

**The envelope run forms.** A live `EnvelopeCheck` takes a validated plain
run for run processing at three stages, on the same terms as the bulk run:
the payload stage (`PayloadCheck::push_payload_run`), the timeout stage
(`EnvelopeCheck::push_timeout_run`) and the two whitespace stages
(`push_whitespace_run`). Each consumes only the prefix that its stage
treats uniformly and leaves the first character that is not part of it, and
every byte after it, to the per-character path. The payload form processes
the whitespace-free prefix in quartets taken from the run's bytes, split at
the first decoded whitespace character by `char::is_whitespace` (the full
Unicode set, never a space-byte test), and carries its group, padding and
total state across window edges. The timeout form feeds the ASCII
digit-and-point prefix through the same `TimeoutCheck::push_char` that the
per-character path feeds. The whitespace form reports the maximal
decoded-whitespace prefix, testing each character with `char::is_whitespace`
at its own position. Each run is validated once, in the scanner, and the
validated text is handed to the check, which repeats no validation. Each
form stops at the step that settles the check, and the unconsumed rest goes
through the bulk path.

**Settling from the sub-checkers.** `TimeoutCheck::settled_false` and
`PayloadCheck::settled_false` name the states that are final under every
continuation: for the timeout, a bad character, a whole part past the cap by
a whole unit, the 86400 boundary with its fraction already past the rounding
bound, and a zero whole part whose fraction is already below the smallest
subnormal's half; for the payload, a non-alphabet byte, a byte after
padding, a third `=`, a decoded byte the UTF-8 decoder refused, and a
decoded NUL (null) character. The envelope check sets its dead flag from these predicates at
every feed site, so the rest of such a string is validated whole instead of
fed through the sub-checker to the end of a string that may run to the input
cap. `envelope_remainder`, the whole-string tail that the segment forms
share, returns false at the feed on which `settled_false` first stands.

**The timeout check's bulk step.** `TimeoutCheck::push_run` takes the rest
of a run in three states of a live, unsettled check past its kept prefix:
in the fraction phase with both rounding comparisons already decided, the
maximal ASCII digit run; in the whole phase with no significant digit yet,
the maximal zero run; and in the fraction phase at or past place 341, the
maximal zero run. Each step adds the run's length to the byte count and to
the phase's one digit count and changes nothing else.

**The structural whitespace skip and the number runs.** `Scanner::ws`
consumes each window's maximal prefix of the grammar's four whitespace bytes
(space, tab, line feed, carriage return) and refills only when a whole
window was whitespace. `Scanner::number` consumes the maximal digit prefix
of the window in the three shapes where a digit is a self-loop (`Whole`,
`Fraction`, `ExponentDigits`), and the maximal token-byte prefix once the
shape is `Dead`; every other byte takes the per-byte transition. In each
case the offset left behind, the fills, the budget spent and the end-of-input
and failure states are those of the per-byte walk. The whole-string parser
(`Parser::ws` and the number token in `src/hook/json.rs`) consumes the same
runs with a slice scan for the first byte outside the run's set.

**The escape delivery.** A `\u` escape's decoded character is delivered
itself when the UTF-8 decoder stands at a scalar boundary, and the string is
rejected at once when the decoder stands mid-scalar. This equals encoding
the character and feeding its bytes through the decoder: at a boundary that
produces exactly the character and leaves the decoder at a boundary, and
mid-scalar the first byte of an encoding is never the continuation byte the
decoder waits for, so the first feed already fails.

**The Base64 forms.** `base64_decode` and `command_text_is_valid`
(`src/base64.rs`) take whole quartets with `as_chunks::<4>()`, shifting the
four values into one group and emitting its three bytes at once; the partial
group that a length in whole quartets allows is accumulated exactly as a
per-byte walk accumulates it. The encoders emit a full group's four
characters without testing the position per character. Trailing `=` padding
is counted only up to 3, because the only facts read from it are 0, 1, 2 and
more than 2. `command_text_is_valid` returns false at the quartet that sets
a refused UTF-8 byte or a NUL, since both flags are sticky and either
settles the answer.

**The fused command acceptance.** `nonempty_without_nul` settles both halves
of a command's acceptance, a non-whitespace character and no NUL, in one
pass: it returns at the first non-whitespace character after making the one
remaining test as a byte scan for NUL. A NUL is the single byte 0x00 and no
multi-byte character contains such a byte. The separator test of
`engine::which` is fused the same way: one byte pass for `/` or `\`, both
ASCII.

**The segment forms.** The rewriting vendors' envelope paths are matched as
segment walks over borrowed text (`PathSet` carrying the envelope paths, with
a segment-prefix `envelope_for`), and wrapper comparisons are made on
borrowed segments (`WrapperSpec`, with `first_wrapper` the only built
string).

**The Antigravity and PowerShell streams.** `antigravity_scan`
(`src/plugins/antigravity.rs`) streams the payload and `antigravity_decision`
decides from the scan alone; the
payload is never materialised and the only string held is the one
`CommandLine` a rewrite needs. `powershell_payload_facts`
(`src/plugins/powershell_auto.rs`) walks the payload with the streaming
scanner through a capturing reader and records two facts: the bytes of the
last `tool_input` value, and whether the last `permission_mode` is
`bypassPermissions`. Only that value is then parsed into a tree, because the
rewrite refills its command slot. `arm_capture` seeds the capture from the
unread part of the scanner's window, which is exactly the span's
already-fetched prefix, so no whole-payload side copy is kept. Every other
value is skipped by shape, and a repeated or differently spelled watched key
is rejected so that the host and the hook cannot select different values.

**The reap's test order.** `State::release` (`src/extend/state.rs`) tests a
hold's membership in the job's process list, by an in-place binary search
over the list that the reap's one query fetched, before its zero-timeout
aliveness poll. A hold that the list no longer names is dropped on the
search alone, with no `WaitForSingleObject`. The retained set is unchanged,
because the tests are a conjunction of queries that are already
short-circuited (the poll is skipped for a hold whose time has run out, and
in `started_before`), so their order decides only which calls are made. When
the list is unreadable, the order is the poll first, then the per-hold job
query.

**The command-line renderer and the environment key test.** `command_line`
(`src/engine/resolve.rs`) counts each argument's pending backslash run and
writes it straight into the result, as `append_wide_arg` does: 2n+1
backslashes before an embedded quote, the run itself before any other
character, and the run doubled ahead of the closing quote when the argument
is quoted. `already_upper_ascii` (`src/engine/environment.rs`) decides in one
pass whether an environment entry's name needs an owned upper-case sort key,
refusing on the first byte that is at or past 0x80 or is ASCII lower-case.

[↑ Back to Contents](#contents)

## 4. Evidence tiers, and what is not measured

**Counted from source.** Section 2 is a count of the named native calls and
of the allocations that scale, read from the source of the version it
documents. A reader can recount any row from the function it names.

**Tested in the tree.** The behaviour that the counts and the equivalence
arguments rest on is held by the suites that
[CONTRIBUTING.md](CONTRIBUTING.md#build-and-test) describes. The Windows
build has native build and test jobs for x64 and Arm64 in
[the continuous integration (CI) definition](.github/workflows/ci.yml).

**Measured.** Elapsed time, cleanup, memory and processor use are measured by
the benchmark in [tests/benchmark](tests/benchmark/README.md), specified in
[SPEC_Benchmark.md](SPEC_Benchmark.md). The figures for 1.0.0 are not
recorded in this document. Each measured figure belongs to the revision,
launch context and workload that produced it. The benchmark's whole-slot
timing ends before the controller's independent Job drainage, which follows
it.

**Attribution.** A count does not price an operation, and the benchmark does
not price the operations of the census one by one. Neither locates a
difference between two programs in a particular function. Time is attributed
to a stage only from intervals taken on the same clock within the same
launch.

**Optional self-measurement.** With tracing enabled and a valid timing nonce,
`src/timing.rs` can emit a `PROCESS_GUARD_NATIVE_TIMING_V1` record for a
fixed run. Its timestamps come from the instrumented guard, so they are not
the controller's.

[↑ Back to Contents](#contents)

## 5. The claims discipline

Report correctness, latency, cleanup and resource use separately, for the
revision and launch context that were measured. Keep incomplete runs and
failed controls visible. Compare intervals within the same launch before
attributing time to a stage. A count settles what a path costs, counted; it
never settles which program is faster. A speed claim rests on a completed
benchmark session that meets the registered rule of
[SPEC_Benchmark.md](SPEC_Benchmark.md), and on nothing else.

[↑ Back to Contents](#contents)

## 6. Verification of this document

Each row of section 2 names the function it was counted from, and the
function names and file paths in this document are checked against the
source: a name that the source no longer holds is a defect of this document.
Section 2.3 states which of its counts are not current. For a numerical
replay of a benchmark session, use the ordered observations, executable
hashes and replay command that the session's record holds
(`windows_release_speed.py --replay DIRECTORY`).

[↑ Back to Contents](#contents)
