# The Seam Criterion
<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

This page states the seam criterion of process-tree-guard in full. The criterion draws one line. Code on one side of the line reaches a platform mechanism. Code on the other side reaches no platform mechanism.

## Contents

- [The first principle](#the-first-principle)
- [Terms](#terms)
- [Mint and census](#mint-and-census)
- [The pure set](#the-pure-set)
- [The two anchors](#the-two-anchors)
- [What a reader can check, and what the repository does not check](#what-a-reader-can-check-and-what-the-repository-does-not-check)

## The first principle

A platform mechanism is a capability that only one operating system provides. State a platform mechanism in the terms of that system. A job object is a platform mechanism. A body of code depends on the platform at the places where the code uses a platform mechanism. Every definition in this page comes from that principle.

[↑ Back to Contents](#contents)

## Terms

A declaration is a name that the platform module states for a platform mechanism or its data. Declarations state. Declarations do not decide. `sys` is the one folder that holds the backends. A backend module is the one module that holds the declarations of one operating system. For Windows it is `src/sys/windows.rs`, with the logic files `src/sys/windows/rng.rs` and `src/sys/windows/encoding.rs` beside it.

Reach is a fact about code. A file reaches a platform mechanism when its code uses a declaration. A file also reaches a platform mechanism in one more case. Its code uses a thing. That thing itself uses a declaration in one step. A file that talks about a mechanism does not reach that mechanism by talk alone.

A wrapper is a function or a method outside the backend module that itself reaches a platform mechanism. One step of reach makes a wrapper. Carriage is a wrapper inside a value from the construction of that value. A call through the held position is a use of the wrapper.

[↑ Back to Contents](#contents)

## Mint and census

The mint is the closed set of names from which reach is judged. The mint holds the declarations of the backend. The mint also holds every name that comes from one of those names. A name can come by alias, by initialiser, or by re-export. Follow that derivation to the point where no new name joins. A name outside every such chain stands outside the mint.

The census is the counting that tests reach. For each production file, the census counts the ways the code of that file can reach a platform mechanism. The channels stand in a list:

- One channel is a backend reference.
- One channel is a wrapper use or a wrapper-type naming.
- One channel is a derived name.
- One channel is a platform or architecture path in the standard library.
- One channel is an external declaration of the file itself.
- One channel is a refusal for a channel that no counting can see.

The complete computation of the census is not part of this repository. The [Dependency Graph](Dependency-Graph.md) carries one of its counts, the direct platform calls of each file. The sections below state what a reader can check from the repository.

[↑ Back to Contents](#contents)

## The pure set

A pure file is a production file with a census count of zero on every channel. `src/lib.rs` names the pure set of version 1.0.0, twelve files:

- `src/auth/hello/text.rs`
- `src/auth/message.rs`
- `src/base64.rs`
- `src/cli/help.rs`
- `src/deadline.rs`
- `src/engine/resolve.rs`
- `src/engine/trace.rs`
- `src/extend/codec.rs`
- `src/extend/log/audit.rs`
- `src/extend/log/format.rs`
- `src/hook/json.rs`
- `src/hook/scanner.rs`

The environment builder `src/engine/environment.rs` is not in the set. It encodes operating system text through `src/sys/windows/encoding.rs`, so it uses a thing that reaches the platform.

A reader can confirm three facts about each file of the set:

- The file makes no direct platform call.
- The file names no `crate::sys` path, no `std::os` path and no `extern` declaration. Its code uses none of the names that the backend declares, even where the file glob-imports the names of its parent module.
- The file names no other module of the crate by a `crate::` path, except in the three cases below.

The three cases are these. The file `src/cli/help.rs` calls `diagnostics::stdout_line`, which only queues a line of text. The files `src/engine/resolve.rs` and `src/engine/trace.rs` call `cli_process::active`, which only reads a thread-local flag. Neither function uses a declaration, so neither is a wrapper.

[↑ Back to Contents](#contents)

## The two anchors

Anchor A1 is the professor test. Ask whether a professor, shown the shape alone, can call that shape perfect. The shape is the object of the test. Term readability is the instrument of the test, not a substitute for the test.

Anchor A2 is universality, answered by refusal. The guard does not move to a system that cannot keep its promise. The seam stands so that a reader can prove that refusal file by file. [Platform Support](Platform-Support.md) states the refusal in product language.

[↑ Back to Contents](#contents)

## What a reader can check, and what the repository does not check

A reader can check these facts from the repository:

- `src/sys/mod.rs` selects the backend, declares nothing, and refuses a target with no proven backend at compile time.
- The Windows declarations stand in one module, `src/sys/windows.rs`. Its logic files stand under `src/sys/windows/`.
- No production file receives platform names by a glob. Every production file imports the platform names that it uses from `crate::sys` explicitly, in its own text. The only `pub use` of a `sys` item is the opt-in Linux ordinary library, which a Windows build does not compile.
- The direct platform calls of each file stand in the [Dependency Graph](Dependency-Graph.md).

The repository does not check one class of change. A change in an intermediate file can change the derivation of a name with no change to the import list of a pure file. Such a change is an initialiser change, an alias change, or a re-export change. The criterion of this page is the standard for that change. Judge the reach of the affected files again, by hand and against the definitions above. Do this before a change that reopens the shape, and before a claim that a file outside the pure set is pure.

A claim that a file is pure holds only at the breadth that this section states.

[↑ Back to Contents](#contents)
