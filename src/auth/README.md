<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

# src/auth

## Contents

- [src/auth](#srcauth)
- [Files](#files)

This folder holds the parts of the approval module that stand as their own files. The parent file `src/auth.rs` holds the rest of the module. The module asks the signed-in user for approval at the start of a run whose hold cap is above the default of six hours. It refuses a run that another guard started, and it never asks on behalf of an agent.

**Belongs here:** The consent surfaces, the refusal reasons, the names, the secrets handling, the password budget and the verify step.

**Does not belong here:** Deadline rules. The engine owns the deadline. Approval only guards the cap.

[↑ Back to Contents](#contents)

## Files

| File | Subject |
|---|---|
| `console.rs` | The console approval prompt: the password asked on a console that is really there, its attempts and its bounded worker. |
| `desktop.rs` | The desktop approval prompt: the presence check for an interactive desktop, and the credential dialog used where Windows Hello is not available. |
| `message.rs` | The text of the prompt, with every character outside printable basic Latin written out so that a look-alike cannot disguise a command. A pure file. |
| `names.rs` | The domain and user names that a logon checks, and the names a token reports. |
| `password_budget.rs` | The charge for a password attempt, made before the attempt reaches Windows and kept after the process exits. Its tests, in `password_budget/tests.rs`, run from separate test processes. |
| `refusal.rs` | The reasons an approval is refused before anyone is asked, and the tests that detect a guard above the run. |
| `secrets.rs` | The wipe of a secret that the compiler may not drop, and the registry of where a live secret is. |
| `seam.rs` | The test seam: the prompt and verifier that a unit test substitutes. |
| `verify.rs` | The password check as a bounded background logon, so that a check that never answers cannot hold the run. |
| `tests.rs` | The module tests of this group. The tests sit with the module they test. |

The Windows Hello part of the module is the parent file `src/auth/hello.rs` and the [hello folder](hello/README.md).

**Next:** The [hello folder](hello/README.md) states the Windows Hello part.

[↑ Back to Contents](#contents)
