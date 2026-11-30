# Windows kernel security API timing protocol

Prospective protocol for one capture. The two exact images and their qualification
receipts are bound below.

## Builds and case

A uses the e95 baseline. B uses the 725 kernel security API candidate. Compile
both as feature-free Windows x64 MSVC release images using the same literal
source-stage and Cargo target paths and the same toolchain and flags. Retain
separate build and source receipts and confirm the expected PE import change
before measuring.

| Arm | Exact source identity | Release image bytes and SHA-256 | Build receipt SHA-256 |
| --- | --- | --- | --- |
| A | e95e9ca8c2634a8322b4df25e4233f5e715646a6 | 849408 bytes, 9e651182f3d4a84cb9c345fc5b6cbb23136323d3bd822cfb5411b3405a0fcc7e | 1f03e5a4fdfe5b1737e348214b4741067a34c548d7de7d2288587275f9c16ef7 |
| B | 7256e79cc2a9fff81e1dbc45e7d5ea51109113be | 850944 bytes, 409a414f334fc6a84b2b88fe0177837768ab5c6239122bb241ac12f6a2c7e6b9 | 1f03e5a4fdfe5b1737e348214b4741067a34c548d7de7d2288587275f9c16ef7 |

The two measured feature-free images each passed the exact-image G60 check in
q402. Each test original exited 0 and its cleanup Job accounted one remaining
member before forced drain to zero. Both G60 cases checked two positive
query-and-synchronize opens and four independent denials, in addition to the
existing extension-worker checks.

The candidate ACL matrix also passed its standalone q396 run. An offline
inspection of q397 verified its completed 325-unit native output and all eight
matrix cells while preserving the original failed controller verdict. q398
passed the three cases q397 had not attempted, including candidate G96, using
separately built qualification executables. Only q402 used the exact q400
measured feature-free guard images.

| Qualification record | SHA-256 |
| --- | --- |
| q402 original terminal trace | d2703647fe24cd47a212280953eb4ce79e4228480fbe497014dd656600cb59e2 |
| q402 controller result | 0eb761e50ceedc2367f9239701060a09176d66923b873a07666811aa1b262b98 |
| q402 A case receipt | b7edd1eef03f20c50bfb37410e45eea262835deb5396a41bebc9f96cb989cc55 |
| q402 B case receipt | d60eb37a12b6b510da8c57d99b0451a275f7fa8d3b8fe447991df3d3f94c4aea |
| q396 standalone ACL matrix stdout | a5b72f07883a3b452941513a2411be69cbc58e4fd1ef047b87ff696ff9b10179 |
| q397 unit output offline audit | 7f3214ae54edf7fc7d5f5b8fb4d85db10ec94360784c282e5a121c4f10c37bf9 |
| q398 selected cases result | aef166bab3ae0d9133a51b9a0aa4a3e5c85f741b73a3c1bca6a86822839d6c11 |

The actual build stdout reports rustc 1.98.1 (48a229cea 2026-09-01) and
cargo 1.98.1 (797e8a9bc 2026-08-05), targeting x86_64-pc-windows-msvc.
Both batches verified MSVC 14.51.36231 and Windows SDK 10.0.28000.0.
Both images were freshly built with no crate features or PGO. The actual
library and binary compiler commands used optimization level 3, one codegen
unit, panic=abort and stripped symbols; the library used linker-plugin-lto
and the binary used lto. The build-script profile remained unoptimized.
The final plan pins the exact tool binaries, carrier, stage inputs, runner,
custody helper and qualification receipt bindings.

- Final private plan SHA-256 c8705392190221f8623e0bc9855725dc5a979c1c5d96c07214b6028f464af4af
- Exact private launch packet SHA-256 3e2f7a58f3d0cda70ef3d293088c338ad82d8003403449d51f6acc9823121ec6

The canonical parent Cargo manifest and lockfile were ancestor inputs.
They were outside A's prospective pin list. Their bytes matched the e95
source stage at the retained check between A and B. B added prospective
pins for both files. These build records cover selected direct inputs and
actual build commands, with no claim of complete transitive input capture.

