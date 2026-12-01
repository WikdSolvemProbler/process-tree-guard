# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Peter Shiller

$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
if ($env:RUNNER_OS -ne 'Windows' -or $env:RUNNER_ARCH -ne 'ARM64' -or !$env:RUNNER_TEMP) {
    throw 'Run this test on a native Windows ARM64 Actions runner.'
}

function Assert-Arm64Pe($Path) {
    $reader = [IO.BinaryReader]::new([IO.File]::OpenRead($Path))
    try {
        if ($reader.ReadUInt16() -ne 0x5A4D) { throw "Invalid DOS signature in $Path" }
        $reader.BaseStream.Position = 0x3C
        $reader.BaseStream.Position = $reader.ReadUInt32()
        if ($reader.ReadUInt32() -ne 0x4550 -or $reader.ReadUInt16() -ne 0xAA64) {
            throw "Expected an ARM64 PE executable at $Path"
        }
    } finally {
        $reader.Dispose()
    }
}

$jobRunner = Join-Path $PSScriptRoot '../../tests/campaign/windows_slot_job.py'

# Cargo identifies the test executable for this checkout and target.
Remove-Item Env:PROCESS_TREE_GUARD_EXE, Env:PROCESS_GUARD_EXE -ErrorAction SilentlyContinue
$cargo = (Get-Command cargo.exe -CommandType Application).Source
$buildArgs = @('test', '--release', '--locked', '--target', 'aarch64-pc-windows-msvc',
    '--test', 'guard', '--no-run', '--message-format', 'json')
$messages = & python -I -S -B $jobRunner --run 240 $cargo @buildArgs
if ($LASTEXITCODE -ne 0) { throw "Bounded ARM64 test build exited $LASTEXITCODE" }
$executables = @(
    $messages | ConvertFrom-Json | Where-Object {
        $_.reason -eq 'compiler-artifact' -and $_.target.name -eq 'guard' -and
        $_.target.kind -contains 'test' -and $_.profile.test -and $_.executable
    } | ForEach-Object executable
)
if ($executables.Count -ne 1) { throw 'Expected one ARM64 guard integration test artifact.' }
Assert-Arm64Pe $executables[0]

$tests = @(
    'g01_missing_timeout_never_runs'
    'g11_to_g15_invalid_timeout'
    'g16_streams_exit_code_and_stdin'
    'g17_arguments_survive_quoting'
    'g18_timeout'
    'g19_g20_descendant_killed_on_timeout_and_normal_exit'
)
$output = & python -I -S -B $jobRunner --run 90 $executables[0] --exact --color never --test-threads 1 @tests
$result = $LASTEXITCODE
$output | Write-Output
if ($result -ne 0) { throw "Bounded ARM64 integration tests exited $result" }
foreach ($test in $tests) {
    if ($output -cnotcontains "test $test ... ok") { throw "Missing successful result for $test" }
}
if (-not ($output -match '^test result: ok\. 6 passed; 0 failed; 0 ignored;')) {
    throw 'Unexpected native integration test totals.'
}

# Check the first download on native Arm64 with a misleading architecture environment variable.
& {
    $saved = $env:PROCESSOR_ARCHITEW6432
    try {
        $env:PROCESSOR_ARCHITEW6432 = 'AMD64'
        $names = @('process-tree-guard-1.0.0-aarch64-pc-windows-msvc.zip',
                   'process-tree-guard-1.0.0-x86_64-pc-windows-msvc.zip', 'SHA256SUMS')
        function Invoke-RestMethod {
            @{ tag_name = 'v1.0.0'; assets = @($names | ForEach-Object { @{ name = $_; browser_download_url = $_ } }) }
        }
        function Invoke-WebRequest($Uri) {
            if ($Uri -cne $names[0]) { throw "Installer selected $Uri on native Arm64." }
            throw [OperationCanceledException]::new('Asset selection verified')
        }
        foreach ($nativeAvailable in @($true, $false)) {
            if (-not $nativeAvailable) { $names = $names[1..2] }
            try {
                & (Join-Path $PSScriptRoot '../../install.ps1')
                throw 'Installer did not request the expected release asset.'
            } catch [OperationCanceledException] {
                if ($_.Exception.Message -cne 'Asset selection verified') { throw }
                Write-Output "Verified Arm64 installer selection: $($names[0])"
            }
        }
    } finally {
        $env:PROCESSOR_ARCHITEW6432 = $saved
    }
}
