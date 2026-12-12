<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

# src/engine

## Contents

- [src/engine](#srcengine)
- [Files](#files)

This folder holds the parts of the engine module that stand as their own files. The parent file `src/engine.rs` holds the rest of the engine. The engine runs the command in a job object, keeps the deadline and ends every process in the job.

**Belongs here:** The creation attributes, the environment block, the owner rule, the name resolution, the trace and the waits.

**Does not belong here:** Hook rules and extension rules. Each has its own module.

[↑ Back to Contents](#contents)

## Files

| File | Subject |
|---|---|
| `attributes.rs` | The creation attributes of a run: the attribute list that places the child in its job and limits the handles it inherits. |
| `environment.rs` | The environment block of the child: the environment of this process with one entry set, sorted as `CreateProcessW` takes it. It encodes operating system text through the Windows backend, so it is not in the pure set. |
| `owners.rs` | The owners a run watches: the parent and the ancestors, opened once, and the walk that finds the boundary above them. |
| `resolve.rs` | Finding the program to run: the PATH and PATHEXT search in the order the system search uses. A pure file. |
| `trace.rs` | The trace of a run: stage lines kept until the tree has ended and written afterward, never while the tree runs. A pure file. |
| `wait.rs` | The waits of a run: the plain and extendable deadline waits over the child and its owners, and the teardown wait. |
| `tests.rs` | The module tests of the engine. |

**Next:** The [src README](../README.md) states the source layout. The criterion statement in `src/lib.rs` names the pure set.

[↑ Back to Contents](#contents)
