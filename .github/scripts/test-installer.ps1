# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Peter Shiller
#
# Installs staged release assets with install.ps1, runs a guarded command from the
# installation, and removes it with uninstall.ps1. The installer's two web requests are
# answered from the assets folder, so the test needs no network.
#
#   test-installer.ps1 -Assets FOLDER [-EditUserState]
#
# FOLDER holds the two release ZIPs and SHA256SUMS, as the CI job package-windows stages
# them. Without -EditUserState the test leaves the user's PATH and the guard's registry key
# alone (PTG_NO_PATH and PTG_KEEP_STATE). With it, the test also checks that the user's PATH
# gains the bin folder and gets its earlier value back, and that the registry key is removed.
# Give -EditUserState only on a machine whose user account is discarded afterwards.
param(
    [Parameter(Mandatory = $true)][string]$Assets,
    [switch]$EditUserState
)

$ErrorActionPreference = 'Stop'
$repository = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$installer = Join-Path $repository 'install.ps1'
$uninstaller = Join-Path $repository 'uninstall.ps1'
$Assets = (Resolve-Path -LiteralPath $Assets).Path

function Assert($condition, $message) {
    if (-not $condition) { throw "Installer test failed: $message" }
}

$zips = @(Get-ChildItem -LiteralPath $Assets -Filter 'process-tree-guard-*-pc-windows-msvc.zip' -File)
Assert ($zips.Count -eq 2) "expected two Windows ZIPs in $Assets, found $($zips.Count)"
Assert ($zips[0].Name -match '^process-tree-guard-(\d+\.\d+\.\d+)-') 'the ZIP name carries no version'
$version = $Matches[1]
$names = @($zips.Name) + 'SHA256SUMS'

$work = Join-Path ([IO.Path]::GetTempPath()) ('ptg-installer-test-' + [Guid]::NewGuid().ToString('N'))
$root = Join-Path $work 'root'
$profile_ = Join-Path $work 'profile'
$served = Join-Path $work 'served'
New-Item -ItemType Directory -Force $profile_, $served | Out-Null
# Two coding agent settings folders, so that the installer writes two hook files.
New-Item -ItemType Directory -Force (Join-Path $profile_ '.cursor'), (Join-Path $profile_ '.codex') | Out-Null

