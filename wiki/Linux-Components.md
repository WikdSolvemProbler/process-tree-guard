# Linux Components
<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

This page answers what the two opt-in Linux components are and how an administrator builds, verifies and enrolls them. The default Linux backend stays disabled. [Platform Support](Platform-Support.md) states the evidence tier of each target.

## Contents

- [The two components](#the-two-components)
- [Separate service](#separate-service)
- [Ordinary library](#ordinary-library)
- [Administrator installation and enrollment](#administrator-installation-and-enrollment)
- [Caller requirements](#caller-requirements)
- [Outcomes](#outcomes)
- [Evidence and open points](#evidence-and-open-points)

## The two components

Linux has two opt-in execution paths. The default command line stays disabled on Linux. The backend selector in `src/sys/mod.rs` refuses a Linux build that enables neither feature. The source itself states that selection of a Linux backend remains disabled.

| Cargo feature | Targets | Execution context |
|---|---|---|
| `linux-ordinary-library` | x86-64 GNU's Not Unix (GNU) Linux | The enrolled caller's context. A matching helper runs for each invocation. |
| `linux-separate-service` | Native x86-64 and Arm64 GNU Linux | A configured systemd service. Every client call requires `--separate-service-context`. |

[Source Tree](Source-Tree.md#srcsyslinux) lists the source files of both components. [Contributing and Release](Contributing-and-Release.md#opt-in-linux-archives) states how the archives are built.

[↑ Back to Contents](#contents)

## Separate service

The [client](https://github.com/WikdSolvemProbler/process-tree-guard/blob/main/src/sys/linux/client.rs) submits a request to the [service](https://github.com/WikdSolvemProbler/process-tree-guard/blob/main/src/sys/linux/root_main.rs). Installation alone leaves the service inactive. The [deployment guide](https://github.com/WikdSolvemProbler/process-tree-guard/blob/main/src/sys/linux/deployment/README.md) states the administrator steps.

The service admits a request only when the protected delegation policy grants the numeric user identifier of the authenticated caller. The default policy grants nothing. The command-line client sets `NoNewPrivs` on its own process only. The library entry for an acknowledged call requires `NoNewPrivs` to be set already. It never changes the policy of its caller. The client refuses with exit code 125 when its first argument is not `--separate-service-context`.

### Get the verified archive

For the x86-64 GNU/Linux binaries, download the `process-tree-guard-x86_64-unknown-linux-gnu` artifact ZIP from the successful [continuous integration run](https://github.com/WikdSolvemProbler/process-tree-guard/actions/workflows/ci.yml) for your chosen commit. Compare the Secure Hash Algorithm 256-bit (SHA-256) hash of the ZIP with the `digest` of that artifact before you extract it. With the GitHub command-line interface (CLI), substitute the artifact identifier in `gh api repos/WikdSolvemProbler/process-tree-guard/actions/artifacts/ARTIFACT_ID --jq .digest`.

The verified ZIP holds `process-tree-guard-<version>-separate-service-x86_64-unknown-linux-gnu.tar.gz`. The artifact digest covers that tarball. The Windows release and its `SHA256SUMS` do not carry it. Extract the tarball, and run `sha256sum -c SHA256SUMS` in its top-level directory. This verifies the four executables, the deployment files and the license notices. Extraction leaves the service inactive.

The prebuilt x86-64 executables require the GNU/Linux loader `/lib64/ld-linux-x86-64.so.2`, glibc 2.34 or later, `libgcc_s.so.1`, and `libsystemd.so.0` exporting `LIBSYSTEMD_240`.

### Build from source

Use native x86-64 or Arm64 GNU Linux with Rust 1.88 or later, `cc` and `ar`. Run the commands below from the source root. The Cargo alias builds and installs the four Linux executables in the Cargo `bin` directory. Add `--root DIR` to stage them under `DIR/bin`.

```sh
cargo install-linux-service
cargo test --locked --release --features linux-separate-service --bin process-tree-guard-client -- --test-threads=1
```

The unfiltered binary selection of Cargo also includes the Windows deadline, hook and containment commands. The alias selects `process-tree-guard`, `ptg`, `process-tree-guard-client` and `process-tree-guard-root`. To build without installing, pass those four names with `--bin` to `cargo build --release --locked --features linux-separate-service`. The default `cargo run` target is `process-tree-guard`.

### Run a command

An administrator first configures the socket, the service account and the policy. After that, an invocation can use any of the three client names. For example, `ptg --separate-service-context --timeout 10 -- /usr/bin/true` runs the command in the execution context of the service. Each client requires that explicit acknowledgment. Installing the executables alone leaves the service inactive.

[↑ Back to Contents](#contents)

## Ordinary library

The experimental `linux-ordinary-library` feature exposes two unsafe Rust entry points. `ordinary_linux::run_manual` watches the original parent. `ordinary_linux::run_auto` watches every original ancestor through process identifier (PID) 1, up to 248 ancestors. Auto requires the whole chain to be visible and stable during capture. Both return a typed outcome. Both require a positive finite timeout up to `process_tree_guard::MAX_SECONDS` (86,400 seconds).

Manual and Auto capture the original owner handles and a finite deadline. Both require an enrolled, single-threaded child subreaper with exclusive custody of its child waits. The [native code](https://github.com/WikdSolvemProbler/process-tree-guard/blob/main/src/sys/linux/ordinary) starts the helper. It supervises the command in its control group and checks the original waits and the retirement record. It installs no daemon. Build and deploy the helper with the library that produced it.

### Get the ordinary tarball

For an x86-64 GNU/Linux build, download the ordinary tarball from the `process-tree-guard-x86_64-unknown-linux-gnu` artifact of the desired successful [continuous integration run](https://github.com/WikdSolvemProbler/process-tree-guard/actions/workflows/ci.yml). It contains the static helper, the matching Rust source crate and the source commit in `provenance.json`. Verify the artifact ZIP against its `digest`, as for the separate service above. Then verify the contents of the tarball before you give the helper to the administrator.

```sh
set -eu
stem=process-tree-guard-1.0.0-ordinary-x86_64-unknown-linux-gnu
tar -xzpf "$stem.tar.gz"
(cd "$stem" && sha256sum --check SHA256SUMS)
tar -xzf "$stem/process-tree-guard-1.0.0.crate" -C "$stem"
cd "$stem/process-tree-guard-1.0.0"
```

### Build the helper

Use the extracted crate directory as a Cargo path dependency with the `linux-ordinary-library` feature. Building the library requires the same native toolchain as a checkout build. Build inside finite process-tree supervision.

The component requires Rust 1.88 or later and GNU Compiler Collection (GCC) 13.3.0 targeting x86-64 GNU Linux. It also requires GNU ar, GNU ld, and the target glibc development headers and static libraries for linking the helper. Native x86-64 GNU Linux uses `gcc` and `ar` from `PATH`, unless both `PTG_ORDINARY_CC` and `PTG_ORDINARY_AR` name absolute tool paths.

On an Arm64 GNU Linux host, set both paths to the cross tools. Use a GCC that finds the x86-64 target sysroot and reports an absolute GNU ld path. When you cross-build, install the Rust `x86_64-unknown-linux-gnu` target. Also configure a compatible target linker for downstream Rust executables.

Run the script below from the extracted crate directory or the repository root. It uses `jq` to select the helper from this library build. It stages the helper in a fresh directory.

```sh
set -eu
stage=$(mktemp -d "${TMPDIR:-/tmp}/ptg-ordinary.XXXXXXXX")
package=$(cargo pkgid --locked)
cargo build --locked --release --lib --features linux-ordinary-library \
  --target x86_64-unknown-linux-gnu --target-dir "$stage/target" \
  --message-format=json-render-diagnostics > "$stage/build.jsonl"
out=$(jq -ers --arg id "$package" '
  map(select(.reason == "build-script-executed" and .package_id == $id
             and (.cfgs | index("ptg_linux_ordinary_build"))))
  | if length == 1 then .[0].out_dir else error("expected one ordinary build") end
' "$stage/build.jsonl")
install -m 0755 -- "$out/ordinary-linux-helper" "$stage/ordinary-linux-helper"
printf '%s\n' "$stage/ordinary-linux-helper"
```

Upgrade the helper and the library together. The caller rejects an incompatible private result record. For a natural stop, the record distinguishes a program exit of 125 from a failed `execve`, and it carries the original errno.

Ordinary callers inherit their eligible open descriptors, including standard streams. The library opens its own owner pidfds. The Cargo package includes the 33 [ordinary component source files](https://github.com/WikdSolvemProbler/process-tree-guard/blob/main/src/sys/linux/ordinary) regardless of feature selection. Cargo compiles those inputs and the separate helper only when the feature is enabled for the supported Linux target. Build and packaging leave helper deployment, caller enrollment and host settings to the administrator.

The default Linux backend remains disabled. The separate-service command-line interface above has a different deployment and execution context.

[↑ Back to Contents](#contents)

## Administrator installation and enrollment

The packaged and staged helper has mode `0755`. In root-controlled storage, verify the continuous integration artifact ZIP against the digest for the selected Actions run. Verify the helper against `helper_sha256` in its verified `provenance.json`. Compare it with the helper that the library build of the application produced. If the bytes differ, use the helper and digest from that trusted application build.

Install a fresh `root:root` regular file at `/usr/libexec/process-tree-guard/ordinary-linux-helper`. Verify its digest at that path before you set mode `04755`, which is the setuid bit with root as owner. The helper and policy directories must be `root:root` throughout. They must have no symlinks and no write bit for group or other.

Place the dedicated caller in a non-root cgroup-v2 domain with empty `cgroup.subtree_control`. From `/sys/fs/cgroup` to the domain, each directory and its `cgroup.procs` and `cgroup.threads` must be `root:root` with group and other writes disabled. Use one mount with no symlinks. Path components accept American Standard Code for Information Interchange (ASCII) letters, digits, dots, underscores and hyphens. The guard rejects empty components, `.` and `..`.

Install `/etc/process-tree-guard/ordinary-linux.v1` as a `root:root` regular file with mode `0644`. Substitute the nonzero real user identifier (UID) of the caller in decimal. Substitute the exact path after `0::` in the `/proc/self/cgroup` entry of the caller. Use three lines that each end with a line feed (LF), including the final line.

```text
PTG-ORDINARY-LINUX-V1
uid=2000
cgroup=/system.slice/example.service/guarded
```

[↑ Back to Contents](#contents)

## Caller requirements

A dedicated caller can set and verify its child-subreaper flag at startup with `ordinary_linux::enable_child_subreaper()?`. This process-wide setting survives exec. It lets Linux reparent orphaned descendants to the caller. Before it calls Manual or Auto, the caller must be a child subreaper.

The caller must remain cooperative and single-threaded. It must start without existing children and retain exclusive child-wait custody. It must use default `SIGCHLD` handling. Signal handlers and callbacks must not create, reap or transfer children during the call. The caller must retain the required enrollment, policy and descriptor context.

Current native checks require the initial user, PID and cgroup namespaces and `fs.suid_dumpable=0`. At entry, the ordinary caller must have `NoNewPrivs` and all Linux securebits set to zero. The guard can refuse only conditions that the implementation actually observes. The caller must uphold the dynamic safety obligations.

[↑ Back to Contents](#contents)

## Outcomes

`Err` reports a Rust validation or owner-capture failure before native launch. `Outcome::NotStarted(errno)` reports a native setup failure before the first child-creation attempt, for example when the required helper is missing. `Outcome::ExecRefused(errno)` reports that the guard started, the exec of the payload failed, and the guard verified settlement. Both can carry `ENOENT`.

During descriptor capture, the caller checks its original deadline at entry, every 64 directory entries, and before it accepts the result. If it observes expiry, it releases its duplicates and returns `NotStarted(ETIMEDOUT)`. A system call, a scheduling delay or cleanup can extend the time to return.

If descriptor capture otherwise succeeds, one case remains. An inherited descriptor without the close-on-exec flag can stand at or above the soft limit of the caller. The library then returns `NotStarted(ENOTSUP)`. Linux keeps that descriptor open after the limit is lowered. The helper would need to recreate its original number before exec.

After `Outcome::Unconfirmed(errno)`, keep the surrounding finite supervision. Keep it until independent observation confirms that the original helpers and descendants have retired and that the caller has recovered exclusive child-wait custody. An empty control group alone cannot establish those facts.

The four [Manual consumers](https://github.com/WikdSolvemProbler/process-tree-guard/blob/main/tests/linux/ordinary) call the public Application Programming Interface (API) with a 12-second deadline. Each needs an enrolled caller and a payload at a fixed path, so continuous integration builds them and does not run them.

| Consumer source | Library outcome | Consumer exit code |
|---|---|---:|
| `public_deadline_case.rs`, deadline | `TimedOut` | 124 |
| `public_owner_ended_case.rs`, parent exits | `OwnerEnded` | 126 |
| `public_natural_exit_case.rs`, command returns 124 | `Exited(124)` | 124 |
| `public_exec_refused_case.rs`, executable missing | `ExecRefused(ENOENT)` | 125 |

The library returns typed outcomes. Consumers choose the exit codes. The library distinguishes a timeout from a natural exit of 124. In the missing-executable consumer, a `waitid` call after the return must report `ECHILD`. This shows that no child is left to wait for. The repository holds no consumer for Auto.

[↑ Back to Contents](#contents)

## Evidence and open points

### Checks that run in continuous integration

Continuous integration runs these Linux checks on x86-64 GNU Linux with the declared minimum Rust version:

- The fixture input and output tests of `tests/support/test_linux_fixture_io.py`, as an ordinary user.
- A check that a default Linux library build stops with the single intended backend-refusal error.
- The build and installation of the four separate-service programs, and the release-mode client tests.
- A check that each of the three client entry points returns 125 with the expected diagnostic before activation. The check covers a missing acknowledgment and a missing program.
- The build of the ordinary library, the helper and the public API consumers in `tests/linux/ordinary/`, with a recorded build receipt and checksums. Two native C checks run: `check_descriptor_limit.c` for the descriptor limit and `check_exec_result.c` for the result record of a failed `execve`.
- The packaging of the separate-service archive and of the ordinary archive, each with a checksum file.

The Cargo build covers compilation, downstream linkage, emitted-code inspection and package contents. Continuous integration builds the ordinary library, the four Manual consumers and the helper with the pinned native toolchain. It builds and runs a check of descriptor capture and a check of how a stop is matched to its result record. It packages the source crate of the library with the matching helper.

### What no check in this repository covers

Continuous integration builds and records the public API consumers but does not execute them, because they need an enrolled host. This repository does not check the privileged lifecycle of a configured service, the live polkit authorization or the ordinary helper on an enrolled host. An administrator who deploys the files checks them. Each runtime result applies to the build and the kernel it was observed on.

At activation the service reads the host setting `fs.suid_dumpable` and accepts 0 or 2. With 2 it also requires a reviewed kernel release family, 5.14 or 6.8. It then requires the protected current service executable and a readable hard core-size limit of at least 1.

### Arm64

The separate-service components build natively on Arm64 GNU Linux with the same Cargo alias. The build script refuses a cross build of the service. The ordinary library requires x86-64. Continuous integration runs its Linux checks on x86-64 only. No Arm64 Linux check runs in the workflows of this repository.

### What stays open

- The default Linux backend stays disabled. A transparent caller context is not provided. The separate service runs a command in the context of the service. It applies the numeric resource limits of the caller as caps, and these do not preserve the resource accounting of the caller.
- The Linux compatibility floor is not stated beyond the reviewed kernel families above.
- Whole-command speed against other tools is not claimed for Linux.
- Broader runtime contexts, general helper installation, default Linux dispatch and comparative performance remain unqualified.

[↑ Back to Contents](#contents)
