<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

# src/cli

## Contents

- [src/cli](#srccli)
- [Files](#files)

This folder holds the parts of the command-line module that stand as their own files. The parent file `src/cli.rs` holds the rest of the module: the argument rules and the command forms.

**Belongs here:** The automatic-mode form and the help text of the command line.

**Does not belong here:** Argument rules that the parent module owns.

[↑ Back to Contents](#contents)

## Files

| File | Subject |
|---|---|
| `help.rs` | Every help text, and the one place that gives a role its text. The wiki Command Reference page is written from these texts. A pure file. |
| `auto.rs` | Automatic mode: the wrapper a host puts in front of every shell command, its default hard deadline of two hours and the environment variables that set it. |

**Next:** The [src README](../README.md) states the source layout.

[↑ Back to Contents](#contents)