$saved = @{}
foreach ($name in 'PTG_ROOT', 'PTG_VERSION', 'PTG_NO_PATH', 'PTG_KEEP_STATE', 'USERPROFILE', 'XDG_CONFIG_HOME') {
    $saved[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
}

# The installer's requests, answered from $served.
function Invoke-RestMethod {
    param($Headers, [Parameter(Position = 0)]$Uri)
    @{ tag_name = "v$version"; assets = @($names | ForEach-Object { @{ name = $_; browser_download_url = (Join-Path $served $_) } }) }
}
function Invoke-WebRequest {
    param($Headers, $Uri, $OutFile, [switch]$UseBasicParsing)
    Copy-Item -LiteralPath $Uri -Destination $OutFile
}

function Read-UserPath {
    $key = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey('Environment')
    if (-not $key) { return @{ value = $null; kind = $null } }
    try {
        $value = $key.GetValue('Path', $null, [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
        $kind = if ($null -eq $value) { $null } else { $key.GetValueKind('Path').ToString() }
        return @{ value = $value; kind = $kind }
    } finally {
        $key.Dispose()
    }
}

try {
    $env:PTG_ROOT = $root
    $env:PTG_VERSION = $null
    $env:USERPROFILE = $profile_
    $env:XDG_CONFIG_HOME = $null
    if ($EditUserState) {
        $env:PTG_NO_PATH = $null
        $env:PTG_KEEP_STATE = $null
    } else {
        $env:PTG_NO_PATH = '1'
        $env:PTG_KEEP_STATE = '1'
    }
    $pathBefore = Read-UserPath

    # 1. A release whose ZIP does not match its checksum installs nothing.
    foreach ($name in $names) { Copy-Item -LiteralPath (Join-Path $Assets $name) -Destination $served }
    $sums = Join-Path $served 'SHA256SUMS'
    $good = [IO.File]::ReadAllText($sums)
    $bad = foreach ($line in ($good -split "`n")) {
        if ($line -match '^([0-9a-f]{64})(\s+\S+\.zip\s*)$') { ('0' * 64) + $Matches[2] } else { $line }
    }
    [IO.File]::WriteAllText($sums, ($bad -join "`n"))
    $refused = $false
    try { & $installer } catch { $refused = $_.Exception.Message -like 'Checksum mismatch*nothing was installed*' }
    Assert $refused 'a ZIP that does not match SHA256SUMS was not refused'
    Assert (-not (Test-Path -LiteralPath $root)) 'a refused release left an install folder'
    [IO.File]::WriteAllText($sums, $good)

    # 2. The release installs, twice, into the documented layout.
    foreach ($round in 1, 2) { & $installer }
    $bin = Join-Path $root 'bin'
    $libexec = Join-Path $root 'libexec'
    $expected = @(
        'bin\process-tree-guard.exe', 'bin\process-tree-guard-auto.exe', 'bin\ptg.exe', 'bin\ptg-auto.exe',
        'libexec\process-tree-guard-deadline.exe', 'libexec\process-tree-guard-deadline-auto.exe',
        'libexec\process-tree-guard-gate.exe', 'libexec\process-tree-guard-contain.exe',
        'POLICY.md', 'LICENSE', 'NOTICE', 'README.md', 'hooks\cursor.json', 'hooks\codex.json'
    ) | Sort-Object
    $installed = @(Get-ChildItem -LiteralPath $root -Recurse -File -Force |
        ForEach-Object { $_.FullName.Substring($root.Length + 1) } | Sort-Object)
    Assert (-not (Compare-Object $expected $installed)) "the installation holds $($installed -join ', ')"

    # Every installed program is a file that the release SHA256SUMS lists for this machine's ZIP.
    $listed = @{}
    foreach ($line in ($good -split "`n")) {
        if ($line -match '^([0-9a-f]{64})\s+(\S+)$') { $listed[$Matches[2]] = $Matches[1] }
    }
    $folder = @($listed.Keys | Where-Object { $_ -like '*/process-tree-guard.exe' } | ForEach-Object { ($_ -split '/')[0] } |
        Where-Object { $listed["$_/process-tree-guard.exe"] -eq (Get-FileHash -LiteralPath (Join-Path $bin 'process-tree-guard.exe')).Hash.ToLower() })
    Assert ($folder.Count -ge 1) 'the installed full program is not a program that SHA256SUMS lists'
    $sources = @{
        'bin\process-tree-guard.exe' = 'process-tree-guard.exe'; 'bin\process-tree-guard-auto.exe' = 'process-tree-guard.exe'
        'bin\ptg.exe' = 'ptg.exe'; 'bin\ptg-auto.exe' = 'ptg.exe'
        'libexec\process-tree-guard-deadline.exe' = 'process-tree-guard-deadline.exe'
        'libexec\process-tree-guard-deadline-auto.exe' = 'process-tree-guard-deadline.exe'
        'libexec\process-tree-guard-gate.exe' = 'process-tree-guard-gate.exe'
        'libexec\process-tree-guard-contain.exe' = 'process-tree-guard-contain.exe'
        'POLICY.md' = 'POLICY.md'; 'LICENSE' = 'LICENSE'; 'NOTICE' = 'NOTICE'; 'README.md' = 'README.md'
    }
    foreach ($entry in $sources.GetEnumerator()) {
        $hash = (Get-FileHash -LiteralPath (Join-Path $root $entry.Key)).Hash.ToLower()
        Assert ($hash -eq $listed["$($folder[0])/$($entry.Value)"]) "$($entry.Key) differs from the released $($entry.Value)"
    }

    # The hook files name the installed full program.
    $exe = (Join-Path $bin 'process-tree-guard.exe') -replace '\\', '/'
    $cursor = Get-Content -Raw -LiteralPath (Join-Path $root 'hooks\cursor.json') | ConvertFrom-Json
    Assert ($cursor.hooks.beforeShellExecution[0].command -ceq "$exe hook cursor") 'hooks\cursor.json does not name the installed program'
    $codex = Get-Content -Raw -LiteralPath (Join-Path $root 'hooks\codex.json') | ConvertFrom-Json
    Assert ($codex.hooks.PreToolUse[0].hooks[0].command -ceq "$exe hook pretooluse") 'hooks\codex.json does not name the installed program'

    # The installed program is the released version and runs a command under a deadline.
    $product = (Get-Item -LiteralPath (Join-Path $bin 'process-tree-guard.exe')).VersionInfo
    Assert ($product.ProductName -eq 'Process Tree Guard' -and $product.ProductVersion -eq $version) "the installed program reports version $($product.ProductVersion)"
    & (Join-Path $bin 'process-tree-guard.exe') --timeout 30 -- cmd.exe /d /c 'exit 7'
    Assert ($LASTEXITCODE -eq 7) "the installed program returned $LASTEXITCODE for a command that exits with 7"
    & (Join-Path $bin 'ptg-auto.exe') -- cmd.exe /d /c 'exit 9'
    Assert ($LASTEXITCODE -eq 9) "the installed automatic copy returned $LASTEXITCODE for a command that exits with 9"

    if ($EditUserState) {
        $pathAfter = Read-UserPath
        Assert (($pathAfter.value -split ';')[0] -ceq $bin) 'the bin folder is not first on the user PATH'
        Assert (@($pathAfter.value -split ';' | Where-Object { $_ -ieq $bin }).Count -eq 1) 'the bin folder is on the user PATH more than once'
        if ($null -ne $pathBefore.kind) {
            Assert ($pathAfter.kind -eq $pathBefore.kind) "the user PATH changed its registry kind to $($pathAfter.kind)"
        }
        $state = [Microsoft.Win32.Registry]::CurrentUser.CreateSubKey('Software\ProcessTreeGuard\PasswordBudget')
        $state.Dispose()
    }

    # 3. The uninstaller refuses a folder that is not an installation and removes nothing there.
    $other = Join-Path $work 'other'
    New-Item -ItemType Directory -Force (Join-Path $other 'bin') | Out-Null
    Set-Content -LiteralPath (Join-Path $other 'README.md') -Value 'not an installation'
    Copy-Item -LiteralPath (Join-Path $env:SystemRoot 'System32\whoami.exe') -Destination (Join-Path $other 'bin\process-tree-guard.exe')
    $env:PTG_ROOT = $other
    $refused = $false
    try { & $uninstaller } catch { $refused = $_.Exception.Message -like '*nothing was removed*' }
    Assert $refused 'the uninstaller accepted a folder that holds another program'
    Assert ((Test-Path -LiteralPath (Join-Path $other 'README.md')) -and (Test-Path -LiteralPath (Join-Path $other 'bin\process-tree-guard.exe'))) 'the uninstaller removed files from a folder that is not an installation'
    $env:PTG_ROOT = $root

    # 4. The uninstaller removes the installation and keeps a file that the installer did not write.
    $foreign = Join-Path $root 'notes.txt'
    Set-Content -LiteralPath $foreign -Value 'kept'
    & $uninstaller
    $left = @(Get-ChildItem -LiteralPath $root -Recurse -Force | ForEach-Object { $_.FullName.Substring($root.Length + 1) })
    Assert ($left.Count -eq 1 -and $left[0] -eq 'notes.txt') "the uninstaller left $($left -join ', ')"
    Remove-Item -LiteralPath $foreign -Force

    if ($EditUserState) {
        $pathEnd = Read-UserPath
        $before = if ($null -eq $pathBefore.value) { '' } else { $pathBefore.value }
        Assert ($pathEnd.value -ceq $before) 'the user PATH did not get its earlier value back'
        if ($null -ne $pathBefore.kind) {
            Assert ($pathEnd.kind -eq $pathBefore.kind) "the user PATH changed its registry kind to $($pathEnd.kind)"
        }
        $state = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey('Software\ProcessTreeGuard')
        if ($state) { $state.Dispose() }
        Assert (-not $state) 'the registry key of the guard was not removed'
    } else {
        $pathEnd = Read-UserPath
        Assert ($pathEnd.value -ceq $pathBefore.value) 'the user PATH changed although PTG_NO_PATH was set'
    }

    # A second run finds no installation and says so.
    $refused = $false
    try { & $uninstaller } catch { $refused = $_.Exception.Message -like 'No process-tree-guard installation*' }
    Assert $refused 'the uninstaller did not report a missing installation'
    Write-Output "Verified install, run and uninstall of process-tree-guard $version from $Assets"
} finally {
    foreach ($name in $saved.Keys) { [Environment]::SetEnvironmentVariable($name, $saved[$name], 'Process') }
    Remove-Item -LiteralPath $work -Recurse -Force -ErrorAction SilentlyContinue
}
