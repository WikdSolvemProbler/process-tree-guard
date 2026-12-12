# Measurement
<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

This page teaches the measurement method of process-tree-guard in summary. The full record stands in the repository file [MEASUREMENT.md](../MEASUREMENT.md), counted from the source of version 1.0.0. Speed in this set is a distance above a floor, not a race claim.

## Contents

- [The method](#the-method)
- [The floor](#the-floor)
- [Contexts](#contexts)
- [Results](#results)
- [Tiers of the results](#tiers-of-the-results)

## The method

Count the work of a path. A path cost is the native calls of that path and the allocations that scale with input size. A count settles what a path costs, in counted operations. A count does not settle a wall-clock race. State each measured result at its tier.

[↑ Back to Contents](#contents)

## The floor

The floor is the cost of a spawn-and-die guard with no added work. Measure the guard as a distance above that floor. A path that adds no call above the floor is at the floor. A path that adds a call states that call by name and by count.

[↑ Back to Contents](#contents)

## Contexts

Each principal path stands in its own context. The hook allow path streams the payload and counts its scan work. The run path counts its creation, wait, and teardown work. The extendable path counts its pipe and log work. The full record gives one table per path. The summary tables stand in the dropdown of the Results section.

[↑ Back to Contents](#contents)

## Results

The counted totals of the principal paths stand here, as counted from the source of version 1.0.0. The hook verdict path costs 18 native calls for the allow decision. The same path costs 21 native calls for the deny decision. The plain run path costs 43 native calls in its fixed core, from entry to process exit, with no thread created and one process spawned, the command itself. The first rows of the extendable path, its extension start in the form that a returning library call uses, cost 35 native calls. The start of the process-owning program also creates its worker threads before the command starts, so no total for that form stands here. Each total is a count of named calls from the source. No total here is a wall-clock result.

The measured speed results of version 1.0.0 stand in the release speed record:

[FINAL SET: figures and link]

Open the dropdown for the full results tables.

<details>
<summary>The full results tables stand in this dropdown.</summary>

The hook verdict path table stands first.

| Step (source) | Calls | Count |
|---|---|---|
| Hardening (`cli_process::enter` → `harden_self` → `deny_acl`, for the process object and the thread object) | `GetCurrentProcess` 1, `GetCurrentThread` 1, `GetKernelObjectSecurity` 2, `GetSecurityDescriptorDacl` 2, `SetKernelObjectSecurity` 2 | 8 |
| Console probes of the standard handles (`cli_process::probed_handle`, once per handle per invocation: each handle is probed at its own first use and kept in its own slot) | `GetStdHandle` 2, `GetConsoleMode` 2 (standard input and standard output; standard error is not used on this route) | 4 |
| The executable's own spelling (`hook::paths::stack_self_path`) | `GetModuleFileNameW` 1 | 1 |
| Standard input handle (`cli_process::standard_input`; the handle and the console verdict are the ones its slot cached, so neither a second fetch nor a second probe) | none | 0 |
| Payload reads (`hook::scanner::Scanner` over the raw standard input) | `ReadFile` per window fill | 2 at this size (see below) |
| The decision line (`cli_process::write_stdout_line`, byte form; its handle is the cached one above) | `WriteFile` 1 | 1 |
| Process exit (`diagnostics::cli_exit`) | `GetCurrentProcess` 1, `TerminateProcess` 1 (the guard itself) | 2 |
| **Total, allow** | | **18** |

The plain run path table stands second.

| Step (source) | Calls | Count |
|---|---|---|
| Entry hardening (`diagnostics::cli_exit` → `cli_process::enter` → `harden_self` → `deny_acl`, for the process object and the thread object; the same row the hook table counts) | `GetCurrentProcess` 1, `GetCurrentThread` 1, `GetKernelObjectSecurity` 2, `GetSecurityDescriptorDacl` 2, `SetKernelObjectSecurity` 2 | 8 |
| Automatic-name check (`dispatch::entry_full` / `dispatch::entry_deadline` → `auto_by_name`, the stack form; the contain and gate entries make no such check) | `GetModuleFileNameW` 1 | 1 |
| Job setup (`engine::run_job_core`) | `CreateJobObjectW` 1, `SetInformationJobObject` 1 | 2 |
| Standard handles (the handle loop in `run_job_core`. A process-owning invocation captures each raw handle once. It reads the console mode of standard output and standard error before cleanup. Passing stdin through needs only its handle. Only returning library calls duplicate the handles.) | `GetStdHandle` 3, `GetConsoleMode` 2 (standard output and standard error), `SetHandleInformation` 3 (one per distinct handle) | 8 |
| Owner, the parent only (`engine::watched_owner_handles` and `engine::parent_process_id_on` in `src/engine/owners.rs`; the one pseudo-handle fetch serves both the creation-time read of this process and the parent query through it) | `GetCurrentProcess` 1, `GetProcessTimes` 2, `NtQueryInformationProcess` 1, `OpenProcess` 1 | 5 |
| Console probe (`cli_process::Console::probe`) | `CreateFileW` 1 (the `CONIN$` device opens; 2 when `CONIN$` fails, whether `CONOUT$` then opens, so the probe succeeds with input missing, or neither console device opens) | 1 |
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

The extendable run path table stands third.

The extension-start rows below describe the lazy form, which a returning library call uses: one serve thread and the job monitor start with the extension, and each further serve thread starts when the previous one takes its first connection. The start gates of the started threads are Rust channels and make no native call, so they have no row. The process-owning program instead prepares its four serve threads, its monitor, its accounting worker and its audit writers before the command is created, and hardens each of them. Its thread creations, channel wakeups and worker hardening are not in these rows, so no total here is a count for that form. The rows have not otherwise been recounted for 1.0.0.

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
| Side (source) | Calls | Count |
|---|---|---|
| Server: accept (`extend::accept`, the overlapped connect completes pending) | `ResetEvent` 1 (the connect's event, reset before the connect is posted), `ConnectNamedPipe` 1, `GetLastError` 1, `WaitForMultipleObjects` 1, `GetSystemTimePreciseAsFileTime` 1, `GetOverlappedResult` 1 | 6 |
| Server: who the client is (`extend::handle_client`, `extend::arrive`, `Process::open`) | `GetNamedPipeClientProcessId` 1, `OpenProcess` 1, `GetProcessTimes` 1, `QueryFullProcessImageNameW` 1, `IsProcessInJob` 1, `GetTickCount64` 1 (the rate admission's clock) | 6 |
| Server: the request (`Io::read` in `src/extend/serve.rs`, finished by `finish_io`) | `ResetEvent` 1, `ReadFile` 1, `GetLastError` 1 (the pending finish reads the error state before it waits), `WaitForMultipleObjects` 1, `GetOverlappedResult` 1 | 5 |
| Server: the decision (`extend::client_gone`, `extend::evaluate`) | `PeekNamedPipe` 1, `WaitForSingleObject` 1 (the aliveness poll of `started_before`), `GetTickCount64` 1 (the grant's clock), `SetEvent` 1 (the wake) | 4 |
| Server: the reply (`Io::write`, finished by `finish_io`) and the disconnect (`extend::serve`) | `ResetEvent` 1, `WriteFile` 1, `GetLastError` 1 (the pending finish, as in the request), `WaitForMultipleObjects` 1, `GetOverlappedResult` 1, `DisconnectNamedPipe` 1 | 6 |
| **Server total per grant** | | **27** |
| Client: connect and exchange (`extend::connect`, `extend::exchange` in `src/extend/client.rs`, finished by `finish_io`) | `CreateFileW` 1, `SetNamedPipeHandleState` 1, `WriteFile` 1, `ReadFile` 1, `ResetEvent` 2 (the exchange event is thread-local: created once per thread and reset before each phase, not created and closed per exchange), `GetLastError` 2 (the pending finish of each phase, before its wait), `WaitForMultipleObjects` 2 (one per overlapped finish), `GetOverlappedResult` 2, `CloseHandle` 1 (the pipe) | 13 |

</details>

[↑ Back to Contents](#contents)

## Tiers of the results

A counted result is a source count, not a platform run, and no count is a speed result. Measured speed comes only from the benchmark tools of [Testing and Benchmark](Testing-and-Benchmark.md), and each measured result carries the tier of the platform that ran it. The Windows programs are tested on Windows 11 and built for Windows 10 and later; no page in this set states an execution number for a platform that did not run it.

[↑ Back to Contents](#contents)
