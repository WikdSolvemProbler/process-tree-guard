# Experimental ordinary Linux component

This opt-in component provides the ordinary Manual and Auto Rust APIs on enrolled x86-64 GNU/Linux. Manual watches the original parent. Auto also watches its original ancestors through PID 1. The default Linux backend and general CLI routing remain disabled.

The current source starts a protected intake as the original caller's direct child. After authenticating the ordinary caller and enrollment, the intake separates its real, effective and saved UID from the payload UID. The intake creates a boundary sentinel and watchdog, and the watchdog creates the reaper. The payload restores the original ordinary credentials. These are bounded per-invocation processes; no product daemon is installed.

The watchdog and reaper retain physical cgroup cleanup. The intake and boundary participate in the same original first-stop cutoff and bounded settlement protocol. A positive returning result requires the original intake wait and the caller's empty child census in addition to the internal settlement evidence. Missing or late evidence remains unconfirmed; it cannot establish cleanup.

## Current qualification

In an enrolled x86-64 guest, the public Auto API returned `Exited(7)` with all 18 input bytes and EOF, both output streams, an empty argument and a non-UTF-8 argument verified. During execution the observer matched four distinct caller-held pidfds to the original caller, its parent, its grandparent and PID 1. The command’s cgroup retired and the VM exited 0.

In a second Auto run, the caller’s grandparent exited normally after the payload started. The API returned `OwnerEnded`. The caller’s original direct parent consumed its exit status of 126 and remained alive through cgroup retirement. All seven retained process handles indicated termination, and the VM exited 0 without a forced stop. The host checker exited 1 because it expected the Manual fixture’s parent relationship. A corrected offline check verified the Auto relationship against the same recording.

| Auto case | Consumer SHA-256 | Helper SHA-256 |
| --- | --- | --- |
| Normal I/O | `28fb149037a06ccb10acf2b84560860f558d2cd0a1ca6ff59ff2213064992727` | `b378333e67453ba5b98595f9a32cbd024357f37f4c82dd35c47c970cec8d6e44` |
| Grandparent exit | `656395ede16d24be002a14dd2117e2780bf0f4c18d9261b8698377d7db50912a` | `8f3f18548b9f6101e3d92a211af1f9794afe3e661c0f8d07c482887cd6c075e2` |

One enrolled x86-64 VM verified the distinction between two `ENOENT` results. With the helper absent, the public API returned `NotStarted(2)`. After installation, an oversized argument list returned `NotStarted(7)` and a missing payload returned `ExecRefused(2)`. Each caller joined and the enrolled cgroup was empty after each call. The normal payload returned `Exited(7)` with its 18 input bytes, EOF, both output streams, empty argument and non-UTF-8 argument verified. The cgroup retired and the VM exited 0. The original host validator exited 1 after it read a variable before assignment. A corrected offline replay verified all four cases from the original recording.

The consumer SHA-256 was `1848f3b58c65531f8a287bb3569f955e7ab47bcefb9aab61dc69433682098c6a` and the helper SHA-256 was `e8ddbd590fabdb681a42ade66102599f6a92f1577973df73edcd57f7832ce384`. The no-child guarantee comes from recording the first spawn attempt in the caller. An empty cgroup after return alone cannot establish it.

The [compile and link record](../../../evidence/linux-protected-intake-compile-20261129-summary.json) identifies the exact 16 changed native source files, complete package, compiler outputs and linked artifacts. All 45 build and inspection commands completed successfully. The record preserves the earlier transport and compiler failures and their corrections.

The table records one enrolled x86-64 Manual case per outcome on protected-intake revision 004. Each record identifies its separately linked caller and helper artifacts.

| Public API outcome | Original caller exit | Native and host evidence |
| --- | --- | --- |
| `OwnerEnded` | 126 | [Owner loss](../../../evidence/linux-protected-intake-owner-loss-20261129-summary.json). The witness consumed the original owner and adopted caller waits. The original cgroup retired without assistance. The original host batch exited 0. |
| `TimedOut` | 124 | [Deadline](../../../evidence/linux-protected-intake-deadline-native-20261129-summary.json). The VM shut down cleanly. The original host collector exited 1. A separate corrected offline replay verified the typed outcome, original caller join, and unassisted retirement. |
| `Exited(124)` | 124 | [Natural exit](../../../evidence/linux-protected-intake-natural124-native-20261129-summary.json). The owner remained live through retirement. The VM shut down cleanly. The original host collector exited 1. A separate corrected offline replay verified the typed natural outcome, original caller join, and unassisted retirement. |
| `ExecRefused(ENOENT)` | 125 | [Exec refusal](../../../evidence/linux-protected-intake-exec-refused-native-20261129-summary.json). The original caller reported `ECHILD` after the typed refusal. The owner remained live and the original protected cgroup emptied and retired. The original host batch exited 0. |

With the revised process identity and umask readers, the rebuilt x86-64 consumer again returned natural `Exited(124)`. The original cgroup retired and the offline VM exited 0 without a forced stop. The native-name comparison ran separately on ARM64. An ordinary ASCII task name and a multibyte name truncated by Linux yielded the same expected umask through the service reader and the extracted ordinary reader. The previous readers failed on the truncated name.

The enrolled x86-64 Manual API at `8a68c9b` and the final buffer revision below both returned `Exited(7)` for the same normal I/O case. The payload received all 18 input bytes, including NUL and `ff`, followed by EOF. It received an empty argument and the native byte string `6e61746976652dff2d617267`. The observer checked distinct stdout and stderr bytes and confirmed that the original cgroup retired. Both VMs exited 0 without a forced stop. A preliminary attempt stopped before dispatch because the fixture expected an older payload hash.

