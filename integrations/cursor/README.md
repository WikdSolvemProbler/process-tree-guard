<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

# integrations/cursor

## Contents

- [integrations/cursor](#integrationscursor)

This folder holds the wiring example for the cursor vendor. The vendor string is exact: `cursor`. The vendor serves Cursor. It reads the top-level `command` of the `beforeShellExecution` hook and answers with a `permission` of allow or deny. The second vendor string, `cursor-context`, prints the installed policy at session start.

**Belongs here:** The two hook files for this vendor: `hooks.json` and `hooks-gate.json`. Both set `failClosed`, so a hook that fails blocks the command.

**Does not belong here:** Examples for any other vendor.

Name the full program for the full role. Name the gate program for the gate role. Give the wiring a finite deadline.

**Next:** The [src/plugins README](../../src/plugins/README.md) states the adapter side. The wiki [Hook Integrations](../../wiki/Hook-Integrations.md) page states the steps for each host.

[↑ Back to Contents](#contents)
