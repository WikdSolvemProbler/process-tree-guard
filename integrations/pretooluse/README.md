<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

# integrations/pretooluse

## Contents

- [integrations/pretooluse](#integrationspretooluse)

This folder holds the wiring example for the pretooluse vendor. The vendor string is exact: `pretooluse`. The vendor serves the hosts whose pre-execution hook speaks the PreToolUse protocol in this shape, such as Claude Code and Codex. It reads `tool_input.command`, or `tool_input.cmd`, and answers allow with an empty JavaScript Object Notation (JSON) object and exit code 0, or deny with a PreToolUse decision and exit code 2.

**Belongs here:** The two hook files for this vendor: `hooks.json` and `hooks-gate.json`. Both match the `Bash` tool.

**Does not belong here:** Examples for any other vendor.

Name the full program for the full role. Name the gate program for the gate role. Give the wiring a finite deadline.

**Next:** The [src/plugins README](../../src/plugins/README.md) states the adapter side. The wiki [Hook Integrations](../../wiki/Hook-Integrations.md) page states the steps for each host.

[↑ Back to Contents](#contents)
