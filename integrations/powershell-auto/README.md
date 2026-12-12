<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

# integrations/powershell-auto

## Contents

- [integrations/powershell-auto](#integrationspowershell-auto)

This folder holds the wiring example for the powershell-auto vendor. The vendor string is exact: `powershell-auto`. The vendor serves the PowerShell tool of Claude Code. It wraps a shell in automatic mode: it replaces `tool_input.command` with a call to the automatic wrapper, returned as the `updatedInput` of its decision, so the command runs under a deadline. A payload it cannot classify is denied in the same PreToolUse form with exit code 0, so this vendor never passes a payload through in silence.

**Belongs here:** The two hook files for this vendor: `hooks.json` and `hooks-gate.json`. Both match the `PowerShell` tool.

**Does not belong here:** Examples for any other vendor.

Name the full program for the full role. Name the gate program for the gate role. Give the wiring a finite deadline.

**Next:** The [src/plugins README](../../src/plugins/README.md) states the adapter side. The wiki [Hook Integrations](../../wiki/Hook-Integrations.md) page states the steps for each host.

[↑ Back to Contents](#contents)
