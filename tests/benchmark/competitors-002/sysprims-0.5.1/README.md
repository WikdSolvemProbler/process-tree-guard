<!-- SPDX-License-Identifier: Apache-2.0 -->
<!-- Copyright 2026 Peter Shiller -->

# SysPrims 0.5.1 comparison input

This packet records the exact executable from the [official Windows x64 release](https://github.com/3leaps/sysprims/releases/tag/v0.5.1). The executable is not tracked here: fetch the archive that `manifest.json` names and hold the archive and the executable to the two checksums stated there. `../../windows-release-inputs.json` pins the same archive and executable for the release speed set. The archive checksum matched the vendor release record. `manifest.json` binds the executable and the two vendor license files. The executable is covered by those upstream licenses.

`readiness.json` records four completed existing relay/timeout input checks: both NO_WINDOW and DETACHED. Relay bytes matched, timeout cases returned 124 with no observed marked survivor, and every final outer Job count was zero. This is input readiness, not a completed performance comparison or full protection qualification.

The existing benchmark captures used SysPrims 0.2.4. Those inputs and observations remain unchanged. Use this packet as a separately identified 0.5.1 arm in a fresh prospective comparison; do not relabel old results. The quiet fast template retains the existing `--log-level=warn` option; timeout checks use the vendor default.

The advisory snapshot checked the vendor SBOM and its 158 distinct package URLs through OSV, with no returned advisory IDs or continuation tokens. No published advisory was listed on the [maintainer advisory page](https://github.com/3leaps/sysprims/security/advisories). This bounded lookup cannot establish that the binary or dependencies are free of vulnerabilities.
