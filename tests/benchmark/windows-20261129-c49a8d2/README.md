# Windows exploratory capture — c49a8d2, 2026-11-29

This is a complete capture of 1,940 planned slots and 54 pricing observations. The frozen report remains **incomplete**. Speed acceptance, Windows cleanup readiness and the final certifying package remain open.

The guard met all 420 measured slot expectations. Its fast NO_WINDOW median was 1.1688 ms slower than nuewframe. These are successful-slot medians, with 90 observations in each populated cell:

| Process context / workload | Guard | ProcessKit 0.3.4 | nuewframe 1.0.0 | SysPrims 0.2.4 |
|---|---:|---:|---:|---:|
| NO_WINDOW fast, ms | 55.47195 | 90.04030 | 54.30315 | 57.81565 |
| DETACHED fast, ms | 58.59420 | 218.52825 | 200.91605 | 222.75115 |
| NO_WINDOW kill, ms | 2116.15890 | 2174.97625 | — | 2124.13825 |
| DETACHED kill, ms | 2092.03255 | 2184.67030 | — | 2112.32395 |

Nuewframe has no eligible kill latency: all 180 measured kill cases recorded a surviving descendant under the shipped probe. Another 24 measured scale cases had that outcome. ProcessKit had two infrastructure failures and SysPrims one; their incomplete deep-40 trees published 37/40, 34/40 and 38/40 descendants. A false survivor flag for those subsets does not clear the missing descendants.

The guard's 45 forced outer Job drains (6 warmup malformed, 21 measured fast and 18 measured malformed, all NO_WINDOW) earn no natural-cleanup credit. The member requiring the drain was not identified. All 1,940 recorded final outer Job counts were zero.

The strict resource comparison found 83 failing CPU ranks across 26 cells and no failing peak-working-set ranks. Those counters describe the arm process, not its descendants. Both floor comparisons disagreed. Pricing contrasts remain descriptive. The 41 standing report findings include competitor failures and measurement qualifications; they are not 41 guard failures. No equivalence, universal winner, source-change cause or physical component price is established.

SysPrims 0.5.1 was released on November 23. This frozen 0.2.4 result is retained; a prospective 0.5.1 comparison remains required.

## Inputs and data

- [Summary and identities](../../evidence/windows-full-campaign-20261129-summary.json)
- [All 1,940 slot projections](../../evidence/windows-full-campaign-20261129-slots.jsonl)
- [All 54 pricing projections](../../evidence/windows-full-campaign-20261129-pricing.jsonl)
- process-tree-guard.exe is the exact feature-free measured subject, built from c49a8d254422afb9bfaafbea39bdaf6ae5b19b71.
- controller.exe is the earlier canonical guard used only as the independent finite launcher.
- testkit.exe is the exact retained workload fixture. A bit-identical source rebuild of this fixture is not established here.
- frozen-laptop_launch.py.txt preserves the one selected staged Python module that differed from c49a8d2. The direct campaign does not use its laptop launch path. Restore it only inside a fresh reproduction workspace.
- The three exact outside binaries remain in [competitors-001/bins](../competitors-001/bins), with their original upstream licenses. This repository's LICENSE and NOTICE cover its own build outputs.

The summary pins these bytes. It also gives the original private journal/report hashes and all 19 selected Python source hashes. The remaining selected Python sources match c49a8d2; raw paths, process/file IDs, absolute clocks, host identifiers and unrestricted error text are withheld.

These projections support recomputing numeric summaries and the recorded pricing inclusion decisions. They cannot independently re-prove raw launch/identity custody, original streams, survivor identity, construction stamps or the entire strict certification ledger. The direct protocol retained output hashes, lengths and match flags rather than all stream bytes. The private records remain necessary for those audits.

## Short data verification

Run from the repository root, with Python 3.12.10 available as python. This checks the published arithmetic without launching a product workload. The controller supplies a 30-second whole-tree deadline.

~~~powershell
$check = @'
import json, statistics
from pathlib import Path
rows = [json.loads(s) for s in Path("tests/evidence/windows-full-campaign-20261129-slots.jsonl").read_text(encoding="utf-8").splitlines()]
assert len(rows) == 1940
measured = [r for r in rows if r["kind"] == "measured"]
assert len(measured) == 1680
for context in ("NO_WINDOW", "DETACHED"):
    for path in ("fast", "kill"):
        for arm in ("guard", "processkit", "nuewframe", "sysprims"):
            values = [r["elapsed_ms"] for r in measured if r["context"] == context and r["path"] == path and r["arm"] == arm and r["outcome"] == "ok"]
            print(context, path, arm, len(values), statistics.median(values) if values else None)
print("guard forced drains:", sum(r["arm"] == "guard" and r["slot_job"]["terminated"] for r in rows))
'@
$payload = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($check))
& .\tests\benchmark\windows-20261129-c49a8d2\controller.exe --timeout 30 -- python -B -c "import base64;exec(base64.b64decode('$payload'))"
if ($LASTEXITCODE -ne 0) { throw "Data verification failed" }
~~~

Campaign repetitions are not pairs between products. Group slot data by kind, arm, process context, workload and variant. Use only outcome=ok for the successful-slot latency table, while retaining every other outcome in the outcome totals. For resource distributions retain the planned measured population and its qualifications.

