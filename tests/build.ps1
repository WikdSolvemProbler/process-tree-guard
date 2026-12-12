# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Peter Shiller
# Build everything the suite needs, end to end, on a Windows laptop.
#
#   .\build.ps1 [-Tree <path-to-guard-tree>] [-Competitors <path>]
#
# Steps: locate MSVC (vswhere), build the guard's four role programs
# and its test helper with the MSVC target in release, verify the
# binaries, and stage them into build\ beside this script. Competitor
# binaries are package inputs, taken as found: the staging source
# is the folder -Competitors names, or, when it names none, a fetch
# of each program from the release address that the competitors-001
# record pins for it (see the staging-source block
# below). Either way the binaries from that source, holding
# processkit-cli.exe, timeout.exe (nuewframe) and sysprims.exe,
# are verified against the pinned identities in campaign.json
# (file name, probed version, and the SHA-256 pin — the anchor;
# a hash mismatch throws naming the arm, the expected pin, and
# the actual hash), copied, untouched,
# into build\competitors\, and their SHA-256 hashes and probed
# versions are recorded into build\competitor-identities.json, an
# added consistency record later campaign runs are also checked
# against (the pin in campaign.json is the anchor, not that
# record). The build
# fetches a program only from its pinned address and under its two
# pinned hashes, and never patches one.
#
# Every build also writes the staged build record,
# build\build-record.json: the tree this build built, recorded as
# tree_as_given (the -Tree value as given on the command line) and
# tree_resolved (its resolved absolute form). The record is written
# on every build, whether or not competitors were staged, and
# run.ps1 checks it before running: a run whose tree differs from
# the recorded tree is refused, naming both trees, before any
# stage runs.
#
# The cargo build runs in a Job under a finite 1,800-second deadline,
# including a five-second drain reserve. Build stdin is NUL for unattended
# execution. Failure reporting includes the exit code and configured deadline.
#
# Tier: Windows-theory from the Linux development machine (authored
# to be correct by construction; its syntax and staging logic are
# exercised there as far as the platform allows — see VERIFICATION.md).

param(
    [string]$Tree = (Join-Path $PSScriptRoot ".."),
    [string]$Competitors = ""
)
$ErrorActionPreference = "Stop"
. (Join-Path $PSScriptRoot "support\windows-error-mode.ps1")

# --- competitor staging source -------------------------------------------
# With no -Competitors folder named, the three competitor programs are
# fetched. The record benchmark\competitors-001\sources.json pins, for
# each program, the release archive's address, the archive's SHA-256
# and the program's SHA-256. The record is looked for at the first of
# these locations that exists: inside the guard tree checkout beside
# the suite, at the root of the repo the suite sits in, or inside this
# folder. Each archive is fetched into build\competitor-cache under a
# finite timeout and accepted only under its pinned hash; the program
# is taken from it only under its own pinned hash. A program already in
# the cache under its pin is not fetched again. An explicitly named
# -Competitors folder is the override and always wins, and nothing is
# fetched for it. The SHA-256 pins in campaign.json are verified either
# way at staging; the default changes where the binaries come from,
# never what is accepted.
if ($Competitors -eq "") {
    $sourceCandidates = @(
        (Join-Path $PSScriptRoot "..\tree\benchmark\competitors-001\sources.json"),
        (Join-Path $PSScriptRoot "..\benchmark\competitors-001\sources.json"),
        (Join-Path $PSScriptRoot "benchmark\competitors-001\sources.json")
    )
    $sourcesPath = ""
    foreach ($candidate in $sourceCandidates) {
        if (Test-Path $candidate) {
            $sourcesPath = $candidate
            break
        }
    }
    if ($sourcesPath -ne "") {
        $cache = Join-Path $PSScriptRoot "build\competitor-cache"
        New-Item -ItemType Directory -Force $cache | Out-Null
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
        $FetchTimeoutSeconds = 120
        $sources = Get-Content $sourcesPath -Raw | ConvertFrom-Json
        foreach ($arm in @("processkit", "nuewframe", "sysprims")) {
            $source = $sources.$arm
            if (-not $source -or -not $source.url -or -not $source.archive_sha256 -or -not $source.exe_sha256) { throw "competitor source missing: $arm has no pinned address and hashes in $sourcesPath" }
            $cached = Join-Path $cache $source.binary
            if ((Test-Path $cached) -and ((Get-FileHash $cached -Algorithm SHA256).Hash.ToLower() -eq $source.exe_sha256)) {
                Write-Host "competitor $arm ($($source.binary)): already in the cache under its pin"
                continue
            }
            $archive = Join-Path $cache "$arm.zip"
            if (-not ((Test-Path $archive) -and ((Get-FileHash $archive -Algorithm SHA256).Hash.ToLower() -eq $source.archive_sha256))) {
                $fetchProgressPreference = $ProgressPreference
                try {
                    $ProgressPreference = "SilentlyContinue"
                    Invoke-WebRequest -Uri $source.url -OutFile $archive -UseBasicParsing -TimeoutSec $FetchTimeoutSeconds
                } finally {
                    $ProgressPreference = $fetchProgressPreference
                }
            }
            $archiveHash = (Get-FileHash $archive -Algorithm SHA256).Hash.ToLower()
            if ($archiveHash -ne $source.archive_sha256) {
                throw "competitor archive mismatch: $arm archive sha256 actual '$archiveHash' != pinned '$($source.archive_sha256)' for $($source.url); refusing to extract"
            }
            $zip = [IO.Compression.ZipFile]::OpenRead($archive)
            try {
                $entries = @($zip.Entries | Where-Object { $_.Name -eq $source.binary })
                if ($entries.Count -ne 1) { throw "competitor archive mismatch: $arm archive holds $($entries.Count) entries named $($source.binary); refusing to extract" }
                [IO.Compression.ZipFileExtensions]::ExtractToFile($entries[0], $cached, $true)
            } finally {
                $zip.Dispose()
            }
            $fetchedHash = (Get-FileHash $cached -Algorithm SHA256).Hash.ToLower()
            if ($fetchedHash -ne $source.exe_sha256) {
                Remove-Item -LiteralPath $cached -Force
                throw "competitor identity mismatch: $arm ($($source.binary)) fetched sha256 actual '$fetchedHash' != pinned '$($source.exe_sha256)'; refusing to stage"
            }
            Write-Host "fetched competitor $arm ($($source.binary)) from $($source.url)"
        }
        $Competitors = $cache
    }
    if ($Competitors -ne "") {
        Write-Host "competitor staging source: the pinned release archives, fetched into $Competitors"
    } else {
        Write-Host "competitor staging source: no pinned source record found beside the package and no -Competitors folder named; the guard alone will be staged"
    }
}