| Linux I/O run | Consumer SHA-256 | Helper SHA-256 |
| --- | --- | --- |
| `8a68c9b` | `f4a387c41163aca2d394d88b2894286f94304dd0b57b38cf0b87c6803c06698a` | `4c9c8c3e750b5019f34beb78c18997fd303e8c78798bc5ea5522925040be4a2a` |
| Final buffer | `83b60ba7e88ee24817da6d7e0768550503e07d8a6a0f385111c41f0b2a720337` | `be29b255320b258ffd2603f6109638cf1139c9056b6a6fcaa8e7dea9303c1e51` |

The owner-loss, deadline and natural-exit witnesses checked seven original participant pidfds, their process relationships, separated protected and ordinary UIDs, and terminal poll results. The seven polls are observations on held original process objects. Consumed waits are recorded separately. The pre-payload exec-refusal case checks the original caller and protected cgroup. Its `ECHILD` and retirement observations cannot exclude every transient child birth.

The [signal-permission record](../../../evidence/linux-protected-intake-signal-permission-20261129-summary.json) reused the exact linked natural-exit artifacts. A separate, fixture-owned sender with the ordinary workload credentials and six supplied original pidfds made two successful signal-zero control calls on the ordinary roles. Eight `SIGSTOP` and `SIGKILL` requests against the four protected roles returned `EPERM`. The original sender then joined and the natural-exit case retired without assistance. This observation is specific to the tested credentials, supplied handles, signals and enrollment.

The public Rust API closes its private v3 evidence descriptor internally, so these witnesses did not directly inspect its contents. These cases qualify the specific outcomes and enrollment recorded in the evidence. Injected faults, wider hostile-signal behavior, other enrollment environments, default Linux activation and comparative speed remain outside their scope. Each record identifies the original build and source hashes.

### Cost of reading a process identity

Three separate comparisons measured the complete warm `process_identity` call on one ARM64 GNU/Linux VM. Each includes both pidfd validations, the full procfs read and the parser. Each comparison compiled its baseline and candidate together with Rust 1.88, `-C opt-level=3 -C codegen-units=1`. The versions returned the same identities for two held pidfds covering the caller and its parent.

- **Field parsing.** Stopping after the last required field (`3945e569`) removed a temporary vector. The baseline was Git blob `fa3199a4`.
- **Initial buffer.** Replacing `Vec::new()` with `Vec::with_capacity(512)` (`df3fb11a`, private prototype) was compared with the field parser at `3945e569`.
- **Final buffer.** The shipping code (`44f27472`) tries to reserve 512 bytes and uses the original incremental read if that reservation fails. It was compared independently with `3945e569`. The 16,384-byte acceptance limit is unchanged.

Each entry below gives self/parent pairs and elapsed nanoseconds. Each block warmed up with 64 pairs, then timed batches of 32 pairs with `Instant` for at least 900 ms.

| Block | Arm | Field parsing | Initial buffer | Final buffer |
| ---: | --- | ---: | ---: | ---: |
| 1 | Baseline | 50,720 / 900,465,615 | 53,184 / 900,309,942 | 51,456 / 900,117,490 |
| 2 | Candidate | 51,776 / 900,311,202 | 56,448 / 900,274,265 | 55,392 / 900,331,132 |
| 3 | Candidate | 52,000 / 900,402,174 | 56,256 / 900,016,592 | 55,360 / 900,533,191 |
| 4 | Baseline | 50,912 / 900,454,770 | 51,520 / 900,284,411 | 50,336 / 900,328,255 |
| 5 | Candidate | 52,032 / 900,360,735 | 56,064 / 900,190,984 | 54,912 / 900,165,234 |
| 6 | Baseline | 50,848 / 900,047,317 | 51,936 / 900,169,347 | 50,240 / 900,159,796 |
| 7 | Baseline | 49,888 / 900,025,118 | 51,808 / 900,126,669 | 50,400 / 900,307,106 |
| 8 | Candidate | 51,904 / 900,212,091 | 55,840 / 900,285,237 | 55,136 / 900,412,833 |

Divide elapsed nanoseconds by twice the pair count for the cost per identity. Within each adjacent pair of blocks, calculate `1 − candidate cost / baseline cost`. The predeclared threshold for each comparison was four positive reductions and a median reduction of at least 2%.

| Change | Paired reductions | Median reduction |
| --- | --- | ---: |
| Field parsing | 2.06%, 2.10%, 2.24%, 3.86% | 2.17% |
| Initial buffer (prototype) | 5.79%, 8.45%, 7.36%, 7.20% | 7.28% |
| Final buffer | 7.08%, 9.05%, 8.51%, 8.58% | 8.54% |

For the final buffer comparison, the median block cost was 8.937 µs per identity for the baseline and 8.149 µs for the candidate. These measurements cover warm lookups on this guest. They do not measure syscall counts, compare the two buffer variants directly, or establish an end-to-end latency or tail improvement.

## Historical reconstruction

The 33 flat native C, header and Rust adapter files remain package inputs. Only the `linux-ordinary-library` feature compiles this component. The [ordinary component requirements](../../../../README.md#opt-in-linux-ordinary-component) describe caller eligibility and the continuing obligations after an unconfirmed result.

`SOURCE-MANIFEST.json` and the [reconstruction package](reproduction/README.md) preserve the earlier snapshot at `932c12da9f770a6b609a6f9075ea1923fc2c270f`. Those historical bytes and their prior outcomes are retained. They do not describe the current protected-intake implementation or replace its qualification records.