Pricing has actual baseline/loaded pairs: group by item and rep, subtract baseline elapsed_ms from loaded elapsed_ms, then take the median of the nine differences. This is not the difference of the two groups' medians. Each exported item_stamp_admitted value attests to the unchanged validator's result on the full private records; the export cannot independently revalidate the withheld stamps.

## Re-execute the workload

Use a licensed x64 Windows host, Python 3.12.10, Git and the supplied exact binaries. The original environment was Windows-11-10.0.26300-SP0 on AMD64 Family 26 Model 96 Stepping 0. Four logical processors were selected by mask 0xf000. They were not reserved exclusively. A different host, path, parent chain, OS, mask or epoch produces a new experiment, not the historical milliseconds. No idle-CPU or RAM admission was used. The captured staged configuration differs from canonical c49a8d2 in both the guard path and the kill fixture's CREATE_NO_WINDOW flag (134217728); the reconstruction below restores both.

The commands below create a fresh temporary execution copy. They do not change the canonical checkout, install hooks or start a service. Keep the original mask only where those logical processors exist; record any changed mask. Retain each run and its failures.

~~~powershell
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
. .\tests\support\windows-error-mode.ps1
$bundle = (Resolve-Path .\tests\benchmark\windows-20261129-c49a8d2).Path
$controller = Join-Path $bundle 'controller.exe'
$python = (Get-Command python -CommandType Application).Source
$work = Join-Path $env:TEMP ('ptg-repro-' + [Guid]::NewGuid().ToString('N'))
$null = New-Item -ItemType Directory -Path $work
$archive = Join-Path $work 'runner.zip'
& $controller --timeout 30 -- git archive --format=zip --output $archive c49a8d254422afb9bfaafbea39bdaf6ae5b19b71 -- tests
if ($LASTEXITCODE -ne 0) { throw 'Source export failed' }
Expand-Archive -LiteralPath $archive -DestinationPath $work
Copy-Item -LiteralPath (Join-Path $bundle 'frozen-laptop_launch.py.txt') -Destination (Join-Path $work 'tests/campaign/laptop_launch.py')
$build = Join-Path $work 'tests/build'
$null = New-Item -ItemType Directory -Path (Join-Path $build 'competitors') -Force
Copy-Item -LiteralPath (Join-Path $bundle 'process-tree-guard.exe') -Destination $build
Copy-Item -LiteralPath (Join-Path $bundle 'testkit.exe') -Destination $build
foreach ($name in @('processkit-cli.exe', 'timeout.exe', 'sysprims.exe')) {
    Copy-Item -LiteralPath (Join-Path (Split-Path $bundle -Parent) ('competitors-001/bins/' + $name)) -Destination (Join-Path $build 'competitors')
}
$cfg = Get-Content -LiteralPath (Join-Path $work 'tests/campaign-sysprims-fast-warn.json') -Raw | ConvertFrom-Json
$cfg.arms.guard.executable = 'build\process-tree-guard.exe'
$cfg.children.kill.args[1] = '134217728' # Captured CREATE_NO_WINDOW fixture flag
$record = [ordered]@{}
foreach ($arm in @('processkit', 'nuewframe', 'sysprims')) {
    $entry = $cfg.competitor_identities.$arm
    $record[$arm] = [ordered]@{ binary=$entry.binary; version=$entry.version; sha256=$entry.sha256 }
}
$utf8 = [Text.UTF8Encoding]::new($false)
[IO.File]::WriteAllText((Join-Path $work 'tests/campaign-repro-20261129.json'), ($cfg | ConvertTo-Json -Depth 100), $utf8)
[IO.File]::WriteAllText((Join-Path $build 'competitor-identities.json'), ($record | ConvertTo-Json -Depth 20), $utf8)
$env:PTG_REPRO_PYTHON = $python
$run = @'
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Diagnostics.Process]::GetCurrentProcess().ProcessorAffinity = [IntPtr]61440
. (Join-Path $PSScriptRoot 'tests/support/windows-error-mode.ps1')
$python = $env:PTG_REPRO_PYTHON
$env:PATH = [IO.Path]::GetDirectoryName($python) + ';' + $env:PATH
Remove-Item Env:RUST_LOG -ErrorAction SilentlyContinue
Set-Location -LiteralPath $PSScriptRoot
& $python -B tests/campaign/harness.py run --config tests/campaign-repro-20261129.json --out full-results 1> campaign.stdout 2> campaign.stderr
exit $LASTEXITCODE
'@
$runPath = Join-Path $work 'RUN.ps1'
[IO.File]::WriteAllText($runPath, $run, $utf8)
$invocation = "& '" + $runPath.Replace("'", "''") + "'"
$b64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($invocation))
& $controller --timeout 6920 --shell powershell --command-b64 $b64
$native = $LASTEXITCODE
Write-Output ("launcher exit: " + $native + "; retained workspace: " + $work)
~~~

Verify executable hashes against the summary before execution. The existing full runner also checks frozen competitor hashes and versions. Do not substitute the --reduced plan prefix: it changes containment and is not this complete comparison. Read run.json, observations.jsonl, pricing-observations.jsonl, claim-ledger.json and report.txt together. Exit 0 alone does not mean a complete campaign, speed acceptance or confirmed natural cleanup.

The subject build recipe is in the summary. It used Rust 1.98.1, MSVC 14.51.36231 and Windows SDK 10.0.28000.0, release opt3/LTO/one codegen unit/abort/strip with no features. Rebuilding from source need not produce the retained PE bytes.
