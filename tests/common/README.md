<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

# tests/common

## Contents

- [tests/common](#testscommon)

This folder holds the shared module of the integration tests. Each integration target includes `mod.rs` for the facts they share: the location of the built guard and of the helper program, the runner that runs a command under a hard limit with full output capture, the small readers and writers of JavaScript Object Notation (JSON) values, and the named checks that let one run report every failure of a group.

**Belongs here:** The one shared test module.

**Does not belong here:** Checks. A check lives in the test file that states it.

**Next:** The [tests README](../README.md) states the test layout.

[↑ Back to Contents](#contents)
