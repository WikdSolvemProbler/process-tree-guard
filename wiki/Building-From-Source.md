# Building From Source
<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

This page answers how to build and check the programs of process-tree-guard from source with the target of the Microsoft Visual C++ toolchain (MSVC). The instructions use the Windows backend. Windows is the proven tier for these instructions. The programs are tested on Windows 11 and built for Windows 10 and later, for x64 and Arm64.

## Contents

- [Prerequisites](#prerequisites)
- [Build](#build)
- [The C runtime](#the-c-runtime)
- [Version resource behaviour](#version-resource-behaviour)
- [The extra target checks](#the-extra-target-checks)
- [Place the programs](#place-the-programs)
- [Opt-in Linux components](#opt-in-linux-components)

## Prerequisites

Install a stable Rust toolchain for the MSVC target. The Rust version floor is 1.88. The edition is 2021. Install the MSVC build tools. The release build needs no resource compiler and no crates. The build script writes the version resource in code.

[↑ Back to Contents](#contents)

## Build

Run one command at the tree root:

```
cargo build --release
```

The five executables stand in `target\release\`. The four role programs are `process-tree-guard.exe`, `process-tree-guard-deadline.exe`, `process-tree-guard-gate.exe`, and `process-tree-guard-contain.exe`. The fifth, `ptg.exe`, is the short name of the full program.

A source install builds and installs the four programs, not the test helper `testkit`. The test helpers `testkit` and `testkit-headless` are not part of a normal build. A test run builds them through the `testkit` feature.

[↑ Back to Contents](#contents)

## The C runtime

The repository file `.cargo/config.toml` sets `target-feature=+crt-static` for every MSVC target. A build made from a checkout therefore links the C runtime statically. The programs need no `VCRUNTIME140.dll` and no Visual C++ redistributable. The release ZIPs are built this way.

An explicit `RUSTFLAGS` value replaces that setting. Add `-C target-feature=+crt-static` to it when you set it. A `cargo install` from crates.io does not read the Cargo configuration of the repository. That build links the runtime dynamically and needs `VCRUNTIME140.dll`, unless `RUSTFLAGS` carries `-C target-feature=+crt-static`. Rebuild with updated MSVC tools to pick up fixes to the included runtime.

### Linking of system libraries

An ordinary run imports its security and registry calls through Application Programming Interface (API) set contracts. Windows resolves these contracts at load time, so an ordinary run does not load `advapi32.dll`. The few calls that remain in `advapi32.dll` are delay-loaded by `build.rs`. They load that library on first use.

The self-hardening of a process-owning run uses `GetKernelObjectSecurity` and `SetKernelObjectSecurity` through the contract for the security base. The approval code binds `credui.dll`, `ole32.dll` and `advapi32.dll` at run time. A program that can never ask therefore carries no credential import.

[↑ Back to Contents](#contents)

## Version resource behaviour

Each program carries its own Windows version resource. The resource holds the description of the program. The resource holds the product name `Process Tree Guard`. The resource holds the file version and the product version. The resource holds the copyright notice and the original file name. The resource sets no company name.

The resource links only for the MSVC target. A build for the `x86_64-pc-windows-gnu` target carries no resource. That target is not a supported target.

[↑ Back to Contents](#contents)

## The extra target checks

Check the extra Windows targets as types only. Add each target with `rustup target add` first:

```
cargo check --target aarch64-pc-windows-msvc
cargo check --target i686-pc-windows-msvc
cargo check --target x86_64-pc-windows-gnu
cargo check --release --target aarch64-pc-windows-msvc
```

Continuous Integration (CI) runs these checks from a Linux host for the four Windows targets. It runs them in the debug profile and in the release profile, over all targets with warnings denied. A successful check proves the type-and-borrow tier only. It proves no execution.

The i686 target and the `x86_64-pc-windows-gnu` target are not release targets. The x64 and Arm64 MSVC targets are release targets and also run their tests natively. [Testing](Testing.md#the-suites) lists the suites.

A check for a default Linux target or a macOS target stops with the compile error `this build has no proven backend for its target; the proven backend at this version is Windows`. [Platform Support](Platform-Support.md) states the reason.

[↑ Back to Contents](#contents)

## Place the programs

Place the built programs in one of the two layouts after the build. [Policy File and Layout](Policy-File-and-Layout.md) states both layouts. Copy the full program to its `-auto` name in the same folder.

[↑ Back to Contents](#contents)

## Opt-in Linux components

The Linux components build only on a native Linux host that uses the `gnu` target environment, with an explicit Cargo feature. The feature `linux-ordinary-library` is for x64. The feature `linux-separate-service` is for x64 and Arm64. Neither feature is part of a default build. [Linux Components](Linux-Components.md) gives the build steps and the deployment requirements. [Contributing and Release](Contributing-and-Release.md#opt-in-linux-archives) states the archives.

[↑ Back to Contents](#contents)
