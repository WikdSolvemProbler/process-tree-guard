# Architecture
<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

This page answers what shape the source tree of process-tree-guard has. The tree has three axes: the core, the `sys/` platform axis, and the `plugins/` integrations axis. A reader can learn the shape from this page before the source. [Source Tree](Source-Tree.md) lists each folder and file.

## Contents

- [The three axes](#the-three-axes)
- [The variance test](#the-variance-test)
- [The core](#the-core)
- [The platform axis](#the-platform-axis)
- [The integrations axis](#the-integrations-axis)
- [Rules for a new file](#rules-for-a-new-file)
- [Tests and development tools](#tests-and-development-tools)

## The three axes

The core holds the logic that varies with no platform and no host. The platform axis holds the declarations of one operating system, and the opt-in components of another. The integrations axis holds one adapter per vendor family. A file belongs to exactly one axis. A file earns its axis by the variance test in the next section.

[↑ Back to Contents](#contents)

## The variance test

Change one value of an axis. Ask one question. Does the change move code to a different file? A level passes only when the answer is yes. The code in that answer must stand today.

A level that fails the test is a label. A label belongs in documentation, not in the folder tree.

[↑ Back to Contents](#contents)

## The core

The core holds the engine, the command line, extendable runs, the hook scan, and the approval surface. One file states one subject. These folders and files make up the core:

| Part | Subject |
|---|---|
| `src/engine.rs` and `src/engine/` | The run: the job, the creation of the command, the wait, the owners and the cleanup. |
| `src/cli.rs`, `src/cli/` and `src/cli_process.rs`, `src/cli_process/` | The command line and the policy of a program that owns its process: arguments, automatic mode, help texts, hardening and the standard streams. |
| `src/dispatch.rs` | The role dispatch: the one place that knows all four roles. |
| `src/extend.rs` and `src/extend/` | Extendable runs: the channel, the holds, the rate limit, the audit log and the client. |
| `src/auth.rs` and `src/auth/` | The approval of a cap over the default: Windows Hello, the credential dialog, the console prompt and the password budget. |
| `src/hook.rs` and `src/hook/` | The hook mechanism: the streaming scanner, the envelope check and the policy paths. |
| `src/diagnostics.rs`, `src/timing.rs`, `src/base64.rs`, `src/deadline.rs` | Notices and diagnostics, opt-in self-measurement, Base64 decoding and the deadline limits. |

The pure set stands in the core and in the integrations axis. The pure set is the set of files with no platform reach. [The Seam Criterion](The-Seam-Criterion.md) defines reach and names the set.

The generated map of the tree stands in [Dependency Graph](Dependency-Graph.md). That map gives the line count of each file.

[↑ Back to Contents](#contents)

## The platform axis

`src/sys/` holds one folder level for the operating system. `src/sys/mod.rs` selects the backend and refuses other targets. That module declares nothing else. `src/sys/windows.rs` is the one declaration module of the proven backend. `src/sys/windows/` holds its logic files: `rng.rs` for the system random generator and `encoding.rs` for the encoding of operating system text.

`src/sys/linux/` holds the opt-in Linux components: the ordinary library and the separate service, with their native helpers and deployment files. Neither is a default backend, and a default Linux build is refused at compile time.

`src/sys/macos/` is a named place with one `README.md` and no code. [Platform Support](Platform-Support.md#named-places-and-revival-conditions) states its tier.

No silicon level stands in the tree. No architecture level stands in the tree. Width changes no file placement today, so width fails the variance test.

[↑ Back to Contents](#contents)

## The integrations axis

`src/plugins/` is flat by vendor family. Three family files stand beside the shared entry in `src/plugins.rs`. The file `verdict.rs` serves `pretooluse`, `cursor`, and `cursor-context`. The file `antigravity.rs` serves `antigravity` and `antigravity-context`. The file `powershell_auto.rs` serves `powershell-auto`. 

No host-kind level stands in the tree. Host kind predicts no code fact. Protocol kind predicts the code shape.

Wiring examples stand outside the source, at `integrations/`. Each vendor folder holds `hooks.json`, `hooks-gate.json`, and a `README.md`. [Hook Integrations](Hook-Integrations.md#wiring-examples) states the wiring.

[↑ Back to Contents](#contents)

## Rules for a new file

A new file follows these rules. One file states one subject in one sentence with no "and". The file name states that subject. No empty or whitespace-only source file stands.

A test stands with the code that the test covers. A unit test stands in a `tests.rs` file beside its module. A program test stands in a file under `tests/`. A claim that a new file is pure needs the seam check of [The Seam Criterion](The-Seam-Criterion.md).

[↑ Back to Contents](#contents)

## Tests and development tools

Product code stands under `src/`. The test code stands under `tests/`, outside the product claim. The test programs `testkit` and `testkit-headless` stand at `tests/support/` and build only with the `testkit` feature. A normal build and `cargo install` do not build them. [Testing](Testing.md) states how to run the suites.

The generated map stands in [Dependency Graph](Dependency-Graph.md). That map shows each module and each edge.

[↑ Back to Contents](#contents)
