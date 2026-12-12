<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

# benchmark

## Contents

- [benchmark](#benchmark)

This folder holds the records of the preserved competitor set of the suite. The campaign runs against these competitor programs as found; the programs are fetched from their pinned release archives and are not tracked here.

**Belongs here:** The preserved set, and the results record of the benchmark.

**Does not belong here:** Run output of a campaign. A run writes its output in its own run folder, not here.

`results-record.json` states the outcomes, the SHA record, and the competitor programs of the benchmark.

The [benchmark specification](../../SPEC_Benchmark.md) records the evaluation contract, review requirements, and freeze gate.

The public reduced report has a short, offline reproduction procedure with its verification limits. [Replay the public report](../evidence/reduced-run/README.md#replay-the-public-report)

The November 17 Windows capture is available as a numerical replay with every recorded slot. [Replay the Windows measurements](../evidence/windows-campaign-20261117/README.md)

## Linux short commands, 2 December 2026 UTC

Both enrolled modes returned the correct status and took longer than GNU `timeout` in all eight blocks. One single-threaded caller ran `true` or `false` four times each per arm on an offline Ubuntu 24.04 x64 VM with two virtual CPUs and 1,536 MiB RAM. The guard used the public API at [`6ff995d`](https://github.com/WikdSolvemProbler/process-tree-guard/commit/6ff995dccdaaa60e8093fa71e6e0a9564dc2b4f6). The controls have different cleanup and owner guarantees.

| Caller operation | Median ms | Min–max ms | Median paired difference vs GNU timeout, ms |
|---|---:|---:|---:|
| Direct | 0.995 | 0.903–1.757 | — |
| GNU timeout | 2.325 | 2.074–3.935 | — |
| Manual | 6.874 | 5.846–7.701 | +4.406 |
| Auto | 7.510 | 6.368–15.557 | +4.987 |

The first launch was Auto and was its slowest. All 32 slots are included. The order balances positions and adjacent arms within blocks for each exit code. Elapsed time runs from before dispatch to the returned outcome, including command construction and wait for the controls. The guard and GNU timeout had two-second limits. Direct execution shared the outer finite VM supervision. A subsequent `waitid` returned `ECHILD` after every command.

A second fresh VM used the same helper and a diagnostic caller with recording on or off. All 32 commands passed. In all eight recorded Manual calls, the largest interval ran from return of the startup authorization call to first stop selection (median 5.105 ms). It includes further guarded startup, scheduling, execution and exit observation. Stop selection to API return took a median 1.271 ms. The paired median with recording minus without was +0.041 ms for Manual and +1.388 ms for Auto. Auto exceeded the prespecified ±0.5 ms sensitivity screen. Neither estimate proves equivalence. The two VMs cannot apportion the GNU timeout gap or establish a p95 ranking.

Both callers subsequently verified refusal of a missing executable. The observer joined the original caller and verified an empty protected cgroup in each VM. It did not independently hold every short-lived descendant. One preparation stopped before boot on an existing file. Neither VM needed forced cleanup.

To reproduce the tables, extract the [Linux data](../evidence/linux-ordinary-request-capture-20261201.zip) and run `python -I -B short/analyze.py` with a finite deadline. The `short` folder includes ordered observations, SHA-256 identities, both consumers and the timing probe. The first comparison uses Rust `Instant`. The diagnostic uses `CLOCK_BOOTTIME` for every offset, in nanoseconds. Its seven columns mark native preflight entry, authorization entry and return, first stop selection, then completion of the payload, reaper and intake waits. These are observations, not kernel exit timestamps. All 16 recorded timelines were ordered and reconciled to elapsed time. Lowercase arms disable recording and use −1 for absent offsets.

### Short-command p95 on the revised helper

At [`bc3c4df`](https://github.com/WikdSolvemProbler/process-tree-guard/commit/bc3c4df50aabd6cbeede6a6fe3bf12aabc48ce2e), GNU timeout was faster at p95 than both enrolled modes on each command. All 1,024 launches produced the expected exit code and left no child for the caller to wait on. Direct execution is a timing control. The three guarded operations have different protection contracts.

| x64 Linux, 128 per arm | Direct, ms | Fastest to slowest guarded operations, p95 ms | Manual / Auto place |
|---|---:|---|---|
| `true`, exit 0 | 1.63 | GNU timeout 4.32 < Manual 8.63 < Auto 9.42 | 2 / 3 |
| `false`, exit 1 | 1.60 | GNU timeout 3.89 < Manual 9.80 < Auto 9.98 | 2 / 3 |

| Difference of p95s, ms | Estimate | Paired 95% interval | Adjusted interval |
|---|---:|---|---|
| Exit 0, Manual − timeout | 4.31 | [3.45, 5.95] | [3.10, 6.45] |
| Exit 0, Auto − timeout | 5.10 | [3.49, 6.13] | [3.19, 6.79] |
| Exit 0, Manual − Auto | −0.78 | [−1.77, 1.02] | [−2.37, 1.51] |
| Exit 1, Manual − timeout | 5.91 | [4.12, 7.26] | [3.83, 8.27] |
| Exit 1, Auto − timeout | 6.09 | [4.06, 7.99] | [3.56, 8.72] |
| Exit 1, Manual − Auto | −0.18 | [−2.16, 1.65] | [−3.88, 2.34] |

The design was fixed before execution. One fresh VM used the same caller context, endpoints and limits as the shorter comparison, with no phase probe. Each of 32 rounds shuffled eight balanced orders (seed 61695). Each command had four blocks per round. The 122nd ordered value defines p95, leaving six higher observations per arm. Each of 20,000 draws sampled 16 adjacent circular pairs of rounds jointly across arms (seed 61696). The last column uses Bonferroni adjustment for nominal 95% coverage across six contrasts. The guard modes cannot be distinguished at p95. The intervals describe this VM session and are sensitive to the small number of upper-tail observations.

The follow-up at [`a7e3889`](https://github.com/WikdSolvemProbler/process-tree-guard/commit/a7e388946c794021b292978a55fe66b7fd796cfd) used the same caller source and frozen design. The helper and native caller archive matched CI byte for byte. The first attempt stopped at host admission before the VM started and contributed zero observations. The second completed all 1,024 launches in the scheduled order in one fresh x64 Linux VM. Every command returned the expected status, and the child-wait check after each timed call found no child to reap. The guest’s protected cgroup was empty and retired. Both host Jobs emptied without forced termination.

| Linux x64 follow-up, 128 per arm | Direct control, p95 ms | 1st of 3, GNU timeout | 2nd of 3, Manual | 3rd of 3, Auto |
|---|---:|---:|---:|---:|
| `true`, exit 0 | 1.8301 | 3.7071 | 8.6404 | 9.7679 |
| `false`, exit 1 | 1.8739 | 3.5397 | 8.5639 | 10.2329 |

| Difference of p95s, ms | Estimate | Paired 95% interval | Adjusted interval |
|---|---:|---|---|
| Exit 0, Manual − timeout | +4.93 | [3.73, 6.63] | [3.24, 6.63] |
| Exit 0, Auto − timeout | +6.06 | [4.19, 7.98] | [3.79, 8.03] |
| Exit 0, Manual − Auto | −1.13 | [−3.24, 0.61] | [−3.61, 1.29] |
| Exit 1, Manual − timeout | +5.02 | [4.35, 6.42] | [4.09, 6.48] |
| Exit 1, Auto − timeout | +6.69 | [4.72, 8.96] | [4.42, 9.35] |
| Exit 1, Manual − Auto | −1.67 | [−3.41, 0.32] | [−4.07, 0.72] |

GNU timeout had the lowest guarded p95 on both commands. Manual ranked ahead of Auto in the sample, with both adjusted intervals spanning zero. This comparison measured normal returns and provides no timeout-cleanup ranking. Its end-to-end timings leave the cause of the gap open.

To replay the follow-up from the [data package](../evidence/linux-ordinary-request-capture-20261201.zip), copy `short/tail/analyze.py`, `detail.txt` and `elf.txt` from that directory to a fresh directory. Place `short/tail/a7e3889-002/tail.txt` beside them and run the analyzer there with `timeout --kill-after=5s 120s python3 -I -B analyze.py`. The final eight lines give the follow-up ranks and contrasts. Earlier output describes historical phase and executable-format studies. The accompanying `a7e3889-002/summary.json` records executable and row hashes, exact intervals and cleanup outcomes. The first attempt remains in `a7e3889-admission.json`.

### Startup and helper validation

In a separate diagnostic build from `ef8a46e`, all 32 Manual calls succeeded. Sixteen recorded the existing clock sample before `execve`. The median fraction of elapsed time before that point was 68.7%. The within-launch intervals to that point, from there to first stop selection, and from selection to return had medians of 6.974, 1.744 and 1.370 ms. These include scheduling. In three launches, the helper began creating the boundary process before the caller recorded its return from authorization. The replay excludes that overlapping return from the sequential timeline. Median paired recording cost was +1.252 ms. Both arms used four extra helper clock samples and a larger private receipt. These timings cannot apportion the unmodified guard’s delay.

The Linux helper had ten ELF program headers. The revised parser reads them in one batch on the held file after validating the table bounds. For larger tables the limit is 16 entries per batch. It still rejects interpreters, missing loadable segments and short reads. A transient short read can refuse a larger request. Tests with stable inputs matched the original parser at both sides of the batch boundary, including a truncated record after an interpreter.

In a new VM, both parsers read the same held helper. All 24 balanced blocks favored batching. Median time per warmed validation fell from 2.165 to 0.402 µs. The median paired reduction was 81.30% (block range 74.18–87.88%). Each arm had 128 warmups, then 256 checks per block. Acceptance required at least 20 wins, a median paired reduction of at least 5%, and passing the input checks. All 32 subsequent commands and the final missing-executable refusal passed. An earlier diagnostic consumer failed to link before testing. No whole-command or tail improvement is established by this parser comparison.

Extract the [Linux package](../evidence/linux-ordinary-request-capture-20261201.zip) and run `python -I -B short/tail/analyze.py` under a finite deadline. That folder contains ordered elapsed observations in ns, source overlays, binary hashes and the replay for these three independent VM sessions. The probes were confined to diagnostic builds. Each VM verified an empty protected cgroup and exited without forced cleanup.

## Linux ordinary request preparation, 1 December 2026 UTC

The Linux caller writes the program arguments and environment into a sealed file before starting the helper. The change batches short records in 1 KiB of existing scratch space. The native comparison timed request capture and descriptor close in one x86-64 GNU/Linux VM. Both implementations produced identical sealed bytes, decoded arguments, environment, descriptor flags and final offsets. Both refused the oversized input.

| Synthetic input | Baseline, µs | Batched, µs | Paired time change, 95% interval |
| --- | ---: | ---: | ---: |
| Tiny | 7.29 | 6.65 | −5.84% [−9.24%, −1.39%] |
| 12 arguments and 48 environment entries | 22.76 | 8.29 | −63.86% [−65.28%, −62.42%] |
| Mixed short and large records | 12.18 | 11.45 | −4.58% [−7.93%, −0.64%] |

Each input had 12 paired blocks, balanced by which implementation ran first. Each arm in a block captured and closed 16,000 requests. The times are medians of the 12 block means. The percentage is the geometric mean of the paired ratios, with 10,000 paired bootstrap resamples. All 36 pairs completed in the single run. The diagnostic used GCC 13.3 at `-O3`. The Cargo release build uses `-O2`. End-to-end command latency and per-command tail latency were unmeasured.

To reproduce the table, extract the archive and run `python -I -S -B analyze.py observations.json` under a finite deadline. The archive includes the frozen design, original order, clock readings, both C sources and a bounded rebuild script. [Linux request-capture data and replay](../evidence/linux-ordinary-request-capture-20261201.zip)

### Descriptor capture under an absolute deadline

On 3 December 2026 the existing Linux caller scanned and duplicated 2,048 inheritable descriptors in a median 2.070 ms across 12 baseline blocks. The revised caller checks the original deadline during that scan and closes any partial set on expiry. A fresh x86-64 Linux guest ran 24 balanced paired blocks for each of six conditions, with 288 observations in total. The component ran before payload launch.

| Workload | Stock median | Revised median | Median paired change, 95% block-bootstrap interval |
| --- | ---: | ---: | ---: |
| 2,048 inheritable, 1 ms budget, capture only | 3.410 ms | 1.259 ms | −1.614 ms [−2.538, −1.218] |
| Same workload, through descriptor release | 3.584 ms | 1.259 ms | −1.787 ms [−2.744, −1.411] |

Stock completed capture after the cutoff in all 24 pairs. The revision refused capture and released every duplicate in all 24. Return took 1.044–4.615 ms. Through-release time includes copying accepted descriptor numbers in the fixture. With a 10 ms budget both arms preserved the full set in all 24 pairs, and the revision cost 0.370 ms through release [0.187, 0.508]. For eight descriptors, the upper 95% bounds on extra capture time were 1.70 µs with close-on-exec and 8.45 µs with inheritance. The experiment measured neither command p95 nor whole-tree cleanup time. A separate local VM ran the published release consumer at `f29a75d`. Its natural exit returned `Exited(124)`, all seven held original process handles signaled, and the protected cgroup retired. [Public release verification](../evidence/linux-ordinary-result-cause-natural-exit-20261130-summary.json)

Four empty-set releases measured zero clock ticks. The initial host parser rejected those rows. Offline replay accepted zero for an empty set and retained all 288 original observations and the original decision thresholds. The archive includes the ordered rows, schedules, executable identities, sources and replay. [Linux data package](../evidence/linux-ordinary-request-capture-20261201.zip) · [Deadline repair](https://github.com/WikdSolvemProbler/process-tree-guard/commit/964be80dd67ba0fa68423a157d1ad88211a759ed)

### Reusing the full 4 KiB request buffer

The ordinary Linux caller now batches argument and environment entries using all 4 KiB of its existing buffer. On the 12-argument, 48-entry input, the caller wrote the same 2,785 bytes in four writes, down from six. Capture and close took 5.92% less time under the paired analysis. The candidate was faster in 23 of the 24 blocks.

| Input | 1 KiB, µs | 4 KiB, µs | Paired change, 95% interval | Writes, 1 KiB → 4 KiB |
| --- | ---: | ---: | ---: | ---: |
| Tiny | 5.24 | 5.29 | +0.13% [−1.20%, +1.62%] | 4 → 4 |
| 12 arguments and 48 environment entries | 6.12 | 5.70 | −5.92% [−7.06%, −4.72%] | 6 → 4 |
| Mixed short and large records | 8.74 | 8.09 | −8.67% [−9.90%, −7.22%] | 10 → 6 |
| Records near both buffer boundaries | 12.40 | 11.31 | −9.30% [−10.62%, −7.90%] | 16 → 10 |

Both implementations used GCC 13.3.0 and the Cargo production object flags, including `-O2`. One unprivileged x86-64 Linux VM completed all 1,572,864 timed captures. Each time column is the median of 24 block means. The percentages use paired within-block ratios and 10,000 circular resamples of four consecutive blocks. The typical input cleared its 2% improvement threshold and all other inputs cleared their 2% non-regression limits. Counts came from separate untimed functions. Both arms produced identical sealed bytes and decoded records, preserved descriptor flags and offsets, and rejected oversized input. Two host setup failures occurred before either arm ran. The sampled VM exited naturally.

This comparison measured warmed request preparation. This component comparison did not measure individual-call p95 or full command latency. To replay the paired effects and write counts, extract the archive and run `python3 -I -B capacity/analyze.py capacity/observations.txt` under an independent deadline. The `capacity` directory contains the sources, schedule, ordered times and build identity. [Preregistered criteria](https://github.com/WikdSolvemProbler/process-tree-guard/blob/45bcb8767532843c0e73dc2bb3b54aae84065358/tests/benchmark/README.md#preregistered-request-buffer-comparison) · [Request-capture data and replay](../evidence/linux-ordinary-request-capture-20261201.zip)

### Batching the Linux request header and path

When the header, security label and program path fit in the existing 4 KiB buffer, the ordinary Linux caller writes them with the arguments and environment. Longer prefixes still use the original writes. The comparison used the stock source at `484725d` and the exact source shipped in `9eb4e2e`. [Design published before the run](https://github.com/WikdSolvemProbler/process-tree-guard/blob/a7577b527e3e870827883067faf2d91a9990b6eb/tests/benchmark/README.md#predeclared-request-prefix-comparison)

| Input | Stock / revised, µs | Paired change in capture and close time, 95% interval | Writes stock → revised |
| --- | ---: | ---: | ---: |
| Tiny | 7.68 / 6.50 | −13.84% [−16.37%, −11.66%] | 4 → 1 |
| 12 arguments and 48 environment entries | 8.05 / 7.61 | −8.00% [−11.37%, −4.67%] | 4 → 1 |
| Mixed short and large records | 11.66 / 10.98 | −4.19% [−7.79%, +0.70%] | 6 → 3 |
| Records near the buffer boundaries | 16.58 / 15.33 | −8.34% [−13.19%, −3.44%] | 10 → 7 |

One unprivileged x86-64 Linux VM completed all 384 scheduled chunks (1,572,864 warmed captures). Each time column is a median of 24 block means. The percentage is the geometric mean of within-block time ratios. The intervals resample complete chronological blocks and apply per input. All four predeclared thresholds passed. The mixed input permits a small slowdown. Both writers produced identical sealed files, decoded arguments and environment, descriptor flags and offsets. Both rejected the oversized request. Prefixes of exactly 4,096 and 4,097 bytes passed the byte checks. This endpoint measures request preparation through file close. Whole-command latency and p95 were unmeasured.

A separate offline VM ran the published release with a natural-exit consumer and detached descendant. The caller reported `Exited(124)`. All seven original process handles signaled, the protected cgroup retired, and the emulator exited without forced drainage. The packaged crate contained the measured serializer and the packaged helper matched the one run in the VM. [Release build and artifact](https://github.com/WikdSolvemProbler/process-tree-guard/actions/runs/47187652317/job/144544088046)

To reproduce the result, extract the archive and run `python -I -B prefix/replay.py` under a finite deadline. The `--stage-build FRESH_DIRECTORY` option reconstructs the native fixture from the archived sources. [Ordered observations, sources and replay](../evidence/linux-ordinary-request-capture-20261201.zip)

### Linux argument preparation

The ordinary Linux adapter now validates argument bytes in order, copies them into one buffer and builds the pointer table after the final write. The native caller copies the arguments into its sealed request. The change met all four [adoption criteria](https://github.com/WikdSolvemProbler/process-tree-guard/blob/845c8e2d062f56b916eca8eeaecd921a68e7d392/tests/benchmark/README.md#linux-argument-preparation) against `ba550eb`. Execution time for the complete command and individual-call p95 were outside the comparison.

| Input | Original / packed ns per call | Time change and interval (%) | Faster blocks |
| --- | ---: | ---: | ---: |
| 1 short | 38.46 / 23.66 | -37.63 [-39.10, -33.69] | 31/32 |
| 4 mixed | 67.26 / 35.64 | -47.06 [-47.42, -46.69] | 32/32 |
| 1,024 × 32 bytes | 12810.55 / 4208.59 | -66.97 [-67.19, -66.75] | 32/32 |
| 1 × 32 KiB | 1738.23 / 1633.24 | -7.03 [-9.88, -4.91] | 31/32 |

One offline x86-64 Linux VM ran both conversion blocks in a static Rust 1.88 executable (optimization level 2, fat LTO, one codegen unit). Timing covered preparation and release of the buffers. The first numeric column reports medians of block averages. The change is the geometric mean of paired block ratios minus one. Both orders and all quarters favored the packed version. The intervals use 16,000 joint circular resamples of four consecutive blocks, with nominal 95% Bonferroni coverage across four inputs. All 528 chunks are retained, including 16 warmups.

Both blocks produced the same argument bytes, null sentinel and errors for an empty vector or embedded null bytes. In a separate enrolled Auto run the payload received three empty arguments, two adjacent, and one argument containing byte `0xff`. It consumed 18 bytes and EOF. Both streams matched, the API returned `Exited(7)` and all seven original pidfds signaled exit. Neither VM needed fallback cleanup. The temporary Auto consumer and helper SHA-256 values were `e2ed369f09899162acbb6a8961e7ad88ae95b06c8317ba96c300d2ed9bf1ca2c` and `fdacf4616403e3ea948bcff1329af3d9d86dc51dbb851355eb10d2f96eac745e`.

Extract the [Linux data](../evidence/linux-ordinary-request-capture-20261201.zip) and run `python -I -B argv/analyze.py` under a finite deadline to reproduce `argv/results.json`. The timing source is `argv/argv.rs`. Ordered CSV fields are block (0 is warmup), input (0–3 in table order), chunk, packed flag, calls and elapsed nanoseconds. The preregistration pins the adapter, executable and analysis hashes.

### Linux process-identity comparison

The selected owner-check change reserves 256 bytes on a best-effort basis and reads the complete pidfd information record as a stream. Both versions returned identical identities for the same held self and parent pidfds on unprivileged Linux.

| Architecture | Time change (95% interval) | Paired blocks faster | Read syscalls per 256 self/parent pairs |
| --- | ---: | ---: | ---: |
| ARM64 | −15.44% (−16.32% to −14.42%) | 24/24 | 5,120 → 3,072 |
| x86-64 | −9.56% (−12.78% to −6.57%) | 21/24 | 4,096 → 3,072 |

The initial ARM64-only screen used Rust’s size-aware file reader, which can issue a seek. That variant took 6.67% less time (95% interval, 6.42%–6.92% faster). The streaming variant was then confirmed on each architecture. Each run used 24 balanced ABBA/BAAB blocks, four chunks per block and 2,048 self/parent pairs per chunk. The estimate is the geometric mean of within-block time ratios. The 95% interval uses 10,000 circular resamples of four consecutive blocks with seed 202612013. Both confirmation runs passed the frozen criterion of complete observations, exact identity agreement, fewer read syscalls and an upper confidence bound at or below −2%. This measured the warmed identity check on the tested Linux hosts. Command startup, whole-guard runtime and tail latency were outside the measurement. [Preregistered plan](https://github.com/WikdSolvemProbler/process-tree-guard/blob/8ca611fb07fe4c9a6a0e677c5ff665f0f9e7913c/tests/benchmark/README.md#preregistered-linux-process-identity-comparison) · [Sources, plans and ordered observations](../evidence/linux-ordinary-request-capture-20261201.zip)

Separate checks from the extracted Cargo package built the x86-64 release library and staged its matching static helper. On ARM64, the source install succeeded and all 12 native release client tests passed.

Extract the owner-check directory from the archive. Within it, replay the three stored captures with Python 3.

~~~sh
timeout -s KILL 30s python3 replay.py initial/plan.json initial/arm64.txt
timeout -s KILL 30s python3 replay.py confirmation/plan.json confirmation/arm64.txt
timeout -s KILL 30s python3 replay.py confirmation/plan.json confirmation/x86-64.txt
~~~

To collect a new sample, run the following as an unprivileged user from owner-check/confirmation with Rust 1.88 and a native GNU/Linux toolchain. The ARM64 command also works in owner-check/initial for the screened variant. The x86-64 build requires the target linker and static C runtime.

~~~sh
# ARM64
timeout -s KILL 90s rustc --edition=2021 --crate-name identity_ab -C opt-level=3 -C codegen-units=1 identity-ab.rs -o identity-ab
# x86-64
timeout -s KILL 90s rustc --edition=2021 --crate-name identity_ab -C opt-level=3 -C codegen-units=1 -C lto -C panic=abort -C strip=symbols -C target-feature=+crt-static -C relocation-model=static identity-ab.rs -o identity-ab
# On the same architecture where the binary was built
timeout -s KILL 30s ./identity-ab > new.txt
timeout -s KILL 30s python3 ../replay.py plan.json new.txt
~~~

## Windows comparison, 1 December 2026 UTC

The `a26ddbf` Windows CI build completed all 420 measured workloads with the expected outcomes. ProcessKit 0.3.4 and SysPrims 0.5.1 also passed 420. Nuewframe 1.0.0 passed 216. The historical cleanup check rejected all 180 timeout and 24 scaling cases. Each of those 204 trial Jobs still had active members and required forced drainage. [Protocol and input identities](windows-phase-a-current-a26ddbf-20261130-protocol.md) · [Download all observations and the result summary](../evidence/windows-current-competitors-a26ddbf-20261201.zip)

The latency rows below were measured on the Windows x64 CI build at `a26ddbf`. The x64 builds at `77dfef85` and `bf3f0e3` have the same 738,816-byte executable section as the measured guard. Its SHA-256 is `e03884b5f8a678254557258e2a85faf02754f48e969ddfff9ce49b901d823fd4`. The `a26ddbf` and `77dfef85` builds both used rustc 1.100.1 on Windows runner image `20261123.321.1`. Their 865,280-byte guard files differed at 23 bytes in PE timestamps and the CodeView identifier. Import, unwind and load-configuration data matched. At `bf3f0e3`, the full guard differed at 28 bytes in the PE headers and read-only data. Its file SHA-256 was `902eb1502ee88b5c0af893281d28741c80b4960a7ddcd0f6a3ed0512b9bf4b68`, compared with `d7a84551ffd0dee6644f190c3dac83da6a303f193af5b4ff37f961c80a3733f0` for the measured build. Runtime latency was measured only on `a26ddbf` in this comparison. [Measured build](https://github.com/WikdSolvemProbler/process-tree-guard/actions/runs/46572809020/job/142387811053) · [77dfef85 build](https://github.com/WikdSolvemProbler/process-tree-guard/actions/runs/46648631099/job/142646480020) · [bf3f0e3 build](https://github.com/WikdSolvemProbler/process-tree-guard/actions/runs/46716146441/job/142888635084)

**Historical supervision.** In the 1,940-slot campaign and its 512-slot DETACHED follow-up, one copy of process-tree-guard launched the outer command and another launched the Python controller. Both copies were already active when slot timing began, including for competitor slots. Their effect on scheduling and process lifetime was unmeasured. All historical rows retain that launch context.

| Fast workload, milliseconds | NO_WINDOW median | NO_WINDOW p95 | DETACHED median | DETACHED p95 |
| --- | ---: | ---: | ---: | ---: |
| process-tree-guard | 75.48 | 264.71 | 45.95 | 210.82 |
| ProcessKit | 117.10 | 417.27 | 89.54 | 280.76 |
| SysPrims | 77.29 | 177.38 | 54.42 | 207.96 |
| Nuewframe | 69.51 | 339.27 | 42.64 | 81.50 |

The guard had the lowest median and p95 for successful two-second timeout cleanup in both contexts. Nuewframe had the lowest fast-workload median in both. Both floor-control comparisons exceeded the preregistered 5% tolerance, and 23 of 144 parent-process resource comparisons missed the rank criterion, all on CPU. The campaign verdict is **incomplete** with 39 standing findings.

The ZIP retains all 1,940 original slots, 54 pricing rows and the original summary byte for byte. Its updated SHA-256 is `ff7fddf51fe7cbfcbb5d4aa01ea8f37da53074d0c070fb2e516b377a591e97a8`. To reproduce the original table, select `kind=measured`, `path=fast`, `outcome=ok` and group by arm and context. Of the 90 ordered elapsed times, average values 45 and 46 for the median and take value 86 for p95. Keep forced-drain rows.

The Windows archive also preserves the exact measured x64 guard images and common headless fixture under `inputs/`. See `inputs/README.md` for SHA-256 values, the pinned rival files and the scope of each image. Offline replay reads the existing data. A fresh run requires the documented independent Windows Job and host admission.

### Windows p95 rankings

G is process-tree-guard, S is SysPrims, P is ProcessKit and N is Nuewframe. Each cell lists eligible rivals from fastest to slowest in milliseconds. G’s place is descriptive. The original four-way run at `a26ddbf` used guard supervision. The endpoint includes the controller’s own work, including survivor checks on timeout, and excludes subsequent Job drainage.

| Original workload | Context | n per eligible arm | Ordered p95, ms | G place |
|---|---|---:|---|---:|
| fast | DETACHED | 90 | N 81.50 < S 207.96 < G 210.82 < P 280.76 | 3/4 |
| kill | DETACHED | 90 | G 2512.91 < S 2550.26 < P 2629.67 | 1/3 |
| fast | NO_WINDOW | 90 | S 177.38 < G 264.71 < N 339.27 < P 417.27 | 2/4 |
| kill | NO_WINDOW | 90 | G 2536.90 < S 2616.44 < P 2649.26 | 1/3 |

Nuewframe had zero accepted cleanups in 90 two-second timeouts and 12 scale trials per context. At drainage, every timeout Job reported one active member. Every scale Job reported 3, 39, 8 or 72 for deep-4, deep-40, wide-8 or wide-72, respectively. The archived PID check and Job counts do not identify the original process generations. Its elapsed times remain in the data but have no eligible time rank. Short-command ranks retain post-endpoint outer drainage.

<details>
<summary>Uncertainty in the original four-way comparison</summary>

The controller shuffled individual slots globally. Equal repetition numbers do not identify contemporaneous pairs. The following sensitivity analysis uses order statistics 80 and 90 for each arm’s p95. Under independent, stationary sampling within each arm, binomial coverage exceeds 97.5% per arm. Subtracting opposite endpoints gives at least 95% coverage per difference. The host conditions do not establish the sampling assumptions. These bounds are unpaired and do not cover all contrasts simultaneously.

| Workload / context | Rival | G minus rival p95, ms | Conditional bounds, ms |
|---|---|---:|---|
| fast / DETACHED | N | 129.32 | [-149.74, 352.78] |
| fast / DETACHED | S | 2.86 | [-562.73, 345.35] |
| fast / DETACHED | P | -69.94 | [-477.18, 230.59] |
| kill / DETACHED | S | -37.36 | [-477.98, 1116.92] |
| kill / DETACHED | P | -116.77 | [-435.68, 1085.01] |
| fast / NO_WINDOW | S | 87.33 | [-572.26, 285.94] |
| fast / NO_WINDOW | N | -74.56 | [-245.43, 285.85] |
| fast / NO_WINDOW | P | -152.56 | [-468.13, 159.09] |
| kill / NO_WINDOW | S | -79.54 | [-669.07, 384.02] |
| kill / NO_WINDOW | P | -112.36 | [-699.92, 387.03] |

</details>

| Short-command session | Context | n per arm | Ordered p95, ms | G place | G minus rival, paired 95% interval, ms |
|---|---|---:|---|---:|---|
| Guard supervision, off | DETACHED | 128 | N 47.16 < G 48.48 | 2/2 | +1.32 [−5.08, +5.22] |
| Guard supervision, on | DETACHED | 128 | N 45.69 < G 46.10 | 2/2 | +0.41 [−5.25, +5.05] |
| Independent, off | DETACHED | 128 | G 90.45 < N 97.46 | 1/2 | −7.01 [−15.44, +10.61] |
| Independent, on | DETACHED | 128 | N 88.45 < G 106.15 | 2/2 | +17.70 [−11.06, +30.87] |
| Independent, off | NO_WINDOW | 128 | G 145.92 < S 166.96 | 1/2 | −21.05 [−38.68, +9.00] |
| Independent, on | NO_WINDOW | 128 | G 138.50 < S 148.81 | 1/2 | −10.31 [−21.57, +0.32] |
| Flags, no new group | DETACHED | 192 | G 37.62 < N 39.77 | 1/2 | −2.15 [−7.17, +3.55] |
| Flags, new group | DETACHED | 192 | N 38.84 < G 43.89 | 2/2 | +5.05 [−2.61, +9.92] |
| Flags, no new group | NO_WINDOW | 192 | N 56.89 < G 60.03 | 2/2 | +3.14 [−2.50, +9.70] |
| Flags, new group | NO_WINDOW | 192 | G 58.12 < N 58.16 | 1/2 | −0.04 [−20.73, +4.41] |

On and off refer to the external observer. The first six rows use the published executable. The flags comparison used `faad7cf`. Intervals use the original paired block resampling within each session. No interval demonstrates superiority, and spanning zero does not establish equivalence.

<details>
<summary>Sparse workloads and diagnostic samples</summary>

For three or twelve observations the nearest-rank p95 is the largest single value. There is no defensible population ranking or finite two-sided distribution-free 95% interval for p95. Malformed inputs can elicit different behavior across tools. These are timings of the recorded responses only. All measured scale trials presented the required number of distinct descendants.

| Original workload | Context | n per arm | Ordered sample maximum, ms | G place |
|---|---|---:|---|---:|
| deep-4 | DETACHED | 3 | S 2177.69 < G 2189.42 < P 2640.74 | 2/3 |
| deep-40 | DETACHED | 3 | G 2256.71 < S 2261.51 < P 2373.49 | 1/3 |
| empty-command | DETACHED | 3 | N 15.04 < G 24.37 < P 32.51 < S 45.93 | 2/4 |
| malformed-timeout | DETACHED | 3 | S 14.38 < N 19.29 < P 32.88 < G 121.18 | 4/4 |
| non-unicode-argument | DETACHED | 3 | N 21.98 < G 23.20 < S 32.83 < P 611.39 | 2/4 |
| nonexistent-program | DETACHED | 3 | G 20.31 < N 21.11 < S 21.95 < P 184.01 | 1/4 |
| out-of-range-timeout | DETACHED | 3 | G 18.96 < N 40.13 < S 50.52 < P 89.35 | 1/4 |
| over-long-argument | DETACHED | 3 | G 40.52 < N 50.94 < S 55.00 < P 246.12 | 1/4 |
| wide-72 | DETACHED | 3 | S 2233.23 < G 2311.20 < P 2619.20 | 2/3 |
| wide-8 | DETACHED | 3 | P 2265.19 < G 2433.70 < S 2454.14 | 2/3 |
| deep-4 | NO_WINDOW | 3 | G 2259.85 < P 2367.04 < S 2372.35 | 1/3 |
| deep-40 | NO_WINDOW | 3 | P 2418.48 < S 2470.06 < G 2577.66 | 3/3 |
| empty-command | NO_WINDOW | 3 | N 53.73 < P 53.86 < G 59.44 < S 360.90 | 3/4 |
| malformed-timeout | NO_WINDOW | 3 | G 38.30 < N 40.54 < S 61.89 < P 67.77 | 1/4 |
| non-unicode-argument | NO_WINDOW | 3 | G 33.59 < S 52.72 < P 214.90 < N 547.74 | 1/4 |
| nonexistent-program | NO_WINDOW | 3 | S 63.82 < N 109.21 < G 179.24 < P 510.34 | 3/4 |
| out-of-range-timeout | NO_WINDOW | 3 | G 47.52 < N 100.51 < P 133.00 < S 387.06 | 1/4 |
| over-long-argument | NO_WINDOW | 3 | G 60.58 < N 67.33 < S 105.19 < P 329.58 | 1/4 |
| wide-72 | NO_WINDOW | 3 | P 2330.85 < S 2508.32 < G 2720.14 | 3/3 |
| wide-8 | NO_WINDOW | 3 | S 2580.01 < P 2673.16 < G 2676.19 | 3/3 |

| Separate diagnostic | Context | n per arm | Ordered sample maximum, ms | G place |
|---|---|---:|---|---:|
| fast | NO_WINDOW | 12 | G 107.60 < S 124.34 < P 137.24 | 1/3 |
| wide-72 | NO_WINDOW | 12 | G 2466.53 < P 2674.21 | 1/2 |

</details>

Extract `analysis/ranks.py` from the [Windows data](../evidence/windows-current-competitors-a26ddbf-20261201.zip). Run it with Python and the ZIP path as its only argument under a finite deadline. It calculates the eligible original ranks and conditional bounds and reads the paired contrasts from the separate sessions. macOS has no qualified guard or comparative timing sample.

#### Matched Windows scale comparison

The original cells were too small to rank cleanup at p95. The [x64 Windows release at `ef8a46e`](https://github.com/WikdSolvemProbler/process-tree-guard/actions/runs/46928102425) competes against the published ProcessKit and SysPrims executables. The subject limit is two seconds. The headless fixture, survivor checker, four-CPU affinity, allowed streams and elapsed-time bracket are unchanged. Each session uses a hidden, independent supervisor and a fresh Windows Job for every launch. An incorrect exit, missing distinct descendant, survivor, overdue slot or unverified drain stops the session. An incomplete session has no rank.

The 72-child design was set in-session before execution. The six smaller-tree sessions were specified in the repository before launch. Each session has 90 triplets in 15 shuffled sets of the six permutations of guard, ProcessKit and SysPrims. Seeds 729501 and 729502 specify wide-72 in NO_WINDOW and DETACHED order. Seeds 729601–729606 specify wide-8 detached, wide-8 no window, deep-40 no window, deep-40 detached, deep-4 detached and deep-4 no window, respectively. At 90 per arm p95 is the 86th ordered value. Each of 20,000 draws uses 15 joint circular runs of six adjacent triplets (seed plus 50). Report interpolated percentile intervals at 95% per contrast and Bonferroni-adjusted nominal 95% for the two families of four and twelve contrasts. Also report time after wait return and the exact slot at p95. No equivalence conclusion, selective repeat or pooling across sessions.

The six sessions that finished all 270 slots each placed G first at sample p95. Only two also passed the independent operator. Four required a forced drain of one unidentified member of the enclosing controller Job after the driver exited successfully. Those four rows are descriptive and ineligible for acceptance. Every trial Job emptied without forced drainage. All **627 guard slots** across complete and interrupted sessions returned the expected code, presented the required distinct descendants and passed the survivor check.

| Tree / context | Operator | Ordered p95, ms (90 per arm) | G place | G − S, adjusted interval | G − P, adjusted interval | G post-wait ms in the slot at p95 |
|---|---|---|---:|---|---|---:|
| wide-72 / NO_WINDOW | Pass | G 2514.50 < S 2536.35 < P 2839.24 | 1/3 | -21.86 [-48.47, 44.73] | -324.74 [-392.35, -119.29] | 164.02 |
| wide-8 / DETACHED | Forced | G 2230.29 < S 2264.23 < P 2373.97 | 1/3 | -33.94 [-137.22, 130.63] | -143.68 [-467.66, 14.85] | 210.43 |
| wide-8 / NO_WINDOW | Forced | G 2237.36 < S 2254.92 < P 2295.38 | 1/3 | -17.57 [-155.21, 27.05] | -58.03 [-103.85, -27.36] | 174.67 |
| deep-40 / DETACHED | Forced | G 2229.85 < S 2230.02 < P 2275.32 | 1/3 | -0.17 [-50.77, 97.10] | -45.47 [-96.92, 63.92] | 174.30 |
| deep-4 / DETACHED | Pass | G 2191.62 < S 2213.80 < P 2263.46 | 1/3 | -22.18 [-347.13, 170.85] | -71.84 [-479.84, 121.19] | 178.71 |
| deep-4 / NO_WINDOW | Forced | G 2219.04 < S 2246.13 < P 2293.35 | 1/3 | -27.10 [-66.63, 2.63] | -74.31 [-112.18, -51.29] | 173.59 |

Only wide-72 NO_WINDOW against ProcessKit met the operator check and had an adjusted interval entirely below zero. The guard’s exact p95 slot included 0.874 ms before launch, 2,349.606 ms through wait return and 164.017 ms afterward. The external survivor check occupied 162.128 ms of the final interval. This decomposition applies to one slot. Launch through wait also includes host scheduling and controller wakeup.

Two post-hoc comparisons use each trial's own clock readings. The first subtracts the survivor check from total elapsed time. The second runs from immediately before the launch call until the controller's wait returned with the wrapper's exit code. It includes launch, execution and controller wakeup. All 90 trials per arm in both accepted sessions had both readings, the expected descendant count and a passing cleanup check.

| Accepted workload | Timing interval | Ordered p95, ms | Guard minus SysPrims, ms (adjusted 95%) | Guard minus ProcessKit, ms (adjusted 95%) |
|---|---|---|---:|---:|
| Wide-72 / NO_WINDOW | Elapsed minus checker | G 2352.42 < S 2362.28 < P 2690.02 | −9.87 [−57.20, 66.56] | −337.61 [−582.76, −101.43] |
| Wide-72 / NO_WINDOW | Launch to wait return | G 2349.61 < S 2359.10 < P 2686.95 | −9.49 [−43.78, 74.35] | −337.34 [−586.95, −101.36] |
| Deep-4 / DETACHED | Elapsed minus checker | G 2041.41 < S 2053.52 < P 2102.68 | −12.11 [−423.51, 0.74] | −61.27 [−509.72, −46.63] |
| Deep-4 / DETACHED | Launch to wait return | G 2040.46 < S 2050.28 < P 2101.71 | −9.82 [−423.66, 0.86] | −61.25 [−509.51, −45.30] |

Both secondary endpoints place the guard ahead of ProcessKit in these sessions. The adjusted intervals against SysPrims include zero. The exploratory intervals reuse the same 20,000 joint block resamples, with a separate adjustment for the 16 planned guard–rival contrasts within each endpoint. The original end-to-end comparison determines acceptance.

The wide-8 DETACHED session required outer drainage. In that session, subtracting the checker time moved SysPrims ahead of the guard, 2061.01 versus 2064.32 ms. All 1,620 successful rows across the six complete sessions reconciled to their original timing endpoints.

| Interrupted session | Passing slots G / S / P | First failed slot, zero-based | Operator drain |
|---|---|---|---|
| wide-72 DETACHED | 0 / 0 / 0 | 0, P | Natural |
| deep-40 NO_WINDOW | 64 / 63 / 64 | 191, S | Forced |
| Separate wide-72 DETACHED pair | 23 / 23 / absent | 46, S | Forced |

In each failure, the historical checker flagged at least one recorded PID. Its exit status combined access denial with observing a nonsignaled process handle. It did not retain the original generation or identify which PID triggered the result. Later empty Jobs cannot identify the flagged process. The separate two-arm session addressed the two arms never launched in the first detached wide-72 attempt. It planned 90 pairs, with both orders shuffled in each set of two (seed 729701), the same stop rules and one contrast. None of these three sessions supplies a p95 rank. For new campaigns, the stock probe records the observed live PID or the PID and native inspection error. A PID-only sighting leaves the original descendant unidentified, so the runner marks cleanup unresolved and excludes that slot from qualifying latency and competitor cleanup losses.

The [Windows data](../evidence/windows-current-competitors-a26ddbf-20261201.zip) retain all 1,860 attempted slots, including the three failures. Extract the ZIP and run `python -I -B scale/analyze.py` under a finite deadline. The replay prints operator receipts, the timing intervals for the exact slot at p95, and pointwise and adjusted intervals for the primary and secondary comparisons. `scale/inputs.json` identifies the executables, fixture, checker and drivers by SHA-256. The [committed schedule](https://github.com/WikdSolvemProbler/process-tree-guard/blob/2c56f8d01906e4c7f8fdaf7931ff993935ec6875/tests/benchmark/README.md#matched-windows-scale-comparison) precedes the six smaller-tree sessions.

### DETACHED short-command timing

Five of the guard’s 90 launches exceeded 200 ms. In run order these were slot 326 (228.01 ms), 437 (210.82), 540 (376.32), 647 (422.18) and 1190 (225.35). Their parent-process CPU readings were 15.625, 31.25, 0, 15.625 and 15.625 ms, respectively. Only one Nuewframe launch exceeded 200 ms, slot 1598 (224.12 ms). With 90 observations, p95 is the fifth-slowest launch. This accounts for how a 3.30 ms median difference coexisted with a 129.32 ms p95 difference, calculated before rounding. The original rows lack the payload lifecycle and scheduling timestamps needed to attribute those slow slots. The earlier endpoint and internal-trace studies used different guard builds and covered eight launches each. [Earlier endpoint study](../evidence/windows-manual-endpoint-split-20261130-summary.json) · [Earlier internal trace](../evidence/windows-manual-internal-phase-20261130-summary.json)

The follow-up ran the same guard and Nuewframe executables, GUI relay, streams, affinity, time limits and quiet desktop. It isolated DETACHED fast commands in 128 randomized four-launch blocks. All 512 returned the expected bytes and exit code and drained naturally. The table gives unadjusted times. Intervals use 10,000 circular moving-block resamples of eight chronological blocks. [Prospective design](https://github.com/WikdSolvemProbler/process-tree-guard/blob/798dda461d1a44a2336cdbe6b7fe5d74fdc6c40f/tests/benchmark/README.md#preregistered-detached-fast-command-follow-up)

| Observation | Guard median / p95 (ms) | Nuewframe median / p95 (ms) | Guard minus Nuewframe p95 (95% interval, ms) |
| --- | ---: | ---: | ---: |
| Observer off, 128 per tool | 35.75 / 48.48 | 34.02 / 47.16 | +1.32 [−5.08, +5.22] |
| Observer on, 128 per tool | 36.42 / 46.10 | 34.55 / 45.69 | +0.41 [−5.25, +5.05] |

With the observer off, the median difference was +1.73 ms [−0.07, +3.02]. All six intervals for observer overhead met the declared bands. The new p95 gap fell below the prespecified 64.66 ms lower limit for interpreting it as a recurrence. Across chronological quarters the observer-off medians ranged from 34.48 to 37.83 ms for the guard and 33.81 to 35.45 ms for Nuewframe. Within-block position, predecessor and quarter results are in `analysis/other-results.json`.

Same-clock controller stages reconciled on all 256 observed launches. Against each tool’s middle 64 rows, the wait for the original process had the largest increase in six of its seven slowest rows. The slowest observed guard launch was the first slot. Of its 88.67 ms, 46.64 ms fell outside the guard’s lifetime (26.46 ms before calling native process creation and 20.18 ms after the wait returned). Native creation took 9.09 ms, the interval from creation return to wait entry took 0.11 ms, and the wait took 32.82 ms. The wait spans payload execution, guard work, and time until the harness thread runs again.

The initial observer retained 124 of 128 guard payloads and 126 of 128 rival payloads, including every observed tail row. An executable-name query after root exit failed with Windows error 31 in all 256 observed rows. It prevented collection of the root timestamps and the final Job process count. The elapsed results stand. No individual original tail delay could be assigned to a production function.

The corrected collector checks identity on the original creation handle, reads terminal timestamps after the handle signals, and collects Job accounting independently. In a separate unscored 16-launch DETACHED check, it recovered all eight observed root and payload timelines, including the separate process-exit and harness-wait timestamps. All 16 relays passed and drained naturally. Windows creation timestamps mark kernel creation. First user-mode execution and per-thread scheduling were unmeasured. No production performance change qualified.

### NO_WINDOW cleanup, CPU and 72-child trees

The original fast workload needed independent Job drainage on 27 of 90 guard launches, 20 of 90 SysPrims launches and 15 of 90 ProcessKit launches. Drainage starts after elapsed timing ends. A separate 36-launch NO_WINDOW survey sampled the same Job immediately after the original wait and before the normal drain.

| Survey, 12 launches per arm | Active member at first sample | Identified Windows console host | Still active before drain | Forced drain |
| --- | ---: | ---: | ---: | ---: |
| process-tree-guard | 12 | 12 | 1 | 1 |
| SysPrims | 12 | 12 | 2 | 2 |
| ProcessKit | 12 | 11 | 0 | 0 |

One ProcessKit member’s image lookup failed. In three forced cases the same verified console-host process remained nonsignaled at its final handle check even though Job accounting reached zero. All three original PIDs were absent at a later readback. The surveys take time and can change which process remains visible. They identify members in these 36 launches only. Each relay passed, and the corrected collector recorded all 36 root terminal timestamps and Job totals.

| Original parent-process CPU comparisons missed | Fast | Timeout | Scaling | Malformed | Total |
| --- | ---: | ---: | ---: | ---: | ---: |
| Against ProcessKit | 0 | 0 | 0 | 1 | 1 |
| Against SysPrims | 2 | 0 | 4 | 4 | 10 |
| Against Nuewframe | 2 | 1 | 5 | 4 | 12 |

The original CPU rule compares the ordered parent-process readings within each cell. The guard missed 23 of 72 cells because at least one guard reading exceeded the rival's at the same rank. Of 66 such ranks, 52 differed by 15.625 ms, 12 by 31.25 ms and two by 46.875 ms. All 1,680 readings fell on a 15.625 ms grid. A zero can include work below the observed granularity. Both tools passed their workload checks throughout 62 cells, and the guard missed the CPU rule in 17 of those. The six other misses involved Nuewframe trials rejected by the historical cleanup check. The guard passed all 72 peak-working-set cells. The nine console-pricing pairs changed launch context along with console behavior, so their +22.68 ms median cannot price one console operation.

The independent Windows runs also retained CPU time for the original arm process. The following paired counts describe those captures. Ties mean equal counter readings.

| Workload and rival | Guard lower / tied / higher | Median CPU, guard / rival | Median paired guard minus rival |
| --- | ---: | ---: | ---: |
| DETACHED short relay vs Nuewframe, observer off | 44 / 37 / 47 | 15.625 / 15.625 ms | 0 ms |
| NO_WINDOW short relay vs SysPrims, observer off | 51 / 39 / 38 | 15.625 / 15.625 ms | 0 ms |
| NO_WINDOW 72 children vs ProcessKit | 12 / 0 / 0 | 15.625 / 78.125 ms | −46.875 ms |

ProcessKit separately emitted payload Job CPU readings for 402 of its 420 measured slots. Twelve malformed slots produced no resource summary and six lacked an event file. The tagged Windows code sums kernel and user time charged to active and exited Job members and emits whole milliseconds. On timeout it samples before teardown. The CLI parent runs outside that Job. The benchmark has no comparable Job reading across all four arms or separate CPU measurements for individual helpers. The measured ProcessKit executable matched the upstream Windows x64 release byte for byte. [ProcessKit release](https://github.com/ZelAnton/ProcessKit-CLI/releases/tag/v0.3.4) · [Windows Job counter](https://github.com/ZelAnton/ProcessKit-rs/blob/ba1a6fe77cedad7e1ceeb9f30b158c94b5dc1bb6/src/sys/windows.rs#L1281) · [Timeout sample](https://github.com/ZelAnton/ProcessKit-CLI/blob/abf1ca2aa2304b93e568ddbe5f59a648e662beb9/src/run/launch.rs#L651)

To reproduce the CPU tables, extract the archive and run `python cpu/replay.py PATH_TO_ARCHIVE.zip`. The replay reads the ordered process observations and the per-slot ProcessKit event data. [Data and replay](../evidence/windows-current-competitors-a26ddbf-20261201.zip)

| 72-child workload, elapsed ms in planned repetition order | NO_WINDOW | DETACHED |
| --- | --- | --- |
| process-tree-guard | 2501.26, 2720.14, 2196.96 | 2233.50, 2311.20, 2168.78 |
| ProcessKit | 2330.85, 2320.56, 2305.71 | 2242.30, 2619.20, 2602.62 |
| SysPrims | 2259.62, 2453.27, 2508.32 | 2233.23, 2193.66, 2120.34 |
| Nuewframe (all six cleanups rejected and drained by force) | 7178.65, 7251.39, 7182.40 | 7193.96, 7243.89, 7169.92 |

All 24 slots presented 72 distinct descendants. The guard, ProcessKit and SysPrims passed cleanup without forced drainage. The guard’s NO_WINDOW median exceeded ProcessKit’s by 180.70 ms and its DETACHED median exceeded SysPrims’ by 39.84 ms. Three observations per cell support description only.

### Windows 72-child timing boundaries

In the original campaign, ProcessKit recorded 1–2 ms between its cleanup-start and cleanup-finish events in all six measured 72-child slots. Its first and last event were 2,046–2,125 ms apart. The last timestamp came from ProcessKit's own `runner_exit` event. The other tools lacked comparable internal events, and the historical harness did not timestamp the survivor check separately. [Six event sequences and original slot records](../evidence/windows-current-competitors-a26ddbf-20261201.zip)

The follow-up reused the published guard and ProcessKit executables, two-second deadline, headless fixture, four-CPU affinity and NO_WINDOW context. Twelve randomized pairs balanced launch order. The same monotonic clock recorded five consecutive stages in every launch. All 24 returned the expected codes, presented 72 distinct descendants and passed the survivor check. Every subject Job emptied naturally. After the controller exited 0 and its streams closed, the enclosing Job still counted one member. Forced drainage reached zero and the operator returned 1. The recorded count cannot identify that member. [Design registered before execution](https://github.com/WikdSolvemProbler/process-tree-guard/blob/6d4794a3d06a468ee2cc2679a65151d07f98b3e2/tests/benchmark/README.md#no_window-cleanup-cpu-and-72-child-trees)

| NO_WINDOW measure | Guard median | ProcessKit median | Median paired guard minus ProcessKit |
| --- | ---: | ---: | ---: |
| End to end | 2,216.18 ms | 2,302.83 ms | −111.86 ms |
| Launch call through original wait return | 2,095.40 ms | 2,181.96 ms | −72.93 ms |
| Wait return through timing end | 121.04 ms | 137.76 ms | −0.74 ms |
| External survivor checker alone | 120.28 ms | 136.66 ms | −0.68 ms |
| Fraction of elapsed time after wait return | 5.40% | 5.65% | — |

The guard reached wait return sooner in all 12 pairs and finished the timed endpoint sooner in 11. The paired end-to-end difference ranged from −369.17 to +102.51 ms. The median was −99.14 ms with the guard first and −118.11 ms with ProcessKit first. The checker accounted for roughly 99% of post-wait time for each tool. These 12 pairs describe this capture. They cannot establish a p95 ranking or explain the historical 180.70 ms difference. The launch-to-wait interval includes startup, workload execution and cleanup. The public archive includes every ordered timing, the outer failure, and the replay. After extraction, run `python wide72/analyze.py` for the follow-up and `python wide72/analyze.py --historical` for ProcessKit's original events. The follow-up prints the trial eligibility and the separately bound enclosing Job receipt. All 24 trials remain eligible for the descriptive timing calculation, but the enclosing run is ineligible because it required forced drainage. A missing or unbound receipt leaves the session unverified and preserves any available trial calculations. `wide72/manifest.json` preserves the earlier analyzer digest for provenance. [Data and replay](../evidence/windows-current-competitors-a26ddbf-20261201.zip)

Eight separate Python-only controls examined the outer Job. Before any survivor check ran, all four `CREATE_NO_WINDOW` controllers had a verified Windows console host in their Job. Its original handle was still nonsignaled after controller exit in three trials, and those three required drainage. All four `DETACHED_PROCESS` controllers emptied naturally. Both checker settings returned the expected verdict for every live and exited fixture. For future noninteractive Python benchmark controllers with output files, launch the controller with `DETACHED_PROCESS` in its bounded Job. Apply the registered NO_WINDOW or DETACHED flags separately to each measured tool. The eight controls did not observe the earlier wide-72 Job. [Ordered controller observations](../evidence/windows-current-competitors-a26ddbf-20261201.zip)

### Short commands with independent Windows Job supervision

A directly launched Python supervisor created the driver in a kill-on-close Windows Job on a nonvisible desktop. The driver created a separate Job for each trial. The observed live parent chain contained neither product. A preliminary check exercised the deadline using two ordinary Python processes and verified that both exited. Each comparison then ran once in 128 randomized four-launch blocks. All 1,024 relay trials returned the expected bytes and exit codes. Both drivers exited successfully, both enclosing Jobs emptied naturally and neither watchdog fired. [Design registered before execution](https://github.com/WikdSolvemProbler/process-tree-guard/blob/73c1570d909abc55245d18cbb8b73d9640dc6d06/tests/benchmark/README.md#preregistered-short-command-comparisons-with-independent-supervision)

| Mode and rival | Observer | Guard median / p95, ms | Rival median / p95, ms | Guard minus rival p95, ms (95% interval) |
| --- | --- | ---: | ---: | ---: |
| DETACHED · Nuewframe | Off | 60.77 / 90.45 | 59.34 / 97.46 | −7.01 [−15.44, +10.61] |
| DETACHED · Nuewframe | On | 63.04 / 106.15 | 61.69 / 88.45 | +17.70 [−11.06, +30.87] |
| NO_WINDOW · SysPrims | Off | 96.41 / 145.92 | 105.54 / 166.96 | −21.05 [−38.68, +9.00] |
| NO_WINDOW · SysPrims | On | 100.27 / 138.50 | 106.65 / 148.81 | −10.31 [−21.57, +0.32] |

The observer-off comparison was primary. Each cell contains 128 trials, so its p95 is its seventh-slowest time. The intervals use 10,000 circular moving-block resamples of eight chronological blocks. With the observer off, the guard’s median was 1.42 ms higher than Nuewframe’s [−3.53, +4.14] and 9.14 ms lower than SysPrims’ [−16.22, −3.57]. Both p95 intervals cross zero and exclude even half of the corresponding historical penalty. This establishes a lower NO_WINDOW median against SysPrims on this PC. Both p95 rankings and speed equivalence remain unresolved. The earlier and later runs took place at different times, so their difference cannot isolate the effect of changing supervisors.

Across chronological quarters, observer-off guard-minus-rival median differences were +0.91, −0.30, −4.51 and +3.70 ms in DETACHED. In NO_WINDOW they were −5.41, −4.99, −25.24 and −8.74 ms. Each quarter had 32 slots per arm. The data package also reports results by within-block position and the immediately preceding trial.

**Where slow launches spent time.** Each column follows the slowest observer-on launch for that tool and mode. Times are milliseconds. The root is the guard or rival executable. Process creation and exit come from the held process handles. Wait return and capture end are separate harness observations.

| Stage | DETACHED guard #268 | DETACHED Nuewframe #190 | NO_WINDOW guard #142 | NO_WINDOW SysPrims #234 |
| --- | ---: | ---: | ---: | ---: |
| Capture start to root creation | 61.52 | 27.06 | 110.42 | 82.10 |
| Root creation to relay creation | 15.25 | 57.64 | 55.93 | 51.41 |
| Relay lifetime | 30.16 | 62.67 | 34.28 | 20.72 |
| Relay exit to root exit | 30.93 | 2.79 | 20.98 | 10.49 |
| Root exit to harness wait return | 3.33 | 2.64 | 5.59 | 2.76 |
| Wait return to capture end | 9.19 | 40.94 | 60.10 | 23.20 |
| **End to end** | **150.39** | **193.73** | **287.30** | **190.67** |
| Portion definitely outside the root lifetime | 69.29 | 65.92 | 168.03 | 103.11 |

The last row is included in elapsed time. The controller recorded both boundaries on one monotonic clock for all 512 observer-on launches, including those with incomplete member records. For each row in `independent/detached.jsonl` or `independent/no-window.jsonl`, use `trace_quality.qpc_points_relative_to_capture_start_ms` and compute `native_create_enter + elapsed_end - wait_return`. The root could execute only inside the intervening bracket. The two outside intervals include file handling and any scheduling delays. Creation and the wait can contain further delays.

For each tool and context, sort the 128 observer-on launches by elapsed time and average the seven longest. In DETACHED, the outside intervals accounted for 30.46 of 125.39 ms on average for the guard and 29.30 of 124.74 ms for Nuewframe. In NO_WINDOW the figures were 38.06 of 174.83 ms for the guard and 28.87 of 159.17 ms for SysPrims. These are descriptive lower bounds for the selected rows. The original campaign and the observer-off captures lack the two boundaries.

The revised Windows Job runner records `windows_launch_wait_ns` without a polling thread. The pair contains offsets from capture start just before the Job launch call and just after the original wait returns with the exit code. The launch call starts earlier than native creation, so this gives a more conservative outside bound. For a successful slot with ordered offsets `[a, b]`, the bound in milliseconds is `elapsed_ms - (b - a) / 1e6`. A failed launch or timed-out wait yields `null`. Failed output or cleanup checks can retain timestamps and still disqualify the result. The runner writes the pair after timing and drainage. The elapsed bracket includes the two extra clock reads, whose cost is unmeasured.

All four timelines reconcile before rounding. Among the seven slowest DETACHED launches per tool, relay lifetime had the largest point estimate in five guard launches and six Nuewframe launches. In NO_WINDOW, root creation to relay creation had the largest estimate in three of five complete guard timelines and five of six complete SysPrims timelines. The seventh SysPrims launch lacked a confirmed helper exit. Stage uncertainty can change their ordering. The original historical tail trials lack these timestamps. [Ordered observations and clock bounds](../evidence/windows-current-competitors-a26ddbf-20261201.zip)

DETACHED yielded 128/128 complete observed timelines per tool, including every tail trial. Four of six observer-effect intervals exceeded the prespecified limits. NO_WINDOW yielded 115/128 complete guard timelines and 116/128 complete SysPrims timelines, including five and six of the seven slowest, respectively. All six observer-effect checks missed their limits. Neither comparison identifies a production function whose repair would improve unobserved tail latency.

**What remained after return.** DETACHED drained naturally in every slot. NO_WINDOW required post-timing drainage in 23/128 guard and 19/128 SysPrims observer-off slots, and 28/128 and 17/128 observer-on slots. A verified console host was sampled after the root wait in 35 guard and 29 SysPrims observed slots. The collector retained first and last membership intervals for each generation, so the full sequence of queries at the wait boundary cannot be reconstructed. Among forced observed slots, the held console-host handle remained nonsignaled at the post-drain check in 13/28 guard slots and 12/17 SysPrims slots, even as Job accounting reached zero. All held relay handles in those slots had signaled. The unobserved slots provide Job counts only.

#### Windows DETACHED relay, 4 December 2026 UTC

The Windows x64 release from `79b3c35` ran the same short relay as Nuewframe 1.0.0. The frozen order interleaved 128 blocks of four launches with the lifecycle observer on or off. A prior qualification refused the launch before measurement. In the completed capture, all 512 launches returned the expected bytes and exit code, every slot Job emptied naturally, and the outer supervisor joined the original operator with exit 0. The older four-way comparison above used `a26ddbf`. [Measured build](https://github.com/WikdSolvemProbler/process-tree-guard/actions/runs/47201965136)

| Endpoint (observer off) | Quantile | Fastest to slowest, ms | Guard minus Nuewframe, ms (paired 95% interval) |
|---|---|---|---:|
| End to end | Median | Nuewframe 41.30 < Guard 41.94 | +0.64 [−1.08, +2.37] |
| End to end | p95 (primary) | Guard 61.34 < Nuewframe 75.93 | −14.59 [−48.98, +47.74] |
| Job launch entry to original wait return | Median | Nuewframe 33.58 < Guard 34.39 | +0.82 [−0.61, +2.32] |
| Job launch entry to original wait return | p95 | Nuewframe 45.49 < Guard 51.22 | +5.73 [−4.48, +25.06] |

Each arm contributed 128 launches. The median averages ordered observations 64 and 65, and p95 uses observation 122. The intervals use 10,000 joint circular resamples of eight consecutive blocks. The upper end-to-end p95 difference bound was below the prespecified +64.66 ms threshold for recurrence of the historical penalty. All four intervals span zero. Superiority and equivalence remain unresolved. These measurements cover Windows x64. ARM64 has no corresponding rank from this capture.

The two end-to-end p95 observations happened to be consecutive launches in block 43. Guard slot 173 took 3.76 ms before Job launch entry, 51.22 ms through the original wait return, and 6.36 ms after it. Nuewframe slot 174 took 6.53, 64.90 and 4.50 ms across those same boundaries. Of the 14.59 ms difference between these two launches, 13.68 ms fell inside the launch-to-wait bracket. That bracket includes OS launch, payload execution and scheduling. Nuewframe’s own launch-to-wait p95 of 45.49 ms came from a different slot.

Across each tool’s seven slowest observer-off launches, the guard averaged 27.93 ms outside that bracket out of 128.46 ms elapsed. Nuewframe averaged 78.10 out of 150.55 ms. Guard slots 371 and 160, the two slowest, spent 216.99 and 189.60 ms inside the bracket. Each recorded 15.625 ms of user plus kernel CPU on the guard’s own process handle. Observer-off CPU readings fell in 15.625 ms increments. Payload CPU and time waiting for scheduling were unmeasured. The original four-way run lacks the bracket timestamps, so the portion of its historical 129.32 ms p95 gap attributable to the guard remains unknown.

With lifecycle observation on, end-to-end p95 was 53.35 ms for Nuewframe and 55.98 ms for the guard. All three p95 observer-overhead checks missed their limits. Complete timelines covered 127/128 guard launches and 122/128 Nuewframe launches, including each arm’s seven slowest. One of Nuewframe’s middle 64 timelines was incomplete. These results do not qualify a production optimization. The public package includes the ordered observations, executable hashes, cleanup results and block-level CPU readings. [Replay data](../evidence/windows-current-competitors-a26ddbf-20261201.zip)

#### Windows shipping build d078fd3, 5 December 2026 UTC

For the short relay, the guard ranked first at both median and p95 against SysPrims 0.5.1 and ProcessKit 0.3.4 in four native Windows cells. A separate x64 session ranked Nuewframe 1.0.0 first in both contexts. Each tool contributed 128 measured launches and six warmups per context. All 2,144 launches returned the expected exit and exact stream bytes. The two x64 sessions used the same shipping guard and different relay builds. Rankings apply within each session. [Shipping build](https://github.com/WikdSolvemProbler/process-tree-guard/actions/runs/47463258294) · [SysPrims and ProcessKit](https://github.com/WikdSolvemProbler/process-tree-guard/actions/runs/47468163449) · [Nuewframe](https://github.com/WikdSolvemProbler/process-tree-guard/actions/runs/47467898935)

| Windows | Launch context | Fastest to slowest by observed p95, median / p95 (ms) | Measured forced outer drains in listed order |
|---|---|---|---:|
| x64 | DETACHED | Guard 18.640 / 21.597 · SysPrims 22.794 / 24.296 · ProcessKit 23.516 / 25.946 | 0 / 0 / 0 |
| x64 | NO_WINDOW | Guard 28.235 / 30.577 · SysPrims 32.349 / 34.754 · ProcessKit 33.073 / 37.908 | 128 / 95 / 56 |
| ARM64 | DETACHED | Guard 25.053 / 26.684 · SysPrims 27.182 / 28.464 · ProcessKit 33.767 / 36.513 | 0 / 0 / 0 |
| ARM64 | NO_WINDOW | Guard 38.952 / 41.205 · SysPrims 41.011 / 43.066 · ProcessKit 47.380 / 50.163 | 128 / 127 / 128 |
| x64 | DETACHED | Nuewframe 15.734 / 17.449 · Guard 16.871 / 18.313 | 0 / 0 |
| x64 | NO_WINDOW | Nuewframe 24.486 / 26.412 · Guard 26.008 / 27.839 | 127 / 128 |

Fourteen of the 20 adjusted intervals favored the guard, four favored Nuewframe, and two left the direction unresolved. The unresolved p95 comparisons were x64 DETACHED and ARM64 NO_WINDOW against SysPrims. Every outer Job reached zero. Forced drainage occurred after the elapsed endpoint.

<details>
<summary>Paired differences and simultaneous 95% intervals</summary>

| Windows | Launch context | Rival | Guard minus rival median [interval] (ms) | Guard minus rival p95 [interval] (ms) |
|---|---|---|---:|---:|
| x64 | DETACHED | SysPrims | −4.154 [−4.341, −3.863] | −2.699 [−7.264, +0.008] |
| x64 | DETACHED | ProcessKit | −4.876 [−5.116, −4.564] | −4.349 [−6.352, −2.172] |
| x64 | NO_WINDOW | SysPrims | −4.114 [−4.438, −3.819] | −4.177 [−6.909, −2.541] |
| x64 | NO_WINDOW | ProcessKit | −4.839 [−5.227, −4.445] | −7.331 [−17.803, −3.718] |
| ARM64 | DETACHED | SysPrims | −2.129 [−2.336, −1.855] | −1.780 [−2.657, −0.728] |
| ARM64 | DETACHED | ProcessKit | −8.714 [−8.999, −8.420] | −9.829 [−28.215, −7.920] |
| ARM64 | NO_WINDOW | SysPrims | −2.060 [−2.393, −1.686] | −1.861 [−10.011, +1.008] |
| ARM64 | NO_WINDOW | ProcessKit | −8.429 [−8.763, −8.033] | −8.958 [−11.202, −6.524] |
| x64 | DETACHED | Nuewframe | +1.138 [+0.947, +1.351] | +0.864 [+0.231, +2.761] |
| x64 | NO_WINDOW | Nuewframe | +1.522 [+1.138, +1.801] | +1.427 [+0.271, +3.090] |

The elapsed bracket includes stream setup, launch, wait and output checks. Ordered blocks were resampled jointly in runs of four, with 20,000 circular bootstrap draws. Intervals are adjusted over eight comparisons per architecture for the three-arm sessions and four for the two-arm session. The p95 is observation 122 of 128 in sorted order.

</details>

In the x64 Nuewframe session, the detached guard averaged 1.199 ms longer end to end across paired launches. Its original wrapper lifetime averaged 1.117 ms longer. In NO_WINDOW the corresponding differences were 1.389 and 1.266 ms. Subtracting native lifetime from whole-slot elapsed within each launch leaves paired mean differences of 0.083 and 0.123 ms, respectively. These means cover different clock brackets. The lifetime includes payload execution, scheduling and guard work. Individual function costs and the cause of the original 129 ms p95 gap remain unknown.

The native lifetime endpoint also favored Nuewframe at p95. Across the same 128 blocks, the guard and rival p95 lifetimes were 15.611 and 14.799 ms in DETACHED, and 24.682 and 23.618 ms in NO_WINDOW. Applying the same four-contrast interval procedure to each original process lifetime gave guard-minus-rival differences of +0.812 ms [+0.390, +2.300] and +1.064 ms [+0.171, +2.584], respectively. These secondary estimates show that the tail difference persists when timing starts at native creation and ends at native exit. They quantify neither a function cost nor a share of the end-to-end p95 gap.

Original-wrapper CPU used the same six-contrast procedure as the [earlier hosted x64 analysis](#windows-x64-release-comparison-with-nuewframe). Each entry below is the mean charged CPU difference in ms, guard minus Nuewframe, with its adjusted 95% interval.

| Context | Kernel | User | Kernel + user | Zero total readings, guard / rival |
|---|---:|---:|---:|---:|
| DETACHED | +0.610 [−1.587, +2.808] | +1.709 [−0.488, +3.906] | +2.319 [+0.122, +4.639] | 65 / 76 |
| NO_WINDOW | +0.488 [−2.075, +2.808] | +0.122 [−2.197, +2.686] | +0.610 [−2.319, +3.784] | 68 / 68 |

Every observed CPU reading was a multiple of 15.625 ms. In DETACHED, 79 of 128 pairs had equal total readings. The mean excess was +0.488 ms with the guard first and +4.150 ms with Nuewframe first. Only the total DETACHED interval resolved a direction in this hosted session. These counters cover the wrapper’s own threads over its lifetime.

A separate local DETACHED comparison used the same two shipping wrappers, a different headless relay, six warmup pairs and 64 measured pairs in balanced randomized order. The collector read [process cycles](https://learn.microsoft.com/en-us/windows/win32/api/realtimeapiset/nf-realtimeapiset-queryprocesscycletime) on each retained, signaled wrapper handle after timing and independent Job drainage. All 140 launches passed and emptied their outer Jobs naturally. The guard averaged 39.229 million cycles and Nuewframe 38.022 million. The paired difference was +1.207 million cycles (95% four-block interval −0.256 to +2.646 million). The local cycle difference remains unresolved. The two hosts and counter units preclude a conversion into milliseconds of command latency. The archive stores the design and rows in `release-d078fd3/local-wrapper-cycles`. To replay, copy the existing `release-0c3ef99/local-wrapper-cycles/replay.py` beside those rows and run it with Python.

To reproduce the tables, extract `release-d078fd3/{x64,arm64,nuewframe-x64}` from the [Windows evidence package](../evidence/windows-current-competitors-a26ddbf-20261201.zip). Run `python tests/benchmark/windows_release_speed.py --replay DIRECTORY` once per directory. The designs record each executable digest, shipping commit, controller commit and sealed order. The x64 guard SHA-256 is `b529b01490065756e6776e372df82b936fff6c1e0f067b0c886fad84853109cb`, and the ARM64 digest is `f56983352d6a26c38b58dfd1a05b7949bf4ae47abfcc2bc235a90ed790ee6701`. Separate sessions on the earlier shipping build cannot establish a performance change between builds.

**Release finish line and baseline arm.** A dispatch of the `nuewframe` comparison may name `baseline_run`, a successful main push run. Its shipping guard then runs as a third arm, `baseline`, with the same arguments, in the same balanced order and session as the candidate and Nuewframe, so the change from main is a paired within-session contrast. Every interval also reports guard over rival as a ratio, under the same joint block bootstrap and the same Bonferroni family size as the differences. The release rule is fixed in `FINISH_LINE` before collection and reported per arm in `summary.json`, read from the simultaneous 95% intervals of guard minus the other arm. Against Nuewframe, the fastest rival, the guard has a stated overhead budget: the upper bound of the median difference is at most 3.0 ms and the lower bound of the p95 difference at most 5.0 ms, in both launch contexts. A ratio is not used there, because the same absolute cost is a large share of the 17 ms relay and a negligible share of a long command, and because Nuewframe accepted no cleanup in the timeout record, so the guard's cleanup after the command has no counterpart in that arm. Against main's shipping guard, a session fails only on a demonstrated regression: the lower bound of the median difference must be at most zero in both contexts. A session whose upper bound exceeds 1.5 ms in either context could not have resolved a regression of that size; it is void and rerun, not counted. One 128-block session resolves differences of roughly 0.5 to 1.0 ms, so smaller regressions are not detectable by this rule. Against SysPrims and ProcessKit, the median difference interval must lie wholly below zero in both contexts. A release claim needs two sessions on fresh runners that each pass on their own; sessions are not pooled, every attempted session is published, and a pair whose recorded processor models differ is descriptive only. `design.json` records the processor, logical processor count, affinity mask, priority class, power source and Defender real-time setting that every arm inherits from the driver. A pull request run measures the merge of its head with main and is refused when that head is behind main; it serves for screening, and release evidence comes from a main push run.

**Local release set and review record.** `windows_release_battery.py` runs the full release set on one machine: an identical-build control (the shipping guard against a second copy of itself, with Nuewframe), two release sessions (candidate, shipping guard, Nuewframe), the rival session and, when its three local builds are given, a descriptive attribution session (one build, the same build without console cleanup, and the same build with its ordinary-path security and registry calls resolved from `kernelbase.dll`, so that `advapi32.dll` and the libraries it brings are not loaded on an ordinary run). Delay-loading `advapi32.dll` alone does not serve: self-hardening calls into it on every launch, so the library still loads, only later. Every image, the relay included, runs from a byte-identical copy made at session start, because the same bytes were measured starting 1.1 to 2.2 ms slower from some paths than from a fresh copy, by a different amount per file. Each session of the set takes 1,032 measured blocks per context (`--blocks`, a multiple of 6 and of the 4-block run), which narrows the simultaneous median intervals to roughly 0.2 to 0.35 ms; the hosted dispatch keeps its registered 128. The identical-build control passes only if every median interval of the guard against its own second copy contains zero; a failed control voids the set. The driver runs at HIGH priority; each slot Job limits its members to HIGH only when the account holds the increase-base-priority privilege, and `design.json` records which applied. The wrapper's processor cycle count (`QueryProcessCycleTime`) is a paired secondary endpoint, reported beside the elapsed intervals and used by no verdict. A release session requires mains power; `--power battery` runs one unfenced descriptive session instead. The runner starts every session on `--bench-mask` and, while a session runs, moves every other process it may change, itself included, to `--fence-mask`, exempting console hosts, then restores each one. At the end it writes `data-room/`: an index of every session, each replayed from its rows and checked against its saved summary, with design, machine state, image digests, verdicts and both interval tables, plus a SHA-256 manifest. `windows_data_room.py` builds the same record from any session folders, and `--include` adds earlier sessions labelled exploratory. Sessions collected before this design used 128 blocks, no fresh copies and no priority change; they replay unchanged and carry no release verdict under it.

**Rule for the local release set, fixed before collection.** Every session uses 1,032 measured blocks per context, fresh per-session copies, bench mask 0x2222 with the fence, and mains power. Intervals are the simultaneous 95% intervals of guard minus the other arm, at the median unless stated. A session is void if it is incomplete, if its replay differs from its saved summary, or if the run log shows it off mains power at its start or end; a void session is rerun once in place, and nothing else is repeated. The control passes only if every median interval of the shipping guard against its own second copy contains zero in both contexts; a failed control voids the whole set, and the design is corrected before any verdict is read. Each release session passes only if, in both contexts, the median upper bound against Nuewframe is at most 3.0 ms, the p95 lower bound against Nuewframe is at most 5.0 ms, and the median lower bound against the shipping guard is at most zero; a session whose median upper bound against the shipping guard exceeds 1.5 ms is void. Both release sessions must pass on their own, without pooling. The rival session passes only if the median interval against SysPrims and against ProcessKit lies wholly below zero in both contexts. The attribution session, the battery session and the processor cycle intervals are descriptive and enter no verdict. A release claim requires a passing control, two passing release sessions and a passing rival session.

**MSVC startup link options on local x64.** Two separate sessions tested a narrow argument parse (`noarg.obj`) and a narrow environment copy (`noenv.obj`). Both used source `49b4436`, one Rust 1.98.1 codegen object, and MSVC 14.52. Each candidate added one object to its own stock link. In the emitted binaries, `noarg.obj` switched argv mode from 1 to 0. The `noenv.obj` candidate kept argv mode 1 and skipped the call to initialize the narrow environment. Both environment-session binaries retained the same dynamic UCRT imports. Relinking changed code layout. The local timings apply to these Rust 1.98.1 builds. The hosted shipping binaries used Rust 1.100.1. [Microsoft CRT link options](https://learn.microsoft.com/en-us/cpp/c-runtime-library/link-options)

| Candidate | Launch context | Stock median / p95 (ms) | Candidate median / p95 (ms) | Median difference [adjusted 95% interval] (ms) | p95 difference [adjusted 95% interval] (ms) |
|---|---|---:|---:|---:|---:|
| `noarg.obj` | DETACHED | 78.49 / 256.28 | 77.13 / 446.41 | −1.36 [−5.90, +4.72] | +190.13 [−413.27, +784.83] |
| `noarg.obj` | NO_WINDOW | 109.28 / 307.44 | 112.13 / 681.97 | +2.84 [−4.95, +9.08] | +374.53 [−194.44, +679.92] |
| `noenv.obj` | DETACHED | 78.73 / 171.81 | 74.90 / 216.64 | −3.83 [−8.52, +3.66] | +44.83 [−27.39, +97.61] |
| `noenv.obj` | NO_WINDOW | 112.43 / 232.90 | 117.27 / 219.96 | +4.84 [−2.33, +11.37] | −12.95 [−77.70, +67.99] |

Differences are candidate minus stock. All 536 launches passed in each session, with six warmups and 128 measured launches per build and context. Each build used both launch paths equally. Each passed the existing stream, quoting, timeout, descendant-cleanup, owner-loss, Unicode exit-37 and ill-formed argument checks. Both environment-session builds also preserved Unicode, empty and absent values in ordinary and extendable launches and passed shell lookup. The first environment checker stopped before launch, and the next misread the stock shell-test output. A corrected stock recheck and the candidate each recorded ten passing shell assertions. Windows reported battery power throughout the environment comparison at its block-boundary checks.

Stock linkage remains in use. All eight intervals span zero. The environment candidate required all four upper bounds below −0.25 ms to advance. Its observed p95 was higher in DETACHED and lower in NO_WINDOW. No timing boundary isolated environment copying. The two stock p95 observations in that session occurred on the first and second launches after replacing the path. The two candidate p95 observations occurred on consecutive launches much later in a period. In the argument session, five of the 28 slowest observations occurred first at a replaced path, and 97–99% of elapsed time in its four p95 observations fell between launch and observed wrapper exit.

Every DETACHED outer Job emptied naturally. Measured NO_WINDOW slots required forced drainage after timing in 123 stock and 121 candidate launches in the argument session, and 99 stock and 98 candidate launches in the environment session. Every Job reached zero. The [evidence package](../evidence/windows-current-competitors-a26ddbf-20261201.zip) contains build identities, launch order, raw rows and replay under `release-d078fd3/local-msvc-noarg` and `release-d078fd3/local-msvc-noenv`.

#### Native Windows release comparison, 4 December 2026 UTC

On native Windows x64 and ARM64, the staged `0c3ef99` guard ranked first at median and p95 for the short relay against SysPrims 0.5.1 and ProcessKit 0.3.4. Each tool contributed 128 measured launches per context. All 1,608 measured and warmup launches returned the expected exit code and stream bytes. [Shipping build](https://github.com/WikdSolvemProbler/process-tree-guard/actions/runs/47425005198) · [Hosted comparison](https://github.com/WikdSolvemProbler/process-tree-guard/actions/runs/47435604435)

| Windows / launch context | Guard median / p95 (ms) | SysPrims median / p95 (ms) | ProcessKit median / p95 (ms) | Forced outer drains after timing, guard / SysPrims / ProcessKit |
|---|---:|---:|---:|---:|
| x64 DETACHED | 17.386 / 19.137 | 22.030 / 23.456 | 22.266 / 24.853 | 0 / 0 / 0 |
| x64 NO_WINDOW | 26.311 / 28.586 | 30.909 / 33.209 | 31.018 / 34.867 | 128 / 124 / 107 |
| ARM64 DETACHED | 26.421 / 28.821 | 28.018 / 29.354 | 35.342 / 38.011 | 0 / 0 / 0 |
| ARM64 NO_WINDOW | 41.058 / 44.154 | 42.361 / 44.369 | 49.653 / 56.275 | 128 / 128 / 128 |

Fourteen of the sixteen per-architecture adjusted intervals favored the guard. The two unresolved differences were ARM64 p95 against SysPrims. Every outer Job emptied. Forced drains followed the timed endpoint and each counts as an assisted cleanup. The [Nuewframe comparison](#windows-x64-release-comparison-with-nuewframe) used a separate hosted x64 session.

<details>
<summary>Paired guard-minus-rival differences for the staged build</summary>

| Windows / launch context | Rival | Median difference [adjusted 95% interval] (ms) | p95 difference [adjusted 95% interval] (ms) |
|---|---|---:|---:|
| x64 DETACHED | SysPrims | −4.644 [−4.881, −4.339] | −4.319 [−5.503, −3.476] |
| x64 DETACHED | ProcessKit | −4.880 [−5.230, −4.587] | −5.716 [−7.775, −4.411] |
| x64 NO_WINDOW | SysPrims | −4.598 [−4.910, −4.207] | −4.623 [−7.387, −1.402] |
| x64 NO_WINDOW | ProcessKit | −4.708 [−4.996, −4.383] | −6.281 [−27.155, −2.469] |
| ARM64 DETACHED | SysPrims | −1.597 [−1.883, −1.199] | −0.534 [−8.568, +3.922] |
| ARM64 DETACHED | ProcessKit | −8.921 [−9.256, −8.459] | −9.191 [−13.191, −4.676] |
| ARM64 NO_WINDOW | SysPrims | −1.303 [−1.872, −0.906] | −0.215 [−2.083, +1.835] |
| ARM64 NO_WINDOW | ProcessKit | −8.595 [−9.093, −8.177] | −12.121 [−20.728, −7.681] |

</details>

On ARM64 the slowest DETACHED guard slot, block 29, took 55.335 ms, including 29.590 ms after the controller observed wrapper exit. At the actual end-to-end p95 slots, the guard and SysPrims spent only 0.478 and 0.546 ms after that wait in DETACHED, and 0.602 and 0.623 ms in NO_WINDOW. As a secondary check, subtract the launch offset from the wait-return offset within each stored row and apply the same eight-contrast resampling procedure. The resulting guard-minus-SysPrims p95 differences were −0.422 ms [−8.745, +0.401] in DETACHED and −0.203 ms [−2.010, +1.732] in NO_WINDOW. Both directions remain unresolved after excluding the controller time outside that bracket. These rows contain no native process-lifetime timestamps.

Replay `release-0c3ef99/x64` or `release-0c3ef99/arm64` from the [Windows evidence package](../evidence/windows-current-competitors-a26ddbf-20261201.zip) with `windows_release_speed.py --replay DIRECTORY`. Each design identifies all four executables, the controller and the shipping build. CI rebuilt the guard at `fb50d33` from the same product source. On each architecture the two staged executables differ by 24 bytes across four timestamps and the CodeView identifier. Their complete `.text` sections match. The timing rows describe the measured `0c3ef99` executables. Whole-image hashes and differing byte ranges are in `release-0c3ef99/rebuild-fb50d33.json`. [Rebuilt release assets](https://github.com/WikdSolvemProbler/process-tree-guard/actions/runs/47437747161)

<details>
<summary>Earlier shipping build def5962 and its controller timing analysis</summary>

The shipping guard from `def5962` ranked ahead of SysPrims and ProcessKit on median and p95 for the short relay on native Windows x64 and Arm64. All 1,608 launches returned the expected exit code and stream bytes. On x64, the two DETACHED p95 differences remain unresolved. Each other adjusted interval favored the guard. The [hosted Nuewframe comparison](#windows-x64-release-comparison-with-nuewframe) used a separate x64 session. [Shipping binaries](https://github.com/WikdSolvemProbler/process-tree-guard/actions/runs/47393309687) · [Hosted comparison](https://github.com/WikdSolvemProbler/process-tree-guard/actions/runs/47400983959)

| Windows / context | Guard median / p95, ms | SysPrims median / p95, ms | ProcessKit median / p95, ms | Outer Jobs forcibly drained after timing, guard / SysPrims / ProcessKit |
|---|---:|---:|---:|---:|
| x64 DETACHED | 17.66 / 21.38 | 22.28 / 24.44 | 22.71 / 25.63 | 0 / 0 / 0 |
| x64 NO_WINDOW | 26.86 / 29.88 | 31.43 / 33.29 | 31.45 / 35.18 | 128 / 106 / 75 |
| Arm64 DETACHED | 18.91 / 20.98 | 23.16 / 24.92 | 25.63 / 28.19 | 0 / 0 / 0 |
| Arm64 NO_WINDOW | 29.66 / 31.51 | 33.82 / 36.63 | 36.13 / 44.04 | 127 / 128 / 128 |

Each cell has 128 measured runs. Every outer Job reached zero active members. On x64 NO_WINDOW the guard needed a forced outer drain in 22 more blocks than SysPrims and 53 more than ProcessKit. Drainage took place after the timed endpoint. The recorded counts measure the supervisor’s cleanup without identifying a surviving process or establishing natural retirement.

<details>
<summary>Paired differences and adjusted 95% intervals, guard minus rival in milliseconds</summary>

| Windows / context | Rival | Median difference [interval] | p95 difference [interval] |
|---|---|---:|---:|
| x64 DETACHED | SysPrims | −4.62 [−4.78, −4.36] | −3.06 [−4.96, +4.64] |
| x64 DETACHED | ProcessKit | −5.05 [−5.33, −4.75] | −4.25 [−6.63, +4.48] |
| x64 NO_WINDOW | SysPrims | −4.57 [−4.78, −4.26] | −3.41 [−7.34, −2.29] |
| x64 NO_WINDOW | ProcessKit | −4.59 [−4.80, −4.33] | −5.30 [−9.62, −3.72] |
| Arm64 DETACHED | SysPrims | −4.25 [−4.40, −4.10] | −3.94 [−5.51, −2.36] |
| Arm64 DETACHED | ProcessKit | −6.72 [−7.06, −6.51] | −7.20 [−113.36, −5.61] |
| Arm64 NO_WINDOW | SysPrims | −4.16 [−4.48, −3.88] | −5.12 [−14.27, −2.45] |
| Arm64 NO_WINDOW | ProcessKit | −6.47 [−6.78, −6.16] | −12.53 [−44.59, −5.28] |

</details>

ProcessKit’s two slowest Arm64 DETACHED launches occupied consecutive blocks and took 215.8 and 134.3 ms. The adjusted interval for that comparison is wide. On x64 DETACHED, two guard launches account for the sensitivity of the elapsed p95 comparison. Block 96 took 33.6329 ms, including 14.1157 ms after the controller’s wait on the guard had already returned. The median post-wait time for that arm was 0.4567 ms. Block 17 took 30.2998 ms, including 28.9195 ms between launch entry and wait return. Those intervals contain different work. The post-wait interval includes resource queries, stream checks and possible descheduling.

As a post hoc check, applying the same resampling procedure to launch-to-wait time gives x64 DETACHED p95s of 19.4146 ms for the guard, 23.0412 ms for SysPrims and 23.9141 ms for ProcessKit. The guard-minus-rival differences were −3.6266 ms [−5.0450, −2.0799] and −4.4995 ms [−6.5748, −2.7882], respectively. The preregistered end-to-end p95 comparisons remain unresolved. Neither exceptional launch isolates a production function.

</details>

The manual `ci.yml` dispatch takes the run number of a successful `main` push. Each hosted architecture uses that run’s shipping guard and builds its headless relay from the same source revision. The native rivals are SysPrims 0.5.1 and ProcessKit CLI 0.3.4. Their published archives and executable hashes are pinned in [windows-release-inputs.json](windows-release-inputs.json). The historical Nuewframe release supplied a Windows x64 binary only.

In each of DETACHED and NO_WINDOW, six warmup blocks precede 128 measured blocks. Each block runs all three tools against the same input and checks both output streams and exit status. The two contexts are interleaved. The primary time includes the controller’s stream handling and ends before independent Job drainage. The launch-to-wait interval is descriptive. Report forced drains separately. The ordinary command must finish with the expected output and exit status, and the outer Job must settle.

Rank eligible arms by their observed median and p95. For each architecture, use 20,000 joint circular resamples of four consecutive blocks and adjust the eight guard-minus-rival intervals across both contexts and quantiles. A wholly negative interval supports a guard advantage for that contrast, a wholly positive interval supports a rival advantage, and an interval spanning zero leaves the direction unresolved. This short-command comparison measures one session per architecture and supplies no timeout or equivalence result. The [data package](../evidence/windows-current-competitors-a26ddbf-20261201.zip) contains both sets of ordered rows, hashes, schedules and full-precision intervals in `release-def5962/{x64,arm64}`. Extract it and pass either architecture’s directory to `python -I -B tests/benchmark/windows_release_speed.py --replay DIRECTORY`. [Collection and analysis](windows_release_speed.py)

#### Windows x64 release comparison with Nuewframe

On the staged `0c3ef99` x64 binary, Nuewframe was faster at both median and p95 in both contexts. Each row below has 128 measured launches per arm. All 536 measured and warmup launches returned the expected output and exit code. The four guard-minus-rival intervals use the existing joint block bootstrap and simultaneous 95% coverage target. [Shipping build](https://github.com/WikdSolvemProbler/process-tree-guard/actions/runs/47425005198) · [Hosted comparison](https://github.com/WikdSolvemProbler/process-tree-guard/actions/runs/47429002520)

| Context | Nuewframe median / p95 (ms) | Guard median / p95 (ms) | Median difference [interval] (ms) | p95 difference [interval] (ms) |
|---|---:|---:|---:|---:|
| DETACHED | 16.078 / 18.255 | 17.339 / 19.498 | +1.261 [+1.148, +1.480] | +1.243 [+0.481, +2.393] |
| NO_WINDOW | 25.175 / 27.184 | 26.508 / 30.032 | +1.332 [+0.922, +1.493] | +2.848 [+0.910, +3.981] |

All 128 matched pairs per context had native creation and exit times from the original wrapper handle. In DETACHED, the guard took 1.393 ms longer end to end on average and its wrapper lived 1.345 ms longer. In NO_WINDOW those differences were 1.486 ms and 1.458 ms. These are paired means. Wrapper lifetime includes the payload, waiting and operating-system scheduling. This measurement cannot charge the delay to a particular guard function or explain the historical 129 ms p95 difference. Both tools emptied every DETACHED outer Job naturally. In NO_WINDOW, the harness forced 127 guard and 124 Nuewframe outer Jobs after timing. Every Job reached zero.

The original wrapper CPU counters had a 15.625 ms observed increment. A secondary analysis paired the 128 measured launches by block within each context. The table reports guard minus Nuewframe in milliseconds of charged CPU. Each total is kernel plus user time for that same original process. A zero reading can occur on a short process that executed work.

| Context | Mean total CPU, guard / rival | Kernel difference [interval] | User difference [interval] | Total difference [interval] | Zero total readings, guard / rival |
|---|---:|---:|---:|---:|---:|
| DETACHED | 8.667 / 7.202 | +1.099 [−0.977, +3.174] | +0.366 [−1.831, +2.563] | +1.465 [−1.343, +4.272] | 66 / 79 |
| NO_WINDOW | 8.789 / 8.057 | +1.099 [−1.221, +3.540] | −0.366 [−2.563, +1.953] | +0.732 [−2.319, +3.906] | 63 / 74 |

All six adjusted 95% intervals include zero. To reproduce them, difference the recorded `kernel_cpu_100ns`, `user_cpu_100ns` and their sum within each block. Use 20,000 joint circular resamples of 32 four-block runs with Python seed 916283. Average each resampled difference, divide by 10,000 for milliseconds, and use sorted ranks 84 and 19,917. These counters exclude the relay and other descendants.

A separate local DETACHED comparison used the same two wrapper executables and one pinned GUI relay. Its relay differed from the hosted relay. After the elapsed endpoint and outer Job drainage, the collector read raw [process cycles](https://learn.microsoft.com/en-us/windows/win32/api/realtimeapiset/nf-realtimeapiset-queryprocesscycletime) on the retained, signaled wrapper handle. All six warmup pairs and 64 measured pairs had valid readings and natural cleanup. The guard averaged 45.159 million cycles and Nuewframe 44.746 million. The paired difference was +0.412 million cycles (95% block-bootstrap interval −0.953 to +1.873 million). The readings leave the wrapper CPU difference unresolved. They cover its own threads and have no fixed conversion to elapsed milliseconds. The ordered data, executable identities and offline replay are in `release-0c3ef99/local-wrapper-cycles`.

The shipping guard SHA-256 was `faa4aa7148d7de31f9643457af80759d5ff2d1203a8bb9a5aa79a1a731954406`. To reproduce this session, extract `release-0c3ef99/nuewframe-x64` from the [Windows evidence package](../evidence/windows-current-competitors-a26ddbf-20261201.zip) and pass that directory to `windows_release_speed.py --replay`. The comparison used the pinned x64 Nuewframe 1.0.0 executable and the same two-arm procedure as the preceding release. Separate hosted sessions cannot measure the performance effect of the console repair.

On the earlier `def5962` release, Nuewframe also ranked first. All 536 launches returned 0 with the expected stdout and stderr. Each tool contributed 128 measured launches per context. Positive differences mean the guard took longer. [Hosted run](https://github.com/WikdSolvemProbler/process-tree-guard/actions/runs/47411806590) · [Original artifact](https://github.com/WikdSolvemProbler/process-tree-guard/actions/runs/47411806590/artifacts/15880359948)

| Context | Endpoint | Nuewframe, ms | Guard, ms | Guard minus Nuewframe, ms [adjusted 95% interval] |
|---|---|---:|---:|---:|
| DETACHED | Median | 15.33 | 16.44 | +1.11 [+0.94, +1.35] |
| DETACHED | p95 | 16.65 | 18.71 | +2.06 [−1.92, +5.07] |
| NO_WINDOW | Median | 23.54 | 24.94 | +1.40 [+1.04, +1.58] |
| NO_WINDOW | p95 | 25.19 | 27.23 | +2.04 [+0.63, +4.39] |

The guard took longer in 121 of 128 DETACHED pairs and 122 of 128 NO_WINDOW pairs. To locate the difference, we split each elapsed observation at launch entry and original wait return, then averaged the paired differences. In DETACHED, **1.326 ms of the 1.332 ms mean difference** fell inside launch-to-wait. In NO_WINDOW, **1.470 ms of 1.487 ms** fell there. Both tool orders showed a positive mean difference in both contexts. This bracket includes process creation, both programs’ execution, scheduler delay and notification of exit. The controller read each wrapper’s native creation and exit timestamps from its retained handle when collecting CPU time, but discarded them. Those timestamps would distinguish time inside the wrapper’s lifetime from the rest of the bracket.

Every measured DETACHED Job emptied naturally. In NO_WINDOW, both tools needed a forced outer drain after timing in 126 pairs. Each tool alone needed one in one other pair. The outer counts identify no process. The older shared-host Nuewframe session and the separate SysPrims/ProcessKit sessions used different machines or builds and have their own rankings. To reproduce this table, pass `release-def5962/nuewframe-x64` from the [public data package](../evidence/windows-current-competitors-a26ddbf-20261201.zip) to `windows_release_speed.py --replay`.

A secondary analysis of three hosted x64 DETACHED sessions found a guard median disadvantage in each. All three sample p95s also favored Nuewframe, but only the lifetime session's adjusted p95 interval excluded zero. Each row has 128 matched pairs with the relay observer off and all Jobs emptying naturally.

| Session | Guard median / p95 (ms) | Nuewframe median / p95 (ms) | Median gap [adjusted 95% interval] (ms) | p95 gap [adjusted 95% interval] (ms) |
|---|---:|---:|---:|---:|
| [Ranking](https://github.com/WikdSolvemProbler/process-tree-guard/actions/runs/47411806590) | 16.439 / 18.711 | 15.331 / 16.650 | +1.108 [+0.927, +1.362] | +2.061 [−1.925, +5.172] |
| [Lifetime](https://github.com/WikdSolvemProbler/process-tree-guard/actions/runs/47413258605) | 18.250 / 20.076 | 16.921 / 18.573 | +1.329 [+0.897, +1.607] | +1.503 [+0.757, +2.593] |
| [Phases, observer off](https://github.com/WikdSolvemProbler/process-tree-guard/actions/runs/47416208741) | 21.107 / 26.867 | 19.542 / 22.647 | +1.565 [+1.236, +1.925] | +4.220 [−3.165, +5.652] |

To reproduce, use `elapsed_ns` in the measured DETACHED rows of the three `release-def5962/nuewframe-x64*` datasets, excluding `observer=true`. Pair by block within each session. The median averages ranks 64 and 65 and p95 uses rank 122. For each session reset Python's random seed to 916283. In each of 20,000 draws, sample 32 start blocks uniformly with replacement, extending each by three consecutive blocks modulo 128. Subtract rival from guard for each resampled quantile. Sorted draws 84 and 19,917 give the Bonferroni-adjusted percentile endpoints across six contrasts. The guard and rival executable hashes matched in all three sessions. Each session rebuilt its relay from the same source. Physical placement and affinity were unverified. In the phase study, 83 of 128 observer-off slots per tool immediately followed an observer-on slot. These post-hoc intervals apply within each session. [Ordered data](../evidence/windows-current-competitors-a26ddbf-20261201.zip)

The separate `nuewframe` dispatch compares the same feature-free `def5962` shipping executable from build run `47393309687` with the archived Nuewframe 1.0.0 x64 executable. The question is which tool completes the short relay sooner in DETACHED and NO_WINDOW on one hosted Windows x64 machine. Use the same bytes, subject deadline, private desktop, whole-slot stopwatch, process wait and independent Job supervision as the native comparison above. [Nuewframe release](https://github.com/nuewframe/timeout/releases/tag/v1.0.0) · [Upstream license](competitors-001/bins/LICENSE-nuewframe)

Freeze one run with six warmup pairs and 128 measured pairs per context (536 launches). Shuffle the order within balanced two-block cycles and balance which context runs first. Use the arithmetic median and nearest-rank p95 of whole-slot time. Estimate guard-minus-Nuewframe differences using 20,000 joint circular resamples of four consecutive blocks and adjust across the four contrasts. An interval wholly on one side of zero supports that direction. A crossing leaves it unresolved. The p95 uses observation 122 of 128 per arm. These intervals describe within-session uncertainty.

Require every warmup and measured launch in a cell to return the expected exit and stream bytes and to settle its outer Job. Retain failures and interruptions in physical order. Report forced drains after timing for each arm and how often just one arm needed a drain in the same block. Retain launch-to-original-wait as a secondary endpoint. An incomplete run stands as recorded. This comparison supplies no equivalence margin or timeout result.

**Wrapper lifetime diagnostic.** In a separate hosted session, the native lifetime of the guard process accounted for **1.328 ms of the 1.345 ms** mean DETACHED gap and **1.524 ms of the 1.572 ms** mean NO_WINDOW gap. Both met the prespecified localization rule. Time within the wrapper’s lifetime includes its startup, the relay’s execution, waiting and cleanup. These observations identify no individual function. [Diagnostic run](https://github.com/WikdSolvemProbler/process-tree-guard/actions/runs/47413258605) · [Original artifact](https://github.com/WikdSolvemProbler/process-tree-guard/actions/runs/47413258605/artifacts/15883121222)

| Context | Mean native lifetime, guard / Nuewframe (ms) | Paired native gap, ms [adjusted 95% interval] | Remaining paired gap, ms [adjusted 95% interval] |
|---|---:|---:|---:|
| DETACHED | 15.646 / 14.319 | +1.328 [+1.160, +1.489] | +0.018 [−0.0715, +0.0821] |
| NO_WINDOW | 25.071 / 23.547 | +1.524 [+1.261, +1.788] | +0.048 [+0.0012, +0.0934] |

All 536 original-handle timing records were valid. Among the 512 measured launches there were zero missing, zero-duration, reversed or negative-residual readings. One NO_WINDOW Nuewframe lifetime repeated. The smallest observed steps were 0.1–0.5 μs across arms. Wrapper CPU totals moved in 15.625 ms increments and do not resolve the 1–2 ms difference. The guard and rival executable hashes matched the ranking session. Each session rebuilt its headless relay from the same source and recorded a distinct relay hash. To reproduce the table, run `python -I -B replay_lifetime.py .` from `release-def5962/nuewframe-x64-lifetime/` in the public package.

The diagnostic uses the same build, peer, schedule and endpoints. On the original signaled wrapper handle, retain exit minus creation from the existing `GetProcessTimes` call. These fields use 100 ns units. Report the number of missing, unordered and tied readings, the observed timing increments, and signed differences where the native lifetime exceeds the stopwatch bracket.

Within each measured pair compute guard minus rival for the native lifetime and for the remaining bracket time (launch-to-wait minus native lifetime). Their means must sum to the mean paired launch-to-wait difference. Use the above four-contrast resampling procedure for these two component means in both contexts. Retain every row. For a directional interpretation require all 128 complete pairs in the context, a positive mean launch-to-wait gap in both tool orders, and no native lifetime exceeding its enclosing bracket by more than 0.25 ms. If one adjusted component interval lies above zero and the other lies wholly within ±0.25 ms, locate the difference in the corresponding measured component. Otherwise report both intervals and any opposing effects. The tolerance concerns measurement resolution. The clocks use different time bases, so the residual alone cannot identify work done outside the wrapper. The original speed ranking stands. The analysis script was frozen before dispatch at SHA-256 `d21d6b0776fb5617e3c0cabadb681246589a4ce63563da5e42254e2207cde69c`.

#### Windows x64 DETACHED relay phases

All 536 launches passed and their outer Jobs emptied naturally. The observer captured every scheduled wrapper and relay, including the seven slowest measured launches of each tool. With the observer off, the guard's mean native lifetime exceeded Nuewframe's by 1.566 ms. With it on, the difference was 1.716 ms. Each observed launch reconciled exactly in native ticks. [Hosted run](https://github.com/WikdSolvemProbler/process-tree-guard/actions/runs/47416208741) · [Original artifact](https://github.com/WikdSolvemProbler/process-tree-guard/actions/runs/47416208741/artifacts/15885202210)

| Measured interval (ms) | Observed mean guard minus Nuewframe, 128 pairs | Guard slowest seven minus central 64 | Nuewframe slowest seven minus central 64 |
|---|---:|---:|---:|
| Wrapper creation to relay creation | +0.630 | +1.177 | +1.389 |
| Relay creation to relay exit | +0.093 | +3.520 | +1.918 |
| Relay exit to wrapper exit | +0.992 | +0.270 | +0.071 |
| Whole-slot elapsed | | +5.339 | +3.757 |

The last two columns are descriptive. Each tool's measured observer-on rows were sorted by whole-slot elapsed time, and ranks 33–96 formed its central group. The largest average tail increase was during the relay's own lifetime for both tools. For example, guard block 88 took 32.972 ms, including 19.126 ms during the relay and 2.523 ms after it. The means of the per-slot whole-slot-minus-native-lifetime residual increased by 0.371 ms for the guard and 0.379 ms for Nuewframe. These residuals compare two clocks.

Nuewframe had the lower observed median and p95 by the time the relay was created. Each row below starts at wrapper creation. To reproduce it, take the median and nearest-rank p95 (rank 122 of 128) of each tool’s measured observer-on rows. For relay exit, add the pre-relay and relay durations within each launch first.

| Native endpoint | Guard median / p95 (ms) | Nuewframe median / p95 (ms) |
|---|---:|---:|
| Relay created | 6.757 / 7.698 | 6.158 / 7.028 |
| Relay exited | 15.891 / 17.856 | 15.168 / 17.093 |
| Wrapper exited | 18.195 / 20.507 | 16.453 / 18.517 |

The guard’s p95 came from blocks 107, 41 and 89 at those successive endpoints. Nuewframe’s came from blocks 98, 122 and 88. Differences between these p95s cannot be assigned to an individual operation. The failed calibration below limits this table to the instrumented `def5962` cohort.

The observer's adjusted 95% intervals for its mean change in whole-slot elapsed were −0.745 to +0.406 ms for the guard and −1.074 to +0.198 ms for Nuewframe. The differential was +0.209 ms [−0.512, +0.938]. The rival and differential intervals crossed their prespecified margins. The phase estimates therefore describe the instrumented launches only. They do not establish the unobserved delay, its cause, or a production speedup. Replay `release-def5962/nuewframe-x64-phases/` with `windows_release_speed.py --replay` from the [public package](../evidence/windows-current-competitors-a26ddbf-20261201.zip). The separate `release-def5962/no-window-etw.json` contains the 40 historical observations below.

A historical Windows x64 ETW capture used guard source `6d3c801`, a console relay and NO_WINDOW. Across 20 launches per tool, the paired mean guard-minus-Nuewframe differences were +1.093 ms before the relay, +0.258 ms during it and +1.606 ms from relay ProcessEnd to wrapper ProcessEnd. For that last interval, the guard’s sample median / p95 was 3.026 / 4.731 ms and Nuewframe’s was 1.943 / 2.173 ms (nearest-rank p95).

Across the same 20 matched pairs, the mean guard-minus-Nuewframe difference was +0.011440 ms from relay ProcessStart to the relay's first observed switch-in onto a CPU and +0.247045 ms from that switch-in to relay ProcessEnd. The earliest recorded relay thread was also the first observed to run in all 40 launches. The second interval measures elapsed time, including any time off CPU.

By the time Windows recorded the wrapper mapping `KERNELBASE.dll`, 0.660 ms of the 1.093 ms mean pre-relay gap had accumulated. Of that 0.660 ms, 0.167 ms preceded the first recorded wrapper thread start, 0.093 ms elapsed from its start to its first observed switch-in, and 0.400 ms followed that switch-in. The gap through the DLL event favored Nuewframe in eight of ten four-launch blocks and ranged from −1.557 to +3.788 ms across blocks. From the DLL event to the directly parented console host's start, the mean difference was −0.013 ms, then +0.285 ms from that start to the `bcryptprimitives.dll` load and +0.162 ms from that load to relay creation. All 40 timelines reconciled. These events locate elapsed time without measuring a DLL's initialization or identifying when guard code first ran. The ordered offsets and replay instructions are in `release-def5962/no-window-etw.json`. [Windows image events](https://learn.microsoft.com/en-us/windows/win32/etw/image)

Before the observed `KERNELBASE.dll` load, the trace retained seven user-mode wrapper samples, three for the guard and four for Nuewframe. From that event to relay creation it retained 30 and 33, respectively. Microsoft public PDBs matched four DLL images. In that second window, both tools had 10 samples in `ntdll.dll` ranges with a symbol name beginning `Ldr`, across nine launches each. `LdrpSnapModule` accounted for eight guard samples and nine Nuewframe samples. Names were accepted only when a public symbol started a verified executable function range containing the sampled instruction. These leaf samples leave the initiating caller, target DLL, and time attributable to loader routines unresolved.

Before relay creation, the +1.093 ms mean difference split into +0.295 ms with a wrapper thread scheduled, +0.135 ms in intervals classified as ready, +0.489 ms in intervals where every live wrapper thread was classified as waiting, and +0.174 ms unclassified. The waiting difference ranged from −5.901 to +6.610 ms across the ten four-launch blocks. Its largest shared Windows switch-out labels were Executive (+0.519 ms), Suspended (+0.296 ms) and WrFastMutex (−0.325 ms). These labels describe thread transitions. They do not identify a particular guard call. The actual pre-relay p95 launch took 40.124 ms for the guard, including 27.113 ms classified as waiting. Nuewframe’s took 38.232 ms, including 24.565 ms classified as waiting. Each p95 is the nineteenth of twenty launches in its own arm. [Windows switch-out fields](https://learn.microsoft.com/en-us/windows/win32/etw/cswitch) · [Wait reason definitions](https://learn.microsoft.com/en-us/dotnet/api/microsoft.windows.eventtracing.cpu.kernelwaitreason)

The ordered rows are in `release-def5962/q267-pre-relay-states.json` in the [Windows evidence package](../evidence/windows-current-competitors-a26ddbf-20261201.zip). Each launch’s four categories sum to its measured interval. In 25 launches a later event on the same thread generation helped classify an earlier interval. All durations stop at relay creation. To reproduce a mean difference in milliseconds, subtract the sum of the rival’s 20 observations from the sum of the guard’s 20 for that category, then divide by 200,000. The uncertainty across other hosts and builds remains unmeasured.

Replaying the same 40 launches against the scheduler trace accounted for **0.944–1.228 ms of the 1.606 ms difference during periods when no wrapper thread was scheduled**. The remaining 0.378–0.662 ms fell in periods with at least one wrapper thread scheduled. All ten four-launch blocks had a positive lower bound for both components. In 24 of 40 launches, a wrapper thread ID switched back onto a CPU after its ThreadEnd event. The calculation includes those ambiguous intervals at one bound and excludes them at the other. The lower end for one component corresponds to the upper end for the other. Summed across threads, the difference in time scheduled on a logical CPU was +0.118 to +0.431 ms. The first wrapper thread was scheduled an average of 1.182 ms after relay ProcessEnd for the guard and 1.216 ms for Nuewframe. After that first interval, the guard accumulated 0.978–1.262 ms more off-core time, with a positive lower bound in every block. The first thread could be a worker. Its dispatch does not establish when the guard noticed the command had exited. The trace does not distinguish blocking from waiting to be scheduled or identify a guard function. These are bounds for this historical capture. Sampling uncertainty for a different host or build remains unmeasured.

The [Windows evidence package](../evidence/windows-current-competitors-a26ddbf-20261201.zip) contains the 40 ordered rows and arithmetic replay beside `release-def5962/no-window-etw.json`. The raw system trace is retained privately. The three forced outer Job drains occurred after the measured endpoint. [Windows context-switch fields](https://learn.microsoft.com/en-us/windows/win32/etw/cswitch)

Compare the feature-free `def5962` shipping guard from build run `47393309687` and the pinned Nuewframe 1.0.0 x64 image on one hosted Windows x64 runner. Use the same headless relay, expected stream bytes, ten-second subject deadline, private desktop, 30-second slot deadline and whole-slot stopwatch as the release comparison. Run DETACHED only. Freeze six warmup blocks and 128 measured blocks, with one launch of each tool with the observer on and off per block (536 launches). Seed the four-treatment Williams-square order with 712498. Complete squares balance treatment positions and immediate predecessors within blocks. The last two warmup blocks are a partial square.

For observer-on launches, associate an I/O completion port with the private slot Job before launch. After the stock launch returns, give relay capture at most 50 ms and 32 notifications. Charge capture to the original wait allowance. A missed notification or join leaves the ordinary wait and Job drain in place. Require an exact-image relay in that Job on a retained handle distinct from the original wrapper. Run the stock drain first. Qualify the join only if the Job emptied without force, its lifetime accounting records exactly two assignments, both retained handles are signaled, and their creation and exit timestamps are ordered. Require every warmup and measured launch to pass the stock exit and stream checks and settle naturally, and every observer-on launch to qualify. Retain the original physical order, all failures and missing observations, and the tails. An incomplete run stands as recorded.

In each measured block calculate mean whole-slot overhead contrasts from observer-on minus observer-off separately for each tool and from the guard-minus-rival difference of those two overheads. Use 20,000 joint circular draws of four consecutive blocks with seed 916283 and Bonferroni-adjusted simultaneous 95% intervals for the three contrasts. Both tool intervals must lie strictly inside ±1 ms and the differential interval strictly inside ±0.25 ms. Require all 128 measured wrapper lifetime pairs in both observer states and a positive mean guard-minus-Nuewframe wrapper lifetime difference in each state.

Use the retained handles' native FILETIMEs for wrapper creation to relay creation, relay creation to relay exit, and relay exit to wrapper exit. The three durations must sum to the wrapper lifetime independently retained by the controller. If all gates pass, report the three paired mean guard-minus-Nuewframe phase differences with a separate three-contrast joint adjustment using the same resampling method. Otherwise report available phase observations descriptively. These intervals describe process creation and exit under the observer, including scheduling and any suspended lifetime. Calibration tests whole-slot mean effects. Individual phase effects can offset one another, and mean calibration gives no tail-overhead bound. The diagnostic supplies no production-function attribution or new speed ranking. [Collector](windows_release_speed.py) · [Job observer](windows_relay_job.py) · [Phase analysis](windows_relay_phases.py)

The [first dispatch](https://github.com/WikdSolvemProbler/process-tree-guard/actions/runs/47415743781) stopped before the first slot because isolated Python could not import the observer. It produced zero observations. The collector now resolves its sibling module from the checked-out source. The schedule, endpoints and qualification rules are unchanged.

### Windows cleanup diagnostic at `5ea5bf9`

In hosted G38 at `325f6fa`, the original `cmd` handle signaled and its exit code was 0. The guard’s own Job then reported one assigned process, zero listed PIDs and 16 returned bytes. Only listed entries carry a valid PID. The query buffer had room for at least 1,024 IDs. The guard recorded incomplete capture, requested termination, and later observed zero active members. It had no generation-verified handle for the omitted member. Returning 125 preserved the cleanup contract. To return 0, the guard would need evidence tying the omitted entry to a process object observed to exit within the budget. A larger buffer on a second call could show different members. Even a complete second list cannot identify the missing generation from the first. The log did not record the preceding accounting result, time remaining in the teardown budget, or the identity of the omitted process. [Original failure](https://github.com/WikdSolvemProbler/process-tree-guard/actions/runs/46753625719/job/143023121449) · [Windows PID-list fields](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_basic_process_id_list) · [Windows Job accounting](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_basic_accounting_information)

Windows ARM64 reproduced the install-layout deadline-role failure at `3eb196c`. The command printed its marker and exited 0. Immediately before the incomplete list (one assigned, zero listed, 16 bytes), the same Job reported one lifetime assignment and one active process. Termination succeeded and the later active count reached zero. The log omitted the final lifetime count and process identity. In this run the retained command itself is a plausible explanation for the missing entry. The separate x64 observation of a console host cannot identify this ARM64 entry. [ARM64 job](https://github.com/WikdSolvemProbler/process-tree-guard/actions/runs/47411793710/job/145321871784)

Two x64 controls each held one atomically assigned process suspended for its entire lifetime and requested termination on its original handle. In the first, 64 samples over 9.2 ms showed an unsignaled original and a complete one-PID list. At 15.2 ms the handle was signaled and the list was empty. The second control blocked on the original handle for 4.880 ms. Its first PID-list query began 2.0 µs after the recorded wait return and reported zero assigned, zero listed and eight returned bytes. A separate accounting query reported one lifetime assignment and zero active processes. The Job drained without force. The 2.0 µs interval is between user-mode clock readings. Neither trial observed the hosted response or identified its omitted member. A normally exiting GUI relay returned 0 with both expected streams. Its Job reported one lifetime assignment and zero active members. A diagnostic PID-list query, which production would skip, returned zero assigned, zero listed and eight bytes. The control failed its acceptance rule when the independent outer Job forcibly drained one unidentified member. Both Jobs ended empty. All three observations are in `g38-singleton/` in the [Windows evidence package](../evidence/windows-current-competitors-a26ddbf-20261201.zip).

The cleanup regression replays the recorded header and byte length with an unused scratch PID. It verifies termination is still requested and capture uncertainty survives an already-signaled original and a timely empty Job. The ARM64 extension models a final lifetime count of one. That value is a test input. For an incomplete list, the diagnostic reports the last termination-side accounting result and its deadline status. `list_reply_budget_left` is the time left on the original teardown deadline at the existing clock check immediately after the list query returned. `guard_console_probe_attached` records the earlier console-device probe used to select the payload flags. A false result selected `CREATE_NO_WINDOW`. Neither field identifies the omitted member. In the replay, a list reply 25 ms into the five-second teardown recorded 4.975 s remaining and still produced a cleanup error. All 329 local x64 debug library tests and six integration groups passed, including all four G38 role and layout checks. G38 remains open. [Diagnostic change](https://github.com/WikdSolvemProbler/process-tree-guard/commit/28139e7) · [Cleanup test](../../src/engine/tests.rs)

At [`9f16c2a`](https://github.com/WikdSolvemProbler/process-tree-guard/commit/9f16c2abe96634a44f181ef2ae012cd97afc59f1), a timely complete one-PID list matching the atomically assigned child lets cleanup reuse its original handle. [Windows reserves that PID while the handle is held](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/ns-processthreadsapi-process_information) and [the process stays associated with its Job](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects). The guard still requests termination, waits on the same object and checks final accounting within the original budget. Incomplete capture still returns 125. No elapsed-time improvement or reduction in G38 failures has been measured. All four G38 groups passed on each Windows architecture in [CI](https://github.com/WikdSolvemProbler/process-tree-guard/actions/runs/46909002370). Two separate x64 documentation checks failed because the Rust test count was stale.

In 128 local direct-command controls, both immediate queries listed the one remaining process. A separate 32-launch control identified a Windows console host in every case and observed all 32 retire naturally. In another 128 local repetitions the shipping guard returned 0, and the independent outer harness Job needed drainage each time. The outer member was unsampled. None of these controls identified the omitted hosted member. The diagnostic at `5ea5bf9` reports the preceding Job accounting when the list is incomplete. G33 and G38 now record each failed shell's exit code, stdout marker check, and stderr in execution order. [Diagnostic CI](https://github.com/WikdSolvemProbler/process-tree-guard/actions/runs/46758178978)

Three private-desktop x64 diagnostics based on `6d239f9` ran the same short `cmd` echo. The production source and Cargo manifests at that revision match `2938886`. All three diagnostic runs returned 0 and printed the expected marker. An earlier controller refused before dispatch. When the controller started the guard with `CREATE_NO_WINDOW`, the guard’s Job had one lifetime assignment and zero active members at cleanup. The outer Job needed to drain one unidentified member. When the controller started the guard with `DETACHED_PROCESS`, the guard’s own Job reported two lifetime assignments and a complete list of one remaining non-root member. The outer Job was already empty. The image lookup after termination returned no name.

The third diagnostic kept the detached entry and queried the retained member before termination. The guard had no console attachment and passed `CREATE_NO_WINDOW | EXTENDED_STARTUPINFO_PRESENT | CREATE_SUSPENDED` to the payload. The retained handle belonged to the guard’s own Job, had a different PID from the held `cmd` process and returned the basename **`conhost.exe`**. The handle was nonsignaled before the guard requested termination and signaled afterward. Its creation timestamp matched across both samples. The guard proved cleanup and the outer Job emptied naturally. The historical hosted G38 reply omitted the PID, so its member’s identity remains unknown. [Diagnostic evidence](../evidence/windows-current-competitors-a26ddbf-20261201.zip)

A separate x64 control held `cmd` on piped input until both it and the system-path `conhost.exe` were observed live in the guard’s own Job. After observing successful `cmd` exit, the diagnostic allowed up to 75 ms under the original deadline to observe the same console-host handle. It was still nonsignaled at the first check and signaled **4.193 ms after the guard observed command completion**. Windows recorded the two native exit timestamps **3.569 ms apart**. The Job then reported two lifetime assignments and zero active members. Neither Job requested termination. This establishes natural retirement for that one console host. The shipping guard has no added grace period. In the archive, `own-job-6d239f9/detached.json` contains the short-command handle observations. Its sibling `natural-control/` contains the gated fixture, frozen plan and observed waits.

A gated x64 control from `51deb633` sampled the guard’s own Job after `cmd` exited. All 32 live lists named the held system console host (one assigned, one listed, 16 bytes). The observer then stopped polling and waited on the owner and console-host handles. That call occupied 14.371 ms of the 14.626 ms between list queries and returned with the console host signaled. Its retirement time within that interval is unknown. The next list was empty (zero assigned, zero listed, eight bytes). Final accounting showed two lifetime assignments and zero active members. The guard returned 0 and the outer Job emptied naturally. The native exit timestamps were 3.605 ms apart on a separate clock. No query captured the hosted one-assigned, zero-listed response. The ordered queries, waits and observer source are in `g38-console-list-transition/` in the [Windows evidence package](../evidence/windows-current-competitors-a26ddbf-20261201.zip).

The registered comparison against `a4155ed` completed 151 of 512 timed launches under independent Windows Jobs. All 151 returned 0 and matched both output streams. Nine NO_WINDOW trials needed drainage after timing (four baseline, five candidate). Before launch 152, Windows denied replacement of the shared executable path (error 5). The file holder is unknown. The remaining 360 slots were never attempted. The stopping rule leaves the diagnostic's median and p95 overhead unresolved. The archive includes the ordered roster, raw elapsed values, direct-command controls, build hashes and replay. [Benchmark data](../evidence/windows-current-competitors-a26ddbf-20261201.zip) · [Issue #7](https://github.com/WikdSolvemProbler/process-tree-guard/issues/7)

### Empty executable name on Windows

The baseline at `e6e4da9` searched PATH and PATHEXT for an empty executable name. The repair returns the existing executable-not-found diagnostic and exit 125 before the first lookup. It preserves empty arguments following a valid executable. [Resolver change](https://github.com/WikdSolvemProbler/process-tree-guard/commit/745a5cd24bff0d9c946a89d15770de9aa666b8fe)

All 576 launches in 48 randomized blocks passed their exact exit and stream checks on one Windows x64 PC. Each locally built MSVC release occupied one fixed, randomly assigned installation directory. The independent controller used a nonvisible desktop and one PATH directory. The intervals below cover the four primary comparisons simultaneously using 10,000 circular moving-block resamples. Negative paired differences favor the repair.

| Empty name | Paired elapsed difference, ms (95% interval) | Paired guard cycles difference (95% interval) | Baseline / repaired p95, ms |
| --- | ---: | ---: | ---: |
| DETACHED | -0.26 [-1.05, +0.19] | -265,471 [-1,384,631, +370,958] | 22.36 / 19.20 |
| NO_WINDOW | +1.19 [-0.19, +3.01] | +83,130 [-1,435,230, +1,096,605] | 47.74 / 55.04 |

The direction of the timing and cycle effects remains unresolved. For valid commands the descriptive paired median elapsed differences for absolute and bare names were +0.70 and -0.37 ms in DETACHED, and -0.31 and +1.97 ms in NO_WINDOW. Every DETACHED trial drained naturally. Every NO_WINDOW trial required independent Job drainage after timing. Each p95 uses 48 observations per arm and context. These results leave the historical successful-command delay and release speed acceptance open. [Ordered data and replay](../evidence/windows-current-competitors-a26ddbf-20261201.zip)

### Windows C runtime comparison

**Keep the default build.** Static linking removed the direct `VCRUNTIME140.dll` import and increased the x64 image from 866,816 to 965,632 bytes. All six preregistered latency intervals crossed zero. The data establish neither a speed advantage nor equivalence. The build setting stayed unchanged and the comprehensive battery did not run. [Plan, decision rule and executable hashes](https://github.com/WikdSolvemProbler/process-tree-guard/blob/fe5db4dc850edc90637f88c486c732a4cee39376/tests/benchmark/README.md#windows-c-runtime-comparison)

Both releases were built locally from `2e082ee` with Rust 1.98.1. Only the static build enabled `-C target-feature=+crt-static`. The experiment used the same short relay, exact streams, four CPUs, ten-second deadline, nonvisible desktop and independent Jobs. All 32 warmups and 1,024 measured launches returned 0 and matched both streams. All timing and resource rows were complete. Each cell has 256 measurements. The nearest-rank p95 is the 13th slowest.

| Context | Default median / p95 (ms) | Static median / p95 (ms) | Median difference (ms) | p95 difference (ms) |
| --- | ---: | ---: | ---: | ---: |
| DETACHED | 29.03 / 37.84 | 29.30 / 40.43 | +0.28 [−0.57, +0.92] | +2.59 [−3.80, +6.33] |
| NO_WINDOW | 45.75 / 60.36 | 46.42 / 59.27 | +0.67 [−0.51, +1.71] | −1.09 [−7.42, +11.32] |

Differences use the static quantile minus the default quantile. The two-sided 98.75% intervals use 10,000 circular resamples of consecutive round pairs. Each round covers all eight installation sites and all eight launch orders. The static median was lower at four sites in each mode and in two of four chronological quarters in DETACHED and one in NO_WINDOW. The launch-to-wait median differences were −0.01 ms [−0.37, +0.68] and +0.69 ms [−0.17, +1.52] respectively, with 95% intervals.

Each row below averages the three stages of the same 13 slowest launches. The middle stage includes launch setup, the guard, the payload and time until the controller observes completion. It cannot isolate DLL loading. The first and last stages are outside the guard's lifetime.

| Context and build | Before launch (ms) | Launch to wait return (ms) | After wait (ms) | Total (ms) |
| --- | ---: | ---: | ---: | ---: |
| DETACHED, default | 4.11 | 37.46 | 5.04 | 46.61 |
| DETACHED, static | 3.45 | 38.90 | 5.83 | 48.19 |
| NO_WINDOW, default | 5.17 | 60.89 | 4.85 | 70.92 |
| NO_WINDOW, static | 2.82 | 68.23 | 4.98 | 76.02 |

**Exploratory context comparison.** Match the two modes by build, site and round, excluding warmups. NO_WINDOW took longer in 254 of 256 default pairs and all 256 static pairs. For the default build, the mean paired increase was 17.07 ms, of which 16.71 ms fell between launch and wait return. For static it was 17.61 ms, of which 17.31 ms fell in that interval. To reproduce, average the within-pair NO_WINDOW minus DETACHED differences in elapsed time and in the wait minus launch offset. The flags differ in both console and process-group behavior. This comparison cannot isolate one console operation or explain the original differences between products.

Static used 32 KiB less median peak working set in both modes. Median parent cycles fell from 18.82 to 17.93 million in DETACHED and 22.50 to 21.67 million in NO_WINDOW. Parent CPU readings came in 15.625 ms steps. Their medians were 0 and 15.625 ms respectively for both builds. These descriptive counters exclude helpers and the payload. In NO_WINDOW, 45 default and 30 static slots required post-timing drainage of one unidentified member in the outer Job. All DETACHED slots and all warmups drained naturally.

After extracting the [data](../evidence/windows-current-competitors-a26ddbf-20261201.zip), run `python -I -B runtime/analyze.py` under a finite deadline and compare its output with `runtime/results.json`. The package includes the capture script, build identities, order and numerical records. Each line of `runtime/records.jsonl` contains the schedule index, relative admission time (ns), available MiB, AC state, outcome, exit code, two stream checks, elapsed ms, launch and wait offsets (ns), parent CPU ms, peak working set (bytes), cycles, pre-drain count, forced-drain flag and final count. Site, order, quarter and tail indices are in the replay output.

### Windows launch mode and command entry

In a paired study on this PC, the unmodified guard averaged **14.79 ms longer in NO_WINDOW** than in DETACHED (95% interval 14.06–15.48). A temporary build that reported timestamps through memory also averaged 14.72 ms longer (13.85–15.46). In that build, **14.46 ms** of the difference occurred between the controller entering native process creation and the first mark in `cli_exit`, before command handling. This includes scheduling and runtime startup. The first mark follows Rust initialization. The launch modes differ in both console and process-group flags.

| Mean in the memory-only build (ms) | DETACHED | NO_WINDOW |
| --- | ---: | ---: |
| Native creation call to `cli_exit` | 6.46 | 20.92 |
| Console attachment probe | 0.04 | 0.06 |
| Console cleanup | 1.24 | 1.36 |
| End to end | 28.41 | 43.13 |

The paired pre-entry increase exceeded half the elapsed increase by 7.10 ms (95% interval 6.56–7.71), above the 0.05 ms clock allowance. Among the eight longest memory-only launches per mode, pre-entry averaged 9.46 of 42.54 ms in DETACHED and 33.93 of 64.71 ms in NO_WINDOW. These are descriptive means of stages in the same launches. No stage can be assigned a share of the historical 129.32 ms p95 difference between products. We kept the production build and console behavior unchanged.

During review of console cleanup, the guard used to record a console's members as cleared even when its input flush failed. A single x64 control on a nonvisible desktop reproduced both API results. Flushing a read-only console input handle returned error 5, and the membership query returned the original process. The control used its own console. Its outer Job drained one remaining process after the measurement. The [repair at `21e742c`](https://github.com/WikdSolvemProbler/process-tree-guard/commit/21e742c) records members only after a successful flush and complete census. All 329 x64 release-mode library tests and six debug-mode integration groups passed, including the pseudoconsole test. A failed or oversized census still disables duplicate suppression for the rest of the owner walk. At `070814f`, native x64 and ARM64 each passed 329 library and 178 integration tests, including all four G38 groups. The complete x64 suite recorded 643 passes, nine failures and four skips. The nine failures traced to a source audit that still expected `FreeConsole` directly inside `Console::finish` after it moved into the called helper. The corrected audit follows both attachment paths to that helper. All 69 battery tests and both affected verification checks passed locally. [Windows CI](https://github.com/WikdSolvemProbler/process-tree-guard/actions/runs/47419445557) The control used a deliberately read-only handle and did not measure production latency. [Windows input flush](https://learn.microsoft.com/en-us/windows/console/flushconsoleinputbuffer) · [Windows console census](https://learn.microsoft.com/en-us/windows/console/getconsoleprocesslist)

**Local x64 comparison of the console repair.** The locally built `070814f` candidate and `eb2890a` baseline used the same release compiler and flags. Console cleanup was their only product-source difference. They shared a headless relay with the pinned Nuewframe 1.0.0 x64 executable. Each context had six warmup triplets and 128 measured triplets in randomized, interleaved order. Every power sample reported that the laptop was on battery. The endpoint included wrapper launch and observed completion. The independent Job drain followed that endpoint.

| Launch context | Tool, fastest p95 first | Median (ms) | p95 (ms) | Candidate minus tool, median (adjusted 95% interval, ms) | Candidate minus tool, p95 (adjusted 95% interval, ms) |
|---|---|---:|---:|---:|---:|
| DETACHED | Nuewframe | 82.073 | 107.519 | +2.375 [−7.282, +13.893] | +19.005 [−25.671, +36.223] |
| DETACHED | Baseline | 81.765 | 124.521 | +2.682 [−3.246, +14.649] | +2.003 [−26.333, +25.239] |
| DETACHED | Candidate | 84.448 | 126.523 | — | — |
| NO_WINDOW | Nuewframe | 111.417 | 155.273 | +7.050 [−5.864, +17.898] | +8.788 [−27.826, +26.956] |
| NO_WINDOW | Baseline | 118.284 | 157.902 | +0.183 [−11.443, +13.757] | +6.159 [−43.539, +21.753] |
| NO_WINDOW | Candidate | 118.468 | 164.061 | — | — |

All 804 warmup and measured slots passed the exit and stream checks. All DETACHED Jobs emptied naturally. Among 128 measured NO_WINDOW slots per tool, the independent harness forced 93 drains for Nuewframe, 95 for baseline and 99 for candidate. Every Job ended empty. The eight intervals used 20,000 joint four-block circular bootstrap draws. All included zero. This comparison establishes neither a speed improvement nor equivalence. It measured ordinary short relays and did not count failed console flushes.

The initial launcher refused before its first timed slot because qualification and collection inherited different environments. The amended launcher held one private desktop and fixed environment across both phases, retaining the original schedule and admission checks. The [Windows evidence package](../evidence/windows-current-competitors-a26ddbf-20261201.zip) preserves both outcomes. From its extracted `windows-console-fix-local-triad` directory, run `python -B replay.py REPOSITORY_ROOT` against a checkout of `070814f` to check the recorded analysis source hashes and recompute the table from the ordered rows.

**Reusing a known Windows ancestor PID.** A candidate based on `6d76a7e` used the PID already verified when opening an ancestor, saving one Windows call each time manual console cleanup reached that ancestor. Two independent reviewers checked the retained handle and creation-time checks. Both builds passed the five existing groups covering streams, exit codes, quoting, timeout, descendants and owner loss. All nine candidate CLI unit tests passed. The matched feature-free x64 release builds used Rust 1.98.1, MSVC 14.51.36231 and SDK 10.0.28000.0.

| Short relay, local x64 | Stock median / p95 (ms) | Candidate median / p95 (ms) | Median change [95% interval] (ms) | p95 change [95% interval] (ms) |
|---|---:|---:|---:|---:|
| DETACHED | 76.00 / 434.47 | 82.32 / 451.84 | +6.33 [−1.06, +15.49] | +17.37 [−477.31, +577.82] |
| NO_WINDOW | 108.26 / 473.39 | 117.23 / 646.51 | +8.97 [−3.02, +17.77] | +173.12 [−630.42, +531.62] |

Each cell contains 128 measured launches per build on one battery-powered PC, balanced across run order and two executable paths. All 536 launches, including warmups, passed. The four intervals use 20,000 joint four-block circular bootstrap draws with a simultaneous 95% adjustment. Every DETACHED Job emptied naturally. In measured NO_WINDOW slots the independent harness drained 97 stock Jobs and 93 candidate Jobs after timing. In each build’s actual NO_WINDOW p95 launch, 466.15 of 473.39 ms for stock and 639.67 of 646.51 ms for the candidate elapsed between starting wrapper creation and observing its exit. This bracket includes payload execution and scheduling. The recorder did not count visits to the changed code. The comparison established no latency benefit, and the candidate was not adopted. Extract `windows-console-owner-pid-6d76a7e` from the [Windows evidence package](../evidence/windows-current-competitors-a26ddbf-20261201.zip) and run its `replay.py` to reproduce the table from the ordered rows. The directory includes both executable hashes and the exact candidate patch.

**Windows access-control calls.** A [startup trace](../evidence/windows-startup-phases-20261129-summary.json) measured a median 0.371 ms from the start of the process ACL read to the assembled list. In a fresh-process x64 probe, replacing the first `GetSecurityInfo` read with `GetKernelObjectSecurity` and `GetSecurityDescriptorDacl` saved 1.018 ms on average. The following `SetSecurityInfo` write took 1.044 ms longer. Both arms reapplied and verified unchanged process and thread ACLs. Across 32 measured pairs the sequence averaged 1.060 ms with the original read and 1.095 ms with the replacement (difference +0.035 ms, 95% interval −0.498 to +0.592 ms). All 72 launches passed and their Jobs emptied naturally. A recorder error leaves the buffer-growth count unknown. The [Windows evidence package](../evidence/windows-current-competitors-a26ddbf-20261201.zip) includes the observations and replay under `windows-self-process-getter-only`.

An earlier x64 NO_WINDOW comparison replaced both the reads and writes in a feature-free guard build. Across 32 launches per build the replacement had a lower sample p95 (57.44 vs 100.38 ms) and a higher maximum (148.04 vs 102.68 ms). The median difference across the 16 matched sets was −0.220 ms, with eight sets favoring each build. The direction depended on which build ran immediately before it. The outer harness forced five drains for the original and six for the replacement after timing ended. Neither experiment established a consistent reduction in command latency. [Matched observations and order analysis](https://github.com/WikdSolvemProbler/process-tree-guard/blob/f706bbafd706722cafbb2af4331f34755655e279/tests/evidence/windows-kernel-security-manual-20261130-summary.json)

A same-image x64 check then timed both ACL reads, construction of the production deny entries, and both writes on the probe’s own process and primary thread. It deferred descriptor frees until after readback. The frozen rule required 72 launches with natural cleanup. Launch 60 returned 0 with one active member reported in the independent harness Job. The harness drained it to zero and stopped. The member’s identity and that launch’s internal timing are unknown. The other 59 timings are preserved under `windows-self-both-apis` in the [Windows evidence package](../evidence/windows-current-competitors-a26ddbf-20261201.zip). The primary comparison is incomplete.

**Cost of preserving Windows ACLs on ordinary launches.** The [Windows repair](https://github.com/WikdSolvemProbler/process-tree-guard/commit/8fa0766abdc67ec0cfee99a8904eb43f6e120541) preserves the revision of the incoming access-control list and uses its occupied size when the allocated size plus the added entries exceeds the format limit. This local x64 comparison used the official feature-free `ce3694a` and `8fa0766` binaries with the same headless relay. Each build ran 128 measured launches per context, with 64 at each executable path. The table gives whole-slot milliseconds. Differences are repaired minus baseline, with the four predeclared simultaneous 95% block-bootstrap intervals.

| Context | Baseline median / p95 | Repaired median / p95 | Median difference [interval] | p95 difference [interval] |
|---|---:|---:|---:|---:|
| DETACHED | 31.287 / 63.130 | 31.727 / 63.432 | +0.440 [−1.114, +1.902] | +0.302 [−121.926, +154.522] |
| NO_WINDOW | 50.951 / 203.936 | 53.600 / 194.673 | +2.649 [−0.127, +6.772] | −9.263 [−265.799, +188.901] |

Of the 512 measured launches, 22 were the first use of an executable at its path after a recorded file replacement. They accounted for eight of the 28 slowest observations (the seven slowest in each build and context). Both DETACHED maxima were first uses. They took 467.68 ms for the baseline and 506.98 ms for the repair, including 463.09 and 502.67 ms from launch through observed wrapper exit. The largest NO_WINDOW observations occurred on later uses. To reproduce the grouping, start with the warmups in physical order and mark each site’s first launch after a period whose `site_switches` entry has `replaced=true`. All slots remain in the reported intervals. The placement changes were specific to this local comparison.

All 536 scheduled launches returned 0 and matched both streams. Every outer Job settled. No measured DETACHED launch needed a forced drain. In NO_WINDOW the controller drained 119 baseline and 121 repaired Jobs after timing. For the individual NO_WINDOW slots at each build’s p95, launch through observation of wrapper exit occupied 198.66 of 203.94 ms (baseline block 96) and 190.25 of 194.67 ms (repaired block 115). That bracket includes the payload and scheduling. The intervals leave both regression and improvement unresolved, especially at p95. The relay used ordinary inputs. Per-launch ACL sizes were unrecorded, so the timing of the oversized-ACL path remains unknown. Extract `windows-acl-ordinary-8fa0766` from the [data package](../evidence/windows-current-competitors-a26ddbf-20261201.zip) and run its `replay.py` to reproduce the four contrasts. [Native build and correctness checks](https://github.com/WikdSolvemProbler/process-tree-guard/actions/runs/47448735702)

#### Windows diagnostic output and timing

The first entry experiment at `cddd2ce` exceeded its allowed overhead of ±4.2675 ms in both modes. All 32 warmups and 768 measured slots passed the stream, exit, clock and cleanup checks. The temporary build with timestamped stderr increased mean elapsed time by 6.52 ms in DETACHED and 6.78 ms in NO_WINDOW. The failed gates still stand. [Original plan](https://github.com/WikdSolvemProbler/process-tree-guard/blob/7ec0c56f92d3f2a0f832d0aca4cf1d7741381ba0/tests/benchmark/README.md#windows-launch-mode-and-command-entry) · [Original results](https://github.com/WikdSolvemProbler/process-tree-guard/blob/b1735ea2f5f08918425bf7795bf97f165cc611b8/tests/benchmark/README.md#windows-launch-mode-and-command-entry)

The follow-up at `b1735ea` compared the unmodified local MSVC build (A) with one temporary executable at a shared path (B and C). After cleanup, B and C wrote eleven marks to a new memory buffer. Only B also emitted the same marks on stderr. Every slot included the same controller read and hash steps. The controller checked all stderr bytes after timing and verified B's two records agreed. [Plan, limits and executable hashes](https://github.com/WikdSolvemProbler/process-tree-guard/blob/151d7c967fccac919951ed0154f061e2de9c0d60/tests/benchmark/README.md#windows-diagnostic-output-and-timing)

| Extra time with the stderr line, B minus C (ms) | DETACHED | NO_WINDOW |
| --- | ---: | ---: |
| Launch to controller wait return | +0.47 | +0.03 |
| Wait return to timed endpoint, 97.5% interval | +6.82 [6.49, 7.14] | +6.46 [6.05, 6.73] |
| Within that last interval, in `_observe_output` | +6.79 | +6.46 |

Both primary intervals cleared zero. The last row includes file access, hashing and scheduling during the call. The particular cause within the call is unknown. **Use the memory-only channel for these stage measurements.** The C minus A mean differences were +0.001 ms [−0.39, +0.38] and −0.070 ms [−1.20, +1.09]. Their interaction was −0.071 ms [−0.93, +0.77]. All three 90% intervals met the ±4.2675 ms limit. This bounds mean elapsed perturbation on this host. Individual stage timings inside A remain unobserved.

All 72 warmups and 864 measured slots passed, with 144 eligible records per cell. Post-timing drainage was needed in 11 warmups and 25, 20 and 13 NO_WINDOW measurements for A, B and C respectively. All measured DETACHED Jobs drained naturally. All ended empty. The remaining outer Job members were unidentified. The 12 rounds limit precision. Intervals use 10,000 joint circular resamples of consecutive round pairs.

The [archive](../evidence/windows-current-competitors-a26ddbf-20261201.zip) retains both studies. Each folder includes the temporary source overlay, build identities, ordered plan, relative timestamps, analysis and results. The [Windows performance counter](https://learn.microsoft.com/en-us/windows/win32/sysinfo/acquiring-high-resolution-time-stamps) ran at 10 MHz. Consecutive differences in `points_ns` give the stages named by the replay. `read_hash_ns` brackets the controller's output check. Run `python -I -B channel/analyze.py` under a finite deadline and compare with `channel/results.json`. Use `entry/` for the first study.

### Windows console and process group flags

**Requesting `CREATE_NO_WINDOW` increased mean time by 15.73–17.33 ms across both tools and both group settings.** Every chronological quarter and both position strata (first versus later in the block) showed an increase. The process group setting alone cannot explain the mode effect. The historical 129.32 ms difference between the tools’ detached p95s remains unexplained.

The [preregistered comparison](https://github.com/WikdSolvemProbler/process-tree-guard/blob/fff73f26365465d4bfe1c54620fc703135405525/tests/benchmark/README.md#windows-console-and-process-group-flags) used the unmodified [Windows x64 CI build at `faad7cf`](https://github.com/WikdSolvemProbler/process-tree-guard/actions/runs/46870112570), the original Nuewframe binary and the same headless relay. All eight warmups and 1,536 measured launches passed. Each root received the recorded mask `0x80400 | mode | group`. Mode was detached (`0x8`) or no window (`0x8000000`). Group was zero or `0x200`. These flags describe the controller’s request for the tool, which chooses how to launch its own payload.

Mean differences in ms with nominal 95% family coverage across ten comparisons. Mode means no window minus detached. Group means requested minus omitted.

| Tool | Mode, no group | Mode, group | Group, detached | Group, no window |
| --- | ---: | ---: | ---: | ---: |
| Guard | 15.73 [14.23, 17.52] | 16.26 [14.35, 19.31] | 0.61 [-0.55, 1.74] | 1.14 [-1.14, 4.17] |
| Nuewframe | 16.60 [15.32, 17.96] | 17.33 [15.77, 19.03] | -1.18 [-2.24, -0.34] | -0.45 [-2.26, 1.41] |

The guard’s mode effect minus Nuewframe’s was -0.87 [-2.77, 1.08] ms without a new group and -1.07 [-4.18, 2.86] ms with one. Neither interval establishes a difference or equivalence. Only the detached guard met the ±2 ms small-group criterion. Requesting a group lowered Nuewframe’s detached mean, with uncertainty extending beyond −2 ms.

Of the mean mode increases above, 15.42 and 16.09 ms for the guard and 16.37 and 17.08 ms for Nuewframe fell between the controller calling its launcher and returning from its wait. This bracket includes command execution and controller wakeup. It cannot identify a specific Windows service or function.

Exploratory quantiles in ms. Gaps are guard minus Nuewframe with marginal 95% intervals. Each p95 is the tenth slowest of 192. Drains count slots with one unnamed process left in the independent Job after timing. All Jobs ended empty.

| Root launch | Guard median / p95 | Nuewframe median / p95 | Median gap | p95 gap | Drains, guard / rival |
| --- | ---: | ---: | ---: | ---: | ---: |
| Detached | 26.59 / 37.62 | 27.60 / 39.77 | -1.00 [-1.66, -0.24] | -2.15 [-7.17, 3.55] | 0 / 0 |
| Detached + group | 26.91 / 43.89 | 26.69 / 38.84 | 0.23 [-0.48, 1.12] | 5.05 [-2.61, 9.92] | 0 / 0 |
| No window | 41.25 / 60.03 | 44.18 / 56.89 | -2.93 [-4.15, -1.61] | 3.14 [-2.50, 9.70] | 24 / 22 |
| No window + group | 42.02 / 58.12 | 42.92 / 58.16 | -0.90 [-2.08, -0.25] | -0.04 [-20.73, 4.41] | 38 / 23 |

The guard had a lower observed median in three settings. All p95 gap intervals include zero. The original campaign used detached **with** a group and no window **without** a group. Changing the flags changes console or control-signal behavior. No default or speed acceptance changed. [Windows flag definitions](https://learn.microsoft.com/en-us/windows/win32/procthread/process-creation-flags)

To replay, extract the [data package](../evidence/windows-current-competitors-a26ddbf-20261201.zip) and run `python -I -B flags/analyze.py` under a finite deadline. Compare with `flags/results.json`. Python 3.12.10 reproduced it byte for byte after newline normalization. Cells 0–3 follow the table order for the guard, then 4–7 for Nuewframe. `flags/design.json` holds the order and hashes of the guard, rival, relay and controller. Each record contains the index, cell, admission offset (ns), available MiB, AC state, native masks, outcome, exit code, two stream checks, elapsed ms, launch and wait offsets (ns), parent CPU ms, peak working set in bytes, and the Job counts before and after drainage separated by the termination flag. The first eight rows are warmups.

The intervals use 10,000 circular resamples of 12 adjacent pairs of complete eight-block Williams designs. Cells stay paired. The ten primary intervals use Bonferroni correction. The replay checks position and preceding-cell balance within each design. Results include chronological quarters, position means and the stages of each cell’s ten longest launches. The intervals reflect this one run on this host.

### Reproduce the follow-up tables

Extract the linked ZIP into a fresh directory. These Linux commands replay the Windows data with Python 3.12 and GNU timeout. The replay reads relative event times and row-local member labels from files. It does not execute either benchmarked tool. On Windows the same Python argument lists work under an independent finite Job controller.

```sh
timeout --kill-after=5s 120s python3.12 -I -S -B independent/replay.py detached independent/detached.jsonl detached-replayed.json
timeout --kill-after=5s 120s python3.12 -I -S -B independent/replay.py no-window independent/no-window.jsonl no-window-replayed.json
timeout --kill-after=5s 30s python3.12 -I -S -B independent/replay.py order independent/detached.jsonl order-replayed.json --no-window independent/no-window.jsonl
timeout --kill-after=5s 60s python3.12 -I -S -B detached/replay_timeline.py detached/observations.jsonl replay.json replay-rows.jsonl
timeout --kill-after=5s 30s python3.12 -I -S -B detached/describe_qpc.py detached/observations.jsonl fresh-stages.json
timeout --kill-after=5s 30s python3.12 -I -S -B analysis/other_results.py
timeout --kill-after=5s 30s python3.12 -I -S -B diagnostic-cost/analyze.py diagnostic-cost/observations.jsonl diagnostic-cost/manifest.json
timeout --kill-after=5s 60s python3.12 -I -S -B empty-name/replay.py
```

For the December 4 capture, run `timeout --kill-after=5s 120s python3.12 -I -S -B current-detached-79b3c35/replay.py` from the extracted archive. Its output reproduces `current-detached-79b3c35/results.json` from the 512 ordered rows. `bindings.json` identifies the measured executables and supervision records. For a new measurement, the same folder contains the exact guard image (`guard.bin`) and the controller change (`runner.patch`) against `tests/campaign/runner.py` at `a26ddbf`. Verify the patched runner hash on the LF source bytes. Python 3.12.3 on ARM64 Linux and Python 3.12.15 on ARM64 macOS independently reproduced the saved results byte for byte.

Compare the first three outputs with `independent/detached-summary.json`, `independent/no-window-summary.json` and `independent/order.json`. The historical DETACHED summaries are `detached/summary.json` and `detached/same-clock.json`. The sixth command prints the original order, CPU and wide-tree tables. The seventh reproduces `diagnostic-cost/summary.json` on Windows, Linux and macOS. The eighth checks all 576 empty-name and valid-control observations and reproduces `empty-name/summary.json`. On Linux with Python 3.12.3 and macOS with Python 3.12.15, the first six commands reproduced their seven saved JSON outputs. On both systems the original 1,940 slots and 54 pricing rows also yielded the same eight fast-workload medians and p95s. These are numerical replays of the Windows observations. The historical root manifest and `independent/manifest.json` identify the data and source for their respective captures.

## Windows capture, 29 November 2026

The [full exploratory capture and runnable inputs](windows-20261129-c49a8d2/README.md) include every one of the 1,940 slots and 54 pricing observations. The guard met all 420 measured expectations; the fast NO_WINDOW comparison and CPU-cost checks still leave acceptance unmet. The 41 standing report findings include competitor failures and measurement qualifications, not 41 guard failures. Exact retained subject, fixture and controller binaries accompany numerical observations and source identities. This is a complete capture with an incomplete campaign verdict, not a certificate.

A separate [descriptor-cleanup source control](../evidence/windows-successful-descriptor-free-factor-20261129-summary.json) completed 64 exposures on this PC. The added cleanup did not show a consistent slowdown across run orders. This narrow historical control leaves current production cleanup intact and establishes neither equivalence nor performance acceptance. A separate [version-resource link control](../evidence/windows-version-link-total-factor-20261129-summary.json) also completed 64 exposures with opposing launch-order results; it established no consistent link penalty, and production retains its metadata.

The [SysPrims 0.5.1 input packet](competitors-002/sysprims-0.5.1/README.md) contains the identity of the current upstream executable, vendor licenses and four passed input checks. It is prepared for a fresh comparison; the captures above retain their original 0.2.4 arm.

## Windows capture, 6 November 2026

The campaign recorded all 1,940 planned slots in 56 minutes 53 seconds. The seeded order, 1,680 measured rows, and 1,940 successful slot Job drain receipts verified. The harness reported an incomplete certification with 44 standing losses. The startup comparison was unevaluated under its full eligibility rules, and resource and scaling gates failed. Manual usability remained unevaluated. Host CPU before launch was 22.7–27.8%, so this capture does not establish a quiet-host speed record.

The guard's measured fast-path medians were 65.0 ms in `NO_WINDOW` and 74.3 ms in `DETACHED`. ProcessKit measured 86.9 ms and 546.4 ms, and nuewframe measured 69.9 ms and 507.3 ms. These are whole-slot medians under the observed host conditions. SysPrims' default stderr did not match the relay workload. The historical checker accepted all 204 measured guard timeout and scaling slots and flagged all 204 corresponding Nuewframe slots before draining the Jobs. Its PID checks could not independently identify the original process generations.

The archive contains the original report, all observations and ProcessKit event logs, the audit and host telemetry, the exact configuration, and both earlier stopped attempts. The capture process exited 1 after finalizing the package because its redirected Windows console could not encode a report character. A later display-only fix replayed the report under that code page without modifying the package. The archive index binds each file by SHA-256. [Download the evidence — raw archive withdrawn](../evidence/README.md#withdrawn-private-evidence)

Archive SHA-256 `ef653c4fb2921adc9e466f767225ba257b26e0b9adecf354b8000f30ccf751bd`.

An offline replay corrected 32 survivor labels to name the scale path, case kind, and variant. All 44 standing losses, the incomplete verdict, and every other report line matched the baseline replay. The original capture and reports remain in the archive above. [Replayed reports and regression receipts — raw archive withdrawn](../evidence/README.md#withdrawn-private-evidence)

Archive SHA-256 `03d40c2964ee48306489117daaab66b0b43a25f2b9879b0888d045086fc8f7ea`.

The archived SysPrims arm recorded 180 measured and 18 warmup fast slots. All 198 exited 0 and matched stdout. Every slot recorded 334 stderr bytes and failed the expected-stderr check. The invocations used the default CLI log settings. The published v0.2.4 source defaults to INFO-level stderr tracing and emits messages on successful runs, consistent with the captured mismatch. The freeze rule requires a successful fast-path median for each rival, so SysPrims left the startup comparison unevaluated in both contexts. Host quietness is a separate admission requirement. [SysPrims log defaults](https://github.com/3leaps/sysprims/blob/v0.2.4/crates/sysprims-cli/src/main.rs#L77-L85) · [SysPrims stderr writer](https://github.com/3leaps/sysprims/blob/v0.2.4/crates/sysprims-cli/src/main.rs#L691-L715)

### SysPrims output qualification

Two independent Sol reviewers approved the same bounded eight-slot Windows diagnostic. The pinned SysPrims v0.2.4 default produced 334 stderr bytes and failed the relay's byte oracle in both console contexts. The explicit top-level --log-level=warn option preserved the exact 18-byte stdout and 13-byte stderr in both contexts. All four kill controls returned 124 with no observed marked descendant and natural Job drainage. Default kill logging retained the INFO reliability diagnostic, which the WARN control filtered.

The result qualifies the tested WARN fast-path output. It supplies no comparative timing or protection-equivalence verdict. A fresh campaign can review WARN for fast-path relay slots while retaining default logging for kill, scaling, and malformed slots. The original campaign keeps its recorded verdict. The archive includes both approvals, the original and revised diagnostic designs, all raw streams and Job receipts, and a replay that reproduced the same result from a fresh extraction. [Correctness evidence and replay — raw archive withdrawn](../evidence/README.md#withdrawn-private-evidence)

### CPU counter sensitivity

All 1,940 stored arm-process CPU readings fell on a 15.625 ms grid. The original comparator reproduced 30 failing workload comparisons and 77 failing ranks. Adding 15.625 ms to each rival CPU reading left nine comparisons and 14 ranks failing. Adding 31.25 ms instead left four comparisons and eight ranks failing. The remaining comparisons were the empty-command and over-long-argument cases against nuewframe and SysPrims.

These post-hoc arithmetic allowances favor the guard. The strict verdict uses the original readings, and the grid supplies no measurement error bound. [Exact analysis, affected cases, and replay script](../evidence/windows-cpu-accounting-audit-20261106.zip) · [Windows CPU counter documentation](https://learn.microsoft.com/en-us/windows/win32/api/processthreadsapi/nf-processthreadsapi-getprocesstimes)

### CPU counter calibration

Independent replays on Linux ARM64 and native macOS ARM64 reproduced the Windows CPU audit byte-for-byte after line-ending normalization.

The first bounded Windows calibration refused an elapsed pulse that exceeded its preregistered limit. A separate fixed-work calibration then compared two idle controls with 8,192 and 32,768 iterations. Raw process cycles distinguished the work levels in all 12 measured quartets. `GetProcessTimes` passed zero of the same 12. The result is specific to the synthetic workload and observed host. Cycles remain in raw units, and the original campaign verdict retains its original CPU-time readings. [Both calibration receipts and the cross-platform replay — raw archive withdrawn](../evidence/README.md#withdrawn-private-evidence) · [Process cycle counter](https://learn.microsoft.com/en-us/windows/win32/api/realtimeapiset/nf-realtimeapiset-queryprocesscycletime)

Archive SHA-256 `0e6dae0c86b1e37ada4d5598d094d926382c236441f85a591a24b7242d808a17`.

## Windows comparison with repaired Wake, 6 November 2026

The observed-load x64 MSVC run compared consolidated commit 8bf828a with Windows-repaired Wake commit 9c6f0df. The matched builds used the same release profile and toolchain. Two independent reviewers approved the exact manifest. The run completed 2,967 slots, including 2,880 measured trials, 72 warmups, and 15 controls.

| Manual startup | Median | 90th percentile |
| --- | ---: | ---: |
| Consolidated guard | 84.2891 ms | 107.1302 ms |
| Repaired Wake | 84.2844 ms | 99.2223 ms |
| Bare fixture | 54.4989 ms | 64.9063 ms |

The consolidated guard was slower on one of the 16 prespecified contrasts. The manual-startup 90th percentile was **7.9079 ms slower**, with a primary interval of **[2.6032, 17.0082] ms**. The estimate was positive in both chronological halves and all six launch orders. The other 15 contrasts were unresolved. The nominal intervals assume stationary weak dependence across chronological blocks. The separate quiet-host campaign and the speed acceptance requirement remain open.

The archive contains all raw slots and terminal receipts, the failed zero-row attempt, the matched-build inputs and Windows-repaired Wake source, and the exact analysis. A fresh extraction reproduced all 16 contrasts and the original analysis file byte for byte. [Replay the numerical results](../evidence/windows-reference-20261106/README.md) | [Raw evidence availability](../evidence/README.md#withdrawn-private-evidence)

Archive SHA-256 56d7e8282ce249dc5bfc3ab984ea03e97d99b463bb85e96db1684a7992f47038.

## Windows startup phase diagnostic, 6 November 2026

All 324 trials completed under the separately reviewed phase protocol. The original fixture produced a +2.6335 ms manual-startup p90 contrast, below the preregistered +3.9079 to +11.9079 ms anchor range. Its second-half contrast was −2.6100 ms. Five per-arm p90 comparisons between fixture conditions also exceeded the 2 ms threshold. Seven of 19 calibration checks failed, leaving phase localization inconclusive.

The earlier +7.9079 ms contrast remains the result of the larger directional comparison. The archive preserves the preregistration, all phase trials, the initial zero-row admission refusal caused by a missing protocol hash, and the replay. A fresh extraction reproduced the exact analysis bytes using matching local Python and PowerShell executables. [Phase diagnostic evidence and replay — raw archive withdrawn](../evidence/README.md#withdrawn-private-evidence)

Archive SHA-256 f13a78229c9b66c963dca3748c32fdbd813a6dfcbd95eb0e1c5bf37973c802a0.

## Windows Job event feasibility

A private completion port delivered fixture PIDs from an otherwise empty Job. The observer opened each process, verified its image and Job membership while live, and read the terminal timestamps from the same held handle. Both the synthetic testkit lane and the nested launcher lane passed all 28 cases. Each lane included 24 immediate exits and four 50 ms waits. Every Job drained, and a synthetic packet naming an outsider was refused.

Job completion messages can be lost. Any future phase experiment must account for missing observations and calibrate the observer against the uninstrumented workload. This proof covers fixture observation only. [Raw feasibility evidence — raw archive withdrawn](../evidence/README.md#withdrawn-private-evidence) · [Microsoft Job notification documentation](https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_associate_completion_port)

## Windows standalone manual-startup replication

The standalone run retained the original manual-startup order within 40 blocks, all 72 warmups, and all 15 controls. It completed 807 slots, including 240 measured triplets. The binaries, original fixture, native timing bracket, and guard settings matched the earlier comparison. The measured sequence omitted the intervening AUTO and wait workloads.

| Manual startup | Median | 90th percentile |
| --- | ---: | ---: |
| Consolidated guard | 37.9071 ms | 52.1849 ms |
| Repaired Wake | 37.0708 ms | 49.3178 ms |
| Bare fixture | 23.7398 ms | 30.1599 ms |

The p90 contrast was +2.8671 ms with a primary interval of [−5.5511, +8.1285] ms. Both halves were positive and one launch order was negative. The standalone contrast was unresolved and failed the preregistered calibration gate for phase work. The previous mixed-workload result and the quiet-host issue retain their separate scopes. A fresh archive extraction reproduced the exact analysis bytes. [Raw replication and offline replay — raw archive withdrawn](../evidence/README.md#withdrawn-private-evidence)

Archive SHA-256 d6427f0343c829dff858cf850fee22b86cf8352e3047c7946c79ea8f2b33cf4c.

## Windows valid-launch resolver diagnostic

The proposed empty-executable fix rejected a malformed command that otherwise reached Windows executable-image validation. The controlled regression passed on the candidate and failed on its matched baseline. The timing diagnostic separately exercised valid launches from the baseline, candidate, and exact Windows-repaired Wake build on this laptop under observed load.

Two independent Sol reviewers approved the same frozen manifest. All 12 controls and 288 measured launches completed, with exact exit and stream checks and natural slot Job drainage. The primary and backup guards both returned zero. No recorded process instance remained in the wrapper's post-run check. A fresh archive extraction reproduced the analysis byte for byte.

| Windows context | Fixture argument | Paired median candidate minus baseline | Paired median candidate minus repaired Wake |
| --- | --- | ---: | ---: |
| NO_WINDOW | Absolute path | -7.557 ms | +2.367 ms |
| NO_WINDOW | Bare name | +3.183 ms | +7.017 ms |
| DETACHED | Absolute path | +2.487 ms | +6.798 ms |
| DETACHED | Bare name | -3.999 ms | +3.884 ms |

The median paired lookup-form contrast was +4.721 ms in NO_WINDOW and -0.171 ms in DETACHED. Those contrasts describe end-to-end elapsed time. The candidate's observed paired medians were above Wake's in each cell. Its changes relative to the matched baseline had mixed signs, and these data do not isolate a consistent resolver cost. That candidate was left unmerged. The separate speed acceptance requirement remains open.

The archive contains the protocol, source and executable identities, candidate patch, prior regression evidence, all raw slots and cleanup receipts, the approval and bounded invocation, and the replay. Archive SHA-256 is e7bdc5ff85068e8ed03176628db5a4ad60014cbc9973577b1891f381404c1293. [Diagnostic evidence and replay — raw archive withdrawn](../evidence/README.md#withdrawn-private-evidence)


Independent offline replays of all 300 Windows launch records ran on Linux ARM64 and macOS ARM64. Each reproduced the Windows analysis byte for byte after line-ending normalization. Independent post-run checks found no replay scratch directories, macOS replay process group, or Linux replay scope. [Native replay and cleanup evidence — raw archive withdrawn](../evidence/README.md#withdrawn-private-evidence)

The earlier directional comparison built both images with rust-lld.exe. The resolver baseline and candidate used Microsoft link.exe 14.51.36260.0, while repaired Wake retained its exact directional image. The baseline and candidate therefore share a build recipe, and their comparisons against Wake include a linker difference. The archived image audit also records a larger consolidated text section and one additional direct DLL import. No phase timing was measured by the audit. [Build records and PE replay — raw archive withdrawn](../evidence/README.md#withdrawn-private-evidence)

## Quiet-host telemetry qualification

A one-minute Windows x64 observation recorded 12 five-second windows with median CPU at 2.25%, maximum CPU at 7.85%, and more than 6.7 GiB of available physical memory throughout. Those windows met the draft preflight thresholds. This establishes the observed minute's conditions. Each full campaign needs its own admission and postflight.

A native nested-Job calibration matched the enclosing Job's CPU deltas to the sum of two exact process-handle readings over three windows. Both processes were active in the first two windows and had exited by the third. The Job drained naturally. A separate settled fixture and five offline controls also passed. The archive retains the initial clock-binding failure. These checks launched zero benchmark slots. The estimate bounds the bracketed counter readings, with quantization and accounting lag limiting its interpretation as physical CPU activity.

The archive binds the draft source and binary inputs. A full run still requires a reviewed launcher with continuous phase coverage, process and power checks, and approval on the same frozen manifest. [Sampler, staged input identities and raw receipts — raw archive withdrawn](../evidence/README.md#withdrawn-private-evidence)

Archive SHA-256 de38e7ba32962d6850060c57d54865e1fcd33019d112b02631370140ccd66a11.

### Sealed launcher qualification

The candidate launcher binds the source and binary inventory, effective environment digest, run ID, configuration, seeded order, raw host samples, process inventory, and complete campaign package. Its offline audit accepted a current-format replay of all 1,940 historical observations, retained the 44 standing losses, bound 473 files, and passed seven refusal controls. It requires the ProcessKit event files named by each slot and explicitly records the parser refusals that produce no event. It does not equate a completed package with a passing campaign.

Six additional native windows compared enclosing Job CPU deltas with the exact retained process handles when nested fixture children exited before and after a sampling boundary. All differences were zero. The final median and coverage use only scheduled complete five-second windows. Terminal intervals still undergo contamination checks. Twelve synthetic tests passed, including an idle-tail case that had changed a failing median into a passing one in the earlier draft.

Both independent Sol reviewers approved exact revision 007 with no unresolved implementation objections, conditional on a successful natural lifecycle control before the full campaign. Three revision-007 lifecycle attempts refused in preflight after observing external Git timeout or Python runtimes. They launched zero benchmark slots. Earlier drafts and their failed checks remain preserved.

The strict census classifies generic external runtime names as competing work. Both reviewers identified that this is broader than evidence of an actual competing test. A refined census would need its own frozen definition and review. The strict quiet-host issue and speed acceptance remain open. [Exact sources, manifest, controls, refusals and replay — raw archive withdrawn](../evidence/README.md#withdrawn-private-evidence)

Archive SHA-256 22297e02b935643b11d4a58fdd01895021f4b3e41edd77541c35fcc30e9c9de6.

### Exploratory laptop protocol 011

One prospective 1,940-slot exploratory capture is preregistered with manifest SHA-256 fa64410ae847be10735cdf5a69ce71acb7213a2d9bbe3b7695c83a8f15df454a. Both independent Sol reviewers approved the same source and bounded command. This protocol retains the numerical CPU, memory, power, clock, observer, timing and cleanup gates. Its scoped image census vetoes identified compilers and pinned benchmark content outside the owned Job. Other inspected runtimes are recorded as unclassified background and their CPU remains in the residual. The archive states the sampled-name and on-disk identity limitations. This scope is exploratory, and the strict quiet-host issue remains open.

The native lifecycle control completed preflight, a 62.4-second sleeper, natural Job drainage, postflight and raw telemetry replay. Its final inventory verifier exposed a reused local creation-time variable. The corrected verifier accepts the immutable native receipts and rejects forged identities. All 26 synthetic and saved-receipt checks passed. The collector, sampler, gates and raw replay were unchanged by that correction.

The preregistration archive preserves the reviewed source, exact current binaries, all staged input hashes, native control receipts, earlier refusals, the metadata and timestamp compatibility repairs, and both approvals. The full capture had executed zero benchmark slots when this archive was produced. Its complete package, actual gate values, losses and exclusions require separate publication. A completed exploratory package will not establish final certification or whole-run absence of interference. [Frozen protocol, artifacts and controls — raw archive withdrawn](../evidence/README.md#withdrawn-private-evidence)

Archive SHA-256 f8770781e11b87c2ed592ab8e56ae6487a86c56e9ce11c4de738965bb53cf5a0.

## Owner-verification timing checks

The default suite verifies the placement of the production guard clock on real launches. It tests the price calculation on the same observations, changing only the recorded outer time or removing the measured delay from the priced interval.

The live stability and sensitivity gates compare independent conditions in five interleaved sets of nine pairs. Use a sampler-verified quiet host and retain telemetry and all outcomes. From the suite's `tests/tests` directory, run this command under a finite whole-process-tree deadline.

```text
python -m unittest -v test_campaign_logic.OwnerVerificationTimingTests.run_live_sleeping_launcher_gate test_campaign_logic.OwnerVerificationTimingTests.run_live_inside_delay_gate
```

The live stability gate uses the plain condition's median absolute deviation for both the pair and set components. The sensitivity gate requires a price increase greater than 125 ms and a difference beyond that bound. These two live gates are selected explicitly, outside default suite discovery.


The single approved attempt stopped after 91 of 1,940 recorded slots: all 36 controls and 55 warmups, with zero measured trials. The frozen counter-order gate rejected a sample whose idle and kernel totals each decreased by 156,250 100-nanosecond ticks between immediate reads; derived busy time was unchanged. The containing Job drained from five active processes to zero. A separate native check found all 174 recorded exact process identities absent. The raw package remains provisional and incomplete, and supports no speed conclusion. The archive preserves all records, including six non-ok Nuewframe warmups, without rescoring or discarding them. [Rejected attempt and exact cleanup evidence — raw archive withdrawn](../evidence/README.md#withdrawn-private-evidence)

Attempt archive SHA-256 db31b44814b8e9250b8a4e88174a03da481f00212427695469859b4033421171.

Two independent readers reproduced immediate GetSystemTimes component regressions on this host: native C retained 925 pairs with 84 regressions, and Python retained 940 pairs with 45. Both reached their prescribed 15-second deadline before the fixed 1,024-pair first phase finished. Neither reached the affinity phase, and no retry occurred. Derived busy time never decreased in these traces; the largest component decrements were 4,843,750 and 2,500,000 100-nanosecond ticks. These observations rule out a Python-only decoding explanation but establish neither the kernel cause nor a universal error tolerance. The archive retains every source, raw reading, compiler identity, exit and incomplete-control limitation. [Independent counter diagnostic — raw archive withdrawn](../evidence/README.md#withdrawn-private-evidence)

Diagnostic archive SHA-256 7969fcdca2d147984fe19e90dd672d1583fcaccde5884c0a73d3e059381a36e8.

### Exploratory laptop protocol 012

The replacement prospective capture is frozen under manifest SHA-256 b73713eb726622e167d14b2381c3756a118e37ed7fc0d01fe28b169c1426fd12. The observer takes one system CPU reading between two cumulative Job readings and subtracts only the inner Job difference. Its denominator is the smaller inner capacity from the native awake clock and QPC. It refuses every negative residual, malformed native-width value and inconsistent call bracket. The CPU thresholds remain 10%, 15% and 25% for their original conditions. This estimates observed accounting with conservative call-positioning bounds; it establishes no bound on unknown system-counter error.

All 31 synthetic checks passed. Six native nested-Job windows matched the held-process CPU sums exactly at the recorded reads. The full lifecycle passed preflight, a 62.4-second sleeper, natural drainage, postflight, independent replay and all 40 inventory samples. All nine source hashes remained unchanged. Both Sol reviewers independently recomputed the native arithmetic and approved exactly one full exploratory 1,940-slot attempt after public preregistration, with zero unresolved objections in this scope.

No full 012 attempt had started when this archive was produced. Attempt 011 remains rejected, and the strict quiet-host issue remains open. The package includes exact inputs, binaries, source, the original benchmark specification, tests and raw qualification receipts. Its chronology distinguishes the frozen method’s earlier draft statement from the later manifest and native qualification. [Prospective protocol and qualification — raw archive withdrawn](../evidence/README.md#withdrawn-private-evidence)

Archive SHA-256 45520e84d07098dc814a449772b2583c76051c95b271aaa2ff2627412940e582.

The single approved 012 attempt stopped after 76 of 1,940 records: all 36 controls and 40 warmups, with zero measured trials. The sampled AC line changed from 1 to 0 and the frozen power-state gate rejected the run. Independent replay reproduced all 26 scored windows with no native counter, ordering or clock-bound errors. The last two residual estimates, 18.3020% and 19.6067%, also exceeded the adjacent-window limit; restoring AC alone would not establish a valid run. The containing Job drained from five active processes to zero, and a separate native check found all 113 recorded exact identities absent. The archive preserves the provisional metadata, unfinished slot, four non-ok Nuewframe warmups and all other records. No recorded guard trial was non-ok, and no speed result is claimed. [Rejected attempt and exact cleanup receipts — raw archive withdrawn](../evidence/README.md#withdrawn-private-evidence)

Attempt archive SHA-256 766f52661cd8362d32e15bde3d890c17cdcf56418c99d7718fed6de384c683d7.

### Prospective laptop attempt 013

Attempt013 is frozen under manifest SHA-256 313bf9796153453177636419137275ebd0f5374d71c359138c8001455a6e81ae. Both independent Sol reviewers approved exactly one full exploratory 1,940-slot attempt after public preregistration, with zero unresolved objections. All seven measurement modules are byte-identical to native-qualified012. The driver changes only the run ID and its derived destination; the method records the current chronology and binds the original qualification receipts.

The package links the original 40-sample lifecycle, six held-process edge windows and 31 focused checks by source and raw-file hashes. It preserves the earlier metadata and the resolved chronology objection. The rejected full011 and012 captures remain rejected. Charger confirmation does not replace prospective CPU, power, memory, clock, census and cleanup admission. No full013 attempt had started when this archive was produced, and strict quiet-host completion remains open. [Frozen013 inputs, qualification links and specification — raw archive withdrawn](../evidence/README.md#withdrawn-private-evidence)

Archive SHA-256 77ef0d6eca6835f087b77114c871373684134b6b4464b35a0f3e37e52427722a.

### Rejected attempt 013 and observer diagnosis

The single approved attempt refused its first preflight sample and launched zero benchmark slots. All 33 inspected process rows were permitted, but the complete sample-to-inventory interval took 1,107,467,900 ns against the unchanged 50,000,000 ns budget. The counter read itself took 892,900 ns. The saved generic error combines census-state and timing predicates; independent inspection identifies a timing-budget failure here, not a detected competing process. Available memory was 4,585,127,936 bytes, with AC connected and battery saver off. The archive preserves the exact source, preparations, raw refusal and terminal reason. A separate native check found the recorded exact enclosing-guard identity absent. No campaign worker or measured result existed, and the observer had no saved creation identity for an exact cleanup claim. [Rejected preflight and exact guard check — raw archive withdrawn](../evidence/README.md#withdrawn-private-evidence)

Attempt archive SHA-256 3686ef75656a67fbe7dc27dc4e873d32326440b33112c5a8d471aad48c0206ac.

Three fixed no-workload snapshots instrumented the frozen013 observer pipeline. Their complete brackets were 785.412, 487.709 and 802.415 ms. Repeated image-path metadata and open operations accounted for the largest measured exclusive costs; content hashing took 17.409–36.953 ms. The first two snapshots inspected 22 external candidates covering four distinct file identities. CPU-clock queries and bookkeeping are inside the measured spans, so the recorded 49.257–69.829 ms snapshot-API spans do not establish uninstrumented API latency. The third snapshot's outside pinned guard and transient image-query error remain in the raw evidence. They were absent from the original013 refusal. The failed first profiler source and exit are also retained. No guard source, gate or prior capture was changed, and these diagnostics support no speed or parity conclusion. [Diagnostic sources and raw stage evidence — raw archive withdrawn](../evidence/README.md#withdrawn-private-evidence)

Diagnostic archive SHA-256 f092428723c692770f1977c6e95a9f4b6c1164842a84b7f9bd7f3c46522be413.

One fixed three-snapshot calibration then measured the same frozen013 pipeline with QPC boundary reads and no added per-API CPU-clock queries. Complete brackets were 244.1854, 397.7710 and 334.8737 ms, all over the unchanged 50 ms budget. The native snapshot calls took 21.3224, 25.6743 and 22.7875 ms. Toolhelp alone did not exceed 50 ms in this control, but the remaining pipeline still requires repair. Candidate populations were 37, 38 and 36; the middle snapshot retained one unverified process-open failure. Exit zero records diagnostic completion, not benchmark admission. All nine frozen source hashes were unchanged, and zero slots ran.

The package retains the raw streams and exact corrected source, plus the hash-matching unexecuted pre-review source reconstructed by reverting its two deadline edits. Only the corrected source executed, under 45-second outer and 35-second internal bounds. Different timestamps, populations and instrumentation prevent a paired speed claim against earlier diagnostics or the original refusal. [Calibrated observer evidence — raw archive withdrawn](../evidence/README.md#withdrawn-private-evidence)

Calibration archive SHA-256 e0a812fae07dfc176231c5e4bda54ed152441e41b3eeea6a2f27b226868703cb.

The proposed direct Windows file reader passed ten unit tests and the independent SDK layout check, then failed its single native mutation control. All four pinned images matched the manifest and original013 digests. A same-length edit after the content read was accepted, so qualification exited one; replacement, growth and truncation never ran. Handles returned to baseline167 and the owned fixture was absent. The candidate remains unadopted, with no full-pipeline or speed result.

The record lacks the accepted edit's returned metadata and cannot establish the cause or whether013 shares the limitation. Both readers make final metadata observations before content-handle closure; a preserved correction withdraws an incorrect draft sequencing claim. The archive includes that correction, raw failure, exact code, passed controls, the compiler metadata probe's diagnostic and the unexecuted unsafe-cleanup preparation. No production guard or gate changed. [Failed native qualification — raw archive withdrawn](../evidence/README.md#withdrawn-private-evidence)

Qualification archive SHA-256 989ad9d5d57887db6af8d78ea909d71baf884b7e931dbf5d19c0289a0e8afa8f.

A separate fixed two-file diagnostic retained every metadata query and independent post-close bytes. The013 case refused its edit;014 accepted the pre-edit digest despite changed final bytes and unchanged recorded native and Python metadata. Distinct files, observation times and instrumentation prevent a universal API or timestamp-cause inference. Both helpers stayed unchanged. [Mutation observations — raw archive withdrawn](../evidence/README.md#withdrawn-private-evidence)

Observation archive SHA-256 b9cf0c747815c29f409ced6f7772c8328a5e11d10faf615e4f928ad99e9f9993.

A separate fixed-two-read candidate passed thirteen unit tests, matched four pinned images, and correctly refused the persistent in-place edit between reads with both differing digests recorded. Its next control's `os.replace` failed with WinError5 before demonstrating a replacement. Qualification exited one, and growth/truncation were not reached. This OS refusal does not qualify replacement detection. The unexpected replacement error's partial helper evidence was not emitted by the outer logger; that limitation is preserved. Handles returned to baseline167 and the owned fixture was absent. No full-pipeline timing, 50 ms compliance, atomic immutability or loaded-image identity claim follows. [Two-read candidate and incomplete native qualification — raw archive withdrawn](../evidence/README.md#withdrawn-private-evidence)

Qualification archive SHA-256 e02164c5d081970bf833ecf0fe60ff07a63b6f8ac2057e35d048626a2669e0ef.

Independent follow-up controls qualified growth/truncation against their exact second-read errors and expected bytes. An actual replacement between the first named handle's closure and content open produced the expected full-identity mismatch and was rejected before any hash call. A separate OS diagnostic observed successful closed-target replacement and WinError5 while the shared-read handle was held; this does not establish detection in that blocked window. Every case restored its handle baseline and removed its owned fixture. Earlier failures remain unchanged, and no full-pipeline timing or gate compliance is claimed. [Follow-up native controls — raw archive withdrawn](../evidence/README.md#withdrawn-private-evidence)

Controls archive SHA-256 72d2a97b6fdd6e863f63df93ca174156ed47fb7f94cf22930c6ff5b8c5591a33.

The complete two-read observer pipeline then failed all three unchanged 50 ms checks: 252.5741, 351.2949 and 341.4947 ms. The middle snapshot also retained a transient process-open failure and invalid creation evidence. Diagnostic exit zero did not mean admission: `observer_pipeline_qualified` was false and zero benchmark slots ran. The intrinsic file envelopes totaled 208.903–287.333 ms, while both content passes used 17.463–24.110 ms; the specific open/metadata/Python cost remains unisolated. Diagnostic observer CPU deltas of 234.375 and 328.125 ms include post-cutoff validation and emission and would also exceed the observer ceiling if treated as phase windows. No campaign phase was scored.

All raw data and exact bindings are retained, including the failed first unit import and subsequent seven passing strict-evidence checks. No guard source, gate or prior capture changed. [Failed pipeline qualification — raw archive withdrawn](../evidence/README.md#withdrawn-private-evidence)

Pipeline archive SHA-256 045952810870af384f49a7d9872135a70e63ec358a33b59da54cde860609baaa.

A subsequent four-image diagnostic measured the existing file APIs with QPC-based nanosecond call brackets. The observed Python312 inspection took 11.524 ms, with open/close envelopes totaling 8.7641 ms. All four images matched their pinned digests on both reads and closed their owned handles. These call envelopes include Python/ctypes boundary costs and establish neither an OS/filter cause nor full-census performance. No collector or gate changed. [Exact API-cost source and observations — raw archive withdrawn](../evidence/README.md#withdrawn-private-evidence)

Diagnostic archive SHA-256 73420df6a90917ef7d63e026f8a8bb1662bcfa0af14a64a89d4e64717427a40d.

An independent C control subsequently matched all four pins on both complete reads and all four native signatures. The Python312 target's open/close envelopes also remained relatively costly in that process, totaling 5.5454 ms. This does not support a solely ctypes explanation, establish the OS/filter cause or prove parity with the separately timed Python control. Raw QPC ticks/frequency, native statuses, exact build/source pins and all preparation corrections are preserved. No collector or numerical gate changed. [Independent C diagnostic — raw archive withdrawn](../evidence/README.md#withdrawn-private-evidence)

Diagnostic archive SHA-256 df75877895e00a5271d3ea1e7bcc70289054b95b2cc80a090365fdf44ffd9f9e.

The separate by-name metadata investigation was not adopted. After preserving the refused SDK-path preparation and correcting a malformed parser, syntax, eight path controls and actual SDK-header checks passed. The native probe attempted only Python: identity, volume, core fields and both hashes agreed, but access time changed across observations and the strict mapping control exited one. The other three images were not attempted. The single observed by-name and legacy named-query envelopes did not establish a clear census-speed benefit. All handles closed; deletion/type/reparse equivalence remains unqualified. No collector or gate changed. [Preserved preparations and partial diagnostic — raw archive withdrawn](../evidence/README.md#withdrawn-private-evidence)

Diagnostic archive SHA-256 52c85969003200e5f8c19b44db9e8428c8b8a5a821333afc1a40c2fc7a4769a1.

The prospective grouped census retains all process rows and checks while sharing one file observation for each exact raw image-path string. This is a changed sampling schedule with fewer independent content observations, not proven equivalence to the former per-row schedule. Twenty-seven mocked controls passed; two independent Sol reviewers approved its source. The diagnostic driver replays emitted census and telemetry bytes and requires both original and stricter output-inclusive 50 ms spans. Native controls and the final receipt-sealed plan are still pending, so no native grouped performance or admission result exists. Unexecuted drafts and passed mock attempts are preserved. [Source checkpoint and declared limits — raw archive withdrawn](../evidence/README.md#withdrawn-private-evidence)

Preparation archive SHA-256 24ac9a06a804e7d229fb5eae7a0cdd59a3208d3d133ab3ffad9fdfdc757896d2.

The grouped method then passed six genuine native file/member component controls, with handles 170 to 170 and all fixtures removed. Its one approved three-snapshot observer diagnostic still failed: complete output-inclusive spans were 88.4836/82.8714/62.2483 ms, all above 50 ms. Original sample-to-return spans also failed. All emitted census and telemetry replays were valid, but the two observed windows failed memory, observer CPU or background CPU criteria and lacked full phase coverage. Diagnostic exit zero is not admission; qualification remained false and zero slots ran. Independent raw arithmetic and original observer/guard absence checks passed. No comparative speed conclusion or old-schedule equivalence follows. [Native controls, failed pipeline and measured cost decomposition — raw archive withdrawn](../evidence/README.md#withdrawn-private-evidence)

Archive SHA-256 34fa7babbdba6d5124fd88ea434cc9b4845e64700b9924f92579c794138b24d2.

The subsequent native bulk-enumeration component compiled and passed 27 Python/C controls. One capture validated all 524 returned rows and held controller identities, with handles 165 to 165 and successful module cleanup. Its complete snapshot took 36.9241 ms, including 17.1389 ms after the native call. A separate saved-input byte-decoder experiment preserved identical full output across eight calls, all sixteen adversarial outcomes and eleven tests; descriptive old/new wall times were 10.3–14.8 versus 1.0–3.0 ms. This phase used a Python memory shim, not actual enumeration. Neither experiment establishes full-census admission or guard-versus-competitor speed; zero qualified measured campaign comparisons exist. Exact sources, raw output, drafts and an independent offline audit are public. No guard guarantee/default or numeric gate changed. [Native component and saved-data diagnostic — raw archive withdrawn](../evidence/README.md#withdrawn-private-evidence)

Archive SHA-256 c4dcc4578071029c9da39a02fae4091eb3929b5296e0a30a2aad96f99cf289b6.

The byte decoder then passed one actual native capture of 503 unique rows, with valid held controller anchors and handles restored. Its complete snapshot took 24.3351 ms, including 5.7321 ms after the native call. This capture and the earlier 524-row observation differ in time/population and do not form a paired speed comparison. All reference/tool pins and raw row/cleanup facts passed independent audit. Full census and phase/campaign admission remain unqualified, and zero benchmark slots ran. [Actual native decoder component — raw archive withdrawn](../evidence/README.md#withdrawn-private-evidence)

Archive SHA-256 5bf81a8a64698206faa48b60e7d55c7b21721ad0c25c91baa2f7f06e99a46b12.

**Next:** The [competitors-001 folder](competitors-001/README.md) holds the set itself.

[↑ Back to Contents](#contents)


## Prospective observed-accounting campaign017

This preregisters one attempt of the existing 1,940-slot Windows campaign: 36 controls, 224 warmups and 1,680 measured trials, with seed 20261029. The seven measurement modules, 20 qualified inputs, guard image `8fa4e58b`, SlotJob `94f31bff`, rivals, workloads, console contexts and numerical gates remain unchanged from campaign016. Only the run identity and destination change. The attempt retains the 6,900-second campaign deadline, 6,920-second outer envelope and 6,600-second observation limit. It may start only after this preregistration is pushed, with other test workers stopped throughout capture.

Exact manifest SHA-256: `01ce85eb03ecdd6790378da3aa9f6ee413900acc912459bcc677fa76ca9737f2`. Source snapshot: `f86a918ac26e984954a4d74c74be2795ae74ae6e006e2f6564dc5916bd47b5ae`. Both independent Sol reviewers approved the same manifest with zero unresolved objections: reviewer2 receipt `97bd1b430b8c5db0abceec7ccea48c97482fa99f2daa2acdc6c98633c171a663`; critic receipt `f86158f67caa5722aad88ceb74144a19070553e756b503345ab3a1225d5eb112`.

Earlier campaign015 and campaign016 failures remain preserved; campaign016 recorded no measured trials. This authorizes one fresh attempt, with no automatic retry, overwritten capture, waived gate or rescoring of earlier data. It is an exploratory observed-accounting run. This preregistration establishes no performance result, equivalence, leadership or strict issue #7 completion. Raw machine and transport records remain local under the publication privacy policy; hashes do not substitute for independently accessible evidence.


**Recorded outcome:** The single attempt refused admission before the campaign worker started. Its two initial inventory brackets took 44.4429 ms and 93.4519 ms; the second exceeded the unchanged 50 ms limit. Both inventories contained only permitted classifications, so the refusal does not demonstrate a competing workload. There were zero completed resource windows and zero controls, warmups or measured trials. Windows also reported battery power and 3.6173–3.6418 GiB available RAM; those observations were not separately scored before the inventory veto.

The incomplete capture and all earlier failures remain preserved. Terminal receipt SHA-256: `fd6011b92206bb95a3b5637dc8d869e83916ca1e20eadcabef07ffa88f795338`; telemetry: `26710049c379cce83b853501d8f8f730bae02542e05faac04f30ff555f25c4e9`; inventory: `493cfa5a65dda90ced71ed1d315c13187d4e33ff9aad4eba48b75b753a5a724b`. Both independent reviewers verified this scoped refusal. This attempt establishes no guard failure, competitive comparison, speed ranking, equivalence or issue #7 completion. It is consumed and will not be retried automatically.
