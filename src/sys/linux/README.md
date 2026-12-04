# Linux

Linux has two opt-in execution paths. The default CLI remains disabled.

| Cargo feature | Targets | Execution context |
| --- | --- | --- |
| `linux-ordinary-library` | x86-64 GNU Linux | The enrolled caller’s context. A matching helper runs for each invocation. |
| `linux-separate-service` | Native x86-64 and Arm64 GNU Linux | A configured systemd service. Every client call requires `--separate-service-context`. |

## Ordinary library

[Manual and Auto](ordinary.rs) capture the original owner handles and a finite deadline.
[Manual](../../../README.md#opt-in-linux-ordinary-component) watches the parent.
Auto watches the chain through PID 1. Both require an enrolled, single-threaded
child subreaper with exclusive custody of its child waits.

The [native code](ordinary) starts the helper, supervises the command in its
cgroup and checks the original waits and retirement record. It installs no
daemon. Build and deploy the helper with the library that produced it.
On `Unconfirmed`, retain independent supervision until the original helpers
and descendants have exited and the caller has recovered child-wait custody.
An empty cgroup alone cannot establish those facts.

## Separate service

The [client](client.rs) submits a request to the [service](root_main.rs).
Installation alone leaves the service inactive. See the
[build instructions](../../../README.md#opt-in-linux-separate-service-components)
and [deployment requirements](deployment/README.md).

## Current x86-64 runtime evidence

The [ordinary API results](../../../README.md#opt-in-linux-ordinary-component)
cover deadlines, owner loss, command status, signals, exec refusal and inherited
context. The [benchmark](../../../tests/benchmark/README.md#linux-argument-preparation)
measures individual preparation steps. Whole-command superiority remains open.

The [separate-service observations](https://github.com/WikdSolvemProbler/process-tree-guard/blob/8aed22a25bab9192e2ed21ac7f060106c88a1351/src/sys/linux/README.md#current-x86-64-runtime-evidence)
include resource-limit checks and normal and deadline exits on the recorded
guest configurations. Each result applies to its named build and kernel.

## Normal exit on ARM64

The [native separate-service results](https://github.com/WikdSolvemProbler/process-tree-guard/blob/8aed22a25bab9192e2ed21ac7f060106c88a1351/src/sys/linux/README.md#normal-exit-on-arm64)
cover normal exit, ancestor loss, expiry and overlapping commands.
The ordinary library requires x86-64.

At `08f23f8`, a Windows `git archive` with `core.autocrlf=true` preserved
the Linux packaging script's LF line endings. A native ARM64 build produced
the same separate-service tarball as the build from Git blob bytes
(SHA-256 `7fb7ace8b0a39bd22b921edbb855ac8366ae68f36772e6c9d0176c70b73baa7b`).
All ten internal checksums matched. With deployment absent, the three packaged
client entry points returned 125 and the payload marker stayed absent.

[Earlier engineering notes and evidence](https://github.com/WikdSolvemProbler/process-tree-guard/blob/8aed22a25bab9192e2ed21ac7f060106c88a1351/src/sys/linux/README.md) ·
[Remaining Linux release requirements](https://github.com/WikdSolvemProbler/process-tree-guard/issues/2)
