<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

# src/sys/windows

## Contents

- [src/sys/windows](#srcsyswindows)
- [Files](#files)
- [Linking](#linking)

This folder holds the parts of the Windows backend that stand as their own files. The backend module `src/sys/windows.rs` holds the declarations: the types, the constants, the `extern` blocks, the interface tables bound at run time from the system folder, and the small owned wrappers. Windows is the proven backend at this version. The programs are tested on Windows 11 and built for Windows 10 and later, on x86-64 and Arm64.

**Belongs here:** The random-number part, the text-encoding part and the test-only declarations of the Windows backend.

**Does not belong here:** Declarations for any other system. No other system has a backend at this version.

[↑ Back to Contents](#contents)

## Files

| File | Subject |
|---|---|
| `rng.rs` | The system random generator: `RtlGenRandom`, resolved from the system folder at first use and retained for the process. |
| `encoding.rs` | The encoding of Windows operating system text to 16-bit Unicode Transformation Format (UTF-16) units without replacing unpaired surrogates. |
| `test_api.rs` | Native functions that Windows test fixtures use. It is compiled only for tests. |

[↑ Back to Contents](#contents)

## Linking

An ordinary run imports its security and registry calls through Application Programming Interface (API) set contracts, which Windows resolves at load time, so an ordinary run does not load `advapi32.dll`. The few calls that remain in `advapi32.dll` are delay-loaded by `build.rs` and load that library on first use. The self-hardening of a process-owning run uses `GetKernelObjectSecurity` and `SetKernelObjectSecurity` through the contract for the security base. The approval code binds `credui.dll`, `ole32.dll` and `advapi32.dll` at run time, so a program that can never ask carries no credential import.

**Next:** The wiki [Platform Support](../../../wiki/Platform-Support.md) page states the tier of each backend and named place.

[↑ Back to Contents](#contents)