# --- prerequisites -------------------------------------------------------
# Preflight, before any stage runs: cargo and the MSVC target must
# be present, or the build dies later with a raw native error and
# no stage record. Each failure names the missing prerequisite
# and its remedy.
if (-not (Get-Command cargo -ErrorAction SilentlyContinue)) { throw "missing prerequisite: cargo not found on PATH; remedy: install the Rust toolchain from https://rustup.rs and ensure cargo is on PATH" }
if (-not (Get-Command rustup -ErrorAction SilentlyContinue)) { throw "missing prerequisite: rustup not found on PATH; remedy: install the Rust toolchain from https://rustup.rs so the x86_64-pc-windows-msvc target can be checked" }
$installedTargets = & rustup target list --installed
if ($installedTargets -notcontains "x86_64-pc-windows-msvc") { throw "missing prerequisite: Rust target x86_64-pc-windows-msvc not installed; remedy: run 'rustup target add x86_64-pc-windows-msvc'" }

# --- locate MSVC -------------------------------------------------------
$vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
if (-not (Test-Path $vswhere)) { throw "vswhere.exe not found; install Visual Studio Build Tools with the C++ workload" }
$install = & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (-not $install) { throw "no MSVC C++ toolset found by vswhere" }
$vcvars = Join-Path $install "VC\Auxiliary\Build\vcvars64.bat"
if (-not (Test-Path $vcvars)) { throw "vcvars64.bat not found under $install" }

