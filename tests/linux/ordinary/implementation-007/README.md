# Experimental ordinary Linux component

This opt-in component provides the ordinary Manual returning Rust API on the supported x86-64 GNU/Linux target. It remains an experimental, administratively enrolled component. The default Linux backend and general CLI routing are not enabled.

The current source starts a protected intake as the original caller's direct child. After authenticating the ordinary caller and enrollment, the intake separates its real, effective and saved UID from the payload UID. The intake creates a boundary sentinel and watchdog, and the watchdog creates the reaper. The payload restores the original ordinary credentials. These are bounded per-invocation processes; no product daemon is installed.

The watchdog and reaper retain physical cgroup cleanup. The intake and boundary participate in the same original first-stop cutoff and bounded settlement protocol. A positive returning result requires the original intake wait and the caller's empty child census in addition to the internal settlement evidence. Missing or late evidence remains unconfirmed; it cannot establish cleanup.

## Current qualification

The [compile and link record](../../../evidence/linux-protected-intake-compile-20261129-summary.json) identifies the exact 16 changed native source files, complete package, compiler outputs and linked artifacts. All 45 build and inspection commands completed successfully. The record preserves the earlier transport and compiler failures and their corrections.

The [native owner-loss record](../../../evidence/linux-protected-intake-owner-loss-20261129-summary.json) covers one cooperative owner-loss case with those exact artifacts. The witness held seven original participant pidfds, checked the direct process relationships, and observed UID 0 for the protected roles and UID 2000 for the ordinary caller and payload. It consumed the original owner and adopted caller waits. The API reported `OwnerEnded`, the caller exited 126, all seven terminal polls signalled, and the original cgroup retired without test assistance.

The seven terminal polls are not seven independently consumed waits. The public Rust API closes its private v3 evidence descriptor internally, so the witness did not directly inspect that evidence. The case does not qualify hostile signaling, injected faults, other outcomes, default Linux support or comparative speed. The exact build predates this documentation update; the evidence records its original base and source hashes rather than relabeling it as a later Git commit.

## Historical reconstruction

The 33 flat native C, header and Rust adapter files remain package inputs. Only the `linux-ordinary-library` feature compiles this component. The [ordinary component requirements](../../../../README.md#opt-in-linux-ordinary-component) describe caller eligibility and the continuing obligations after an unconfirmed result.

`SOURCE-MANIFEST.json` and the [reconstruction package](reproduction/README.md) preserve the earlier snapshot at `932c12da9f770a6b609a6f9075ea1923fc2c270f`. Those historical bytes and their prior outcomes are retained. They do not describe the current protected-intake implementation or replace its qualification records.
