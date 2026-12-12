<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

# integrations/antigravity

## Contents

- [integrations/antigravity](#integrationsantigravity)

This folder holds the wiring example for the antigravity vendor. The vendor string is exact: `antigravity`. The vendor serves Google Antigravity, and it rewrites instead of only checking: for the `run_command` tool it replaces `CommandLine` with a call to the automatic wrapper beside the guard, so the command runs under a deadline. Every outcome, a denial included, is a JavaScript Object Notation (JSON) decision on standard output with exit code 0. The second vendor string, `antigravity-context`, prints the installed policy as a session start message.

**Belongs here:** The two hook files for this vendor: `hooks.json` and `hooks-gate.json`. Each holds a `PreToolUse` group that matches `run_command` and a `SessionStart` entry for the policy.

**Does not belong here:** Examples for any other vendor. The antigravity adapter does not live here.

Name the full program for the full role. Name the gate program for the gate role. Give the wiring a finite deadline.

**Next:** The [src/plugins README](../../src/plugins/README.md) states the adapter for this vendor. The wiki [Hook Integrations](../../wiki/Hook-Integrations.md) page states the steps for each host.

[↑ Back to Contents](#contents)