# --- build the guard (MSVC target, release) -----------------------------
# The standalone build uses the suite's Python 3 Job helper.
$BuildDeadlineSeconds = 1800
$python = Get-Command python -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $python) { throw "missing prerequisite: Python 3 on PATH" }
$target = "x86_64-pc-windows-msvc"
$env:CARGO_TARGET_DIR = Join-Path $PSScriptRoot "build\cargo-target"
Push-Location $Tree
try {
    $cmd = "call `"$vcvars`" && cargo build --release --target $target --all-targets"
    $payload = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($cmd))
    & $python.Source -I -S -B (Join-Path $PSScriptRoot "campaign\windows_slot_job.py") --build $BuildDeadlineSeconds $payload
    $native = $LASTEXITCODE
    if ($native -ne 0) { throw "cargo build failed with exit $native (finite $BuildDeadlineSeconds s deadline including 5 s for Job drain)" }
} finally { Pop-Location }

# --- stage ---------------------------------------------------------------
$stage = Join-Path $PSScriptRoot "build"
New-Item -ItemType Directory -Force $stage | Out-Null
$built = Join-Path $env:CARGO_TARGET_DIR "$target\release"
foreach ($name in @("process-tree-guard.exe", "process-tree-guard-deadline.exe",
                    "process-tree-guard-gate.exe", "process-tree-guard-contain.exe",
                    "testkit.exe", "testkit-headless.exe")) {
    $src = Join-Path $built $name
    if (-not (Test-Path $src)) {
        # A bin gated on a feature the dev-dependency enables (testkit)
        # may land in deps\ under --all-targets.
        $alt = Get-ChildItem (Join-Path $built "deps") -Filter $name -ErrorAction SilentlyContinue |
               Select-Object -First 1
        if ($alt) { $src = $alt.FullName }
    }
    if (-not (Test-Path $src)) { throw "expected build product missing: $src" }
    Copy-Item $src (Join-Path $stage $name) -Force
}
# ptg.exe is the short name of the full program: a copy of the same image; no separate build is needed.
Copy-Item (Join-Path $stage "process-tree-guard.exe") (Join-Path $stage "ptg.exe") -Force

if ($Competitors -ne "") {
    $dest = Join-Path $stage "competitors"
    New-Item -ItemType Directory -Force $dest | Out-Null
    # Pin check: the expected competitor identities live in
    # campaign.json (competitor_identities) and the SHA-256 pin
    # there is the anchor. Each supplied binary's SHA-256 is
    # verified against its pin BEFORE it is staged and before the
    # staging record is written; a mismatch throws naming the arm,
    # the expected pin, and the actual hash. Each binary is also
    # probed for its version before it is staged; a binary whose
    # probed version disagrees with the pinned version fails the
    # build with the mismatch named, so a same-named wrong binary
    # (the guard renamed to timeout.exe, say) is caught here, never
    # measured as that competitor. Staged hashes and probed versions
    # are recorded into build\competitor-identities.json as an
    # added consistency record — the pin is the anchor, not it.
    $configPath = Join-Path $PSScriptRoot "campaign.json"
    $config = Get-Content $configPath -Raw | ConvertFrom-Json
    $record = [ordered]@{}
    foreach ($arm in @("processkit", "nuewframe", "sysprims")) {
        $spec = $config.competitor_identities.$arm
        $name = $spec.binary
        $src = Join-Path $Competitors $name
        if (-not (Test-Path $src)) { throw "competitor input missing: $src" }
        $expectedPin = $spec.sha256
        if (-not $expectedPin) { throw "competitor identity mismatch: $arm ($name) has no pinned sha256 in campaign.json; refusing to stage" }
        $actualHash = (Get-FileHash $src -Algorithm SHA256).Hash.ToLower()
        if ($actualHash -ne $expectedPin) {
            throw "competitor identity mismatch: $arm ($name) sha256 actual '$actualHash' != expected pin '$expectedPin' in campaign.json; refusing to stage"
        }
        $versionArgs = @($spec.version_args)
        # Keep merged native output without treating stderr as a
        # PowerShell failure, then restore the caller's exact preference.
        # Clear the native status slot so a failed launch cannot reuse it.
        $probeOutput = ""
        $probeExit = $null
        $probeFailure = $null
        $probeErrorActionPreference = $ErrorActionPreference
        try {
            $ErrorActionPreference = "Continue"
            $global:LASTEXITCODE = $null
            $probeOutput = (& $src @versionArgs 2>&1 | Out-String)
            $probeExit = $global:LASTEXITCODE
        } catch {
            $probeExit = $global:LASTEXITCODE
            $probeFailure = $_.Exception.ToString()
        } finally {
            $ErrorActionPreference = $probeErrorActionPreference
        }
        if ($null -ne $probeFailure -or $null -eq $probeExit -or $probeExit -ne 0) {
            throw "competitor version probe failed: $arm ($name), native exit '$probeExit', launch/capture error '$probeFailure'; refusing to stage. Captured output: $probeOutput"
        }
        $probed = $null
        if ($probeOutput -match "\d+\.\d+\.\d+") { $probed = $Matches[0] }
        if ($probed -ne $spec.version) {
            throw "competitor identity mismatch: $arm ($name) probed version '$probed' != pinned version '$($spec.version)' in campaign.json; refusing to stage"
        }
        Copy-Item $src (Join-Path $dest $name) -Force
        $hash = (Get-FileHash (Join-Path $dest $name) -Algorithm SHA256).Hash.ToLower()
        if ($hash -ne $expectedPin) {
            throw "competitor identity mismatch: $arm ($name) staged sha256 actual '$hash' != expected pin '$expectedPin' in campaign.json; refusing to stage"
        }
        $record[$arm] = [ordered]@{ binary = $name; version = $probed; sha256 = $hash }
        Write-Host "staged competitor $arm ($name) version $probed sha256 $hash"
    }
    $record | ConvertTo-Json | Set-Content (Join-Path $stage "competitor-identities.json") -Encoding UTF8
}

# --- build record ----------------------------------------------------------
# The staged build record: which tree this build built, as given
# on the command line and in resolved absolute form. Written on
# every build, whether or not competitors were staged, so a later
# run.ps1 can refuse to audit a tree this build did not produce.
$treeResolved = (Resolve-Path -LiteralPath $Tree).Path
$buildRecord = [ordered]@{ tree_as_given = $Tree; tree_resolved = $treeResolved }
$buildRecord | ConvertTo-Json | Set-Content (Join-Path $stage "build-record.json") -Encoding UTF8

Write-Host "built and staged into $stage"
