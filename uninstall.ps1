# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Peter Shiller
#
# Remove process-tree-guard for the current user on Windows. It undoes what install.ps1 did.
#
#   irm https://raw.githubusercontent.com/WikdSolvemProbler/process-tree-guard/main/uninstall.ps1 | iex
#
# What it does, in order:
# 1. Finds the install folder: %LOCALAPPDATA%\Programs\process-tree-guard, or $env:PTG_ROOT, read the way
#    install.ps1 reads it. The folder must hold bin\process-tree-guard.exe with the product name
#    "Process Tree Guard"; in any other folder nothing is removed.
# 2. Removes the files that install.ps1 writes, each by its name: the programs in bin\ and libexec\, the four
#    documents at the root, and the hook files in hooks\. It deletes no other file, and it removes a folder
#    only when the folder is then empty. The full program is removed last, so a run that stops halfway can
#    be started again.
# 3. Takes bin\ off the user's PATH (skipped when $env:PTG_NO_PATH is set).
# 4. Removes the registry key HKEY_CURRENT_USER\Software\ProcessTreeGuard, where the guard keeps the times of
#    recent password attempts made to approve a cap over the default (skipped when $env:PTG_KEEP_STATE is set).
# It makes no network request, needs no administrator rights, and does not edit any coding agent's settings.
# Remove the process-tree-guard hook entries from those settings first: a host whose hook names a program
# that is gone can block its shell tool or run a command with no guard.

$ErrorActionPreference = "Stop"

$root = if ($env:PTG_ROOT) { $env:PTG_ROOT } else { Join-Path $env:LOCALAPPDATA "Programs\process-tree-guard" }
# Resolve a relative path against PowerShell's location, as install.ps1 does.
$provider = $null
$drive = $null
$root = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($root, [ref]$provider, [ref]$drive)
if ($provider.Name -ne "FileSystem") { throw "PTG_ROOT must be a filesystem path." }
$root = [IO.Path]::GetFullPath($root)
$bin = Join-Path $root "bin"
$libexec = Join-Path $root "libexec"
$hooks = Join-Path $root "hooks"

# 1. The install folder.
$full = Join-Path $bin "process-tree-guard.exe"
if (-not (Test-Path -LiteralPath $full -PathType Leaf)) {
    throw "No process-tree-guard installation at $root (bin\process-tree-guard.exe is missing); nothing was removed."
}
if ((Get-Item -LiteralPath $full -Force).VersionInfo.ProductName -ne "Process Tree Guard") {
    throw "$full is not a process-tree-guard program; nothing was removed."
}
foreach ($folder in @($root, $bin, $libexec, $hooks)) {
    if ((Test-Path -LiteralPath $folder) -and
        ((Get-Item -LiteralPath $folder -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw "$folder is a link to another folder; nothing was removed."
    }
}

# 2. The files of the installation, by name. The full program goes last.
$files = @()
foreach ($name in @("claude-code.json", "codex.json", "cursor.json", "antigravity.json", "muse-code.json")) {
    $files += Join-Path $hooks $name
}
foreach ($name in @("POLICY.md", "LICENSE", "NOTICE", "README.md")) {
    $files += Join-Path $root $name
}
foreach ($name in @("process-tree-guard-deadline.exe", "process-tree-guard-deadline-auto.exe",
        "process-tree-guard-gate.exe", "process-tree-guard-contain.exe")) {
    $files += Join-Path $libexec $name
}
foreach ($name in @("ptg-auto.exe", "ptg.exe", "process-tree-guard-auto.exe", "process-tree-guard.exe")) {
    $files += Join-Path $bin $name
}
foreach ($file in $files) {
    if (Test-Path -LiteralPath $file -PathType Leaf) {
        try {
            Remove-Item -LiteralPath $file -Force
        } catch {
            throw "Cannot remove $file. Close every program that uses process-tree-guard, then run the script again. $($_.Exception.Message)"
        }
    }
}
$kept = @()
foreach ($folder in @($hooks, $libexec, $bin, $root)) {
    if (Test-Path -LiteralPath $folder -PathType Container) {
        if (@(Get-ChildItem -LiteralPath $folder -Force).Count -eq 0) {
            Remove-Item -LiteralPath $folder -Force
        } else {
            $kept += $folder
        }
    }
}
Write-Host "Removed process-tree-guard from $root"
foreach ($folder in $kept) {
    Write-Host "Kept $folder, which holds files that the installer did not write."
}

# 3. The user's PATH, with every other entry and the kind of the value as they were.
if (-not $env:PTG_NO_PATH) {
    $changed = $false
    $key = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey("Environment", $true)
    if ($key) {
        try {
            $userPath = $key.GetValue("Path", $null, [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
            if ($userPath) {
                $kind = $key.GetValueKind("Path")
                if ($kind -notin @("String", "ExpandString")) { throw "User PATH is not a registry string." }
                $updated = @($userPath -split ";" | Where-Object {
                    -not [string]::Equals($_.TrimEnd('\'), $bin, [StringComparison]::OrdinalIgnoreCase)
                }) -join ";"
                $changed = -not [string]::Equals($userPath, $updated, [StringComparison]::Ordinal)
                if ($changed) { $key.SetValue("Path", $updated, $kind) }
            }
        } finally {
            $key.Dispose()
        }
    }
    if ($changed) {
        if (-not ('ProcessTreeGuard.Installer.UserEnvironment' -as [type])) {
            Add-Type -Namespace ProcessTreeGuard.Installer -Name UserEnvironment -MemberDefinition @'
[System.Runtime.InteropServices.DllImport("user32.dll", CharSet = System.Runtime.InteropServices.CharSet.Unicode)]
private static extern IntPtr SendMessageTimeout(IntPtr hwnd, uint msg, IntPtr wParam,
    string lParam, uint flags, uint timeout, out IntPtr result);

public static void NotifyChange()
{
    // HWND_BROADCAST, WM_SETTINGCHANGE, SMTO_ABORTIFHUNG.
    IntPtr result;
    SendMessageTimeout(new IntPtr(0xffff), 0x1a, IntPtr.Zero, "Environment", 2, 1000, out result);
}
'@
        }
        [ProcessTreeGuard.Installer.UserEnvironment]::NotifyChange()
        Write-Host "Took $bin off your User PATH. Open a new terminal to see the change."
    }
}

# 4. The guard's own registry key.
if (-not $env:PTG_KEEP_STATE) {
    [Microsoft.Win32.Registry]::CurrentUser.DeleteSubKeyTree("Software\ProcessTreeGuard", $false)
}

Write-Host "If a coding agent's settings still name process-tree-guard in a hook, remove that hook entry now."
