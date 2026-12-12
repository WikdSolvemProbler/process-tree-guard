<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

# src/sys/linux

## Contents

- [src/sys/linux](#srcsyslinux)
- [Ordinary library](#ordinary-library)
- [Separate service](#separate-service)
- [Source layout](#source-layout)
- [Current x86-64 runtime evidence](#current-x86-64-runtime-evidence)
- [Arm64](#arm64)
- [What stays open](#what-stays-open)

Linux has two opt-in execution paths. The default command line stays disabled on Linux, and the backend selector in `src/sys/mod.rs` refuses a Linux build that enables neither feature. The source itself states that selection of a Linux backend remains disabled.

| Cargo feature | Targets | Execution context |
| --- | --- | --- |
| `linux-ordinary-library` | x86-64 GNU's Not Unix (GNU) Linux | The enrolled caller's context. A matching helper runs for each invocation. |
| `linux-separate-service` | Native x86-64 and Arm64 GNU Linux | A configured systemd service. Every client call requires `--separate-service-context`. |

[↑ Back to Contents](#contents)

## Ordinary library

[Manual and Auto](ordinary.rs) capture the original owner handles and a finite deadline. [Manual](../../../README.md#opt-in-linux-ordinary-component) watches the parent. Auto watches the chain through process identifier (PID) 1. Both require an enrolled, single-threaded child subreaper with exclusive custody of its child waits.

The [native code](ordinary) starts the helper, supervises the command in its control group and checks the original waits and the retirement record. It installs no daemon. Build and deploy the helper with the library that produced it. On `Unconfirmed`, retain independent supervision until the original helpers and descendants have exited and the caller has recovered child-wait custody. An empty control group alone cannot establish those facts.

The root README states the build, the helper installation, the enrollment policy file and the caller requirements.

[↑ Back to Contents](#contents)

## Separate service

The [client](client.rs) submits a request to the [service](root_main.rs). Installation alone leaves the service inactive. See the [build instructions](../../../README.md#opt-in-linux-separate-service-components) and the [deployment requirements](deployment/README.md).

The service admits a request only when the numeric user identifier of the authenticated caller is granted in the protected delegation policy. The default policy grants nothing. The command-line client sets `NoNewPrivs` on its own process only. The library entry for an acknowledged call requires `NoNewPrivs` to be set already and never changes the policy of its caller. The client refuses with exit code 125 when its first argument is not `--separate-service-context`.

[↑ Back to Contents](#contents)

## Source layout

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
| `ordinary.rs` and [ordinary](ordinary) | The ordinary component: the Rust entry points, and the native caller, helper, enrollment, lease, request and lifecycle code in C. |
| [deployment](deployment/README.md) | The inactive deployment files of the separate service: the socket and service units and the polkit rule template. |

[↑ Back to Contents](#contents)

## Current x86-64 runtime evidence

Continuous integration runs these Linux checks on x86-64 GNU Linux with the declared minimum Rust version:

- The fixture input and output tests of `tests/support/test_linux_fixture_io.py`, as an ordinary user.
- A check that a default Linux library build stops with the single intended backend-refusal error.
- The build and installation of the four separate-service programs, and the release-mode client tests.
- A check that each of the three client entry points returns 125 with the expected diagnostic before activation, for a missing acknowledgment and for a missing program.
- The build of the ordinary library, the helper and the public Application Programming Interface (API) consumers in `tests/linux/ordinary/`, with a recorded build receipt and checksums. Two native C checks run: `check_descriptor_limit.c` for the descriptor limit and `check_exec_result.c` for the result record of a failed `execve`.
- The packaging of the separate-service archive and of the ordinary archive, each with a checksum file.

The public API consumers are built and recorded by continuous integration but not executed there, because they need an enrolled host. The privileged lifecycle of a configured service, the live polkit authorization and the ordinary helper on an enrolled host are checked by an administrator who deploys the files, not by this repository. Each runtime result applies to the build and the kernel it was observed on.

At activation the service reads the host setting `fs.suid_dumpable` and accepts 0 or 2. With 2 it also requires a reviewed kernel release family, 5.14 or 6.8, the protected current service executable, and a readable hard core-size limit of at least 1.

[↑ Back to Contents](#contents)

## Arm64

The separate-service components build natively on Arm64 GNU Linux with the same Cargo alias. The build script refuses a cross build of the service. The ordinary library requires x86-64. Continuous integration runs its Linux checks on x86-64 only, so no Arm64 Linux check runs in the workflows of this repository.

[↑ Back to Contents](#contents)

## What stays open

- The default Linux backend stays disabled. A transparent caller context is not provided: the separate service runs a command in the context of the service, and the numeric resource limits of the caller are applied as caps and do not preserve the resource accounting of the caller.
- The Linux compatibility floor is not stated beyond the reviewed kernel families above.
- Whole-command speed against other tools is not claimed for Linux.

[↑ Back to Contents](#contents)
