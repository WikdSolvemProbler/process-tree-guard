<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

# evidence

## Contents

- [evidence](#evidence)

This folder holds the recorded evidence of the suite. A test holds each record here to a new run or a new count.

**Belongs here:** The recorded battery record, the summary of the scanner set, the recorded test run, and the preserved `reduced-run` package.

**Does not belong here:** New run results. A new run writes its results in its own run folder.

## Withdrawn private evidence

The [withdrawal index](withdrawn-artifacts.json) lists 90 raw archives removed from the current public tree for publication privacy or because they belong to the removed standalone macOS experiment. Their original bytes and SHA-256 identities are retained locally outside the tracked tree. The raw evidence is unavailable in this public checkout; linked historical summaries do not substitute for independent access to it. This change does not rewrite older Git commits.

The public reduced-run package and competitor manifest replace recorded developer home-directory names with `REDACTED`. Numerical observations, executable hashes and benchmark rules are unchanged. Those files are explicitly redacted publication copies, rather than byte-identical original execution records.

## Windows correctness reruns

The full Windows x64 suite at b774403 recorded 643 passes and four skips. Both earlier full runs are included. They each reported one infrastructure failure after a Python scale fixture reached its deadline before publishing the complete process list. The final run verified the staged binaries before and after testing. [Raw logs and 647 test certificates — raw archive withdrawn](README.md#withdrawn-private-evidence)

Archive SHA-256 b6254fc68a59ac7d53aa6d4a906e1cc3cf34c72c4ef36cad176bc7358998cc55.

## Linux portable correctness

The exact 47d8f47 archive completed the portable suite on Linux ARM64 with 593 passes and 54 skips. The first run reached its guest deadline and recorded a sleeping-launcher test failure before the final traceback. The isolated unchanged test and the full rerun passed. The archive preserves both attempts and independent guest cleanup checks. [Linux correctness evidence — raw archive withdrawn](README.md#withdrawn-private-evidence)

## Owner-pricing timing checks

At `ee885c6`, all five default owner-verification timing tests passed on Windows x64, Linux ARM64, and native macOS ARM64. The class verified actual guard-clock receipts and tested the pricing calculation using the same observations. Both live methods were separately selectable.

The earlier macOS live sleeping-launcher gate failed. All 45 sleep intervals ended before their respective guard clocks opened, but the median prices from the separate conditions differed by 39.2285 ms against a 0.7020 ms bound. The inside-delay sensitivity control passed. The final default tests do not assess stability across separate samples. The live gates retain their original acceptance thresholds and remain available for quiet-host validation. [Raw results and candidate patches](owner-pricing-timing-20261106.zip) · [Live validation method](../benchmark/README.md#owner-verification-timing-checks)

Archive SHA-256 `26a8238f7753fe1ad1034f1b5d803c0c9f16076f87dbed1632397e9d8fff5065`.

## Full correctness after the owner-pricing repair

At `ee885c6`, the full Windows x64 run recorded 643 passes and four skips. The Linux ARM64 guest ran the portable suite and recorded 593 passes and 54 skips. Both counted 647 tests with zero failures and zero errors. The archive includes both sets of certificates, a Windows line-ending preflight refusal, and a Linux transfer interrupted before tests ran. The focused native macOS result is recorded above. [Full correctness evidence — raw archive withdrawn](README.md#withdrawn-private-evidence)

Archive SHA-256 `f733a493ec7a4b8bbc9297b6e635e4832e26682b6d413101dd971634d86b5fb7`.

## Unsupported Linux and macOS build check

Linux ARM64 and macOS ARM64 checked the same `6420738` source with Rust 1.99. Both offline Cargo checks exited 101 with exactly one compiler diagnostic, the intentional backend refusal in `src/sys/mod.rs`. Independent cleanup verified both scratch directories, the Linux user cgroup, and the macOS compiler process group were gone. This is build-refusal evidence. [Native compile and cleanup receipts — raw archive withdrawn](README.md#withdrawn-private-evidence)

Archive SHA-256 `4b6f54d1e650a8066ae3c05468e14e203d6ca47506e42c1b9205f25487553312`.

## Correctness after the survivor-report repair

The first full runs at `88f5a6d` found three Windows and four Linux count-check failures. The corrected test kept the same scale assertions inside an existing test. Windows x64 at `7f4f32e` recorded 643 passes and four skips. Linux ARM64 at `7462953` recorded 593 passes and 54 skips. Both counted 647 cases with zero failures and zero errors. The five targeted native macOS checks also passed. [Full receipts and earlier failed attempts — raw archive withdrawn](README.md#withdrawn-private-evidence)

Archive SHA-256 `29752be7051c6561dca2bb43ba4ffa8a36e35b76d0e57282863c450b3773631e`.

## Correctness after the survivor-probe and census repairs

The journalled Windows x64 run at e5c6159 recorded 643 passes, four skips, and zero failures or errors across 647 cases. It used the e73981a x64 CI images after verifying the Rust and build sources were unchanged. The per-test journal and certificates agree for every case. The earlier e73981a run exposed two stale census assertions, and the first corrected rerun reached its finite deadline during a recorded Windows sleep interval. Their receipts remain available.

Linux ARM64 and macOS ARM64 each passed four targeted tests from b38a598. The first transfer attempts ended before testing, and the smaller retry preserved all relevant tracked source bytes. Independent checks verified cleanup after both remote attempts. [Full Windows and targeted native receipts — raw archive withdrawn](README.md#withdrawn-private-evidence) · [Earlier Windows failures — raw archive withdrawn](README.md#withdrawn-private-evidence)

Archive SHA-256 c2e94681a5e2fb08de685e1339636e9150c1442e363006920a023a95417aa03d.

## SysPrims fast profile review

The optional `tests/campaign-sysprims-fast-warn.json` adds `--log-level=warn` to ordinary SysPrims fast launches. A no-launch census checked all 1,940 planned rows. The shipped configuration reproduced all 1,940 original commands. The optional configuration changed 198 commands by one token and preserved the other 1,742, including kill and malformed commands.

The profile checks the exact recorded argument vector against the configuration bytes whose digest was recorded at load time. A measured SysPrims fast vector that cannot be verified leaves the affected comparison unevaluated. A faster rival can still establish a loss using independently verified timing and output. Twelve guard and rival output mutations reproduced false latency losses on earlier revisions and were held unevaluated on the approved revision. Three archived reports reproduced byte for byte, and both independent Sol reviewers approved the exact patch for code readiness.

This review launched zero benchmark slots. The quiet-host campaign and speed acceptance remain open. [Review scripts, exact sources and receipts — raw archive withdrawn](README.md#withdrawn-private-evidence)

Archive SHA-256 f3601f500f8a0e146ba9afdf00aa45d360ae793b25265d8e7b790597ce4dbc98.

## Correctness after the optional SysPrims profile

At `59cc806`, the Windows x64 suite recorded 643 passes, four skips, and zero failures or errors across 647 cases. The per-test journal matched all 647 certificates. The suite reused verified CI binaries from `e73981a` after confirming that the Rust and build inputs were unchanged. Both changed regression methods also passed from the same `59cc806` source on Linux ARM64 and macOS ARM64. Independent checks found both remote scratch directories and their containment scopes gone. [Full Windows and focused native receipts — raw archive withdrawn](README.md#withdrawn-private-evidence)

Archive SHA-256 7ba2860543706f065009052c0763d0598757ef65bed5e3ea3392a383a8808295.

## Linux cgroup authority qualification

An ordinary-user Linux ARM64 test exercised the authority candidate’s real openat, statx and fstatfs calls. It rejected mismatched inodes, symlinks and incorrect descriptor types, and refused provisioning before creation. The first native attempt exposed incorrect ARM64 open flags. Corrected source passed, and a C program using the guest headers independently matched the selected constants. The canonical installation-path correction passed the same test. The archive preserves the failed attempt, corrected source, successful receipts and independent cleanup checks. That read-only qualification did not exercise positive root-owned provisioning, installation provenance, generic placement or watchdog integration. [Authority source and raw evidence — raw archive withdrawn](README.md#withdrawn-private-evidence)

Archive SHA-256 `87901397e99a762094f561470a468adad142da62994a7c91a134cd99f61dd031`.

## Rejected exploratory laptop attempt 011

The single approved attempt stopped after 91 of 1,940 recorded slots: all 36 controls and 55 warmups, with zero measured trials. The frozen counter-order gate rejected a sample whose idle and kernel totals each decreased by 156,250 100-nanosecond ticks between immediate reads; derived busy time was unchanged. The containing Job drained from five active processes to zero. A separate native check found all 174 recorded exact process identities absent. The raw package remains provisional and incomplete, and supports no speed conclusion. The archive preserves all records, including six non-ok Nuewframe warmups, without rescoring or discarding them. [Rejected attempt and exact cleanup evidence — raw archive withdrawn](README.md#withdrawn-private-evidence)

Attempt archive SHA-256 db31b44814b8e9250b8a4e88174a03da481f00212427695469859b4033421171.

## Independent Windows counter diagnostic

Two independent readers reproduced immediate GetSystemTimes component regressions on this host: native C retained 925 pairs with 84 regressions, and Python retained 940 pairs with 45. Both reached their prescribed 15-second deadline before the fixed 1,024-pair first phase finished. Neither reached the affinity phase, and no retry occurred. Derived busy time never decreased in these traces; the largest component decrements were 4,843,750 and 2,500,000 100-nanosecond ticks. These observations rule out a Python-only decoding explanation but establish neither the kernel cause nor a universal error tolerance. The archive retains every source, raw reading, compiler identity, exit and incomplete-control limitation. [Independent counter diagnostic — raw archive withdrawn](README.md#withdrawn-private-evidence)

Diagnostic archive SHA-256 7969fcdca2d147984fe19e90dd672d1583fcaccde5884c0a73d3e059381a36e8.

## Exploratory laptop protocol 012

The replacement prospective capture is frozen under manifest SHA-256 b73713eb726622e167d14b2381c3756a118e37ed7fc0d01fe28b169c1426fd12. The observer takes one system CPU reading between two cumulative Job readings and subtracts only the inner Job difference. Its denominator is the smaller inner capacity from the native awake clock and QPC. It refuses every negative residual, malformed native-width value and inconsistent call bracket. The CPU thresholds remain 10%, 15% and 25% for their original conditions. This estimates observed accounting with conservative call-positioning bounds; it establishes no bound on unknown system-counter error.

All 31 synthetic checks passed. Six native nested-Job windows matched the held-process CPU sums exactly at the recorded reads. The full lifecycle passed preflight, a 62.4-second sleeper, natural drainage, postflight, independent replay and all 40 inventory samples. All nine source hashes remained unchanged. Both Sol reviewers independently recomputed the native arithmetic and approved exactly one full exploratory 1,940-slot attempt after public preregistration, with zero unresolved objections in this scope.

No full 012 attempt had started when this archive was produced. Attempt 011 remains rejected, and the strict quiet-host issue remains open. The package includes exact inputs, binaries, source, the original benchmark specification, tests and raw qualification receipts. Its chronology distinguishes the frozen method’s earlier draft statement from the later manifest and native qualification. [Prospective protocol and qualification — raw archive withdrawn](README.md#withdrawn-private-evidence)

Archive SHA-256 45520e84d07098dc814a449772b2583c76051c95b271aaa2ff2627412940e582.

## Rejected exploratory laptop attempt 012

The single approved 012 attempt stopped after 76 of 1,940 records: all 36 controls and 40 warmups, with zero measured trials. The sampled AC line changed from 1 to 0 and the frozen power-state gate rejected the run. Independent replay reproduced all 26 scored windows with no native counter, ordering or clock-bound errors. The last two residual estimates, 18.3020% and 19.6067%, also exceeded the adjacent-window limit; restoring AC alone would not establish a valid run. The containing Job drained from five active processes to zero, and a separate native check found all 113 recorded exact identities absent. The archive preserves the provisional metadata, unfinished slot, four non-ok Nuewframe warmups and all other records. No recorded guard trial was non-ok, and no speed result is claimed. [Rejected attempt and exact cleanup receipts — raw archive withdrawn](README.md#withdrawn-private-evidence)

Attempt archive SHA-256 766f52661cd8362d32e15bde3d890c17cdcf56418c99d7718fed6de384c683d7.

## Native Linux empty-domain settlement

On the Linux ARM64 VM, a hash-verified root-owned binary exercised the actual factory and bounded settlement API. The sequential fixture exclusively created its fixed test root, provisioned one empty leaf, wrote through the retained kill descriptor, verified emptiness, revalidated the original identities and removed the exact leaf and root. Both finite system services reported success. Independent checks found the fixed root, private root scratch, service cgroups and selected workers absent. The ordinary handoff was archived before removal under its original UID. The fixture executed no workload and recorded zero poll wakeups, so populated polling, child reaping, watchdog behavior and full one-shot activation remain unqualified. [Source, native receipts and cleanup — raw archive withdrawn](README.md#withdrawn-private-evidence)

Archive SHA-256 609e1812f40f0387680f2e8e7686ddb8f1262469e47581cf752dffb0d4a69b35.

## Linux termination-first settlement repair

The next prototype requests termination through its original held kill descriptor before clock reads, cleanup-timer setup or pathname revalidation. The shared driver owns the actual controls and returns that custody plus the write outcome on every returned error. Failed or short writes do not enter wait setup. Removal still requires the bounded timer, validated original identities, observed emptiness, exact unlink and absence confirmation. The timestamp explicitly records an observation after the kill write returns.

One ordinary-user Linux ARM64 attempt compiled the full module graph with warnings denied and passed all four selected controls. Three check the driver's order and outcomes; the fourth performed a real held write to its own ordinary file, then required the real expired-deadline path to refuse while retaining the file descriptor. It did not open or write a cgroup, execute a payload or run the ignored root fixture. Independent checks found the original scope, cgroup path and recorded worker PIDs absent. All 26 remote artifacts were downloaded and hash-verified before exact identity-checked removal of the private scratch.

This qualification does not establish populated drainage, native cgroup error recovery, reaping or watchdog behavior. A native write can block; independent watchdog custody remains required before production activation. Typed arming failures and consuming terminal settlement are still open, and the Linux backend remains disabled. The prior empty-domain proof and all earlier source are preserved. [Repaired source, native controls and cleanup — raw archive withdrawn](README.md#withdrawn-private-evidence)

Archive SHA-256 eda65f3210dbdc12a72b9e0f9ec4ca76ab10f94aaf348b674e446d9075e5df12.

## Typed Linux arming-failure custody

The next adapter returns actual factory failures or verified controls and direct watchdog ownership instead of erasing arming failures into strings. Activation errors retain the original prepared run and its owner handle and absolute timer. Direct child records carry both PID and pidfd. One ordinary Linux ARM64 attempt compiled the full graph into ordinary and test objects with warnings denied. Neither object was linked or executed; no activation, test harness, root operation or payload ran.

All 24 remote artifacts were downloaded and verified before exact ordinary-user cleanup. Independent checks found the original scope, cgroup path and recorded compiler/controller PIDs absent. This is compiler evidence for the ownership API, not proof of native arming-error behavior, mandatory settlement on drop or a complete backend. Consuming terminal settlement and native watchdog/reaping integration remain open. [Source, relocatable objects and cleanup — raw archive withdrawn](README.md#withdrawn-private-evidence)

Archive SHA-256 c19869448c84258d15f47ebef214e38c6b57d1d1817d23e89f55eaad3d65a155.

## Linux owning drain/removal split

The next component retains the actual controls, same armed cleanup deadline and receipts after successful drainage. Final removal is separate and consuming, preserves partial removal state on failure and creates no replacement timer. A private unsafe caller contract requires completed native reaping and prevention of further placement; no reaper or runtime controller is implied. The old combined shortcut exists only in the empty test fixture.

One ordinary Linux ARM64 attempt compiled the complete graph into ordinary and test objects with warnings denied. Neither object was linked or executed. All 24 remote files were preserved and verified before exact ordinary-user cleanup; independent checks found the original scope, cgroup path and recorded compiler/controller PIDs absent. This establishes compiler acceptance of the owning phases, not populated drainage, post-arm runtime recovery, child reaping or a production backend. [Sources, objects and cleanup — raw archive withdrawn](README.md#withdrawn-private-evidence)

Archive SHA-256 9f7532dc455e73b8b82d0f7e73fcbbea0c5b4788613d9286f4a39e48ac7051f1.

## Prospective laptop attempt 013

Attempt013 is frozen under manifest SHA-256 313bf9796153453177636419137275ebd0f5374d71c359138c8001455a6e81ae. Both independent Sol reviewers approved exactly one full exploratory 1,940-slot attempt after public preregistration, with zero unresolved objections. All seven measurement modules are byte-identical to native-qualified012. The driver changes only the run ID and its derived destination; the method records the current chronology and binds the original qualification receipts.

The package links the original 40-sample lifecycle, six held-process edge windows and 31 focused checks by source and raw-file hashes. It preserves the earlier metadata and the resolved chronology objection. The rejected full011 and012 captures remain rejected. Charger confirmation does not replace prospective CPU, power, memory, clock, census and cleanup admission. No full013 attempt had started when this archive was produced, and strict quiet-host completion remains open. [Frozen013 inputs, qualification links and specification — raw archive withdrawn](README.md#withdrawn-private-evidence)

Archive SHA-256 77ef0d6eca6835f087b77114c871373684134b6b4464b35a0f3e37e52427722a.

## Rejected exploratory laptop attempt 013

The single approved attempt refused its first preflight sample and launched zero benchmark slots. All 33 inspected process rows were permitted, but the complete sample-to-inventory interval took 1,107,467,900 ns against the unchanged 50,000,000 ns budget. The counter read itself took 892,900 ns. The saved generic error combines census-state and timing predicates; independent inspection identifies a timing-budget failure here, not a detected competing process. Available memory was 4,585,127,936 bytes, with AC connected and battery saver off. The archive preserves the exact source, manifest, preparations, raw refusal and original terminal reason. A separate native check found the recorded exact enclosing-guard identity absent. The observer had no saved creation identity, so no exact-identity cleanup claim is made for it. There was no campaign worker, slot journal or measured result. [Rejected preflight and exact guard check — raw archive withdrawn](README.md#withdrawn-private-evidence)

Attempt archive SHA-256 3686ef75656a67fbe7dc27dc4e873d32326440b33112c5a8d471aad48c0206ac.

## Observer inventory cost diagnostic

Three fixed no-workload snapshots instrumented the frozen013 observer pipeline. Their complete brackets were 785.412, 487.709 and 802.415 ms. Repeated image-path metadata and open operations accounted for the largest measured exclusive costs; content hashing took 17.409–36.953 ms. The first two snapshots inspected 22 external candidates covering four distinct file identities. The profiler adds CPU-clock queries and bookkeeping inside the spans, so its 49.257–69.829 ms snapshot-API spans do not isolate uninstrumented API latency. These observations cannot reconstruct the stage costs of the original refusal or establish that any proposed optimization meets the 50 ms gate.

The third snapshot retained an outside pinned guard and a transient image-query error. These diagnostic classifications do not explain the original013 capture, whose rows were all permitted. The first generated profiler failed before sampling; its source, error and exit are preserved alongside the corrected source, all three snapshots, raw telemetry, analysis and unchanged frozen inputs. No production guard source, benchmark gate or failed capture was changed. [Diagnostic sources and raw stage evidence — raw archive withdrawn](README.md#withdrawn-private-evidence)

Diagnostic archive SHA-256 f092428723c692770f1977c6e95a9f4b6c1164842a84b7f9bd7f3c46522be413.

## Low-overhead observer calibration

One fixed three-snapshot control measured the same frozen013 pipeline with QPC boundary reads and no added per-API CPU-clock queries. Complete brackets were 244.1854, 397.7710 and 334.8737 ms; all exceeded the unchanged 50 ms budget. The native snapshot calls took 21.3224, 25.6743 and 22.7875 ms. These observations show that Toolhelp alone did not exceed 50 ms in this control, while the remaining pipeline still requires repair. The populations were 37, 38 and 36 inspected candidates; the middle snapshot retained one unverified process-open failure. Exit zero records diagnostic completion, not benchmark admission.

The archive preserves the corrected source, raw streams, three observations, unchanged frozen inputs, 45-second whole-tree bound and 35-second internal budget. It also preserves the hash-matching unexecuted pre-review source, reconstructed by reverting the two reviewed deadline checks; only the corrected source ran. Different times, populations and instrumentation prevent a paired speed comparison with the earlier diagnostic or original refusal. No benchmark slots ran and no guard source or gate changed. [Calibrated observer source and raw evidence — raw archive withdrawn](README.md#withdrawn-private-evidence)

Calibration archive SHA-256 e0a812fae07dfc176231c5e4bda54ed152441e41b3eeea6a2f27b226868703cb.

## Failed native image-reader qualification

A candidate replaces Python file-metadata calls with direct Windows queries while retaining independent per-row inspection, full 128-bit file identity, four named/held signatures and read-only access that shares reads, writes and deletes. Ten unit tests passed, and an executable compiled against the installed Windows SDK confirmed the structure sizes and offsets. The compiler metadata probe's missing-source diagnostic is retained alongside the successful actual build.

The single native control matched four pinned image digests against both the manifest and frozen013 reader. It then accepted a same-length edit made after its content read and correctly failed qualification with exit one. Replacement, growth and truncation controls did not run. The process handle count returned to its baseline of 167, and the owned fixture was absent. The candidate has not been adopted into a full pipeline, and no speed result exists.

The failed control did not retain the accepted edit's returned metadata or digest, so it does not establish the cause or a regression relative to013. An early derived receipt incorrectly placed013's final metadata query after content-handle closure. A separate correction preserves and withdraws that claim: both readers query final metadata inside the open-handle context. The archive retains the failed source, raw streams, correction, unexecuted unsafe-cleanup draft and corrected ownership tests. No production guard source or gate changed. [Component source, passed controls and failed native qualification — raw archive withdrawn](README.md#withdrawn-private-evidence)

Qualification archive SHA-256 989ad9d5d57887db6af8d78ea909d71baf884b7e931dbf5d19c0289a0e8afa8f.

A separate fixed two-file diagnostic retained every metadata query, returned digest and independent post-close content read. The013 case rejected its edit; the014 case accepted the pre-edit digest even though the final bytes differed and its recorded native and Python metadata remained unchanged. The files and observation times differed, and instrumentation affected timing. These two outcomes establish neither a universal API difference nor the timestamp mechanism. Both helpers stayed unchanged. [Matched mutation observations — raw archive withdrawn](README.md#withdrawn-private-evidence)

Observation archive SHA-256 b9cf0c747815c29f409ced6f7772c8328a5e11d10faf615e4f928ad99e9f9993.

## Two-read image verification: qualification incomplete

A separate candidate always reads the same held file twice, with a checked 64-bit seek to zero between the complete size-bounded reads. It requires both digests to agree and preserves all prior metadata and process checks. Thirteen unit tests passed. The native control matched four pinned images and correctly refused the persistent in-place edit between passes, retaining both differing digests and refusal evidence.

The next control's `os.replace` operation returned PermissionError/WinError5 before a pathname replacement was demonstrated. The control exited one; growth and truncation were not reached. This OS refusal does not prove replacement detection, and its cause is unresolved. The outer error logger omitted the unexpected error's attached partial evidence; that missing evidence is explicitly recorded. Handles returned to baseline167 and the owned fixture was absent. The original failed reader and all records remain unchanged. Two-read consistency is not atomic immutability or loaded-image authentication, and neither full-pipeline timing nor the 50 ms gate has been qualified. [Two-read source, passed in-place control and incomplete native qualification — raw archive withdrawn](README.md#withdrawn-private-evidence)

Qualification archive SHA-256 e02164c5d081970bf833ecf0fe60ff07a63b6f8ac2057e35d048626a2669e0ef.

Independent follow-up controls successfully grew and truncated their own files and required the exact second-read extent errors, expected final bytes and sizes, and correct first-pass evidence. A separate case successfully replaced the named file after the initial named handle closed and before content open. Full 128-bit identities showed the new held file matched the replacement, and the helper rejected the exact binding mismatch before any hash call. Every case restored its handle baseline and removed its owned fixture.

The separate OS diagnostic confirmed that ordinary replacement succeeded with a closed target but returned WinError5 with the shared-read handle held. That observation does not explain the OS mechanism or qualify detection in the blocked window. The earlier incomplete qualification remains incomplete in its original record. No helper, gate or sharing policy changed, and no full pipeline ran. [Follow-up controls and complete raw evidence — raw archive withdrawn](README.md#withdrawn-private-evidence)

Controls archive SHA-256 72d2a97b6fdd6e863f63df93ca174156ed47fb7f94cf22930c6ff5b8c5591a33.

## Failed native-reader pipeline qualification

The fixed two-read collector was tested in the complete observer pipeline for three snapshots spaced five seconds apart. All three exceeded the unchanged 50 ms budget: 252.5741, 351.2949 and 341.4947 ms. The middle snapshot also retained a transient process-open failure and invalid creation evidence; the other two passed independent file-evidence validation. The process completed with exit zero while `observer_pipeline_qualified` remained false. Zero benchmark slots ran, and no retry occurred.

The native snapshot calls took 21.0799–27.1834 ms. Intrinsic file-inspection envelopes totaled 208.903–287.333 ms, with both content passes accounting for 17.463–24.110 ms. The remaining envelope combines open/metadata calls, Python work and buffer handling; it does not identify a specific API cause. Raw observer CPU deltas were 234.375 and 328.125 ms over roughly five-second intervals on 16 logical processors. These diagnostic intervals include independent validation and emission outside the inventory cutoff. They would exceed the standing 0.1% observer ceiling if scored as phase windows, but are not executed campaign-phase verdicts.

The archive retains exact source/tool bindings, raw counters, census evidence, offline decomposition and preparation history. The first unit attempt failed on a missing policy import; corrected source also rejects zero creation times, directory inconsistencies and policy conflicts, and all seven focused checks then passed. No guard source or numerical gate changed, and the pipeline remains unqualified. [Complete failed diagnostic and controls — raw archive withdrawn](README.md#withdrawn-private-evidence)

Pipeline archive SHA-256 045952810870af384f49a7d9872135a70e63ec358a33b59da54cde860609baaa.

## Native file API cost diagnostic

One fixed four-image diagnostic placed only `perf_counter_ns` brackets around the existing native calls, preserving arguments, sharing and read checks. Both reads matched every pinned digest, all owned handles closed and all bound sources stayed unchanged. The Python312 image inspection took 11.524 ms: three open-call envelopes totaled 6.1374 ms and three closes 2.6267 ms. Its metadata-query envelopes totaled 1.5434 ms, reads 0.4589 ms and seek 0.003 ms; the remaining 0.7546 ms included wrapper, hashing and unattributed work. The other three complete image inspections took 2.976, 9.4611 and 1.3173 ms.

This localizes the large observed Python-path cost to open/close call envelopes, which still include the Python/ctypes boundary. It does not establish an OS/filter cause or a universal path cost. The control inspected each image once, not a full census; projecting its cost across rows would not be a measured pipeline result. The source, raw API returns and errors, exact argument classes and closure checks are retained. A publication-metadata correction explicitly notes that this Python control recorded nanosecond intervals but no raw QPC frequency. No collector source or gate changed. [API-level diagnostic — raw archive withdrawn](README.md#withdrawn-private-evidence)

Diagnostic archive SHA-256 73420df6a90917ef7d63e026f8a8bb1662bcfa0af14a64a89d4e64717427a40d.

## Independent C file API diagnostic

A separate native C control used the same four pinned paths, native file arguments, four full signatures and two complete size-bounded reads with checked rewind. CNG SHA-256 matched each pin on both passes. One warnings-denied MSVC build and one native invocation succeeded. All tracked file/hash handles and the provider closed, sources and binary references stayed unchanged, and no emergency cleanup call was omitted from the log.

The Python312 target's C open/close envelopes totaled 5.5454 ms, compared with 8.7641 ms in the earlier separate Python observation. The relatively expensive path operations therefore also occurred outside ctypes. Different observation times, executable contexts and CNG hashing prevent an end-to-end parity claim or attribution to a specific OS/filter mechanism. The archive retains raw QPC ticks and frequency, every API status and argument, exact compiler/source/binary pins, and unexecuted preparations including the corrected sticky clock-error handling. No collector source, gate or guard behavior changed. [Independent native source and raw observations — raw archive withdrawn](README.md#withdrawn-private-evidence)

Diagnostic archive SHA-256 df75877895e00a5271d3ea1e7bcc70289054b95b2cc80a090365fdf44ffd9f9e.

## Partial by-name metadata diagnostic

The documented by-name API was investigated separately; it was not adopted into the collector. The first preparation compiled but refused its SDK trace because repeated separators defeated the path gate, so its binary never ran. A malformed generated parser was preserved unexecuted. Corrected literal source passed syntax checks and eight path controls, and the fresh build verified all four exact reported SDK header paths and hashes.

The single native probe attempted only the Python image. SDK layout and export availability passed, full identity/volume and core fields agreed, and both pinned hashes matched. Contemporaneous by-name and held comparisons agreed on every mapped field. Access time changed across the before/after observations, causing the declared strict control to exit one; the other three images were not attempted. This is neither an API-defect finding nor a rescored success. The two by-name envelopes were 3.7437 and 2.2684 ms, versus 2.5943 and 3.7125 ms for the corresponding legacy named-open/metadata/close brackets in this one observation. No clear full-census speed benefit was established.

All handles closed. Missing deletion/type properties and reparse equivalence remain unqualified, and no collector behavior or gate changed. Both preparations, binaries, exact header evidence, malformed source, corrections and partial raw output are retained. [Complete preparation and partial probe — raw archive withdrawn](README.md#withdrawn-private-evidence)

Diagnostic archive SHA-256 52c85969003200e5f8c19b44db9e8428c8b8a5a821333afc1a40c2fc7a4769a1.

## Prospective grouped census: source and mock checkpoint

The next observer method retains every relevant process row and its native checks, but shares one two-read file observation among rows with the exact same raw image-path string. This changes the observation schedule: it provides fewer independent content observations than the earlier per-row method. Its METHOD records the transient/ABA, process freshness and loaded-image limits. Twenty-seven fake/mocked controls passed, and two independent Sol reviewers approved the collector source with no unresolved source objections. No native grouped control, census or pipeline had run at this checkpoint.

The separate diagnostic driver replays actual emitted census and telemetry bytes, retains the original timing span and adds a stricter output-inclusive span, and keeps the numerical gates unchanged. Its required native-control receipt remains unset, so it refuses before sampling. The archive preserves earlier unexecuted clock/accounting drafts and both successful mock attempts. The second independent driver source approval arrived after the archived review snapshot; the final receipt-sealed launch plan still needs review. No guard source, protection, default or performance result changed. [Reviewed source and complete preparation — raw archive withdrawn](README.md#withdrawn-private-evidence)

Archive SHA-256 24ac9a06a804e7d229fb5eae7a0cdd59a3208d3d133ab3ffad9fdfdc757896d2 (43 verified members).

## Grouped native controls passed; census timing failed

One reviewed native attempt passed all six fixed component controls: stable data, persistent in-place edit, growth, truncation, explicit callback refusal and successful pre-content-open replacement. Exact refusal branches, final bytes, real process P0/P1 facts, full file identities and callback/read ordering were independently checked. Handles returned 170 to 170; the empty owned Job drained 0 to 0 without termination, and all six fixtures were removed. Fixture files are explicitly unrelated to that process image, so these are component controls.

The separately approved three-snapshot pipeline completed with exit zero and qualification false. Output-inclusive spans were 88.4836, 82.8714 and 62.2483 ms; original sample-to-return spans were 87.681, 81.7326 and 61.1095 ms. Every sample exceeded 50 ms. All three emitted census/telemetry replays passed consistency checks, with 39/38/41 rows and four groups each. Two windows failed memory admission; the first also failed observer CPU. Residual CPU estimates were 33.9613% and 27.1331%, and twelve-window coverage remained incomplete. Zero benchmark slots ran. Changed schedules and populations prevent a paired speedup inference against earlier methods.

Nonoverlapping decomposition measured 20.142–28.414 ms in the native snapshot API, another 7.566–9.091 ms in enumeration/wrapping, and 18.676–35.230 ms in group work excluding member checks. Shared reads account for 2.646–4.129 ms inside that group envelope. Independent checks found both original observer and guard identities absent. The archive preserves exact source/plan approvals, every prelaunch correction, all native raw evidence, replay/audit scripts, cost analysis and separate later tooling-memory diagnostics. No production guard or numeric gate changed. [Full component and failed pipeline evidence — raw archive withdrawn](README.md#withdrawn-private-evidence)

Archive SHA-256 34fa7babbdba6d5124fd88ea434cc9b4845e64700b9924f92579c794138b24d2 (94 verified members).

## Linux direct-child reaper: ABI and object builds

The concrete reaper source uses a single nonblocking held-pidfd wait and a native C status bridge. One ordinary-user ARM64 VM attempt passed the installed-header ABI reporter and both warnings-denied Rust object builds. The C/Rust normalized frame matched at 40 bytes/alignment 4, with native siginfo_t observed at 128 bytes/alignment 8. Header dependency identities and hashes matched before and after compilation.

Only the no-child constant reporter executed. No reaper wait, child fixture, Rust harness, root, cgroup or payload operation ran. These results establish ABI and compiler acceptance, not actual child reaping or backend readiness. Exact sources, objects, binaries and raw evidence were preserved before identity-checked cleanup; the original scope and 11 recorded controller/tool PIDs were independently absent. [Complete limited qualification — raw archive withdrawn](README.md#withdrawn-private-evidence)

Archive SHA-256 7f890abddee02d8a0c14e9f9b2fd0ac7456667926750dfba0172263f29d3b67a (112 verified members).

## Linux sequential reaper: link refusal before child runtime

The single ordinary ARM64 attempt passed the C/header ABI reporter and warnings-denied C/Rust object compilation, then failed linking the selected Rust test on unresolved __stack_chk_guard with a missing-loader-DSO diagnostic. No test listing, selected test, fixture child or component wait executed. The archive preserves source, full raw link evidence, all 81 native artifacts, earlier unexecuted drafts and the exact finite plan.

Preservation completed before identity-checked removal. Independent verification found the original scope/cgroup and all 14 recorded PIDs absent, and confirmed the exact scratch removed. The suspected library-order cause remains an inference pending a fresh native validation; no stack protection was disabled and no retry altered this attempt. [Failed native link and complete preservation — raw archive withdrawn](README.md#withdrawn-private-evidence)

Archive SHA-256 a2e04ba953e7974a23b44164bc07e6ce3236d90f6abdabe811811c30588c2b14 (153 verified members).

## Linux reaper and static-link repair passed

The fresh ordinary ARM64 attempt linked the exact earlier C objects using a deterministic two-member static archive and normal Rust native-library linkage. Stack protection and compiler flags remained intact; the real link map resolves the stack-guard reference through the dynamic loader. The unchanged reaper/fixture then passed normal exit 23, genuine Pending followed by release/exit 29, and exact pidfd SIGTERM/signal 15. Every validated reap was followed by a raw ECHILD observation through its retained pidfd.

The archive preserves all raw status bytes, source, headers, objects, archive/member checks, link map, test binary and receipts. The independent [audit script](audit_reaper_static_link.py) verifies all 221 members, decodes raw statuses from the installed-header offsets and confirms the C objects match the failed attempt. All 103 native artifacts were preserved before exact scratch cleanup; the original scope/cgroup and 26 recorded PIDs were absent. The earlier link and user-bus refusals remain preserved and unrescored.

Only the ordinary direct-child component is qualified. Failure/expiry branches, populated drainage, lease/exec/watchdog/adopted-child integration and production activation remain open. No speed comparison is established. [Complete native evidence — raw archive withdrawn](README.md#withdrawn-private-evidence)

Archive SHA-256 f546645adef6e0b470837f5a68a124cb073f5a92c7ec8b9626fac4eeb6d7ea34.

## Actual native capture through the byte decoder

One separately reviewed fresh capture passed through the new decoder and the unchanged C module. It returned 503 unique rows with matching raw/decoded identities, valid held observer/guard anchors and no native error. Handles returned 165 to 165, the module unloaded and the terminal deadline check passed. The complete snapshot took 24.3351 ms: 0.2739 ms before the native call, 18.3291 ms inside it and 5.7321 ms after it. The earlier capture had 524 rows at another moment; these observations cannot establish a paired native speedup.

Two independent Sols approved the exact source/seal/command, and independent raw audits checked all 49 bound source/artifact files, four tool pins, every returned row and cleanup facts. Exact source, raw output, prior receipts, audits and the unexecuted syntax-correction draft are retained. The [offline archive audit](audit_bulk_enumeration.py) checks both enumeration archives. No full census, 50 ms pipeline admission, resource/phase qualification or guard comparison ran; zero benchmark slots remain. [Complete actual component evidence — raw archive withdrawn](README.md#withdrawn-private-evidence)

Archive SHA-256 5bf81a8a64698206faa48b60e7d55c7b21721ad0c25c91baa2f7f06e99a46b12 (65 verified members).

## Linux terminal-controller object compilation

One ordinary ARM64 VM attempt compiled the native terminal bridge and the complete normal/test Rust controller graph with warnings denied. All six compiler/version/dependency steps succeeded, and 125 header dependencies matched before and after compilation. This checks the actual consuming ownership/control flow, including conservative cancellation on an interrupted active poll; it does not exercise that behavior at runtime.

The implementation retains the original lease, prearmed cleanup authority, exact supervisor pidfd, termination-first held kill, cgroup controls through direct/adopted reaping and removal-last ownership. Native arming/placement, partial-arm failure settlement, trusted bootstrap, product wiring and runtime/failure-path qualification remain open. No executable linking, controller/reaper/test/reporter invocation, child, root operation or cgroup write occurred. The production backend remains disabled and no performance result follows.

All 49 artifacts were preserved before exact scratch cleanup. The original scope/cgroup and seven recorded PIDs were independently absent. The [independent offline audit](audit_terminal_controller_objects.py) verifies all 133 archive members, ARM64 relocatable object identities, raw compiler records, matching headers, preserved bytes and cleanup receipts. [Complete source, drafts and compiler evidence — raw archive withdrawn](README.md#withdrawn-private-evidence)

Archive SHA-256 0848ccef7232bb14df277ab4e0ad4a65a637f7b020af3eb1ff1ad3da64b7c4eb. The [audit preparation](linux-terminal-audit-preparation.zip) retains its initial refusal: the first audit compared entire transport records although only preservation includes base64 payloads. The corrected audit compares every metadata field and independently decodes all payloads; it passed without changing the native evidence. Audit preparation archive SHA-256 ff696a9f87d21a344c5bac0ce3c1256f35c2e639b486b66f8e570415cef7447f.

## Linux arming-failure settlement: object qualification

The next concrete path consumes activation and arming failures while retaining the original request/lease, prearmed cleanup authority, context, factory and optional watchdog ownership. Verified domains use the actual termination-first drain/reap/removal path. Never-activated leaves require held identity, actual emptiness and restored no-child context before final removal. Refused or ambiguous creation retains the attempted parent/name and raw outcome in quarantine; it never acquires deletion authority by assumption.

One ordinary ARM64 VM attempt compiled both full-graph normal/test Rust objects with warnings denied. Only the Rust version query and two object builds ran; all three succeeded with empty stderr. The unchanged C bridge/header qualification is explicitly historical, with no new C compile, linking, test/controller execution, child, root or cgroup operation. All 37 artifacts were preserved before exact scratch cleanup; the original scope/cgroup and four recorded PIDs were absent.

The [independent offline audit](audit_terminal_controller_objects.py) checks all 103 archive members, both ARM64 relocatable objects, actual command records, retained artifact bytes and cleanup receipts. Native arming, setup-time supervision, runtime/failure-path qualification and production activation remain open. This does not establish guard performance. [Complete source, compiler evidence and cleanup — raw archive withdrawn](README.md#withdrawn-private-evidence)

Archive SHA-256 cdb04781716f2ae29b2cf5a21fa83f949ded244af3b409008abbbb7d7a56e1e0 (103 verified members).

## Deferred macOS administrator validation

The corrected fixed-M8 credential/quota control compiled on the physical macOS ARM64 host with an explicit SDK. The earlier header failure and incorrect zero-group-readback source are preserved; that source never ran as root. The reviewed corrected invocation stopped at sudo authentication before either the privileged controller or native control started. Administrator-only tests are deferred at the user’s request and tracked in [issue10](https://github.com/WikdSolvemProbler/process-tree-guard/issues/10). The archive preserves sources, binaries, exact plans and refusal logs. Ordinary-user checks and identity-verified cleanup completed after preservation. There is no privileged native result, fork-fence proof or custody qualification from this preparation. [Prepared inputs and refusal evidence — raw archive withdrawn](README.md#withdrawn-private-evidence)

Archive SHA-256 487ec5a2899c4312ea2a15c0cc35ade3bcc6ece106ddd5cee310bf80690459bd.

## Native enumeration and saved-data decoder controls

The native bulk enumerator compiled with warnings denied and passed eleven Python controls plus sixteen scripted C branches. One actual capture returned 524 rows with complete raw UTF16 facts, valid held observer/guard identities and no truncation, duplicate PID or native error. Handles returned 165 to 165 and the module unloaded. The complete snapshot took 36.9241 ms, including 17.1389 ms after the native call for marshalling and validation. That elapsed envelope includes possible scheduling; it is not an old/new speed comparison or full-census qualification.

A fresh byte decoder keeps the same checks and raw evidence while replacing repeated code-unit iteration with one bounded contiguous copy and compiled struct decoding. In one fixed saved-data/shim experiment, all eight full outputs matched, sixteen adversarial acceptance/refusal/evidence pairs agreed and eleven tests passed. Four old/new wall pairs were 14.8180/1.5684, 10.3439/1.0326, 12.9498/1.1307 and 10.5693/3.0047 ms. These descriptive observations exclude actual native enumeration and cannot establish native, full-pipeline or process-guard performance. CPU counters were quantized to 0 or 15.625 ms; zero is not zero work.

The archive preserves exact sources, binaries, SDK traces, build/unit/native plans and raw output, independent reviews/audits and every preparation correction, including a publisher syntax refusal. The [offline audit](audit_bulk_enumeration.py) checks every member and uses lossless integers to reconstruct saved rows and verify identities, order, timing and receipts. Full census, phase and campaign qualification remain false, with zero benchmark slots. No production guard source, guarantee, default or numerical gate changed. [Complete native and saved-data evidence — raw archive withdrawn](README.md#withdrawn-private-evidence)

Archive SHA-256 c4dcc4578071029c9da39a02fae4091eb3929b5296e0a30a2aad96f99cf289b6 (88 verified members).

## Second grouped native pipeline diagnostic

The second grouped native pipeline diagnostic is preserved in [windows-grouped-native-pipeline-002.zip — raw archive withdrawn](README.md#withdrawn-private-evidence). Qualification **failed**: strict observations were 40.9461, 59.6387 and 48.2621 ms; the middle observation exceeded the unchanged 50 ms cutoff. All three raw census/native/telemetry consistency checks passed. The two observed resource windows had no resource errors, but provide only 2 of 12 required windows; phase and campaign qualification remain false. This was one no-workload observer diagnostic with **zero benchmark slots**, not a performance comparison or primary admission. The archive retains all four pre-review drafts, the actual 34-control receipt/log, raw streams, source/dependency pins and independent audits.

Archive SHA-256 be73309a694f63a408e63560c2c6c123fe22ee52b298cab30047b9799f4a46a3 (153 verified members). The [offline audit](audit_grouped_native_pipeline.py) verifies every member and reconstructs the saved timing verdicts; it performs no new native capture or benchmark.

## Windows cleanup verdict repair

The [repair evidence archive — raw archive withdrawn](README.md#withdrawn-private-evidence) preserves the failure-reporting fix pushed as `cf6045b`: failed or skipped retained-member waits and unconfirmed Job/original-child cleanup now prevent a successful result. The original single teardown budget, wait order, owner monitoring, atomic Job containment, console behavior and supervision timing endpoint remain. This was a confirmed source-level reporting defect; no live escaped process was reproduced.

The full default release run reported **472 passed, zero failed**, including eleven new regressions. The guarded run does not certify the environment-gated G95/G97/G98/G103 interactive assertions or G87's separate stdin-refusal reason. Normal release binaries and repository-configured Clippy passed; the optional stricter Clippy attempt remains failed. Its four library findings and all 105 pre-existing advisory locations from the default lint run are retained and independently triaged. CI, CodeQL and Clippy also succeeded remotely for the repair commit; zero open code-scanning and Dependabot alerts does not mean zero historical/raw results or prove absence of every vulnerability.

The archive includes exact current source and SPEC_Benchmark, before/rejected drafts, every failed launch, raw local/remote results, six release binaries and independent reviews. The [offline audit](audit_cleanup_verdict.py) verifies all 243 members, source/binary identities and the saved result counts without executing archived code. **Performance remains unqualified, with zero benchmark slots.**

Archive SHA-256 cc62ab5842f2139fd057af42f5f72a0c38bd2aa419f0287eaf9d23d2bc0af3c8.

## Windows host-session preparation

The prospective descriptive session compares the current repaired release with three pinned rivals in 30 adjacent pairs plus six warmups. It remains a supplement to the full 1,940-slot campaign; it cannot establish equivalence, a pooled ranking or the primary speed acceptance. Its source preparation passed 21 pure controls on one revision and 24 on the next. These are successive revisions, not 45 independent cases. The [preparation archive — raw archive withdrawn](README.md#withdrawn-private-evidence) preserves both sources, exact inputs, earlier drafts, plans, reviews and actual receipts. The [offline audit](audit_host_session_preparation.py) checks all 151 members.

Archive SHA-256 `72fcac301fd3ea3279bed07fd18d25d37d8e2750bf9702d5267a0a6be602cacb`.

Subsequent native controls remain **failed**: the first attempt passed ten controls, then showed that metadata-only directory handles allowed a rename. A separate minimal rights repair passed all 24 pure controls and the first twelve native controls, including the strict rename and protected-close checks. Its final junction control rejected the reparse point and removed only the owned leaf, but failed the unchanged handle-balance check. Neither run qualifies whole-arm custody, the dispatcher, the session or competitive performance. Zero comparative slots ran. The [complete preparation and failed-native history — raw archive withdrawn](README.md#withdrawn-private-evidence) also preserves all three failed offline-auditor attempts and the corrected audit receipt.

History archive SHA-256 `96b2b20929a592ca4518aaa55193d82c390a6960fa785c754ce218d8244a0990` (112 verified members).

## Windows event-reader lifetime repair

The event reader now records primary-error presence with a boolean instead of retaining the exception object in its context-manager frame. Primary error text, reraising, close-error reporting and handle quarantine keep the same behavior. A targeted regression failed at the expected caller-retention assertion on the actual earlier reader, then all **25 controls passed** on the repaired source. The test temporarily disabled automatic collection to expose the cycle, restored its prior state and never forced collection.

The preceding native diagnostic remains failed: its count rose from 137 to 143 and later fell to 139. Lifecycle checkpoints locate the persistent two-handle increase within the process-launch interval; they do not yet identify those handles. The reader repair does not waive that check or establish native cleanup, session readiness or speed. The [complete repair and diagnostic evidence — raw archive withdrawn](README.md#withdrawn-private-evidence) preserves exact source, reviews, plans, both comparison logs, every raw diagnostic record and the earlier packaging failure. All 133 members were independently verified. No competitive trials ran.

Archive SHA-256 `5b4a91c2dca3c01e2878a4da99a98214a00a727926e480fe4ccebff318099b80`.

## Own-process launch-handle diagnostic

One bounded diagnostic captured three complete SDK-based snapshots of the calling Python process’s handle table. Every capture released its own marker and snapshot, restored its entry handle count, and returned complete bounded data. The owned DLL also loaded and unloaded without a count change. The one guarded helper exited successfully and its retained process handle closed. The original process count nevertheless rose from **130 to 132**, so the diagnostic remains **failed**.

The later snapshots contain two newly observed handle values: one exposes a registry-key type/name under the current user’s Windows NT/CurrentVersion path; the other provides no type or name information. Repeated values do not prove object continuity or identify the cause. This changed helper/instrumentation context does not resolve or rescore the earlier failed diagnostics. No reader-component, whole-arm, session or performance qualification follows.

The [complete source, compilation and native evidence — raw archive withdrawn](README.md#withdrawn-private-evidence) preserves both independent actual audits, all three raw wire captures, exact input/history/review/launch records, SDK-layout assertions and identity-checked build artifacts. It records selected installed-header pins and complete raw include traces, not full interpreter/OS provenance or mapped-page immutability. All 248 entries were verified; external system/compiler/Python inputs and earlier public archives remain digest references. No competitive trials ran.

Archive SHA-256 `cc77040b21458e7dd2facef3039bf26df3544871a1cfa7322e755b79cf9af47d`.

## Linux watchdog-arming object compilation

One ordinary-user ARM64 VM attempt compiled two C objects and the complete normal/test Rust arming graph. All eight compiler/version/dependency steps succeeded, and installed-header identities matched before and after compilation. This checks source compilation only: no linked watchdog, native arming, readiness exchange, payload placement, controller or product backend executed. The production Linux backend remains disabled; runtime and failure-path qualification are still open.

All 191 artifacts were downloaded and independently checked before exact scratch removal. The original compiler scope and all nine recorded process identities were absent. An initial preservation launch failed locally with Windows error 206 before SSH started; the bounded compressed transport preserved the same existing artifacts without recompilation. The [complete source, review, compiler and cleanup archive — raw archive withdrawn](README.md#withdrawn-private-evidence) retains that failure, both pre-review corrections, raw objects, header evidence and every preservation/removal receipt. The [offline audit](audit_linux_watchdog_arming_objects.py) verifies all 416 members, the four ARM64 relocatable objects, saved records and cleanup proof. No guard-performance result follows.

Archive SHA-256 `69a5892782910cd9ea2033e9349b53911496b21f2b93efb0f806386c1f055213`.

## Windows event-reader native controls

All **13 native event-reader controls passed**, with every per-case and final handle count returning from 134 to 134. Fixture setup ran outside the counted reader under one 45-second Job deadline. The archive retains failed attempt005 and its unchanged raw result; attempt006 corrected two unintended setup pipeline outputs. This qualifies the reader component only. Earlier launch-handle failures remain unresolved; whole-arm custody, session readiness and comparative performance are not established. [Complete native controls and failed history — raw archive withdrawn](README.md#withdrawn-private-evidence)

Archive SHA-256 `50daad2a0f0b61feff37d1c7b152109a0cbd5adc1b521bab80b04eca8c75cc87` (171 verified members).

## Campaign Job handle ownership repair

The campaign harness now clears its retained Job/process handle only after the native close succeeds. A failed close keeps the original owner available for recovery. Two ordinary Windows regressions exercised actual protected-close refusal, retained ownership, successful recovery and repeated close; **both passed**, with no errors or skips. The first test attempt called a nonexistent helper API and failed with two errors; its source, output and correction remain preserved.

The [repair evidence — raw archive withdrawn](README.md#withdrawn-private-evidence) includes before/current sources, both attempts, exact command/input hashes and independent source and actual-result reviews. This covers the two tested close methods, not constructor failures, general resource balance or benchmark performance. No production Rust code changed.

Archive SHA-256 `d9e31eb96f82052e9df42a591be592b7644940d3bcc4bf1b665398152bf43091`.

## Prospective current-build campaign015

The [frozen protocol015 package — raw archive withdrawn](README.md#withdrawn-private-evidence) preregisters one fresh execution of the existing **1,940-slot** observed-accounting laptop campaign. Both independent reviewers approved exact manifest `ae01d69752dc0fd2725b8b75e5dfbc2c25b17e665aba571b3fddfb0985772c9c` with zero unresolved objections, conditional on this public preregistration before launch. The current qualified guard is `8fa4e58b`; the campaign and observer use the separately verified handle-ownership repair. Eighteen other frozen input files, workloads, rivals, fixture, seed and numerical gates remain unchanged.

Six measurement modules are byte-identical to the earlier qualification; the sampler changes one dependency-path literal to load the repaired helper. The package preserves the rejected stale-import binding, preparation corrections, actual reviews and input verification. This is prospective execution clearance with **zero new comparative measurements**, not a performance result or strict issue7 completion.

Archive SHA-256 `972f1377d839a1db9246c07bd6dd9a10b6bd570f607aef59fe960e52ee4b2f69` (204 verified members).

The single preregistered attempt **failed pre-admission** after all twelve five-second windows. Observed CPU reached **16.4839%**, above the unchanged 15% outside maximum; another window reached 16.2113%. The median was 9.2583%. Available RAM stayed at least 14.624 GiB, AC power and battery-saver checks passed, and there were no native/window errors. Observer CPU peaked at 0.01954% of machine capacity and inventory time at 12.616 ms. No campaign directory or comparative slot was created. **This supplies no performance ranking or speedup evidence.**

[Complete failed attempt015 — raw archive withdrawn](README.md#withdrawn-private-evidence) preserves the original raw records, exclusive capture, executed command output, current sources, rejected preparation and both independent outcome checks. Source and raw hashes matched after execution. No automatic retry or gate change occurred. Attempt archive SHA-256 `1293357f1527a4a4efa096a5fbedecd29ed0c654ccdbd6eac9ea332a2afb813b`.

## Existing campaign016 and own-tooling diagnosis

The [ten-second read-only tooling snapshot](windows-tooling-cpu-diagnostic-001.json) found approximately2.0792% machineCPU in matched ChatGPTprocesses and0.08744% in codex. Matched Nodeprocesses had zero chargedCPU delta in that interval; this does not prove zero work below counter resolution. No process was stopped or reprioritized and no shared runtime was reset. Accessible matched processes only: the snapshot cannot attribute the earlier015 refusal or account for all kernel/new/exited/inaccessible work.

Both independent Sol reviewers approved exact fresh016 manifest `40d2d0713ed38c0243df3bc040f78223ad6404a19aaa3b705689b00e27c0d9b5` for **one** attempt after public preregistration. [Protocol016 — raw archive withdrawn](README.md#withdrawn-private-evidence) reuses all seven015measurement modules and the exact same twenty frozen inputs,1940slotplan,seed,rivals and gates. Only the runID/destination and method disclosure change. Our workers will idle during capture to reduce our own activity. No new framework or control is introduced; refused/partial results remain unqualified. Archive SHA-256 `1d9b5b4e1c8deb97e20fe68043bfb6b15aefdfdf9db28562e448d725fab375a9` (185 verified members).

The one actual016 attempt **passed preflight, then failed during warmup**. Its first twelve CPU windows ranged2.1876–4.7259%. Later consecutive residualCPU estimates16.8386% and15.5853% exceeded the unchanged15% paired ceiling. The run retained **36controls+55warmups+0measured trials**. Recorded abort cleanup drained five active processes to zero. RAM remained at least14.4906GiB; AC/saver and native/window validity checks passed. No further admission retry was attempted this turn.

All14 guard warmups reportedok; sixnuewframe warmups recordeddescendant-survived. These partial diagnostic warmups establish neither relative speed nor full benchmark qualification. [Complete failed016 attempt — raw archive withdrawn](README.md#withdrawn-private-evidence) retains rawdata,91observations,eventfiles,source,commandoutput and independent saved-data verification. Archive SHA-256 `f6628a3b57ea1e34f2bc5f77548887d74b6392f97c389d66df4990455009cff3`.

## Canonical Linux contained-launch integration

The actual admission/lease, concreteNativePort, C-only atomic child placement, shared watchdog/payload cancellation and consuming cleanup controllers now live in `src/sys/linux`. Original mask uncertainty, including failed clones with no child, remains part of final failure reporting. The supported product selector still refuses Linux. This is staged implementation with an explicit unsafe trusted-entry contract, not an enabled backend.

One ordinary LinuxARM64 build first failed on two C formatting warnings, two unused Rust imports and unused API exports in the component wrapper. The original failed sources/output are preserved. After the two source imports/formatting fixes and an API-consuming wrapper correction, **all eight build/link steps passed**: five C objects, native static archive, real Rust entry call-graph object, and the linked existing test harness. Compiler protections remained enabled.

All **seven existing parser/numeric tests passed**, zero failed/ignored. They execute no payload, watchdog, cgroup or privileged backend function. Both independent Sol reviewers cleared that narrow test scope and examined the internal source contract; this is not whole-backend approval. Actual caller IO/CWD/environment acquisition, trusted privileged startup/namespace/anti-tracer/finite authority, product dispatch, native lifecycle/failure/shared escape and kernel-floor qualification remain open.

The [complete source/build/test/history and cleanup evidence — raw archive withdrawn](README.md#withdrawn-private-evidence) retains108downloaded artifacts, all failed preparations, exact compiler sources/objects/harness/logs, scoped source-review records and SPEC_Benchmark. Every artifact was checked before exact removal of the three owned scratch roots; their original scopes were absent. No shared runtime or other worker was reset. Sourcecandidate `91a0e19f62964a7fa0238baafec1d2f46dff5f323503597407f9a19fc7531d58` identifies the actual build inputs; later documentation/LF-policy updates and exactly one trailing-LF removal are recorded with the reversible source-byte transform; no code tokens changed.

Archive SHA-256 `428eb7ff832731b341240c959761d097ef6c58f282d9e207c64c76f5c0a023a0`. No Linux protection or guard-performance claim follows from these build and pure-test results.

## Actual Linux caller IO/environment handoff

The staged `run_received` path now obtains real caller stdin/stdout/stderr/CWD and native-byte environment through the authenticated PTGEX3 kernel socket transfer. It owns every delivered descriptor before refusing malformed data, requires exactly five rights and matching live kernel peer/packet/pidfd identity, checks original access/CLOEXEC/O_PATH roles and preserves open-file descriptions without privileged pathname reopen. The externally fabricated public launch-context constructor was removed.

Both independent Sol reviewers cleared exact buildcandidate `ea06c421acabed5a4c8984949bb1187f38fb958b388f7deb0e957f501abcd083` for the bounded ordinary build and eight tests. **Both Rust build/link steps passed** using the exact previous native archive after every C/header byte matched. **8/8tests passed**, zero failed/ignored: seven parser/numeric tests and one actual kernel transport test. The native test recorded five-right/OFD/CWD/native-environment success and eleven refusal cases with per-exchange descriptor settlement. Its three own-file fixtures were retained, downloaded and checked before exact cleanup. All42newartifacts were verified; both owned scratch roots and original scopes were absent.

The [complete handoff source/build/test/fixture/history evidence — raw archive withdrawn](README.md#withdrawn-private-evidence) includes raw native output, retained files, exact sources, reviews, compiler/link artifacts, preparation refusals and SPEC_Benchmark. Subsequent README/provenance status changes alter no Rust/C/header code bytes. Archive SHA-256 `42446f658b5423d224eeebc0651252083ccc3c9fa59761bb15121212ec53dce3`.

This qualifies that one-process ordinary kernel IPC scope only. Privileged startup, cross-process service admission, manual-parent/auto-ancestor owner policies, original deadline across manager startup, domain-wide finite authority, actual payload containment/shared escapes/kernel floor and performance remain open. The Linux selector is still disabled; no full guard or comparative claim follows.

## Held Linux per-unit authority

The global payload-cgroup fallback is removed. The staged code retains the exact held unit directory, protected migration files and unit ancestry through admission, provisioning, all partial failures and terminal outcomes. The payload parent can only be duplicated from that held unit; no request path or unsafe assumed-origin constructor can mint it. Trusted entry minting remains absent and Linux remains disabled.

Both independent Sol reviewers cleared build candidate `dfd3b75f18a0a9c801e89b7d6b7c28dea775072e162c440fce8a02b61d1669be` for the bounded ordinary build and unchanged eight tests, with zero unresolved objections in that scope. Both Rust compile/link steps and all eight tests passed, zero failed or ignored. The never-called typed service entry forces actual NativePort/controller codegen without constructing authority or running a payload. C/header bytes, Windows, Cargo/build and selector wiring are unchanged.

The [complete source/build/test/review/cleanup archive — raw archive withdrawn](README.md#withdrawn-private-evidence) preserves the initial migration-control objection, its repair, prior source snapshots, all44 verified artifacts and SPEC_Benchmark. Both owned scratch roots and their original scopes were absent after exact cleanup; no shared runtime or other worker was reset. Archive SHA-256 `1430333ed86a0c1f293b18fac7867dd4b13013b2239fb4a4edc319956627d832`. Later status metadata changes alter no Rust/C/header bytes.

This establishes compilation and the unchanged ordinary parser/kernel-IPC tests only. The per-unit topology was not executed. Actual manager/service/client startup, full original parent/all-ancestor ownership, the pre-manager absolute deadline, native payload/lifecycle/shared escape/kernel-floor qualification and performance remain open. No protection or comparative performance claim follows.

## Original Linux owners and absolute cutoff

The staged code captures original invocation time and kernel owner capabilities before helper startup: requester plus the manual parent, or requester plus every live auto ancestor. PTGEX4 transfers the complete ordered set and native caller context. The receiver validates identities and ancestry and arms its own private timer at the unchanged absolute cutoff. Every native/Rust watch path now receives the full set; capacity overflow refuses the request rather than dropping owners. The trusted entry remains unminted and Linux stays disabled.

Both independent Sol reviewers cleared exact build candidate `04cf084698a5d244f0af8d39a89ca6fc6b646dc0503a9b58cea7d53ae3020984` for the ordinary ARM64 rebuild and eight adapted existing serial tests. All eight build steps passed: five hardened C objects, static library, normal Rust object and linked test harness. All eight tests passed, zero failed or ignored. Native output recorded two manual watchers, seven auto watchers, the exact unchanged 60.25-second cutoff, original IO/CWD/environment, and 14 refusal cases with descriptor settlement. The truncation case exercises the same receive/adoption logic with a disclosed 96-byte test prefix; production uses 1,088 bytes. The three file fixtures were preserved. These tests do not execute payload, watchdog, arming or terminal C functions.

The [complete source/build/test/review/history/cleanup archive — raw archive withdrawn](README.md#withdrawn-private-evidence) includes the corrected C draft, full pre-repair source snapshots, signal-mask/error-classification objections and fixes, both independent clearances and SPEC_Benchmark. All 69 downloaded artifacts were verified before exact cleanup of the two owned scratch roots; both roots and original scopes were absent. No shared runtime or worker was reset. Archive SHA-256 `5d35946a867ff696be7fc6eb7d50f8d3862821ac5d79cfbbba6410ea123541d1`. Status metadata changed afterward; all Rust/C/header implementation bytes remain the exact build inputs.

Privileged manager/service/client entry, public dispatch and actual before-manager call ordering, native timer failure-site classification, native lifecycle/owner-loss/deadline/escape/kernel-floor validation and performance remain open. Generic guard errors remain 125 even if time later expires; a later sample cannot erase a signal-mask fault. Compile and IPC results establish no Linux protection or comparative win. Windows/Cargo/build/selector and the Mac workflow were unchanged.

**Next:** The [`reduced-run` folder](reduced-run/README.md) holds the preserved package.

[↑ Back to Contents](#contents)


## Linux C2 normal-exit regression

The rebuilt root and client from [78508a6](https://github.com/WikdSolvemProbler/process-tree-guard/commit/78508a6edef4f4c6df986111b8da0e9a961cc3fa) passed one acknowledged separate-service normal-exit case on Linux 6.8 ARM64 in a disposable emulated VM under mode 2. The fixed `/usr/bin/true` call used a 10-second deadline and 20-second observation bound; the client returned 0 in 5.646174992 seconds with empty stdout and stderr. Two independent Sol reviewers verified all 211 returned artifacts totaling 123,586 bytes.

The persisted unassisted pre-stop witness showed the same live controller, socket and original timer, one accepted connection, zero current connections or queued product jobs, and an empty original guard family before teardown. The configured temporary rule retained its original identity through that witness; its exact final and staging entries were subsequently removed. The original VM was stopped and joined within its declared bound, with no cleanup errors or membership anomalies.

Native settlement, original-service/domain, retained-manager and reference-release joins are supported by the exact audited client-success source path. Internal raw result frames, product manager tuples and the client retirement branch were not exported. Bootstrap retirement evidence does not identify the product read branch. This is one normal-exit C2 regression; natural-exit-124, live timeout markers, G18, the full failure matrix, transparent caller context, the kernel floor and performance remain unqualified. The duration is descriptive; there are zero qualified competitive measurements. Linux default dispatch remains disabled, and every earlier failed attempt retains its original outcome.

A preliminary local audit used an incomplete derived witness hash. That record was retained; both independent reviewers recomputed the published hash from the complete original witness. The raw observations and test outcome were unchanged.

Receipt SHA-256: `9e99a440853e7a3f3d6525ff74cc73462a0114b23a871a6a1bae919726adf267`; raw collection: `5e9e877eaf5ba7c3ca2c618b4d826e5ceb19398ea2652247bdab9a7d1ceb7bd1`; canonical pre-stop witness: `0db225d82ad0148493e45d90c489801ea81a7f9e01efeff09d8253b2bb603267`. Exact machine and SSH records remain local under the publication privacy policy; these hashes and this summary do not replace publicly accessible raw evidence.

## Linux original-deadline descendant case

The repaired root and client from `d9537ba` passed one separate-service deadline case on Linux ARM64 with systemd 255. The payload created a detached descendant. With the original 10-second deadline, the client returned 124 and the exact timeout notice after 10.010024046 seconds. Both original payload pidfds were terminal at the first client-completion sample while the original owner remained live.

The same service incarnation recorded exit 124. The original parent domain was empty, its two observed subdomains were retired, and the same socket recorded one accepted connection and zero current connections. The persisted PRESTOP witness preceded assistance. Normal cleanup removed the six installed product assets and the owned policy directory; no fallback timer fired. Independent reviews verified all 27 preserved files and 36 nested raw records. The preceding attempt stopped in the observer wrapper before any guard invocation; its failure and cleanup evidence remain preserved.

The [structured summary and receipt hashes](linux-refunit-deadline-20261116-summary.json) state the exact scope and evidence limits. This is one deadline case, not full Linux qualification or a speed result. Internal product joins remain source inferred. The wider ownership, lifecycle and escape battery remains open, and Linux default dispatch remains disabled. Exact originals remain local under the publication privacy policy; this summary does not replace publicly accessible raw evidence.

## Linux owner-loss and natural-exit controls

The same repaired `d9537ba` binaries passed two further separate-service descendant cases. Killing the acknowledged original direct owner produced client exit 125 and the exact owner-loss notice while the subreaper controller remained alive. A payload parent naturally exiting 124 after the acknowledged release produced client exit 124 with empty stderr. Both occurred well before the configured 60-second product deadline; the latter did not print a timeout notice.

In each case both original payload pidfds were terminal at the first client-completion sample, the original service/domain observations and PRESTOP witness passed, and exact-owned teardown removed the six product assets and owned policy directory without fallback timer assistance. The owner-loss preflight independently checked the prior deadline test scope was inactive with its cgroup absent; the natural-exit preflight did the same for the owner-loss scope.

The [structured results, receipt hashes and limits](linux-refunit-ownerloss-natural124-20261116-summary.json) distinguish these cases from full Linux qualification. The wider credential, policy, arming-fault, escape, transparent-context and platform-floor gates remain open, as do packaging and performance. Linux default dispatch remains disabled. Exact originals remain local; the public summaries do not replace independently accessible raw evidence.

## Windows static-import diagnostic

A fixed 20-pair diagnostic compared a fresh archived repaired reference with the same reference plus a retained, never-called `bcryptprimitives.dll:ProcessPrng` import. The two matched builds had identical other import multisets. All 40 protected marker slots passed the original native-exit, retained-payload, empty-I/O, empty-Job and unassisted-cleanup checks.

The paired factor-minus-reference median was -0.69205 ms overall, but the median reversed from -1.8039 ms with the factor first to +1.5073 ms with the reference first. This order-sensitive result does not establish a stable import penalty, zero effect, parity or the cause of the canonical guard slowdown. It does not justify a product loading or randomness change.

The [structured summary, all 20 numeric pairs and receipt hashes](windows-import-factor-20261116-summary.json) disclose the excluded two-slot preflight, build/layout confounds and evidence limits. The canonical guard was not compared here; the historical reference retains its broader qualification failures. There remain zero primary qualifying competitive measurements. Exact machine records stay private; the extracts and hashes do not replace publicly accessible raw evidence.

## Windows startup localization

Offline reanalysis of the existing 20 current-versus-repaired-reference pairs preserves the observed slowdown: a paired median of +3.73415 ms, positive in both launch orders. The largest median component is the interval from resuming the guard to the observer opening the payload handle (+3.10085 ms). That interval includes guard/payload startup, marker publication, scheduling and polling; it does not identify exclusive product CPU or loader cost. Component medians must not be added to explain the total median.

One separately reviewed traced correctness pair then completed both arms with valid V1 records and the original process/Job/cleanup oracles. The first tracing plan and failed empty-stderr attempt remain preserved. Early loader/CLI/Job setup remains outside V1, and similarly named stage lines occur at different source callsites across the arms. This single pair does not cancel the untraced residual or establish speed acceptance.

The [numeric extracts, trace feasibility results and audit hashes](windows-startup-localization-20261116-summary.json) give the scope and limits. No product source, protection or default changed. Primary qualifying competitive measurements remain zero; exact private originals are not replaced by this summary.

A subsequent fixed 20-pair traced sample passed all 40 slots and raw V1/custody checks. Its paired current-minus-reference median was +1.07125 ms, but the order strata opposed each other: -1.94875 ms current-first and +4.87455 ms reference-first. The traced pre-handle-open paired median was -0.2713 ms, so the historical untraced excess did not recur consistently under tracing. The three prior traced exposures are disclosed and excluded. This supports no causal product repair or equivalence claim; the original untraced slowdown remains open. The same structured summary includes all paired numeric extracts, source-grounded clock-join limits and independent audit hashes.

The order audit found a further interpretation limit: in both 20-pair samples, the selected-image sequence is `CRRC` repeated ten times. Each image is balanced across pair positions, but first position after the initial pair repeats the preceding selected image while second position switches. The recorded paired medians describe this schedule; they do not isolate image-specific carryover or cold/warm speed. No cache, antivirus or scheduler cause is established. The structured summary records the exact cells and the assumptions under which common additive effects could cancel in a mean.

## Linux protected-policy refusal

The unchanged repaired `d9537ba` root and client passed one protected-policy refusal case. The fixture selected caller UID 501 with a root-installed policy granting only UID 502. The client returned 125 with empty stdout and the exact bootstrap grant-refusal text. Its retained pidfd was terminal, the fixture found no payload sentinel, and the first manager sample already showed failed with exit 125 and the manager reported MainPID=0 and ControlPID=0. Before assistance the activation socket remained active with zero connections.

Normal teardown removed the six product assets and owned policy directory without errors or fallback-timer use. The prearmed cleanup service retained its effective 40-second oneshot activation bound and its unused timer was canceled after cleanup. This preflight also observed the preceding natural-exit test scope inactive/dead, its cgroup path absent, and the six product paths absent before setup.

The [structured result, audit hashes and limits](linux-refunit-policy-denial-20261116-summary.json) distinguish source-supported UID/policy/provisioning conclusions from separately exported kernel readbacks, which this capture lacks. The first manager sample did not exercise a state transition. This is one refusal case; the wider Linux gates and the current fixture scope-retirement check remain open. Linux default dispatch remains disabled, and this is no performance result. Exact originals remain private; summaries and hashes do not replace publicly accessible raw evidence.

## Windows post-endpoint CPU diagnostic

A one-pair feasibility capture and a precommitted 20-pair AABB-order sample queried CPU counters on each original retained guard handle after the original elapsed endpoint and first payload poll. All 40 measured slots passed their original normal-custody checks and both CPU APIs succeeded. These counters cover the guard process and its threads, excluding the payload. No guard source, default or protection changed.

The paired elapsed median was +0.48865 ms (current slower in 10 pairs and faster in 10). The paired raw-cycle median was +874,345.5 (current higher in 14 pairs and lower in 6); both launch-order strata had positive cycle medians. Every pair remains included, including the large outliers. Both arms reported zero CPU-duration totals in six slots despite nonzero cycles, demonstrating coarse accounting rather than zero work. These are descriptions of the fixed sample, not phase attribution, equivalence, a cause or speed acceptance. Raw cycles are not elapsed time.

The [updated structured summary](windows-startup-localization-20261116-summary.json) includes all paired numeric extracts, order and predecessor-context cells, prior exposure, API sources and independent audit hashes. The original untraced +3.73415 ms residual remains separately preserved. Further diagnosis requires source-matched phase evidence; no product optimization or favorable retry follows from these counters. Primary qualifying competitive measurements remain zero.

## Windows source-checkpoint diagnostic

Five controlled builds completed: four historical source checkpoints and one static-only duplicate of current. All used the same toolchain, release settings and build paths; each source/target/log set was archived before reuse. The duplicate differed in 24 timestamp/GUID bytes only and was excluded from timing.

The fixed runtime completed four excluded qualifications and eight balanced four-arm blocks: all 36 slots passed the normal-workload identity, deadline and cleanup checks. Paired block medians were B−A +2.6073 ms, C−B −1.87945 ms, D−C +0.878 ms and current D−reference A +2.8903 ms. All values and outliers remain included. The positive gap is already present in the earliest integrated snapshot, but the nonmonotonic transitions do not isolate a cause.

The [numeric dataset, exact executable identities, build settings and audit hashes](windows-checkpoint-bisection-20261117-summary.json) preserve the limits. The historical repaired reference still has a broader G28 failure. This small diagnostic neither qualifies it as a product nor establishes speed parity. No production code or benchmark gate changed; the comprehensive acceptance and public reproduction package remain incomplete.

## Windows stdin-query candidate

A private candidate defers the console-mode query when stdin is only forwarded. Stdout/stderr keep their prelaunch verdicts. Both fresh builds completed. The library run passed all 300 top-level functions; selected checks passed in 15 calls: seven each against the exact baseline and candidate mains, plus one candidate helper-family check. These are selected correctness results, with the documented role-helper, environment and console-coverage limits. The candidate has not been adopted.

All 132 protected timing slots completed. Candidate-minus-baseline medians were −1.8938 ms at site A and +2.0024 ms at site D, while the byte-identical baseline copies differed by −4.56015 ms (D−A). Candidate-minus-historical-reference was +0.0796 ms, with 16 positive and 16 negative blocks. These results do not establish a source speed improvement or parity. The [complete block dataset, exact identities, audits and limits](windows-stdin-mode-candidate-20261117-summary.json) retain every measured block. File-site and schedule context require further control before an adoption decision; the comprehensive acceptance remains open.

A subsequent precommitted randomized fresh-path diagnostic completed all 96 calls: 32 excluded qualifications and 64 measurements across 16 path pairs. Candidate assignment, ABBA/BAAB launch order and file-copy order were independently balanced. The paired candidate-minus-baseline median was +2.36245 ms, while the mean was −11.60795 ms; nine pair contrasts were positive and seven negative, ranging from −110.8229 to +82.32135 ms. The launch-order strata disagree. The same structured summary retains every elapsed value, exact pair contrast and factor stratum. This does not establish a consistent speed improvement, equivalence or adoption; production remains unchanged.

## Windows Case N pipe fixture repair

The [existing probe](../battery/drivers/probe_win_n.py) keeps its 8,192-byte pending pattern and now requests a 64 KiB anonymous pipe, requiring at least 64 KiB in the receiving-quota readback before launch. Native handle declarations use the correct pointer width, and the read drain closes its descriptor on errors. DEVNULL-backed console and closed-handle arrangements are explicitly blocked before their child launches.

The existing Python battery family passed all 69 tests with no failures or skips, including its native producer-before-drain regression. A separate saved positive control measured 65,536 bytes of capacity and verified the exact 8,192-byte pattern after the producer exited. An isolated control changing only the pipe-construction function measured the old default 4,096-byte capacity and failed at the unchanged 10-second producer wait with `TimeoutExpired` and native exit 1. That failed invocation remains failed and preserved. Each direct control had a 30-second whole-process-tree bound.

These are fixture results; the controls execute no guard product workload. The full Case N matrix remains BLOCKED-ERROR pending genuine console/closed handles and a real finish acknowledgement. The delay is not such an acknowledgement, and this repair does not rescore the earlier incomplete campaign or establish product speed. Exact raw controls and machine records remain private; this note does not replace the outstanding public reproduction package.

## Independent test stage after battery execution errors

The campaign runner now records a battery execution error, unexpected native exit, or missing report and continues to the independent Python test stage. Its final aggregate remains nonzero and names every failed stage. A battery exit 3 is called a recorded FAIL decision only when the report file exists. Preflight and campaign infrastructure failures still abort before the later stages. Case N remains an incomplete adoption qualification for the proposed fully-late console query; the current product keeps its eager behavior.

All ten existing runner-contract tests passed. Ten predeclared native controls then exercised the actual original and repaired PowerShell scripts with synthetic campaign, battery and test stages. The original battery-error control stopped before the family marker; the repaired error cases reached it and retained their original battery/test exit codes in a nonzero aggregate. Missing and directory-shaped reports did not become FAIL decisions. The all-zero control returned 0, and the campaign infrastructure-error control still stopped early. Every cell matched its declared oracle; individual failed native invocations and their raw output remain preserved.

The controls used PowerShell Core 7.6.9, a 20-second child observation bound and a 240-second outer process-tree guard. Earlier failed dependency/preparation checks executed no matrix cells and remain preserved. These synthetic controls do not rerun or complete the earlier 1,940-slot campaign, establish product correctness or speed, or replace the outstanding public reproduction package.

## Full Windows suite and reduced-report refresh

A fresh copy of committed `946d404` completed all 651 discovered tests: 635 passed, 12 failed and four were skipped, with zero test errors. The original native exit 1 and complete failed record remain preserved. Independent audits verified all 970 source files and six selected binary images unchanged. The binaries use the shipped default-release profile with the `testkit` feature; this is correctness evidence, not a timing comparison.

All twelve failures came from the preserved reduced report: eight explanatory content lines lacked the arm names now emitted for missing medians, adding two report-section inconsistencies beyond the package's five declared unverifiable configuration checks. The [documented derived-report refresh](reduced-run/README.md#derived-report-refresh-2026-11-17) keeps the original observations, pricing records, numeric results and verdicts unchanged. The previous report remains available in Git; the original failed 651-test run is not rescored.

All twelve affected existing test functions then passed, with zero failures, errors or skips, including their corruption controls. Validators and test code were unchanged, and raw observation hashes matched before and after. This selected revalidation is not a new successful full-suite run. The four original skips remain explicitly reported. Comprehensive competitive acceptance, the performance requirement and the public reproduction package remain open. Exact originals remain private under the publication policy.

## Full Windows correctness continuation — 2026-11-17

The [complete 651-test continuation](windows-full651-20261117-summary.json) finished with **647 passed, zero failures or errors, and four declared skips**. All discovered IDs were retained. Independent post-run checks verified the 970 pinned source files and six archived testkit-feature release images. The 131-file source/build bridge and all four skip reasons are disclosed in the summary. The earlier failed 651-test attempt remains failed; this continuation does not rescore it or the incomplete 1,940-slot campaign. This is correctness evidence, with no speed-parity or competitor-ranking claim.

## Linux primary-GID-zero client refusal — 2026-11-17

One [fresh primary-GID-zero case](linux-gidzero-early-refusal-20261117-summary.json) passed: original client exit125, empty stdout, the exact 36-byte PeerCredentials diagnostic, and a terminal retained original client pidfd. Cleanup removed the six temporary deployment assets, including an authorization rule, plus their owned directory; the unused fallback timer was cancelled. Both the case and enclosing test scopes were independently observed inactive/dead with their exact cgroups absent. A matching failed service unit was observed during cleanup; no original manager-incarnation or request-handling proof is claimed. The prior two-case batch remains failed. This qualifies one refusal case; Linux default dispatch remains disabled and issue2 stays open. Exact originals remain private under the publication policy.

## Linux detached double-fork natural exit124 — 2026-11-17

Three [failed readiness attempts](linux-doublefork-readiness-20261117-summary.json) remain failed and qualified no product cases. After fixture repairs, one [fresh detached double-fork case](linux-doublefork-natural124-20261117-summary.json) passed: the grandchild formed its own session, was observed adopted to the retained original service after the intermediate exited, and the client returned the payload-requested natural exit124 with empty stderr. At the first payload check after client termination, all three retained original pidfds were terminal with fdinfo PID=-1. Product-domain and manager settlement were observed before fixture assistance. This was not a deadline-expiry test.

The exact-owned product cleanup completed, the unused fallback timer was cancelled, and the enclosing scope retired. Eleven fixture commands and seven inner cleanup commands returned zero. Fixture stage, ledger, proof and output evidence remain private. systemd control-group behavior can contribute to termination, so no exclusive product-reaper cause is claimed. Independent reviews agreed on this single observed case; Linux default dispatch remains disabled, issue2 stays open, and no performance or full-platform qualification follows.

## Windows early-startup diagnostic — 2026-11-17

The [complete private-image diagnostic dataset](windows-early-startup-profile-20261117-summary.json) retains all 40 slots, 20 paired contrasts and both order strata with exact rational statistics. The current-minus-reference paired median was +6.20465 ms from parent CreateProcessW return to the first Rust-entry stamp, and +6.86515 ms from that return to the stamp immediately before the guarded child CreateProcessW call (s2). The hardening bracket median was −0.09405 ms. All original payload first polls were terminal without assistance and all slot Jobs had zero active processes. Independent raw and arithmetic audits passed.

These are instrumented brackets containing scheduling and other work. Five adjacent components sum to the total within each slot; their paired medians do not add. The private pre-hardening stamps and disclosed feature/build differences prevent a production speed or security-parity conclusion, and the measurements do not establish a cause. The earlier authorization call and two offline-analysis failures remain recorded without rescoring. Exact raw custody stays private; the comprehensive public reproduction package and competitive acceptance remain incomplete.

## Windows rate-index candidate — 2026-11-17

The [BTreeMap rate-index diagnostic](windows-rateindex-btreemap-20261117-summary.json) changed one private Rust source file and removed the stock image’s static ProcessPrng and bcryptprimitives import in a matched default-feature build. All 300 unfiltered library functions and 47 focused guard, auto and battery functions passed. A preregistered fresh-path sample completed 32 excluded qualifications and 64 measurements across 16 pairs. Candidate minus stock had a +1.8411 ms paired median and +0.817096875 ms mean; the candidate was slower in ten pairs and faster in six. This is a built-image observation with substantial path and timing variation, not a demonstrated source speed win. The prototype was not adopted. The earlier failed identity check and offline analysis remain failed records. The corrected identity gate ran before capture; the corrected offline analysis used the unchanged capture. Exact custody remains private, and primary competitive acceptance is still open.

## Windows resource-link static refusal — 2026-11-18

The [private VERSIONINFO build-factor summary](windows-resource-link-static-refusal-20261118-summary.json) records two successful default-release builds from the same 943-file source set, with only the selected main resource link omitted in the private variant. Both complete archives were rehashed. All five generated resource files matched, but the strict PE gate refused the pair: the import-directory address and nonresource `.text`, `.rdata` and `.pdata` bytes differed. No guard timing or product test was run on this pair, and the metadata-free variant was not adopted. An earlier current-source default-versus-all-features static comparison differed only in timestamp and debug GUID bytes; it did not establish a speed effect.


## Linux held-original-service loss — 2026-11-18

One [held-service-loss Linux case](linux-refunit-service-loss-20261118-summary.json) passed. After the detached grandchild was adopted and the ordinary observer published a one-use READY record, the fixture sent SIGKILL9 through the retained original service pidfd before its fixed cutoff. The original client returned 125 with the 54-byte generic root-packet refusal. At its first completion check, sequential samples found the retained service and three payload pidfds terminal and the original domain empty before fixture assistance. These are sequential observations, and systemd control-group termination may have contributed. Exact-owned cleanup removed six product assets, including the authorization rule, plus the owned policy directory; the unused timer was cancelled and the enclosing scope retired. The superseded service-loss packet was never run, and an earlier local final-LF validator refusal remains a failed preflight record. This single case does not qualify the full Linux backend or performance; default Linux dispatch remains disabled and issue 2 stays open. Exact raw evidence remains private.


## Linux original-watchdog loss — 2026-11-18

One [held-original-watchdog-loss Linux case](linux-watchdog-loss-20261118-summary.json) passed its external safety-settlement checks. After the ordinary observer bound the original watchdog proof in a one-use READY record, the fixture sent SIGKILL 9 through the retained watchdog pidfd before the fixed cutoff, with the original service, owner, client, parent and grandchild still live. The client returned 125 with the 53-byte native-quarantine diagnostic. At the first client-completion check, sequential samples found the original service and four held payload/watchdog pidfds terminal and the original domain empty before fixture assistance. Exact-owned cleanup removed six product files, including the authorization rule, plus the owned policy directory; the unused timer was cancelled and the enclosing scope retired. The service task list was checked twice by the frozen actor but its raw names were not separately serialized. This observation does not prove an internal watchdog-only stop reason, native-verified settlement, exclusive product reaping, full Linux-backend qualification or performance. An unrun predecessor and three local admission failures remain preserved; this was one remote call with no retry. Raw evidence remains private.


## Windows SlotJob console-host custody — 2026-11-18

The [fixed Windows SlotJob custody control](windows-slotjob-conhost-custody-20261118-summary.json) returned exit 1 with empty stdout and stderr. The only executed cell ran `cmd.exe /c exit 0` under `NO_WINDOW`. The command’s retained handle signaled with exit 0, but its post-exit image query failed with Win32 error 31. The Job listed a distinct `conhost.exe` whose identity, creation time and membership verified. Its held handle returned `WAIT_TIMEOUT` before assistance and again immediately after the successful termination request and the aggregate Job count reached zero. The frozen cleanup check failed, so `DETACHED` did not run. A separate read-only check later found the recorded process identifier absent at open with Win32 error 87. That observation leaves the retirement time and cause unresolved. The two actual reviews preserve the failed result. No guard product ran, and the historical 24 assisted rows, the campaign verdict, the 69-case battery-family result and the 651-test suite result are unchanged.

### Windows observer component requalified; integrated phase refused — 2026-11-18

The unchanged native snapshot component passed one bounded current-dependency capture: 479 decoded rows, held observer/guard anchors, clean unload and a 133-to-133 handle baseline. The full snapshot wrapper took 29.3001 ms. Three independent actual audits accepted this narrow result. [Method, exact clock definitions, preserved preparations and receipt hashes](windows-native-observer-requalification-20261118-summary.json).

The subsequent original-observer trial stopped on its first prelaunch census: **57.1519 ms against the unchanged 50 ms limit**. All 13 process classifications were allowed. No phase Job, fixture, complete window or campaign slot was reached. Its native bridge took 29.6601 ms; the remaining 26.9082 ms combines original projection, per-process checks, file verification and scheduling. The single memory reading was also below the 4096 MiB floor; no complete host-admission window was scored. These observations identify a diagnostic target, not an exclusive API cause or a comparative speed result.

The earlier failed mock run and unexecuted source proposals remain preserved. The corrected observer, component error helpers and callback boundary controls passed 11, 6 and 2 checks respectively. Production Rust, checked build inputs, defaults and protection guarantees are unchanged. Observer qualification, speed acceptance and the comprehensive benchmark remain open. Exact raw records remain private; this summary and its hashes do not constitute the public academic benchmark package.

### Original observer operation profile — 2026-11-18

One preregistered, instrumented PRE-only sample refused the unchanged 50 ms gate at **59.0525 ms**. It retained 473 native records and 11 relevant rows, all with allowed classifications. All 35 input pins and 223 timing intervals passed the independent audits. Removing only the timing wrappers from the five instrumented functions reproduces their original statement ASTs. [Complete operation groups, raw receipt hashes and limits](windows-native-observer-requalification-20261118-summary.json).

The native provider took **33.2725 ms**; file verification contributed **22.3791 ms**. Its two path-metadata groups contributed 10.7059 ms, held-file metadata 1.3746 ms, and content reading/hash 3.6599 ms. The remaining 6.6387 ms includes open/close, signature checks, timer work and scheduling. Nested inclusive times overlap; their exclusive total is 58.1268 ms, with another 0.9257 ms outside recorded intervals. These are wall-clock localization observations, not isolated CPU or syscall costs.

This diagnostic omitted the Job warmup and had no phase Job, fixture, complete host-admission window or benchmark slot. Its single available-memory reading was 3605.4141 MiB, below the 4096 MiB floor. It cannot retrospectively apportion the earlier failed phase or establish a speedup. A bounded in-process overlap candidate is being prepared; no parallel runtime, adoption or protection change is established. All earlier failures and the corrected review erratum remain preserved.

### Four-worker reader: one PRE passed; full phase refused — 2026-11-18

The private candidate retains the original per-row checks, fixed snapshot order and 50 ms endpoint, with at most four bounded in-process workers. Ten reader controls and three exact phase-binding controls passed using real threads and fake process/file APIs. One native PRE census passed at **39.3993 ms**, with clean retirement of all workers and the native module. This is one-sample feasibility; differing epochs, populations and provider costs prevent a comparative speedup claim.

The subsequent original phase **failed**: two PRE censuses took **47.3899 ms** and **66.4043 ms**. The second exceeded the unchanged limit; no fixture, phase Job, complete resource window or benchmark slot was reached. All worker sets joined and module cleanup was clean. Native-bridge and post-bridge wall time both increased; no exclusive cause is established. Both memory points were below the unchanged 4096 MiB floor, without a completed admission window. [Counts, timing partitions, receipt hashes and limits](windows-native-observer-requalification-20261118-summary.json).

The failed phase remains preserved and will not be retried as the same attempt. The reader remains unqualified and private; production Rust, defaults and protection guarantees are unchanged. Competitive speed acceptance and the complete public benchmark package remain open.

### Basic-process API capability — 2026-11-18

One fixed standalone class-252 query returned **438 complete records**. Its query plus immediately following precise timestamp took **1.2603 ms**; decoding and output are outside that bracket. The positive parser case and all **21 malformed-buffer cases passed**. The earlier unexecuted strict-bounds draft remains preserved. [Observation, source identities and limits](windows-basic-process-feasibility-20261118-summary.json).

The [portable probe](../diagnostics/windows-basic-process/basic_process_probe.c) and [parser controls](../diagnostics/windows-basic-process/test_basic_process_parser.c) are committed as component reproduction tools. They do not run or repair the guard. The current observer decoder rejects the API's empty PID-zero name, so integration still needs a separately reviewed adapter and complete qualification. No Toolhelp speed comparison, observer admission or product improvement follows. Production Rust and defaults remain unchanged.

For independent reproduction, use a fresh directory containing those two files and an AMD64 Visual Studio Native Tools prompt. The recorded build used MSVC 19.51.36260 and SDK 10.0.28000.0; the sources assert the class and ABI. Choose an available guard executable for each finite whole-tree deadline, as illustrated below. The probe creates its output exclusively; use a fresh output filename and keep machine records private. These commands reproduce the component contracts, not historical timings or the full benchmark.

```text
process-tree-guard --timeout 60 -- cl /nologo /std:c11 /W4 /WX /O2 /MT basic_process_probe.c /Fe:basic_process_probe.exe /link /INCREMENTAL:NO /DYNAMICBASE /NXCOMPAT /Brepro kernel32.lib
process-tree-guard --timeout 60 -- cl /nologo /std:c11 /W4 /WX /O2 /MT test_basic_process_parser.c /Fe:test_basic_process_parser.exe /link /INCREMENTAL:NO /DYNAMICBASE /NXCOMPAT /Brepro kernel32.lib
process-tree-guard --timeout 15 -- test_basic_process_parser.exe
process-tree-guard --timeout 15 -- basic_process_probe.exe local-capability.jsonl
```

### Class-252 DLL: held cohort passed; original phase refused — 2026-11-18

The exact [native provider](../diagnostics/windows-basic-process/class252_provider.c) and [Python adapter](../diagnostics/windows-basic-process/class252_adapter.py) are experimental component tools. Their profile deliberately requires AMD64 and running build 26300. Nine fake-API controls passed, including interrupted setup/observation and a throwing release; unproved release retains its owner after one attempt. The native component held the guard and two fixed peers continuously, matched their identity/name/parent/creation fences across both providers, and released both modules cleanly. Each comparison returned 437 raw rows, including its explicit PID-zero representation. This proves only that held cohort, not whole-host or speed parity.

The subsequent original full phase **refused its first PRE census at 52.089 ms**, above the unchanged 50 ms cutoff. Its bridge took 14.7872 ms; 36.4992 ms followed the bridge. The adapter's 9.8866 ms after native return includes wire copying, raw evidence, validation and scheduling; it has no narrower clocks. Native query/timestamp and C decoding/copying occupied 0.5093 ms inside the native-call envelope. These nested spans cannot be added or compared across epochs as a speedup. All four worker lanes joined and the module released cleanly. No fixture, phase Job, complete resource window or benchmark slot was reached. [Counts, boundaries, source/receipt hashes and limits](windows-class252-provider-20261118-summary.json).

The raw point also had 3977.9492 MiB available and battery power; resource windows were not completed or separately scored. Every original gate remains. The failed attempt and rejected source/review preparations remain preserved. Production guard source and defaults are unchanged; the new provider is unqualified for adoption and competitive speed acceptance remains open. The standalone build instructions above describe the earlier executable, not this DLL.

## Linux adopted double-fork original deadline — 2026-11-18

One guarded Linux case passed. The original client exited 124 after its ten-second deadline and wrote the expected 54-byte LF-terminated notice. The first protected receipt showed the retained parent, intermediate, detached grandchild and original service terminal before fixture assistance. The original service and leaf cgroups had retired. The manager and socket retained their original identities, and the socket recorded exactly one new accepted connection with none remaining.

Normal cleanup removed six exact product files and the owned policy directory. The same guest clock proved the 65-second fallback timer was stopped more than 53 seconds before its earliest possible expiry. The owned outer scope retired. The earlier remote receipt-join refusal and local quote-preparation refusal remain failed. Linux stays disabled by default. This case leaves general escape coverage, performance acceptance and the complete public academic package open. [Scoped evidence and hashes](linux-refunit-doublefork-deadline-20261118-summary.json).

## Linux protected delegation-policy mode refusal — 2026-11-18

One fixed service-context case verified that the guard refused a root-owned delegation policy with mode `0664` and unchanged granting bytes. Before socket activation, the fixture read back the exact regular file and its protected parent chain. The original client exited `125` with empty stdout and the exact 82-byte bootstrap diagnostic. The payload sentinel was absent. The service manager reported exit status `125`, and the listening socket showed zero connections before cleanup. Cleanup removed the six owned assets and policy directory, the original cleanup timer was stopped before its earliest trigger, and the outer test scope retired. The source places the refusal before readiness. The runtime evidence covers this case only and did not hold the original service or cgroup. Linux default dispatch remains disabled; broader qualification and the public academic package remain open. [Summary](linux-protected-policy-mode-refusal-20261118-summary.json)

## macOS explicit Linux feature refusal — 2026-11-18

On native ARM64 macOS, Cargo returned 101 when asked to build the Linux separate-service feature. The build script emitted the expected GNU Linux target diagnostic, Cargo reported an unsuccessful build, and the only compiler artifact was the host build script. The separate retirement check confirmed scratch removal and an empty compiler process group. Two earlier attempts remain failed and are described in the [scoped result](macos-explicit-linux-feature-refusal-20261118-summary.json). macOS backend qualification and the deferred administrator tests remain open.

## Windows adjacent stdin-probe timing - 2026-11-19

Two matching local MSVC release builds completed six balanced pairs with configured affinity. All 12 launches passed the protection checks. The `a923fe5` build was faster in two pairs and slower in four against its parent `14976e4`. Its elapsed geometric mean was 28.83% higher, and the direction reversed by run order. The elapsed-time breakdown places the cumulative difference in the interval from resuming the guard thread through waiting for it to exit. That interval includes the payload, observation and shared-host scheduling. The formal speed requirement remains open under issue #7. [All six timings, build identities and limits](windows-adjacent-stdin-timing-20261119-summary.json)

## Full Windows correctness rerun after the PowerShell fixture repair - 2026-11-19

The Windows suite at `ec5f52b` completed all 651 discovered tests with **647 passes, four skips, zero failures and zero errors**. The six release images were built at `cf111ad` and verified before and after the rerun. The prior full run remains failed at 646 passes, four skips and one failure. The revised fixture kept the same PowerShell path and now requires a post-flush witness and the complete stdout line. The cause of the earlier empty capture remains unresolved. [Counts, skips, build identities and evidence hashes](windows-full651-20261119-summary.json)

## Linux x86-64 RefUnit denial before payload admission - 2026-11-19

In an offline x86-64 VM, the acknowledged separate-service client was denied `RefUnit` authorization. It returned 125 and emitted no payload marker. Before the fixture stopped the socket, the identified service had exited 125 with zero main and control PIDs. Its runtime directory was absent, and the matching cgroup was absent or empty. The fixture cleaned up and the guest powered off. This covers one CLI refusal. The caller exited, so this x86-64 case cannot establish cleanup with a live caller. Exclusive cleanup causality and broader Linux qualification remain open. [Bounded case and evidence hashes](linux-x64-refunit-refusal-20261119-summary.json)

## Linux ARM64 RefUnit denial with a live library caller - 2026-11-19

The acknowledged separate-service library call returned `125` after the VM refused `RefUnit` authorization. While the adapter still held the return value, both the original caller and its parent were alive. The service's HELLO matched systemd's invocation and main-process identities. The service had exited `125` with no active main or control process, and its runtime directory and cgroup were absent. The observer confirmed those facts 43.714 ms after opening the start gate, before releasing the caller or starting fixture cleanup. The adapter later exited normally. The fixture retired its scope and cancelled its unused fallback timer. This qualifies one delegated-library refusal case. [Scoped evidence and hashes](linux-arm64-live-library-refunit-20261119-summary.json)

## Portable suite census repair and native reruns - 2026-11-19

The first ARM64 Linux run collected 651 Python tests. It recorded 591 passes, 58 skips and two failures. Both failures traced to the same stale Rust source count, which appeared in three places. The documentation now reports 484 instead of 483. The ARM64 Linux rerun at `1512668` recorded **593 passes, 58 Windows-only skips, zero failures and zero errors**. Both formerly failing checks passed. The original failed run and the rerun retain separate journals and certificates.

On macOS ARM64, all 108 selected existing Python tests passed at `b9f0bf3`. The selection covered report checks, recorded benchmark calculations and output assertions. The two tested archives differed only in the census documentation. Both environments removed their test scratch directories, and the Linux test scopes retired. [Results, selections and evidence hashes](portable-census-repair-20261119-summary.json)

## Current Windows x64 release testkit suite - 2026-11-19

A fresh MSVC release build of `0470a17` supplied all six test images. The bounded Windows run completed the full 651-test Python collection with **647 passes, four expected skips, zero failures and zero errors**. The previously failing partial-output timeout check passed with the complete line and post-flush witness. Independent checks reconciled all test identities and verified the six images and all 1,001 tracked archive files. The first file-set audit flagged four synthetic observer markers in the isolated target directory. The follow-up verified the exact generated files separately. [Build identities, outcomes, skips and evidence hashes](windows-current-full651-20261119-summary.json)

## Linux delegated-call systemd connection lifetime - 2026-11-19

The client now closes its invocation-owned systemd connection before returning the library result. The existing bounded normal and cancellation joins still perform their original checks. A verified `UnrefUnit` remains part of a joined result. In one authorized ARM64 VM call, the broker identified the caller's connection while the payload ran. After a normal return, that exact connection was gone on the same broker while the original caller, parent and returned result remained live. The matching service runtime directory and cgroup were absent before fixture assistance. All 12 existing native client tests passed. [Scoped runtime, build and evidence hashes](linux-call-local-systemd-bus-20261119-summary.json)

## Linux passive wait signal recovery - 2026-11-19

The passive socket wait retries `EINTR` through its existing loop and recomputes the remaining time from the original absolute deadline. On ARM64 Linux, the native readiness control observed seven interruptions and still received the expected byte. The expiry control observed 27 interruptions and returned the deadline error before the late byte became ready. The invalid-descriptor check still refused the native flags. All 12 existing client tests passed in the instrumented native test build, and the test scope retired. The earlier manifest refusal remains recorded separately. [Native evidence and exact inputs](linux-passive-wait-eintr-20261119-summary.json) | [Linux signal documentation](https://man7.org/linux/man-pages/man7/signal.7.html)

## macOS portable benchmark checks - 2026-11-19

The selected ordinary-user ARM64 macOS run passed all 136 existing offline tests with zero failures, errors or skips. This adds 28 tests over the earlier macOS selection, including plan construction, pricing provenance, recorded run outcomes and campaign completeness accounting. The native journal matched all 136 test methods in the archived source, and the runner reported scratch removal. This qualifies the selected harness checks. macOS backend and administrator qualification remain open. [Selections, source commit and receipts](macos-selected-portable-20261119-summary.json)

## Linux socket readiness at the deadline - 2026-11-19

A bounded ARM64 comparison used real ready poll events on owned socket pairs and a test-only pause before the readiness decision. Both variants accepted early readiness. With the pause extending past the original deadline, the old branch still accepted readiness and the patched branch reported deadline expiry. The byte stayed readable in every case. All 12 existing client tests passed. This qualifies the passive wait's decision at its clock sample. Linux backend qualification remains open. [Method, results and evidence pins](linux-ready-cutoff-20261119-summary.json)

## Linux library cleanup after a missing executable - 2026-11-19

On ARM64 Linux, one ordinary delegated-library call returned 125 with the settled native error for a missing executable. It reported no timeout. Systemd matched the original service and reported terminal exit 125. The runtime directory and cgroup were absent while the caller, parent and returned outcome remained live. The observer found no caller connection on the same broker. Exact fixture teardown passed, the scope retired and the fallback timer stayed unused. Failed-join behavior and full Linux qualification remain open. [Method, outcomes and evidence pins](linux-library-settled-exec-error-20261119-summary.json)

## Linux library deadline and natural exit 124 - 2026-11-19

Two ordinary delegated-library calls on ARM64 Linux returned 124. The command that exited naturally carried no timeout cause. The command stopped at its original deadline carried the typed terminal-timeout result and the matching original deadline in the native record. For each, the original caller and parent remained live with the result held while the service was terminal, its runtime directory and cgroup were absent, and the same broker showed no residual caller connection. Fixture cleanup passed and the fallback timer stayed unused. [Both results, timing endpoints and hashes](linux-library-exit124-pair-20261119-summary.json)

## Linux client settlement polling under interruption - 2026-11-19

The old Linux client settlement wait treated an interrupted poll as terminal. The patch sends that interruption back to the same bounded loop for another service and domain observation. On ARM64, an owned-socket control with an actual caught signal made the old wait return errno 4. The patched wait accepted timely readiness after seven interruptions and still observed its original cutoff in the late-readiness case after 24 interruptions. All 12 existing client tests passed. This qualifies the polling component. Full service settlement under interruption remains unverified. [Method, times and evidence hashes](linux-settlement-poll-eintr-20261119-summary.json)

## Linux live service join under a caught signal - 2026-11-19

An ARM64 delegated-library diagnostic recorded actual errno 4 in the live settlement helper. It then completed the join and returned the command's natural exit 7 with no error or timeout. The caller, parent and returned outcome remained live while the matching service was terminal, its runtime directory and cgroup were absent, and the same broker showed no caller connection. A private service build requested a 300 ms pause after sending its settled result so the signal could reach the wait. The sender joined and the original signal state was restored. Fixture teardown passed and the fallback timer stayed unused. [Diagnostic changes, outcomes and evidence hashes](linux-live-settlement-signal-20261119-summary.json)

## Windows AUTO directory reuse - 2026-11-19

The AUTO owner walk now passes its captured Windows directory to native image mapping and the system-boundary check. The direct and snapshot paths share that value. This removes up to two redundant directory queries in the unopened-boundary fallback. The release library suite passed all 301 tests, including the native image mapping and strict boundary checks. The operation count does not establish a timing gain. Manual-mode speed acceptance remains open. [Source identities and validation](windows-auto-directory-reuse-20261119-summary.json)

## Windows Python source archive - 2026-11-23

The Windows Python run used a Git archive created with `core.autocrlf=true`. Git converted applicable text files to CRLF in that archive. [Run summary and recorded source hash](windows-python-readiness-20261123-summary.json)

From a clone that contains the recorded commit, recreate the source archive with this command.

```sh
git -c core.autocrlf=true archive --format=tar --output=source.tar 0358129d1fe560cb965257f507aefd28d2c3e43f
```

The command reproduced the recorded 23,275,520-byte archive with SHA-256 `849fc19f4787fed4bfe79762f1467d340243c284a65173e81ae2199c27f47fd3`.

## Windows laptop A013 incomplete campaign - 2026-11-25

The preregistered A013 attempt stopped at the 1 GiB emergency physical-memory reserve after 630 of 1,680 planned measured items settled. Its original process returned 1, without a deadline expiry; the recorded abort drained its phase Job from six active processes to zero. No pricing rows were produced. The incomplete prefix establishes no final comparison, parity or winner. The opportunity is consumed and will not be retried, rescored, pooled or stitched into another attempt. Per-process memory history was not captured, so the cause of the host-wide memory decline remains unassigned. [Coverage, qualification links and retained receipt hashes](windows-laptop-a013-incomplete-20261125-summary.json)

## Windows returning-library handle isolation - 2026-11-25

Returning library launches now restrict incoming inheritance to the selected standard-handle duplicates. Five native stream layouts passed exact byte, caller-handle preservation and unrelated-event isolation checks. Windows-generated console defaults were verified for unsupplied slots. All 301 library tests and the selected return-code, deadline, owner-loss and shell checks passed. Final Clippy passed with existing repository warnings; the new test-only warning was removed. Earlier failed compilation and test assertions remain recorded. Both independent Sol reviewers approved the same final implementation with zero unresolved objections. This selection establishes no performance result or new interactive-console qualification. [Source identities, separate validation phases, failed attempts and receipt hashes](windows-library-handle-isolation-20261125-summary.json)

## Windows verified member waits and cleanup deadline - 2026-11-25

Cleanup now bounds complete Job PID capture, verifies each retained process against the held Job, and shares one absolute five-second confirmation deadline with the original-child wait. It retains member handles before termination and still requests the owned Job kill after capture failure or expiry. The final selection passed 307 library tests, both unchanged slow-descendant cases, and the targeted library, owner-loss and shell checks. Clippy passed with existing warnings and none on changed lines. Both independent Sol reviewers approved the same implementation and results with zero unresolved objections. A rejected termination-first candidate failed both slow-descendant checks; its source and receipt hashes remain available. No kernel-cause, speed or complete benchmark claim follows. [Qualified repair and failed-attempt evidence](windows-cleanup-member-deadline-20261125-summary.json) | [Rejected source patch against the recorded prior commit](windows-cleanup-rejected-postkill-20261125.patch)

## Feature-free Windows release build and selected readiness - 2026-11-25

Source `bed29a8` produced five release executables with no enabled features and a separate release testkit. All staged copies matched their Cargo artifacts. The selected four compiler/linker/tool pins matched the earlier stock build; 1,171 tracked file hashes stayed unchanged during the build. The release main then passed the existing large- and small-descendant timeout/normal checks and wrapper-death Job-close check using the pinned debug harness and debug fixture. Both Sol reviewers independently accepted those build and functional results. The separate release fixture, other runtime roles, full battery and speed remain outside this selection. [Feature records, exact binaries, commands and receipts](windows-feature-free-release-bed29-20261125-summary.json)

## Windows endpoint source classification

Two independent reviewers approved the completed source-group classification of the retained repaired reference and qualified production source bed29a8. The audit accounts for all 590 reference and 1,841 current named inventory items. It establishes neither a slowdown cause nor speed parity. The reference rebuild remains ineligible after G28, and the incomplete A013 attempt remains failed. [Scope, findings and review identities](windows-endpoint-classification-20261125-summary.json).

## Same-image Windows startup diagnostic

A single fixed 20-pair diagnostic completed all 40 launches of the same feature-free production executable. Native original-process waits, exact output and cleanup checks passed. All observations, including the slower first launch, are retained. These are descriptive repeatability data; no speed acceptance or competitive comparison was evaluated. [All launch times, predeclared analysis and limits](windows-same-image-startup-20261125-summary.json).

## Enforcement-order readiness blocker

A subsequent source review withheld deadline-ordering readiness for the current cleanup implementation and a proposed reference port. Earlier passing focused tests and the same-image diagnostic remain unchanged; they do not clear this protection issue. [Current finding, required repairs and primary API sources](windows-enforcement-order-readiness-20261125.json).

## Windows extension stop seal

The seven-file repair at 2ec5bc4 seals post-selection grant authorization without waiting for extension state, validates exact pending holds before reply submission, and records vetoes as withdrawals. All 312 library tests and five selected integration functions passed; all six work steps joined successfully. Earlier source drafts and the unchanged cleanup blockers remain recorded. This is focused correctness qualification, not full readiness or speed acceptance. [Scope, source identities and results](windows-extension-stop-seal-20261125-summary.json).

## Windows prepublication deadline selector

The six-file repair at 0788c87 checks the initial base deadline without taking State, with audit maintenance in the existing monitor and request paths. All 316 library tests and five selected integration functions passed; six original work-step handles joined successfully. The record preserves the partial scope, audit scheduling differences and unchanged populated-state/cleanup blockers. [Source identities and focused results](windows-prepublication-selector-20261125-summary.json).

## Current feature-free Windows release

Code 0788c87 produced five feature-free release programs and a separately built testkit. All original build steps joined successfully, and 1,177 tracked file hashes stayed unchanged. The release main passed three existing cleanup integration functions using the pinned current debug harness and its debug fixture. These results preserve the unresolved enforcement-order and populated-state blockers; they contain no timing or full-readiness claim. [Exact artifacts, feature records, selected checks and receipt hashes](windows-feature-free-release-0788-20261125-summary.json).

## Windows native ABI and token fixes

The four-file repair at dea8b5e fixes the 32-bit Job-list layout and token-query failure allocation, and repairs a two-line PE decoder in the existing test harness. Both architectures passed 316 native library tests. A separate follow-up passed G96 and G56 on both targets, G28 on x64, and both Clippy invocations, with warnings retained. Earlier failed batches remain failed and recorded. General cleanup readiness and performance remain open. [Source mapping, outcomes and preserved failures](windows-native-abi-token-20261125-summary.json).

## Linux setup and execution outcome repair build - 2026-11-30

The repaired source completed 45 native build and inspection commands, including the extracted Cargo package and downstream static link. The original local collector remains failed because it selected an obsolete inventory field. A separate offline audit verified the retained command streams, package members and ELF identities without rerunning the build. Neither target program was executed, so native regression qualification remains pending. [Build-only evidence, collector failure and audit](linux-setup-exec-classification-build-20261130-summary.json)

## Windows full-suite attempts - 2026-11-30

The fresh local private-station batch remains failed and incomplete: 325 library functions passed; guard integration passed 81 and failed 3; 94 further integration functions were not reached. The complete hosted CI attempt reported 502 passes and one G60 thread-access failure across the library and four integration suites. G95 and G103 remained conditional. The separate library process reported enabled debug privilege; the failed G60 observer did not record its own token. Neither attempt establishes broad readiness or performance. [Local attempt](windows-current-integration-20261130-summary.json); [original hosted failure](windows-hosted-integration-20261130-failed-summary.json).

## Linux ordinary missing-executable control - 2026-11-30

The repaired ordinary component passed the existing native x86-64 missing-executable control, reporting ExecRefused(2), joining the original caller at exit 125 and retiring the observed cgroup and deployment before the unused fallback. The earlier compile collector failure remains preserved. Setup-failure classification, default activation and performance remain unqualified. [Native control and receipt hashes](linux-exec-outcome-enoent-20261130-summary.json).

## Windows hosted native suites - 2026-11-30

The corrected G60 test context passed in the complete hosted x64 run: 325 library and 178 integration functions reported zero failures. All eight held workers denied the two required access rights under the verified privilege-disabled token; the ambient token had debug privilege enabled. G95 and G103 remained opt-in and unasserted. Earlier local and hosted attempts retain their failed outcomes. This scoped correctness result establishes no speed or broad natural-cleanup claim. [Passed suites, conditional scope and receipt hashes](windows-hosted-integration-20261130-pass-summary.json).

## Current Windows competitor campaign - 2026-11-30

The prospective protocol binds the fresh feature-free image and all existing 1,940 slots plus 54 prices. Its targeted G60 prerequisite passed. The full capture has not started; speed acceptance remains open. [Protocol](windows-current-competitors-20261130-protocol.md); [exact-image prerequisite](windows-feature-free-g60-20261130-summary.json).

The capture completed all slots and prices. Its verdict remains incomplete: 58 findings and one failed freeze gate. The guard had the lowest median in three latency groups; NO_WINDOW fast lost by 0.8676 ms. Resource comparisons and partial trees remain. All pricing records were rejected by the frozen checker. [Summary](windows-current-competitors-20261130-summary.json), [all slots](windows-current-competitors-20261130-slots.jsonl), [all prices](windows-current-competitors-20261130-pricing.jsonl).

## Detached phase diagnostic - 2026-11-30

All 16 diagnostic runs qualified. The eight profiles returned from one native wait each, with little main-thread cycle work in that bracket. Process creation dominated measured thread cycles; no removable operation was identified. The patch is private instrumentation and was not applied to the product. [Summary](windows-detached-thread-phase-20261130-summary.json), [data](windows-detached-thread-phase-20261130-relative.csv), [overlay](windows-detached-thread-phase-20261130.patch.json).

## Compiler policy diagnostic - 2026-11-30

All 66 exposures completed. O2 matched medians were lower, but directions reversed in preregistered strata and DETACHED CPU median was higher. O3 remains. [Summary](windows-opt2-opt3-20261130-summary.json), [all observations](windows-opt2-opt3-20261130-observations.csv).