| Arm | Original execution trace SHA-256 | Post-input check SHA-256 | Compiler artifacts SHA-256 | PE import inspection SHA-256 |
| --- | --- | --- | --- | --- |
| A | 480b890d2bddff26326cb954193b33ba1afa882e37c3d1dfbe050191aec0fe28 | 1e7169a230b2f2fee08f799806c610f051b327a031e5a0f4d87fb6327181dbd2 | e3ff2f2d31a5e9994062717bb000bb9d55788a34e99029daf6dc292d44ad8b74 | cc0c2a31fc77ff4f1ca04aec5086bd19d5324f7022101de9adbe30a4e680e9b7 |
| B | cca3d22a66ce084889858eb6b9a123953f85b244c5ea73980135faaf3df69dd8 | 1ccc40aeb668b159b0dbc4b1cbe6b4cc2691305ee9b93053efcc90637f767384 | ad56a600de8ac85d65a424c51fb75be0941584933205149a34cd7243c34a9124 | d1c7884aa73370e847bc89fe39caf5bec245dd6af2840a116d87da88ab6a7836 |

Verified ancestor input record SHA-256 bcad1c344bb52f5f8227d35e525ce20a829aec98c4a341941ce0a321bd522dff.

Compare the total effect of replacing one compiled image with the other in one
default Manual NO_WINDOW relay case. The command deadline is 10 seconds. Use
the same fixed file-backed stdin and expected stdout and stderr, a common held
executable pathname, the existing 0xf000 runner affinity and quiet controls,
and a separate Job for each exposure. Keep the original runner endpoint from
setup through the original process wait and resource and stream readback.
Outer Job drainage follows that endpoint. The private nonvisible station is
verified before any slot intent. The station carrier pipes only the driver's
diagnostics. The relay still uses its file streams.

There is no CPU or RAM admission threshold, floor correction, or concurrent
experiment. This comparison cannot isolate NTMARTA or loader cost, establish
cache state, or establish performance in another mode or across the campaign.

## Fixed schedule

Run one B conditioning exposure as native slot 0 with the same workload and
custody as every measured exposure. Keep its intent, result, streams and
rotation receipt separate. It must pass before starting the measured slots.
The conditioning result does not enter measured summaries.

Run the following 64 measured exposures in order. Each line is one superblock
of four four-slot blocks. There are no resets or pauses at separators.

    BBAA | BAAB | ABBA | AABB
    BBAA | ABBA | BAAB | AABB
    ABBA | BBAA | AABB | BAAB
    ABBA | AABB | BBAA | BAAB

Use native indices 1 through 64, measured indices 0 through 63, four zero-based
periods per block, and the immediately preceding image even across block and
superblock boundaries. Each superblock-period contains one AA, AB, BA and BB.
Each transition has 16 measured rows, and each image has 32.

## Eligibility and failure

Bind every intent and original result by index and retain both original
streams, the rotation receipt, and Job accounting. Verify bank hashes, one
distinct stable bank object per arm, and the same file object through each
before, active and retired handoff. Require original root exit 0, exact relay
streams, and consistent Job accounting with final active count zero and no
cleanup error. Forced outer drainage remains in the results and earns no
natural-cleanup credit. Verify measured milliseconds against recorded
monotonic start and end timestamps.

The existing bounds are 10 seconds per subject, 30 seconds per slot, 36 seconds
of runner reserve before each slot, 150 seconds for the timing runner, and 180
seconds for the outer process-tree guard. The private station carrier waits
120 seconds for the driver, with up to five seconds to join it after a wait
failure. The parent has one 135-second allowance for carrier observation and
stream completion. The carrier may therefore end the batch before the runner
cutoff. Carrier timeout exit 98 is a failed batch.

Any fault stops the capture. Keep all available evidence from the failed
prefix as originally observed and report incomplete custody if forced exit
prevents a receipt from being written. Do not resume the prefix, repeat the
capture, discard observations, or report primary statistics from an
incomplete batch.

## Locked analysis

Keep the conditioner and historical q352 and q343 results separate. All 64
eligible measured exposures from a completed batch enter the analysis.
Summarize each image and transition with elapsed median, nearest-rank p95,
maximum, CPU and peak working-set medians, and forced-drain counts. Report
transition-by-period counts and elapsed medians.

For each of the 16 matched superblock-period sets, use exact elapsed
nanoseconds to compute these signed contrasts:

- Current-image contrast with previous A, AB minus AA.
- Current-image contrast with previous B, BB minus BA.
- Current-image contrast on repeat, BB minus AA.
- Current-image contrast on switch, AB minus BA.
- Switch-minus-repeat for current A, BA minus AA.
- Switch-minus-repeat for current B, AB minus BB.
- Balanced current-image contrast, the mean of AB minus AA and BB minus BA.

For each contrast report the median and negative, positive and zero counts.
For the balanced contrast also report all 16 values and the median and signs by
period and by superblock. A negative current-image contrast favors B for that
comparison. Disclose disagreement across strata without adding a threshold or
claiming equivalence, general superiority, or contribution from a specific
startup component.
