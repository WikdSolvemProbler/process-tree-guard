<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->
https://github.com/user-attachments/assets/97ea5b4e-de99-4103-be05-85c0119a12b1

<p align="center">
<a href="https://github.com/WikdSolvemProbler/process-tree-guard/actions/workflows/ci.yml"><img src="https://github.com/WikdSolvemProbler/process-tree-guard/actions/workflows/ci.yml/badge.svg" alt="Continuous integration status"></a>
<a href="https://github.com/WikdSolvemProbler/process-tree-guard/releases"><img src="https://img.shields.io/github/v/release/WikdSolvemProbler/process-tree-guard?include_prereleases&label=release" alt="Latest release"></a>
<a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache%202.0-blue" alt="License: Apache 2.0"></a>
<img src="https://img.shields.io/badge/platform-Windows-0078D4" alt="Platform: Windows">
<img src="https://img.shields.io/badge/rust-1.88%2B-B7410E" alt="Rust 1.88 or later">
<img src="https://img.shields.io/badge/third--party%20crates-0-brightgreen" alt="Third-party crates: 0">
</p>

<p align="center"><sub>Built at the Meta Global AI Developer Hackathon, sponsored by Cerebral Valley, Meta, Baseten, Fireworks AI and Modal. We thank them for their support.</sub></p>

<p align="center">
<a href="https://cerebralvalley.ai"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/sponsors/cerebralvalley-dark.png"><img src="assets/sponsors/cerebralvalley-light.png" alt="Cerebral Valley logo" height="38"></picture></a>&nbsp;&nbsp;&nbsp;&nbsp;<a href="https://www.meta.com"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/sponsors/meta-dark.svg"><img src="assets/sponsors/meta-light.svg" alt="Meta logo" height="18"></picture></a>&nbsp;&nbsp;&nbsp;&nbsp;<a href="https://www.baseten.co"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/sponsors/baseten-dark.png"><img src="assets/sponsors/baseten-light.png" alt="Baseten logo" height="24"></picture></a>&nbsp;&nbsp;&nbsp;&nbsp;<a href="https://fireworks.ai"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/sponsors/fireworks-dark.svg"><img src="assets/sponsors/fireworks-light.svg" alt="Fireworks AI logo" height="16"></picture></a>&nbsp;&nbsp;&nbsp;&nbsp;<a href="https://modal.com"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/sponsors/modal-dark.svg"><img src="assets/sponsors/modal-light.svg" alt="Modal logo" height="18"></picture></a>
</p>

<p align="center"><sub>The launch film, 3:33, recorded with version 0.5.0. <a href="https://github.com/WikdSolvemProbler/process-tree-guard/releases/download/v0.5.0/process-tree-guard-launch-1080p60.mp4">Download it in 1080p</a>.</sub></p>

**Every command ends on time, and nothing it started is left behind.**

process-tree-guard (ptg for short) runs one command under one finite, stated deadline on Windows. The command is born inside a Windows job object, and so is every process that it starts. At the deadline the guard closes the job, and Windows ends every process in it; a plain timeout kills only the process that it started. It is written in Rust, uses no third-party crates, and is licensed under Apache 2.0.

