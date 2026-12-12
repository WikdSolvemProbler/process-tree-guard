<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

# competitors-001

## Contents

- [competitors-001](#competitors-001)

This folder holds the records of the preserved competitor set. Its run manifest records the competitor programs of the preserved campaign. The programs themselves are not tracked.

**Belongs here:** The run manifest and the pinned sources of the competitor programs.

**Does not belong here:** New competitor programs. A new program enters only as a new preserved set, with its own manifest.

`run-manifest.json` records the name, the size, and the `SHA-256` checksum of each program in the set.

`sources.json` pins, for each program, the release archive it is fetched from: the address and the `SHA-256` checksum of the archive, and the `SHA-256` checksum and the size of the program inside it. The build fetches a program only under both checksums. A program whose checksum is not the pin that `campaign.json` states for it is not the preserved competitor.

**Next:** The [suite manual](../../README.md) states the build and the run.

[↑ Back to Contents](#contents)
