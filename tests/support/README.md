<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

# tests/support

## Contents

- [tests/support](#testssupport)
- [Files](#files)

This folder holds the test helper programs and their support code. One helper stands in for every child process the tests need.

**Belongs here:** The `testkit` helper source, the test code that the integration targets include, and the Linux fixture input and output helper.

**Does not belong here:** Product code. The helpers are built only for a test run and never ship as programs.

Cargo builds `testkit` and `testkit-headless` only when a test run turns the `testkit` feature on. `cargo build` and `cargo install` never build them.

[↑ Back to Contents](#contents)

## Files

| File | Subject |
|---|---|
| `testkit.rs` | The helper process of the tests. The first argument selects the subcommand: sleepers, exit codes, standard stream relays, argument reporters, markers that record their process identifier, wide and deep process trees, bulk output, calls of the library, requests to an extendable run, an owner that leaves when told, and a guard run on a window station or in a pseudo console that nobody can see. A usage error exits with 97. |
| `testkit-headless.rs` | The same workloads as a program of the Windows subsystem, which allocates no console. The benchmark tools use it. |
| `shared_process_behavior.rs` | Process behavior cases that platform-specific test drivers share. |
| `suspension.rs`, `thread_acl_probe.rs` | Test control through handles acquired before the guard hardens itself, and the probe of the access list of a thread. |
| `quiet_command.rs` | Process creation for tests that preserves the console attachment of the caller and allocates no console for a caller without one. The library also includes it for its own tests. |
| `windows-error-mode.ps1` | Dot-source it before an unattended Windows test or build child. It sets the error mode of the process, which children inherit while they load, to suppress error dialogs, and it fails if the mode cannot be set. It changes no registry setting, exit status, captured stream or deadline. |
| `linux_fixture_io.py`, `test_linux_fixture_io.py` | Linux-only input and output for a separately authorized, finite fixture controller, and its offline tests. The descriptor model runs on any system. Continuous integration runs the tests as an ordinary Linux user. |

**Next:** The [tests README](../README.md) states the test layout.

[↑ Back to Contents](#contents)
