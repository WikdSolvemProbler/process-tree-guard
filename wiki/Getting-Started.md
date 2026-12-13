# Getting Started
<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

This page answers how to install, verify, run and remove process-tree-guard. The instructions use the Windows backend, which is the proven tier. The programs are tested on Windows 11 and built for Windows 10 and later, for x64 and Arm64. They link the C runtime statically, need no Visual C++ redistributable and do not load `VCRUNTIME140.dll`.

## Contents

- [Get the programs](#get-the-programs)
- [Verify the release](#verify-the-release)
- [What the installer changes](#what-the-installer-changes)
- [Place the programs](#place-the-programs)
- [Run a first command](#run-a-first-command)
- [Watch the deadline end a tree](#watch-the-deadline-end-a-tree)
- [Run shell text](#run-shell-text)
- [Use automatic mode](#use-automatic-mode)
- [Read exit codes 124 and 125](#read-exit-codes-124-and-125)
- [Remove the guard](#remove-the-guard)
- [Next steps](#next-steps)

## Get the programs

Get a release for your machine. A release carries two ZIPs and one `SHA256SUMS` file. The ZIP `process-tree-guard-1.0.0-x86_64-pc-windows-msvc.zip` is for x64. The ZIP `process-tree-guard-1.0.0-aarch64-pc-windows-msvc.zip` is for Arm64.

Each ZIP holds five programs: `process-tree-guard.exe`, `process-tree-guard-deadline.exe`, `process-tree-guard-gate.exe`, `process-tree-guard-contain.exe` and `ptg.exe`. The last is the short name of the full program. Each ZIP also holds `LICENSE`, `NOTICE`, `POLICY.md`, `README.md` and a `SHA256SUMS` of its own files.

**Install with the script.** The installer `install.ps1` selects the native Windows build for x64 or Arm64. On Arm64 it uses an x64 ZIP only when the release has no Arm64 ZIP and Windows supports x64 emulation. It verifies the archive and its files, sets up automatic mode and places its `bin` folder first on your user `PATH`. For supported install paths, it writes hook templates for detected coding agents under the `hooks` folder of the installation. Merge the template that you want into the settings of your agent to enable it.

Download the installer, read it if you like, then run it:

```powershell
irm https://raw.githubusercontent.com/WikdSolvemProbler/process-tree-guard/main/install.ps1 -OutFile install.ps1
.\install.ps1
```

To select a different install folder, set `$env:PTG_ROOT` before you run the script. A relative path starts at the current filesystem location of PowerShell. Set `$env:PTG_NO_PATH = "1"` to manage `PATH` yourself. After you move the installation, open a new terminal and run `Get-Command process-tree-guard, ptg` to check which programs your shell selects. A hook that is configured with an absolute path needs the updated template.

The install can also run in one line. Some antivirus tools flag a downloaded script that goes straight into PowerShell. If yours does, use the two steps above.

```powershell
irm https://raw.githubusercontent.com/WikdSolvemProbler/process-tree-guard/main/install.ps1 | iex
```

**Install with Cargo.** On Windows with Rust installed, `cargo install process-tree-guard` installs the executables from [crates.io](https://crates.io/crates/process-tree-guard). Use them for direct deadline commands such as `ptg --timeout 30 -- ping 127.0.0.1`. That build does not read the Cargo configuration of this repository. It links the C runtime dynamically and needs `VCRUNTIME140.dll`, unless `RUSTFLAGS` carries `-C target-feature=+crt-static`. Use the release installer to set up automatic copies, install `POLICY.md` and generate hook templates.

**Install by hand.** Download the Windows ZIP for your machine and the separate `SHA256SUMS` file of the release. Run `Get-FileHash -Algorithm SHA256` on the ZIP and compare the result with its entry before you extract it. [Verify the release](#verify-the-release) lists every check.

**Build from source.** [Building From Source](Building-From-Source.md) gives the source build.

[↑ Back to Contents](#contents)

## Verify the release

Verify each download before you use it. Three independent checks are available.

### Checksums

The `SHA256SUMS` file of the release lists the Secure Hash Algorithm 256-bit (SHA-256) hash of every released file. That includes each ZIP and, as `FOLDER/NAME`, each file inside it. Compare the hash of your download with its entry before you extract it:

```powershell
(Get-FileHash .\process-tree-guard-1.0.0-x86_64-pc-windows-msvc.zip -Algorithm SHA256).Hash
```

The `SHA256SUMS` inside the extracted folder covers the individual files, so you can check each program on its own after extraction:

```powershell
(Get-FileHash .\process-tree-guard.exe -Algorithm SHA256).Hash
```

The release installer makes both checks before it installs anything. Do not use a file whose hash differs.

### Build provenance

Every released file carries a build provenance attestation, `SHA256SUMS` included. The attestation records the commit and the workflow run that produced the file. With the GitHub command-line interface, `gh attestation verify FILE --repo WikdSolvemProbler/process-tree-guard` checks a file against the repository:

```powershell
gh attestation verify .\process-tree-guard-1.0.0-x86_64-pc-windows-msvc.zip --repo WikdSolvemProbler/process-tree-guard
```

The same command verifies `SHA256SUMS`, `signing-record.json` and each extracted program.

### Signature and signing record

A release may be signed with Authenticode. In a signed release, the ten programs (five in each ZIP) carry Authenticode signatures with a trusted timestamp. The release also carries `signing-record.json`. It lists the SHA-256 hash of each program before and after signing, the signer, the tag and the continuous integration run that built the program.

The checksums and the attestations cover the signed files. A signed program therefore does not have the hash of the program that the build tested. The record connects the two. Read a signature with `Get-AuthenticodeSignature .\process-tree-guard.exe`. An unsigned release has no signature and no signing record, and it says nothing about signing. The first two checks still apply to it.

### Read the version

The programs take no `--version` option. Read the version of an installed program from its version resource. For an extracted file, name the file in place of the command:

```powershell
(Get-Item (Get-Command process-tree-guard).Source).VersionInfo.ProductVersion
(Get-Item .\process-tree-guard.exe).VersionInfo.ProductVersion
```

[↑ Back to Contents](#contents)

## What the installer changes

`install.ps1` needs no administrator rights and changes only the account of the user who runs it. It makes the changes in this table and no others.

| What | Where |
|---|---|
| Programs and documents | `%LOCALAPPDATA%\Programs\process-tree-guard`, or the folder that `PTG_ROOT` names. `bin\` holds the full program, its automatic copy and the short names. `libexec\` holds the three roles and the automatic copy of the deadline role. `POLICY.md`, `LICENSE`, `NOTICE` and `README.md` stand at the root. |
| Hook templates | `hooks\` in the same folder: one JavaScript Object Notation (JSON) file for each coding agent whose settings folder exists in the user profile. The installer does not edit the settings of any agent. |
| User `PATH` | The `bin` folder is placed first in the `Path` value of `HKEY_CURRENT_USER\Environment`. Every other entry and the type of the value stay as they were. Windows is told that the environment changed. `PTG_NO_PATH` skips this step. |
| Temporary files | A folder whose name starts with `ptg-install-` in the temporary folder of the user. The script removes it before it ends. |

The installer makes three web requests. One goes to `api.github.com` to read the release. Two go to `github.com`, which redirects them to its download host, for the ZIP and for `SHA256SUMS`. It sends nothing else, and it installs nothing when a checksum does not match.

The installer installs the latest release unless `$env:PTG_VERSION` names one. To hold both the script and the programs to one release, take the installer from the release tag in place of `main`:

```powershell
$env:PTG_VERSION = "1.0.0"
irm https://raw.githubusercontent.com/WikdSolvemProbler/process-tree-guard/v1.0.0/install.ps1 -OutFile install.ps1
.\install.ps1
```

Run the installer again to upgrade. It replaces the files in place. Close every program that runs through the guard first, because Windows does not replace a program file that is running. The script compiles two small helper types with `Add-Type`, so it needs the full language mode of PowerShell. Where an application control policy holds PowerShell to the constrained language mode, use the install by hand.

On every push to `main` and on every pull request, continuous integration installs the staged release assets with this script. It starts a command through the installed programs and removes the installation with `uninstall.ps1`.

[↑ Back to Contents](#contents)

## Place the programs

Place the programs in one of the two layouts. [Policy File and Layout](Policy-File-and-Layout.md) states both layouts. Copy the full program to a name that ends in `-auto`. That copy is the automatic copy. A hook rewrite names that copy.

`ptg` is the short name of the full program. A copy of `process-tree-guard.exe` named `ptg.exe` behaves exactly as `process-tree-guard.exe`. A copy named `ptg-auto.exe` behaves as `process-tree-guard-auto.exe`.

[↑ Back to Contents](#contents)

## Run a first command

Run one command under a deadline of 60 seconds:

```powershell
process-tree-guard --timeout 60 -- my-command arg1 arg2
process-tree-guard --timeout 60 -- cargo test
```

The command inherits standard input, standard output and standard error. On normal completion, the guard returns the exit code of the command after it confirms cleanup. At the deadline, the guard ends the whole tree.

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

Give shell text as Base64 encoded 8-bit Unicode Transformation Format (UTF-8) text. Name the shell with `--shell`. The shells are `powershell`, `bash` and `cmd`.

```powershell
$text = 'npm ci; npm test'
$b64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($text))
process-tree-guard --timeout 600 --shell powershell --command-b64 $b64
```

`SECONDS` is a finite number greater than zero and at most 86400. The Base64 form keeps quotes and special characters out of the reach of the calling shell. A hook host that can only allow or deny asks for exactly this form. [Hook Integrations](Hook-Integrations.md) states that rule. The [Command Reference](Command-Reference.md) lists every form and option.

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

Exit code 124 means the deadline passed. The guard ended the tree at the deadline. Exit code 125 means a guard error ended the run. A run also ends with 125 when the owner exits first. An owner is a process whose exit ends a run. [Command Reference](Command-Reference.md#exit-codes) lists every exit code.

[↑ Back to Contents](#contents)

## Remove the guard

First remove the process-tree-guard hook entries from the settings of each coding agent that you wired. A host whose hook names a program that is gone can block its shell tool or run a command with no guard. Then close every program that runs through the guard and run the uninstaller:

```powershell
irm https://raw.githubusercontent.com/WikdSolvemProbler/process-tree-guard/main/uninstall.ps1 -OutFile uninstall.ps1
.\uninstall.ps1
```

`uninstall.ps1` undoes the table of the installer. It removes the files that the installer wrote, each by its name. It removes a folder only when the folder is then empty, so a file of your own in the install folder stays. It takes the `bin` folder off the user `PATH` and removes the registry key `HKEY_CURRENT_USER\Software\ProcessTreeGuard`. [Network Use and Stored Data](Security-Model.md#network-use-and-stored-data) states what that key holds.

The uninstaller makes no web request and needs no administrator rights. Set `$env:PTG_ROOT` when the installation is not in the default folder. Set `$env:PTG_NO_PATH = "1"` to leave `PATH` alone. Set `$env:PTG_KEEP_STATE = "1"` to keep the registry key. The uninstaller refuses a folder that does not hold `bin\process-tree-guard.exe` with the product name Process Tree Guard, and it removes nothing there.

After a manual install, delete the folder that holds the programs and `POLICY.md`, the `PATH` entry if you added one, and the registry key above.

[↑ Back to Contents](#contents)

## Next steps

Read [Programs and Roles](Programs-and-Roles.md) to choose a program. Read [Extendable Runs](Extendable-Runs.md) when work outlives one deadline. Read [Guarantees and Limits](Guarantees-and-Limits.md) before you trust the guard.

[↑ Back to Contents](#contents)
