# Contributing and Release
<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

This page answers what rules a change follows, what continuous integration (CI) runs and how a release is made. The license of contributions and the sign-off command stand in [`CONTRIBUTING.md`](https://github.com/WikdSolvemProbler/process-tree-guard/blob/main/CONTRIBUTING.md).

## Contents

- [Requirements](#requirements)
- [Rules for changes](#rules-for-changes)
- [What CI runs](#what-ci-runs)
- [Release workflow](#release-workflow)
- [Opt-in Linux archives](#opt-in-linux-archives)
- [Publication hygiene](#publication-hygiene)

## Requirements

- Windows 11, 64-bit, on x64 or Arm64, where the suites are tested. The programs are built for Windows 10 and later.
- A stable Rust toolchain for the Microsoft Visual C++ toolchain (MSVC) target, with the Visual Studio Build Tools. Make it the default toolchain of the machine that runs the tests. The version resources of the programs are linked only for that target.
- On a toolchain for the `x86_64-pc-windows-gnu` target the check G39 cannot run. It prints a `NOTICE` line to standard error when it is skipped. That line shows on a plain `cargo test`. It fails instead when `CI` or `PROCESS_TREE_GUARD_REQUIRE_RESOURCES` is set. Set the second one on your machine. The suite then covers the resources.
- Git Bash, Windows PowerShell and `cmd.exe`, which the tests use.
- Python 3, for the Python suite and the benchmark tools. Run the scripts of this repository with `python -I` so that the interpreter reads no code from the current folder.

The library and the programs build with the Rust version that `rust-version` in `Cargo.toml` declares. The CI job `minimum-rust` checks that on every change. The tests are run with the current stable toolchain only. A change that needs a newer Rust raises `rust-version` in the same commit. The change says so in the [changelog](https://github.com/WikdSolvemProbler/process-tree-guard/blob/main/CHANGELOG.md).

The Windows programs link the C runtime statically, so a build from a checkout needs no Visual C++ redistributable. `.cargo/config.toml` sets `-C target-feature=+crt-static` for the Windows MSVC target. An explicit `RUSTFLAGS` replaces that setting. A `cargo install` from crates.io does not read the Cargo configuration of the repository. [Building From Source](Building-From-Source.md) states the C runtime.

[↑ Back to Contents](#contents)

## Rules for changes

- The library tests and the four integration targets pass. [Run the suites](Testing.md#run-the-suites) gives the commands. On a busy machine, `PROCESS_TREE_GUARD_TIMING=info` reports the timing bounds instead of asserting them. Say so in the pull request if you used it.
- A change adds no compiler warning. The check step of CI denies warnings.
- No new dependencies. The guard uses only the Rust standard library and direct Windows system calls. Every line of code that runs is in this repository. No dependency has a source that a reviewer must also trust or read.
- A change in behaviour comes with a test. A new check gets the next identifier in its series: `G` in `tests/guard.rs`, `U` in `tests/auto.rs`, `B` in `tests/battery.rs` and `A` in `tests/plugins_antigravity.rs`.
- Tests take every program from the binaries that Cargo built in the run (`CARGO_BIN_EXE_*`). Tests never take a program by a file name in the build folder. A stale file left there is never picked up.
- Tests do not depend on the file name of the built guard. They copy it to the names they need in a temporary folder. The names are `process-tree-guard`, the earlier name `process-guard` (accepted as an alias), and the short name `ptg`. Each has an `-auto` copy where the check needs one.
- The documentation is updated when a flag, exit code, guarantee or limit changes. That is the wiki page that states it and, where it stands there, the README.
- A change adds its item under an `Unreleased` heading of `CHANGELOG.md`. The release renames that heading.
- Version 1.x fixes the command forms, the exit codes 0, 2, 124 and 125, and the notices. It also fixes the environment variables, the program names and their earlier aliases, and the install layout. A change adds to them and does not alter what they mean. [Command Reference](Command-Reference.md#fixed-for-1x) states them.
- No test shows a prompt to the person who runs the suite. The rules for the prompt tests stand in [What the tests cover](Testing.md#what-the-tests-cover).
- Start builds and tests in a terminal outside every guard under comparison. [Prerequisites](Testing.md#prerequisites) gives an example with an independent Windows Job deadline.

[↑ Back to Contents](#contents)

## What CI runs

The CI workflow in `.github/workflows/ci.yml` runs on every push to `main` and every pull request. Its jobs are these:

- `check` runs on Linux and executes nothing. It type-checks and borrow-checks the library, the programs and the test code on four Windows targets, in debug and release, with warnings denied. The targets are x64, Arm64, 32-bit x86, and x64 with the `x86_64-pc-windows-gnu` target. It runs `cargo check --locked --all-targets` in the debug and release profiles for `x86_64-pc-windows-msvc`, `aarch64-pc-windows-msvc`, `i686-pc-windows-msvc` and `x86_64-pc-windows-gnu`.
- `minimum-rust` runs on Linux. It repeats the check with the toolchain that `rust-version` names, and builds and tests the opt-in Linux programs. It runs these checks:
  - the Linux fixture input and output tests as an ordinary user;
  - the check with the declared minimum Rust version;
  - the check that a default Linux build is refused;
  - the [opt-in Linux checks](Testing.md#opt-in-linux-checks).
- `build` runs on Windows x86-64. It builds the programs for x64 on Windows, runs the library tests and the four integration targets, and runs the Python suite. The steps are, in order:
  - `cargo build --release --locked --target x86_64-pc-windows-msvc --all-targets`;
  - `cargo test --release --locked --lib`;
  - the four integration targets, with the command of [Run the suites](Testing.md#rust) and `--target x86_64-pc-windows-msvc`;
  - a feature-free build of the five programs for upload;
  - the complete Python suite with certificates.
- `build-arm64` runs on Windows 11 Arm64. It runs the same build, the library tests and the four integration targets natively. It also runs `.github/scripts/test-windows-arm64.ps1`, which checks that the guard test program is an Arm64 executable and runs six core guard cases.
- `package-windows` runs on Linux. It stages the release assets once both Windows builds pass. It stages the two release ZIPs and `SHA256SUMS` from both Windows builds. See [Release workflow](#release-workflow).
- `test-installer` runs on Windows x86-64, on the staged assets. It installs them with `install.ps1`, runs a command through the installed programs and removes the installation with `uninstall.ps1`. `install.ps1` refuses a ZIP that does not match its checksum and installs the documented layout. `uninstall.ps1` removes the installation and restores the user `PATH`.
- On manual dispatch, `windows-release-speed` runs the hosted short-command comparison that [`SPEC_Benchmark.md`](https://github.com/WikdSolvemProbler/process-tree-guard/blob/main/SPEC_Benchmark.md) specifies. [Benchmark](Benchmark.md#hosted-comparison-in-continuous-integration) describes it.

Run the same installer check on your machine with `.github/scripts/test-installer.ps1 -Assets FOLDER`. Without `-EditUserState` it leaves your `PATH` and the registry alone. [Where the suites run](Testing.md#where-the-suites-run) lists each suite with its host.

[↑ Back to Contents](#contents)

## Release workflow

A release is made from a tag of the form `vMAJOR.MINOR.PATCH` on a commit of `main`. Before the tag, `Cargo.toml` and `Cargo.lock` carry the version and `CHANGELOG.md` has its entry. The programs of the release are the ten Windows executables: five programs for each of x64 and Arm64.

After the Windows x64 and Windows Arm64 jobs pass, the CI workflow stages their release assets in the artifact `process-tree-guard-windows-release-assets`. It contains both versioned Windows ZIP archives and their shared `SHA256SUMS`. The packager reads the version from `Cargo.toml`. It verifies the Portable Executable (PE) architecture of each Windows executable. It adds the release documents and an inner checksum manifest to each ZIP.

The tested opt-in Linux archives are not part of the staged assets. They stay in the `process-tree-guard-x86_64-unknown-linux-gnu` artifact of the same run.

A maintainer publishes the assets with the `release` workflow. Start it from the Actions tab, and select the release tag under "Use workflow from". Enter the same tag and the identifier of the CI push run on the tagged commit. The workflow must run at the tagged commit, because the attestations name the commit that the workflow runs at. Every job runs in the `release` environment, which can require approval. The workflow does these steps:

1. Check the tag and the CI run:
   - The tag has the required form.
   - The run is a run of the `ci` workflow.
   - It was a push run on `main` that built the tagged commit.
   - It passed.
2. Sign the programs when all six signing variables are set in the repository:
   - The variables are `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`, `ARTIFACT_SIGNING_ENDPOINT`, `ARTIFACT_SIGNING_ACCOUNT` and `ARTIFACT_SIGNING_PROFILE`.
   - The workflow signs the ten programs with Azure Artifact Signing.
   - It checks every signature and its timestamp, and packages the programs again.
   - When only some of the six are set, the workflow fails and publishes nothing.
   - When none is set, the release carries the programs that the CI run staged, unchanged.
3. Verify every file that `SHA256SUMS` lists, the files inside the ZIP archives included. Verify that it lists exactly the released files.
4. Attest build provenance for every released file, `SHA256SUMS` included.
5. Create a draft release.

A signed program does not have the hash of the program that the CI run tested. The release therefore also carries `signing-record.json`, which lists the Secure Hash Algorithm 256-bit (SHA-256) hash of each program before and after signing. The record is released beside `SHA256SUMS` and is not listed in it.

The release is a draft with placeholder notes. The maintainer writes the release notes from the changelog and publishes it.

[↑ Back to Contents](#contents)

## Opt-in Linux archives

The native x64 Linux CI artifact retains both dedicated separate-service binaries and their two-entry `SHA256SUMS`. The same artifact includes the `process-tree-guard` and `ptg` client entry points and a four-entry `SHA256SUMS.separate-service`. The packager reads the architecture from all four Executable and Linkable Format (ELF) executables and rejects mixed x64 and Arm64 inputs.

The versioned tar.gz includes these files:

- all four programs;
- the inactive `process-tree-guard.socket` and `process-tree-guard@.service` units;
- the `50-process-tree-guard-ref.rules.in` polkit template;
- the deployment guide, license and notice;
- a payload checksum manifest.

Extracting the archive configures no policy and activates no service. The artifact also carries the opt-in ordinary-library archive, built from the packaged source. [Linux Components](Linux-Components.md) describes both components.

[↑ Back to Contents](#contents)

## Publication hygiene

Keep Secure Shell targets, private network addresses, personal account names, home-directory paths and machine ownership details out of commits, issues and pull requests. Use neutral environment descriptions where a result depends on the environment.

[↑ Back to Contents](#contents)
