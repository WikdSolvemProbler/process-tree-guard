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

Each principal path stands in its own context. The hook allow path streams the payload and counts its scan work. The run path counts its creation, wait, and teardown work. The extendable path counts the start of its extension. The full record gives one table per path. The summary tables stand in the dropdown of the Results section.

[↑ Back to Contents](#contents)

## Results

The counted totals of the principal paths stand here, as counted from the source of version 1.0.0. The hook verdict path costs 18 native calls for the allow decision. The same path costs 21 native calls for the deny decision. The plain run path costs 43 native calls in its fixed core, from entry to process exit, with no thread created and one process spawned, the command itself. The start of the extension of an extendable run costs 29 native calls in the form that a returning library call uses. It costs 50 in the process-owning program, which starts and hardens its worker threads before the command starts, and each of its audit writers adds 3. The record counts no other part of the extendable path. Each total is a count of named calls from the source. No total here is a wall-clock result.

The measured speed results of version 1.0.0 stand in the release speed record:

The final set of 1.0.0 ran on Saturday, 12DEC2026, on one Windows 11 x64 laptop on mains power, with 1,032 blocks per context, and passed every condition of the registered release rule: the identical-build control, no slowdown against the previous shipping guard, the budget against Nuewframe 1.0.0, and a demonstrated lead over SysPrims 0.5.1 and ProcessKit 0.3.4. The contingent rule for 1.x was not applied, because no release session failed the Nuewframe budget. The two release sessions measured the guard against Nuewframe as follows.

| Session | Context | Guard median (ms) | Nuewframe median (ms) | Guard minus Nuewframe, median (ms) | Simultaneous 95% | Guard minus Nuewframe, 95th percentile (ms) | Simultaneous 95% |
|---|---|---:|---:|---:|---|---:|---|
| release-1 | `DETACHED` | 22.13 | 23.20 | -1.072 | [-1.241, -0.901] | -1.175 | [-2.079, 0.223] |
| release-1 | `NO_WINDOW` | 34.90 | 35.79 | -0.892 | [-1.093, -0.698] | 1.037 | [-1.311, 3.549] |
| release-2 | `DETACHED` | 21.63 | 22.86 | -1.236 | [-1.434, -1.031] | -1.593 | [-2.219, -0.846] |
| release-2 | `NO_WINDOW` | 34.26 | 35.54 | -1.277 | [-1.480, -1.047] | -1.872 | [-4.628, 1.432] |

Against the previous shipping guard the guard's median was lower by 2.260 to 2.581 ms, every interval below zero. Against SysPrims its median was lower by 7.328 ms (`DETACHED`) and 7.372 ms (`NO_WINDOW`), and against ProcessKit by 15.934 and 16.087 ms. Every session, with its rows, its intervals and the SHA-256 of every program, is in [the release 1.0.0 review record](https://github.com/WikdSolvemProbler/process-tree-guard/blob/main/tests/benchmark/release-1.0.0/data-room/README.md).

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

The extendable run path table stands third. It counts the start of the extension only. The start has two forms. A returning library call starts one serve thread, the job monitor and the worker for due notices, and hardens none of them. The process-owning program starts four serve threads, the monitor, the worker for due notices and its audit writers before the command is created, and hardens each of them.

| Step (source) | Calls | Count |
|---|---|---|
| The log path check (`open_log` → `check_log_path` → `require_disk_file` in `src/extend/log.rs`) | `GetFileType` 1 | 1 |
| The channel name (`channel_name` → `sys::secure_random_16`, first use in the process) | `LoadLibraryExW` 1, `GetProcAddress` 1, `GetModuleHandleExW` 1, and the generator call itself (`SystemFunction036`) 1 | 4 |
| The deadline base (`Extension::start` → `tick`) | `GetTickCount64` 1 | 1 |
| The wake and stop events (`create_events_with`) | `CreateEventW` 2 | 2 |
| The pipe instances (`create_pipes` in `src/extend/descriptor.rs`, including `current_user_sid`) | `GetCurrentProcess` 1, `OpenProcessToken` 1, `GetTokenInformation` 1, `ConvertSidToStringSidW` 1, `LocalFree` 1, `CloseHandle` 1 (the token), `ConvertStringSecurityDescriptorToSecurityDescriptorW` 2, `CreateNamedPipeW` 4, `SetKernelObjectSecurity` 4, `LocalFree` 2 | 18 |
| The completion port (`Extension::start`) | `CreateIoCompletionPort` 1, `SetInformationJobObject` 1 | 2 |
| **Subtotal, both forms** | | **28** |
| The operation event of each serve thread (`ServerRequest::new` in `src/extend/serve.rs`) | `CreateEventW` 1 for each serve thread | 1 or 4 |
| Hardening of the six threads started here, process-owning program only | `GetKernelObjectSecurity` 6, `GetSecurityDescriptorDacl` 6, `SetKernelObjectSecurity` 6 | 18 |
| **Total at the start, returning library call** | | **29** |
| **Total at the start, process-owning program, before its audit writers** | | **50** |

The record gives no count for the supervisor's passes, for a grant, for the hold of a returning library call or for the shutdown. The number of calls in a grant depends on how many wait passes the answer of the other side takes.

</details>

[↑ Back to Contents](#contents)

## Tiers of the results

A counted result is a source count, not a platform run, and no count is a speed result. Measured speed comes only from the benchmark tools of [Testing and Benchmark](Testing-and-Benchmark.md), and each measured result carries the tier of the platform that ran it. The Windows programs are tested on Windows 11 and built for Windows 10 and later; no page in this set states an execution number for a platform that did not run it.

[↑ Back to Contents](#contents)
