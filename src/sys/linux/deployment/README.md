<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

# Linux separate-service deployment

## Contents

- [The archive](#the-archive)
- [Inactive files](#inactive-files)
- [Delegation policy](#delegation-policy)
- [Explicit unit-reference authorization](#explicit-unit-reference-authorization)
- [Resource limits](#resource-limits)
- [Build from source](#build-from-source)
- [Verify a deployed client](#verify-a-deployed-client)
- [Limits](#limits)

This document states what the opt-in separate-service archive contains and what an administrator must configure before the service can run a command. Nothing in the archive installs a daemon, a package, a sudoers rule or a permanent listener. The default Linux guard stays disabled.

[↑ Back to Contents](#contents)

## The archive

The archive holds the service executable, three client entry points and inactive deployment files, with a `SHA256SUMS` file that covers them.

- `process-tree-guard-root` is the systemd service executable. The supplied unit runs it as `/usr/libexec/process-tree-guard-root --service`, and its only accepted role is `--service`.
- `process-tree-guard`, `ptg` and `process-tree-guard-client` request a finite deadline in the separate service context. Each requires `--separate-service-context` as its first argument. A client without that acknowledgment refuses with exit code 125 and runs nothing.
- `deployment/process-tree-guard.socket`, `deployment/process-tree-guard@.service` and `deployment/50-process-tree-guard-ref.rules.in` are inactive files. Deployment requires administrative configuration.

The executables are built from `src/bin/process-tree-guard-linux-client.rs` and `src/bin/process-tree-guard-linux-root.rs`. They are product source entry points, not installed services and not a test framework.

[↑ Back to Contents](#contents)

## Inactive files

The socket and the service unit are exact runtime configuration sources and carry no installation hooks. The service checks its own effective configuration. A drop-in that changes the exact reviewed values is therefore refused, not tolerated.

| Setting | Value |
|---|---|
| Socket path | `/run/process-tree-guard/activate.sock`, a sequential packet socket with `Accept=yes`, mode `0666`, at most 64 connections |
| Instance | One service instance for each accepted connection, `Type=notify`, `NotifyAccess=main`, run as `root` with `NoNewPrivileges=yes` |
| Executable | `/usr/libexec/process-tree-guard-root --service` |
| Control group | `Delegate=yes` with `DelegateSubgroup=supervisor`, `KillMode=control-group` and `SIGKILL` as the kill signal |
| Start and stop | `TimeoutStartSec=20`, `TimeoutStopSec=5`, `RuntimeMaxSec=86430` |
| Runtime directory | `RuntimeDirectory=process-tree-guard/%n`, mode `0755`, removed when the instance stops |

`RuntimeMaxSec` is a static ceiling. The longest deadline the guard accepts is 86,400 seconds, and the ceiling leaves 30 seconds beyond it. The request carries the deadline of the invocation itself.

[↑ Back to Contents](#contents)

## Delegation policy

The protected policy `/etc/process-tree-guard/delegation.policy` decides who may use the service. The service denies every request unless the policy explicitly grants the numeric user identifier of the authenticated caller. The file is at most 4096 bytes. It holds the line `PTG-DELEGATION-1`, the line `context separate-service`, and then 0 to 64 lines of the form `uid N`. `N` is a canonical decimal from 1 to 4294967294, and the lines are in strictly increasing order.

The service refuses comments, carriage returns, unknown text, duplicates and wildcards. An empty list grants nobody.

The service holds the protected, root-owned directory and file chain and the exact bytes. The caller must be granted before the service signals readiness, opens its private listener or provisions anything. The service revalidates the same held snapshot before provision, before it creates the payload and before it gives the permit. A change to the policy refuses later admission. It does not revoke a run that is already executing.

[↑ Back to Contents](#contents)

## Explicit unit-reference authorization

The inactive template `50-process-tree-guard-ref.rules.in` grants nothing until an administrator configures both constants in it. It is a separate capability from the delegation policy, which controls numeric caller admission. The archive does not install or configure the rule. Compatible polkit and systemd support must already exist on the host.

The rule accepts only the action `org.freedesktop.systemd1.manage-units` with the verb `ref`. It accepts that action for the configured account and a canonical unit name `process-tree-guard@COUNTER-PID-UID.service`. The counter is an unsigned 32-bit number. The process identifier (PID) is from 2 to 2147483647 and equals the trusted PID of the subject. The user identifier (UID) is from 1 to 4294967294 and equals the configured decimal string. Every match consumes the whole input.

The rule denies a malformed, overlong, out-of-range or unconfigured product request. Other actions, verbs and units receive no grant from this rule. The answer is not cached.

Polkit reports the subject user name and the PID, not the numeric UID. Before an installation, the administrator must use trusted account information to prove that the configured user name maps exactly to the selected numeric UID. The administrator must regenerate the rule when an account is renamed or remapped. The rule alone does not attest a numeric UID.

For a deployment, render only the two constants, with proper string escaping, and review the exact bytes. The intended path is `/etc/polkit-1/rules.d/50-process-tree-guard-ref.rules`, as a root-owned regular file of mode `0644`. It must stand in a protected, root-owned directory chain with no symlinks and no group or other write.

Do not replace an existing unknown file. Verify that the rule loaded and that a narrow positive and a narrow negative authorization behave as intended. Rules are ordered, so an earlier rule can decide first. Do not restart or install polkit automatically.

To revoke, remove only that exact file after you check its identity and digest. Then verify the removal and that a future request is refused. Revocation affects future grants. An existing reference persists until the same sender releases it or disconnects.

The rule matches any counter value, so it does not limit how many references one authorized caller can hold. The references retain manager objects while they live.

[↑ Back to Contents](#contents)

## Resource limits

The service reads all 16 numeric resource limits from the process entry of the authenticated original caller before it starts a payload. It applies the lower of the value observed for the caller and the value the child inherits from the service. It verifies each change while the child credentials are still protected. A payload can later adjust its soft limits within the resulting hard limits.

The service must be allowed to read the limits file of the requester. An unavailable or invalid file causes a refusal before any payload exists. The kernel can still refuse payload setup or execution under the resulting limits. These caps do not preserve the resource accounting context of the caller. The seccomp, Linux security module, Landlock and control group ancestry follow the context of the service.

[↑ Back to Contents](#contents)

## Build from source

Use native x86-64 or Arm64 GNU's Not Unix (GNU) Linux with Rust 1.88 or later, `cc` and `ar`. Build the root and client binaries with the Cargo feature `linux-separate-service`.

```sh
cargo build --release --features linux-separate-service --bin process-tree-guard-root --bin process-tree-guard-client
```

The Cargo alias `cargo install-linux-service` builds and installs the four Linux executables. Cargo packages the C sources, the headers and the deployment files, and the build script compiles the native archive. The wiki page [Linux Components](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Linux-Components#separate-service) states the full build and archive verification steps. The folder `wiki/` at each tag holds the pages of that release.

[↑ Back to Contents](#contents)

## Verify a deployed client

On an already deployed system, an authorized user can verify the client with `/usr/bin/true`.

```sh
process-tree-guard-client --separate-service-context --timeout 10 -- /usr/bin/true
```

A deployment that is not configured, or a caller that is not granted, refuses with exit code 125 and runs nothing.

[↑ Back to Contents](#contents)

## Limits

- The default Linux guard stays disabled. The separate service runs a command in the execution context of the service. A transparent caller context is not provided.
- The administrator who deploys the files is responsible for three things:
  - the privileged lifecycle of a configured host;
  - the live loading of the polkit rule and its grants;
  - any Linux kernel version outside the reviewed families named in the source.
- An exit code of 124 means the deadline ended the run. An exit code of 125 means a guard error or a result that could not be confirmed.

[↑ Back to Contents](#contents)
