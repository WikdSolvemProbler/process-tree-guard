# Windows exploratory capture — dadde440, 2026-11-29

The direct PC run collected all 1,940 slots and 54 pricing observations. The frozen report remains **incomplete**. Read the linked summary for outcome counts, qualified timing and resource comparisons, and the limits of the survivor observations. Forced outer Job drains earn no natural-cleanup credit. Windows cleanup readiness, comparative speed acceptance and certification remain open.

## Inputs and data

- [Summary and identities](../../evidence/windows-current-competitors-20261129-summary.json)
- [All 1,940 slot projections](../../evidence/windows-current-competitors-20261129-slots.jsonl)
- [All 54 pricing projections](../../evidence/windows-current-competitors-20261129-pricing.jsonl)
- process-tree-guard.exe is the exact feature-free uninstrumented subject built from dadde4405add71a76f27bc6c52d3acd813a9c528. No PGO binary was used.
- controller.exe is the exact earlier guard used solely as the independent finite launcher.
- testkit.exe is the exact retained workload fixture. A bit-identical source rebuild of the fixture is unestablished.
- frozen-laptop_launch.py.txt is the exact selected staged Python module. Restore it only in a fresh reproduction workspace. The direct campaign leaves its laptop launch path unused.
- The original [ProcessKit 0.3.4 and nuewframe 1.0.0 inputs](../competitors-001/bins) and the [official SysPrims 0.5.1 input](../competitors-002/sysprims-0.5.1) are separate published packets with their original upstream licenses. This repository's LICENSE and NOTICE cover its own build outputs.

| Packet file | Bytes | SHA-256 |
|---|---:|---|
| `process-tree-guard.exe` | 848384 | `6603772de4fce5dbd23881ec3ff7a944f1302239a310a8056ba6b5609cd2ce92` |
| `controller.exe` | 826368 | `c1597d589dbf4c59e533ddb93f3c69cf4a3627a038f5f0b23151eef630062384` |
| `testkit.exe` | 630272 | `346ca22737701fb5e2a7188d0ad9aadca07a496984ca83c7e34747997324f8a3` |
| `frozen-laptop_launch.py.txt` | 27604 | `61f5c8ccdeda55c14868a41c0d6415bf26a9a0848d465d528b46041080753d68` |

The measured runner used the frozen staged report source. Export the exact runner base at 45a4c493b9a03989e13c41b58137a3bc0c813b25 and restore the frozen launcher module supplied here. Five archived text inputs differ from the measured staging bytes only in line endings. The summary pins the measured files. The subsequent three-line report wording correction is separate from the original capture. This guide uses the original wording and leaves its qualification findings intact.

The public projections support recomputation of numeric summaries and pricing inclusion decisions. Original journals, paths, process and file identities, absolute clocks, and raw error details remain private. The direct protocol records output hashes, lengths and match flags. Those fields do not reproduce every original stream, runtime identity, construction stamp, or the entire strict certification ledger.

## Short data verification

Run from the repository root, with Python 3.12.10 available as python. This checks the published arithmetic without launching a product workload. The controller supplies a 30-second whole-tree deadline.

~~~powershell
$check = @'
import json, statistics
from pathlib import Path
rows = [json.loads(s) for s in Path("tests/evidence/windows-current-competitors-20261129-slots.jsonl").read_text(encoding="utf-8").splitlines()]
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
& .\tests\benchmark\windows-20261129-dadde440\controller.exe --timeout 30 -- python -B -c "import base64;exec(base64.b64decode('$payload'))"
if ($LASTEXITCODE -ne 0) { throw "Data verification failed" }
~~~

Campaign repetitions are not pairs between products. Group slot data by kind, arm, process context, workload and variant. Use only outcome=ok for the successful-slot latency table, while retaining every other outcome in the outcome totals. For resource distributions retain the planned measured population and its qualifications.

Pricing has actual baseline/loaded pairs: group by item and rep, subtract baseline elapsed_ms from loaded elapsed_ms, then take the median of the nine differences. This is not the difference of the two groups' medians. Each exported item_stamp_admitted value attests that the item's original private rows satisfied the frozen pricing stamp rules; the export cannot independently revalidate the withheld stamps.

## Re-execute the workload

Use a licensed x64 Windows host, Python 3.12.10, Git and the supplied exact binaries. A different host, path, parent chain, OS, mask or epoch produces a new experiment. The capture used four logical processors selected by mask 0xf000 without exclusive reservation and had no idle-CPU or RAM admission. Relative to the archived configuration, the original run substituted the exact guard and SysPrims 0.5.1 images, set the kill fixture creation flag to CREATE_NO_WINDOW (134217728), rebound the fixture and probe paths, and supplied a fresh competitor identity record. The recipe recreates those inputs at portable paths and the new config receives its own hash.

The commands below create a fresh temporary execution copy. They do not change the canonical checkout, install hooks or start a service. Keep the original mask only where those logical processors exist; record any changed mask. Retain each run and its failures.

~~~powershell
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
. .\tests\support\windows-error-mode.ps1
$bundle = (Resolve-Path .\tests\benchmark\windows-20261129-dadde440).Path
$controller = Join-Path $bundle 'controller.exe'
$python = (Get-Command python -CommandType Application).Source
$work = Join-Path $env:TEMP ('ptg-repro-' + [Guid]::NewGuid().ToString('N'))
$null = New-Item -ItemType Directory -Path $work
$archive = Join-Path $work 'runner.zip'
& $controller --timeout 30 -- git archive --format=zip --output $archive 45a4c493b9a03989e13c41b58137a3bc0c813b25 -- tests
if ($LASTEXITCODE -ne 0) { throw 'Source export failed' }
Expand-Archive -LiteralPath $archive -DestinationPath $work
Copy-Item -LiteralPath (Join-Path $bundle 'frozen-laptop_launch.py.txt') -Destination (Join-Path $work 'tests/campaign/laptop_launch.py')
$build = Join-Path $work 'tests/build'
$null = New-Item -ItemType Directory -Path (Join-Path $build 'competitors') -Force
Copy-Item -LiteralPath (Join-Path $bundle 'process-tree-guard.exe') -Destination $build
Copy-Item -LiteralPath (Join-Path $bundle 'testkit.exe') -Destination $build
foreach ($name in @('processkit-cli.exe', 'timeout.exe')) {
    Copy-Item -LiteralPath (Join-Path (Split-Path $bundle -Parent) ('competitors-001/bins/' + $name)) -Destination (Join-Path $build 'competitors')
}
Copy-Item -LiteralPath (Join-Path (Split-Path $bundle -Parent) 'competitors-002/sysprims-0.5.1/sysprims.exe') -Destination (Join-Path $build 'competitors')
$cfg = Get-Content -LiteralPath (Join-Path $work 'tests/campaign-sysprims-fast-warn.json') -Raw | ConvertFrom-Json
$cfg.arms.guard.executable = 'build\process-tree-guard.exe'
$cfg.children.kill.args[1] = '134217728' # Captured CREATE_NO_WINDOW fixture flag
$cfg.competitor_identities.sysprims.version = '0.5.1'
$cfg.competitor_identities.sysprims.sha256 = '1663257bbfae52b9207e1f4a05a2a978d4e083b5183a0e11784d4e135008797b'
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
Remove-Item Env:RUST_LOG,Env:LLVM_PROFILE_FILE -ErrorAction SilentlyContinue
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

The subject build provenance is in the summary. The supplied executable is the measured input. Rebuilding from source need not produce the same PE bytes.
