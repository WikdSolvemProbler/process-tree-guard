# Experimental ordinary Linux component

This opt-in component provides the ordinary Manual returning Rust API on the supported x86-64 GNU/Linux target. It remains an experimental, administratively enrolled component. The default Linux backend and general CLI routing are not enabled.

The current source starts a protected intake as the original caller's direct child. After authenticating the ordinary caller and enrollment, the intake separates its real, effective and saved UID from the payload UID. The intake creates a boundary sentinel and watchdog, and the watchdog creates the reaper. The payload restores the original ordinary credentials. These are bounded per-invocation processes; no product daemon is installed.

The watchdog and reaper retain physical cgroup cleanup. The intake and boundary participate in the same original first-stop cutoff and bounded settlement protocol. A positive returning result requires the original intake wait and the caller's empty child census in addition to the internal settlement evidence. Missing or late evidence remains unconfirmed; it cannot establish cleanup.

## Current qualification

The [compile and link record](../../../evidence/linux-protected-intake-compile-20261129-summary.json) identifies the exact 16 changed native source files, complete package, compiler outputs and linked artifacts. All 45 build and inspection commands completed successfully. The record preserves the earlier transport and compiler failures and their corrections.

The table records one enrolled x86-64 Manual case per outcome on protected-intake revision 004. Each record identifies its separately linked caller and helper artifacts.

| Public API outcome | Original caller exit | Native and host evidence |
| --- | --- | --- |
| `OwnerEnded` | 126 | [Owner loss](../../../evidence/linux-protected-intake-owner-loss-20261129-summary.json). The witness consumed the original owner and adopted caller waits. The original cgroup retired without assistance. The original host batch exited 0. |
| `TimedOut` | 124 | [Deadline](../../../evidence/linux-protected-intake-deadline-native-20261129-summary.json). The VM shut down cleanly. The original host collector exited 1. A separate corrected offline replay verified the typed outcome, original caller join, and unassisted retirement. |
| `Exited(124)` | 124 | [Natural exit](../../../evidence/linux-protected-intake-natural124-native-20261129-summary.json). The owner remained live through retirement. The VM shut down cleanly. The original host collector exited 1. A separate corrected offline replay verified the typed natural outcome, original caller join, and unassisted retirement. |
| `ExecRefused(ENOENT)` | 125 | [Exec refusal](../../../evidence/linux-protected-intake-exec-refused-native-20261129-summary.json). The original caller reported `ECHILD` after the typed refusal. The owner remained live and the original protected cgroup emptied and retired. The original host batch exited 0. |

With the revised process identity and umask readers, the rebuilt x86-64 consumer again returned natural `Exited(124)`. The original cgroup retired and the offline VM exited 0 without a forced stop. The native-name comparison ran separately on ARM64. An ordinary ASCII task name and a multibyte name truncated by Linux yielded the same expected umask through the service reader and the extracted ordinary reader. The previous readers failed on the truncated name.

The enrolled x86-64 Manual API at `8a68c9b` also returned `Exited(7)` for a normal I/O case. The payload received all 18 input bytes, including NUL and `ff`, followed by EOF. It received an empty argument and the native byte string `6e61746976652dff2d617267`. The observer checked distinct stdout and stderr bytes and confirmed that the original cgroup retired. The VM exited 0 without a forced stop. The first attempt stopped before dispatch because the fixture expected an older payload hash. The completed run used consumer SHA-256 `f4a387c41163aca2d394d88b2894286f94304dd0b57b38cf0b87c6803c06698a` and helper SHA-256 `4c9c8c3e750b5019f34beb78c18997fd303e8c78798bc5ea5522925040be4a2a`.

The owner-loss, deadline and natural-exit witnesses checked seven original participant pidfds, their process relationships, separated protected and ordinary UIDs, and terminal poll results. The seven polls are observations on held original process objects. Consumed waits are recorded separately. The pre-payload exec-refusal case checks the original caller and protected cgroup. Its `ECHILD` and retirement observations cannot exclude every transient child birth.

The [signal-permission record](../../../evidence/linux-protected-intake-signal-permission-20261129-summary.json) reused the exact linked natural-exit artifacts. A separate, fixture-owned sender with the ordinary workload credentials and six supplied original pidfds made two successful signal-zero control calls on the ordinary roles. Eight `SIGSTOP` and `SIGKILL` requests against the four protected roles returned `EPERM`. The original sender then joined and the natural-exit case retired without assistance. This observation is specific to the tested credentials, supplied handles, signals and enrollment.

The public Rust API closes its private v3 evidence descriptor internally, so these witnesses did not directly inspect its contents. These cases qualify the specific outcomes and enrollment recorded in the evidence. Injected faults, wider hostile-signal behavior, other enrollment environments, default Linux activation and comparative speed remain outside their scope. Each record identifies the original build and source hashes.

### Cost of reading a process identity

The shared Linux `process_identity` reads the state, parent PID and start time from procfs. Stopping at the last required field removes a temporary vector. Both pidfd validations and the procfs read are included in the timings below. The two parsers returned identical identities for the original process and its parent.

One ARM64 GNU/Linux VM ran the baseline (Git blob `fa3199a4`) and candidate (`3945e569`) in the same Rust 1.88 executable, built with `-C opt-level=3 -C codegen-units=1`. Each block warmed up with 64 self/parent pairs, then timed batches of 32 pairs for at least 900 ms with `Instant`. Each pair used the same two held pidfds throughout.

| Block | Parser | Self/parent pairs | Elapsed (ns) |
| ---: | --- | ---: | ---: |
| 1 | Baseline | 50,720 | 900,465,615 |
| 2 | Candidate | 51,776 | 900,311,202 |
| 3 | Candidate | 52,000 | 900,402,174 |
| 4 | Baseline | 50,912 | 900,454,770 |
| 5 | Candidate | 52,032 | 900,360,735 |
| 6 | Baseline | 50,848 | 900,047,317 |
| 7 | Baseline | 49,888 | 900,025,118 |
| 8 | Candidate | 51,904 | 900,212,091 |

Divide elapsed time by twice the pair count to get nanoseconds per identity. In the four adjacent block pairs, the candidate reduced that cost by 2.06%, 2.10%, 2.24% and 3.86%. The 2.17% median reduction met the predeclared threshold of four improvements and a median of at least 2%. This measures warm identity reads on one VM. End-to-end command latency and its tail remain unmeasured for this change.

## Historical reconstruction

The 33 flat native C, header and Rust adapter files remain package inputs. Only the `linux-ordinary-library` feature compiles this component. The [ordinary component requirements](../../../../README.md#opt-in-linux-ordinary-component) describe caller eligibility and the continuing obligations after an unconfirmed result.

`SOURCE-MANIFEST.json` and the [reconstruction package](reproduction/README.md) preserve the earlier snapshot at `932c12da9f770a6b609a6f9075ea1923fc2c270f`. Those historical bytes and their prior outcomes are retained. They do not describe the current protected-intake implementation or replace its qualification records.
