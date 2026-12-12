# Getting Started
<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

This page guides a new user who is getting started with process-tree-guard to a first guarded run. The instructions use the Windows backend. Windows is the proven tier for these instructions. The programs are tested on Windows 11 and built for Windows 10 and later, for x64 and Arm64. They link the C runtime statically and need no Visual C++ redistributable.

## Contents

- [Get the programs](#get-the-programs)
- [Verify the release](#verify-the-release)
- [Place the programs](#place-the-programs)
- [Run a first command](#run-a-first-command)
- [Watch the deadline end a tree](#watch-the-deadline-end-a-tree)
- [Run shell text](#run-shell-text)
- [Use automatic mode](#use-automatic-mode)
- [Read exit codes 124 and 125](#read-exit-codes-124-and-125)
- [Remove the guard](#remove-the-guard)
- [Next steps](#next-steps)

## Get the programs

Get a release for your machine. A release carries two ZIPs, `process-tree-guard-1.0.0-x86_64-pc-windows-msvc.zip` for x64 and `process-tree-guard-1.0.0-aarch64-pc-windows-msvc.zip` for Arm64, and one `SHA256SUMS` file. Each ZIP holds five programs: `process-tree-guard.exe`, `process-tree-guard-deadline.exe`, `process-tree-guard-gate.exe`, `process-tree-guard-contain.exe`, and `ptg.exe`. The last is the short name of the full program. Each ZIP also holds `LICENSE`, `NOTICE`, `README.md`, `POLICY.md`, and a `SHA256SUMS` of its own files.

The installer script `install.ps1` in the repository selects the native build, verifies the archive and its files, and places the programs in the install layout. It needs no administrator rights. It changes the install folder and the user PATH and nothing else. [README.md](../README.md#what-the-installer-changes) states each change, its web requests and its options.

Or build the programs from source. [Building From Source](Building-From-Source.md) gives the source build.

[↑ Back to Contents](#contents)

## Verify the release

Verify each download before you use it. Compare the Secure Hash Algorithm 256 (SHA-256) hash of the ZIP with its line in the release `SHA256SUMS`. Run this command in PowerShell:

```powershell
(Get-FileHash .\process-tree-guard-1.0.0-x86_64-pc-windows-msvc.zip -Algorithm SHA256).Hash
```

After extraction, compare each program with its line in the `SHA256SUMS` inside the folder:

```powershell
(Get-FileHash .\process-tree-guard.exe -Algorithm SHA256).Hash
```

Do not use a file whose hash differs. Every released file also carries a build provenance attestation. With the GitHub command-line interface, `gh attestation verify FILE --repo WikdSolvemProbler/process-tree-guard` checks a file against the repository. A release may also be signed with Authenticode. A signed release carries `signing-record.json`, which lists the hash of each program before and after signing. `Get-AuthenticodeSignature .\process-tree-guard.exe` reads a signature. An unsigned release has no signature and no signing record, and the checksum and attestation checks still apply. [README.md](../README.md#verifying-a-release) states all three checks.

The programs take no `--version` option. Read the version of a program from its version resource:

```powershell
(Get-Item .\process-tree-guard.exe).VersionInfo.ProductVersion
```

[↑ Back to Contents](#contents)

## Place the programs

Place the programs in one of the two layouts. [Policy File and Layout](Policy-File-and-Layout.md) states both layouts. Copy the full program to a name that ends in `-auto`. That copy is the automatic copy. A hook rewrite names that copy.

[↑ Back to Contents](#contents)

## Run a first command

Run one command under a deadline of 60 seconds:

```
process-tree-guard --timeout 60 -- my-command arg1 arg2
```

The guard passes standard input, standard output, and standard error through unchanged. The guard passes the exit code of the command through unchanged. The guard ends the whole tree at the deadline.

[↑ Back to Contents](#contents)

## Watch the deadline end a tree

This example starts a background `ping` and a foreground `ping`. Each `ping` runs for about ten minutes. The deadline is 5 seconds.

```powershell
process-tree-guard --timeout 5 -- cmd /c "start /b ping -n 600 127.0.0.1 >nul & ping -n 600 127.0.0.1 >nul"
$LASTEXITCODE
```

The expected result follows. After 5 seconds, the guard writes the notice `PROCESS_TIMEOUT` to standard error. Both `ping` processes end. `$LASTEXITCODE` is `124`. A timeout that ends only `cmd` leaves the background `ping` alive. The job object ends both.

[↑ Back to Contents](#contents)

## Run shell text

Give shell text as Base64 encoded 8-bit Unicode Transformation Format (UTF-8) text. Name the shell with `--shell`. The shells are `powershell`, `bash`, and `cmd`.

```powershell
$text = 'npm ci; npm test'
$b64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($text))
process-tree-guard --timeout 600 --shell powershell --command-b64 $b64
```

The Base64 form keeps quotes and special characters out of the reach of the calling shell. A hook host that can only allow or deny asks for exactly this form. [Hook Integrations](Hook-Integrations.md) states that rule.

[↑ Back to Contents](#contents)

## Use automatic mode

The automatic copy runs a command with a default deadline. The default is 7200 seconds. The variable `PROCESS_TREE_GUARD_AUTO_TIMEOUT` sets a different default.

```powershell
process-tree-guard-auto -- cargo build --release
process-tree-guard auto --timeout 900 -- cargo test
```

The first line uses the `-auto` file name. The second line uses the `auto` subcommand with an explicit deadline. A rewrite hook sends each command of an agent through the automatic copy.

[↑ Back to Contents](#contents)

## Read exit codes 124 and 125

Exit code 124 means the deadline passed. The guard ended the tree at the deadline. Exit code 125 means a guard error ended the run. A run also ends with 125 when the owner exits first. An owner is a process whose exit ends a run. [Command Reference](Command-Reference.md) lists every exit code.

[↑ Back to Contents](#contents)

## Remove the guard

First remove the process-tree-guard hook entries from the settings of each coding agent that you wired. Then close every program that runs through the guard. Run `uninstall.ps1` from the repository:

```powershell
irm https://raw.githubusercontent.com/WikdSolvemProbler/process-tree-guard/main/uninstall.ps1 -OutFile uninstall.ps1
.\uninstall.ps1
```

The script removes the files that the installer wrote, the `bin` entry of the user PATH, and the registry key `HKEY_CURRENT_USER\Software\ProcessTreeGuard`. It keeps every file that the installer did not write. It makes no web request. After a manual install, delete the folder of the programs and `POLICY.md`, your PATH entry, and that registry key. [README.md](../README.md#uninstall) states the options.

[↑ Back to Contents](#contents)

## Next steps

Read [Programs and Roles](Programs-and-Roles.md) to choose a program. Read [Extendable Runs](Extendable-Runs.md) when work outlives one deadline. Read [Guarantees and Limits](Guarantees-and-Limits.md) before you trust the guard.

[↑ Back to Contents](#contents)