Version 1.0.0 is the first stable release; it follows the first public release, 0.5.0. From 1.0.0 these are fixed for all 1.x releases: command forms, exit codes, notices, environment variables, program names with their aliases, and the install layout. [Fixed for 1.x](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Command-Reference#fixed-for-1x) states the rule.

```powershell
process-tree-guard --timeout 60 -- npm test
```

## Quick start

The programs are tested on Windows 11 and built for Windows 10 and later, for x64 and Arm64. The installer needs no administrator rights. It selects the native build, verifies the release, places the programs and puts their `bin` folder first on your user `PATH`. Download the installer, read it if you like, then run it:

```powershell
irm https://raw.githubusercontent.com/WikdSolvemProbler/process-tree-guard/main/install.ps1 -OutFile install.ps1
.\install.ps1
```

[Getting Started](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Getting-Started) covers the one-line install, `cargo install`, the install by hand, the verification of a release and the removal of the guard.

## The exit code contract

| Code | Meaning |
|---|---|
| The command's own code | The command finished normally and the guard confirmed cleanup. This includes nonzero exit codes. |
| `124` | The deadline triggered a stop and the guard confirmed cleanup. |
| `125` | Cleanup was unconfirmed, the owner exited first, approval failed, or another guard or parse error occurred. |
| `2` | Hook forms only: a hook denial. A host reads code 2 as a block. |

A command can return `124` or `125` itself, so the exit code alone cannot identify the cause. On Windows the guard reports a deadline with `PROCESS_TIMEOUT` and an owner exit with `PROCESS_OWNER_EXITED` on standard error when it can write the notice. The command also inherits standard error. Outside hook mode a parse error returns `125`. [Command Reference](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Command-Reference#exit-codes) lists every code.

## Guarantees and limits

The guard states its limits at the same strength as its guarantees.

- **Time only.** The guard bounds time. It sets no cap on process count, memory or central processing unit (CPU) rate.
- **Same user.** Containment guards process lifetime. It is not a boundary against a hostile process of the same user. A service such as Task Scheduler can create a process outside the job.
- **Local only.** The guard ends the local process that starts remote work. It does not end processes on a remote machine, inside a container or inside Windows Subsystem for Linux (WSL).
- **Fixed or extendable.** A plain run ends at its fixed deadline, at most 86400 seconds. An [extendable run](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Extendable-Runs) can be renewed by its own processes; each renewal is capped and logged.

[Guarantees and Limits](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Guarantees-and-Limits) and [Security Model](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Security-Model) state the full boundary.

## Network use and stored data

**No network use and no telemetry.** The four programs and the short command open no network connection, send no usage data and make no update check. The installer is the only part that downloads anything. [Security Model](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Security-Model#network-use-and-stored-data) states what the programs store and where, and how a test checks the claim.

## Documentation

The links go to the live wiki. The folder `wiki/` at each release tag holds the pages of that release. The [wiki Home](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Home) maps the full set.

| Group | Pages |
|---|---|
| Use | [Getting Started](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Getting-Started), [Programs and Roles](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Programs-and-Roles), [Command Reference](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Command-Reference), [Extendable Runs](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Extendable-Runs), [Extension Log and Holds](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Extension-Log-and-Holds), [Approval Above the Cap](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Approval-Above-the-Cap), [Hook Integrations](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Hook-Integrations), [Policy File and Layout](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Policy-File-and-Layout), [Linux Components](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Linux-Components) |
| Understand | [Guarantees and Limits](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Guarantees-and-Limits), [Security Model](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Security-Model), [Platform Support](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Platform-Support), [Architecture](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Architecture), [Source Tree](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Source-Tree), [Dependency Graph](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Dependency-Graph), [The Seam Criterion](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/The-Seam-Criterion), [Decision Records](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Decision-Records), [Glossary](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Glossary) |
| Prove | [Testing](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Testing), [Manual Prompt Check](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Manual-Prompt-Check), [Benchmark](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Benchmark), [Measurement](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Measurement) |
| Build | [Building From Source](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Building-From-Source), [Contributing and Release](https://github.com/WikdSolvemProbler/process-tree-guard/wiki/Contributing-and-Release) |
| Repository | [`SECURITY.md`](SECURITY.md), [`POLICY.md`](POLICY.md), [`CONTRIBUTING.md`](CONTRIBUTING.md), [`CHANGELOG.md`](CHANGELOG.md), [`SPEC_Benchmark.md`](SPEC_Benchmark.md), [`CODE_OF_CONDUCT.md`](CODE_OF_CONDUCT.md) |

Report a vulnerability privately; [`SECURITY.md`](SECURITY.md) gives the route.

## License

process-tree-guard is licensed under the [Apache License, Version 2.0](LICENSE). See [`NOTICE`](NOTICE).
