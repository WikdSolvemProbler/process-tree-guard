# Experimental ordinary Linux component

This opt-in component provides the ordinary Manual returning Rust API on the supported x86-64 GNU/Linux target. It remains an experimental, administratively enrolled component. The default Linux backend and general CLI routing are not enabled.

The current source starts a protected intake as the original caller's direct child. After authenticating the ordinary caller and enrollment, the intake separates its real, effective and saved UID from the payload UID. The intake creates a boundary sentinel and watchdog, and the watchdog creates the reaper. The payload restores the original ordinary credentials. These are bounded per-invocation processes; no product daemon is installed.

The watchdog and reaper retain physical cgroup cleanup. The intake and boundary participate in the same original first-stop cutoff and bounded settlement protocol. A positive returning result requires the original intake wait and the caller's empty child census in addition to the internal settlement evidence. Missing or late evidence remains unconfirmed; it cannot establish cleanup.

## Current qualification

The [compile and link record](../../../evidence/linux-protected-intake-compile-20261129-summary.json) identifies the exact 16 changed native source files, complete package, compiler outputs and linked artifacts. All 45 build and inspection commands completed successfully. The record preserves the earlier transport and compiler failures and their corrections.

The native records cover one enrolled x86-64 Manual case per outcome. They share the same protected-intake revision 004 source. Each record identifies its separately linked caller and helper artifacts.

| Public API outcome | Original caller exit | Native and host evidence |
| --- | --- | --- |
| `OwnerEnded` | 126 | [Owner loss](../../../evidence/linux-protected-intake-owner-loss-20261129-summary.json). The witness consumed the original owner and adopted caller waits. The original cgroup retired without assistance. The original host batch exited 0. |
| `TimedOut` | 124 | [Deadline](../../../evidence/linux-protected-intake-deadline-native-20261129-summary.json). The VM shut down cleanly. The original host collector exited 1. A separate corrected offline replay verified the typed outcome, original caller join, and unassisted retirement. |
| `Exited(124)` | 124 | [Natural exit](../../../evidence/linux-protected-intake-natural124-native-20261129-summary.json). The owner remained live through retirement. The VM shut down cleanly. The original host collector exited 1. A separate corrected offline replay verified the typed natural outcome, original caller join, and unassisted retirement. |
| `ExecRefused(ENOENT)` | 125 | [Exec refusal](../../../evidence/linux-protected-intake-exec-refused-native-20261129-summary.json). The original caller reported `ECHILD` after the typed refusal. The owner remained live and the original protected cgroup emptied and retired. The original host batch exited 0. |

The owner-loss, deadline and natural-exit witnesses checked seven original participant pidfds, their process relationships, separated protected and ordinary UIDs, and terminal poll results. The seven polls are observations on held original process objects. Consumed waits are recorded separately. The pre-payload exec-refusal case checks the original caller and protected cgroup. Its `ECHILD` and retirement observations cannot exclude every transient child birth.

The [signal-permission record](../../../evidence/linux-protected-intake-signal-permission-20261129-summary.json) reused the exact linked natural-exit artifacts. A separate, fixture-owned sender with the ordinary workload credentials and six supplied original pidfds made two successful signal-zero control calls on the ordinary roles. Eight `SIGSTOP` and `SIGKILL` requests against the four protected roles returned `EPERM`. The original sender then joined and the natural-exit case retired without assistance. This observation is specific to the tested credentials, supplied handles, signals and enrollment.

The public Rust API closes its private v3 evidence descriptor internally, so these witnesses did not directly inspect its contents. These cases qualify the specific outcomes and enrollment recorded in the evidence. Injected faults, wider hostile-signal behavior, other enrollment environments, default Linux activation and comparative speed remain outside their scope. Each record identifies the original build and source hashes.

## Historical reconstruction

The 33 flat native C, header and Rust adapter files remain package inputs. Only the `linux-ordinary-library` feature compiles this component. The [ordinary component requirements](../../../../README.md#opt-in-linux-ordinary-component) describe caller eligibility and the continuing obligations after an unconfirmed result.

`SOURCE-MANIFEST.json` and the [reconstruction package](reproduction/README.md) preserve the earlier snapshot at `932c12da9f770a6b609a6f9075ea1923fc2c270f`. Those historical bytes and their prior outcomes are retained. They do not describe the current protected-intake implementation or replace its qualification records.
