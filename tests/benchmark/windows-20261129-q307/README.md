# Windows exploratory capture, 2026-11-29

The PC run recorded all 1,940 slots and 54 pricing observations. The frozen verdict is **incomplete**, with 52 standing findings, zero failed freeze gates and one unevaluated freeze gate. This capture does not qualify comparative speed or native cleanup readiness.

## Results and data

- [Summary](../../evidence/windows-current-competitors-q307-20261129-summary.json)
- [All 1,940 slots](../../evidence/windows-current-competitors-q307-20261129-slots.jsonl)
- [All 54 prices](../../evidence/windows-current-competitors-q307-20261129-pricing.jsonl)

| Context and workload | Guard | nuewframe 1.0.0 | ProcessKit 0.3.4 | SysPrims 0.5.1 |
|---|---:|---:|---:|---:|
| NO_WINDOW fast | 54.95465 ms (90/90) | 55.43065 ms (90/90) | 92.02880 ms (90/90) | 59.60765 ms (90/90) |
| NO_WINDOW kill | 2103.68480 ms (90/90) | No eligible timing (0/90) | 2176.94835 ms (90/90) | 2124.68915 ms (90/90) |
| DETACHED fast | 62.95795 ms (90/90) | 181.17835 ms (90/90) | 212.07840 ms (90/90) | 202.25040 ms (90/90) |
| DETACHED kill | 2088.66710 ms (90/90) | No eligible timing (0/90) | 2159.83615 ms (90/90) | 2114.04410 ms (90/90) |

The table uses measured slots with outcome ok. The guard has the lowest eligible marginal median in each group. In NO_WINDOW fast, its marginal median is 0.476 ms lower than nuewframe’s. Joining the same planned repetition numbers gives a median guard-minus-nuewframe contrast of +1.3003 ms, with the guard faster in 41 and slower in 49. Global randomization did not assign these repetitions to paired timing blocks. The contrast is descriptive and supplies no equivalence or consistent advantage claim.

The guard passed the frozen oracle on all 180 measured kill slots and matched both expected streams in all 180 measured fast slots. Nuewframe had survivors in all 180 measured kill slots. The guard also had one detached deep-40 infrastructure row that published 35 of 40 descendants. It returned 124 and the probe reported no survivor among observed descendants. The full tree remains unqualified. Forced outer Job drain happened in 45 guard slots and earns no natural-cleanup credit. Recorded successful-slot elapsed time includes in-path checks, including kill and scale survivor probes. The later outer SlotJob drain is outside that interval.

The 52 findings include rival and infrastructure outcomes, floor disagreement, and gate or profile findings. The resource comparison covers arm processes only. Across 144 compared counter units, it found 28 failing cells and 63 failing ranks: 27 CPU cells with 62 ranks and one peak working-set cell with one rank. Two control floors disagree in both contexts, so no floor correction is applied. Pricing contrasts are descriptive. The owner probe’s loaded shape launches a guard child, while the baseline uses direct Popen, so the contrast does not isolate owner verification.

## Reproduce the workload

Use a fresh private execution workspace on x64 Windows and Python 3.12.10. The original whole-tree deadline was 6,920 seconds. The run selected four logical processors with mask 0xf000 and used no CPU or RAM admission check. A different host, parent chain, path or epoch creates a new experiment.

- Stage the exact supplied process-tree-guard.exe and testkit.exe. Use controller.exe solely as the finite outer launcher. The subject is the feature-free q304 executable. A bit-identical source rebuild of the retained workload fixture is unestablished.
- Obtain the [ProcessKit and nuewframe inputs](../competitors-001/bins) and [official SysPrims 0.5.1 input](../competitors-002/sysprims-0.5.1) with their upstream licenses. Verify their digests and versions against the summary and supplied identity record.
- Use the supplied controller-source tree with the 11 isolated source inputs and the reviewed report wording correction. The predecessor frozen-laptop_launch.py.txt is retained for provenance. Direct mode does not call that module.
- In campaign-template.json, bind GUARD, PROCESSKIT, NUEWFRAME, SYSPRIMS, TESTKIT, SYSTEM_CMD, PROBE and PEER_IDENTITY_RECORD placeholders to absolute local paths. Use the supplied probe.py and the Windows System32 cmd.exe. Keep seed 20261029 and the kill fixture CREATE_NO_WINDOW flag 134217728. Record the rendered configuration hash.
- From the new execution root, use existing quiet Windows error mode and affinity 0xf000. Put the pinned Python directory first on PATH. Clear RUST_LOG and LLVM_PROFILE_FILE. Set PYTHONDONTWRITEBYTECODE=1 and PYTHONPYCACHEPREFIX to a fresh absent path for children. Under the 6,920-second outer guard, run python -I -S -B -X pycache_prefix=<same fresh path> <absolute harness.py> run --config <rendered config> --out <fresh output root>. Capture native stdout and stderr and retain each original partial result. Use the repository process deadline wrapper for every command. Keep full mode.
- Read run.json, observations.jsonl, pricing-observations.jsonl, claim-ledger.json and report.txt together. A native zero exit confirms completion. Use the frozen verdict for formal qualification.

## Recompute the statistics

Use measured rows with outcome ok for latency medians. Keep all outcome classes and forced drains in counts. Use admitted pricing items with ok rows, group by item and repetition, and subtract baseline elapsed time from loaded elapsed time. The exported stamp records the frozen item-level checker result on private inputs. The export omits the withheld stamp fields, original process identities, host paths, clocks and log details, so it cannot reproduce the complete verdict.

The [sanitized verdict replay](verdict-replay/README.md) supplies the additional privacy-filtered inputs and reproduces the full incomplete verdict with the frozen report.
